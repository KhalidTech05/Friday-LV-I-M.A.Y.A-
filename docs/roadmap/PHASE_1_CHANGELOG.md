# Phase 1 Changelog

## Added
- `maya/identity.py`: canonical MAYA name and shared female-personality prompt.
- `docs/roadmap/PHASE_1_IDENTITY_DESIGN.md`.
- `docs/roadmap/PHASE_1_CHANGELOG.md`.

## Updated
- Live model prompt: receives the shared MAYA personality and fixed name.
- Cloud model prompt: receives the same personality and fixed name.
- Background task context and prompts: use MAYA identity and personality.
- Config manager: assistant name reads/writes resolve to MAYA.
- Desktop UI: MAYA is the fixed assistant name; customization field is read-only.
- Agent profiles: agents are described as internal capabilities serving MAYA.
- Selected user-facing log and action text: MAYA wording changed to MAYA.

## Compatibility retained
- Legacy Python class/module names, Android package/application identifiers,
  deep-link schemes, OS task identifiers, storage paths, and pretrained wake-word
  model identifiers are retained until dedicated migrations can be tested.

## Validation
- Python syntax compilation: recorded in the delivery report.
- Runtime/provider tests: not claimed unless executed successfully in the target
  dependency environment.
