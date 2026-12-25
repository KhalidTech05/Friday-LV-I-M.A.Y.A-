# Test Strategy

## Phase 1 tests executed
- `python -m unittest maya.test_identity -v`: 4 tests passed.
- `python -m compileall -q .`: all Python files compiled successfully in the
  current Python 3.13 environment.

## Not verified in this delivery
- Full provider integration tests (dependency-complete environment required).
- Desktop GUI runtime and actual Gemini Live session.
- Cloud service integration against a configured server.
- Android Gradle build and physical-device tests.
- Wake-word detection on the user's microphone.

## Future test layers
1. Unit tests for identity, config migration, memory, task state and routing.
2. Prompt assembly tests for live, cloud, agents and tools.
3. Integration tests for provider fallback and multi-agent task execution.
4. Security tests for permissions, untrusted content, pairing and remote access.
5. Device tests for Windows, Android, browser, microphone, camera and screen.
6. Regression tests for existing workflows before every phase checkpoint.

## Phase 2 tests executed
- `python -m unittest maya.test_identity maya.assistant.test_runtime -v`:
  9 tests passed, including cloud Brain integration and compatibility contract.
- `python -m compileall -q .`: passed across the project in the current Python
  3.13 environment.
- Assistant package import smoke test: passed.
- Cloud deployment manifest coverage check for all four assistant package files:
  passed.
- Request classification smoke test: passed.

## Phase 2 not verified
- Live Gemini REST/Live model calls or provider fallback under real credentials.
- Active Telegram conversation on a deployed cloud service.
- Desktop live audio/session lifecycle with real microphone and speakers.
- Android Gradle build or physical-device behavior.
- Production load, latency, or concurrency benchmarks.
