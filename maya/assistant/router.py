"""Conservative request categorization for observability and policy selection.

This is not a keyword-driven command executor. It only labels obvious request
shapes; the model remains responsible for understanding intent and choosing
among the capabilities actually offered by the interface.
"""
from __future__ import annotations

from maya.assistant.contracts import ExecutionPlan, RequestEnvelope, RequestKind

_RESEARCH = (
    "research ", "look up ", "find sources", "compare current", "latest ",
    "what happened", "search the web", "verify whether", "fact-check",
)
_LONG = (
    "create a report", "write a report", "build a project", "develop an app",
    "analyze these files", "analyse these files", "prepare a presentation",
    "multi-step", "roadmap", "audit this project",
)
_ACTION = (
    "open ", "close ", "launch ", "set a reminder", "remind me", "send ",
    "change my ", "turn on ", "turn off ", "take a screenshot", "move this file",
)


def classify_request(request: RequestEnvelope) -> ExecutionPlan:
    """Return a low-confidence routing hint without executing anything."""
    text = " ".join(request.text.lower().split())
    if any(term in text for term in _LONG):
        return ExecutionPlan(RequestKind.LONG_TASK, objective=request.text,
                             requires_tools=True, rationale="explicit multi-step or artifact request")
    if any(term in text for term in _RESEARCH):
        return ExecutionPlan(RequestKind.RESEARCH, objective=request.text,
                             requires_tools=True, requires_research=True,
                             rationale="explicit research or verification wording")
    if any(term in text for term in _ACTION):
        return ExecutionPlan(RequestKind.ACTION, objective=request.text,
                             requires_tools=True, rationale="explicit action wording")
    return ExecutionPlan(RequestKind.CONVERSATION, objective=request.text,
                         rationale="default to direct conversational reasoning")
