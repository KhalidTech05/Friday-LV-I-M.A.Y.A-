"""gui/hud.py — The centre of the HUD: the avatar or the reactor core, the state line and the waveform.

Split out of ui.py in Friday LV I; behaviour unchanged."""
from __future__ import annotations

import json
import math
import os
import platform
import random
import subprocess
import sys
import threading
import time
from pathlib import Path

import psutil

from PyQt6.QtCore import (
    QEasingCurve, QLineF, QMimeData, QObject, QParallelAnimationGroup, QPointF,
    QPoint, QPropertyAnimation, QRect, QRectF, QSize, QSizeF, Qt, QTimer,
    QUrl, pyqtSignal,
)
from PyQt6.QtGui import (
    QBrush, QColor, QConicalGradient, QDragEnterEvent, QDropEvent, QFont,
    QFontDatabase, QKeySequence, QLinearGradient, QPainter, QPainterPath,
    QPen, QPixmap, QRadialGradient, QShortcut,
)
from PyQt6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QPushButton, QScrollArea, QSizePolicy, QSplitter,
    QGraphicsScene, QGraphicsView, QGraphicsPixmapItem,
    QStackedWidget, QTextEdit, QVBoxLayout, QWidget, QProgressBar, QSlider,
)

from gui.theme import (
    C,
    HoloAvatar,
    qcol,
)

from gui.style import blend, chamfer, px_font, with_alpha

try:
    from gui.reactor import Reactor3D
except Exception:      # pragma: no cover — the classic core still draws
    Reactor3D = None

try:                   # the four extra centrepieces (orb, cloud, neural, dashboard)
    from gui import hud_styles as _extra
except Exception:      # pragma: no cover — without them the old two still draw
    _extra = None


class HudCanvas(QWidget):
    def __init__(self, face_path: str, assistant_name: str = "MAYA", parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setMinimumSize(300, 300)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.muted    = False
        self.speaking = False
        self.state    = "INITIALISING"
        self._assistant_name = assistant_name

        # Maya's portrait is a bundled, transparent PNG drawn directly into the
        # live Voice Interface canvas. It is deliberately separate from the
        # camera/image viewer, so opening a file or camera never replaces it.
        self._maya_pixmap = QPixmap(str(Path(__file__).resolve().parent / "assets" / "maya_avatar.png"))
        self._maya_scaled = QPixmap()
        self._maya_scaled_size = None
        self._maya_phase = 0.0

        # The holographic head that fills the HUD. If it could not be imported
        # we fall back to the old glowing core so the panel is never empty.
        self._avatar = None
        if HoloAvatar is not None:
            try:
                self._avatar = HoloAvatar()
            except Exception:
                self._avatar = None

        # The reactor core in three dimensions (gui/reactor.py). The flat ring
        # stack it replaced is kept whole as _paint_core_classic, and it is
        # what draws if the model could not be built.
        self._reactor = None
        if Reactor3D is not None:
            try:
                self._reactor = Reactor3D()
            except Exception:
                self._reactor = None

        # Which centrepiece to draw. Read once here and changed live by the
        # settings toggle; the avatar object is kept either way so switching
        # back is instant and costs no reload.
        try:
            from memory.config_manager import get_hud_style
            self.hud_style = get_hud_style()
        except Exception:
            self.hud_style = "face"
        self._core_phase = 0.0
        self._extra_objs: dict = {}      # built on first use, kept for instant switching
        self._extra_failed: set = set()  # a style that raised once is never retried

        self._tick       = 0
        self._scale      = 1.0
        self._tgt_scale  = 1.0
        self._halo       = 55.0
        self._tgt_halo   = 55.0
        self._last_t     = time.time()
        self._step_t     = time.time()
        self._blink      = True
        self._blink_tick = 0

        # Rescaled-face cache: the smooth rescale is expensive, so we keep the
        # last result and only rebuild it when the (quantised) size changes.

        # Static grid-dot layer, pre-rendered once per size/theme into a pixmap
        # so paintEvent blits it in one call instead of thousands of drawPoint()s.
        self._grid_cache: QPixmap | None = None
        self._grid_key = None
        # Repaint throttle counter (idle frames drop to ~20 Hz — see _step()).
        self._paint_tick = 0

        # Live audio reactivity: _live_amp is written from the audio threads
        # (0.0–1.0), _amp_disp is the smoothed value the paint code reads.
        self._live_amp  = 0.0
        self._amp_disp  = 0.0
        # (frames, start_time, hop) posted by the playback thread — see
        # push_visemes(). None means "no schedule; use the plain level".
        self._visemes = None
        self._vis_i = None        # first schedule frame not yet handed to the mouth
        self._base_scale = 1.0    # slow "breathing" target; amp is added per-frame
        self._base_halo  = 55.0

        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._step)
        self._tmr.start(16)

    def glance(self, dx: float, dy: float, hold: float = 1.1) -> None:
        """Ask the avatar to look somewhere for a moment (see HoloAvatar.glance)."""
        try:
            if self._avatar is not None:
                self._avatar.glance(dx, dy, hold)
        except Exception:
            pass

    def push_visemes(self, frames, hop: float, at: float) -> None:
        """Thread-safe: hand over a schedule of (level, openness, width) frames.

        The playback thread writes up to 200 ms of audio in one go, so a single
        averaged level would only move the mouth five times a second — enough to
        flap, nowhere near enough to articulate. It instead posts the whole
        slice's worth of 20 ms frames here and `_step()` plays them out against
        the wall clock, in step with the audio going to the speakers.

        `at` is the wall-clock time this batch will *begin to sound*, which the
        caller tracks as a playback cursor. It is not the time of the call, and
        the difference is the whole point: `stream.write` returns once the buffer
        accepts the samples, so consecutive batches are handed over far faster
        than they play. Anchoring each one to "now" made every batch start while
        its predecessor was still sounding, so each schedule replaced the last
        after a couple of frames and the mouth only ever played the opening
        instant of every 200 ms — the reason it did not match the words.

        Successive batches are therefore *appended* into one continuous
        timeline, not swapped in. A paragraph is one schedule; the mouth stops
        falling into a gap at every chunk boundary and having to climb back out.
        """
        try:
            if not frames:
                return
            hop = max(1e-3, float(hop))
            at = float(at)
            new = list(frames)
            cur = self._visemes
            if cur is not None:
                old, t0, ohop = cur
                if abs(ohop - hop) < 1e-6:
                    # Where in the existing timeline does this batch land?
                    i = int(round((at - t0) / hop))
                    if 0 <= i <= len(old) + 1:
                        # Continues (or slightly overlaps) what is already
                        # queued: extend rather than restart. Drop whatever has
                        # already been played so the list cannot grow without
                        # bound over a long reply.
                        merged = old[:i] + new
                        played = int((time.time() - t0) / hop) - 2
                        if played > 60:
                            merged = merged[played:]
                            t0 += played * hop
                            if self._vis_i is not None:
                                self._vis_i = max(0, self._vis_i - played)
                        self._visemes = (merged, t0, hop)
                        return
            self._visemes = (new, at, hop)
            self._vis_i = None
        except Exception:
            pass

    def set_audio_level(self, level: float) -> None:
        """Thread-safe entry point for the audio threads. Stores the louder of
        the incoming level and the current value so brief gaps between chunks
        don't make the waveform stutter; _step() decays it back down."""
        try:
            lv = float(level)
        except (TypeError, ValueError):
            return
        if lv < 0.0:
            lv = 0.0
        elif lv > 1.0:
            lv = 1.0
        if lv > self._live_amp:
            self._live_amp = lv

    def _make_grid(self, W: int, H: int) -> QPixmap:
        """Pre-render the static backdrop — atmosphere, workshop floor, bokeh
        and the screen frame — once per size and theme, so paintEvent blits one
        pixmap instead of redrawing a scene every frame.

        The floor is a perspective grid receding to a horizon with two rows of
        lights along it, after the workshop the HUD is modelled on; the bokeh
        are out-of-focus lights, mostly cool with a few warm. The layout is
        seeded, so it is the same scene on every launch."""
        W, H = max(1, W), max(1, H)
        scanner = self.hud_style == "scan"
        scan_pri = QColor(C.PRI)
        scan_acc = QColor(C.ACC2)
        scan_bg = QColor(C.BG)
        pm = QPixmap(W, H)
        pm.fill(scan_bg)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx = W / 2

        cy = H / 2.0
        if scanner:
            # Friday LV I clean dark plum backdrop + subtle architectural grid
            g = QRadialGradient(cx, cy, max(W, H) * 0.56)
            g.setColorAt(0.0, blend(scan_pri, 0.14, scan_bg))
            g.setColorAt(0.42, blend(scan_pri, 0.045, scan_bg))
            g.setColorAt(1.0, scan_bg)
            p.fillRect(QRectF(0, 0, W, H), QBrush(g))
            p.setPen(QPen(with_alpha(scan_pri, 0.04), 1))
            step = 32
            for gx in range(0, W, step):
                p.drawLine(QLineF(gx, 0, gx, H))
            for gy in range(0, H, step):
                p.drawLine(QLineF(0, gy, W, gy))
            # Delicate inner corner reticle brackets
            m, arm = 12, 22
            p.setPen(QPen(with_alpha(scan_pri, 0.55), 1.3))
            for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
                x0 = m if sx > 0 else W - m
                y0 = m if sy > 0 else H - m
                p.drawLine(QLineF(x0, y0, x0 + sx * arm, y0))
                p.drawLine(QLineF(x0, y0, x0, y0 + sy * arm))
        else:
            g = QRadialGradient(cx, H * 0.42, max(W, H) * 0.62)
            g.setColorAt(0.0, blend(scan_pri, 0.10, scan_bg))
            g.setColorAt(0.55, blend(scan_pri, 0.035, scan_bg))
            g.setColorAt(1.0, scan_bg)
            p.fillRect(QRectF(0, 0, W, H), QBrush(g))

            hy, vy = H * 0.70, H * 0.52
            p.save()
            p.setClipRect(QRectF(0, hy, W, H - hy))
            for i in range(-14, 15):
                x = cx + i * W * 0.11
                p.setPen(QPen(blend(scan_pri, 0.10 * (1 - abs(i) / 16), scan_bg), 1))
                p.drawLine(QLineF(cx + (x - cx) * 0.05, vy, x, H))
            y, step = hy, 5.0
            while y < H:
                k = (y - hy) / max(1.0, H - hy)
                p.setPen(QPen(blend(scan_pri, 0.03 + 0.09 * k, scan_bg), 1))
                p.drawLine(QLineF(0, y, W, y))
                y += step
                step *= 1.28
            p.restore()
            lg = QLinearGradient(0, 0, W, 0)
            lg.setColorAt(0.0, with_alpha(scan_pri, 0.0))
            lg.setColorAt(0.5, with_alpha(scan_pri, 0.35))
            lg.setColorAt(1.0, with_alpha(scan_pri, 0.0))
            p.setPen(QPen(QBrush(lg), 1))
            p.drawLine(QLineF(0, hy, W, hy))

            m, cut, arm = 6, 16, 46
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(blend(scan_pri, 0.20, scan_bg), 1))
            p.drawPolygon(chamfer(QRectF(m, m, W - 2 * m, H - 2 * m), cut, ("tl", "tr", "br", "bl")))
            p.setPen(QPen(blend(scan_pri, 0.9, scan_bg), 1.8))
            for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
                x0 = m if sx > 0 else W - m
                y0 = m if sy > 0 else H - m
                p.drawLine(QLineF(x0, y0 + sy * (cut + arm), x0, y0 + sy * cut))
                p.drawLine(QLineF(x0, y0 + sy * cut, x0 + sx * cut, y0))
        p.end()
        return pm

    def _step(self):
        self._tick += 1
        now = time.time()

        # ── Live audio reactivity ────────────────────────────────────────────
        # A viseme schedule, if one is playing, gives both the level and the
        # mouth shape for this exact instant; otherwise fall back to the peak
        # level the audio threads pushed in.
        v_open = v_wide = v_level = None
        v_seq = None
        sched = self._visemes
        if sched is not None:
            frames, t0, hop = sched
            i = int((now - t0) / hop)
            if 0 <= i < len(frames):
                # Hand over *every* frame since the last tick, not just the one
                # under the cursor. This timer runs at 60 Hz but the paint is
                # throttled and the machine may be busy, so a tick can span two
                # or three 20 ms frames — and a consonant closure is only two
                # frames long. Sampling one and discarding the rest is how the
                # closures between words went missing.
                j = self._vis_i if self._vis_i is not None else i
                v_seq = frames[max(0, j):i + 1]
                self._vis_i = max(j, i + 1)
                v_level, v_open, v_wide = frames[i]
                if v_seq:
                    peak = max(f[0] for f in v_seq)
                    if peak > self._live_amp:
                        self._live_amp = peak
            elif i >= len(frames):
                self._visemes = None        # schedule spent
                self._vis_i = None

        # Audio threads push peaks into _live_amp; decay it toward silence so
        # gaps between chunks fade out instead of freezing, then smooth it.
        self._live_amp *= 0.86
        self._amp_disp += (self._live_amp - self._amp_disp) * 0.45
        amp = self._amp_disp

        # The avatar animates off the very same smoothed level the waveform
        # uses — one audio source, so the mouth can never drift out of sync.
        dt = now - self._step_t
        self._step_t = now
        # Integrated, not derived from absolute time: multiplying wall-clock by
        # a rate that changes with state jumps the rings the instant MAYA
        # starts talking. Same lesson the head's sway taught.
        self._core_phase += min(0.10, max(0.0, dt))
        self._maya_phase += min(0.10, max(0.0, dt))

        extra = self._extra_style()
        if extra is not None:
            try:
                if self.hud_style == "cloud":      # the cloud IS the avatar, drawn as points
                    self._avatar.step(dt, amp, speaking=self.speaking,
                                      muted=self.muted, state=self.state,
                                      v_open=v_open, v_wide=v_wide or 0.0,
                                      v_level=v_level, v_seq=v_seq,
                                      v_hop=(sched[2] if sched is not None else 0.02))
                think = self.state in ("THINKING", "PROCESSING")
                extra.step(dt, amp, speaking=self.speaking, thinking=think,
                           listening=(self.state == "LISTENING" and not self.speaking),
                           muted=self.muted)
            except Exception:
                self._extra_failed.add(self.hud_style)
        elif self._avatar is not None and self.hud_style == "face":
            self._avatar.step(dt, amp, speaking=self.speaking,
                              muted=self.muted, state=self.state,
                              v_open=v_open, v_wide=v_wide or 0.0,
                              v_level=v_level, v_seq=v_seq,
                              v_hop=(sched[2] if sched is not None else 0.02))
        else:
            if self._reactor is not None and self.hud_style not in ("scan", "maya"):
                self._reactor.step(dt, self.speaking,
                                   self.state in ("THINKING", "PROCESSING"), self.muted)
            # Fallback core: slow "breathing" base target, lifted by the level.
            if now - self._last_t > (0.12 if self.speaking else 0.5):
                if self.speaking:
                    self._base_scale = 1.03
                    self._base_halo  = 122.0
                elif self.muted:
                    self._base_scale = random.uniform(0.998, 1.002)
                    self._base_halo  = random.uniform(15, 28)
                else:
                    self._base_scale = random.uniform(1.001, 1.008)
                    self._base_halo  = random.uniform(48, 68)
                self._last_t = now

            if self.muted:
                self._tgt_scale, self._tgt_halo = self._base_scale, self._base_halo
            elif self.speaking:
                self._tgt_scale = self._base_scale + amp * 0.13
                self._tgt_halo  = self._base_halo  + amp * 95.0
            else:
                self._tgt_scale = self._base_scale + amp * 0.06
                self._tgt_halo  = self._base_halo  + amp * 75.0

            sp = 0.38 if self.speaking else (0.30 if amp > 0.02 else 0.15)
            self._scale += (self._tgt_scale - self._scale) * sp
            self._halo  += (self._tgt_halo  - self._halo)  * sp

        self._blink_tick += 1
        if self._blink_tick >= 38:
            self._blink = not self._blink
            self._blink_tick = 0
            _blinked = True
        else:
            _blinked = False

        # Repaint throttling — advancing the animation state above is cheap at
        # 60 Hz, but the paint is heavy. Active (speaking, audio, thinking) runs
        # at ~30 Hz, which is the frame rate animation has used for talking
        # characters forever and is indistinguishable here; idle drops to ~20 Hz
        # so a sleeping HUD stops pinning a CPU core. The visuals stay smooth
        # either way because the animation state keeps stepping at 60 Hz.
        self._paint_tick = (self._paint_tick + 1) % 6
        active = (self.speaking or amp > 0.02
                  or self.state in ("THINKING", "PROCESSING"))
        if _blinked or (self._paint_tick % 2 == 0 if active
                        else self._paint_tick % 3 == 0):
            # Nothing is on screen when the window is hidden or minimised, so
            # rendering the avatar into it is pure waste — and this app is meant
            # to sit running all day. The animation state above keeps stepping,
            # so it picks up mid-motion instead of snapping when you come back.
            if self._on_screen():
                self.update()

    def _extra_style(self):
        """The object for the current extra style (orb / cloud / neural /
        dashboard), or None when the style is face/core, cannot be built, or has
        failed — in which case the reactor core draws instead."""
        name = self.hud_style
        if _extra is None or name not in _extra.STYLE_NAMES or name in self._extra_failed:
            return None
        obj = self._extra_objs.get(name)
        if obj is None:
            try:
                obj = _extra.build(name, self._avatar)
            except Exception:
                obj = None
            if obj is None:
                self._extra_failed.add(name)
                return None
            self._extra_objs[name] = obj
        return obj

    def _state_colours(self):
        """(main, accent) for the current state — the same palette the head uses."""
        if self.muted:
            return qcol(C.MUTED_C), qcol(C.MUTED_C)
        main = qcol(C.PRI)
        if self.speaking:
            acc = qcol(C.ACC)
        elif self.state in ("THINKING", "PROCESSING"):
            acc = qcol(C.ACC2)
        elif self.state == "LISTENING":
            acc = qcol(C.GREEN)
        else:
            acc = qcol(C.PRI)
        return main, acc

    def _on_screen(self) -> bool:
        """True only when this canvas can actually be seen by the user."""
        try:
            if not self.isVisible():
                return False
            win = self.window()
            return not (win.isMinimized() or win.isHidden())
        except Exception:
            return True      # never let a visibility check stop the HUD drawing

    # ── reactor core ─────────────────────────────────────────────────────────
    # The centrepiece for anyone who did not want a face looking back at them.
    # Built from the same budget as the head — software QPainter, no GPU — and
    # from the same principle: everything on it means something. The rings turn
    # at a rate the state sets, the spectrum ring is the real audio level, and
    # the core brightens with the voice. Nothing here is decoration that moves
    # for its own sake, which is what made the old glowing orb feel dead.

    def _core_colours(self):
        if self.muted:
            return qcol(C.MUTED_C), qcol(C.MUTED_C)
        if self.speaking:
            return qcol(C.PRI), qcol(C.ACC)
        if self.state in ("THINKING", "PROCESSING"):
            return qcol(C.PRI), qcol(C.ACC2)
        if self.state == "LISTENING":
            return qcol(C.PRI), qcol(C.GREEN)
        return qcol(C.PRI), qcol(C.PRI_DIM)

    def _paint_core(self, p: QPainter, cx: float, cy: float, r: float,
                    W: float = 0.0, H: float = 0.0):
        """Draw the reactor core centred on (cx, cy) with core radius r.

        The 3-D model when it was built, the flat ring stack otherwise. Going
        back to the flat one for good is this method calling
        _paint_core_classic, which is kept whole for exactly that."""
        if self._reactor is None:
            return self._paint_core_classic(p, cx, cy, r, W, H)
        main, acc = self._core_colours()
        amp = self._amp_disp
        live = (self.speaking or amp > 0.04) and not self.muted
        self._reactor.paint(p, cx, cy, r, main, acc, qcol(C.WHITE), amp, live,
                            self._assistant_name or "")

    def _paint_core_classic(self, p: QPainter, cx: float, cy: float, r: float,
                            W: float = 0.0, H: float = 0.0, scanner: bool = False):
        """Draw the reactor at (cx, cy) with outer radius r, using the whole
        canvas (W x H) for the marks that frame it."""
        main, acc = self._core_colours()
        bg = qcol(C.BG)
        if scanner:
            main = QColor(C.PRI)
            if self.muted:
                acc = QColor(C.MUTED_C)
            elif self.speaking:
                acc = QColor(C.WHITE)
            elif self.state in ("THINKING", "PROCESSING"):
                acc = QColor(C.ACC)
            else:
                acc = QColor(C.ACC2)
            bg = QColor(C.BG)
        amp = self._amp_disp
        t = self._core_phase
        live = (self.speaking or amp > 0.04) and not self.muted

        def blend(col: QColor, a: float) -> QColor:
            """Pre-mix onto the background instead of asking Qt to composite.
            The raster engine's opaque path is several times faster than its
            translucent one, and everything here is a line or an arc."""
            k = max(0.0, min(1.0, a))
            return QColor(int(bg.red()   + (col.red()   - bg.red())   * k),
                          int(bg.green() + (col.green() - bg.green()) * k),
                          int(bg.blue()  + (col.blue()  - bg.blue())  * k))

        p.setBrush(Qt.BrushStyle.NoBrush)

        # 1. The atmosphere. One radial gradient doing what a stack of discs did
        #    badly: a wide, soft body of light that gives the thing presence
        #    before any detail is read. This single element decides whether the
        #    HUD looks vast or looks small, so it is drawn first and drawn big.
        # Concentrated rather than spread: a gradient reaching the outer rim
        # washes the whole disc a flat dim blue and reads as fog. Ending it at
        # two thirds leaves it a body of light with somewhere to fall off to,
        # which is what makes it look lit rather than tinted.
        lift = 1.0 + 0.55 * amp + (0.18 if self.speaking else 0.0)
        p.setPen(Qt.PenStyle.NoPen)
        for gr, a0, a1 in ((r * 0.70, 0.30, 0.0), (r * 0.34, 0.34, 0.0)):
            g = QRadialGradient(cx, cy, gr)
            g.setColorAt(0.00, blend(main, min(0.95, a0 * lift)))
            g.setColorAt(0.45, blend(main, min(0.95, a0 * lift * 0.52)))
            g.setColorAt(0.78, blend(main, min(0.95, a0 * lift * 0.18)))
            g.setColorAt(1.00, blend(main, a1))
            p.setBrush(QBrush(g))
            p.drawEllipse(QRectF(cx - gr, cy - gr, gr * 2, gr * 2))
        p.setBrush(Qt.BrushStyle.NoBrush)

        # 2. Frame marks at the corners of the whole canvas, not of the circle.
        #    They are what set the scale: the eye reads the reactor as filling
        #    the room rather than sitting in the middle of it.
        if W > 40 and H > 40:
            m, arm = min(W, H) * 0.035, min(W, H) * 0.055
            p.setPen(QPen(blend(main, 0.45), 1.4))
            for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
                x = cx + sx * (W / 2 - m)
                y = cy + sy * (H / 2 - m)
                p.drawLine(QLineF(x, y, x - sx * arm, y))
                p.drawLine(QLineF(x, y, x, y - sy * arm))

        # 3. Crosshair across the full canvas, broken around the core so it
        #    frames the reactor rather than crossing it.
        p.setPen(QPen(blend(main, 0.16), 1))
        gap = r * 0.62
        if W > 40:
            p.drawLine(QLineF(cx - W / 2, cy, cx - gap, cy))
            p.drawLine(QLineF(cx + gap, cy, cx + W / 2, cy))
        if H > 40:
            p.drawLine(QLineF(cx, cy - H / 2, cx, cy - gap))
            p.drawLine(QLineF(cx, cy + gap, cx, cy + H / 2))

        # 4. Two thin outer circles. Sparse on purpose — a dense ring reads as a
        #    grey band at this size, and restraint is what made the original
        #    look expensive.
        for rr, a in ((1.00, 0.34), (0.93, 0.16)):
            rad = r * rr
            p.setPen(QPen(blend(main, a), 1))
            p.drawEllipse(QRectF(cx - rad, cy - rad, rad * 2, rad * 2))

        # 5. Long, sparse graduations: 24 majors reaching well in from the rim,
        #    with shorter minors between them.
        major, minor = [], []
        for i in range(72):
            a = math.radians(i * 5.0)
            ca, sa = math.cos(a), math.sin(a)
            if i % 3 == 0:
                major.append(QLineF(cx + ca * r * 0.885, cy + sa * r * 0.885,
                                    cx + ca * r * 0.985, cy + sa * r * 0.985))
            else:
                minor.append(QLineF(cx + ca * r * 0.945, cy + sa * r * 0.945,
                                    cx + ca * r * 0.985, cy + sa * r * 0.985))
        p.setPen(QPen(blend(main, 0.42), 1.3))
        p.drawLines(major)
        p.setPen(QPen(blend(main, 0.18), 1))
        p.drawLines(minor)

        # 6. Sweeping glowing concentric arcs (Friday LV I Reactor).
        rate = 1.0 + (2.0 if self.state in ("THINKING", "PROCESSING") else 0.0) \
                   + (1.3 if self.speaking else 0.0)
        for k, (rr, span, count, dirn, col, a, wid) in enumerate((
                (0.955, 118, 2, +1, main, 0.85, 2.8),
                (0.875, 42,  5, -1, acc,  0.55, 1.5),
                (0.805, 108, 2, +1, main, 0.72, 3.8),
                (0.730, 56,  4, -1, acc,  0.60, 2.0),
                (0.655, 134, 2, +1, main, 0.82, 4.4),
                (0.585, 28,  8, -1, acc,  0.48, 2.2))):
            rad = r * rr
            box = QRectF(cx - rad, cy - rad, rad * 2, rad * 2)
            base = (t * rate * (8 + k * 5) * dirn) % 360.0
            if scanner:
                gpen = QPen(with_alpha(col, a * 0.28), wid + 5.0)
                gpen.setCapStyle(Qt.PenCapStyle.FlatCap)
                p.setPen(gpen)
                for sgm in range(count):
                    p.drawArc(box, int((base + sgm * (360.0 / count)) * 16),
                              int(span * 16))
            pen = QPen(blend(col, a), wid)
            pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            p.setPen(pen)
            for sgm in range(count):
                p.drawArc(box, int((base + sgm * (360.0 / count)) * 16),
                          int(span * 16))

        # 7. Crisp inner dashed / ticked ring reacting to voice level.
        n = 72
        ring = r * 0.515
        spikes = []
        for i in range(n):
            a = math.radians(i * (360.0 / n) + t * 4.0)
            ca, sa = math.cos(a), math.sin(a)
            wob = 0.5 + 0.5 * math.sin(t * 2.5 + i * 0.48)
            idle = 0.020 + 0.012 * math.sin(t * 1.1 + i * 0.7)
            h = r * (idle + (amp * 0.16 * wob if live else 0.0))
            spikes.append(QLineF(cx + ca * ring, cy + sa * ring,
                                 cx + ca * (ring + h), cy + sa * (ring + h)))
        p.setPen(QPen(blend(acc if live else main, 0.48 + 0.42 * amp), 1.4))
        p.drawLines(spikes)

        # 8. Double core ring framing MAYA.
        inner = r * 0.465
        p.setPen(QPen(with_alpha(main, 0.24), 6.0))
        p.drawEllipse(QRectF(cx - inner, cy - inner, inner * 2, inner * 2))
        p.setPen(QPen(blend(acc, 0.70 + 0.28 * amp), 1.6))
        p.drawEllipse(QRectF(cx - inner, cy - inner, inner * 2, inner * 2))
        p.setPen(QPen(blend(main, 0.35), 1.0))
        p.drawEllipse(QRectF(cx - inner * 0.88, cy - inner * 0.88, inner * 1.76, inner * 1.76))

        # 9. Centered MAYA title, CORE OUTPUT ACTIVE, and live state label.
        name = self._assistant_name or "MAYA"
        if name:
            space = max(2.0, r * 0.026)
            fsz = max(12, int(min(r * 0.17,
                                  (inner * 1.65) / max(1, len(name)) * 1.45 - space)))
            f = px_font(fsz * 1.38, QFont.Weight.Bold)
            f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, space)
            p.setFont(f)
            p.setPen(QPen(blend(qcol(C.WHITE), 0.88 + 0.12 * min(1.0, amp * 2)), 1))
            name_y = cy - fsz * 1.10 if scanner else cy - fsz
            p.drawText(QRectF(cx - inner, name_y, inner * 2, fsz * 1.6),
                       Qt.AlignmentFlag.AlignCenter, name)
        if scanner:
            sub_font = px_font(max(7, int(r * 0.052)), QFont.Weight.DemiBold, mono=True, spacing=1.3)
            p.setFont(sub_font)
            p.setPen(QPen(blend(acc, 0.82), 1))
            p.drawText(QRectF(cx - inner, cy + r * 0.05, inner * 2, r * 0.12),
                       Qt.AlignmentFlag.AlignCenter, "CORE OUTPUT ACTIVE")
            state_lbl = "MUTED" if self.muted else str(self.state or "IDLE").upper()
            if state_lbl == "INITIALISING":
                state_lbl = "IDLE"
            st_col = qcol(C.RED) if self.muted else qcol(C.TEXT_MED)
            p.setFont(px_font(max(7, int(r * 0.056)), QFont.Weight.DemiBold, mono=True, spacing=1.8))
            p.setPen(QPen(st_col, 1))
            p.drawText(QRectF(cx - inner, cy + r * 0.17, inner * 2, r * 0.12),
                       Qt.AlignmentFlag.AlignCenter, state_lbl)

    def _paint_maya_avatar(self, p: QPainter, cx: float, sy: float,
                           band_t: float, band_h: float, W: float, H: float) -> bool:
        """Draw Maya's bundled holographic portrait in the live voice panel.

        The portrait remains a real image rather than a substitute generated
        face mesh. Its aura breathes and brightens with the same live audio
        envelope as the waveform, while the rings provide a restrained HUD
        hologram treatment. Lip movement is not fabricated from a still image.
        """
        source = self._maya_pixmap
        if source.isNull():
            return False

        aspect = source.width() / max(1.0, float(source.height()))
        target_h = max(120.0, min(band_h * 1.07, H * 0.88))
        target_w = target_h * aspect
        max_w = W * 0.60
        if target_w > max_w:
            target_w = max_w
            target_h = target_w / max(0.1, aspect)

        base_w, base_h = max(1, int(round(target_w))), max(1, int(round(target_h)))
        size_key = (base_w, base_h, source.cacheKey())
        if self._maya_scaled.isNull() or self._maya_scaled_size != size_key:
            self._maya_scaled = source.scaled(
                base_w, base_h,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self._maya_scaled_size = size_key

        # Small breathing motion + audio-driven emphasis. The image itself is
        # not distorted enough to look like it is bouncing around the panel.
        amp = 0.0 if self.muted else max(0.0, min(1.0, self._amp_disp))
        breathe = 1.0 + 0.006 * math.sin(self._maya_phase * 1.25)
        pulse = breathe + 0.018 * amp + (0.006 if self.speaking else 0.0)
        draw_w, draw_h = target_w * pulse, target_h * pulse
        bottom = sy - 7.0
        top = bottom - draw_h
        dest = QRectF(cx - draw_w / 2.0, top, draw_w, draw_h)
        face_cy = top + draw_h * 0.43

        # Rose halo behind the hologram; it expands slightly with the voice.
        halo_r = max(draw_w * 0.88, draw_h * 0.58) * (1.0 + amp * 0.035)
        halo = QRadialGradient(cx, face_cy, halo_r)
        halo.setColorAt(0.0, with_alpha(C.PRI, 0.18 + amp * 0.09))
        halo.setColorAt(0.48, with_alpha(C.PRI_DIM, 0.095 + amp * 0.045))
        halo.setColorAt(1.0, with_alpha(C.PRI, 0.0))
        p.save()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(halo))
        p.drawEllipse(QRectF(cx - halo_r, face_cy - halo_r,
                             halo_r * 2.0, halo_r * 2.0))

        # Fine orbital ellipses behind the portrait, not across its face.
        p.setBrush(Qt.BrushStyle.NoBrush)
        for idx, (rx, ry, alpha) in enumerate((
                (draw_w * 0.63, draw_h * 0.46, 0.22),
                (draw_w * 0.72, draw_h * 0.52, 0.12))):
            pen = QPen(with_alpha(C.PRI if idx == 0 else C.ACC2, alpha + amp * 0.08),
                       1.15 if idx == 0 else 0.8)
            p.setPen(pen)
            p.drawEllipse(QRectF(cx - rx, face_cy - ry, rx * 2.0, ry * 2.0))

        # Composite the transparent portrait directly in the HUD canvas.
        p.setOpacity(0.96 if not self.muted else 0.54)
        p.drawPixmap(dest, self._maya_scaled, QRectF(self._maya_scaled.rect()))
        p.restore()
        return True

    def paintEvent(self, _):
        p = QPainter(self)
        if not p.isActive():      # device not ready (e.g. 0-size during layout) — skip cleanly
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = self.width(), self.height()

        # The backdrop is one cached pixmap, rebuilt only when the size or the
        # theme changes — so live re-theming still repaints it.
        key = (W, H, C.PRI, C.BG, C.WHITE, self.hud_style)
        if self._grid_cache is None or self._grid_key != key:
            self._grid_cache = self._make_grid(W, H)
            self._grid_key = key
        p.drawPixmap(0, 0, self._grid_cache)

        cx, cy = W / 2, H / 2
        fw = min(W, H)
        # The state line and the waveform take the bottom of the canvas; the
        # centrepiece gets the band above them, at any window size.
        is_scan = self.hud_style == "scan"
        if is_scan:
            sy = H - 12.0
            band_t = 12.0
            band_h = max(80.0, H - 24.0)
        else:
            sy = min(cy + fw * 0.38, H - 74.0)
            band_t = 30.0
            band_h = max(60.0, sy - 14.0 - band_t)

        extra = self._extra_style()
        painted = False
        if extra is not None:
            try:
                main, acc = self._state_colours()
                if self.hud_style == "cloud":
                    rr = min(fw * 0.355, band_h / (self._avatar.SPAN + 0.08))
                    ccy = band_t + (band_h - self._avatar.SPAN * rr) / 2.0 + rr
                else:
                    rr = max(40.0, min(W * 0.40, band_h * 0.48))
                    ccy = band_t + band_h / 2.0
                extra.paint(p, cx, ccy, rr, main, acc, qcol(C.BG), self._assistant_name or "")
                painted = True
            except Exception:
                self._extra_failed.add(self.hud_style)
                p.setBrush(Qt.BrushStyle.NoBrush)

        if painted:
            pass
        elif self.hud_style == "maya" and self._paint_maya_avatar(
                p, cx, sy, band_t, band_h, W, H):
            pass
        elif self._avatar is not None and self.hud_style in ("face", "maya"):
            r_head = min(fw * 0.355, band_h / (self._avatar.SPAN + 0.08))
            head_cy = band_t + (band_h - self._avatar.SPAN * r_head) / 2.0 + r_head
            if self.muted:
                main = acc = qcol(C.MUTED_C)
            else:
                main = qcol(C.PRI)
                if self.speaking:
                    acc = qcol(C.ACC)
                elif self.state in ("THINKING", "PROCESSING"):
                    acc = qcol(C.ACC2)
                elif self.state == "LISTENING":
                    acc = qcol(C.GREEN)
                else:
                    acc = qcol(C.PRI)
            self._avatar.paint(p, cx, head_cy, r_head, main, acc, qcol(C.BG))
        elif self.hud_style == "scan":
            r = min(W * 0.39, band_h * 0.47)
            self._paint_core_classic(p, cx, band_t + band_h / 2.0, r, W, band_h, scanner=True)
        elif self._reactor is not None:
            ext = Reactor3D.TOP + Reactor3D.BOTTOM
            r = min(W * 0.25, band_h / ext)
            core_cy = band_t + (band_h - ext * r) / 2.0 + Reactor3D.TOP * r
            self._paint_core(p, cx, core_cy, r, W, band_h)
        else:
            r = min(W * 0.46, band_h / 2.0)
            self._paint_core_classic(p, cx, band_t + band_h / 2.0, r, W, band_h)

        if is_scan:
            p.end()
            return

        # state line: spaced capitals between two fading rules that pulse
        if self.muted:
            txt, col = "MUTED", qcol(C.MUTED_C)
        elif self.speaking:
            txt, col = "SPEAKING", qcol(C.ACC)
        elif self.state in ("THINKING", "PROCESSING"):
            txt, col = self.state, qcol(C.ACC2)
        elif self.state == "LISTENING":
            txt, col = "LISTENING", qcol(C.GREEN)
        else:
            txt, col = str(self.state), qcol(C.PRI)
        p.setFont(px_font(13, QFont.Weight.DemiBold, spacing=5))
        tw = p.fontMetrics().horizontalAdvance(txt)
        p.setPen(QPen(col))
        p.drawText(QRectF(0, sy, W, 22), Qt.AlignmentFlag.AlignCenter, txt)
        pulse = 0.85 if (self._blink or self.speaking or self.muted) else 0.40
        rule = min(110.0, W * 0.12)
        for sgn in (-1, 1):
            x0 = cx + sgn * (tw / 2 + 14)
            lg = QLinearGradient(x0, 0, x0 + sgn * rule, 0)
            lg.setColorAt(0.0, with_alpha(col, pulse))
            lg.setColorAt(1.0, with_alpha(col, 0.0))
            p.setPen(QPen(QBrush(lg), 1))
            p.drawLine(QLineF(x0, sy + 11, x0 + sgn * rule, sy + 11))

        # waveform — the real audio level (the mic while listening, the voice
        # while speaking), mirrored below its baseline like a reflection
        wy = sy + 50
        N = 48
        span = min(W * 0.60, 420.0)
        bw = span / N
        amp = self._amp_disp
        mid = (N - 1) / 2.0
        wx0 = cx - span / 2
        for i in range(N):
            if self.muted:
                hgt, c = 1.5, qcol(C.MUTED_C)
            else:
                env = (1.0 - abs(i - mid) / mid) ** 0.7      # centre-weighted hump
                shimmer = 0.55 + 0.45 * math.sin(self._tick * 0.18 + i * 0.7)
                idle = 2.0 + 1.5 * math.sin(self._tick * 0.09 + i * 0.6)
                hgt = max(1.5, min(24.0, idle + amp * 22.0 * env * shimmer))
                c = (blend(col, 0.35 + 0.65 * env) if amp > 0.05
                     else blend(C.PRI, 0.28 + 0.2 * env))
            x = wx0 + i * bw
            w = max(1.5, bw - 2.0)
            p.fillRect(QRectF(x, wy - hgt, w, hgt), c)
            p.fillRect(QRectF(x, wy + 1.5, w, hgt * 0.45), blend(c, 0.30))

        p.end()   # end deterministically so the backing store never flushes an active painter
