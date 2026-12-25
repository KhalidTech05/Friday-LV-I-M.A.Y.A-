# Phase 5 — Model Router & Providers

## Delivered
- Added `maya/modeling/router.py`, a provider-agnostic capability-aware router.
- Candidate selection supports required capabilities, enabled state, local/cloud preference, explicit cost ceiling, context-size constraints, and stable priority ordering.
- Added bounded fallback, per-model success/failure telemetry, and a simple circuit breaker with cooldown.
- Added an adapter that builds candidates from the existing lazy `providers.registry` declarations and configured models.
- Kept the existing Gemini Live path and OpenAI-compatible provider implementation intact. The router is an injectable routing service; it does not silently replace the current production session path.

## Validation
- Deterministic unit tests cover capability matching, local preference, fallback, health state, breaker reset, and no-match behavior.
- No live provider calls, API credentials, latency benchmarks, or model-quality evaluations were performed.

## Remaining
- Wire route selection into the desktop/cloud one-shot LLM call sites behind a configuration flag after provider parity tests.
- Add live health probes and measured latency/cost signals; current health is based on observed call outcomes only.
