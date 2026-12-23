"""Bouton « verre liquide » : portage natif (PySide6) de l'effet Liquid Glass des composants web.

Ce qui est repris du composant d'origine :
- la matière : verre givré translucide, liseré spéculaire en haut, ombrage des flancs, ombre douce ;
- le reflet qui suit le pointeur (léger au survol, plein à l'appui) ;
- les ressorts : appui qui fait gonfler, relâchement qui rebondit, étirement quand on glisse en appuyant
  (mêmes durées et rebonds, même résolution analytique du ressort amorti) ;
- le respect du réglage Windows « Afficher les animations » : sans animations, seul le reflet reste.

Ce qui ne peut pas l'être hors navigateur : la vraie réfraction de ce qui se trouve derrière le bouton.
Le verre est imité par la lumière (dégradés et reflets), pas par une déformation du fond.

Le bouton dessine son verre avec une marge `PAD` tout autour : c'est la place qu'il prend pour gonfler et
s'étirer sans être rogné. Les fabriques de boutons ajoutent donc 2 * PAD à la hauteur voulue.
"""
import ctypes
import math

from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import (QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)
from PySide6.QtWidgets import QPushButton

PAD = 4

# (durée en s, rebond) : valeurs du composant d'origine
SPRINGS = {
    "press": (0.24, 0.2),
    "release": (0.5, 0.42),
    "glow": (0.42, 0.0),
    "track": (0.18, 0.0),
}


class Spring:
    """Ressort amorti résolu analytiquement (pas d'intégration pas à pas : stable à tout pas de temps)."""

    def __init__(self, value=0.0, timing=SPRINGS["track"]):
        self.value = self.target = float(value)
        self.velocity = 0.0
        self.configure(timing)

    def configure(self, timing):
        duration, bounce = timing
        omega = 2 * math.pi / duration
        self.stiffness = omega * omega
        self.damping = (4 * math.pi * (1 - bounce) / duration if bounce >= 0
                        else 4 * math.pi / (duration * (1 + bounce)))
        return self

    def to(self, target, timing):
        self.configure(timing).target = float(target)

    @property
    def settled(self):
        return self.value == self.target and self.velocity == 0

    def step(self, dt):
        if self.settled or dt <= 0:
            return
        omega = math.sqrt(self.stiffness)
        zeta = self.damping / (2 * omega)
        x0, v0 = self.value - self.target, self.velocity
        if zeta < 1:
            wd = omega * math.sqrt(1 - zeta * zeta)
            decay = math.exp(-zeta * omega * dt)
            a, b = x0, (v0 + zeta * omega * x0) / wd
            c, s = math.cos(wd * dt), math.sin(wd * dt)
            x = decay * (a * c + b * s)
            v = decay * ((b * wd - zeta * omega * a) * c - (a * wd + zeta * omega * b) * s)
        elif zeta == 1:
            decay = math.exp(-omega * dt)
            b = v0 + omega * x0
            x = decay * (x0 + b * dt)
            v = decay * (b - omega * (x0 + b * dt))
        else:
            root = omega * math.sqrt(zeta * zeta - 1)
            r1, r2 = -zeta * omega + root, -zeta * omega - root
            c2 = (v0 - r1 * x0) / (r2 - r1)
            c1 = x0 - c2
            e1, e2 = math.exp(r1 * dt), math.exp(r2 * dt)
            x = c1 * e1 + c2 * e2
            v = c1 * r1 * e1 + c2 * r2 * e2
        scale = max(1.0, abs(self.target), abs(x0))
        if abs(x) < 1e-4 * scale and abs(v) < 1e-3 * scale:
            self.value, self.velocity = self.target, 0.0
        else:
            self.value, self.velocity = self.target + x, v


def rubber_band(offset, limit, coefficient=0.55):
    if limit <= 0:
        return 0.0
    m = abs(offset)
    return math.copysign(limit * (1 - 1 / (m * coefficient / limit + 1)), offset)


def animations_enabled() -> bool:
    """Réglage Windows « Afficher les animations dans Windows » (Accessibilité > Effets visuels)."""
    try:
        flag = ctypes.c_int(1)
        ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(flag), 0)   # SPI_GETCLIENTAREAANIMATION
        return bool(flag.value)
    except Exception:
        return True


_SHADOWS: dict = {}


def _shadow(w: int, h: int, radius: float) -> QPixmap:
    """Ombre douce (deux couches comme l'original : 0 2px 8px et 0 8px 24px -6px), floutée par réduction /
    agrandissement lissé, mise en cache par taille."""
    key = (w, h, round(radius, 1))
    pm = _SHADOWS.get(key)
    if pm is not None:
        return pm
    m = 28
    k = 0.25                                                    # dessin réduit : l'agrandissement lisse = flou
    small = QImage(max(1, int((w + 2 * m) * k)), max(1, int((h + 2 * m) * k)), QImage.Format_ARGB32_Premultiplied)
    small.fill(0)
    p = QPainter(small)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.scale(k, k)
    p.setPen(Qt.NoPen)
    for dy, grow, alpha in ((2, 0, 26), (8, -6, 41)):           # 0.10 et 0.16 d'opacité
        p.setBrush(QColor(0, 0, 0, alpha))
        r = QRectF(m - grow, m - grow + dy, w + 2 * grow, h + 2 * grow)
        p.drawRoundedRect(r, radius, radius)
    p.end()
    pm = QPixmap.fromImage(small.scaled(w + 2 * m, h + 2 * m, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
    if len(_SHADOWS) > 64:
        _SHADOWS.pop(next(iter(_SHADOWS)))
    _SHADOWS[key] = pm
    return pm


class GlassButton(QPushButton):
    """Bouton en verre. kind : « primary » (verre clair et dense, texte sombre), « secondary » (verre fumé),
    « danger » (verre teinté, texte coloré) ou « danger-solid » (verre teinté dense, texte sombre).
    colors : {"text": texte clair, "ink": texte sombre, "accent": couleur de teinte}."""

    def __init__(self, text="", kind="secondary", colors=None, parent=None):
        super().__init__(text, parent)
        self.colors = {"text": "#ECECEC", "ink": "#141414", "accent": "#F2542D", **(colors or {})}
        self.kind = kind
        self.pad = PAD                                          # 0 : bouton posé au pixel près, sans gonflement
        self.setObjectName("glass")                             # échappe aux styles « primary / secondary » de l'app
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_Hover, True)
        self.setFocusPolicy(Qt.StrongFocus)
        self._tx, self._ty = Spring(0), Spring(0)
        self._press, self._glow = Spring(0, SPRINGS["press"]), Spring(0, SPRINGS["glow"])
        self._hover = False
        self._pointer = None                                    # (point d'appui, position courante) pendant l'appui
        self._glow_pos = QPointF()
        self._kbd_focus = False
        self._motion = animations_enabled()
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self.pressed.connect(self._on_pressed)
        self.released.connect(self._on_released)

    # ------------------------------------------------------------------ API
    def set_kind(self, kind):
        self.kind = kind
        self.update()

    def sizeHint(self):
        fm = self.fontMetrics()
        icon = 16 if not self.icon().isNull() else 0
        if not self.text():
            return QSize(36 + 2 * self.pad, 36 + 2 * self.pad)
        w = fm.horizontalAdvance(self.text()) + 2 * 18 + (icon + 8 if icon else 0)
        return QSize(w + 2 * self.pad, 36 + 2 * self.pad)

    def minimumSizeHint(self):
        return self.sizeHint()

    # ------------------------------------------------------------------ interaction
    def _wake(self):
        if not self._timer.isActive():
            self._clock.restart()
            self._timer.start()

    def enterEvent(self, e):
        self._hover = True
        self._glow_pos = QPointF(e.position())
        if self._pointer is None and self.isEnabled():
            self._glow.to(0.35, SPRINGS["glow"])
            self._wake()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        if self._pointer is None:
            self._glow.to(0.0, SPRINGS["glow"])
            self._wake()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.isEnabled():
            self._pointer = (QPointF(e.position()), QPointF(e.position()))
            self._glow_pos = QPointF(e.position())
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        self._glow_pos = QPointF(e.position())
        if self._pointer is not None:
            self._pointer = (self._pointer[0], QPointF(e.position()))
            self._wake()
        elif self._hover:
            self.update()
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        self._pointer = None
        for s in (self._tx, self._ty):
            s.to(0, SPRINGS["release"])
        self._wake()

    def _on_pressed(self):
        if self._pointer is None:                               # appui au clavier : reflet au centre
            self._glow_pos = QPointF(self.width() / 2, self.height() / 2)
        self._press.to(1, SPRINGS["press"])
        self._glow.to(1, SPRINGS["press"])
        self._wake()

    def _on_released(self):
        self._press.to(0, SPRINGS["release"])
        self._glow.to(0.35 if self._hover else 0.0, SPRINGS["glow"])
        self._wake()

    def focusInEvent(self, e):
        self._kbd_focus = e.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason, Qt.ShortcutFocusReason)
        super().focusInEvent(e)

    def focusOutEvent(self, e):
        self._kbd_focus = False
        super().focusOutEvent(e)

    def changeEvent(self, e):
        if e.type() == e.Type.EnabledChange and not self.isEnabled():
            self._pointer = None
            for s in (self._tx, self._ty, self._press, self._glow):
                s.to(0, SPRINGS["release"])
            self._wake()
        super().changeEvent(e)

    def _tick(self):
        dt = min(0.05, self._clock.restart() / 1000.0)
        if self._pointer is not None and self._motion:
            (x0, y0), (x1, y1) = (self._pointer[0].x(), self._pointer[0].y()), (self._pointer[1].x(), self._pointer[1].y())
            size = max(self.width(), self.height()) - 2 * PAD
            limit = min(PAD, (4 + 0.15 * size) if size <= 72 else min(10, 3 + 0.04 * size))
            self._tx.to(rubber_band(x1 - x0, limit), SPRINGS["track"])
            self._ty.to(rubber_band(y1 - y0, limit), SPRINGS["track"])
        for s in (self._tx, self._ty, self._press, self._glow):
            s.step(dt)
        self.update()
        if self._pointer is None and all(s.settled for s in (self._tx, self._ty, self._press, self._glow)):
            self._timer.stop()

    # ------------------------------------------------------------------ dessin
    def _tone(self):
        """(haut du verre, bas du verre, couleur du texte, force du liseré) selon le type."""
        accent = QColor(self.colors["accent"])
        k = self.kind
        if k == "primary":
            return QColor(255, 255, 255, 236), QColor(214, 216, 220, 214), QColor(self.colors["ink"]), 1.0
        if k == "danger-solid":
            top, bottom = QColor(accent), QColor(accent.darker(118))
            top.setAlpha(236)
            bottom.setAlpha(220)
            return top, bottom, QColor(self.colors["ink"]), 0.8
        if k == "danger":
            top, bottom = QColor(accent), QColor(accent)
            top.setAlpha(46)
            bottom.setAlpha(20)
            return top, bottom, QColor(accent), 0.55
        return QColor(255, 255, 255, 34), QColor(255, 255, 255, 12), QColor(self.colors["text"]), 0.6

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        if not self.isEnabled():
            p.setOpacity(0.45)
        r = QRectF(self.rect()).adjusted(self.pad, self.pad, -self.pad, -self.pad)
        w, h = r.width(), r.height()
        radius = self.property("radius") or 5                     # coins presque droits (règle anti-IA de Tom)

        # mouvement : gonflement à l'appui, étirement quand on tire (calcul de l'original)
        if self._motion:
            grow = min(0.16, 8 / max(w, h)) * self._press.value
            cap = 0.2 if max(w, h) <= 72 else 0.12
            ex = min(cap, 0.5 * abs(self._tx.value) / w + 0.00007 * abs(self._tx.velocity))
            ey = min(cap, 0.5 * abs(self._ty.value) / h + 0.00007 * abs(self._ty.velocity))
            sx = (1 + grow) * (1 + ex) / math.sqrt(1 + ey)
            sy = (1 + grow) * (1 + ey) / math.sqrt(1 + ex)
            c = r.center()
            p.translate(c.x() + self._tx.value, c.y() + self._ty.value)
            p.scale(sx, sy)
            p.translate(-c.x(), -c.y())

        path = QPainterPath()
        path.addRoundedRect(r, radius, radius)

        # style plat façon shadcn / Geist (validé par Tom le 9 déc.) : fond uni, bord fin, plus clair au survol
        top, bottom, text_color, rim = self._tone()
        g = min(1.0, max(0.0, self._glow.value))
        accent = QColor(self.colors["accent"])
        k = self.kind
        if k == "primary":
            v = int(237 + 18 * g)
            fill, edge = QColor(v, v, v), QColor(255, 255, 255, 0)
        elif k == "danger-solid":
            fill, edge = (accent.lighter(110) if g > 0.5 else accent), QColor(255, 255, 255, 0)
        elif k == "danger":
            fill = QColor(accent)
            fill.setAlpha(int(26 + 24 * g))
            edge = QColor(accent)
            edge.setAlpha(110)
        else:
            v = int(10 + 22 * g)
            fill, edge = QColor(v, v, v), QColor(255, 255, 255, int(36 + 30 * g))
        p.fillPath(path, fill)
        p.setPen(QPen(edge, 1.0))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), radius - 0.5, radius - 0.5)

        # contenu : icône puis texte, centrés
        p.setPen(text_color)
        p.setFont(self.font())
        fm = self.fontMetrics()
        text = self.text()
        icon = self.icon()
        iw = 16 if not icon.isNull() else 0
        gap = 8 if iw and text else 0
        total = iw + gap + (fm.horizontalAdvance(text) if text else 0)
        x = r.center().x() - total / 2
        if iw:
            icon.paint(p, int(round(x)), int(round(r.center().y() - 8)), 16, 16)
            x += iw + gap
        if text:
            p.drawText(QRectF(x, r.y(), r.right() - x, h), Qt.AlignVCenter | Qt.AlignLeft, text)

        # anneau de focus au clavier
        if self.hasFocus() and self._kbd_focus:
            p.setPen(QPen(QColor(20, 20, 20, 200) if self.kind == "primary" and not self.pad
                          else QColor(255, 255, 255, 178), 2))
            p.setBrush(Qt.NoBrush)
            ring = QPainterPath()
            d = 2 if self.pad else -2                            # sans marge, l'anneau passe à l'intérieur
            ring.addRoundedRect(r.adjusted(-d, -d, d, d), radius + d, radius + d)
            p.drawPath(ring)
