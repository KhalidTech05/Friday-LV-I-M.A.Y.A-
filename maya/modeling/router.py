"""Capability-aware model routing with bounded fallback and circuit breaking.

This module is deliberately provider-agnostic. It does not select a model based
on unverified marketing labels or assume a local model is fast enough. Hosts
supply candidates from providers.registry and a call adapter.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from time import monotonic
from typing import Any, Callable, Iterable


@dataclass(frozen=True)
class ModelCandidate:
    provider_id: str
    model: str
    capabilities: frozenset[str] = field(default_factory=frozenset)
    local: bool = False
    priority: int = 100
    cost_per_1k: float | None = None
    max_context: int | None = None
    enabled: bool = True


@dataclass(frozen=True)
class RouteDecision:
    candidate: ModelCandidate
    reason: str
    alternatives: tuple[str, ...] = ()


@dataclass
class _Health:
    failures: int = 0
    opened_until: float = 0.0
    last_error: str = ""
    successes: int = 0


def candidates_from_registry(registry, configs: dict[str, dict]) -> list[ModelCandidate]:
    """Build routable LLM candidates from the existing lazy provider registry."""
    out = []
    for declaration in registry.discover("llm"):
        base_id = declaration["id"]
        for entry in declaration.get("catalog") or ({"id": base_id},):
            provider_id = base_id + ("@" + entry["id"] if entry.get("id") != base_id else "")
            cfg = configs.get(provider_id) or configs.get(base_id) or {}
            model = str(cfg.get("model") or entry.get("values", {}).get("model") or "").strip()
            if not model:
                continue
            caps = dict(declaration.get("caps") or {})
            features = {name for name in ("tools", "vision", "audio_out", "barge_in") if caps.get(name)}
            if cfg.get("vision") is True or str(cfg.get("vision", "")).lower() in ("1", "true", "yes"):
                features.add("vision")
            local = entry.get("local") is True
            out.append(ModelCandidate(provider_id, model, frozenset(features), local,
                                      int(entry.get("priority", 100)),
                                      entry.get("cost_per_1k"), entry.get("max_context"),
                                      bool(declaration.get("_available", True))))
    return out

class ModelRouter:
    """Deterministic router; no hidden network calls and no credential handling."""
    def __init__(self, *, failure_threshold: int = 2, cooldown: float = 30.0,
                 clock: Callable[[], float] = monotonic):
        if failure_threshold < 1 or cooldown < 0:
            raise ValueError("invalid circuit-breaker settings")
        self.failure_threshold, self.cooldown, self.clock = failure_threshold, cooldown, clock
        self._health: dict[tuple[str, str], _Health] = {}

    def health(self, candidate: ModelCandidate) -> dict[str, Any]:
        h = self._health.get((candidate.provider_id, candidate.model), _Health())
        return {"failures": h.failures, "successes": h.successes,
                "open": self.clock() < h.opened_until, "last_error": h.last_error}

    def choose(self, candidates: Iterable[ModelCandidate], *, required: Iterable[str] = (),
               prefer_local: bool = False, max_cost_per_1k: float | None = None,
               min_context: int | None = None) -> RouteDecision:
        required = frozenset(required)
        viable = []
        for c in candidates:
            if not c.enabled or not c.provider_id or not c.model or not required.issubset(c.capabilities):
                continue
            if max_cost_per_1k is not None and c.cost_per_1k is not None and c.cost_per_1k > max_cost_per_1k:
                continue
            if min_context is not None and c.max_context is not None and c.max_context < min_context:
                continue
            h = self._health.get((c.provider_id, c.model))
            if h and self.clock() < h.opened_until:
                continue
            viable.append(c)
        if not viable:
            raise LookupError("no enabled, healthy model satisfies the requested capabilities and constraints")
        viable.sort(key=lambda c: (0 if c.local == prefer_local else 1, c.priority,
                                   c.cost_per_1k if c.cost_per_1k is not None else float("inf"),
                                   c.provider_id, c.model))
        selected = viable[0]
        reason = ("capability match; local preference applied" if selected.local == prefer_local
                  else "capability match; priority and cost ordering applied")
        return RouteDecision(selected, reason,
                             tuple(f"{x.provider_id}:{x.model}" for x in viable[1:]))

    def record_success(self, candidate: ModelCandidate) -> None:
        h = self._health.setdefault((candidate.provider_id, candidate.model), _Health())
        h.successes += 1
        h.failures, h.opened_until, h.last_error = 0, 0.0, ""

    def record_failure(self, candidate: ModelCandidate, error: BaseException | str) -> None:
        h = self._health.setdefault((candidate.provider_id, candidate.model), _Health())
        h.failures += 1
        h.last_error = f"{type(error).__name__}: {error}" if isinstance(error, BaseException) else str(error)[:500]
        if h.failures >= self.failure_threshold:
            h.opened_until = self.clock() + self.cooldown

    def run(self, candidates: Iterable[ModelCandidate], call: Callable[[ModelCandidate], Any],
            *, required: Iterable[str] = (), prefer_local: bool = False,
            max_attempts: int = 2, max_cost_per_1k: float | None = None) -> tuple[Any, RouteDecision]:
        """Try bounded candidates in order; never retries an identical model twice."""
        pool = list(candidates)
        attempts = max(1, min(int(max_attempts), len(pool) or 1))
        errors = []
        for _ in range(attempts):
            decision = self.choose(pool, required=required, prefer_local=prefer_local,
                                   max_cost_per_1k=max_cost_per_1k)
            try:
                result = call(decision.candidate)
                self.record_success(decision.candidate)
                return result, decision
            except Exception as exc:
                self.record_failure(decision.candidate, exc)
                errors.append(f"{decision.candidate.provider_id}:{decision.candidate.model}: {type(exc).__name__}")
                pool = [c for c in pool if (c.provider_id, c.model) !=
                        (decision.candidate.provider_id, decision.candidate.model)]
        raise RuntimeError("all bounded model attempts failed: " + "; ".join(errors))
