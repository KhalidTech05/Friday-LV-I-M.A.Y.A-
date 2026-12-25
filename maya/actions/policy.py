"""Central policy primitives for tool/action dispatch.

A model-generated argument can describe an action, but cannot grant permission
or satisfy a human-approval requirement. The trusted host supplies grants and
an approval callback sourced from its UI.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Mapping

class Risk(str, Enum):
    READ = "read"
    REVERSIBLE = "reversible"
    EXTERNAL = "external"
    IRREVERSIBLE = "irreversible"

@dataclass(frozen=True)
class ActionRule:
    name: str
    permission: str
    risk: Risk = Risk.READ
    requires_approval: bool = False
    enabled: bool = True

@dataclass(frozen=True)
class ActionDecision:
    allowed: bool
    reason: str
    approval_required: bool = False

@dataclass(frozen=True)
class TrustedActionContext:
    permissions: frozenset[str] = field(default_factory=frozenset)
    origin: str = "unknown"
    user_approved: bool = False
    metadata: Mapping[str, Any] = field(default_factory=dict)

class ActionPolicy:
    def __init__(self, rules=()):
        self._rules = {r.name: r for r in rules}

    def register(self, rule: ActionRule) -> None:
        if not rule.name.strip() or not rule.permission.strip():
            raise ValueError("action name and permission are required")
        self._rules[rule.name] = rule

    def evaluate(self, name: str, context: TrustedActionContext) -> ActionDecision:
        rule = self._rules.get(str(name))
        if rule is None:
            return ActionDecision(False, "action is not registered in the policy")
        if not rule.enabled:
            return ActionDecision(False, "action is disabled by policy")
        if rule.permission not in context.permissions:
            return ActionDecision(False, f"missing trusted permission: {rule.permission}")
        if rule.requires_approval and not context.user_approved:
            return ActionDecision(False, "explicit user approval is required", True)
        return ActionDecision(True, "permitted by policy")

class ActionDispatcher:
    """A small fail-closed dispatcher; the model never supplies trusted context."""
    def __init__(self, policy: ActionPolicy, handlers: Mapping[str, Callable],
                 approval: Callable[[str, dict], bool] | None = None):
        self.policy, self.handlers, self.approval = policy, dict(handlers), approval

    def execute(self, name: str, args: dict, context: TrustedActionContext) -> Any:
        handler = self.handlers.get(name)
        if handler is None:
            raise PermissionError("no handler registered for this action")
        decision = self.policy.evaluate(name, context)
        if not decision.allowed and decision.approval_required:
            # Approval is requested through a trusted host callback, never a model arg.
            if self.approval is None or not self.approval(name, dict(args or {})):
                raise PermissionError("user approval was not granted")
            context = TrustedActionContext(context.permissions, context.origin, True, context.metadata)
            decision = self.policy.evaluate(name, context)
        if not decision.allowed:
            raise PermissionError(decision.reason)
        return handler(dict(args or {}))
