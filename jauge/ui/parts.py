"""Pièces propres à Jauge : étiquettes, interrupteur piloté par le vrai état, carte d'optimisation, notification."""
import threading

from PySide6.QtCore import QObject, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout,
                               QWidget)

from . import icons
from .theme import C
from .widgets import Toggle, label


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


def chip(text, tone="plain"):
    lb = QLabel(text)
    color = {"plain": C.t2, "strong": C.t1, "warn": C.accent}[tone]
    border = C.accent if tone == "warn" else C.line2
    lb.setStyleSheet(f"color: {color}; border: 1px solid {border}; border-radius: 3px; padding: 1px 6px; "
                     f"font-size: 11px; background: transparent;")
    return lb


def chips_for(item):
    """Étiquettes d'une fiche : gains, impact, preuve, risque, redémarrage, admin."""
    g = lambda k, d=None: getattr(item, k, None) if not isinstance(item, dict) else item.get(k, d)   # noqa: E731
    out = [chip(x) for x in g("gains") or ()]
    impact = g("impact")
    out.append(chip(f"Impact : {impact.lower()}", "strong" if impact == "Élevé" else "plain"))
    out.append(chip(f"Gain {g('proof').lower()}"))
    risk = g("risk")
    out.append(chip(f"Risque : {risk.lower()}", "warn" if risk != "Faible" else "plain"))
    if g("restart"):
        out.append(chip("Redémarrage"))
    if g("admin"):
        out.append(chip("Admin"))
    return out


def link_html(sources):
    return "<br>".join(f'<a href="{url}" style="color:{C.t1}">{name}</a>' for name, url in sources) or \
        f'<span style="color:{C.t3}">Pas de lien : conseil général.</span>'


class Sheet(QWidget):
    """La fiche complète : fonctionnement, avantage, impact, risque, redémarrage, sources."""

    def __init__(self, rows):
        super().__init__()
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 4, 0, 0)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(1, 1)
        for i, (k, v) in enumerate(rows):
            key = label(k, "faint")
            key.setAlignment(Qt.AlignLeft | Qt.AlignTop)
            val = QLabel(v)
            val.setWordWrap(True)
            val.setTextFormat(Qt.RichText if v.startswith("<") else Qt.PlainText)
            val.setOpenExternalLinks(True)
            val.setTextInteractionFlags(Qt.TextBrowserInteraction)
            val.setStyleSheet(f"color: {C.t2};")
            grid.addWidget(key, i, 0)
            grid.addWidget(val, i, 1)


def sheet_rows(t):
    return [("Fonctionnement", t.how), ("Avantage", t.benefit),
            ("Impact estimé", f"{t.impact} · gain {t.proof.lower()}"),
            ("Risque", t.risk), ("Inconvénients", t.downsides),
            ("Redémarrage", "Nécessaire" if t.restart else "Non nécessaire"),
            ("Droits", "Administrateur" if t.admin else "Aucun droit particulier"),
            ("Sources", link_html(t.sources))]


class ItemCard(QFrame):
    """Carte d'une optimisation ou d'un conseil : nom, phrase, étiquettes, contrôle à droite, fiche dépliable."""

    def __init__(self, name, short, chips, rows, control=None):
        super().__init__()
        self.setObjectName("card")
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 14, 18, 14)
        box.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(14)
        texts = QVBoxLayout()
        texts.setSpacing(3)
        self.title = name
        texts.addWidget(label(name, "h2"))
        texts.addWidget(label(short, "muted", wrap=True))
        top.addLayout(texts, 1)
        self.state_label = label("", "faint")
        self.state_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        top.addWidget(self.state_label, 0, Qt.AlignVCenter)
        if control is not None:
            top.addWidget(control, 0, Qt.AlignVCenter)
        box.addLayout(top)

        bottom = QHBoxLayout()
        bottom.setSpacing(6)
        for c in chips:
            bottom.addWidget(c, 0, Qt.AlignVCenter)
        bottom.addStretch()
        self.more = QPushButton("Fiche")
        self.more.setObjectName("ghost")
        self.more.setCursor(Qt.PointingHandCursor)
        self.more.setMinimumHeight(26)
        self.more.setIcon(icons.icon("chevron", C.t2))
        self.more.setIconSize(QSize(14, 14))
        self.more.setLayoutDirection(Qt.RightToLeft)
        bottom.addWidget(self.more)
        box.addLayout(bottom)

        self.sheet = Sheet(rows)
        self.sheet.hide()
        box.addWidget(self.sheet)
        self.more.clicked.connect(self._fold)

    def _fold(self):
        self.sheet.setVisible(not self.sheet.isVisible())
        self.more.setText("Fermer" if self.sheet.isVisible() else "Fiche")

    def set_state_text(self, text, warn=False):
        self.state_label.setText(text)
        self.state_label.setStyleSheet(f"color: {C.accent if warn else C.t3}; font-size: 12px;")


class TweakCard(ItemCard):
    def __init__(self, tweak):
        self.tweak = tweak
        self.toggle = StateToggle()
        self.toggle.setEnabled(False)
        super().__init__(tweak.name, tweak.short, chips_for(tweak), sheet_rows(tweak), self.toggle)
        self.set_state_text("Lecture…")

    def show_status(self, st, busy=False):
        if busy:
            self.toggle.setEnabled(False)
            self.set_state_text("Application…")
            return
        self.toggle.setEnabled(st["ok"])
        self.toggle.show_state(st["on"])
        if not st["ok"]:
            self.set_state_text(st["reason"])
            self.state_label.setWordWrap(True)
            self.state_label.setMaximumWidth(260)
        elif st["pending"]:
            self.set_state_text("Redémarrage nécessaire", warn=True)
        elif st["note"]:
            self.set_state_text(st["note"])
        elif st["on"]:
            self.set_state_text("Réglé par Jauge" if st["by_app"] else "Actif")
        else:
            self.set_state_text("Désactivé")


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
        self.adjustSize()
        p = self.parentWidget()
        self.move(p.width() - self.width() - 20, p.height() - self.height() - 20)
        self.show()
        self.raise_()
        self.timer.start(ms)


def section_title(title, desc=""):
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(4)
    lay.addWidget(label(title, "h1"))
    if desc:
        lay.addWidget(label(desc, "muted", wrap=True))
    w.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
    return w
