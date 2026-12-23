"""Pièces propres à Jauge : lignes, niveaux, liste avec fiche à droite, interrupteur piloté par le vrai état, notification."""
import re
import threading
from datetime import date, datetime, timedelta

from PySide6.QtCore import (QEasingCurve, QObject, QPoint, QPropertyAnimation, QRectF, QSize, Qt, QTimer, Signal)
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                               QSizePolicy, QVBoxLayout, QWidget)

from . import icons
from .glass import animations_enabled
from .theme import C
from .widgets import Toggle, button, label

GAINS = {"FPS": "plus de FPS", "Stabilité": "un jeu plus régulier", "1 % low": "moins de ralentissements",
         "Latence": "moins de retard à l'image", "Précision": "une visée plus régulière",
         "Fluidité": "une image plus fluide"}
LEVEL = {"Élevé": 3, "Modéré": 2, "Variable": 1, "Faible": 1}

# id -> (icône, nom court, valeur quand c'est coupé, valeur quand c'est actif)
META = {
    "refresh": ("monitor", "Écran à sa fréquence maximale", "", ""),
    "windowed": ("window", "Jeux en fenêtre", "Windows décide", "Toujours actif"),
    "vrr": ("sync", "Fréquence variable (DX 11)", "Windows décide", "Toujours actif"),
    "hags": ("layers", "Planification par la carte graphique", "Coupée", "Active"),
    "game_mode": ("gamepad", "Mode Jeu", "Coupé", "Actif"),
    "power_mode": ("battery", "Alimentation au maximum", "Équilibrée", "Au maximum"),
    "game_dvr": ("record-off", "Pas d'enregistrement en fond", "Windows filme", "Coupé"),
    "mouse": ("mouse", "Souris sans accélération", "Accélérée", "Régulière"),
    "nv_low_latency": ("clock", "Faible latence", "Coupée", "Activée"),
    "nv_fps_cap": ("limit", "Limite de FPS", "Aucune", "Sous les Hz"),
    "nv_vsync": ("sync", "V-Sync du pilote", "Le jeu décide", "Activé"),
    "nv_power": ("battery", "Carte au maximum", "Automatique", "Au maximum"),
    "hvci": ("shield", "Couper l'intégrité de la mémoire", "Protégé", "Protège moins"),
    "vmp": ("box", "Couper la machine virtuelle", "Active", "Coupée"),
}


def values(t, st, hz=0):
    """(valeur maintenant, valeur une fois le réglage activé)."""
    _, _, off, on = META.get(t.id, ("", "", "Désactivé", "Actif"))
    note = st.get("note") or ""
    if t.id == "refresh":
        pairs = re.findall(r"(\d+) Hz sur (\d+) Hz", note)
        off, on = " et ".join(a for a, _ in pairs) + " Hz", " et ".join(b for _, b in pairs) + " Hz"
    elif t.id == "nv_fps_cap":
        m = re.search(r"(\d+) FPS", note)
        on = f"{m.group(1)} FPS" if m else (f"{max(30, hz - 3)} FPS" if hz else on)
    elif t.id == "nv_low_latency" and st.get("on") and not st.get("by_app") and "Ultra" in note:
        on = "Activée ou Ultra"                    # NVAPI ne distingue pas les deux
    return (on if st.get("on") else off), on


def locked(t, st):
    """Réglage posé ailleurs que dans Jauge et que Jauge refuse de couper : pas de bouton, une explication."""
    if not st.get("on") or st.get("by_app"):
        return False
    return t.id in ("refresh", "nv_low_latency") or t.id == "power_mode" and bool(st.get("note"))


def human_date(text):
    """« 2026-12-23 20:31 » -> « Aujourd'hui à 20:31 »."""
    try:
        d = datetime.strptime(text, "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return text or ""
    hour = d.strftime("%H:%M")
    if d.date() == date.today():
        return f"Aujourd'hui à {hour}"
    if d.date() == date.today() - timedelta(days=1):
        return f"Hier à {hour}"
    months = ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc.")
    year = "" if d.year == date.today().year else f" {d.year}"
    return f"{d.day} {months[d.month - 1]}{year} à {hour}"


class Runner(QObject):
    """Lance une fonction hors de l'interface et rappelle `done(résultat)` dans l'interface."""
    _back = Signal(object, object)

    def __init__(self):
        super().__init__()
        self._back.connect(lambda cb, res: cb(res))

    def run(self, fn, done):
        def work():
            try:
                res = fn()
            except Exception as e:                 # jamais d'exception perdue dans un fil
                res = e
            self._back.emit(done, res)
        threading.Thread(target=work, daemon=True).start()


class StateToggle(Toggle):
    """Interrupteur qui ne bascule pas tout seul : il demande (`wanted`) puis affiche l'état relu dans Windows."""
    wanted = Signal(bool)

    def __init__(self):
        super().__init__(False)
        self.clicked.connect(lambda: self.wanted.emit(not self.isChecked()))

    def nextCheckState(self):
        pass

    def show_state(self, on):
        if on != self.isChecked():
            self.blockSignals(True)
            self.setChecked(on)
            self.blockSignals(False)
            self._slide(on)


# ============================================================ petites pièces
def clear(layout):
    while layout.count():
        it = layout.takeAt(0)
        if it.widget():
            it.widget().hide()
            it.widget().deleteLater()
        elif it.layout():
            clear(it.layout())


def icon_label(name, color=C.t2, size=18):
    lb = QLabel()
    lb.setPixmap(icons.pixmap(name, color, size))
    lb.setFixedSize(size, size)
    return lb


def flush(*buttons, spacing=8):
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(spacing)
    for b in buttons:
        row.addWidget(b)
    return row


def link_html(sources):
    return "<br>".join(f'<a href="{url}" style="color:{C.t1}">{name}</a>' for name, url in sources)


def rich(html):
    lb = QLabel(html)
    lb.setWordWrap(True)
    lb.setTextFormat(Qt.RichText)
    lb.setOpenExternalLinks(True)
    lb.setTextInteractionFlags(Qt.TextBrowserInteraction)
    return lb


def heading(title, desc="", *buttons):
    """Titre de page, une phrase courte, et les boutons de la page à droite."""
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    texts = QVBoxLayout()
    texts.setSpacing(4)
    w.title_label = label(title, "h1", wrap=True)
    w.desc_label = label(desc, "muted", wrap=True)
    texts.addWidget(w.title_label)
    texts.addWidget(w.desc_label)
    w.desc_label.setVisible(bool(desc))
    lay.addLayout(texts, 1)
    if buttons:
        lay.addSpacing(16)
        lay.addLayout(flush(*buttons))
    w.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
    return w


def section(title, top=22):
    lb = label(title, "section")
    lb.setContentsMargins(0, top, 0, 6)
    return lb


class Levels(QWidget):
    """Trois barres : effet faible, modéré, élevé. Contour seul quand l'effet dépend du PC."""

    def __init__(self, impact):
        super().__init__()
        self.n, self.varies = LEVEL.get(impact, 1), impact == "Variable"
        self.setFixedSize(30, 14)
        self.setToolTip("Effet variable selon le PC" if self.varies else f"Effet {impact.lower()}")

    def paintEvent(self, _):
        p = QPainter(self)
        for i in range(3):
            h = 6 + 4 * i - (i == 2) * 1
            color = QColor("#3a3a3a")
            if self.varies:
                color = QColor("#8f8f8f") if i < 2 else color
            elif i < self.n:
                color = QColor(C.t1)
            p.fillRect(QRectF(i * 11, self.height() - h, 8, h), color)


class Line(QFrame):
    """Une ligne avec un filet dessous : icône, titre, précision visible, contrôle à droite."""

    def __init__(self, title, desc="", control=None, icon=None, height=56, note=""):
        super().__init__()
        self.setObjectName("line")
        self.title, self.desc = title, desc        # pour la recherche Ctrl + K
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        self.setMinimumHeight(height)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 8, 0, 8)
        lay.setSpacing(14)
        if icon is not None:
            lay.addWidget(icon if isinstance(icon, QWidget) else icon_label(icon))
        texts = QVBoxLayout()
        texts.setSpacing(2)
        texts.addStretch()
        texts.addWidget(label(title, "item", wrap=True))
        if desc:
            texts.addWidget(label(desc, "faint", wrap=True))
        texts.addStretch()
        lay.addLayout(texts, 1)
        if note:
            lay.addWidget(label(note, "faint"))
        if control is not None:
            lay.addWidget(control, 0, Qt.AlignVCenter)


class Fold(QFrame):
    """Ligne qui s'ouvre au clic sur son texte complet."""

    def __init__(self, title, widget, border="line"):
        super().__init__()
        self.setObjectName(border)
        self.title = title
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.head = QPushButton(title)
        self.head.setObjectName("ghost")
        self.head.setStyleSheet(f"QPushButton {{ text-align: left; padding: 0; color: {C.t1}; background: transparent; }}"
                                f"QPushButton:hover {{ color: #ffffff; background: transparent; }}")
        self.head.setCursor(Qt.PointingHandCursor)
        self.head.setFocusPolicy(Qt.TabFocus)
        self.head.setMinimumHeight(42)
        h = QHBoxLayout(self.head)
        h.setContentsMargins(0, 0, 0, 0)
        h.addStretch()
        self.chev = icon_label("right", C.t3, 14)
        self.chev.setAttribute(Qt.WA_TransparentForMouseEvents)
        h.addWidget(self.chev)
        lay.addWidget(self.head)
        self.body = widget
        widget.setContentsMargins(0, 0, 0, 12)
        widget.hide()
        lay.addWidget(widget)
        self.head.clicked.connect(self.toggle)

    def toggle(self):
        show = self.body.isHidden()
        self.body.setVisible(show)
        self.chev.setPixmap(icons.pixmap("chevron" if show else "right", C.t3, 14))


# ============================================================ liste + fiche à droite
class ItemRow(QFrame):
    """Ligne compacte et cliquable : icône, nom, état, effet, interrupteur."""
    chosen = Signal(object)

    def __init__(self, icon, name, impact=None, toggle=False, desc="", data=None):
        super().__init__()
        self.title, self.desc, self.data = name, desc, data
        self.selected = self.hover = False
        self.setFixedHeight(46)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(name)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 12, 0)
        lay.setSpacing(12)
        lay.addWidget(icon_label(icon, C.t2, 17))
        nm = label(name, "item")
        nm.setMinimumWidth(80)
        nm.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        lay.addWidget(nm, 1)
        self.state = label("", "faint")
        lay.addWidget(self.state)
        if impact:
            lay.addWidget(Levels(impact))
        self.toggle = None
        if toggle:
            self.toggle = StateToggle()
            self.toggle.setEnabled(False)
            self.toggle.setAccessibleName(name)
            lay.addWidget(self.toggle)
        else:
            lay.addWidget(icon_label("right", C.t3, 14))

    def set_state(self, text, warn=False):
        self.state.setText(text)
        self.state.setObjectName("warn" if warn else "faint")
        self.state.style().unpolish(self.state)
        self.state.style().polish(self.state)

    def select(self):
        self.chosen.emit(self)

    def set_selected(self, on):
        self.selected = on
        self.update()

    def enterEvent(self, e):
        self.hover = True
        self.update()

    def leaveEvent(self, e):
        self.hover = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.select()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.select()
        elif e.key() in (Qt.Key_Down, Qt.Key_Up):
            self.focusNextPrevChild(e.key() == Qt.Key_Down)
        else:
            super().keyPressEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        if self.selected or self.hover:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#212121" if self.selected else "#1a1a1a"))
            p.drawRoundedRect(r, 5, 5)
        else:
            p.fillRect(QRectF(12, r.height() - 1, r.width() - 24, 1), QColor("#242424"))
        if self.hasFocus() and self.focusReasonIsKeyboard():
            p.setPen(QColor(C.t2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 5, 5)

    _kbd = False

    def focusReasonIsKeyboard(self):
        return self._kbd

    def focusInEvent(self, e):
        self._kbd = e.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason)
        super().focusInEvent(e)
        self.update()

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.update()


class NowAfter(QFrame):
    """« Maintenant » et « Après » côte à côte."""

    def __init__(self, now, after, k1="Maintenant", k2="Après"):
        super().__init__()
        self.setObjectName("well")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(8)
        for i, (k, v) in enumerate(((k1, now), (k2, after))):
            if i:
                lay.addWidget(icon_label("right", C.t3, 14))
            col = QVBoxLayout()
            col.setSpacing(1)
            col.addWidget(label(k, "faint"))
            col.addWidget(label(v, "item", wrap=True))
            lay.addLayout(col, 1)


def kv(key, value):
    f = QFrame()
    f.setObjectName("kv")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(0, 9, 0, 9)
    lay.setSpacing(1)
    lay.addWidget(label(key, "faint"))
    lay.addWidget(label(value, wrap=True))
    return f


def more_text(rows, sources=()):
    """Le détail complet, replié : fonctionnement, avantage, inconvénients, sources."""
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setSpacing(3)
    for k, v in rows:
        if v:
            lay.addWidget(label(k, "faint"))
            lay.addWidget(label(v, "muted", wrap=True))
            lay.addSpacing(6)
    if sources:
        lay.addWidget(label("Sources", "faint"))
        lay.addWidget(rich(link_html(sources)))
    return w


def gains_text(gains):
    words = [GAINS.get(g, g.lower()) for g in gains]
    text = ", ".join(words)
    return text[:1].upper() + text[1:]


def effect_text(impact, proof):
    return impact + (", tu peux le mesurer" if proof == "Mesurable" else ", ça dépend du PC et du jeu"
                     if impact != "Variable" else " selon le PC et le jeu")


class DetailPanel(QFrame):
    """Fiche fixe à droite : le contenu défile, l'action reste en bas."""
    WIDTH = 316

    def __init__(self):
        super().__init__()
        self.setObjectName("panel")
        self.setFixedWidth(self.WIDTH)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setFrameShape(QFrame.NoFrame)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        lay.addWidget(self.area, 1)
        self.foot = QVBoxLayout()
        self.foot.setContentsMargins(22, 12, 22, 16)
        self.foot.setSpacing(6)
        lay.addLayout(self.foot)
        self._fade = None

    def show_item(self, icon, title, short, widgets=(), action=None, hint="", animate=True):
        keep = 0 if animate else self.area.verticalScrollBar().value()
        old = self.window().focusWidget()
        if old and self.isAncestorOf(old):         # sinon Qt encadre au hasard le prochain élément de la fiche
            old.clearFocus()
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(22, 28, 22, 12)
        lay.setSpacing(0)
        lay.addWidget(icon_label(icon, C.t1, 24))
        lay.addSpacing(12)
        lay.addWidget(label(title, "value", wrap=True))
        lay.addSpacing(6)
        lay.addWidget(label(short, "muted", wrap=True))
        lay.addSpacing(16)
        for x in widgets:
            lay.addWidget(x)
            if isinstance(x, NowAfter):
                lay.addSpacing(16)
        lay.addStretch()
        self.area.setWidget(w)
        clear(self.foot)
        if action is not None:
            self.foot.addWidget(action)
        if hint:
            h = label(hint, "faint", wrap=True)
            h.setAlignment(Qt.AlignCenter)
            self.foot.addWidget(h)
        if animate and animations_enabled() and self.isVisible():
            eff = QGraphicsOpacityEffect(w)
            w.setGraphicsEffect(eff)
            self._fade = QPropertyAnimation(eff, b"opacity", w)
            self._fade.setDuration(160)
            self._fade.setStartValue(0.0)
            self._fade.setEndValue(1.0)
            self._fade.setEasingCurve(QEasingCurve.OutCubic)
            self._fade.finished.connect(lambda: w.setGraphicsEffect(None))
            self._fade.start()
        else:
            QTimer.singleShot(0, lambda: self.area.verticalScrollBar().setValue(keep))


class Notice(QFrame):
    """Message discret en bas à droite de la fenêtre, qui s'efface après quelques secondes."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("popup")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(10)
        self.icon = QLabel()
        self.text = QLabel()
        self.text.setWordWrap(True)
        self.text.setMaximumWidth(380)
        lay.addWidget(self.icon, 0, Qt.AlignTop)
        lay.addWidget(self.text, 1)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.hide)
        self.hide()

    def show_text(self, text, ok=True, ms=5000):
        self.icon.setPixmap(icons.pixmap("check" if ok else "alert", C.t1 if ok else C.accent, 16))
        self.text.setText(text)
        self.text.setMinimumWidth(min(380, self.text.fontMetrics().horizontalAdvance(text) + 4))
        self.adjustSize()
        p = self.parentWidget()
        right = p.width()
        for panel in p.findChildren(DetailPanel):  # à gauche de la fiche : son bouton reste visible
            if panel.isVisible():
                right = panel.mapTo(p, QPoint(0, 0)).x()
        self.move(right - self.width() - 20, p.height() - self.height() - 20)
        self.show()
        self.raise_()
        self.timer.start(ms)


def small_button(text, slot, kind="secondary"):
    b = button(text, kind)
    b.setFixedHeight(32)
    b.clicked.connect(slot)
    return b


def icon_button(name, tip, slot):
    b = QPushButton()
    b.setObjectName("ghost")
    b.setIcon(icons.icon(name, C.t2, C.t1))
    b.setIconSize(QSize(16, 16))
    b.setFixedSize(36, 36)
    b.setStyleSheet("padding: 0;")
    b.setToolTip(tip)
    b.setAccessibleName(tip)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(slot)
    return b
