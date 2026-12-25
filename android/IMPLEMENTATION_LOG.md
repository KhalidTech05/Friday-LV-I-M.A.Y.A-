# Maya Android — Implementation Log

## Phase 9 — Native Android Gateway integration checkpoint

### Source review
- Confirmed this is the existing native Android application implemented with Kotlin and Android Views; no WebView is used.
- Preserved the submitted UI, pairing screen, conversation layout, settings page, native file picker, and existing HTTP/WebSocket endpoints.
- Confirmed pairing uses the existing `/auto-login` flow and stores the device token locally; reconnect authentication uses `/api/device-login`.

### Changes in this checkpoint
- Added a request to `/api/gateway/capabilities` after the WebSocket opens. When the endpoint advertises a supported command-length field, the app applies that limit before sending. Older desktop builds remain compatible through a local fallback.
- Added automatic WebSocket reconnection with bounded exponential backoff. When a device token exists, the app refreshes the short-lived session through `/api/device-login` before reopening the socket.
- Added lifecycle handling to cancel pending reconnect callbacks while the Activity is stopped and resume retrying when it returns to the foreground.
- Preserved the no-replay behavior: a command whose HTTP request fails is not automatically sent again.
- Updated README documentation.

### Validation
- Input archive passed `unzip -t` before modification.
- Android source and Gradle configuration were reviewed.
- A Gradle `:app:assembleDebug` attempt was made, but could not start because the environment could not resolve `services.gradle.org` to download the configured Gradle 8.9 distribution. This is an environment/network limitation; an APK build has **not** been verified.
- No physical Android device or Maya PC Gateway was available for end-to-end pairing, command delivery, WebSocket, or reconnection testing.

### Remaining acceptance tests
1. Run `:app:assembleDebug` in Android Studio with the configured Android SDK.
2. Pair using a fresh PC QR code and confirm device-token persistence across app restarts.
3. Confirm the app reads the Gateway capability response and rejects over-limit commands locally.
4. Confirm HTTP command validation and WebSocket event delivery against the same running PC Gateway.
5. Disable/re-enable Wi-Fi and stop/restart Maya on the PC; confirm automatic reconnection and that commands are not duplicated.
6. Verify file uploads and the updated UI on the physical phone.

## Phase 15 — Live Phone Microphone, Capabilities Handshake & Cleanup

### Added
- `android.permission.RECORD_AUDIO` in `AndroidManifest.xml` with runtime permission prompt on tap.
- Native **Mic toggle button** (`Glyph.MIC`) in the composer bar streaming 16 kHz mono 16-bit PCM (`audio/pcm`) binary WebSocket frames to `/ws/phone-audio?token=...` (matching `SEND_SAMPLE_RATE = 16000` in `main.py`).
- **Wake PC** action in the header overflow menu calling `POST /api/wake`.
- `GET /api/gateway/capabilities` route in `dashboard/server.py` advertising `max_command_length`, `phone_audio`, sample rate, channels, and format.

### Fixed / Completed
- Added `stopPhoneMic()` cleanup in `onStop()`, `onDestroy()`, and `forgetDevice()`, plus `cancelScheduledReconnect()` in `forgetDevice()`.
- Removed unused `C_BLUE` constant and bumped Android app version to `2.3.0` (`versionCode 5`).

### Removed (Cleanup)
- Removed generated build/IDE/cache artifacts (`app/build/`, `.gradle/`, `.kotlin/`, `.idea/`, `local.properties`) and unreferenced root duplicates (`Maya.ico.webp`, `Maya.png.webp`), reducing `android/` from 345 files to 44 clean source/resource files.

### Validation
- Kotlin source reviewed and brace/parenthesis balance verified (`0` imbalance).
- Python backend checked with `compileall` and existing unit tests.
- Gradle/Android SDK APK build was **not** run in this sandbox environment — rebuild in Android Studio (`Build APK(s)`) to install and test live mic streaming on device.
