Maya / MAYA Remote Control firewall fix

Replace this file in the desktop application project:
  Friday-LV-I-M.A.Y.A-/dashboard/server.py

Then close every running Maya/J.A.R.V.I.S process and launch again using the desktop shortcut.
When opening Remote Control, accept the Windows elevation prompt if one appears.

This patch fixes:
1. Firewall BLOCK entries are (rule_name, executable_path) tuples; delete the
   actual rule_name rather than the full tuple representation.
2. Firewall rule checks can bypass the startup cache, so checks before and
   after the elevated repair read the current Windows Firewall state.

No VS Code process is required to launch the app. The desktop shortcut should
point directly to pythonw.exe and main.py, with the project folder as "Start in".
