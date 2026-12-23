"""Fenêtre de Jauge : menu par groupes à gauche, pages à droite, recherche Ctrl + K."""
import os
import sys

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QHBoxLayout, QLabel, QMainWindow, QPushButton, QStackedWidget,
                               QVBoxLayout, QWidget)

from ..config import ASSETS, DATA_DIR
from ..core import fps
from . import icons, palette
from .control import Controller  # noqa: F401  (importé d'ici par app.py et tools/shots.py)
from .pages import DashboardPage, GpuPage, MeasurePage, NetworkPage, OptimPage, SettingsPage, StartupPage
from .parts import Notice
from .theme import C
from .widgets import label


def relaunch_as_admin():
    import ctypes
    if getattr(sys, "frozen", False):
        exe, params = sys.executable, ""
    else:
        exe, params = sys.executable, f'"{os.path.abspath(sys.argv[0])}"'
    if ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1) > 32:
        from PySide6.QtWidgets import QApplication
        QApplication.quit()


class MainWindow(QMainWindow):
    def __init__(self, ctl, cfg):
        super().__init__()
        self.ctl = ctl
        ctl.window = self
        self.setWindowTitle("Jauge")
        self.setWindowIcon(QIcon(str(ASSETS / "icon.ico")))
        self.resize(1120, 780)
        self.setMinimumSize(980, 620)

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        lay = QHBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        side = QWidget()
        side.setObjectName("sidebar")
        side.setFixedWidth(184)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(12, 18, 12, 14)
        sl.setSpacing(2)
        brand = QHBoxLayout()
        brand.setContentsMargins(6, 0, 0, 0)
        brand.setSpacing(10)
        logo = QLabel()
        pm = QPixmap(str(ASSETS / "logo.png"))
        if not pm.isNull():
            pm = pm.scaled(56, 56, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            pm.setDevicePixelRatio(2)
        else:
            pm = icons.pixmap("gauge", C.accent, 24)
        logo.setPixmap(pm)
        logo.setFixedSize(28, 28)
        brand.addWidget(logo)
        name = label("Jauge", "item")
        name.setStyleSheet("font-size: 15px;")
        brand.addWidget(name)
        brand.addStretch()
        sl.addLayout(brand)
        sl.addSpacing(14)
        search = QPushButton("Rechercher")
        search.setObjectName("search")
        search.setIcon(icons.icon("search", C.t3))
        search.setIconSize(QSize(14, 14))
        search.setCursor(Qt.PointingHandCursor)
        keys = QHBoxLayout(search)
        keys.setContentsMargins(0, 0, 10, 0)
        keys.addStretch()
        hint = label("Ctrl K", "faint")
        hint.setStyleSheet("font-size: 11px;")
        hint.setAttribute(Qt.WA_TransparentForMouseEvents)
        keys.addWidget(hint)
        search.clicked.connect(lambda: self.palette.open())
        sl.addWidget(search)
        sl.addSpacing(12)

        history = fps.History(DATA_DIR / "mesures.json")
        self.stack = QStackedWidget()
        self.dash = DashboardPage(ctl, history)
        self.optim = OptimPage(ctl)
        self.gpu = GpuPage(ctl)
        self.measure = MeasurePage(ctl, history)
        self.net = NetworkPage(ctl)
        self.startup = StartupPage(ctl)
        self.settings = SettingsPage(ctl, cfg)
        groups = [[("Accueil", "gauge", self.dash), ("Optimisations", "zap", self.optim),
                   ("Carte graphique", "cpu", self.gpu)],
                  [("Mesure", "play", self.measure), ("Réseau", "wifi", self.net)],
                  [("Démarrage", "power", self.startup)],
                  [("Réglages", "sliders", self.settings)]]
        self.group = QButtonGroup(self)
        self.names = []
        for g, pages in enumerate(groups):
            if g == len(groups) - 1:
                sl.addStretch()
                if not ctl.S.is_admin():
                    admin = QPushButton("Passer administrateur")
                    admin.setObjectName("danger")
                    admin.setStyleSheet("padding: 0 6px; font-size: 12px;")
                    admin.setToolTip("Sans ces droits, certains réglages et la mesure sont bloqués.")
                    admin.setCursor(Qt.PointingHandCursor)
                    admin.clicked.connect(relaunch_as_admin)
                    sl.addWidget(admin)
            elif g:
                line = QWidget()
                line.setFixedHeight(1)
                line.setStyleSheet("background: #242424;")
                sl.addSpacing(9)
                sl.addWidget(line)
                sl.addSpacing(9)
            for text, ic, page in pages:
                i = len(self.names)
                b = QPushButton("  " + text)
                b.setObjectName("nav")
                b.setCheckable(True)
                b.setCursor(Qt.PointingHandCursor)
                b.setIcon(icons.icon(ic, C.t2, C.accent))
                b.setIconSize(QSize(16, 16))
                b.setChecked(i == 0)
                b.clicked.connect(lambda _=False, idx=i: self.show_page(idx))
                self.group.addButton(b, i)
                if page is self.optim:
                    bl = QHBoxLayout(b)
                    bl.setContentsMargins(0, 0, 9, 0)
                    bl.addStretch()
                    self.badge = label("", "faint")
                    self.badge.setStyleSheet("font-size: 11px;")
                    self.badge.setAttribute(Qt.WA_TransparentForMouseEvents)
                    bl.addWidget(self.badge)
                self.names.append(text)
                sl.addWidget(b)
                self.stack.addWidget(page)
        lay.addWidget(side)
        lay.addWidget(self.stack, 1)
        ctl.notice = Notice(root)
        ctl.all_read.connect(self._badge)
        self.dash.go.connect(lambda n: self.show_page(self.names.index(n)))
        self.stack.currentChanged.connect(self._page_shown)
        palette.install(self)

    def _badge(self):
        usable, on = self.ctl.advised()
        self.badge.setText(f"{len(on)}/{len(usable)}" if usable else "")

    def show_page(self, idx):
        self.group.button(idx).setChecked(True)
        self.stack.setCurrentIndex(idx)

    def _page_shown(self, _):
        page = self.stack.currentWidget()
        if page is self.startup:
            self.startup.load()
        elif page is self.measure:
            self.measure.load()

    def start(self):
        self.ctl.refresh_all()
        self.ctl.read_hardware()

    def showEvent(self, e):
        super().showEvent(e)
        try:
            from .. import winutil
            winutil.style_titlebar(int(self.winId()))
        except Exception:
            pass
