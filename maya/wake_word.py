"""
Local, offline "Hey Maya" wake-word detection using the bundled microWakeWord
TFLite streaming model. Inference runs on a dedicated worker thread; the audio
callback only queues copied PCM frames.
"""
from __future__ import annotations

import importlib.util
import queue
import subprocess
import sys
import threading
from collections import deque
from pathlib import Path
from typing import Callable

WAKE_MODEL = "hey_maya"
WAKE_PHRASE = "Hey Maya"
MODEL_PATH = Path(__file__).resolve().parent.parent / "assets" / "wake_words" / "hey_maya-v1.tflite"
DEFAULT_THRESHOLD = 0.97
SAMPLE_RATE = 16000
MODEL_STRIDE = 3
SMOOTHING_WINDOW = 3
REFRACTORY_INFERENCES = 40
DIAGNOSTIC_INTERVAL = 100  # inference steps (~3 seconds); report score peak locally


def _runtime_available() -> bool:
    return (importlib.util.find_spec("ai_edge_litert") is not None
            or importlib.util.find_spec("tflite_runtime") is not None)


def is_installed() -> bool:
    """Return whether the TFLite interpreter and microfrontend are installed."""
    try:
        return _runtime_available() and importlib.util.find_spec("pymicro_features") is not None
    except Exception:
        return False


def is_ready() -> bool:
    """Model and runtime availability check without constructing an interpreter."""
    return bool(MODEL_PATH.is_file() and is_installed())


def install_and_download(logger: Callable[[str], None] = print,
                         notify: Callable[[str], None] | None = None) -> tuple[bool, str]:
    """Install the runtime/frontend dependencies; the model is bundled locally."""
    tell = notify or (lambda _msg: None)
    try:
        if not MODEL_PATH.is_file():
            return False, f"Bundled Hey Maya TFLite model is missing: {MODEL_PATH}"
        if not is_installed():
            logger("Wake word: installing TFLite runtime and microfrontend (one-time)…")
            tell("Wake word: installing TFLite runtime and microfrontend (one-time)…")
            # ai-edge-litert provides the interpreter on supported desktop builds.
            # pymicro-features provides the microWakeWord-compatible audio frontend.
            result = subprocess.run(
                [sys.executable, "-m", "pip", "install", "ai-edge-litert", "pymicro-features"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            if result.returncode != 0:
                tail = (result.stderr or result.stdout or "").strip().splitlines()[-1:] or [""]
                return False, f"dependency installation failed: {tail[0][:180]}"
        if not is_installed():
            return False, "Dependencies installed, but TFLite interpreter or microfrontend is still unavailable."
        # Construct a throwaway detector to verify model signature and runtime compatibility.
        try:
            _HeyMayaEngine(str(MODEL_PATH))
        except Exception as exc:
            return False, f"Hey Maya model validation failed: {exc}"
        logger("Wake word: Hey Maya model and runtime validated.")
        return True, "Hey Maya wake word installed and ready."
    except Exception as exc:
        return False, f"setup error: {exc}"


class _HeyMayaEngine:
    """microWakeWord streaming inference adapter for this model's [1,3,40] input."""

    def __init__(self, model_path: str):
        import numpy as np
        try:
            import ai_edge_litert.interpreter as tflite
            Interpreter = tflite.Interpreter
        except ImportError:
            try:
                import tflite_runtime.interpreter as tflite
                Interpreter = tflite.Interpreter
            except ImportError as exc:
                raise ImportError("Install ai-edge-litert or tflite-runtime.") from exc
        from pymicro_features import MicroFrontend

        self._np = np
        self._frontend = MicroFrontend()
        self._interpreter = Interpreter(model_path=model_path)
        self._interpreter.allocate_tensors()
        inp = self._interpreter.get_input_details()[0]
        out = self._interpreter.get_output_details()[0]
        if list(inp["shape"]) != [1, MODEL_STRIDE, 40] or inp["dtype"] != np.int8:
            raise ValueError(f"Unexpected input contract: shape={inp['shape']}, dtype={inp['dtype']}")
        if list(out["shape"]) != [1, 1]:
            raise ValueError(f"Unexpected output shape: {out['shape']}")
        self._input_index = inp["index"]
        self._output_index = out["index"]
        self._input_scale, self._input_zero = inp["quantization"]
        self._output_scale, self._output_zero = out["quantization"]
        self._feature_buffer: list = []
        self._probabilities: deque[float] = deque(maxlen=SMOOTHING_WINDOW)
        self._refractory = 0
        self._pcm_buffer = b""
        self._diagnostic_count = 0
        self._diagnostic_peak = 0.0
        self.diagnostic_snapshot: tuple[int, float] | None = None

    def process(self, pcm_bytes: bytes) -> bool:
        """Consume 16kHz mono int16 PCM bytes; return true for one wake event."""
        self._pcm_buffer += pcm_bytes
        frame_bytes = 160 * 2  # 10ms at 16kHz
        while len(self._pcm_buffer) >= frame_bytes:
            chunk, self._pcm_buffer = self._pcm_buffer[:frame_bytes], self._pcm_buffer[frame_bytes:]
            result = self._frontend.process_samples(chunk)
            features = getattr(result, "features", None)
            if features is None:
                continue
            arr = self._np.asarray(features, dtype=self._np.float32).reshape(-1)
            if arr.size != 40:
                continue
            self._feature_buffer.append(arr)
            if len(self._feature_buffer) < MODEL_STRIDE:
                continue
            stacked = self._np.stack(self._feature_buffer[-MODEL_STRIDE:]).reshape(1, MODEL_STRIDE, 40)
            self._feature_buffer.clear()
            quantized = self._np.clip(
                self._np.round(stacked / self._input_scale + self._input_zero), -128, 127
            ).astype(self._np.int8)
            self._interpreter.set_tensor(self._input_index, quantized)
            self._interpreter.invoke()
            raw = self._interpreter.get_tensor(self._output_index)
            probability = float(self._output_scale * (int(raw[0][0]) - self._output_zero))
            self._diagnostic_count += 1
            self._diagnostic_peak = max(self._diagnostic_peak, probability)
            if self._diagnostic_count >= DIAGNOSTIC_INTERVAL:
                self.diagnostic_snapshot = (self._diagnostic_count, self._diagnostic_peak)
                self._diagnostic_count = 0
                self._diagnostic_peak = 0.0
            if self._refractory > 0:
                self._refractory -= 1
                self._probabilities.clear()
                continue
            self._probabilities.append(probability)
            if len(self._probabilities) == SMOOTHING_WINDOW:
                if sum(self._probabilities) / len(self._probabilities) >= DEFAULT_THRESHOLD:
                    self._refractory = REFRACTORY_INFERENCES
                    self._probabilities.clear()
                    return True
        return False

    def reset(self) -> None:
        self._frontend.reset()
        self._feature_buffer.clear()
        self._probabilities.clear()
        self._refractory = 0
        self._pcm_buffer = b""
        self._diagnostic_count = 0
        self._diagnostic_peak = 0.0
        self.diagnostic_snapshot = None
        self._interpreter.allocate_tensors()


class WakeWordDetector:
    """Dedicated inference thread fed by the microphone callback."""

    def __init__(self, on_detect: Callable[[], None],
                 threshold: float = DEFAULT_THRESHOLD,
                 logger: Callable[[str], None] = print,
                 notify: Callable[[str], None] | None = None):
        self._on_detect = on_detect
        self._logger = logger
        self._notify = notify or (lambda _msg: None)
        self._queue: queue.Queue = queue.Queue(maxsize=50)
        self._thread: threading.Thread | None = None
        self._running = False
        self._engine: _HeyMayaEngine | None = None
        self._ready = False
        self._reset_pending = False

    def start(self) -> bool:
        if self._running:
            return True
        try:
            self._engine = _HeyMayaEngine(str(MODEL_PATH))
        except Exception as exc:
            self._logger(f"Wake word: could not load Hey Maya model — {exc}")
            self._notify("Wake word unavailable — use the WAKE NOW button.")
            self._engine = None
            return False
        self._running = True
        self._ready = True
        self._thread = threading.Thread(target=self._loop, daemon=True, name="WakeWordThread")
        self._thread.start()
        self._logger(f"Wake word: listening for '{WAKE_PHRASE}' (local TFLite model).")
        return True

    def stop(self) -> None:
        self._running = False
        try:
            self._queue.put_nowait(None)
        except Exception:
            pass
        self._engine = None
        self._ready = False

    @property
    def ready(self) -> bool:
        return self._ready

    def reset(self) -> None:
        self._reset_pending = True

    def feed(self, frame_int16) -> None:
        if not self._running:
            return
        try:
            data = frame_int16[:, 0].copy() if getattr(frame_int16, "ndim", 1) > 1 else frame_int16.copy()
            self._queue.put_nowait(data)
        except Exception:
            pass

    def _loop(self) -> None:
        while self._running:
            try:
                frame = self._queue.get()
                if frame is None or not self._running:
                    break
                if self._reset_pending:
                    self._reset_pending = False
                    if self._engine:
                        self._engine.reset()
                if self._engine and self._engine.process(frame.tobytes()):
                    self._drain()
                    self._engine.reset()
                    try:
                        self._on_detect()
                    except Exception as exc:
                        self._logger(f"Wake word: on_detect error — {exc}")
                if self._engine and self._engine.diagnostic_snapshot is not None:
                    count, peak = self._engine.diagnostic_snapshot
                    self._engine.diagnostic_snapshot = None
                    self._logger(f"Hey Maya custom-model diagnostic: {count} inference steps, peak score={peak:.4f}, threshold={DEFAULT_THRESHOLD:.2f}")
            except Exception as exc:
                self._logger(f"Wake word: inference error — {exc}")

    def _drain(self) -> None:
        try:
            while True:
                self._queue.get_nowait()
        except Exception:
            pass
