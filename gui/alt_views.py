"""gui/alt_views.py — High-craft alternate GUIs for MAYA (Phase 17.1 visual upgrade).

Fixes Qt clipping, brush leaks, and rounded-glass styling observed in real Windows
screenshots so both views match their concept mockups closely:
  1. SpatialGlassView    — true frosted-glass rounded cards, unclipped layered
                           iridescent glass orb, pill top nav, rounded bottom capsule
  2. RadarStarfieldView  — deep starfield + faint constellation lines, hollow crisp
                           mini gauges & sweeping radar (no brush leak!), multi-ring
                           ticked M.A.Y.A. scanner, subsystem cards, framed FFT wave
"""
from __future__ import annotations

import json
import math
import random
import time
from pathlib import Path

from gui.theme import (
    QBrush, QColor, QFont, QHBoxLayout, QLabel, QLineEdit, QLinearGradient,
    QPainter, QPainterPath, QPen, QPointF, QPushButton, QRadialGradient, QRectF,
    Qt, QTimer, QVBoxLayout, QWidget,
)


def _clamp(v: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, float(v)))


def _project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _read_latest_security_summary() -> tuple[str, str]:
    """Return (status_line, detail_line) from latest memory/security_reports/*.json."""
    rep_dir = _project_root() / "memory" / "security_reports"
    if not rep_dir.is_dir():
        return ("No scan reports yet", "Run multi_engine scan to populate")
    jsons = sorted(rep_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not jsons:
        return ("No scan reports yet", "Run multi_engine scan to populate")
    latest = jsons[0]
    try:
        data = json.loads(latest.read_text(encoding="utf-8", errors="ignore"))
        verdict = str(data.get("verdict") or data.get("overall_verdict") or "DONE").upper()
        findings = data.get("findings")
        n_find = len(findings) if isinstance(findings, list) else int(data.get("total_findings", 0) or 0)
        ts = time.strftime("%Y-%m-%d %H:%M", time.localtime(latest.stat().st_mtime))
        return (f"Last scan: {verdict} ({n_find} findings)", f"Report: {latest.name[:26]} ({ts})")
    except Exception:
        return (f"Report: {latest.name[:28]}", "Could not parse JSON summary")


def _read_evolution_mode() -> str:
    cfg = _project_root() / "memory" / "evolution" / "config.json"
    if cfg.is_file():
        try:
            data = json.loads(cfg.read_text(encoding="utf-8", errors="ignore"))
            mode = str(data.get("auto_mode") or "draft")
            enabled = data.get("enabled", True)
            return f"{mode} ({'ON' if enabled else 'OFF'})"
        except Exception:
            pass
    return "unknown"


def _read_memory_overview() -> list[str]:
    root = _project_root() / "memory"
    lines: list[str] = []
    rep_dir = root / "security_reports"
    if rep_dir.is_dir():
        n_rep = len(list(rep_dir.glob("*.json")))
        lines.append(f"• Security reports: {n_rep}")
    else:
        lines.append("• Security reports: 0")
    evo_dir = root / "evolution"
    if evo_dir.is_dir():
        lines.append(f"• Evolution: {_read_evolution_mode()}")
    theme_file = root / "ui_theme.txt"
    if theme_file.is_file():
        th = theme_file.read_text(encoding="utf-8", errors="ignore").strip()
        if th:
            lines.append(f"• Theme: {th}")
    cache_files = list(root.glob("*cache*.db")) + list(root.glob("*cache*.json"))
    if cache_files:
        total_kb = sum(f.stat().st_size for f in cache_files) / 1024.0
        lines.append(f"• Cache files: {len(cache_files)} ({total_kb:.1f} KB)")
    else:
        lines.append("• Cache: active (in-memory/TTL)")
    return lines


def _read_workspace_counts() -> str:
    root = _project_root()
    def _cnt(sub: str) -> int:
        d = root / sub
        return sum(1 for f in d.glob("*.py") if f.is_file()) if d.is_dir() else 0
    return (
        f"actions/:   {_cnt('actions')} scripts\n"
        f"maya/:      {_cnt('maya')} modules\n"
        f"gui/:       {_cnt('gui')} modules\n"
        f"providers/: {_cnt('providers')} providers"
    )


class _GlassCard(QWidget):
    """Painted frosted-glass rounded card (immune to Qt stylesheet inheritance bugs)."""

    def __init__(self, radius: float = 18.0, parent=None):
        super().__init__(parent)
        self._radius = radius

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)
        grad = QLinearGradient(r.topLeft(), r.bottomRight())
        grad.setColorAt(0.0, QColor(255, 255, 255, 22))
        grad.setColorAt(0.55, QColor(200, 208, 240, 12))
        grad.setColorAt(1.0, QColor(255, 255, 255, 8))
        p.setBrush(grad)
        p.setPen(QPen(QColor(255, 255, 255, 42), 1.0))
        p.drawRoundedRect(r, self._radius, self._radius)
        # Subtle top-edge specular sheen
        sheen = QLinearGradient(r.left() + 18, r.top(), r.right() - 18, r.top())
        sheen.setColorAt(0.0, QColor(255, 255, 255, 0))
        sheen.setColorAt(0.5, QColor(255, 255, 255, 80))
        sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setPen(QPen(sheen, 1.0))
        p.drawLine(QPointF(r.left() + 20, r.top() + 0.5), QPointF(r.right() - 20, r.top() + 0.5))


class _IridescentOrb(QWidget):
    """Unclipped layered frosted-glass iridescent voice orb."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._phase = 0.0
        self._state = "IDLE"
        self.setFixedSize(400, 320)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def set_state(self, state: str):
        self._state = (state or "IDLE").upper()

    def tick(self, dt: float):
        speed = 1.65 if self._state in ("LISTENING", "SPEAKING", "THINKING") else 0.72
        self._phase += dt * speed
        self.update()

    def _blob_path(self, cx: float, cy: float, r_base: float, phase: float, amp: float) -> QPainterPath:
        pts = 96
        path = QPainterPath()
        for i in range(pts + 1):
            a = (i / pts) * math.tau
            wob = (
                math.sin(a * 3.0 + phase * 1.4) * amp
                + math.cos(a * 5.0 - phase * 0.9) * (amp * 0.45)
                + math.sin(a * 2.0 - phase * 0.6) * (amp * 0.35)
            )
            r = r_base * (1.0 + wob)
            pt = QPointF(cx + math.cos(a) * r, cy + math.sin(a) * r)
            if i == 0:
                path.moveTo(pt)
            else:
                path.lineTo(pt)
        path.closeSubpath()
        return path

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        base_r = min(w, h) * 0.31

        # Ambient halo fading smoothly to ZERO well before widget edges (zero box clip!)
        halo_r = min(w, h) * 0.49
        halo = QRadialGradient(cx, cy, halo_r)
        if self._state == "LISTENING":
            halo.setColorAt(0.0, QColor(115, 205, 255, 110))
            halo.setColorAt(0.45, QColor(160, 125, 255, 48))
        elif self._state == "SPEAKING":
            halo.setColorAt(0.0, QColor(255, 185, 205, 115))
            halo.setColorAt(0.45, QColor(165, 130, 255, 48))
        else:
            halo.setColorAt(0.0, QColor(185, 165, 255, 92))
            halo.setColorAt(0.48, QColor(245, 185, 160, 38))
        halo.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QPointF(cx, cy), halo_r, halo_r)

        amp = 0.085 if self._state in ("LISTENING", "SPEAKING") else 0.055

        # Outer translucent silk ribbon shell
        outer = self._blob_path(cx, cy, base_r * 1.07, self._phase * 0.85, amp * 1.08)
        g_out = QRadialGradient(cx - 28, cy - 30, base_r * 1.6)
        g_out.setColorAt(0.0, QColor(235, 248, 255, 125))
        g_out.setColorAt(0.45, QColor(190, 175, 255, 88))
        g_out.setColorAt(0.78, QColor(255, 195, 175, 70))
        g_out.setColorAt(1.0, QColor(135, 215, 250, 48))
        p.setBrush(g_out)
        p.setPen(QPen(QColor(255, 255, 255, 115), 1.3))
        p.drawPath(outer)

        # Mid folded glass layer
        mid = self._blob_path(cx + math.sin(self._phase) * 4, cy - math.cos(self._phase) * 3, base_r * 0.94, -self._phase * 1.05 + 1.2, amp)
        g_mid = QLinearGradient(cx - base_r, cy - base_r, cx + base_r, cy + base_r)
        g_mid.setColorAt(0.0, QColor(255, 245, 252, 170))
        g_mid.setColorAt(0.42, QColor(186, 170, 255, 145))
        g_mid.setColorAt(0.75, QColor(130, 212, 248, 130))
        g_mid.setColorAt(1.0, QColor(255, 200, 178, 120))
        p.setBrush(g_mid)
        p.setPen(QPen(QColor(255, 255, 255, 95), 1.0))
        p.drawPath(mid)

        # Inner bright pearl core
        inner = self._blob_path(cx - 8, cy - 8, base_r * 0.72, self._phase * 1.25 + 2.4, amp * 0.8)
        g_in = QRadialGradient(cx - 20, cy - 22, base_r * 0.95)
        g_in.setColorAt(0.0, QColor(255, 255, 255, 235))
        g_in.setColorAt(0.38, QColor(235, 222, 255, 175))
        g_in.setColorAt(0.78, QColor(168, 218, 255, 110))
        g_in.setColorAt(1.0, QColor(255, 200, 220, 40))
        p.setBrush(g_in)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(inner)


class SpatialGlassView(QWidget):
    """Floating frosted-glass desktop UI with unclipped iridescent orb."""

    def __init__(self, on_send=None, on_attach=None, on_switch=None, on_setup=None, on_controls=None, parent=None):
        super().__init__(parent)
        self._on_send = on_send
        self._on_attach = on_attach
        self._on_switch = on_switch
        self._on_setup = on_setup
        self._on_controls = on_controls
        self._logs: list[str] = []
        self._cpu = 0.0
        self._ram = 0.0
        self._gpu = 0.0
        self._state = "IDLE"

        self._build_ui()
        self._timer = QTimer(self)
        self._timer.timeout.connect(lambda: self._orb.tick(0.04))

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 24, 32, 26)
        root.setSpacing(12)

        # Top rounded pill bar (custom painted glass!)
        top_wrap = QHBoxLayout()
        top_wrap.addStretch(1)
        pill = _GlassCard(radius=21.0)
        pill.setFixedHeight(42)
        pl = QHBoxLayout(pill)
        pl.setContentsMargins(22, 0, 12, 0)
        pl.setSpacing(20)

        brand = QLabel("M A Y A")
        brand.setStyleSheet("color:#F7F8FC; font-size:13px; font-weight:700; letter-spacing:2px; background:transparent; border:none;")
        pl.addWidget(brand)
        self._active_tab = "Chat"
        self._tab_btns: dict[str, QPushButton] = {}
        for tab in ("Chat", "Workspace", "Insights", "Memory"):
            tb = QPushButton(tab)
            tb.setCursor(Qt.CursorShape.PointingHandCursor)
            tb.setFixedHeight(26)
            tb.setFlat(True)
            tb.clicked.connect(lambda _checked=False, name=tab: self._select_tab(name))
            self._tab_btns[tab] = tb
            pl.addWidget(tb)
        self._style_tabs()
        self._status_lbl = QLabel("● Connected")
        self._status_lbl.setStyleSheet("color:#6EE7B7; font-size:11px; background:transparent; border:none;")
        pl.addWidget(self._status_lbl)

        sw_btn = QPushButton("Switch [V]")
        sw_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        sw_btn.setFixedHeight(26)
        sw_btn.setStyleSheet(
            "QPushButton { color:#ECEEF8; background:rgba(255,255,255,0.10);"
            "border:1px solid rgba(255,255,255,0.22); border-radius:13px; padding:0px 14px; font-size:11px; }"
            "QPushButton:hover { background:rgba(255,255,255,0.22); }"
        )
        sw_btn.clicked.connect(lambda: self._on_switch and self._on_switch())
        pl.addWidget(sw_btn)

        icon_css = (
            "QPushButton { color:#ECEEF8; background:rgba(255,255,255,0.10);"
            "border:1px solid rgba(255,255,255,0.22); border-radius:13px;"
            "font-size:13px; padding:0px; }"
            "QPushButton:hover { background:rgba(255,255,255,0.24); }"
        )
        setup_btn = QPushButton("⚙")
        self._setup_btn = setup_btn
        setup_btn.setToolTip("Setup & Settings [F2]")
        setup_btn.setFixedSize(26, 26)
        setup_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        setup_btn.setStyleSheet(icon_css)
        setup_btn.clicked.connect(lambda: self._on_setup and self._on_setup())
        pl.addWidget(setup_btn)

        ctrl_btn = QPushButton("🎛")
        self._ctrl_btn = ctrl_btn
        ctrl_btn.setToolTip("Controls [F3]")
        ctrl_btn.setFixedSize(26, 26)
        ctrl_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ctrl_btn.setStyleSheet(icon_css)
        ctrl_btn.clicked.connect(lambda: self._on_controls and self._on_controls())
        pl.addWidget(ctrl_btn)

        top_wrap.addWidget(pill)
        top_wrap.addStretch(1)
        root.addLayout(top_wrap)

        # Center row: left glass card + fluid orb + right glass card
        mid = QHBoxLayout()
        mid.setSpacing(24)

        left_card = _GlassCard(radius=18.0)
        left_card.setFixedWidth(258)
        ll = QVBoxLayout(left_card)
        ll.setContentsMargins(20, 18, 20, 18)
        ll.setSpacing(10)
        self._left_title = QLabel("System Pulse")
        self._left_title.setStyleSheet("color:#F5F6FB; font-size:13px; font-weight:600; background:transparent; border:none;")
        self._metrics_lbl = QLabel("CPU: 0%\nRAM: 0%\nState: IDLE")
        self._metrics_lbl.setStyleSheet("color:#BCC2DA; font-size:12px; background:transparent; border:none;")
        ll.addWidget(self._left_title)
        ll.addWidget(self._metrics_lbl)

        left_wrap = QVBoxLayout()
        left_wrap.addStretch(3)
        left_wrap.addWidget(left_card)
        left_wrap.addStretch(2)
        mid.addLayout(left_wrap)

        center_col = QVBoxLayout()
        center_col.addStretch(1)
        self._orb = _IridescentOrb()
        center_col.addWidget(self._orb, 0, Qt.AlignmentFlag.AlignHCenter)
        title = QLabel("M A Y A")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("color:#F8F9FD; font-size:26px; font-weight:600; letter-spacing:8px; background:transparent; border:none;")
        self._sub = QLabel("How can I help you today?")
        self._sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._sub.setStyleSheet("color:#A4AAC4; font-size:13px; background:transparent; border:none;")
        center_col.addWidget(title)
        center_col.addWidget(self._sub)
        center_col.addStretch(1)
        mid.addLayout(center_col, 1)

        right_card = _GlassCard(radius=18.0)
        right_card.setFixedWidth(286)
        rl = QVBoxLayout(right_card)
        rl.setContentsMargins(20, 18, 20, 18)
        rl.setSpacing(10)
        self._right_title = QLabel("Daily Overview")
        self._right_title.setStyleSheet("color:#F5F6FB; font-size:13px; font-weight:600; background:transparent; border:none;")
        self._log_lbl = QLabel("Listening for commands...")
        self._log_lbl.setWordWrap(True)
        self._log_lbl.setStyleSheet("color:#BCC2DA; font-size:11px; background:transparent; border:none;")
        rl.addWidget(self._right_title)
        rl.addWidget(self._log_lbl)

        right_wrap = QVBoxLayout()
        right_wrap.addStretch(2)
        right_wrap.addWidget(right_card)
        right_wrap.addStretch(3)
        mid.addLayout(right_wrap)

        root.addLayout(mid, 1)

        # Bottom rounded prompt capsule (custom painted glass!)
        bar_wrap = QHBoxLayout()
        bar_wrap.addStretch(1)
        capsule = _GlassCard(radius=25.0)
        capsule.setFixedHeight(50)
        capsule.setMinimumWidth(520)
        capsule.setMaximumWidth(740)
        cl = QHBoxLayout(capsule)
        cl.setContentsMargins(10, 0, 8, 0)
        cl.setSpacing(8)
        attach = QPushButton("+")
        attach.setFixedSize(34, 34)
        attach.setCursor(Qt.CursorShape.PointingHandCursor)
        attach.setStyleSheet(
            "QPushButton { color:#EAECF6; background:rgba(255,255,255,0.10); border:none; border-radius:17px; font-size:17px; }"
            "QPushButton:hover { background:rgba(255,255,255,0.22); }"
        )
        attach.clicked.connect(lambda: self._on_attach and self._on_attach())
        self._input = QLineEdit()
        self._input.setPlaceholderText("Ask Maya anything...")
        self._input.setStyleSheet("color:#F5F6FB; background:transparent; border:none; font-size:13px; padding:4px;")
        self._input.returnPressed.connect(self._submit)
        send = QPushButton("Send")
        send.setFixedHeight(34)
        send.setCursor(Qt.CursorShape.PointingHandCursor)
        send.setStyleSheet(
            "QPushButton { color:#0D0E17; background:#F0F1FA; border:none; border-radius:17px; padding:0px 18px; font-weight:600; font-size:12px; }"
            "QPushButton:hover { background:#FFFFFF; }"
        )
        send.clicked.connect(self._submit)
        cl.addWidget(attach)
        cl.addWidget(self._input, 1)
        cl.addWidget(send)
        bar_wrap.addWidget(capsule, 1)
        bar_wrap.addStretch(1)
        root.addLayout(bar_wrap)

    def _style_tabs(self):
        for name, tb in self._tab_btns.items():
            if name == self._active_tab:
                tb.setStyleSheet(
                    "QPushButton { color:#F7F8FC; background:rgba(255,255,255,0.14);"
                    "border:1px solid rgba(255,255,255,0.22); border-radius:13px; padding:0px 11px;"
                    "font-size:11px; font-weight:600; }"
                )
            else:
                tb.setStyleSheet(
                    "QPushButton { color:#9CA2BA; background:transparent; border:none;"
                    "border-radius:13px; padding:0px 10px; font-size:11px; font-weight:400; }"
                    "QPushButton:hover { color:#E8EAF6; background:rgba(255,255,255,0.08); }"
                )

    def _select_tab(self, name: str):
        self._active_tab = name
        self._style_tabs()
        self._render_tab_cards()

    def _render_tab_cards(self):
        if self._active_tab == "Chat":
            self._left_title.setText("System Pulse")
            self._metrics_lbl.setText(
                f"CPU Usage:  {self._cpu:.0f}%\n"
                f"RAM Usage:  {self._ram:.0f}%\n"
                f"GPU Usage:  {self._gpu:.0f}%\n"
                f"Core State: {self._state}"
            )
            self._right_title.setText("Daily Overview")
            self._log_lbl.setText("\n".join(self._logs) if self._logs else "Listening for commands...")
        elif self._active_tab == "Workspace":
            self._left_title.setText("Workspace")
            self._metrics_lbl.setText(_read_workspace_counts())
            self._right_title.setText("Quick Controls")
            self._log_lbl.setText(
                "• + button: attach files\n"
                "• ⚙ button / F2: Setup\n"
                "• 🎛 button / F3: Controls\n"
                "• V key: cycle 3 GUIs"
            )
        elif self._active_tab == "Insights":
            self._left_title.setText("System Insights")
            health = _clamp(100.0 - (self._cpu * 0.25 + self._ram * 0.15))
            self._metrics_lbl.setText(
                f"Health Score: {health:.0f}%\n"
                f"CPU Load:     {self._cpu:.0f}%\n"
                f"RAM Load:     {self._ram:.0f}%\n"
                f"Active Mode:  {self._state}"
            )
            sec_line, sec_det = _read_latest_security_summary()
            evo_mode = _read_evolution_mode()
            self._right_title.setText("Live Subsystems")
            self._log_lbl.setText(
                f"• {sec_line}\n"
                f"• {sec_det}\n"
                f"• Evolution: {evo_mode}\n"
                f"• Proactive 3.0: Always ON"
            )
        elif self._active_tab == "Memory":
            self._left_title.setText("Memory Stores")
            self._metrics_lbl.setText("\n".join(_read_memory_overview()))
            self._right_title.setText("Recent Activity")
            self._log_lbl.setText("\n".join(self._logs) if self._logs else "No recent events yet.")

    def pause_animation(self):
        if hasattr(self, "_timer") and self._timer.isActive():
            self._timer.stop()

    def resume_animation(self):
        if hasattr(self, "_timer") and not self._timer.isActive():
            self._timer.start(40)

    def showEvent(self, ev):
        super().showEvent(ev)
        self.resume_animation()

    def hideEvent(self, ev):
        self.pause_animation()
        super().hideEvent(ev)

    def _submit(self):
        txt = self._input.text().strip()
        if not txt:
            return
        self._input.clear()
        if self._on_send:
            self._on_send(txt)

    def set_metrics(self, cpu: float, ram: float, gpu: float = 0.0, temp: float = 0.0):
        self._cpu, self._ram, self._gpu = cpu, ram, gpu
        if self._active_tab in ("Chat", "Insights"):
            self._render_tab_cards()

    def set_state(self, state: str):
        self._state = (state or "IDLE").upper()
        self._orb.set_state(self._state)
        self._status_lbl.setText(f"● {self._state}")
        self.set_metrics(self._cpu, self._ram, self._gpu)

    def append_log(self, msg: str):
        clean = str(msg).strip()
        if not clean:
            return
        self._logs.append(clean[:72])
        self._logs = self._logs[-6:]
        if self._active_tab in ("Chat", "Memory"):
            self._render_tab_cards()

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        bg = QLinearGradient(0, 0, w, h)
        bg.setColorAt(0.0, QColor("#0B0E17"))
        bg.setColorAt(0.5, QColor("#121526"))
        bg.setColorAt(1.0, QColor("#0F0D18"))
        p.fillRect(0, 0, w, h, bg)

        g1 = QRadialGradient(w * 0.36, h * 0.44, max(w, h) * 0.45)
        g1.setColorAt(0.0, QColor(110, 120, 240, 72))
        g1.setColorAt(0.55, QColor(85, 80, 175, 28))
        g1.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.fillRect(0, 0, w, h, g1)

        g2 = QRadialGradient(w * 0.66, h * 0.52, max(w, h) * 0.40)
        g2.setColorAt(0.0, QColor(240, 165, 130, 48))
        g2.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.fillRect(0, 0, w, h, g2)


class RadarStarfieldView(QWidget):
    """High-detail cosmic starfield + hollow gauges + sweeping radar + ticked M.A.Y.A. core."""

    def __init__(self, on_send=None, on_attach=None, on_open_log=None, on_switch=None, parent=None):
        super().__init__(parent)
        self._on_send = on_send
        self._on_attach = on_attach
        self._on_open_log = on_open_log
        self._on_switch = on_switch
        self._angle = 0.0
        self._wave_t = 0.0
        self._cpu = 0.0
        self._ram = 0.0
        self._gpu = 0.0
        self._temp = 0.0
        self._state = "IDLE"
        self._logs: list[str] = ["[AUDIO_IN] awaiting query...", "[SYS] MAYA CORE ONLINE", "[RADAR] SWEEP ACTIVE"]
        rng = random.Random(42)
        self._stars = [
            (rng.random(), rng.random(), rng.uniform(0.7, 2.4), rng.uniform(60, 210))
            for _ in range(120)
        ]

        self._build_ui()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 16)
        root.addStretch(1)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(14)
        btn_row.addStretch(1)
        css = (
            "QPushButton { color:#D2F8FF; background:rgba(6,38,52,0.78);"
            "border:1px solid #35D7F2; border-radius:4px; padding:8px 22px;"
            "font-family:Consolas; font-size:11px; letter-spacing:2px; font-weight:600; }"
            "QPushButton:hover { background:rgba(53,215,242,0.24); }"
        )
        b_file = QPushButton("OPEN FILE")
        b_file.setStyleSheet(css)
        b_file.clicked.connect(lambda: self._on_attach and self._on_attach())
        b_log = QPushButton("SYSTEM LOG")
        b_log.setStyleSheet(css)
        b_log.clicked.connect(lambda: self._on_open_log and self._on_open_log())
        b_sw = QPushButton("GUI [V]")
        b_sw.setStyleSheet(css)
        b_sw.clicked.connect(lambda: self._on_switch and self._on_switch())
        btn_row.addWidget(b_file)
        btn_row.addWidget(b_log)
        btn_row.addWidget(b_sw)
        btn_row.addStretch(1)
        root.addLayout(btn_row)
        root.addSpacing(86)

        bar = QHBoxLayout()
        bar.setSpacing(10)
        self._input = QLineEdit()
        self._input.setPlaceholderText("Enter command or ask M.A.Y.A. anything...")
        self._input.setStyleSheet(
            "QLineEdit { color:#E0FAFF; background:rgba(4,22,32,0.86);"
            "border:1px solid #1E829A; border-radius:4px; padding:9px 14px; font-family:Consolas; font-size:12px; }"
        )
        self._input.returnPressed.connect(self._submit)
        send = QPushButton("SEND")
        send.setStyleSheet(css)
        send.clicked.connect(self._submit)
        bar.addWidget(self._input, 1)
        bar.addWidget(send)
        root.addLayout(bar)

    def _submit(self):
        txt = self._input.text().strip()
        if not txt:
            return
        self._input.clear()
        if self._on_send:
            self._on_send(txt)

    def _tick(self):
        self._angle = (self._angle + 2.0) % 360.0
        self._wave_t += 0.16
        self.update()

    def pause_animation(self):
        if hasattr(self, "_timer") and self._timer.isActive():
            self._timer.stop()

    def resume_animation(self):
        if hasattr(self, "_timer") and not self._timer.isActive():
            self._timer.start(45)

    def showEvent(self, ev):
        super().showEvent(ev)
        self.resume_animation()

    def hideEvent(self, ev):
        self.pause_animation()
        super().hideEvent(ev)

    def set_metrics(self, cpu: float, ram: float, gpu: float = 0.0, temp: float = 0.0):
        self._cpu, self._ram, self._gpu, self._temp = cpu, ram, gpu, temp

    def set_state(self, state: str):
        self._state = (state or "IDLE").upper()

    def append_log(self, msg: str):
        clean = str(msg).strip()
        if not clean:
            return
        self._logs.append(clean[:56])
        self._logs = self._logs[-6:]

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cyan = QColor("#35D7F2")
        cyan_soft = QColor(53, 215, 242, 85)
        cyan_faint = QColor(53, 215, 242, 42)

        # Deep cosmic backdrop + faint architectural grid
        bg = QRadialGradient(w * 0.5, h * 0.44, max(w, h) * 0.72)
        bg.setColorAt(0.0, QColor("#062636"))
        bg.setColorAt(0.58, QColor("#02111A"))
        bg.setColorAt(1.0, QColor("#01070C"))
        p.fillRect(0, 0, w, h, bg)

        p.setPen(QPen(QColor(53, 215, 242, 16), 1.0))
        step = 64
        for gx in range(0, w, step):
            p.drawLine(gx, 0, gx, h)
        for gy in range(0, h, step):
            p.drawLine(0, gy, w, gy)

        # Starfield
        p.setPen(Qt.PenStyle.NoPen)
        for sx, sy, sr, sa in self._stars:
            px = (sx * w + math.sin(self._wave_t * 0.06 + sy * 7.0) * 5.0) % w
            py = sy * h
            p.setBrush(QColor(175, 242, 255, int(sa * 0.7)))
            p.drawEllipse(QPointF(px, py), sr, sr)

        # Reset brush to NoBrush! (Prevents solid cyan fill bug on gauges/radar!)
        p.setBrush(Qt.BrushStyle.NoBrush)

        # Top-left 4 HOLLOW mini circular gauges with tick rings
        mini_vals = [("CPU", self._cpu), ("RAM", self._ram), ("GPU", self._gpu), ("TMP", self._temp)]
        for i, (lbl, val) in enumerate(mini_vals):
            cx, cy, r = 46 + i * 58, 44, 21
            rect = QRectF(cx - r, cy - r, r * 2, r * 2)
            p.setBrush(QColor(2, 20, 30, 140))
            p.setPen(QPen(cyan_faint, 2.0))
            p.drawEllipse(rect)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(cyan, 3.0))
            p.drawArc(rect, 90 * 16, -int((_clamp(val) / 100.0) * 360 * 16))
            p.setPen(QColor("#E6FCFF"))
            p.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
            p.drawText(QRectF(cx - r, cy - 11, r * 2, 14), Qt.AlignmentFlag.AlignCenter, f"{int(val)}")
            p.setPen(QColor(145, 215, 232))
            p.setFont(QFont("Consolas", 6))
            p.drawText(QRectF(cx - r, cy + 3, r * 2, 12), Qt.AlignmentFlag.AlignCenter, lbl)

        # Title next to radar
        p.setPen(QColor("#E8FCFF"))
        p.setFont(QFont("Consolas", 17, QFont.Weight.Bold))
        p.drawText(224, 152, "M.A.Y.A.")
        p.setPen(QColor(135, 210, 226))
        p.setFont(QFont("Consolas", 8))
        p.drawText(224, 168, "NEURAL COGNITIVE ASSISTANT // OS v4.2")

        # Hollow spinning Radar left
        rcx, rcy, rr = 112, 168, 76
        p.setBrush(QColor(2, 22, 32, 155))
        p.setPen(QPen(cyan_soft, 1.2))
        p.drawEllipse(QPointF(rcx, rcy), rr, rr)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for frac in (0.33, 0.66):
            p.setPen(QPen(cyan_faint, 1.0))
            p.drawEllipse(QPointF(rcx, rcy), rr * frac, rr * frac)
        p.setPen(QPen(cyan_faint, 1.0))
        p.drawLine(QPointF(rcx - rr, rcy), QPointF(rcx + rr, rcy))
        p.drawLine(QPointF(rcx, rcy - rr), QPointF(rcx, rcy + rr))
        sweep = QRadialGradient(rcx, rcy, rr)
        sweep.setColorAt(0.0, QColor(53, 215, 242, 130))
        sweep.setColorAt(1.0, QColor(53, 215, 242, 10))
        p.setBrush(sweep)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPie(QRectF(rcx - rr, rcy - rr, rr * 2, rr * 2), int(-self._angle * 16), 44 * 16)
        p.setBrush(QColor("#D8FCFF"))
        p.drawEllipse(QPointF(rcx + 28, rcy - 22), 2.5, 2.5)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QColor(135, 215, 232))
        p.setFont(QFont("Consolas", 8))
        p.drawText(36, 264, "RADAR // LOCAL GRID")

        # Top-right clock & hollow INTEGRITY ring
        p.setPen(QColor("#E8FCFF"))
        p.setFont(QFont("Consolas", 14, QFont.Weight.Bold))
        p.drawText(w - 292, 46, time.strftime("%H:%M:%S UTC"))
        p.setPen(QColor(145, 215, 232))
        p.setFont(QFont("Consolas", 9))
        p.drawText(w - 238, 64, time.strftime("%Y.%m.%d"))

        integrity = _clamp(100.0 - (self._cpu * 0.25 + self._ram * 0.15))
        icx, icy, ir = w - 92, 76, 54
        irect = QRectF(icx - ir, icy - ir, ir * 2, ir * 2)
        p.setBrush(QColor(2, 20, 30, 140))
        p.setPen(QPen(cyan_faint, 5.0))
        p.drawEllipse(irect)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(cyan, 6.0))
        p.drawArc(irect, 90 * 16, -int((integrity / 100.0) * 360 * 16))
        p.setPen(QColor("#EDFDFF"))
        p.setFont(QFont("Consolas", 17, QFont.Weight.Bold))
        p.drawText(QRectF(icx - ir, icy - 18, ir * 2, 26), Qt.AlignmentFlag.AlignCenter, f"{integrity:.1f}%")
        p.setPen(QColor(145, 220, 235))
        p.setFont(QFont("Consolas", 6))
        p.drawText(QRectF(icx - ir, icy + 10, ir * 2, 16), Qt.AlignmentFlag.AlignCenter, "INTEGRITY // SECURE")

        # Multi-ring ticked CENTER SCANNER (matches concept closely!)
        ccx, ccy, cr = w * 0.5, h * 0.44, min(w, h) * 0.21
        halo = QRadialGradient(ccx, ccy, cr * 1.45)
        halo.setColorAt(0.0, QColor(53, 215, 242, 48))
        halo.setColorAt(0.6, QColor(53, 215, 242, 14))
        halo.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QPointF(ccx, ccy), cr * 1.45, cr * 1.45)
        p.setBrush(Qt.BrushStyle.NoBrush)

        # 96 precision radial ticks
        for i in range(96):
            ang = math.radians(i * (360.0 / 96.0) + self._angle * 0.15)
            inner_r = cr * (1.03 if i % 4 else 0.99)
            outer_r = cr * (1.09 if i % 4 else 1.14)
            p.setPen(QPen(QColor(53, 215, 242, 155 if i % 4 == 0 else 70), 1.4 if i % 4 == 0 else 1.0))
            p.drawLine(
                QPointF(ccx + math.cos(ang) * inner_r, ccy + math.sin(ang) * inner_r),
                QPointF(ccx + math.cos(ang) * outer_r, ccy + math.sin(ang) * outer_r),
            )

        # Concentric counter-rotating rings & arcs
        p.setPen(QPen(cyan_soft, 1.5))
        p.drawEllipse(QPointF(ccx, ccy), cr * 0.90, cr * 0.90)
        p.setPen(QPen(QColor(53, 215, 242, 65), 1.2, Qt.PenStyle.DashLine))
        p.drawEllipse(QPointF(ccx, ccy), cr * 1.20, cr * 1.20)
        p.setPen(QPen(QColor("#E0FCFF"), 3.2))
        p.drawArc(QRectF(ccx - cr * 0.80, ccy - cr * 0.80, cr * 1.60, cr * 1.60), int(-self._angle * 16), 92 * 16)
        p.setPen(QPen(cyan, 2.2))
        p.drawArc(QRectF(ccx - cr * 0.96, ccy - cr * 0.96, cr * 1.92, cr * 1.92), int(self._angle * 1.3 * 16), 70 * 16)
        p.drawArc(QRectF(ccx - cr * 0.96, ccy - cr * 0.96, cr * 1.92, cr * 1.92), int((self._angle * 1.3 + 180) * 16), 55 * 16)

        # Corner reticle brackets
        bk, bl = cr * 1.34, 20
        p.setPen(QPen(cyan, 2.2))
        for sx in (-1, 1):
            for sy in (-1, 1):
                x0, y0 = ccx + sx * bk, ccy + sy * bk
                p.drawLine(QPointF(x0, y0), QPointF(x0 - sx * bl, y0))
                p.drawLine(QPointF(x0, y0), QPointF(x0, y0 - sy * bl))

        p.setPen(cyan)
        p.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        p.drawText(QRectF(ccx - cr, ccy - 40, cr * 2, 20), Qt.AlignmentFlag.AlignCenter, f"STATUS: {self._state}")
        p.setPen(QColor("#F2FDFF"))
        p.setFont(QFont("Consolas", 30, QFont.Weight.Bold))
        p.drawText(QRectF(ccx - cr, ccy - 18, cr * 2, 44), Qt.AlignmentFlag.AlignCenter, "M.A.Y.A.")
        p.setPen(QColor(150, 224, 240))
        p.setFont(QFont("Consolas", 9))
        p.drawText(QRectF(ccx - cr, ccy + 28, cr * 2, 18), Qt.AlignmentFlag.AlignCenter, f"CORE OUTPUT {int(integrity)}%")

        # Right panel: AGENT ROSTER subsystem cards
        px, py, pw, ph = w - 306, 178, 282, 260
        p.setBrush(QColor(3, 22, 32, 178))
        p.setPen(QPen(cyan_soft, 1.0))
        p.drawRoundedRect(QRectF(px, py, pw, ph), 6, 6)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QColor("#E2FCFF"))
        p.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        p.drawText(px + 14, py + 22, "AGENT ROSTER // ACTIVE SUBSYSTEMS")
        roster = [
            ("M.A.Y.A. [PRIMARY CORE]", "ONLINE", 0.94, True),
            ("Researcher", "IDLE", 0.35, False),
            ("Security Scan", "READY", 0.72, False),
            ("Proactive 3.0", "ALWAYS ON", 0.88, False),
            ("Self-Evolution", "AUTO_SAFE", 0.62, False),
        ]
        for i, (name, st, frac, active) in enumerate(roster):
            cy = py + 36 + i * 42
            crect = QRectF(px + 12, cy, pw - 24, 34)
            p.setBrush(QColor(14, 52, 68, 175) if active else QColor(4, 28, 40, 145))
            p.setPen(QPen(cyan if active else cyan_faint, 1.2 if active else 0.8))
            p.drawRoundedRect(crect, 4, 4)
            p.setPen(QColor("#EDFDFF") if active else QColor(180, 225, 238))
            p.setFont(QFont("Consolas", 8, QFont.Weight.Bold if active else QFont.Weight.Normal))
            p.drawText(int(crect.left() + 10), int(cy + 16), name)
            p.setPen(cyan if active else QColor(135, 200, 218))
            p.setFont(QFont("Consolas", 7))
            p.drawText(QRectF(crect.right() - 88, cy + 5, 80, 14), Qt.AlignmentFlag.AlignRight, st)
            # Tiny progress bar inside each card
            p.setBrush(QColor(53, 215, 242, 40))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRect(QRectF(crect.left() + 10, cy + 25, crect.width() - 20, 3))
            p.setBrush(cyan)
            p.drawRect(QRectF(crect.left() + 10, cy + 25, (crect.width() - 20) * frac, 3))

        # Bottom-left framed VOICE RECOGNITION LOG card
        lx, ly, lw, lh = 22, h - 196, 370, 114
        p.setBrush(QColor(3, 22, 32, 178))
        p.setPen(QPen(cyan_soft, 1.0))
        p.drawRoundedRect(QRectF(lx, ly, lw, lh), 6, 6)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QColor("#E2FCFF"))
        p.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        p.drawText(lx + 12, ly + 19, "VOICE RECOGNITION LOG")
        p.setFont(QFont("Consolas", 8))
        for i, line in enumerate(self._logs[-5:]):
            p.setPen(QColor(175, 238, 250))
            p.drawText(lx + 12, ly + 37 + i * 15, f"> {line}")

        # Bottom-right framed AUDIO / TELEMETRY WAVEFORM card
        wx, wy, ww, wh = w - 306, h - 196, 282, 114
        p.setBrush(QColor(3, 22, 32, 178))
        p.setPen(QPen(cyan_soft, 1.0))
        p.drawRoundedRect(QRectF(wx, wy, ww, wh), 6, 6)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QColor(140, 215, 232))
        p.setFont(QFont("Consolas", 7, QFont.Weight.Bold))
        p.drawText(wx + 12, wy + wh - 10, "AUDIO / TELEMETRY WAVEFORM // 16.0 kHz")
        mid_y = wy + 48
        p.setPen(QPen(cyan_faint, 1.0))
        p.drawLine(QPointF(wx + 12, mid_y), QPointF(wx + ww - 12, mid_y))
        wp = QPainterPath()
        pts = 64
        for i in range(pts):
            t = i / (pts - 1)
            env = math.sin(t * math.pi)
            amp = (30.0 if self._state in ("LISTENING", "SPEAKING") else 18.0) * env
            val = math.sin(i * 1.15 + self._wave_t * 1.8) * math.cos(i * 0.42 - self._wave_t * 0.9) * amp
            x = wx + 14 + t * (ww - 28)
            y = mid_y + val
            if i == 0:
                wp.moveTo(x, y)
            else:
                wp.lineTo(x, y)
        p.setPen(QPen(QColor(53, 215, 242, 95), 4.0))
        p.drawPath(wp)
        p.setPen(QPen(QColor("#DDFBFF"), 1.6))
        p.drawPath(wp)
