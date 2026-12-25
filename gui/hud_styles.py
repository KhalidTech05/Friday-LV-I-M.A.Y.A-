"""gui/hud_styles.py — four more centrepieces for the HUD.

The HUD used to choose between two things: the animated head and the reactor
core. This file adds four more, built on the same rules as those two:

    orb        a soft, liquid sphere that swells with the voice
    cloud      the animated head again, but drawn as a cloud of light points
    neural     a rotating network whose signals fire while MAYA is thinking
    dashboard  clock, date and the next prayer, ringed by a live voice meter

The rules they keep:

* Software QPainter only. No OpenGL, no GPU, no new pip package (numpy and PyQt6
  were already required).
* Nothing moves for decoration. Everything is driven by something real: the
  smoothed audio level, or the assistant's state (listening / thinking /
  speaking / muted).
* Colours come in as arguments, so the accent picker retints all of them.
* Anything that goes wrong inside a style is the HUD's problem to survive, not
  this file's to raise: gui/hud.py wraps every call and falls back to the
  reactor core.

Each style is one small class with the same two methods:

    step(dt, amp, speaking, thinking, listening, muted)   once per tick
    paint(p, cx, cy, r, main, acc, bg, name)              once per frame

and draws inside the circle of radius `r` around (cx, cy).
"""
from __future__ import annotations

import math
import random
import sys
import threading
import time
from datetime import datetime, timedelta

import numpy as np
from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt6.QtGui import (QBrush, QColor, QFont, QPainter, QPainterPath, QPen,
                         QPolygonF, QRadialGradient)

from gui.style import px_font, with_alpha

STYLE_NAMES = ("orb", "cloud", "neural", "dashboard")

_TAU = math.tau


def _lerp_pt(a, b, t):
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


class _Base:
    """What every style shares: a smoothed energy and the assistant's state."""

    def __init__(self) -> None:
        self.t = 0.0
        self.energy = 0.0
        self.speaking = self.thinking = self.listening = self.muted = False

    def step(self, dt: float, amp: float, speaking: bool = False, thinking: bool = False,
             listening: bool = False, muted: bool = False) -> None:
        dt = min(0.1, max(0.0, dt))
        self.t += dt
        self.speaking, self.thinking = speaking, thinking
        self.listening, self.muted = listening, muted
        tgt = 0.0 if muted else max(0.0, min(1.0, amp))
        # quick attack, slower release: a voice should snap out and settle back
        k = 1.0 - math.exp(-dt * (18.0 if tgt > self.energy else 7.0))
        self.energy += (tgt - self.energy) * k
        self._advance(dt)

    def _advance(self, dt: float) -> None:        # pragma: no cover - overridden
        pass


# ══════════════════════════════════════════════════════════════════════════════
#  1 · VOICE ORB
# ══════════════════════════════════════════════════════════════════════════════
class VoiceOrb(_Base):
    """A liquid sphere. Three translucent blobs ride on slow harmonics; the voice
    raises their amplitude. Thinking spins a ring of arcs round it, listening
    sends ripples outward, muted flattens it to a dim disc."""

    N = 96

    def __init__(self) -> None:
        super().__init__()
        self.spin = 0.0
        self.arc = 0.0
        rnd = random.Random(57)
        self._ph = [rnd.uniform(0.0, _TAU) for _ in range(9)]
        self._th = np.linspace(0.0, _TAU, self.N, endpoint=False)

    def _advance(self, dt: float) -> None:
        if self.muted:
            rate = 0.06
        elif self.thinking:
            rate = 2.4
        elif self.speaking:
            rate = 1.1
        else:
            rate = 0.55
        self.spin += dt * rate
        self.arc += dt * (5.2 if self.thinking else 0.5)

    def _blob(self, cx: float, cy: float, R: float, k: int) -> QPainterPath:
        th, s, e, ph = self._th, self.spin, self.energy, self._ph
        calm = 0.12 if self.muted else 1.0
        w1 = (0.022 + 0.16 * e) * calm
        w2 = (0.016 + 0.12 * e) * calm
        w3 = (0.008 + 0.09 * e) * calm
        rad = R * (1.0
                   + w1 * np.sin(2 * th + s * (1.0 + 0.3 * k) + ph[k])
                   + w2 * np.sin(3 * th - s * 1.3 + ph[3 + k])
                   + w3 * np.sin(5 * th + s * 1.9 + ph[6 + k]))
        xs = cx + rad * np.cos(th)
        ys = cy + rad * np.sin(th)
        pts = list(zip(xs.tolist(), ys.tolist()))
        n = len(pts)
        path = QPainterPath()
        mid = lambda a, b: ((a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5)   # noqa: E731
        m0 = mid(pts[0], pts[1])
        path.moveTo(*m0)
        for i in range(1, n + 1):                        # smooth closed curve
            c = pts[i % n]
            m = mid(c, pts[(i + 1) % n])
            path.quadTo(c[0], c[1], m[0], m[1])
        path.closeSubpath()
        return path

    def paint(self, p: QPainter, cx: float, cy: float, r: float,
              main: QColor, acc: QColor, bg: QColor, name: str = "") -> None:
        e = self.energy
        R = r * 0.62
        p.setPen(Qt.PenStyle.NoPen)

        # aura
        ar = r * (1.25 + 0.25 * e)
        g = QRadialGradient(cx, cy, ar)
        g.setColorAt(0.0, with_alpha(acc, 0.10 + 0.30 * e if not self.muted else 0.05))
        g.setColorAt(0.55, with_alpha(main, 0.06 + 0.10 * e))
        g.setColorAt(1.0, with_alpha(main, 0.0))
        p.setBrush(QBrush(g))
        p.drawEllipse(QRectF(cx - ar, cy - ar, ar * 2, ar * 2))

        # ripples: the room "hearing" you, or the voice leaving the orb
        if (self.listening or self.speaking) and not self.muted:
            for off in (0.0, 0.5):
                q = ((self.t / 1.9) + off) % 1.0
                rr = R * (1.05 + 0.55 * q)
                a = (0.34 if self.listening else 0.22 + 0.4 * e) * (1.0 - q) ** 1.5
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(with_alpha(acc, a), 1.6))
                p.drawEllipse(QRectF(cx - rr, cy - rr, rr * 2, rr * 2))
            p.setPen(Qt.PenStyle.NoPen)

        # three layers, back to front
        for k, (scale, fa, sa) in enumerate(((1.22, 0.10, 0.34), (1.10, 0.16, 0.50), (1.0, 0.0, 0.85))):
            path = self._blob(cx, cy, R * scale * (1.0 + 0.10 * e), k)
            if k == 2:   # the bright body, lit from the upper left
                g = QRadialGradient(cx - R * 0.30, cy - R * 0.38, R * 1.45)
                g.setColorAt(0.0, with_alpha(QColor(255, 255, 255), 0.55 if not self.muted else 0.12))
                g.setColorAt(0.22, with_alpha(acc, 0.62 if not self.muted else 0.18))
                g.setColorAt(0.70, with_alpha(main, 0.34 if not self.muted else 0.12))
                g.setColorAt(1.0, with_alpha(main, 0.14))
                p.setBrush(QBrush(g))
            else:
                p.setBrush(QBrush(with_alpha(main, fa * (0.5 if self.muted else 1.0))))
            p.setPen(QPen(with_alpha(acc if k else main, sa * (0.5 if self.muted else 1.0)), 1.4))
            p.drawPath(path)

        # thinking: a ring of arcs that spins up
        if self.thinking and not self.muted:
            rr = R * 1.42
            p.setBrush(Qt.BrushStyle.NoBrush)
            pen = QPen(with_alpha(acc, 0.9), max(2.0, r * 0.018))
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            for i in range(3):
                a0 = math.degrees(self.arc) + i * 120.0
                p.drawArc(QRectF(cx - rr, cy - rr, rr * 2, rr * 2), int(-a0 * 16), int(-56 * 16))

        # the name, quiet, under the sphere
        if name:
            p.setFont(px_font(max(9, r * 0.075), QFont.Weight.DemiBold, spacing=r * 0.02))
            p.setPen(QPen(with_alpha(main, 0.55)))
            p.drawText(QRectF(cx - r, cy + R * 1.55, r * 2, r * 0.14), Qt.AlignmentFlag.AlignCenter, name)


# ══════════════════════════════════════════════════════════════════════════════
#  2 · POINT-CLOUD FACE
# ══════════════════════════════════════════════════════════════════════════════
class PointCloudFace(_Base):
    """The animated head, re-drawn as light points.

    It does not animate anything itself. The HUD keeps stepping the one
    HoloAvatar, so lip-sync, blinking, gaze and nodding are exactly the face's;
    this class only samples points over the avatar's triangles and draws the
    *posed* mesh with them. Eyes, brows and mouth are the avatar's own."""

    def __init__(self, avatar, count: int = 5200) -> None:
        super().__init__()
        self._av = avatar
        rnd = np.random.default_rng(57)
        faces = avatar._f
        v0 = avatar._v0
        a, b, c = v0[faces[:, 0]], v0[faces[:, 1]], v0[faces[:, 2]]
        area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
        prob = area / area.sum()
        self._fi = rnd.choice(len(faces), size=count, p=prob)
        u, v = rnd.random(count), rnd.random(count)
        flip = u + v > 1.0                                     # fold into the triangle
        u[flip], v[flip] = 1.0 - u[flip], 1.0 - v[flip]
        self._w = np.stack([1.0 - u - v, u, v], axis=1).astype(np.float32)
        self._tri = faces[self._fi]
        self._tw = (rnd.random(count) * _TAU).astype(np.float32)
        self._fade = (avatar._fade[self._tri] * self._w).sum(axis=1)
        try:
            from maya.avatar import _CAM_D
            self._cam = float(_CAM_D)
        except Exception:
            self._cam = 4.6

    def paint(self, p: QPainter, cx: float, cy: float, r: float,
              main: QColor, acc: QColor, bg: QColor, name: str = "") -> None:
        av = self._av
        amp = float(getattr(av, "_glow", 0.0))
        verts, norms = av._pose()

        # aura, as on the solid head
        ar = r * 1.95
        g = QRadialGradient(cx, cy, ar)
        g.setColorAt(0.0, with_alpha(main, 0.10 + 0.20 * amp))
        g.setColorAt(0.4, with_alpha(main, 0.06 + 0.10 * amp))
        g.setColorAt(1.0, with_alpha(main, 0.0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawEllipse(QRectF(cx - ar, cy - ar, ar * 2, ar * 2))

        # sample points on the posed surface
        tri, w3 = self._tri, self._w[..., None]
        pos = (verts[tri] * w3).sum(axis=1)
        nrm = (norms[tri] * w3).sum(axis=1)
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-6)
        nz = nrm[:, 2]

        depth = np.maximum(self._cam - pos[:, 2], 0.35)
        k = (self._cam / depth) * r
        xs = cx + pos[:, 0] * k
        ys = cy - pos[:, 1] * k

        fres = np.abs(1.0 - np.abs(nz)) ** 1.5
        scan = np.exp(-((pos[:, 1] - getattr(av, "_scan", -2.0)) / 0.13) ** 2)
        twinkle = 0.84 + 0.16 * np.sin(self.t * 3.0 + self._tw)
        front = nz > -0.05
        lum = np.where(front,
                       0.16 + 0.46 * np.clip(nz, 0.0, 1.0) + 0.30 * fres + 0.55 * scan,
                       0.055)
        lum = lum * self._fade * (0.80 + 0.45 * amp) * twinkle

        # four opacity buckets: four drawPoints calls instead of thousands
        edges = (0.07, 0.20, 0.36, 0.56, 9.0)
        px = max(1.4, r * 0.0105)
        pen = QPen()
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        for lo, hi, alpha, wd in zip(edges[:-1], edges[1:], (0.22, 0.45, 0.72, 1.0),
                                     (px * 0.8, px, px * 1.15, px * 1.35)):
            idx = np.flatnonzero((lum >= lo) & (lum < hi))
            if idx.size == 0:
                continue
            pen.setWidthF(wd)
            pen.setColor(with_alpha(main, alpha))
            p.setPen(pen)
            p.drawPoints(QPolygonF([QPointF(x, y) for x, y in zip(xs[idx].tolist(), ys[idx].tolist())]))

        # eyes, brows and mouth: the avatar's own painter, on the vertex projection
        try:
            vd = np.maximum(self._cam - verts[:, 2], 0.35)
            vk = (self._cam / vd) * r
            vx = cx + verts[:, 0] * vk
            vy = cy - verts[:, 1] * vk
            av._paint_features(p, vx, vy, norms, r, main, acc, bg, amp)
        except Exception:
            pass


# ══════════════════════════════════════════════════════════════════════════════
#  3 · NEURAL NETWORK
# ══════════════════════════════════════════════════════════════════════════════
class NeuralNet(_Base):
    """A small rotating network. Signals hop from node to node: a trickle when
    idle, a storm while MAYA thinks, bursts shaped by the voice when it
    speaks. Muted, the network is dark and still."""

    MAX_PULSES = 90

    def __init__(self, count: int = 56) -> None:
        super().__init__()
        rnd = np.random.default_rng(57)
        i = np.arange(count) + 0.5
        phi = np.arccos(1.0 - 2.0 * i / count)
        th = math.pi * (1.0 + 5 ** 0.5) * i
        rad = 0.52 + 0.48 * rnd.random(count) ** 0.6
        self.P = (np.stack([np.cos(th) * np.sin(phi), np.cos(phi), np.sin(th) * np.sin(phi)], axis=1)
                  * rad[:, None]).astype(np.float32)
        d = np.linalg.norm(self.P[:, None, :] - self.P[None, :, :], axis=2)
        np.fill_diagonal(d, 9.0)
        edges = set()
        for a in range(count):
            for b in np.argsort(d[a])[:3]:
                edges.add((min(a, int(b)), max(a, int(b))))
        self.E = np.array(sorted(edges), dtype=np.int32)
        self.adj: list[list[int]] = [[] for _ in range(count)]
        for ei, (a, b) in enumerate(self.E):
            self.adj[int(a)].append(ei)
            self.adj[int(b)].append(ei)
        self.act = np.zeros(count, dtype=np.float32)
        self.pulses: list[list] = []      # [edge, position 0..1, forward?, speed]
        self.yaw = 0.0
        self._spawn = 0.0
        self._rnd = random.Random(57)

    # -- dynamics ------------------------------------------------------------
    def _rate(self) -> float:
        if self.muted:
            return 0.0
        if self.thinking:
            return 16.0
        if self.speaking:
            return 3.0 + 26.0 * self.energy
        if self.listening:
            return 1.6 + 8.0 * self.energy
        return 0.7

    def _emit(self, node: int | None = None) -> None:
        if len(self.pulses) >= self.MAX_PULSES:
            return
        if node is None:
            ei = self._rnd.randrange(len(self.E))
            fwd = self._rnd.random() < 0.5
            node = int(self.E[ei][0 if fwd else 1])
        else:
            ei = self._rnd.choice(self.adj[node])
            fwd = int(self.E[ei][0]) == node
        self.act[node] = max(self.act[node], 0.6)
        self.pulses.append([ei, 0.0, fwd, self._rnd.uniform(1.1, 2.4) * (1.5 if self.thinking else 1.0)])

    def _advance(self, dt: float) -> None:
        rate = 0.05 if self.muted else (0.62 if self.thinking else (0.30 if self.speaking else 0.14))
        self.yaw += dt * rate
        self.act *= math.exp(-dt * 2.3)

        self._spawn += self._rate() * dt
        while self._spawn >= 1.0:
            self._spawn -= 1.0
            self._emit()

        keep = []
        cascade = 0.78 if self.thinking else (0.5 if self.speaking else 0.3)
        for pl in self.pulses:
            pl[1] += dt * pl[3]
            if pl[1] < 1.0:
                keep.append(pl)
                continue
            node = int(self.E[pl[0]][1 if pl[2] else 0])          # where it landed
            self.act[node] = 1.0
            if not self.muted and self._rnd.random() < cascade:    # and fires onward
                for _ in range(2 if self.thinking and self._rnd.random() < 0.4 else 1):
                    self._emit(node)
        self.pulses = keep

    # -- drawing -------------------------------------------------------------
    def paint(self, p: QPainter, cx: float, cy: float, r: float,
              main: QColor, acc: QColor, bg: QColor, name: str = "") -> None:
        e = self.energy
        dim = 0.35 if self.muted else 1.0

        g = QRadialGradient(cx, cy, r * 1.15)
        g.setColorAt(0.0, with_alpha(acc, (0.06 + 0.26 * e + (0.10 if self.thinking else 0.0)) * dim))
        g.setColorAt(1.0, with_alpha(main, 0.0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawEllipse(QRectF(cx - r * 1.15, cy - r * 1.15, r * 2.3, r * 2.3))

        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(with_alpha(main, 0.07 * dim + 0.05), 1.0))
        p.drawEllipse(QRectF(cx - r * 0.96, cy - r * 0.96, r * 1.92, r * 1.92))

        # rotate (yaw about Y, a fixed tilt about X) and project
        cyaw, syaw = math.cos(self.yaw), math.sin(self.yaw)
        tilt = 0.38
        ct, st = math.cos(tilt), math.sin(tilt)
        P = self.P
        x1 = P[:, 0] * cyaw + P[:, 2] * syaw
        z1 = -P[:, 0] * syaw + P[:, 2] * cyaw
        y2 = P[:, 1] * ct - z1 * st
        z2 = P[:, 1] * st + z1 * ct
        cam = 3.4
        k = (cam / (cam - z2)) * r * 0.80
        xs = cx + x1 * k
        ys = cy - y2 * k
        depth = (z2 + 1.0) * 0.5                       # 0 far .. 1 near

        # edges, three depth buckets
        ea, eb = self.E[:, 0], self.E[:, 1]
        ed = (depth[ea] + depth[eb]) * 0.5
        for lo, hi, a, wd in ((-1.0, 0.38, 0.10, 0.9), (0.38, 0.62, 0.20, 1.1), (0.62, 9.0, 0.34, 1.4)):
            idx = np.flatnonzero((ed >= lo) & (ed < hi))
            if idx.size == 0:
                continue
            p.setPen(QPen(with_alpha(main, a * dim), wd))
            p.drawLines([QLineF(xs[ea[j]], ys[ea[j]], xs[eb[j]], ys[eb[j]]) for j in idx.tolist()])

        # nodes: bigger when near, flaring when a signal has just landed
        p.setPen(Qt.PenStyle.NoPen)
        for n in range(len(P)):
            a = float(self.act[n])
            base = (1.3 + 2.0 * float(depth[n])) * max(0.7, r / 190.0)
            if a > 0.04:
                gr = base * (2.0 + 3.0 * a)
                p.setBrush(QBrush(with_alpha(acc, 0.30 * a * dim)))
                p.drawEllipse(QPointF(float(xs[n]), float(ys[n])), gr, gr)
            col = acc if a > 0.25 else main
            p.setBrush(QBrush(with_alpha(col, (0.35 + 0.5 * float(depth[n]) + 0.4 * a) * dim)))
            p.drawEllipse(QPointF(float(xs[n]), float(ys[n])), base * (1.0 + 0.5 * a), base * (1.0 + 0.5 * a))

        # signals in flight
        for ei, pos, fwd, _spd in self.pulses:
            a_i, b_i = int(self.E[ei][0]), int(self.E[ei][1])
            if not fwd:
                a_i, b_i = b_i, a_i
            x, y = _lerp_pt((float(xs[a_i]), float(ys[a_i])), (float(xs[b_i]), float(ys[b_i])), pos)
            sz = max(1.8, r * 0.013)
            p.setBrush(QBrush(with_alpha(acc, 0.25 * dim)))
            p.drawEllipse(QPointF(x, y), sz * 2.6, sz * 2.6)
            p.setBrush(QBrush(with_alpha(QColor(255, 255, 255), 0.9 * dim)))
            p.drawEllipse(QPointF(x, y), sz, sz)

        if name:
            p.setFont(px_font(max(9, r * 0.07), QFont.Weight.DemiBold, spacing=r * 0.02))
            p.setPen(QPen(with_alpha(main, 0.50)))
            p.drawText(QRectF(cx - r, cy + r * 0.98, r * 2, r * 0.14), Qt.AlignmentFlag.AlignCenter, name)


# ══════════════════════════════════════════════════════════════════════════════
#  4 · INFO DASHBOARD
# ══════════════════════════════════════════════════════════════════════════════
class InfoDashboard(_Base):
    """A big clock and the date, a ring that counts the seconds, a ring of spikes
    that is the live voice level — and, if the prayer_times plugin is installed,
    the next prayer with a countdown and a progress arc.

    The prayer data is fetched by that plugin's own helpers (so the city and the
    calculation method come from ⚙ → PLUGIN SETTINGS) on a background thread, at
    most every half hour. Without the plugin, or without a connection, the clock
    and the date are all that is shown — nothing here blocks or fails loudly."""

    _ORDER = ("Fajr", "Dhuhr", "Asr", "Maghrib", "Isha")

    def __init__(self) -> None:
        super().__init__()
        self._data = None
        self._view = None            # (NAME, "HH:MM", "in 1 hour…", fraction)
        self._fetching = False
        self._last_try = 0.0
        self._last_view = 0.0
        self._clock = datetime.now()

    # -- prayer data (background) -------------------------------------------
    def _plugin(self):
        return sys.modules.get("plugins.prayer_times")

    def _load(self) -> None:
        try:
            mod = self._plugin()
            if mod is None:
                return
            cfg = mod._cfg()
            city = (cfg.get("city") or "Casablanca").strip()
            country = (cfg.get("country") or "Morocco").strip()
            method = str(cfg.get("method") or "21").strip() or "21"
            today = datetime.now()
            timings, tz = mod._fetch(city, country, method, today)
            tomorrow, _ = mod._fetch(city, country, method, today + timedelta(days=1))
            self._data = {"timings": timings, "tz": tz, "fajr_next": tomorrow["Fajr"], "city": city}
        except Exception:
            pass                       # keep any older data; retry later
        finally:
            self._fetching = False

    def _compute(self) -> None:
        mod, d = self._plugin(), self._data
        if mod is None or not d:
            self._view = None
            return
        try:
            now = mod._now(d["tz"])
            times = [(n, mod._at(now, d["timings"][n])) for n in self._ORDER]
            nxt = next(((n, t) for n, t in times if t > now), None)
            if nxt is None:
                nxt = ("Fajr", mod._at(now + timedelta(days=1), d["fajr_next"]))
            past = [t for _n, t in times if t <= now]
            prev = max(past) if past else times[-1][1] - timedelta(days=1)
            span = max(1.0, (nxt[1] - prev).total_seconds())
            frac = max(0.0, min(1.0, (now - prev).total_seconds() / span))
            self._view = (nxt[0].upper(), nxt[1].strftime("%H:%M"), mod._human(nxt[1] - now), frac)
        except Exception:
            self._view = None

    def _advance(self, dt: float) -> None:
        now = time.time()
        self._clock = datetime.now()
        if not self._fetching and now - self._last_try > (1800.0 if self._data else 45.0):
            self._last_try = now
            if self._plugin() is not None:
                self._fetching = True
                threading.Thread(target=self._load, daemon=True, name="hud-prayer").start()
        if now - self._last_view > 1.0:
            self._last_view = now
            self._compute()

    # -- drawing -------------------------------------------------------------
    def paint(self, p: QPainter, cx: float, cy: float, r: float,
              main: QColor, acc: QColor, bg: QColor, name: str = "") -> None:
        e = self.energy
        dim = 0.4 if self.muted else 1.0
        now = self._clock
        R = r * 0.98

        g = QRadialGradient(cx, cy, R * 1.1)
        g.setColorAt(0.0, with_alpha(main, 0.10 * dim + 0.10 * e))
        g.setColorAt(1.0, with_alpha(main, 0.0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawEllipse(QRectF(cx - R * 1.1, cy - R * 1.1, R * 2.2, R * 2.2))

        # seconds ring: 60 ticks, the elapsed ones lit
        sec = now.second + now.microsecond / 1e6
        lit = int(sec)
        dim_l, lit_l, five_l = [], [], []
        for i in range(60):
            a = -math.pi / 2 + i * _TAU / 60.0
            ca, sa = math.cos(a), math.sin(a)
            r0 = R * (0.80 if i % 5 == 0 else 0.83)
            r1 = R * 0.875
            ln = QLineF(cx + ca * r0, cy + sa * r0, cx + ca * r1, cy + sa * r1)
            (five_l if i % 5 == 0 else (lit_l if i <= lit else dim_l)).append(ln)
        p.setPen(QPen(with_alpha(main, 0.20 * dim), 1.2))
        p.drawLines(dim_l)
        p.setPen(QPen(with_alpha(acc, 0.85 * dim), 1.6))
        p.drawLines(lit_l)
        p.setPen(QPen(with_alpha(main, 0.55 * dim), 2.0))
        p.drawLines(five_l)

        # the voice: 72 spikes outside the ticks
        spikes = []
        for i in range(72):
            a = i * _TAU / 72.0
            wob = 0.5 + 0.5 * math.sin(self.t * 2.4 + i * 0.5)
            h = R * (0.012 + 0.016 * math.sin(self.t * 1.1 + i * 0.7) ** 2 + e * 0.115 * wob)
            ca, sa = math.cos(a), math.sin(a)
            spikes.append(QLineF(cx + ca * R * 0.925, cy + sa * R * 0.925,
                                 cx + ca * (R * 0.925 + h), cy + sa * (R * 0.925 + h)))
        p.setPen(QPen(with_alpha(acc if e > 0.05 else main, (0.30 + 0.6 * e) * dim), 1.6))
        p.drawLines(spikes)

        # prayer progress arc, inside the ticks
        rr = R * 0.73
        track = QRectF(cx - rr, cy - rr, rr * 2, rr * 2)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(with_alpha(main, 0.14 * dim), 2.0))
        p.drawEllipse(track)
        v = self._view
        if v is not None:
            pen = QPen(with_alpha(acc, 0.9 * dim), max(2.5, R * 0.024))
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawArc(track, 90 * 16, int(-v[3] * 360 * 16))

        # text, stacked on the centre line
        white = QColor(255, 255, 255)
        p.setFont(px_font(R * 0.34, QFont.Weight.Light, mono=True, spacing=R * 0.012))
        p.setPen(QPen(with_alpha(white, 0.95 * dim)))
        p.drawText(QRectF(cx - R, cy - R * 0.36, R * 2, R * 0.40), Qt.AlignmentFlag.AlignCenter,
                   now.strftime("%H:%M"))

        p.setFont(px_font(R * 0.075, QFont.Weight.DemiBold, spacing=R * 0.016))
        p.setPen(QPen(with_alpha(main, 0.85 * dim)))
        p.drawText(QRectF(cx - R, cy + R * 0.07, R * 2, R * 0.10), Qt.AlignmentFlag.AlignCenter,
                   now.strftime("%a  %d  %b  %Y").upper())

        if v is not None:
            p.setPen(QPen(with_alpha(main, 0.30 * dim), 1))
            p.drawLine(QLineF(cx - R * 0.22, cy + R * 0.235, cx + R * 0.22, cy + R * 0.235))
            p.setFont(px_font(R * 0.078, QFont.Weight.DemiBold, spacing=R * 0.012))
            p.setPen(QPen(with_alpha(acc, 0.95 * dim)))
            p.drawText(QRectF(cx - R, cy + R * 0.27, R * 2, R * 0.10), Qt.AlignmentFlag.AlignCenter,
                       f"NEXT · {v[0]} · {v[1]}")
            p.setFont(px_font(R * 0.068, QFont.Weight.Normal, spacing=R * 0.006))
            p.setPen(QPen(with_alpha(main, 0.75 * dim)))
            p.drawText(QRectF(cx - R, cy + R * 0.38, R * 2, R * 0.09), Qt.AlignmentFlag.AlignCenter, f"in {v[2]}")
        elif name:
            p.setFont(px_font(R * 0.07, QFont.Weight.DemiBold, spacing=R * 0.02))
            p.setPen(QPen(with_alpha(main, 0.55 * dim)))
            p.drawText(QRectF(cx - R, cy + R * 0.30, R * 2, R * 0.10), Qt.AlignmentFlag.AlignCenter, name)


def build(name: str, avatar=None):
    """The style object for `name`, or None if it cannot be built here."""
    if name == "orb":
        return VoiceOrb()
    if name == "neural":
        return NeuralNet()
    if name == "dashboard":
        return InfoDashboard()
    if name == "cloud":
        return PointCloudFace(avatar) if avatar is not None else None
    return None
