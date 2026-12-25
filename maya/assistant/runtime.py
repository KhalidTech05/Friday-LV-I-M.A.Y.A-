"""Bounded, interface-agnostic assistant tool loop.

The runtime owns orchestration mechanics, not provider selection, tool
permissions, persistence, or UI. Those remain injected by the host application.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Callable

from maya.assistant.contracts import AssistantResult, RequestEnvelope
from maya.assistant.router import classify_request


@dataclass(frozen=True)
class RuntimeLimits:
    max_rounds: int = 8
    max_tool_calls: int = 24

    def __post_init__(self) -> None:
        if self.max_rounds < 1 or self.max_tool_calls < 1:
            raise ValueError("runtime limits must be positive")


class AssistantRuntime:
    """Run one request using injected model and tool adapters.

    `ask(system, turns, declarations)` returns `{text, calls}`.
    `execute(name, args, context)` returns a string result.
    """

    def __init__(self, ask: Callable, execute: Callable, *, limits: RuntimeLimits | None = None,
                 log: Callable[[str], None] | None = None,
                 authorize: Callable[[str, dict, dict], tuple[bool, str] | bool] | None = None):
        self.ask = ask
        self.execute = execute
        self.authorize = authorize
        self.limits = limits or RuntimeLimits()
        self.log = log or (lambda _message: None)

    def run(self, request: RequestEnvelope, *, turns: list | None = None,
            system: str = "", declarations: list | None = None,
            tools_enabled: bool = True, context: dict | None = None,
            on_text: Callable[[str, bool], None] | None = None) -> AssistantResult:
        plan = classify_request(request)
        history = list(turns or [])
        history.append({"role": "user", "text": request.text})
        offered = list(declarations or []) if tools_enabled else []
        executed: dict[str, str] = {}
        spoken: list[str] = []
        call_count = error_count = rounds = 0
        tool_budget = self.limits.max_tool_calls

        for round_no in range(self.limits.max_rounds + 1):
            rounds = round_no + 1
            force_final = round_no == self.limits.max_rounds or tool_budget <= 0
            if force_final:
                history.append({"role": "user", "text": (
                    "Do not call any more tools. Answer using the results already available; "
                    "state clearly what remains unfinished.")})
            reply = self.ask(system, history, None if force_final or not offered else offered)
            if not isinstance(reply, dict):
                raise TypeError("model adapter must return a dictionary")
            reply_text = str(reply.get("text") or "").strip()
            calls = reply.get("calls") or []
            if not isinstance(calls, list):
                raise TypeError("model adapter calls must be a list")
            if force_final and calls:
                # The model was explicitly asked for prose only. Never execute
                # additional calls after the bounded execution budget expires.
                calls = []
            history.append({"role": "model", "text": reply_text, "calls": calls})
            if reply_text:
                spoken.append(reply_text)
                if on_text:
                    on_text(reply_text, not calls)
            if not calls:
                return AssistantResult(
                    text=reply_text or (spoken[-1] if spoken else ""), turns=history,
                    request_id=request.request_id, tool_calls=call_count,
                    tool_errors=error_count, rounds=rounds,
                    metadata={"request_kind": plan.kind.value, "plan": plan.rationale})

            results = []
            for call in calls:
                if tool_budget <= 0:
                    break
                name = str(call.get("name") or "")
                args = call.get("args") or {}
                if not name or not isinstance(args, dict):
                    error_count += 1
                    results.append({"id": str(call.get("id") or ""),
                                    "name": name or "invalid_tool_call",
                                    "result": "Tool call rejected: invalid name or arguments."})
                    continue
                signature = name + json.dumps(args, sort_keys=True, ensure_ascii=False, default=str)
                if signature not in executed:
                    try:
                        trusted_context = context or {}
                        if self.authorize is not None:
                            verdict = self.authorize(name, args, trusted_context)
                            allowed, reason = verdict if isinstance(verdict, tuple) else (bool(verdict), "blocked by action policy")
                            if not allowed:
                                raise PermissionError(str(reason))
                        executed[signature] = str(self.execute(name, args, trusted_context) or "Done.")
                    except Exception as exc:  # isolate a tool failure to this call
                        error_count += 1
                        executed[signature] = f"Tool execution failed: {type(exc).__name__}: {exc}"
                        self.log(f"[MAYA Runtime] {name} failed: {type(exc).__name__}: {exc}")
                    call_count += 1
                    tool_budget -= 1
                results.append({"id": str(call.get("id") or ""), "name": name,
                                "result": executed[signature]})
            if results:
                history.append({"role": "tool", "results": results})

        return AssistantResult(text=spoken[-1] if spoken else "", turns=history,
                               request_id=request.request_id, status="incomplete",
                               tool_calls=call_count, tool_errors=error_count,
                               rounds=rounds, metadata={"request_kind": plan.kind.value})
