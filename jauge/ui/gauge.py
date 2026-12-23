"""La jauge de l'accueil : les FPS de la dernière mesure, sur une échelle qui va jusqu'aux Hz de l'écran.

L'arc vermillon va des moments lents (1 % low) à la moyenne : plus il est court, plus le jeu est régulier.
Sans mesure, la jauge reste vide. Elle ne montre jamais une note inventée.
"""
import math

from PySide6.QtCore import Property, QEasingCurve, QPointF, QPropertyAnimation, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .glass import animations_enabled
from .theme import C

START, SPAN = 200, 220          # degrés, sens horaire à partir de la gauche
STEPS = (5, 10, 20, 24, 30, 40, 50, 60, 80, 100, 120, 150, 200, 300, 500)


def scale_for(hz, avg):
    """(maximum, pas) : les Hz de l'écran, ou plus haut si le jeu dépasse l'écran."""
    top = max(30, int(hz or 0))
    if avg > top:
        top = int(math.ceil(avg * 1.1 / 20) * 20)
    exact = [s for s in STEPS if top % s == 0 and 4 <= top / s <= 8]
    return top, (exact[0] if exact else next((s for s in STEPS if top / s <= 7), STEPS[-1]))


class Gauge(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(380, 250)
        self.avg = self.low = 0.0
        self.hz = 60
        self._t = 1.0
        self._anim = QPropertyAnimation(self, b"progress", self)
        self._anim.setDuration(600)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    def sizeHint(self):
        return QSize(380, 250)

    def set_hz(self, hz):
        self.hz = hz or 60
        self.update()

    def set_values(self, avg, low, animate=True):
        same = (avg, low) == (self.avg, self.low)
        self.avg, self.low = avg, low
        self.setAccessibleName(f"{avg:.0f} FPS en moyenne" if avg else "Aucune mesure")
        self._anim.stop()
        if animate and avg and not same and animations_enabled():
            self._anim.setStartValue(0.0)
            self._anim.setEndValue(1.0)
            self._anim.start()
        else:
            self.progress = 1.0

    def _get(self):
        return self._t

    def _set(self, v):
        self._t = v
        self.update()

    progress = Property(float, _get, _set)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cx, cy, r = 190.0, 176.0, 150.0
        top, step = scale_for(self.hz, self.avg)

        def angle(v):
            return math.radians(180 - (START - 180) + SPAN * min(v, top) / top)

        def at(radius, a):
            return QPointF(cx + radius * math.cos(a), cy + radius * math.sin(a))

        def arc(v0, v1, color, width):
            a0, a1 = math.degrees(angle(v0)), math.degrees(angle(v1))
            p.setPen(QPen(QColor(color), width, Qt.SolidLine, Qt.FlatCap))
            p.drawArc(QRectF(cx - r, cy - r, 2 * r, 2 * r), int(-a0 * 16), int(-(a1 - a0) * 16))

        arc(0, top, "#2b2b2b", 10)
        avg, low = self.avg * self._t, self.low * self._t
        if self.avg:
            arc(low, avg, C.accent, 10)

        font = QFont(self.font())
        font.setPixelSize(12)
        p.setFont(font)
        minor = step / 4
        n = int(round(top / minor)) if top % minor == 0 else int(top / minor)
        for i in range(n + 1):
            v = i * minor
            big = i % 4 == 0
            a = angle(v)
            p.setPen(QPen(QColor(C.t2 if big else "#4a4a4a"), 1.6 if big else 1.0))
            p.drawLine(at(r - 12, a), at(r - (24 if big else 18), a))
        marks = [v for v in range(0, top + 1, step)]
        if top - marks[-1] > step / 2:
            marks.append(top)
        elif marks[-1] != top:
            marks[-1] = top
        p.setPen(QColor(C.t3))
        for v in marks:
            c = at(r - 38, angle(v))
            p.drawText(QRectF(c.x() - 24, c.y() - 10, 48, 20), Qt.AlignCenter, str(v))

        if self.avg:
            a = angle(avg)
            p.setPen(QPen(QColor("#ffffff"), 3, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(at(r - 26, a), at(r + 9, a))
        big = QFont(self.font())
        big.setPixelSize(64)
        big.setWeight(QFont.DemiBold)
        big.setLetterSpacing(QFont.AbsoluteSpacing, -2)
        p.setFont(big)
        p.setPen(QColor("#ffffff" if self.avg else C.off))
        p.drawText(QRectF(cx - 110, cy - 62, 220, 80), Qt.AlignCenter, f"{avg:.0f}" if self.avg else "–")
        font.setPixelSize(13)
        p.setFont(font)
        p.setPen(QColor(C.t2))
        p.drawText(QRectF(cx - 110, cy + 18, 220, 22), Qt.AlignCenter,
                   "FPS en moyenne" if self.avg else "Pas encore de mesure")
