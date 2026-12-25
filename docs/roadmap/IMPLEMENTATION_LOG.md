# Implementation Log

## Phase 1 — MAYA Identity & Female Personality System
- Added central identity module and shared personality prompt.
- Integrated personality instructions into live, cloud and background-task prompts.
- Fixed assistant display identity to MAYA while retaining legacy identifiers for
  compatibility.
- Updated agent profile framing and selected user-facing labels.
- Added Phase 1 design and changelog documentation.
- Validation results are recorded in the delivery notes; unrun runtime/device
  tests are explicitly not claimed.

## Phase 2 — Universal Assistant Core
- Added the interface-neutral assistant contracts, conservative request router,
  and bounded orchestration runtime under `maya/assistant/`.
- Routed cloud/Telegram `Brain.run()` through the shared runtime without changing
  the caller-facing `(text, turns)` contract.
- Included the new modules in cloud deployment and import checks.
- Expanded MAYA's shared operating policy with least-complex-path selection,
  bounded multi-step execution, permission boundaries and approval requirements.
- Validation: 9 unit/integration tests passed; `compileall` passed; assistant
  package import and cloud-manifest coverage checks passed.
- Not verified: live Gemini/provider calls, an active Telegram session, desktop
  Gemini Live streaming, Android build/device behavior, or end-to-end deployment.


## Phase 3 — Shared Memory Engine (2026-12-16)

- Implemented SQLite/FTS5 repository with one-time legacy JSON import.
- Preserved the legacy-shaped memory manager API and atomically refreshed JSON compatibility mirror.
- Added personal/shared/agent namespaces and allowlist policy primitives.
- Routed background-monitor writes through the repository facade.
- Stored bounded session summaries in a dedicated table.
- Added migration, search, scope, deletion, session, and access-policy tests.
- Validation: 18 selected unit tests passed; Python compileall passed; isolated memory-manager integration passed.
- Remaining: agent policy integration, UI migration, live Windows contention/backup tests, semantic retrieval, and real user-data upgrade test.


## Phase 4 — Multi-Agent Runtime

- Added opt-in `team` execution mode using a validated planner, up to two parallel specialists, isolated work folders, per-worker tool allowlists, task-record checkpoints, and one reviewer/synthesis pass.
- Added resume behavior for completed work packages and quota-wait recovery; user finish-now/cancel requests are handled.
- Applied isolated agent memory policies to background memory lookup and removed shared workspace tools from cloud team workers.
- Added cloud deployment manifest/import-check entries and the `team` cloud job option.
- Deterministic unit tests and regression suites pass. Live provider, desktop UI, and deployed cloud validation remain outstanding.

## 2026-12-16 — Phases 5–7
- Phase 5: added capability-aware model routing, bounded fallback, and circuit-breaker telemetry; kept current Live session path unchanged.
- Phase 6: added trusted action-policy/dispatcher primitives and optional runtime authorization hook; legacy action-specific controls remain active.
- Phase 7: added task-scoped evidence ledger and additive ResearchRunner indexing; legacy research logs remain compatible.
- Added deterministic tests and cloud manifest/import-check entries for new runtime modules.
- Validation scope: local unit tests, compile checks, manifest checks, archive integrity. No live cloud, model-provider, device, or end-to-end research run.
- Final local validation for this checkpoint: 41 unit tests passed; `compileall` passed; new runtime modules imported successfully; all 55 cloud manifest paths exist; cumulative ZIP integrity passed with `Maya/` as the sole archive root.


## Phase 8 — Voice and Perception (initial checkpoint, 2026-12-17)

- Added `maya/voice_interrupt.py` as a testable local voice-interruption gate, separate from the Hey Maya wake-word detector.
- Reduced interruption sensitivity: normalized mic threshold increased from 0.02 to 0.03 and VAD persistence requirement increased from two to three 64 ms callback blocks (~192 ms). EchoGuard fallback remains active when WebRTC VAD is unavailable.
- Updated `main.py` to use the gate. Hey Maya model, stride, and smoothing settings were left unchanged.
- Corrected the system-prompt path to `maya/prompt.txt` (the former `core/prompt.txt` path did not exist in this cumulative archive).
- Added unit coverage for threshold, persistence constants, VAD requirement, echo rejection, and fallback behavior.
- Validation: 50 Python tests passed.
- Not verified: live microphone interruption behavior, real acoustic echo conditions, webcam/screen capture end-to-end, and Windows Android/device acceptance. Phase 8 remains in progress.

## Clap Wake false-positive reduction checkpoint (2026-12-17)

- Replaced single-transient activation with a double-clap pattern: two qualifying clap-like broadband transients within 650 ms, separated by at least 100 ms.
- Tightened transient criteria using peak/RMS, crest factor (>=3.0), high-frequency spectral ratio (>=0.38), and spectral flatness (>=0.12).
- Added tests for rejecting a lone impulse and accepting a double-clap pattern, plus silence and tonal-noise rejection.
- Validation: 54 Python tests passed; compileall passed; ZIP integrity checked after packaging.
- Live microphone false-positive rate and actual clap sensitivity still require user-side testing; thresholds are an initial heuristic, not a trained clap classifier.

## Phase 10 — Unified UI & Dashboard (MARK LVIII HUD Redesign, 2026-12-19)

- Upgraded Maya PC desktop GUI to **MARK LVIII** matching the user-provided dark HUD concept:
  - `gui/theme.py`: Bumped `APP_VERSION` to `MARK LVIII`, set 16:9 default window geometry (`1360×765`), and updated palette to dark plum-obsidian (`#0D070F`) with neon pastel rose-pink (`#F2A0C2`), emerald status green (`#52DC88`), and crimson interrupt (`#EB5B70`).
  - `gui/widgets.py`: Redesigned `HoloPanel` (rounded dark cards with glowing L-shaped corner brackets and `| TITLE // CODE` headers), `RingGauge` (360° circular progress rings + compact `GPU`/`TEMP` mode), `StateChip` (`[ • IDLE ]` glowing pill), `HeaderBar`, `StatusStrip` (`PROTOCOL: LVIII • ENGINE: GEMINI LIVE`), `FileDropZone` (dashed `+ ATTACH FILE OR FOLDER` / `No file staged` box), `CommandFrame`, bracketed `IconButton`, `DataRow`, and inline monospace `LogWidget` (`[HH:MM:SS] TAG: ...`).
  - `gui/hud.py`: Replaced `scan` backdrop with clean dark architectural grid + corner reticle brackets, upgraded the concentric multi-ring glowing rose-pink reactor with centered `MAYA` / `CORE OUTPUT ACTIVE` / live state label, and removed duplicate bottom state/waveform in `scan` mode.
  - `gui/window.py`: Updated header (`MAYA // MARK LVIII`, `[ • IDLE ]`, live clock/date with subtle F2/F3/F11 icon controls), `SYSTEMS // LIVE` (2×2 gauges), `STATUS // WIN`, `TASKS // ROUTINES` (with clean `[ System Monitor ] ACTIVE` and `[ Background Routines ] IDLE` rows), `VOICE INTERFACE // LIVE` with interactive `[ IDLE ] [ LISTENING ] [ THINKING ] [ SPEAKING ]` state selector pills, `BRIEFING / NEWS // SYNC`, inline `[ SEND ]` button, and startup log entries.
- Preserved all existing callbacks, signals, drawers, overlays, camera/video/quiz panels, and the Android app untouched.
- Excluded personal `config/api_keys.json` from the packaged cumulative `Maya.zip`.
- Validation: `compileall` passed (0 errors), 41/41 Python unit tests passed, ZIP integrity verified. Live Windows PyQt6 visual inspection remains to be confirmed on the user's PC.

## Phase 11 — Configurable Proactive Intelligence (2026-12-19)

- Upgraded `actions/proactive.py` to **ProactiveEngine 3.0** while keeping full backward compatibility with `main.py` and `maya/routines/desktop.py`:
  - Added `ProactiveConfig` dataclass with configurable defaults (`enabled`, `min_silence_secs`, `check_cooldown`, `max_per_hour`, `quiet_hours_start/end`, `snooze_minutes`, `allow_high_urgency_in_quiet_hours`, `min_relevance`, `topic_cooldown_secs`, `max_backoff_multiplier`).
  - Added quiet-hours gating (including midnight wrap-around such as `23 → 7` and optional high-urgency override).
  - Added `pause()`, `resume()`, `snooze()`, `clear_snooze()`, hourly rate-limiting (`max_per_hour`), adaptive dismissal backoff (`record_dismissal()` / `record_engagement()`), per-topic deduplication and weighted signal scoring (`evaluate_signal()`), and `status()` snapshot for HUD/diagnostics.
  - Extended `build_prompt()` with optional `signals` context list while preserving existing rotating focuses and user-language rule.
- Added `actions/test_proactive.py` (8 deterministic unit tests covering silence/cooldown, quiet hours, high-urgency override, pause/resume/snooze, hourly rate limit, dismissal backoff, relevance/topic dedup, and status/prompt signals).
- Validation: `compileall` passed (0 errors), 41/41 core tests + 8/8 Phase 11 proactive tests passed (49 total), ZIP integrity verified. Live Gemini proactive audio/voice checks remain open.

## Phase 12 — Autonomous Safe Self-Evolution & Production Readiness (2026-12-19)

- Upgraded `actions/self_evolution.py` to support autonomous background evolution (`auto_safe` mode) per user request, while enforcing strict safety guardrails:
  - Added `memory/evolution/config.json` (`auto_mode: "auto_safe"`, `cycle_interval_secs: 1800`, `max_auto_installs_per_day: 3`, `auto_rollback_on_error: true`) and activated `memory/evolution/enabled.flag`.
  - Background cycle now automatically installs **only zero-error, zero-warning, isolated-import-tested plugins** into `plugins/`, with SHA-256 verification, backup manifest logging (`memory/evolution/backups/`), and automatic rollback on post-install failure.
  - Any draft with static warnings (network, subprocess, file deletion, etc.) is never auto-installed — it remains safely in `plugins_staging/` for manual review.
  - Added `auto_on`, `auto_off`, and `rollback` actions to `self_evolution` plus enhanced `status()` reporting.
  - Core folders (`actions/`, `maya/`, `config/`, `AGENTS.md`) remain protected and untouchable by self-evolution.
- Added `actions/test_self_evolution.py` (4 deterministic unit tests covering AST blocking/warning, clean auto-install + rollback, warning rejection + daily cap, and `auto_on`/`auto_off`/`status`).
- Validation: `compileall` passed (0 errors), 41/41 core tests + 8/8 Phase 11 + 4/4 Phase 12 = **53/53 tests passed**, ZIP integrity verified. Personal `config/api_keys.json` excluded from the archive.
- Remaining live verification on user's Windows PC: launch Maya with your own `config/api_keys.json` to inspect the MARK LVIII PyQt6 GUI and exercise live Gemini-powered proactive & self-evolution cycles.

## Phase 13 — Safety & Live Control Pack (2026-12-19)

- Added **Runtime Crash Isolation & Auto-Disable** in `maya/plugin_loader.py`:
  - Tracks consecutive runtime crashes per plugin (resets on success).
  - Auto-disables/quarantines a plugin after 2 consecutive crashes, hides it from tool declarations, logs/notifies the user, and keeps MAYA running.
  - Added `is_quarantined(name)` and `clear_quarantine(name)` helpers.
- Added **`maya/health_check.py`**: fast, zero-network local readiness check (`KEY`, `MEM`, `PLUGINS`, `PROACTIVE`, `EVO`) without ever leaking secrets.
- Updated `gui/window.py`:
  - Logs startup health check directly in `COMMUNICATIONS // LOG`.
  - Added live controls in the `CONTROLS` drawer: `EVOLUTION: AUTO_SAFE / DRAFT` toggle, `ROLLBACK AUTO-PLUGIN`, and `RUN HEALTH CHECK`.
- Added `maya/test_phase13.py` (2 deterministic tests covering crash isolation/quarantine and health check snapshot/formatting).
- Validation: `compileall` passed (0 errors), **55/55** Python unit tests passed (43 discovered + 12 in `actions/`), ZIP integrity verified. Personal `config/api_keys.json` excluded from the archive.

## Phase 14 — Hardening, Smart Cache & Proactive Controls (2026-12-19)

- Added **`maya/response_cache.py`**: zero-dependency SQLite response cache + API usage tracker (`hits`, `misses`, `hit_rate_pct`, `api_calls`, `api_errors`, TTL expiry, key normalization) to reduce bandwidth and latency on slow connections.
- Added **`maya/secrets_store.py`**: optional OS keyring wrapper (`Windows Credential Manager` / `macOS Keychain` / `Secret Service`) with graceful automatic fallback to `config/api_keys.json`.
- Updated `gui/window.py` (`CONTROLS [F3]` drawer):
  - Added `PROACTIVE: ON / PAUSED` toggle, `SNOOZE PROACTIVE 30M`, and `CACHE & API STATS` buttons.
- Branding updated in `gui/theme.py` to **`MAYA — Friday LV I`** (`PROTOCOL: LV I`).
- Added `maya/test_phase14.py` (2 deterministic tests covering cache hit/miss/TTL/stats and secrets_store JSON fallback + mocked keyring).
- Validation: `compileall` passed (0 errors), **57/57** Python unit tests passed (45 discovered + 12 in `actions/`), ZIP integrity verified. Personal `config/api_keys.json` excluded from the archive.
