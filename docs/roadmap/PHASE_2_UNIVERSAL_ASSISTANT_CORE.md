# Phase 2 — Universal Assistant Core

## Objective
Create one vendor- and interface-neutral orchestration layer for MAYA. The desktop, cloud, Telegram, and future device interfaces should be able to reuse the same request contracts and bounded tool-loop mechanics without becoming separate assistants.

## Implemented
- `maya/assistant/contracts.py`: normalized request envelope, trusted interface context, request-kind enum, execution-plan record, and normalized result.
- `maya/assistant/router.py`: conservative request categorization for conversation, explicit action, research, and long-running work. It is advisory only and never executes tools or grants permissions.
- `maya/assistant/runtime.py`: injected model/tool adapters; bounded rounds and tool-call budget; duplicate-call suppression; per-tool exception isolation; progress callback; normalized result and execution metadata.
- `maya/cloud.py`: cloud/Telegram `Brain.run()` now delegates its model/tool loop to the shared runtime while preserving its public `(text, turns)` return contract.
- `maya/identity.py`: expanded MAYA's universal operating policy around choosing the least-complex reliable path, multi-step tracking, permission boundaries, and approval for consequential actions.
- Cloud deployment manifest and import checks include the new assistant package.

## Design boundaries
- The runtime does not select vendors; `maya/tasks/brain.py` and existing provider ladders remain responsible for model selection.
- The runtime does not own tool permissions; the desktop registries and cloud `ToolBox` remain the enforcement points.
- The runtime does not own durable task checkpoints; `maya/tasks/engine.py` and `TaskStore` remain responsible for background-task persistence and resume.
- The runtime does not execute actions based on classifier keywords. Classification is metadata, not authorization.
- The desktop Gemini Live loop remains the live voice/session host. It receives the expanded shared operating policy through `identity_prompt()`; the cloud path is the first fully integrated runtime adapter.

## Validation
See `PHASE_2_CHANGELOG.md` and `TEST_STRATEGY.md` for the checks run and limitations.

## Deferred
- Desktop Live-session orchestration extraction: the live audio/session lifecycle is tightly coupled to async streaming and should be migrated only with dedicated integration tests.
- A dedicated clarification policy and explicit approval broker shared by all interfaces.
- Durable cross-interface conversation state and shared memory contracts (Phase 3).
- Agent delegation and collaboration (Phase 4).
