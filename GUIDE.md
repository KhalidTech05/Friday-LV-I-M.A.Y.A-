# M.A.Y.A. AI Assistant: setup and user guide

## 1. Set up

1. Install Python 3.11, 3.12 or 3.13, and Git.
2. Download and start:
   ```bash
   git clone https://github.com/khalidox-05/Friday-LV-I-M.A.Y.A-.git
   cd Friday-LV-I-M.A.Y.A-
   python setup.py
   python main.py
   ```
3. Enter your Gemini API key on first launch. To run on local or other hosted models instead, use **Engine & Providers**.
4. Choose your microphone and speakers in the settings. The “Hey Maya” wake word is optional and is turned on there.
5. Optional: create the desktop shortcut from inside the app.

## 2. Tools

Ask in your own words; the assistant picks the tool.

| Area | Tools | What they do |
| --- | --- | --- |
| Apps and PC | `open_app`, `computer_settings`, `computer_control`, `desktop_control` | Open apps, volume and brightness, typing and clicking, wallpaper and desktop tidying |
| Files and code | `file_controller`, `file_processor`, `code_helper`, `dev_agent`, `undo` | Manage and analyze files, write and run code, reverse changes |
| Web and media | `web_search`, `browser_control`, `youtube_video`, `video_player`, `weather_report`, `flight_finder` | Search, browse, watch, check weather and flights |
| Screen and camera | `screen_process`, `close_camera` | Look at the screen or webcam |
| Messages and time | `send_message`, `reminder`, `routines`, `manage_monitor` | Send messages, set reminders, schedules and topic monitoring |
| Agent work | `background_tasks` | Research and long tasks while you keep talking |
| Memory | `save_memory`, `recall_memory` | Remember facts about you |
| System and safety | `system_status`, `security_scan`, `self_evolution` | PC metrics, read-only security audit, plugin drafting with your approval |
| Games | `game_updater` | Steam and Epic Games |

**Plugins:** `clipboard_tool`, `disk_cleanup`, `git_helper`, `media_control`, `network_check`, `news_briefing`, `password_generator`, `prayer_times`, `process_manager`, `qr_tool`, `quick_notes`, `translate_text`, `wake_on_lan`.

## 3. Interfaces

**Desktop views** (press `V` outside a text field to cycle):

- **Friday LV I:** the main HUD with all controls.
- **Spatial Glass:** a glass-style view.
- **Radar Starfield:** a starfield view with gauges and radar.

**HUD centrepieces** (change in the controls, `F3`): Maya hologram, animated face, scanner core, reactor core, voice orb, point-cloud face, neural net, info dashboard.

**Keys:** `F2` setup · `F3` controls · `F4` mute · `F11` full screen · `Esc` interrupt

**Phone and remote:** web dashboard, Android app (see the README) and an optional Telegram bot.

## 4. What changed from Mark LVII

This project is based on **Mark LVII by FatihMakes**, modified by **khalidTech**. The comparison is with that version, not with later releases.

| Change | Details |
| --- | --- |
| Name and look | M.A.Y.A. / Friday LV I, new icon; the `core/` package is now `maya/` |
| New views | Spatial Glass and Radar Starfield |
| New HUD styles | Voice orb, point-cloud face, neural net, info dashboard |
| Phone | Native Android remote app and Telegram bot |
| Voice | “Hey Maya” model, clap wake, voice interruption module |
| New tools | `security_scan`, `self_evolution` and the 13 plugins above |
| Internals | Assistant runtime, model router, knowledge ledger, team tasks, response cache, health check, tests |
| Safety | No auto-install of generated plugins, drafts are not executed before approval, HTTPS on by default, device sessions expire after 30 days, Android blocks plain HTTP |

## 5. Problems

- **A module is missing:** run `python setup.py` again.
- **The phone does not connect:** check that both devices are on the same Wi-Fi and allow the app through the firewall.
- **The browser warns about the certificate:** it is self-signed by your own PC. Compare the fingerprint before accepting.

## Credits

Based on work by [FatihMakes](https://github.com/FatihMakes/Mark-LVIII), modified by **khalidTech**. Licensed CC BY-NC 4.0 (non-commercial); see [LICENSE](LICENSE).
