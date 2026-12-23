"""Fenêtres de question et de message au style de Jauge (à la place des boîtes de Windows)."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from . import icons
from .theme import C
from .widgets import button, label


class _Dim(QWidget):
    """Assombrit la fenêtre derrière la question."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setGeometry(parent.rect())
        self.show()
        self.raise_()

    def paintEvent(self, _):
        QPainter(self).fillRect(self.rect(), QColor(0, 0, 0, 140))


class Ask(QDialog):
    """buttons : [(clé, texte, type)], de gauche à droite ; le dernier est celui par défaut. Échap = None."""

    def __init__(self, parent, title, text="", buttons=(("ok", "OK", "primary"),), body=None, warn=False, width=460):
        super().__init__(parent, Qt.Dialog | Qt.FramelessWindowHint)
        self.setWindowTitle(title)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setModal(True)
        self.choice = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        box = QFrame()
        box.setObjectName("dialog")
        box.setFixedWidth(width)
        outer.addWidget(box)
        lay = QVBoxLayout(box)
        lay.setContentsMargins(24, 22, 24, 18)
        lay.setSpacing(12)
        head = QHBoxLayout()
        head.setSpacing(10)
        if warn:
            ic = QLabel()
            ic.setPixmap(icons.pixmap("alert", C.accent, 18))
            head.addWidget(ic, 0, Qt.AlignTop)
        t = label(title, "value", wrap=True)
        head.addWidget(t, 1)
        lay.addLayout(head)
        self.text = label(text, "muted", wrap=True)
        self.text.setVisible(bool(text))
        lay.addWidget(self.text)
        if body is not None:
            lay.addWidget(body)
        lay.addSpacing(6)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch()
        last = None
        for key, caption, kind in buttons:
            last = button(caption, kind)
            last.clicked.connect(lambda _=False, k=key: self._pick(k))
            row.addWidget(last)
        if last:
            last.setDefault(True)
            last.setFocus()
        lay.addLayout(row)

    def _pick(self, key):
        self.choice = key
        self.accept()

    def run(self):
        win = self.parentWidget()
        dim = _Dim(win) if win is not None and win.isVisible() else None
        self.adjustSize()
        if dim:
            c = win.mapToGlobal(win.rect().center())
            self.move(c.x() - self.width() // 2, c.y() - self.height() // 2)
        self.exec()
        if dim:
            dim.deleteLater()
        return self.choice


def ask(parent, title, text="", buttons=(("ok", "OK", "primary"),), **kw):
    return Ask(parent, title, text, buttons, **kw).run()


def tell(parent, title, text="", warn=False):
    ask(parent, title, text, warn=warn)
