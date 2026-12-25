# Phase 4 Changelog — Multi-Agent Runtime

## Added

- `maya/tasks/team.py`: planner, bounded parallel workers, checkpointed results, and reviewer/synthesiser.
- `agents/team.md`: internal collaborative execution profile.
- `maya/tasks/test_team.py`: deterministic tests for profile loading, planner validation, worker execution, synthesis, and memory scope enforcement.
- `docs/roadmap/PHASE_4_MULTI_AGENT_DESIGN.md`: architecture, limits, integrations, and known limitations.

## Integrated

- Task Engine dispatches profiles with `mode: team` to `TeamRunner`.
- Agent profile parser accepts the `team` mode.
- Desktop `background_tasks` and cloud job tools accept `agent: team`; routine task descriptions also expose it. Deployment manifest and import checks include the new runtime and profile.
- Cloud manifest now includes the identity and SQLite memory modules required by the cloud runtime.
- Background memory retrieval applies an isolated agent policy rather than implicitly reading personal memory.
- Cloud team workers are restricted to their own task folders rather than shared workspace write tools.

## Validation

- Standard-library deterministic tests use fake model responses and fake tools; no live provider credentials are needed.
- Existing identity, assistant runtime, and memory regression suites are run alongside the new team tests.
- Live Gemini/provider execution, deployed cloud restart, and desktop UI integration are not claimed as tested.
