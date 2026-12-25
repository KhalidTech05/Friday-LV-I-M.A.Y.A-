"""Local clap-pattern wake detector. Audio is processed locally and not transmitted."""
from __future__ import annotations

import time
from collections import deque


class ClapWakeDetector:
    """Require two clap-like broadband transients in a short pattern.

    A single loud impulse is not enough to wake MAYA. This double-clap
    confirmation helps reject arbitrary isolated noise.
    """
    def __init__(self, on_detect, cooldown: float = 1.2,
                 peak_threshold: float = 0.22, rms_threshold: float = 0.035,
                 pair_window: float = 0.65, min_pair_gap: float = 0.10):
        self._on_detect = on_detect
        self._cooldown = float(cooldown)
        self._peak_threshold = float(peak_threshold)
        self._rms_threshold = float(rms_threshold)
        self._pair_window = float(pair_window)
        self._min_pair_gap = float(min_pair_gap)
        self._last_detect = 0.0
        self._clap_times: deque[float] = deque(maxlen=4)

    def _is_clap_like(self, x, np) -> bool:
        peak = float(np.max(np.abs(x)))
        rms = float(np.sqrt(np.mean(x * x)))
        if peak < self._peak_threshold or rms < self._rms_threshold:
            return False
        crest = peak / max(rms, 1e-6)
        spectrum = np.abs(np.fft.rfft(x))
        freqs = np.fft.rfftfreq(x.size, 1.0 / 16000.0)
        total = float(spectrum.sum()) + 1e-6
        high_ratio = float(spectrum[freqs >= 2500].sum()) / total
        flatness = float(np.exp(np.mean(np.log(spectrum + 1e-8))) /
                         (np.mean(spectrum) + 1e-8))
        return crest >= 3.0 and high_ratio >= 0.38 and flatness >= 0.12

    def feed(self, frame) -> bool:
        try:
            import numpy as np
            x = np.asarray(frame, dtype=np.float32).reshape(-1)
            if x.size < 128:
                return False
            if float(np.max(np.abs(x))) > 2.0:
                x = x / 32768.0
            now = time.monotonic()
            while self._clap_times and now - self._clap_times[0] > self._pair_window:
                self._clap_times.popleft()
            if not self._is_clap_like(x, np):
                return False
            # Adjacent callback blocks from one impulse must not count twice.
            if self._clap_times and now - self._clap_times[-1] < self._min_pair_gap:
                return False
            self._clap_times.append(now)
            if len(self._clap_times) >= 2 and now - self._last_detect >= self._cooldown:
                self._last_detect = now
                self._clap_times.clear()
                self._on_detect()
                return True
        except Exception:
            return False
        return False

    def reset(self) -> None:
        self._last_detect = 0.0
        self._clap_times.clear()
