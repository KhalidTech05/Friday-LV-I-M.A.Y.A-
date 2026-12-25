"""MAYA assistant dashboard HUD.

The widget is intentionally self-contained: the screenshot's layout is painted
as one scene, while the three visible controls remain real Qt widgets.
"""
from __future__ import annotations

import math
import random
import time
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import QLineEdit, QPushButton, QWidget

from gui.theme import C
from gui.style import blend, mono_font, px_font, with_alpha


class HudDashboard(QWidget):
    open_file_clicked = pyqtSignal()
    system_log_clicked = pyqtSignal()
    command_submitted = pyqtSignal(str)
    mute_clicked = pyqtSignal()
    file_dropped = pyqtSignal(str)

    def __init__(self, assistant_name: str = "MAYA", parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setMinimumSize(720, 500)
        self._assistant_name = self._format_assistant_name(assistant_name)
        self._state = "LISTENING"
        self._muted = False
        self._audio_level = 0.0
        self._phase = 0.0
        self._detail_mode = False
        self._metrics = [72.0, 67.0, 87.0, 76.0]
        self._events = [
            "CALIBRATING SENSOR ARRAY...",
            "AWAITING COMMAND INPUT",
            "ATMOSPHERIC PRESSURE STABLE",
            "THREAT ASSESSMENT: NONE DETECTED",
            "DIAGNOSTIC SWEEP COMPLETE",
            "COMMUNICATIONS LINK STABLE",
        ]
        self._stars = []
        rng = random.Random(15)
        for _ in range(105):
            self._stars.append((rng.random(), rng.random(),
                                rng.choice((0.5, 0.7, 0.9, 1.2, 1.6)),
                                rng.uniform(0.12, 0.55)))

        self.input = QLineEdit(self)
        self.input.setPlaceholderText("Talk to MAYA or type a command...")
        self.input.setFont(px_font(11, mono=True))
        self.input.setStyleSheet(f"""
            QLineEdit {{
                color: {C.TEXT}; background: rgba(28, 14, 29, 225);
                border: 1px solid {C.BORDER_B}; border-radius: 2px;
                padding: 5px 10px; selection-background-color: {C.PRI_GHO};
            }}
            QLineEdit:focus {{ border-color: {C.PRI}; }}
        """)
        self.input.returnPressed.connect(self._submit)

        self.open_button = QPushButton("OPEN FILE", self)
        self.system_button = QPushButton("SYSTEM LOG", self)
        self.send_button = QPushButton("SEND", self)
        self.mic_button = QPushButton("MIC", self)
        for button in (self.open_button, self.system_button):
            button.setFont(px_font(10, QFont.Weight.Bold, mono=True, spacing=1.0))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFixedSize(112, 29)
            button.setStyleSheet(f"""
                QPushButton {{ color: {C.TEXT}; background: rgba(35, 18, 33, 225);
                    border: 1px solid {C.BORDER_B}; border-radius: 2px;
                    padding: 3px 8px; }}
                QPushButton:hover {{ color: {C.WHITE}; border-color: {C.PRI};
                    background: rgba(68, 34, 58, 235); }}
                QPushButton:pressed {{ background: {C.PRI_GHO}; }}
            """)
        for button in (self.send_button, self.mic_button):
            button.setFont(px_font(9, QFont.Weight.Bold, mono=True, spacing=0.8))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFixedHeight(34)
            button.setStyleSheet(f"""
                QPushButton {{ color: {C.TEXT}; background: rgba(35, 18, 33, 225);
                    border: 1px solid {C.BORDER_B}; border-radius: 2px;
                    padding: 4px 9px; }}
                QPushButton:hover {{ color: {C.WHITE}; border-color: {C.PRI}; }}
            """)
        self.send_button.setFixedWidth(64)
        self.mic_button.setFixedWidth(42)
        self.open_button.clicked.connect(self.open_file_clicked.emit)
        self.system_button.clicked.connect(self.system_log_clicked.emit)
        self.send_button.clicked.connect(self._submit)
        self.mic_button.clicked.connect(self.mute_clicked.emit)

        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._animate)
        self._clock_timer.start(33)
        self._resize_controls()

    def _submit(self):
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self.command_submitted.emit(text)

    def set_state(self, state: str) -> None:
        self._state = str(state or "LISTENING").upper()
        self.update()

    @staticmethod
    def _format_assistant_name(name: str) -> str:
        # MAYA is the fixed product identity; ignore stale/custom legacy values.
        return "MAYA"

    def set_assistant_name(self, name: str) -> None:
        self._assistant_name = self._format_assistant_name(name)
        self.update()

    def set_muted(self, muted: bool) -> None:
        self._muted = bool(muted)
        self.mic_button.setText("MIC OFF" if self._muted else "MIC")
        self.update()

    def set_audio_level(self, level: float) -> None:
        try:
            self._audio_level = max(0.0, min(1.0, float(level)))
        except (TypeError, ValueError):
            return

    def set_metrics(self, values) -> None:
        try:
            self._metrics = [max(0.0, min(100.0, float(v))) for v in values[:4]]
        except Exception:
            return
        self.update()

    def add_event(self, message: str) -> None:
        msg = " ".join(str(message).split())
        if not msg:
            return
        self._events.append(msg.upper()[:70])
        self._events = self._events[-6:]
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._resize_controls()

    def _resize_controls(self):
        w, h = max(1, self.width()), max(1, self.height())
        cx = w * 0.5
        button_y = int(h * 0.662)
        self.open_button.setGeometry(int(cx - 118), button_y, 112, 29)
        self.system_button.setGeometry(int(cx + 6), button_y, 112, 29)
        input_y = h - 42
        self.input.setGeometry(20, input_y, max(180, w - 184), 34)
        self.send_button.setGeometry(w - 154, input_y, 64, 34)
        self.mic_button.setGeometry(w - 84, input_y, 42, 34)

    def _animate(self):
        self._phase = (self._phase + 0.035) % (2 * math.pi)
        self._audio_level *= 0.91
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor(C.BG))
        self._paint_background(p, w, h)
        self._paint_top(p, w, h)
        self._paint_radar(p, w, h)
        self._paint_left_status(p, w, h)
        self._paint_core(p, w, h)
        self._paint_right_panels(p, w, h)
        self._paint_wave(p, w, h)
        p.end()

    def _paint_background(self, p: QPainter, w: int, h: int):
        g = QRadialGradient(w * 0.5, h * 0.43, max(w, h) * 0.72)
        g.setColorAt(0.0, with_alpha(C.PRI, 0.10))
        g.setColorAt(0.55, with_alpha(C.PRI, 0.045))
        g.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.fillRect(self.rect(), g)
        for x, y, radius, alpha in self._stars:
            c = with_alpha(C.WHITE, alpha)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            px, py = x * w, y * h
            p.drawEllipse(QPointF(px, py), radius, radius * 0.72)

    @staticmethod
    def _set_font(p: QPainter, size: int, mono=True, bold=False, spacing=0.0):
        f = (mono_font(size, QFont.Weight.Bold if bold else QFont.Weight.Normal)
             if mono else px_font(size, QFont.Weight.Bold if bold else QFont.Weight.Normal))
        if spacing:
            f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
        p.setFont(f)

    def _draw_text(self, p, x, y, text, size=8, color=None, bold=False,
                   mono=True, spacing=0.0, align=Qt.AlignmentFlag.AlignLeft,
                   width=1000):
        self._set_font(p, size, mono=mono, bold=bold, spacing=spacing)
        p.setPen(QPen(QColor(color or C.TEXT), 1))
        p.drawText(QRectF(x, y - size - 2, width, size + 6),
                   align | Qt.AlignmentFlag.AlignVCenter, str(text))

    def _draw_panel(self, p, rect: QRectF):
        p.setBrush(with_alpha(C.PANEL, 0.92))
        p.setPen(QPen(QColor(C.BORDER_B), 1))
        path = QPainterPath()
        cut = 6
        x, y, r, b = rect.left(), rect.top(), rect.right(), rect.bottom()
        path.moveTo(x + cut, y)
        path.lineTo(r - cut, y)
        path.lineTo(r, y + cut)
        path.lineTo(r, b - cut)
        path.lineTo(r - cut, b)
        path.lineTo(x + cut, b)
        path.lineTo(x, b - cut)
        path.lineTo(x, y + cut)
        path.closeSubpath()
        p.drawPath(path)
        # Small illuminated corner brackets, as in the reference image.
        p.setPen(QPen(QColor(C.PRI), 1.3))
        s = 8
        p.drawLine(QPointF(x, y + s), QPointF(x, y))
        p.drawLine(QPointF(x, y), QPointF(x + s, y))
        p.drawLine(QPointF(r - s, b), QPointF(r, b))
        p.drawLine(QPointF(r, b - s), QPointF(r, b))

    def _paint_top(self, p, w, h):
        self._draw_text(p, 20, 11, "MAYA INTELLIGENCE", 7,
                        blend(C.PRI, 0.65), bold=True, spacing=1.8)
        # Compact day strip across the top centre.
        today = datetime.now()
        count = 23
        start_x = w * 0.332
        strip_w = w * 0.36
        cell_w = strip_w / count
        y = 12
        for day in range(1, count + 1):
            x = start_x + (day - 1) * cell_w
            active = day == min(today.day, count)
            rect = QRectF(x, y, cell_w - 3, 12)
            p.setBrush(QColor(C.PRI) if active else with_alpha(C.PANEL2, 0.78))
            p.setPen(QPen(QColor(C.PRI_DIM if active else C.BORDER), 0.7))
            p.drawRoundedRect(rect, 1, 1)
            p.setPen(QPen(QColor(C.DARK) if active else blend(C.PRI, 0.55), 1))
            self._set_font(p, 6, True, active)
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, f"{day:02d}")
        self._set_font(p, 16, True, True)
        p.setPen(QPen(QColor(C.PRI), 1))
        p.drawText(QRectF(w - 150, 0, 132, 23),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                   time.strftime("%H:%M:%S"))
        self._set_font(p, 8, True)
        p.setPen(QPen(blend(C.PRI, 0.7), 1))
        p.drawText(QRectF(w - 150, 19, 132, 15),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                   today.strftime("%Y.%m.%d"))

        # Four small instrument dials in the upper-left corner.
        for i, value in enumerate(self._metrics):
            cx = 36 + i * 41
            cy = 55
            r = 14
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(with_alpha(C.BORDER_B, 0.70), 1))
            p.drawEllipse(QPointF(cx, cy), r, r)
            p.setPen(QPen(QColor(C.PRI), 1.5))
            p.drawArc(QRectF(cx-r, cy-r, 2*r, 2*r), 90 * 16,
                      -int(360 * 16 * value / 100))
            self._set_font(p, 7, True, True)
            p.setPen(QPen(QColor(C.TEXT), 1))
            p.drawText(QRectF(cx-r, cy-5, 2*r, 11),
                       Qt.AlignmentFlag.AlignCenter, f"{value:.0f}")

    def _paint_radar(self, p, w, h):
        cx, cy = w * 0.094, h * 0.232
        r = min(w * 0.11, h * 0.108)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k in range(1, 5):
            rr = r * k / 4
            p.setPen(QPen(with_alpha(C.PRI_DIM, 0.34), 0.8))
            p.drawEllipse(QPointF(cx, cy), rr, rr)
        p.setPen(QPen(with_alpha(C.PRI_DIM, 0.30), 0.7))
        p.drawLine(QPointF(cx-r, cy), QPointF(cx+r, cy))
        p.drawLine(QPointF(cx, cy-r), QPointF(cx, cy+r))
        # A translucent scan sector and rotating sweep line.
        p.save()
        p.translate(cx, cy)
        p.rotate((self._phase * 16) % 360)
        sector = QPainterPath()
        sector.moveTo(0, 0)
        sector.arcTo(QRectF(-r, -r, 2*r, 2*r), 0, 68)
        sector.closeSubpath()
        p.fillPath(sector, with_alpha(C.PRI, 0.12))
        p.setPen(QPen(QColor(C.PRI), 1.0))
        p.drawLine(QPointF(0, 0), QPointF(r, 0))
        p.restore()
        for bx, by in ((-0.45, -0.30), (0.28, -0.18), (-0.18, 0.25),
                       (0.48, 0.43), (0.05, -0.64)):
            p.setBrush(with_alpha(C.ACC2, 0.88))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(cx + bx*r, cy + by*r), 1.5, 1.5)
        self._draw_text(p, 18, cy + r + 17, "RADAR // LOCAL GRID", 6,
                        blend(C.PRI, 0.68), bold=True, spacing=0.7)
        self._draw_text(p, cx + r + 18, cy + r + 17, "CONTACTS: 5", 6,
                        blend(C.PRI, 0.68), bold=True, spacing=0.7)

    def _paint_left_status(self, p, w, h):
        x = 20
        y = h * 0.70
        width = w * 0.157
        rows = (("POWER GRID", 81), ("SHIELD ARRAY", 84),
                ("STRUCTURAL INTEGRITY", 85))
        for i, (label, value) in enumerate(rows):
            yy = y + i * 18
            self._draw_text(p, x, yy, label, 7, blend(C.TEXT, 0.86),
                            bold=True, spacing=0.55)
            self._draw_text(p, x + width - 31, yy, f"{value}%", 7,
                            blend(C.TEXT, 0.9), bold=True,
                            align=Qt.AlignmentFlag.AlignRight, width=31)
            by = yy + 4
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(with_alpha(C.PRI_DIM, 0.46))
            p.drawRect(QRectF(x, by + 7, width, 2))
            p.setBrush(QColor(C.PRI))
            p.drawRect(QRectF(x, by + 7, width * value / 100, 2))

        # Keep the recognition log clear of the fixed command-entry footer.
        # On shorter windows, reduce the number of visible log rows instead
        # of allowing the last rows to sit underneath the input controls.
        footer_top = h - 42
        log_bottom = footer_top - 24  # leave a visible gap above the footer
        status_bottom = y + 50       # bottom of the three status indicators
        available = max(0.0, log_bottom - (status_bottom + 8) - 14)
        visible_count = min(6, max(1, 1 + int(available // 10)))
        visible_events = self._events[-visible_count:]
        title_y = log_bottom - 14 - (len(visible_events) - 1) * 10
        self._draw_text(p, x, title_y, "VOICE RECOGNITION LOG", 7,
                        blend(C.PRI, 0.83), bold=True, spacing=0.9)
        for i, line in enumerate(visible_events):
            self._draw_text(p, x, title_y + 14 + i * 10, "> " + line, 6,
                            blend(C.PRI, 0.70), spacing=0.1)

    def _paint_core(self, p, w, h):
        cx, cy = w * 0.5, h * 0.415
        r = min(h * 0.214, w * 0.18)
        # Four open focus corners.
        corner = r * 1.28
        arm = 18
        p.setPen(QPen(QColor(C.PRI), 1.5))
        for sx in (-1, 1):
            for sy in (-1, 1):
                x = cx + sx * corner
                y = cy + sy * corner
                p.drawLine(QPointF(x, y), QPointF(x - sx*arm, y))
                p.drawLine(QPointF(x, y), QPointF(x, y - sy*arm))
        # Outer dotted track.
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(with_alpha(C.PRI_DIM, 0.46), 1, Qt.PenStyle.DotLine))
        p.drawEllipse(QPointF(cx, cy), r * 1.12, r * 1.12)
        p.setPen(QPen(with_alpha(C.PRI, 0.42), 1.2, Qt.PenStyle.DotLine))
        p.drawEllipse(QPointF(cx, cy), r * 0.98, r * 0.98)
        # Fine inner dotted track.
        p.setPen(QPen(with_alpha(C.PRI_DIM, 0.42), 0.9, Qt.PenStyle.DotLine))
        p.drawEllipse(QPointF(cx, cy), r * 0.77, r * 0.77)
        p.setPen(QPen(with_alpha(C.PRI, 0.62), 1.0))
        p.drawEllipse(QPointF(cx, cy), r * 0.57, r * 0.57)
        p.setPen(QPen(with_alpha(C.PRI_DIM, 0.46), 0.9))
        p.drawEllipse(QPointF(cx, cy), r * 0.43, r * 0.43)
        # Rotating scan arc, white on cyan.
        p.setPen(QPen(with_alpha(C.PRI_DIM, 0.68), 3.0))
        p.drawArc(QRectF(cx-r, cy-r, 2*r, 2*r), 0, 360*16)
        p.setPen(QPen(with_alpha(C.WHITE, 0.92), 3.0, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        p.drawArc(QRectF(cx-r, cy-r, 2*r, 2*r),
                  int((120 + math.sin(self._phase) * 25) * 16), -104 * 16)
        # Fine outer orbit dots.
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(34):
            a = (i / 34) * math.tau + self._phase * 0.18
            rr = r * 1.05
            p.setBrush(with_alpha(C.PRI, 0.66 if i % 3 == 0 else 0.34))
            p.drawEllipse(QPointF(cx + math.cos(a)*rr, cy + math.sin(a)*rr),
                          1.3 if i % 3 == 0 else 0.8,
                          1.3 if i % 3 == 0 else 0.8)
        state_label = {
            "SPEAKING": "TRANSMITTING",
            "THINKING": "PROCESSING",
            "LISTENING": "SCANNING",
            "SLEEPING": "STANDBY",
            "MUTED": "MICROPHONE MUTED",
            "INITIALISING": "INITIALISING",
        }.get(self._state, self._state.replace("_", " ")[:18])
        self._set_font(p, 9, True, True)
        p.setPen(QPen(QColor(C.PRI), 1))
        p.drawText(QRectF(cx-r, cy-r*0.34, 2*r, 18),
                   Qt.AlignmentFlag.AlignCenter, state_label)
        self._set_font(p, 26, False, True)
        p.setPen(QPen(QColor(C.WHITE), 1))
        p.drawText(QRectF(cx-r*1.05, cy-r*0.10, 2.1*r, 39),
                   Qt.AlignmentFlag.AlignCenter, self._assistant_name)
        self._set_font(p, 7, True, True)
        p.setPen(QPen(blend(C.PRI, 0.72), 1))
        sub = "CORE OUTPUT 85%" if not self._detail_mode else self._state
        p.drawText(QRectF(cx-r, cy+r*0.27, 2*r, 15),
                   Qt.AlignmentFlag.AlignCenter, sub)
        self._set_font(p, 6, True)
        p.setPen(QPen(blend(C.PRI, 0.60), 1))
        p.drawText(QRectF(cx-r, h * 0.713, 2*r, 12),
                   Qt.AlignmentFlag.AlignCenter, "TAP CORE TO TOGGLE STATUS")

    def _paint_right_panels(self, p, w, h):
        # Integrity dial.
        cx, cy, r = w * 0.94, h * 0.145, h * 0.078
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(with_alpha(C.BORDER_B, 0.46), 3))
        p.drawEllipse(QPointF(cx, cy), r, r)
        p.setPen(QPen(QColor(C.PRI), 3.0))
        p.drawArc(QRectF(cx-r, cy-r, 2*r, 2*r), 90*16, -int(360*16*0.86))
        p.setPen(QPen(with_alpha(C.PRI, 0.32), 1))
        p.drawEllipse(QPointF(cx, cy), r*0.80, r*0.80)
        self._set_font(p, 21, True, True)
        p.setPen(QPen(QColor(C.TEXT), 1))
        p.drawText(QRectF(cx-r, cy-12, 2*r, 25), Qt.AlignmentFlag.AlignCenter, "86")
        self._set_font(p, 6, True, True, 0.8)
        p.setPen(QPen(blend(C.PRI, 0.78), 1))
        p.drawText(QRectF(cx-r, cy+9, 2*r, 12), Qt.AlignmentFlag.AlignCenter, "INTEGRITY")

        rx, rw = w * 0.822, w * 0.163
        weather = QRectF(rx, h * 0.253, rw, h * 0.183)
        self._draw_panel(p, weather)
        self._draw_text(p, rx + 9, weather.top() + 13,
                        "WEATHER · LOCAL · NOW 31.8°", 7, blend(C.PRI, 0.82),
                        bold=True, spacing=0.65)
        for i, (day, temp) in enumerate((("TODAY", "33° / 24°"),
                                         ("TOMORROW", "33° / 25°"),
                                         ("IN 2 DAYS", "34° / 23°"),
                                         ("IN 3 DAYS", "34° / 26°"))):
            yy = weather.top() + 34 + i * 18
            self._draw_text(p, rx + 9, yy, day, 7, blend(C.TEXT, 0.8))
            # Simple cloud icon drawn in the screenshot's cyan-white style.
            ix, iy = rx + rw * 0.48, yy - 2
            p.setPen(QPen(with_alpha(C.ACC2, 0.90), 1))
            p.setBrush(with_alpha(C.ACC2, 0.88))
            p.drawEllipse(QPointF(ix, iy), 3, 2.5)
            p.drawEllipse(QPointF(ix + 4, iy - 1), 3.5, 3)
            p.drawEllipse(QPointF(ix + 8, iy), 3, 2.5)
            p.drawLine(QPointF(ix - 2, iy + 2), QPointF(ix + 10, iy + 2))
            self._draw_text(p, rx + rw - 74, yy, temp, 7,
                            blend(C.TEXT, 0.82), align=Qt.AlignmentFlag.AlignRight,
                            width=66)

        roster = QRectF(rx, h * 0.456, rw, h * 0.255)
        self._draw_panel(p, roster)
        self._draw_text(p, rx + 9, roster.top() + 14, "AGENT ROSTER", 7,
                        blend(C.PRI, 0.84), bold=True, spacing=0.85)
        agents = ("MAYA", "Research", "Coding", "Learning", "Creative",
                  "Thor", "Pepper", "Vision", "Shuri")
        for i, name in enumerate(agents):
            yy = roster.top() + 31 + i * 14
            active = i == 0
            p.setPen(QPen(QColor(C.PRI if active else C.PRI_DIM), 1))
            p.setBrush(QColor(C.PRI if active else C.PRI_DIM))
            p.drawEllipse(QPointF(rx + 12, yy - 1), 2.1, 2.1)
            self._draw_text(p, rx + 20, yy + 2, name, 7,
                            blend(C.TEXT if active else C.PRI_DIM, 0.9 if active else 0.75),
                            bold=active)

    def _paint_wave(self, p, w, h):
        x0, x1 = w * 0.80, w * 0.985
        mid = h * 0.91
        amp = 7 + self._audio_level * 17
        path = QPainterPath()
        path.moveTo(x0, mid)
        steps = 72
        for i in range(1, steps + 1):
            x = x0 + (x1 - x0) * i / steps
            envelope = 0.40 + 0.60 * abs(math.sin(i * 0.17 + self._phase * 2.8))
            y = mid + math.sin(i * 0.54 + self._phase * 3.0) * amp * envelope
            path.lineTo(x, y)
        p.setPen(QPen(with_alpha(C.PRI, 0.28), 4.5))
        p.drawPath(path)
        p.setPen(QPen(QColor(C.PRI), 1.35))
        p.drawPath(path)
        p.setPen(QPen(with_alpha(C.PRI_DIM, 0.34), 0.7, Qt.PenStyle.DotLine))
        p.drawLine(QPointF(x0, mid + 17), QPointF(x1, mid + 17))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            w, h = self.width(), self.height()
            cx, cy = w * 0.5, h * 0.415
            radius = min(h * 0.214, w * 0.18) * 0.55
            dx, dy = event.position().x() - cx, event.position().y() - cy
            if dx*dx + dy*dy <= radius*radius:
                self._detail_mode = not self._detail_mode
                self.update()
                event.accept()
                return
        super().mousePressEvent(event)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if urls and (Path(urls[0].toLocalFile()).is_file()
                         or Path(urls[0].toLocalFile()).is_dir()):
                event.acceptProposedAction()
                return
        event.ignore()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if Path(path).is_file() or Path(path).is_dir():
                self.file_dropped.emit(path)
                event.acceptProposedAction()
                return
        event.ignore()
