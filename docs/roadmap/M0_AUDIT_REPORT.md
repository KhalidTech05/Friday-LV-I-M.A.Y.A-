# M0 — Full Technical Audit & Engineering Foundation

## Scope and evidence
This baseline is based on structural inspection of the supplied `Maya/` archive and
selected source files. It is not a claim that every runtime path or device build
has been exhaustively tested.

## Initial baseline
- Archive contained 167 entries at the time of inspection.
- 111 Python files were identified in the initial archive inventory.
- Those 111 files passed Python syntax compilation in the initial audit.
- The provider test module exists at `providers/_tests.py`.
- Provider tests were not confirmed passing: the initial test attempt was blocked
  by a missing `google.genai` dependency in the audit environment.
- No CI workflow was identified in the initial archive inventory.

## Architecture observations
- Desktop entry point: `main.py`, with Qt UI in `gui/` and `ui.py`.
- Model prompt and live session setup are primarily in `main.py` and
  `maya/prompt.txt`.
- Cloud execution and Telegram-facing service are in `maya/cloud.py`.
- Background work is managed by `maya/tasks/`, including task storage, agents,
  research, tools and execution.
- Agent profiles are Markdown files in `agents/`.
- Memory is implemented in `memory/` using JSON-oriented persistence and
  keyword-oriented retrieval.
- Model and voice provider abstractions exist under `providers/`.
- Android remote client exists under `android/`.

## Risks and follow-up
- Large modules such as `main.py`, `gui/window.py`, and `maya/cloud.py` need
  incremental responsibility review; avoid wholesale rewrites.
- Existing Agent Profiles and parallel background tasks do not by themselves
  establish collaborative multi-agent execution on one task.
- Self-evolution validation is not equivalent to a security sandbox.
- Web URL validation and DNS rebinding defenses require further review.
- Dashboard transport and Android cleartext settings require a dedicated security
  pass before broader remote exposure.
- Android Gradle builds, real-device tests, provider integration tests, and
  end-to-end voice/vision/desktop tests remain unverified unless separately run.

## M0 decision
Preserve the existing implementation and evolve it incrementally. Establish the
MAYA identity centrally, then improve the universal assistant core, memory,
orchestration, model routing, permissions, perception and device integration.
