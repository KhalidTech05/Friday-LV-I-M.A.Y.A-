# 🌸 M.A.Y.A. — Friday LV I
### A Cross-Platform Personal AI Assistant — By khalidTech

A voice assistant that hears, sees, speaks and controls your computer, with an Android app to reach it from your phone. Runs on Windows, macOS and Linux, on the Gemini Live API or on the engine you choose.

---

## ✨ Overview

M.A.Y.A. starts from **Mark LVII by FatihMakes** and adds what I wanted from my own assistant: it goes **with me on my phone**, it looks **the way I like**, it has **more tools**, and it **asks before it grows**.

---

## 🆕 What I Added

### 📱 On your phone
A native Android remote app with certificate pinning and file upload, and an optional Telegram bot.

### 🛰️ New looks
Two extra views, **Spatial Glass** and **Radar Starfield** (press `V`), and new HUD centrepieces: voice orb, point-cloud face, neural network and info dashboard. New icon and name.

### 🧩 13 plugins
Clipboard, disk cleanup, git helper, media control, network check, news briefing, password generator, prayer times, process manager, QR codes, quick notes, translation and Wake-on-LAN.

### 🛡️ Security scan and self-evolution
`security_scan` runs a read-only audit of a Windows PC. `self_evolution` drafts new plugins, and nothing is installed or run until you approve it.

### 🎙️ Voice
A “Hey Maya” wake-word model, clap to wake, and voice interruption.

### 🔒 Safer defaults
HTTPS dashboard, device sessions that expire after 30 days, and no plain HTTP from the Android app.

---

## 🚀 Capabilities

| Feature | Description |
|---|---|
| 🎙️ Real-time voice | Talk naturally and interrupt at any time |
| 🖥️ System control | Apps, volume, brightness, typing, clicking, wallpaper |
| 📂 Files and code | Manage and read files, write and run code, undo changes |
| 🌐 Web | Search, browser control, weather, flights, YouTube |
| 👁️ Vision | Reads your screen and camera |
| 🧵 Background tasks | Long work continues while you talk |
| 🔬 Deep research | Reports with sources, quotes checked against the page |
| 🗓️ Routines | Reminders and scheduled actions, with quiet hours |
| 🧠 Memory | Remembers what you tell it, stored on your PC |
| ⚠️ Confirmation | Sensitive actions wait for your click |
| 🔌 Your engine | Gemini, or local and hosted models |

---

## ⚡ Quick Start

```bash
git clone https://github.com/KhalidTech05/Friday-LV-I-M.A.Y.A-.git
cd Friday-LV-I-M.A.Y.A-
python setup.py
python main.py
```

**Android app:**

```powershell
cd android
.\gradlew.bat assembleDebug
```

The APK is in `android/app/build/outputs/apk/debug/`. Open **Remote Control** on the PC and scan the QR code.

**Telegram bot (optional):** put `BOT_TOKEN` and `ALLOWED_USER_ID` in `telegram_bot/.env`, then run `python telegram_bot/bot.py`.

---

## 📋 Requirements

| Requirement | Details |
|---|---|
| OS | Windows 10/11, macOS or Linux (X11 for full control) |
| Python | 3.11, 3.12 or 3.13 |
| Audio | Microphone and speakers |
| API key | Gemini, entered on first launch; not needed for a fully local setup |
| Android | Android 6.0 or newer; Android Studio to build |

---

## 🗂️ Project Structure

```
.
├── actions/                # Built-in tools
│   ├── background_monitor.py
│   ├── background_tasks.py
│   ├── browser_control.py
│   ├── code_helper.py
│   ├── computer_control.py
│   ├── computer_settings.py
│   ├── desktop.py
│   ├── dev_agent.py
│   ├── file_controller.py
│   ├── file_processor.py
│   ├── flight_finder.py
│   ├── game_updater.py
│   ├── open_app.py
│   ├── proactive.py
│   ├── reminder.py
│   ├── routines.py
│   ├── screen_processor.py
│   ├── security_scan.py
│   ├── self_evolution.py
│   ├── send_message.py
│   ├── system_monitor.py
│   ├── test_proactive.py
│   ├── test_security_scan.py
│   ├── test_self_evolution.py
│   ├── video_player.py
│   ├── weather_report.py
│   ├── web_search.py
│   └── youtube_video.py
├── agents/                 # Agent roles
│   ├── general.md
│   ├── researcher.md
│   └── team.md
├── android/                # Android remote app
│   ├── app/
│   │   ├── src/
│   │   │   └── main/
│   │   │       ├── java/
│   │   │       │   └── com/
│   │   │       │       └── maya/
│   │   │       │           └── remote/
│   │   │       │               └── MainActivity.kt
│   │   │       ├── res/
│   │   │       │   ├── drawable-v24/
│   │   │       │   │   └── ic_launcher_foreground.xml
│   │   │       │   ├── values/
│   │   │       │   │   ├── strings.xml
│   │   │       │   │   └── styles.xml
│   │   │       │   └── mipmap-*/ (app icons)
│   │   │       ├── AndroidManifest.xml
│   │   │       └── ic_launcher-playstore.png
│   │   └── build.gradle
│   ├── gradle/
│   │   └── wrapper/
│   │       ├── gradle-wrapper.jar
│   │       └── gradle-wrapper.properties
│   ├── .gitignore
│   ├── build.gradle
│   ├── gradle.properties
│   ├── gradlew
│   ├── gradlew.bat
│   ├── IMPLEMENTATION_LOG.md
│   ├── README.md
│   └── settings.gradle
├── assets/                 # Wake-word model
│   └── wake_words/
│       ├── hey_maya-v1.tflite
│       └── README.md
├── config/                 # Local settings and icon
│   ├── __init__.py
│   └── maya.ico
├── dashboard/              # Remote web dashboard
│   ├── static/
│   │   ├── app.html
│   │   ├── crypto-js.min.js
│   │   └── login.html
│   ├── __init__.py
│   └── server.py
├── docs/                   # Development notes
│   ├── roadmap/
│   │   ├── IDENTITY_MIGRATION_REPORT.md
│   │   ├── IMPLEMENTATION_LOG.md
│   │   ├── LEGACY_IDENTITY_AUDIT.md
│   │   ├── M0_AUDIT_REPORT.md
│   │   ├── MAYA_MASTER_ROADMAP.md
│   │   ├── MAYA_PRODUCT_REQUIREMENTS.md
│   │   ├── PHASE_1_CHANGELOG.md
│   │   ├── PHASE_1_IDENTITY_DESIGN.md
│   │   ├── PHASE_2_CHANGELOG.md
│   │   ├── PHASE_2_UNIVERSAL_ASSISTANT_CORE.md
│   │   ├── PHASE_3_CHANGELOG.md
│   │   ├── PHASE_3_SHARED_MEMORY_ENGINE.md
│   │   ├── PHASE_4_CHANGELOG.md
│   │   ├── PHASE_4_MULTI_AGENT_DESIGN.md
│   │   ├── PHASE_5_MODEL_ROUTER.md
│   │   ├── PHASE_6_TOOL_ACTION_ENGINE.md
│   │   ├── PHASE_7_RESEARCH_KNOWLEDGE.md
│   │   ├── TECHNICAL_DEBT.md
│   │   └── TEST_STRATEGY.md
│   └── FIREWALL_FIX.md
├── gui/                    # Desktop HUD
│   ├── assets/
│   │   └── maya_avatar.png
│   ├── __init__.py
│   ├── alt_views.py
│   ├── hud.py
│   ├── hud_dashboard.py
│   ├── hud_styles.py
│   ├── metrics.py
│   ├── overlays.py
│   ├── providers_panel.py
│   ├── reactor.py
│   ├── style.py
│   ├── theme.py
│   ├── widgets.py
│   └── window.py
├── maya/                   # Core
│   ├── actions/
│   │   ├── __init__.py
│   │   ├── policy.py
│   │   └── test_policy.py
│   ├── assistant/
│   │   ├── __init__.py
│   │   ├── contracts.py
│   │   ├── router.py
│   │   ├── runtime.py
│   │   └── test_runtime.py
│   ├── knowledge/
│   │   ├── __init__.py
│   │   ├── ledger.py
│   │   └── test_ledger.py
│   ├── modeling/
│   │   ├── __init__.py
│   │   ├── router.py
│   │   └── test_router.py
│   ├── routines/
│   │   ├── __init__.py
│   │   ├── desktop.py
│   │   ├── engine.py
│   │   └── rules.py
│   ├── tasks/
│   │   ├── __init__.py
│   │   ├── agents.py
│   │   ├── brain.py
│   │   ├── desktop.py
│   │   ├── engine.py
│   │   ├── research.py
│   │   ├── store.py
│   │   ├── team.py
│   │   ├── test_team.py
│   │   ├── tools.py
│   │   └── web.py
│   ├── __init__.py
│   ├── _smoke_harness.py
│   ├── action_loader.py
│   ├── appidentity.py
│   ├── audio_devices.py
│   ├── avatar.py
│   ├── avatar_mesh.py
│   ├── clap_wake.py
│   ├── cloud.py
│   ├── code_checks.py
│   ├── confirm.py
│   ├── echo.py
│   ├── face_model.obj
│   ├── gemini.py
│   ├── health_check.py
│   ├── hotkey.py
│   ├── identity.py
│   ├── installer.py
│   ├── lazyimport.py
│   ├── llm_client.py
│   ├── outcome.py
│   ├── platform_support.py
│   ├── plugin_loader.py
│   ├── prompt.txt
│   ├── response_cache.py
│   ├── screenact.py
│   ├── screenview.py
│   ├── secrets_store.py
│   ├── stt.py
│   ├── test_clap_wake.py
│   ├── test_identity.py
│   ├── test_phase13.py
│   ├── test_phase14.py
│   ├── test_voice_interrupt.py
│   ├── test_wake_word_contract.py
│   ├── tls.py
│   ├── tts.py
│   ├── undo.py
│   ├── viseme.py
│   ├── voice_interrupt.py
│   └── wake_word.py
├── memory/                 # Memory code
│   ├── __init__.py
│   ├── access.py
│   ├── config_manager.py
│   ├── memory_manager.py
│   ├── store.py
│   └── test_store.py
├── plugins/                # Drop-in tools
│   ├── __init__.py
│   ├── _template.py
│   ├── clipboard_tool.py
│   ├── disk_cleanup.py
│   ├── git_helper.py
│   ├── media_control.py
│   ├── network_check.py
│   ├── news_briefing.py
│   ├── password_generator.py
│   ├── prayer_times.py
│   ├── process_manager.py
│   ├── qr_tool.py
│   ├── quick_notes.py
│   ├── translate_text.py
│   └── wake_on_lan.py
├── providers/              # Speech, language and voice engines
│   ├── __init__.py
│   ├── _tests.py
│   ├── audio.py
│   ├── base.py
│   ├── engine_pipeline.py
│   ├── llm_openai.py
│   ├── registry.py
│   ├── schema.py
│   ├── stt_whisper.py
│   ├── tts_elevenlabs.py
│   ├── tts_piper.py
│   └── tts_system.py
├── telegram_bot/           # Telegram bot
│   └── bot.py
├── .gitignore
├── AGENTS.md
├── api_keys.example.json
├── GUIDE.md
├── LICENSE
├── main.py                 # Entry point
├── readme.md
├── requirements.txt
├── setup.py                # Dependency installer
└── ui.py                   # UI bootstrap
```

Local data (keys, memory databases, reports and certificates) is created on your PC and is not part of the repository.

## Privacy and safety

Keys and memory are stored locally. Requests to cloud models send data to that provider. Read the code of any plugin before approving it: approved plugins run with the same permissions as the app.

---

## 🔒 Your Data

Keys, memory and reports are stored on your PC in `config/` and `memory/`. Do not commit them. With Gemini or another hosted provider, your voice or text is sent to that provider.

📖 More: [setup and user guide](GUIDE.md)

---

## ⚠️ License and Credits

Personal and non-commercial use only. Licensed under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/); see [LICENSE](LICENSE).

Based on [Mark LVII by FatihMakes](https://github.com/FatihMakes/Mark-LVIII) ([YouTube](https://www.youtube.com/@FatihMakes)), modified by **khalidTech**.
Original work: Copyright © 2026 FatihMakes.