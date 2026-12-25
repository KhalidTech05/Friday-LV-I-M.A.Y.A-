"""Stable, vendor-neutral contracts used by MAYA's assistant runtime."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class RequestKind(str, Enum):
    CONVERSATION = "conversation"
    ACTION = "action"
    RESEARCH = "research"
    LONG_TASK = "long_task"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class RequestContext:
    """Metadata supplied by a trusted interface, never inferred from page text."""
    origin: str = "unknown"
    user_id: str = ""
    conversation_id: str = ""
    language: str = ""
    permissions: frozenset[str] = field(default_factory=frozenset)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RequestEnvelope:
    """A single user-authored request entering MAYA."""
    text: str
    context: RequestContext = field(default_factory=RequestContext)
    request_id: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.text, str) or not self.text.strip():
            raise ValueError("request text must be a non-empty string")
        if len(self.text) > 100_000:
            raise ValueError("request text exceeds the 100000-character limit")


@dataclass(frozen=True)
class ExecutionPlan:
    """A transparent plan record; it does not itself grant tool permissions."""
    kind: RequestKind = RequestKind.UNKNOWN
    objective: str = ""
    steps: tuple[str, ...] = ()
    requires_tools: bool = False
    requires_research: bool = False
    requires_user_approval: bool = False
    rationale: str = ""


@dataclass
class AssistantResult:
    """Normalized result shared by every MAYA interface."""
    text: str
    turns: list[dict] = field(default_factory=list)
    request_id: str = ""
    status: str = "completed"
    tool_calls: int = 0
    tool_errors: int = 0
    rounds: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)
