"""Composants de base (repris des autres apps) : carte, ligne de réglage, interrupteur, contrôle segmenté, bouton."""
from PySide6.QtCore import Property, QEasingCurve, QPointF, QPropertyAnimation, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QButtonGroup, QComboBox, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from . import icons
from .theme import C


def mono_font(px):
    f = QFont()
    f.setFamilies(["Cascadia Mono", "Consolas"])
    f.setPixelSize(px)
    return f


def label(text, name="", wrap=False):
    lb = QLabel(text)
    if name:
        lb.setObjectName(name)
    lb.setWordWrap(wrap)
    return lb


class Card(QFrame):
    """Carte : lignes séparées par des filets, ou contenu libre."""

    def __init__(self, padding=0):
        super().__init__()
        self.setObjectName("card")
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(padding, padding, padding, padding)
        self.box.setSpacing(0)

    def add_row(self, row):
        if self.box.count():
            div = QFrame()
            div.setObjectName("divider")
            div.setFixedHeight(1)
            self.box.addWidget(div)
        self.box.addWidget(row)


class Row(QWidget):
    """Titre + description à gauche, contrôle à droite. Hauteur minimale 64."""

    def __init__(self, title, desc="", control=None, vertical=False, compact=False):
        super().__init__()
        self.title = title          # pour la recherche Ctrl + K
        self.setMinimumHeight(48 if compact else 50)
        outer = QVBoxLayout(self) if vertical else QHBoxLayout(self)
        outer.setContentsMargins(16, 6, 16, 6) if compact else outer.setContentsMargins(18, 8, 18, 8)
        outer.setSpacing(12)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        texts.addWidget(label(title, "h2"))
        if desc:                                   # explication au survol : la page reste légère
            self.setToolTip(desc)
        outer.addLayout(texts, 1)
        if control is not None:
            if vertical:
                outer.addWidget(control)
            else:
                outer.addWidget(control, 0, Qt.AlignRight | Qt.AlignVCenter)


class Toggle(QAbstractButton):
    def __init__(self, checked=False):
        super().__init__()
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(40, 24)
        self._x = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"knob", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self.toggled.connect(self._slide)

    def set_checked(self, on):
        """Met à jour l'état sans émettre de signal ni animer (resynchronisation avec la config)."""
        self.blockSignals(True)
        self.setChecked(on)
        self.blockSignals(False)
        self._x = 1.0 if on else 0.0
        self.update()

    def _slide(self, on):
        self._anim.stop()
        self._anim.setStartValue(self._x)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def _get(self):
        return self._x

    def _set(self, v):
        self._x = v
        self.update()

    knob = Property(float, _get, _set)

    def paintEvent(self, _):
        # interrupteur façon Geist (référence de Tom) : piste pilule, rond clair avec une ombre fine, accent quand activé
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.45)
        w, h = self.width(), self.height()
        off, on = QColor("#0a0a0a"), QColor(C.accent)
        mix = QColor(*(int(off.getRgb()[i] + (on.getRgb()[i] - off.getRgb()[i]) * self._x) for i in range(3)))
        p.setBrush(mix)
        p.setPen(QPen(QColor(255, 255, 255, 60 if self.hasFocus() else 36), 1))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), (h - 1) / 2, (h - 1) / 2)
        d = h - 2
        x = 1 + (w - d - 2) * self._x
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 70))
        p.drawEllipse(QRectF(x - 0.5, 1.5, d + 1, d + 1))
        p.setBrush(QColor("#ededed"))
        p.drawEllipse(QRectF(x, 1, d, d))


class Segmented(QFrame):
    """Choix exclusif : un fond glisse sous l'option choisie."""

    changed = Signal(str)

    def __init__(self, options, value):
        super().__init__()
        self.setObjectName("seg")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(3, 3, 3, 3)
        lay.setSpacing(2)
        self.thumb = QFrame(self)
        self.thumb.setObjectName("segthumb")
        self.thumb.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.thumb.hide()
        self._anim = QPropertyAnimation(self.thumb, b"geometry", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = {}
        for key, text in options:
            b = QPushButton(text)
            b.setObjectName("segbtn")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setChecked(key == value)
            b.clicked.connect(lambda _=False, k=key: self._pick(k))
            self.group.addButton(b)
            lay.addWidget(b)
            self.buttons[key] = b

    def _pick(self, key):
        self._move(True)
        self.changed.emit(key)

    def _move(self, animate):
        b = self.group.checkedButton()
        if b is None:
            self.thumb.hide()
            return
        g = b.geometry()
        self._anim.stop()
        if animate and self.thumb.isVisible():
            self._anim.setStartValue(self.thumb.geometry())
            self._anim.setEndValue(g)
            self._anim.start()
        else:
            self.thumb.setGeometry(g)
        self.thumb.show()
        self.thumb.lower()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._move(False)

    def showEvent(self, e):
        super().showEvent(e)
        self._move(False)

    def set_value(self, key):
        """Sélectionne une option ; si la valeur est personnalisée, aucune option n'est cochée."""
        self.group.setExclusive(False)
        for k, b in self.buttons.items():
            b.setChecked(k == key)
        self.group.setExclusive(True)
        self._move(True)


class Select(QComboBox):
    def __init__(self, items, value=None):
        super().__init__()
        self.setCursor(Qt.PointingHandCursor)
        self.setMaxVisibleItems(10)
        self.setFixedWidth(300)
        self.view().setMinimumWidth(460)
        for text, data in items:
            self.addItem(text, data)
        if value is not None:
            self.set_data(value)
        self._chev = icons.pixmap("chevron", C.t2, 16)

    def set_data(self, data, silent=False):
        i = self.findData(data)
        if silent:
            self.blockSignals(True)
        self.setCurrentIndex(i if i >= 0 else 0)
        if silent:
            self.blockSignals(False)

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.drawPixmap(self.width() - 28, (self.height() - 16) // 2, self._chev)


class KeyCaps(QWidget):
    """Les touches du raccourci dessinées comme des touches de clavier."""

    def __init__(self, keys=(), px=13, height=32):
        super().__init__()
        self.keys = list(keys)
        self.px = px
        self.cap_h = height
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

    def set_keys(self, keys):
        self.keys = list(keys)
        self.updateGeometry()
        self.update()

    def _widths(self):
        fm = QFontMetrics(mono_font(self.px))
        return [max(self.cap_h, fm.horizontalAdvance(k) + 24) for k in self.keys]

    def sizeHint(self):
        w = sum(self._widths()) + 8 * max(0, len(self.keys) - 1)
        return QSize(w + 2, self.cap_h + 4)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(mono_font(self.px))
        x = 1.0
        for k, w in zip(self.keys, self._widths()):
            body = QRectF(x, 0.5, w, self.cap_h)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#0a0a0a"))
            p.drawRoundedRect(body.translated(0, 3), 4, 4)
            p.setBrush(QColor(C.raised))
            p.setPen(QPen(QColor(C.line2), 1))
            p.drawRoundedRect(body, 4, 4)
            p.setPen(QColor(C.t1))
            p.drawText(body, Qt.AlignCenter, k)
            x += w + 8


class StatusDot(QWidget):
    COLORS = {"ready": C.t1, "recording": C.accent, "working": C.t2, "loading": C.t3, "error": C.accent}

    def __init__(self):
        super().__init__()
        self.setFixedSize(10, 10)
        self.state = "loading"

    def set_state(self, s):
        self.state = s
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.COLORS.get(self.state, C.t3)))
        p.drawEllipse(QRectF(1, 1, 8, 8))


def button(text, kind="secondary", icon_name=None, icon_color=None):
    """Bouton du thème. primary, secondary et danger sont en verre (GlassButton) ; les autres types
    (ghost, nav...) gardent leur style à plat."""
    if kind in ("primary", "secondary", "danger"):
        from .glass import GlassButton
        b = GlassButton(text, kind, {"text": C.t1, "ink": C.on_accent, "accent": C.accent})
        b.pad, b._motion = 0, False                 # aligné au pixel près avec les cadres et les filets
        b.setFixedHeight(36)
        if icon_name:
            b.setIcon(icons.icon(icon_name, C.on_accent if kind == "primary" else (icon_color or C.t2)))
            b.setIconSize(QSize(16, 16))
        return b
    b = QPushButton(text)
    b.setObjectName(kind)
    b.setCursor(Qt.PointingHandCursor)
    if icon_name:
        b.setIcon(icons.icon(icon_name, icon_color or C.t2))
        b.setIconSize(QSize(16, 16))
    return b


class Toast(QWidget):
    """Petite pastille « Copié » posée par-dessus un widget, qui s'efface d'elle-même."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.text = ""
        self._check = icons.pixmap("check", C.accent, 14, stroke=2)
        self._opacity = 0.0
        self._fade = QPropertyAnimation(self, b"opacity", self)
        self._fade.setEasingCurve(QEasingCurve.OutCubic)
        self._fade.finished.connect(self._done)
        self._timer = QTimer(self, singleShot=True)
        self._timer.timeout.connect(lambda: self._animate(0.0, 220))
        self.hide()

    def _get_opacity(self):
        return self._opacity

    def _set_opacity(self, v):
        self._opacity = v
        self.update()

    opacity = Property(float, _get_opacity, _set_opacity)

    def _animate(self, end, ms):
        self._fade.stop()
        self._fade.setDuration(ms)
        self._fade.setStartValue(self._opacity)
        self._fade.setEndValue(end)
        self._fade.start()

    def _done(self):
        if self._opacity <= 0.01:
            self.hide()

    def show_at(self, center, text="Copié", ms=900):
        """Affiche la pastille centrée sur `center` (coordonnées du parent), gardée dans ses bords."""
        self.text = text
        f = self.font()
        f.setPixelSize(12)
        f.setWeight(QFont.Medium)
        self.setFont(f)
        w = QFontMetrics(f).horizontalAdvance(text) + 14 + 6 + 24
        h = 28
        par = self.parentWidget().rect()
        x = min(max(center.x() - w // 2, 6), max(6, par.width() - w - 6))
        y = min(max(center.y() - h // 2, 4), max(4, par.height() - h - 4))
        self.setGeometry(x, y, w, h)
        self.raise_()
        self.show()
        self._animate(1.0, 120)
        self._timer.start(ms)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(self._opacity)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(C.line2), 1))
        p.setBrush(QColor(C.raised))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.drawPixmap(12, (self.height() - 14) // 2, self._check)
        p.setPen(QColor(C.t1))
        p.drawText(QRectF(32, 0, self.width() - 32 - 12, self.height()), Qt.AlignVCenter | Qt.AlignLeft, self.text)


