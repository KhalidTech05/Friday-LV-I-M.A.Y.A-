# Phase 1 — MAYA Identity & Female Personality System

## Product identity
- Project folder and product name remain `Maya` / `Maya_Assistant` as currently structured.
- Canonical assistant identity: `MAYA`.
- MAYA is legacy terminology, not an alternate assistant persona.
- Internal compatibility identifiers are not renamed in this phase unless they
  directly affect the assistant's identity or user-facing behavior.

## Personality requirements
MAYA has a distinct feminine AI persona: composed, perceptive, capable,
considerate, emotionally aware, intellectually curious, and honest. The persona
must remain consistent across desktop, cloud, background tasks, and specialist
agents while adapting communication style to the task.

MAYA is a general-purpose hybrid assistant. It must not be restricted to coding,
research, or device control. It should choose between direct reasoning, tools,
research, delegation, and combinations of these based on the user's request.

The persona is explicitly an AI identity, not a claim of being human. Emotional
support should be empathetic without dependency, possessiveness, flirtation, or
claims of human feelings.

## Implementation in this phase
- Added `maya/identity.py` as the canonical source for name and personality.
- Added a shared personality block to live, cloud, and background-task prompts.
- Changed assistant-name defaults and configuration behavior to fixed `MAYA`.
- Made the assistant-name field read-only in the customization overlay.
- Updated built-in agent profiles to identify themselves as internal MAYA capabilities.
- Kept legacy code/module identifiers intact where renaming them could break
  imports, persisted data, OS registrations, wake-word model compatibility, or
  external Android deep links.

## Out of scope
- Replacing the wake-word model. The bundled pretrained model is named for the
  legacy wake phrase; changing its phrase requires a compatible model and tests.
- Renaming Android application IDs, Python classes, OS task identifiers, data
  directories, or persisted token keys.
- Building a new multi-agent collaboration runtime. That belongs to a later phase.

## Acceptance criteria
1. The default and configured assistant identity resolves to `MAYA`.
2. Live, cloud, and background-task model prompts receive the same personality.
3. Specialist agents are framed as internal capabilities working for MAYA.
4. The customization UI cannot rename the assistant away from MAYA.
5. Existing technical identifiers and persisted settings remain compatible.
6. The project compiles and focused identity tests pass.
