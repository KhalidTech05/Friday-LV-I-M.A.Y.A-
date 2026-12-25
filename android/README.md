# Maya Assistance — Native Android Remote

This project is the native Android companion for the existing desktop assistant.
The desktop assistant and its existing dashboard/server must be running on the PC
for remote chat and file uploads to work.

## Open and build

1. Open this `android` folder in Android Studio.
2. Let Gradle sync. The project uses Android Gradle Plugin 8.7.3, Gradle 8.9,
   Kotlin 2.0.21, Java 17 and Android SDK 35.
3. Connect an Android device (or emulator) and run the `app` configuration, or
   choose **Build → Build Bundle(s) / APK(s) → Build APK(s)**.
4. The debug APK is created at `app/build/outputs/apk/debug/app-debug.apk`.

## Connect Maya to the PC

1. Start the desktop assistant on Windows and open its **REMOTE CONTROL** panel.
2. Keep the phone and PC on the same reachable Wi-Fi/LAN.
3. Scan the QR code. It opens the installed app through the existing
   `mayaremote://connect` deep link. The app redeems the one-time `/auto-login`
   pairing URL and stores the device pairing token for reconnects.
4. If the PC uses its optional local HTTPS certificate, Maya shows its SHA-256
   fingerprint before trusting and pinning that exact certificate. Only approve
   a fingerprint when pairing with your own PC on a network you trust.

## Native features

- The UI is implemented with Android views; it does not embed the web dashboard
  in a WebView.
- **Conversation** expands to use the available screen area after the phone pairs
  with the PC. The header stays at the top and the text composer stays at the bottom.
- **Enter a text** and **Send** post commands to the existing `/api/command` endpoint.
- **File attachment** opens Android's native document picker and uploads selected
  files to the existing `/api/upload` endpoint. Multiple files can be selected.
- Chat messages/status are received through the existing `/ws` WebSocket.
- After the WebSocket connects, the app reads `/api/gateway/capabilities` and
  applies the advertised command-length limit when available. Older desktop
  builds remain compatible through a local fallback; the PC Gateway remains
  authoritative and validates every command.
- If the live socket drops, the app retries with bounded exponential backoff
  and refreshes the saved device session through `/api/device-login` when a
  device token is available. Commands are never automatically replayed.
- **Live Microphone** streams 16 kHz, mono, 16-bit PCM (`audio/pcm`) chunks over
  `/ws/phone-audio?token=...` to the PC Gateway (`_phone_audio_queue` → Gemini Live)
  after requesting the runtime `RECORD_AUDIO` permission.
- **Wake PC** (in the header overflow menu) calls `/api/wake` to wake the desktop assistant.

The app is a native remote client, not a replacement desktop runtime: the PC must
remain online and its existing Python maya/server must be running for remote
assistant operations. No Python core, dashboard, or backend source is modified
by this Android module.

## Network notes

- The existing dashboard currently pairs over its configured LAN URL (normally
  `http://<PC-LAN-IP>:8000/auto-login?...`).
- If file uploads return the server's `python-multipart` requirement message,
  install that dependency in the desktop environment as indicated by the server.
- Windows Firewall must allow the desktop remote-control server on the private
  LAN profile.
