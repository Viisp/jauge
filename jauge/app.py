"""Point d'entrée : vrai Windows (winsys) ou, hors Windows / avec JAUGE_DEMO=1, un faux PC en mémoire."""
import ctypes
import os
import sys

from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QApplication

from . import autoupdate
from .app_shell import single_instance
from .config import ASSETS, DATA_DIR, Config
from .core.engine import Engine
from .ui.theme import QSS
from .ui.window import Controller, MainWindow
from .version import VERSION

APP_ID = "Viisp.Jauge"


def system():
    if sys.platform == "win32" and not os.environ.get("JAUGE_DEMO"):
        from .core import winsys
        return winsys
    from .core.demo import Demo
    return Demo()


def run():
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:
        pass
    app = QApplication(sys.argv)
    app.setApplicationName("Jauge")
    app.setWindowIcon(QIcon(str(ASSETS / "icon.ico")))
    app.setStyle("Fusion")
    font = QFont("Segoe UI Variable Text")
    font.setPixelSize(13)
    app.setFont(font)
    app.setStyleSheet(QSS)

    holder = {}
    server = single_instance("Jauge-single-instance", on_second_launch=lambda: holder["show"]())

    cfg = Config()
    S = system()
    ctl = Controller(Engine(S, DATA_DIR / "etat.json"), S)
    win = MainWindow(ctl, cfg)

    def show_window():
        if win.isMinimized():
            win.showNormal()
        win.show()
        win.raise_()
        win.activateWindow()

    holder["show"] = show_window

    upd = autoupdate.Updater(
        "Jauge", "jauge", VERSION, auto=lambda: cfg["auto_update"], quit_app=app.quit, data_dir=DATA_DIR,
        busy=ctl.busy, parent_window=lambda: win)
    upd.start()

    show_window()
    win.start()
    code = app.exec()
    server.close()
    sys.exit(code)
