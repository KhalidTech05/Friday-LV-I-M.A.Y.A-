# Hey Maya wake-word model asset

Maya bundles the custom `hey_maya-v1.tflite` model for local, offline wake-word detection.

- Format: microWakeWord streaming TFLite
- Input signature: `[1, 3, 40]` int8 (three 40-feature slices per inference)
- Audio: 16 kHz, mono, int16 PCM
- Model SHA-256: `e95b7a1df30e0619dfa1f72134b0153d49f825cf4e63e656aa79ec0208da61bd`

The app installs the TFLite interpreter and microfrontend dependencies on demand from the Wake Word settings UI. The audio stays on the local machine.

Model evaluation caveat: the upstream model card reports evaluation on synthetic speech rather than real-world recordings. Detection accuracy and false-trigger rate may differ with real voices and room conditions. The wake-word feature remains opt-in.

## Wake trigger selection

MAYA's Controls drawer offers two selectable local wake triggers:

- **Clap Wake — Main (default):** local broadband transient detection, intended to wake MAYA on a clap-like sound.
- **Hey Maya — Secondary:** the bundled custom TFLite phrase model, initialized only when selected.

The selected trigger is saved in `config/api_keys.json` as `wake_mode` (`clap` or `hey_maya`). The separate `wake_word_enabled` switch controls whether MAYA sleeps behind the selected trigger. Clap detection uses conservative transient-shape gates and a cooldown; real microphone/room testing is still required to measure false positives and missed claps.
