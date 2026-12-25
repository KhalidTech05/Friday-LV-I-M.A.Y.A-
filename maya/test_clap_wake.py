"""Contract tests for MAYA's double-clap wake detector."""
import time
import numpy as np
from maya.clap_wake import ClapWakeDetector


def impulse_frame(seed=7):
    rng = np.random.default_rng(seed)
    frame = rng.normal(0.0, 0.004, 1024).astype(np.float32)
    frame[510:514] += np.array([0.45, -0.75, 0.62, -0.35], dtype=np.float32)
    return frame


def test_single_impulsive_noise_does_not_wake():
    detected = []
    detector = ClapWakeDetector(on_detect=lambda: detected.append(True))
    assert detector.feed(impulse_frame()) is False
    assert detected == []


def test_double_clap_pattern_wakes():
    detected = []
    detector = ClapWakeDetector(on_detect=lambda: detected.append(True))
    assert detector.feed(impulse_frame(7)) is False
    detector._clap_times.clear()
    detector._clap_times.append(time.monotonic() - 0.20)
    assert detector.feed(impulse_frame(8)) is True
    assert detected == [True]


def test_detector_ignores_silence():
    detected = []
    detector = ClapWakeDetector(on_detect=lambda: detected.append(True))
    assert detector.feed(np.zeros(1024, dtype=np.float32)) is False
    assert detected == []


def test_detector_ignores_steady_tone():
    detected = []
    detector = ClapWakeDetector(on_detect=lambda: detected.append(True))
    t = np.arange(1024, dtype=np.float32) / 16000.0
    frame = 0.16 * np.sin(2 * np.pi * 220 * t)
    assert detector.feed(frame) is False
    assert detected == []
