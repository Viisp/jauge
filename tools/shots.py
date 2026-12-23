"""Captures de l'interface sur un faux PC (aucun réglage réel touché) : python tools/shots.py [dossier]."""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["JAUGE_DEMO"] = "1"
os.environ["JAUGE_DATA"] = tempfile.mkdtemp(prefix="jauge-shots-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from jauge.config import Config, DATA_DIR  # noqa: E402
from jauge.core.demo import Demo  # noqa: E402
from jauge.core.engine import Engine  # noqa: E402
from jauge.ui.dialogs import Ask  # noqa: E402
from jauge.ui.theme import QSS  # noqa: E402
from jauge.ui.window import Controller, MainWindow  # noqa: E402

out = Path(sys.argv[1] if len(sys.argv) > 1 else "tests/out")
out.mkdir(parents=True, exist_ok=True)
app = QApplication(sys.argv)
app.setStyle("Fusion")
app.setStyleSheet(QSS)


def sample_history():
    now = datetime.now().replace(hour=19, minute=42)
    rows = [("Fortnite", 1440 + 16, 136, 96, 71, []), ("Fortnite", 1440, 138, 97, 72, []),
            ("Counter-Strike 2", 11, 121, 86, 66, []), ("Counter-Strike 2", 0, 128, 94, 70, ["power_mode"])]
    items = [{"date": (now - timedelta(minutes=m)).strftime("%Y-%m-%d %H:%M"), "game": g, "title": g, "frames": 7000,
              "seconds": 60, "avg": a, "low1": b, "low01": c, "active": act} for g, m, a, b, c, act in rows]
    (DATA_DIR / "mesures.json").write_text(json.dumps(items), encoding="utf-8")


def build():
    S = Demo()
    S.screens = [{"id": "1", "name": "A", "primary": True, "width": 1920, "height": 1080, "hz": 144, "max_hz": 144},
                 {"id": "2", "name": "B", "primary": False, "width": 1920, "height": 1080, "hz": 75, "max_hz": 75}]
    ctl = Controller(Engine(S, DATA_DIR / "etat.json"), S)
    win = MainWindow(ctl, Config(DATA_DIR / "cfg.json"))
    win.show()
    win.start()
    QTest.qWait(1200)
    return ctl, win


def shot(w, name):
    w.grab().save(str(out / f"{name}.png"))


ctl, win = build()
shot(win, "0-accueil-vide")
win.close()
sample_history()
ctl, win = build()
shot(win, "1-accueil")
for i, name in enumerate(win.names):
    if i:
        win.show_page(i)
        QTest.qWait(500)
        if name == "Réseau":
            r = {"avg": 1.2, "jitter": 0.4, "lost": 0, "sent": 20}
            win.net.show_result("192.168.1.1", r, {**r, "avg": 11.0, "jitter": 1.8})
            QTest.qWait(100)
        shot(win, f"{i + 1}-{name.lower().replace(' ', '-').replace('é', 'e')}")
win.show_page(1)
row = win.optim.rows["hvci"]
row.select()
QTest.qWait(300)
shot(win, "8-fiche-securite")
win.palette.open()
QTest.keyClicks(win.palette.edit, "latence")
QTest.qWait(100)
shot(win, "9-recherche")
QTest.keyClick(win.palette.edit, Qt.Key_Escape)
win.resize(980, 620)
QTest.qWait(100)
for i in (0, 1, 3):
    win.show_page(i)
    QTest.qWait(300)
    shot(win, f"petit-{i}")

run, Ask.run = Ask.run, lambda self: (self.adjustSize(), shot(self, "10-question"))[0]
ctl._confirm(row.data)
Ask.run = run
win.close()
app.processEvents()
