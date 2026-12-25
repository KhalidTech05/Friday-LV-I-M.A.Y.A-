"""Explicit memory-scope policy for MAYA and its internal capabilities."""
from __future__ import annotations

from dataclasses import dataclass, field
import re

_VALID_FIXED = {"personal", "shared"}


def _valid_scope(scope: str) -> bool:
    return scope in _VALID_FIXED or bool(re.fullmatch(r"agent:[a-z0-9_-]{1,48}", scope))


@dataclass(frozen=True)
class MemoryAccessPolicy:
    """Allowlist of memory namespaces a component may read or write."""
    component: str
    readable_scopes: frozenset[str] = field(default_factory=lambda: frozenset({"personal"}))
    writable_scopes: frozenset[str] = field(default_factory=lambda: frozenset({"personal"}))

    def __post_init__(self):
        if not self.component.strip():
            raise ValueError("component must be named")
        if not all(_valid_scope(s) for s in self.readable_scopes | self.writable_scopes):
            raise ValueError("invalid memory scope")
        if not self.writable_scopes.issubset(self.readable_scopes):
            raise ValueError("writable scopes must also be readable")

    def can_read(self, scope: str) -> bool:
        return scope in self.readable_scopes

    def can_write(self, scope: str) -> bool:
        return scope in self.writable_scopes

    def require_read(self, scope: str) -> None:
        if not self.can_read(scope):
            raise PermissionError(f"{self.component} cannot read memory scope '{scope}'")

    def require_write(self, scope: str) -> None:
        if not self.can_write(scope):
            raise PermissionError(f"{self.component} cannot write memory scope '{scope}'")


def personal_assistant_policy() -> MemoryAccessPolicy:
    return MemoryAccessPolicy("maya_core", frozenset({"personal", "shared"}),
                              frozenset({"personal", "shared"}))


def isolated_agent_policy(agent_name: str) -> MemoryAccessPolicy:
    slug = re.sub(r"[^a-z0-9_-]+", "_", agent_name.lower()).strip("_")[:48]
    scope = f"agent:{slug}"
    return MemoryAccessPolicy(f"agent:{slug}", frozenset({scope, "shared"}), frozenset({scope}))
