# Technical Debt Register — Initial Baseline

This is a prioritised review list, not a claim that each item has been fully
reproduced or root-caused.

## High priority
- Establish automated CI and a reliable dependency-complete test environment.
- Add integration coverage for live, cloud and background-task prompt assembly.
- Verify Android Gradle build and WebView microphone/file attachment behavior.
- Review dashboard transport, Android cleartext settings, authentication and
  device pairing before broader network exposure.
- Harden self-evolution validation: import checks are not a security sandbox.
- Review URL validation for DNS rebinding and redirect edge cases.

## Medium priority
- Incrementally reduce responsibilities in large modules (`main.py`,
  `gui/window.py`, `maya/cloud.py`) without wholesale rewrites.
- Move JSON-oriented memory toward transactional SQLite + FTS5 while preserving
  and migrating existing data.
- Add true collaborative multi-agent execution; parallel independent tasks are
  not equivalent to agents collaborating on one task.
- Add structured observability for provider latency, retries, task lifecycle and
  tool outcomes.

## Compatibility debt
- Legacy `MayaUI` class/module names, Android package identifiers, deep links,
  OS task names, paths, persisted token keys and the pretrained `Hey Maya`
  wake-word model remain. Migrate only with compatibility and upgrade tests.
