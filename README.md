# M.A.Y.A. — Friday LV I

> **A real-time, cross-platform voice AI assistant** that can hear, see, speak, run background tasks, control your computer, and stay reachable from your phone and Telegram — built on **PyQt6**, **Gemini Live API**, and an optional **local/OpenAI-compatible AI pipeline**.

**Repository:** [KhalidTech05/Friday-LV-I-M.A.Y.A-](https://github.com/KhalidTech05/Friday-LV-I-M.A.Y.A-)

**Platforms:** Windows · macOS · Linux · Android (remote companion) · Telegram  
**Setup & User Guide:** [GUIDE.md](./GUIDE.md)

**Attribution:** Modified and extended by **khalidTech**, based on original work by [FatihMakes](https://www.youtube.com/@FatihMakes) (Copyright © 2026 FatihMakes, CC BY-NC 4.0 — see [LICENSE](./LICENSE)).

## Table of Contents

 1. [Overview](#-overview)

 2. [System Architecture (Detailed Graph)](#-system-architecture-detailed-graph)

 3. [Command & Voice Lifecycle Graph](#-command--voice-lifecycle-graph)

 4. [Project Structure](#-project-structure)

 5. [Core Features & Subsystems](#-core-features--subsystems)

 6. [Complete Tools Catalog (Actions & Plugins)](#-complete-tools-catalog-actions--plugins)

 7. [Remote Control Ecosystem](#-remote-control-ecosystem)

 8. [Download & Installation Guide](#-download--installation-guide)

 9. [Configuration](#-configuration)

10. [Running M.A.Y.A.](#-running-maya)

11. [Optional Local AI & Wake Word Setup](#-optional-local-ai--wake-word-setup)

12. [Adding Your Own Plugin](#-adding-your-own-plugin)

13. [Testing](#-testing)

14. [Troubleshooting & Security Notes](#-troubleshooting--security-notes)

## 🌟 Overview

**M.A.Y.A. (Friday LV I)** is a modular desktop AI assistant designed to act as a real-time extension of your computer and daily workflow — without forcing you into a single cloud provider or subscription:

* **Two Interchangeable Voice Engines:**

  * **Gemini Live API (default):** Low-latency, bidirectional native audio streaming with 5 selectable voices and sliding-window context compression.

  * **Custom Local / Multi-Provider Pipeline (`providers/`):** Swap in **Whisper** (local CPU or API) for STT, **any OpenAI-compatible LLM** (Ollama, LM Studio, llama.cpp, vLLM, OpenAI, Groq, DeepSeek, Mistral, xAI, OpenRouter, Together), and **Piper** / **ElevenLabs** / **OS system voices** for TTS.

* **Persistent Background Work (`maya/tasks/`):** Hand off long-running research or multi-step jobs while the voice conversation continues. Work is checkpointed at every step, survives restarts, and cites verified saved sources.

* **Unified Routine & Proactive Engine (`maya/routines/`, `actions/proactive.py`):** One voice-managed scheduler for once, weekly, monthly, interval, startup, and idle-time triggers — with quiet hours and rate limits.

* **Command-Center Desktop HUD (`gui/`):** Built in PyQt6 with glass panels, live CPU/RAM/GPU/network gauges, transcript log, 3-D software-rendered reactor core, and an animated holographic avatar with formant/transcript lip-sync.

* **Safety & Verifiable Outcomes:** Irreversible actions (shutdown, restart, Wi-Fi, etc.) wait for a real button click that the model cannot forge (`maya/confirm.py`). Every tool returns observed state (`done` vs. `unverified`) instead of guessing. File and setting changes support Undo (`maya/undo.py`).

* **Multi-Device Remote Control:** Control your PC remotely through a **FastAPI Web Dashboard**, a **native Kotlin Android companion app**, or a **Telegram bot**.

## 🗺 System Architecture (Detailed Graph)

This diagram shows how every layer and folder in the repository connects at runtime:

```
flowchart TB
    subgraph Clients["User & Remote Clients"]
        USER["User (Mic / Speakers / Camera / Hotkey)"]
        HUD["Desktop HUD - PyQt6 Main Thread\n(ui.py + gui/*)"]
        WEB["Web Dashboard\n(dashboard/static/app.html)"]
        AND["Android Companion App\n(android/ - Kotlin Native)"]
        TG["Telegram Bot\n(telegram_bot/bot.py)"]
    end

    subgraph Triggers["Local Wake & Input Layer"]
        PTT["Push-to-Talk Hotkey\n(maya/hotkey.py - Ctrl+Space)"]
        CLAP["Clap Wake Detector\n(maya/clap_wake.py - Default)"]
        WW["Hey Maya Wake Word\n(maya/wake_word.py + assets/wake_words/hey_maya-v1.tflite)"]
        VAD["Voice Interrupt & Self-Echo Guard\n(maya/voice_interrupt.py + maya/echo.py)"]
        ADEV["Audio Device Manager\n(maya/audio_devices.py)"]
    end

    subgraph Runtime["Core Runtime (main.py - Asyncio Loop)"]
        CORE["Assistant Core & Intent Router\n(maya/assistant/runtime.py + router.py)"]
        GEM["Gemini Live & One-Shot Ladder\n(maya/gemini.py + maya/identity.py)"]
        PIPE["Optional Custom Pipeline\n(providers/engine_pipeline.py)"]
        GATE["FastAPI Remote Gateway\n(dashboard/server.py - REST + WebSocket)"]
    end

    subgraph Providers["Pluggable AI Providers (providers/)"]
        STT["STT: faster-whisper / API\n(providers/stt_whisper.py)"]
        LLM["LLM: Ollama / LM Studio / OpenAI / Groq / DeepSeek\n(providers/llm_openai.py)"]
        TTS["TTS: Piper / ElevenLabs / OS Voices\n(tts_piper.py, tts_elevenlabs.py, tts_system.py)"]
        SCHEMA["Tool Budget & Schema Adapter\n(providers/schema.py)"]
    end

    subgraph Safety["Safety, Policy & Verification"]
        POL["Action Policy & Permissions\n(maya/actions/policy.py)"]
        CONF["Human Confirmation Gate\n(maya/confirm.py)"]
        UNDO["Shared Undo Stack\n(maya/undo.py)"]
        OUT["Outcome Verification\n(maya/outcome.py)"]
        SEC["Secrets Store - OS Keyring + JSON\n(maya/secrets_store.py)"]
    end

    subgraph Tools["Auto-Discovered Tool Execution (Worker Threads)"]
        ALOAD["Action Loader\n(maya/action_loader.py)"]
        PLOAD["Plugin Loader\n(maya/plugin_loader.py)"]
        ACTIONS["20+ Built-in Actions\n(actions/*.py)"]
        PLUGINS["13 Drop-in Plugins\n(plugins/*.py)"]
        PERC["Screen & Webcam Vision\n(maya/screenview.py + maya/screenact.py)"]
    end

    subgraph AsyncSys["Background Intelligence"]
        TASKS["Background Task & Research Engine\n(maya/tasks/* + agents/*.md)"]
        ROUT["Routine Engine & Quiet Hours\n(maya/routines/*)"]
        PRO["Proactive Engine 3.0\n(actions/proactive.py)"]
        MON["System & Topic Monitors\n(system_monitor.py, background_monitor.py)"]
        EVOL["Safe Self-Evolution\n(actions/self_evolution.py)"]
    end

    subgraph Memory["Persistence & Knowledge"]
        MM["Memory Manager & Access Scope\n(memory/memory_manager.py + access.py)"]
        SQL["SQLite + FTS5 Store\n(memory/store.py)"]
        CACHE["Response Cache\n(maya/response_cache.py)"]
        LEDGER["Knowledge & Citation Ledger\n(maya/knowledge/ledger.py)"]
        CFG["Settings & API Keys\n(memory/config_manager.py)"]
    end

    %% Client connections
    USER --> ADEV
    USER --> PTT
    USER --> HUD
    ADEV --> CLAP
    ADEV --> WW
    ADEV --> VAD
    CLAP --> CORE
    WW --> CORE
    PTT --> CORE
    VAD --> CORE

    HUD <-->|"pyqtSignal (thread-safe)"| CORE
    WEB <-->|"/api/command, /api/upload, /ws"| GATE
    AND <-->|"/auto-login, /ws, /ws/phone-audio"| GATE
    GATE <--> CORE
    TG -->|"Shim player object"| ALOAD
    TG --> PLOAD

    %% Engine selection
    CORE --> GEM
    CORE --> PIPE
    PIPE --> STT
    PIPE --> LLM
    PIPE --> TTS
    PIPE --> SCHEMA

    %% Safety & Execution
    CORE --> ALOAD
    CORE --> PLOAD
    ALOAD --> POL
    PLOAD --> POL
    POL --> CONF
    CONF --> ACTIONS
    CONF --> PLUGINS
    ACTIONS --> OUT
    PLUGINS --> OUT
    ACTIONS --> UNDO
    ACTIONS --> PERC
    OUT --> CORE

    %% Background systems
    CORE --> TASKS
    CORE --> ROUT
    ROUT --> PRO
    PRO --> CORE
    MON --> HUD
    EVOL --> PLUGINS

    %% Memory connections
    CORE <--> MM
    MM <--> SQL
    TASKS <--> LEDGER
    GEM <--> CACHE
    CFG --> CORE
    SEC --> GEM
    SEC --> PIPE

```

## 🔄 Command & Voice Lifecycle Graph

How a single user request travels from input to verified speech/UI output:

```
sequenceDiagram
    actor User
    participant Input as Wake / PTT / Phone / Telegram
    participant Engine as Gemini Live or Custom Pipeline
    participant Policy as Policy & Confirm Gate
    participant Worker as Worker Thread (Action / Plugin)
    participant UI as PyQt6 HUD (Main Thread)
    participant Mem as SQLite Memory / Undo

    User->>Input: Speaks command or sends text
    Input->>Engine: Audio PCM / Text (+ optional Screen/Webcam frame)
    Engine->>Engine: Decide direct reply vs. tool call vs. background task

    alt Direct conversational reply
        Engine-->>UI: Stream transcript & viseme/lip-sync shapes
        Engine-->>User: Audio reply (Gemini Live / Piper / ElevenLabs / OS)
    else Tool call (Action or Plugin)
        Engine->>Policy: Request execution with arguments
        alt Consequential action (shutdown, restart, Wi-Fi...)
            Policy->>UI: Display real user confirmation dialog
            User->>UI: Clicks Approve / Deny
        end
        Policy->>Worker: Run tool on worker thread
        Worker->>Mem: Record undo snapshot / update state
        Worker->>UI: Thread-safe player.write_log() / show_content() / show_video()
        Worker-->>Engine: Return observed outcome (done / unverified / failed)
        Engine-->>User: Speak concise verified response
    else Long background task
        Engine->>Worker: Spawn checkpointed task (maya/tasks/)
        Engine-->>User: Immediate acknowledgment in user's language
        Worker->>Mem: Save evidence & citations to Knowledge Ledger
        Worker->>UI: Notify HUD & announce report when finished
    end

```

## 📂 Project Structure

```
Friday-LV-I-M.A.Y.A-/
├── main.py                      # App entry point, asyncio voice session, tool wiring
├── ui.py                        # MayaUI facade (thread-safe bridge to Qt main thread)
├── setup.py                     # One-time cross-platform installer (Python 3.11–3.13 + Playwright)
├── requirements.txt             # Cross-platform Python dependencies (OS markers built in)
├── .env.example                 # Example environment variables (Telegram bot)
├── api_keys.example.json        # Example configuration template
├── GUIDE.md                     # Setup & user guide
├── .github/                     # CI, security scans & Dependabot
│   ├── workflows/ci.yml         # Python 3.11–3.13 test matrix
│   ├── workflows/security.yml   # pip-audit & bandit checks
│   └── dependabot.yml           # Automated dependency updates
├── AGENTS.md                    # Developer/coding-agent rules & threading contract
├── LICENSE                      # CC BY-NC 4.0 license & attribution
│
├── actions/                     # Built-in tools, monitors & tests
│   ├── background_monitor.py    # User-configured topic watching
│   ├── background_tasks.py      # Launch/manage checkpointed background tasks
│   ├── browser_control.py       # Playwright browser automation
│   ├── code_helper.py           # Code reading, analysis & helper tool
│   ├── computer_control.py      # Mouse/keyboard/input automation
│   ├── computer_settings.py     # Volume, brightness, Wi-Fi, power, OS settings
│   ├── desktop.py               # Desktop window & shell control
│   ├── dev_agent.py             # Built-in autonomous coding agent (reads AGENTS.md)
│   ├── file_controller.py       # Safe file ops (create/move/rename/recoverable delete)
│   ├── file_processor.py        # Universal reader (PDF, DOCX, PPTX, text, tables)
│   ├── flight_finder.py         # Flight search tool
│   ├── game_updater.py          # Steam/game update automation
│   ├── open_app.py              # Launch apps with process-table verification
│   ├── proactive.py             # ProactiveEngine 3.0 (quiet hours, rate limits)
│   ├── reminder.py              # Cross-platform reminders & timers
│   ├── routines.py              # Voice-managed routine scheduler tool
│   ├── screen_processor.py      # Screen & webcam frame capture for vision
│   ├── security_scan.py         # Deep read-only local security scanner
│   ├── self_evolution.py        # Propose/validate/approve new plugins safely
│   ├── send_message.py          # Messaging automation helper
│   ├── system_monitor.py        # CPU/RAM/GPU threshold checks & voice alerts
│   ├── video_player.py          # HUD video playback (YouTube via yt-dlp, local, URL)
│   ├── weather_report.py        # Weather lookup tool
│   ├── web_search.py            # Web search (ddgs / duckduckgo-search fallback)
│   ├── youtube_video.py         # YouTube search, playback & transcript summaries
│   └── test_*.py                # Unit tests (proactive, security_scan, self_evolution)
│
├── plugins/                     # Drop-in single-file skills (auto-discovered at launch)
│   ├── _template.py             # Starter template for creating new plugins
│   ├── clipboard_tool.py        # Read, write, or clear clipboard
│   ├── disk_cleanup.py          # Check drive space & clean Temp/__pycache__/Recycle Bin
│   ├── git_helper.py            # Voice Git (status, log, diff, branch, pull, commit, push)
│   ├── media_control.py         # Play/pause, next, previous, media volume
│   ├── network_check.py         # Latency, DNS, local Ollama & ClamAV check
│   ├── news_briefing.py         # RSS headlines by topic
│   ├── password_generator.py    # Generate strong random password -> clipboard
│   ├── prayer_times.py          # Awqat as-salat for any city + next prayer
│   ├── process_manager.py       # Top RAM/CPU processes, Ollama model management
│   ├── qr_tool.py               # Offline QR generator (URL, text, Wi-Fi)
│   ├── quick_notes.py           # Local notes & to-do list (~/.maya/notes.json)
│   ├── translate_text.py        # Translate text to any language (incl. Darija)
│   └── wake_on_lan.py           # Wake another PC/NAS/server over LAN
│
├── maya/                        # Core engine & runtime subsystems
│   ├── action_loader.py         # Auto-discovers & dispatches actions/*.py
│   ├── plugin_loader.py         # Auto-discovers & dispatches plugins/*.py
│   ├── appidentity.py           # Running process/app identification
│   ├── audio_devices.py         # Mic & speaker enumeration & selection
│   ├── avatar.py & avatar_mesh.py # Software-rendered 3-D holographic head (+ face_model.obj)
│   ├── clap_wake.py             # Default double-clap wake detector (local)
│   ├── wake_word.py             # Optional "Hey Maya" microWakeWord TFLite engine
│   ├── voice_interrupt.py       # Local speech gate for barge-in interruption
│   ├── echo.py                  # Self-echo guard (drops assistant's own voice tail)
│   ├── hotkey.py                # Push-to-talk (Ctrl+Space)
│   ├── viseme.py                # Transcript + audio formant mouth-shape synthesis
│   ├── gemini.py                # Gemini Live & one-shot fallback model ladder
│   ├── llm_client.py            # Shared LLM helper client
│   ├── identity.py & prompt.txt # Canonical MAYA persona & system prompt
│   ├── confirm.py               # Unforgeable human confirmation gate
│   ├── undo.py                  # Shared undo stack for state-changing actions
│   ├── outcome.py               # Verified outcome wrapper (done / unverified)
│   ├── response_cache.py        # SQLite response cache & API usage tracker
│   ├── logging_utils.py         # Structured text/JSON logger helper
│   ├── secrets_store.py         # OS Keyring + JSON fallback secret storage
│   ├── health_check.py          # Zero-network startup health check
│   ├── screenview.py & screenact.py # OS-level screen inspection & interaction
│   ├── platform_support.py      # OS capability detection
│   ├── tls.py                   # Centralized HTTPS certifi trust roots
│   ├── lazyimport.py            # Zero-cost lazy module importing
│   ├── cloud.py                 # Optional remote server body
│   ├── code_checks.py           # Pre-write project checks for dev_agent
│   ├── stt.py & tts.py          # Legacy/fallback speech wrappers
│   ├── actions/policy.py        # Centralized action permission policy
│   ├── assistant/               # Contracts, intent router & universal runtime
│   ├── knowledge/ledger.py      # Source evidence & citation ledger
│   ├── modeling/router.py       # Hybrid model router (cost/latency/fallback)
│   ├── routines/                # Routine engine, rules & desktop bridge
│   └── tasks/                   # Checkpointed tasks, research pipeline & multi-agent team
│
├── providers/                   # Optional pluggable AI engine (never loaded unless enabled)
│   ├── engine_pipeline.py       # STT -> LLM -> TTS conversation loop
│   ├── llm_openai.py            # Any OpenAI-compatible server/API
│   ├── stt_whisper.py           # Local faster-whisper or transcription API
│   ├── tts_piper.py             # Offline neural Piper TTS (~50 languages)
│   ├── tts_elevenlabs.py        # Streaming multilingual ElevenLabs TTS
│   ├── tts_system.py            # OS native TTS (SAPI / say / espeak-ng)
│   ├── schema.py                # Tool declaration translation & trimming for small models
│   ├── audio.py, base.py, registry.py
│   └── _tests.py                # Self-tests for providers/
│
├── gui/                         # PyQt6 desktop interface package
│   ├── window.py                # MainWindow, layout columns, drawers, pyqtSignals
│   ├── hud.py                   # Center HUD (avatar/reactor, state line, waveform)
│   ├── hud_styles.py            # Alternate HUD centerpieces
│   ├── hud_dashboard.py         # Dashboard HUD view
│   ├── alt_views.py             # Alternate visual views
│   ├── reactor.py               # 3-D depth-cued software reactor core
│   ├── widgets.py               # Metric bars, activity log, file drop, camera preview
│   ├── overlays.py              # Setup, customise, plugins, confirm, audio, memory, remote
│   ├── providers_panel.py       # ENGINE & PROVIDERS configuration panel
│   ├── metrics.py               # Live CPU/RAM/GPU/network/temp telemetry
│   ├── theme.py & style.py      # Live re-theming palette & typography
│   └── assets/maya_avatar.png   # Avatar asset
│
├── memory/                      # Local persistence & access-scoped memory
│   ├── store.py                 # SQLite + FTS5 memory store
│   ├── memory_manager.py        # Recallable memory manager
│   ├── access.py                # Permission-scoped memory access policy
│   ├── config_manager.py        # Settings & config manager
│   └── test_store.py            # SQLite persistence & isolation tests
│
├── agents/                      # Markdown-defined internal specialist agents
│   ├── general.md
│   ├── researcher.md
│   └── team.md
│
├── dashboard/                   # Remote web control server (FastAPI)
│   ├── server.py                # REST + WebSocket server & device pairing
│   ├── test_dashboard_security.py # Auth, security_mode & AES-GCM tests
│   └── static/                  # app.html, login.html, crypto-js.min.js
│
├── android/                     # Native Kotlin Android companion app
│   ├── app/src/main/java/com/maya/remote/MainActivity.kt
│   ├── build.gradle & settings.gradle
│   └── README.md                # Dedicated Android build & pairing guide
│
├── telegram_bot/                # Optional Telegram remote interface
│   └── bot.py                   # Bot commands & action/plugin shim
│
├── assets/wake_words/           # Bundled microWakeWord asset
│   ├── hey_maya-v1.tflite       # Offline wake-word model
│   └── README.md                # Model spec & wake mode documentation
│
├── config/
│   ├── __init__.py
│   └── maya.ico                 # App icon
│
└── docs/                        # Architecture & phase documentation
    ├── FIREWALL_FIX.md
    └── roadmap/                 # M0–Phase 12+ design docs & changelogs

```

## 🧩 Core Features & Subsystems

| Subsystem | What It Does | 
| ----- | ----- | 
| **Real-Time Voice & Vision** | Native Gemini Live audio + screen/webcam vision feeds labeled by source; low-latency barge-in (`webrtcvad-wheels`) and self-echo guard. | 
| **Dual Wake Triggers** | **Clap Wake** (default, local transient detection) and optional **Hey Maya** (`hey_maya-v1.tflite`, offline, opt-in) plus global **Push-to-Talk (`Ctrl+Space`)**. | 
| **Pluggable AI Engines** | Zero-overhead `providers/` folder (not imported on default installs). Switch between Gemini Live and local/hosted **STT + LLM + TTS** right from the HUD. | 
| **Background Tasks & Research** | Multi-step tasks defined in `agents/*.md` (`general.md`, `researcher.md`, `team.md`). Checkpointed every step, resumed after restart, with verified citations stored in `maya/knowledge/ledger.py`. | 
| **Routines & Proactive Engine** | Voice-controlled schedules (once, weekly, monthly, interval, startup, idle) with quiet hours and rate limits (`maya/routines/`, `actions/proactive.py`). | 
| **Memory & Recall** | Unlimited SQLite + FTS5 recallable memory (`memory/store.py`) with scoped access policies (`memory/access.py`), plus an in-app Memory Viewer to inspect or delete facts. | 
| **Command-Center HUD** | PyQt6 software-rendered 3-D reactor core & holographic avatar with real lip-sync (\~50 shapes/sec from formants + transcript), live theming, and system telemetry gauges. | 
| **Safety & Security** | Unforgeable confirmation dialogs (`maya/confirm.py`), shared Undo stack (`maya/undo.py`), action policy (`maya/actions/policy.py`), OS Keyring secret storage (`maya/secrets_store.py`), and a deep read-only security scanner (`actions/security_scan.py`). | 
| **Safe Self-Evolution** | `actions/self_evolution.py` can draft, test, and stage new plugins — requiring user approval before activation. | 

## 🛠 Complete Tools Catalog (Actions & Plugins)

### Built-in Actions (`actions/*.py`)

| Tool / Module | Purpose | 
| ----- | ----- | 
| `open_app` | Launch desktop applications and verify via the OS process table | 
| `browser_control` | Automate web browsers using Playwright (Chromium/Firefox/WebKit) | 
| `computer_control` | Mouse movement, clicks, typing, and keyboard shortcuts (`pyautogui`) | 
| `computer_settings` | System volume, brightness, Wi-Fi, power actions (with confirmation gate) | 
| `desktop` (`desktop_control`) | Window management and desktop shell operations | 
| `file_controller` | Create, read, move, rename, and recoverably delete files (`send2trash`) | 
| `file_processor` | Parse PDF (`pdfplumber`/`PyPDF2`), DOCX (`python-docx`), PPTX (`python-pptx`), text | 
| `code_helper` | Read, inspect, and assist with code | 
| `dev_agent` | Autonomous multi-step coding agent that follows `AGENTS.md` | 
| `web_search` | Web search powered by `ddgs` (DuckDuckGo successor) | 
| `youtube_video` | Search YouTube, play videos, and fetch transcripts (`youtube-transcript-api`) | 
| `video_player` | Play YouTube streams (`yt-dlp`), local videos, or direct URLs inside the HUD | 
| `weather_report` | Current weather and forecast lookups | 
| `flight_finder` | Search flight options | 
| `reminder` | Set reminders and scheduled notifications | 
| `routines` | Create, edit, list, and delete automated voice routines | 
| `background_tasks` | Start, inspect, steer, finish, or stop long-running background tasks | 
| `game_updater` | Automate game updates (e.g., Steam dialogs) | 
| `send_message` | Send messages via configured integrations | 
| `security_scan` | Read-only local security scan & JSON/TXT reports | 
| `self_evolution` | Draft and propose new plugins safely for user approval | 
| `screen_processor` *(internal)* | Capture screen & webcam frames for multimodal vision | 
| `system_monitor` *(background)* | Monitor CPU/RAM/GPU metrics and trigger voice alerts | 
| `background_monitor` *(background)* | Monitor user-configured topics in the background | 
| `proactive` *(engine)* | ProactiveEngine 3.0 scheduler with quiet hours & rate limiting | 

### Built-in Drop-in Plugins (`plugins/*.py`)

| Plugin | Purpose | 
| ----- | ----- | 
| `clipboard_tool` | Read, write, or clear the system clipboard by voice | 
| `disk_cleanup` | Check drive free space and safely clean Temp, `__pycache__`, or Recycle Bin | 
| `git_helper` | Voice Git operations: `status`, `log`, `diff`, `branch`, `pull`, `commit`, `push` | 
| `media_control` | Play/pause, next, previous, and volume for active media | 
| `network_check` | One-shot check for internet latency, DNS, local Ollama, and ClamAV | 
| `news_briefing` | Fetch today's headlines by topic from public RSS feeds | 
| `password_generator` | Generate strong random passwords and copy to clipboard | 
| `prayer_times` | Awqat as-salat (prayer times) for any city, including next prayer countdown | 
| `process_manager` | Inspect top RAM/CPU processes, check/stop Ollama models, close processes safely | 
| `qr_tool` | Offline QR code generator for URLs, plain text, or Wi-Fi credentials | 
| `quick_notes` | Local voice notes & to-do list stored in `~/.maya/notes.json` | 
| `translate_text` | Translate text into any language, including **Darija** | 
| `wake_on_lan` | Wake another PC, NAS, or server on the LAN via magic packet | 

## 📱 Remote Control Ecosystem

### 1. FastAPI Web Dashboard (`dashboard/`)

* Serves a mobile-friendly web UI (`dashboard/static/app.html`) with login and device-token auth.

* **Endpoints:**

  * `GET /`, `GET /login`, `POST /login`, `GET /auto-login` (QR pairing)

  * `POST /api/command` — send assistant commands remotely

  * `POST /api/upload`, `GET /api/files`, `GET /uploads/{filename}` — upload & fetch files

  * `GET /api/gateway/capabilities` — advertised gateway limits & capabilities

  * `POST /api/device-login`, `POST /api/revoke-devices`, `POST /api/wake`

  * `WS /ws` — real-time chat/status stream

  * `WS /ws/phone-audio` — live 16 kHz mono 16-bit PCM microphone stream from phone to PC

### 2. Native Android Companion (`android/`)

* Written in **Kotlin 2.0.21** (Android Gradle Plugin 8.7.3, Gradle 8.9, Java 17, SDK 35) — **native views**, no WebView wrapper.

* Pairs via QR code (`mayaremote://connect` deep link) over LAN.

* Supports optional **local HTTPS certificate pinning** (displays SHA-256 fingerprint for approval).

* Features: Live Conversation, File Attachments (multi-select document picker), **Live Microphone streaming** (`/ws/phone-audio`), **Wake PC**, and bounded exponential-backoff reconnect.

* See [android/README.md](./android/README.md) for full build details.

### 3. Telegram Bot (`telegram_bot/bot.py`)

* Restricted strictly to your `ALLOWED_USER_ID` from `.env`.

* Supports natural-language chat messages plus quick commands:

  `/start`, `/mode`, `/tools`, `/ram`, `/stopollama`, `/net`, `/disk`, `/scan`, `/qr`.

## 📥 Download & Installation Guide

### Prerequisites

* **Python 3.11 – 3.13** (3.11 is the hard minimum; 3.13 is the highest tested version)

* **Git**

* **Free Gemini API Key** from [Google AI Studio](https://aistudio.google.com/) (or use your own local Ollama / OpenAI-compatible provider)

* *(Optional)* **Android Studio + Java 17 + Android SDK 35** if building the Android companion app

### Step 1 — Clone the Repository

```
git clone https://github.com/KhalidTech05/Friday-LV-I-M.A.Y.A-.git
cd Friday-LV-I-M.A.Y.A-

```

*(Alternatively, click **Code → Download ZIP** on GitHub and extract it.)*

### Step 2 — Create a Virtual Environment (Recommended)

**Windows (PowerShell):**

```
python -m venv .venv
.\.venv\Scripts\Activate.ps1

```

**macOS / Linux:**

```
python3 -m venv .venv
source .venv/bin/activate

```

### Step 3 — Run One-Time Setup

`setup.py` checks your Python version, installs OS-filtered packages from `requirements.txt`, installs Playwright browsers (`chromium` + `firefox`), and checks required assets:

```
python setup.py

```

*(On macOS, if you want Safari automation too: `python -m playwright install webkit`.)*

## ⚙ Configuration

### Desktop Config (`config/api_keys.json`)

You can enter your Gemini API key directly in the **Setup screen** on first launch, **or** copy the example file:

```
cp api_keys.example.json config/api_keys.json

```

Example structure (`api_keys.example.json`):

```
{
  "os_system": "windows",
  "local_only": false,
  "gemini_api_key": "",
  "assistant_name": "Maya",
  "user_name": "",
  "ui_color": "#f08dbb",
  "hud_style": "scan",
  "wake_word_enabled": true
}

```

> **Never commit `config/api_keys.json` to GitHub.** It is already ignored in `.gitignore`.
> All API key lookups go through `maya.secrets_store.get_api_key()` (OS Keyring → `config/api_keys.json` → optional env var).
> Optional structured logging: `MAYA_LOG_LEVEL=INFO|DEBUG|WARNING|ERROR` and `MAYA_LOG_FORMAT=text|json`.

### Telegram Bot Config (`.env`)

Only needed if you run `telegram_bot/bot.py`. Create a `.env` file in the project root:

```
BOT_TOKEN=your_telegram_bot_token
ALLOWED_USER_ID=your_numeric_telegram_user_id

```

## ▶ Running M.A.Y.A.

### Desktop Assistant (HUD + Voice)

```
python main.py

```

### Telegram Bot (Optional, separate terminal)

```
python telegram_bot/bot.py

```

### Android Companion App (Optional)

1. Open the `android/` folder in **Android Studio** and let Gradle sync.

2. Run on your Android device (or build `app/build/outputs/apk/debug/app-debug.apk`).

3. On your PC, start `python main.py`, open the **REMOTE CONTROL** panel, keep phone and PC on the same Wi-Fi/LAN, and scan the QR code.

## 🎛 Optional Local AI & Wake Word Setup

All of these are **opt-in** so fresh installs stay fast and lightweight:

| Feature | Install Command | Notes | 
| ----- | ----- | ----- | 
| **Local Speech Recognition (Whisper)** | `pip install faster-whisper` | Runs on CPU, no GPU/ffmpeg needed, \~50 languages (also one-click in **⚙ → ENGINE & PROVIDERS**) | 
| **Local Neural Voice (Piper)** | `pip install piper-tts` | Offline neural voices (\~60 MB/voice, \~50 languages, auto-matches spoken language) | 
| **Local "Hey Maya" Wake Word** | `pip install ai-edge-litert pymicro-features` | Uses bundled `assets/wake_words/hey_maya-v1.tflite`; can be installed from **⚙ → WAKE WORD** | 
| **CSV / Spreadsheet Analysis** | `pip install pandas` | Optional extra for `file_processor` | 
| **Audio Metadata / Conversion** | `pip install pydub` | Also requires `ffmpeg` on PATH | 
| **Keep YouTube Playback Working** | `pip install -U yt-dlp` | Deliberately unpinned in `requirements.txt` so it stays current | 

> **Local LLMs (Ollama / LM Studio / llama.cpp / vLLM)** and hosted APIs (OpenAI, Groq, DeepSeek, Mistral, xAI, OpenRouter) require **no extra packages** — they use `httpx`, which is already installed.

## 🧩 Adding Your Own Plugin

1. Copy `plugins/_template.py` to `plugins/my_tool.py` (no leading underscore).

2. Define `PLUGIN` metadata (`name`, `description`, `parameters`) and `def run(parameters: dict, player=None, session_memory=None) -> str`.

3. Follow the rules in [AGENTS.md](./AGENTS.md):

   * **Never touch PyQt widgets from a plugin** (plugins run on worker threads). Use thread-safe methods on `player` (`write_log`, `show_content`, `show_quiz`, `show_review`, `show_video`).

   * Return a short string for speech, catch exceptions (never raise), and keep `run()` fast.

   * Restart `main.py` — plugins are **auto-discovered automatically**.

## 🧪 Testing

The repo includes deterministic unit tests across subsystems:

```
python -m unittest \
  actions/test_proactive.py \
  actions/test_security_scan.py \
  actions/test_self_evolution.py \
  dashboard/test_dashboard_security.py \
  maya/test_identity.py \
  maya/test_clap_wake.py \
  maya/test_voice_interrupt.py \
  maya/test_wake_word_contract.py \
  maya/test_phase13.py \
  maya/test_phase14.py \
  maya/actions/test_policy.py \
  maya/assistant/test_runtime.py \
  maya/knowledge/test_ledger.py \
  maya/modeling/test_router.py \
  maya/tasks/test_team.py \
  memory/test_store.py

```

**CI & Automated Security:** `.github/workflows/ci.yml` runs syntax checks and the full 72-test suite on Python **3.11, 3.12, and 3.13**. `.github/workflows/security.yml` runs `pip-audit` and `bandit`, and `.github/dependabot.yml` tracks updates for `pip`, `github-actions`, and `gradle`.

---

## 🔧 Troubleshooting & Security Notes

* **Windows Firewall & Android/Web Pairing:** Allow Python / the remote-control server port (default `8000`) on your **Private** network profile. See [docs/FIREWALL_FIX.md](./docs/FIREWALL_FIX.md).

* **File upload returns `python-multipart` error:** Run `pip install python-multipart` in your active environment.

* **Linux OS actions (volume/brightness/reminders/URLs):** Install native tools via your package manager: `pulseaudio-utils` (`pactl`), `brightnessctl`, `systemd` or `at`, and `xdg-utils` (`xdg-open`).

* **`pywin32` shortcut warnings on Windows:** Run `python -m pip install --force-reinstall pywin32` followed by the `pywin32_postinstall.py -install` command shown by `setup.py`.

* **Keep secrets out of Git:** Never push `config/api_keys.json`, `.env`, `memory/long_term.json`, `memory/routines.json`, `memory/*.sqlite3`, or Android `build/` / `*.apk` files to a public repository. Always verify with `git status` before pushing.

<p align="center">
Built with ❤️ by <strong>khalidTech</strong> · <a href="https://github.com/KhalidTech05/Friday-LV-I-M.A.Y.A-">GitHub Repository</a>
</p>