"""Captures de l'interface sur un faux PC (aucun réglage réel touché) : python tools/shots.py [dossier]."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["JAUGE_DEMO"] = "1"
os.environ.setdefault("JAUGE_DATA", str(Path(__file__).resolve().parent.parent / "tests" / "out" / "data"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from jauge.config import Config, DATA_DIR  # noqa: E402
from jauge.core.demo import Demo  # noqa: E402
from jauge.core.engine import Engine  # noqa: E402
from jauge.ui.theme import QSS  # noqa: E402
from jauge.ui.window import Controller, MainWindow  # noqa: E402

out = Path(sys.argv[1] if len(sys.argv) > 1 else "tests/out")
out.mkdir(parents=True, exist_ok=True)
app = QApplication(sys.argv)
app.setStyle("Fusion")
app.setStyleSheet(QSS)
S = Demo()
ctl = Controller(Engine(S, DATA_DIR / "etat-shots.json"), S)
win = MainWindow(ctl, Config(DATA_DIR / "cfg-shots.json"))
win.show()
win.start()
steps = []


def shot(name):
    win.grab().save(str(out / f"{name}.png"))


def go():
    shot("1-tableau")
    win.show_page(1)
    card = win.optim.cards["hvci"]
    card._fold()
    QTimer.singleShot(400, lambda: (shot("2-optimisations"), win.show_page(3), QTimer.singleShot(600, step3)))


def step3():
    shot("3-carte-graphique")
    win.show_page(4)
    QTimer.singleShot(400, lambda: (shot("4-demarrage"), win.show_page(6), QTimer.singleShot(300, last)))


def last():
    shot("5-reglages")
    win.show_page(2)
    win.measure.length = 2
    QTimer.singleShot(800, lambda: (win.measure.start(), QTimer.singleShot(6000, measured)))


def measured():
    shot("6-mesure")
    app.quit()


QTimer.singleShot(1200, go)
app.exec()
