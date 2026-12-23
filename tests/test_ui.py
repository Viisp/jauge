"""L'interface sur un faux PC : les pages s'ouvrent et un réglage passe bien par la fiche."""
import os
from datetime import datetime, timedelta

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from jauge.config import Config
from jauge.core.demo import Demo
from jauge.core.engine import Engine
from jauge.core.tweaks import ALL, BY_ID
from jauge.ui import pages, window
from jauge.ui.dialogs import Ask
from jauge.ui.gauge import scale_for
from jauge.ui.parts import META, human_date, locked, values
from jauge.ui.window import Controller, MainWindow


def wait(cond, ms=8000):
    for _ in range(ms // 20):
        if cond():
            return True
        QTest.qWait(20)
    return False


@pytest.fixture
def win(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    for m in (pages, window):
        monkeypatch.setattr(m, "DATA_DIR", tmp_path)
    monkeypatch.setattr(pages.fps, "windows_apps", lambda: [{"name": "cs2", "title": "Counter-Strike 2", "pid": 1}])
    S = Demo()
    ctl = Controller(Engine(S, tmp_path / "etat.json"), S)
    w = MainWindow(ctl, Config(tmp_path / "cfg.json"))
    w.show()
    w.start()
    assert wait(lambda: not ctl.busy() and len(ctl.hw) == 4)
    yield w
    w.close()
    app.processEvents()


def test_every_page_opens(win):
    for i in range(len(win.names)):
        win.show_page(i)
        assert wait(lambda: not win.ctl.busy())
        assert not win.grab().isNull()


def test_toggle_applies_then_restores(win):
    ctl, t = win.ctl, BY_ID["mouse"]
    row = win.optim.rows["mouse"]
    row.toggle.click()
    assert wait(lambda: not ctl.busy() and ctl.statuses["mouse"]["on"])
    assert row.toggle.isChecked() and ctl.changed_count() == 1
    ctl.request(t, False)
    assert wait(lambda: not ctl.busy() and not ctl.statuses["mouse"]["on"])
    assert not row.toggle.isChecked() and ctl.S.mouse == [6, 10, 1]


def test_risky_setting_asks_first(win, monkeypatch):
    monkeypatch.setattr(Ask, "run", lambda self: None)            # Échap
    win.optim.rows["hvci"].toggle.click()
    QTest.qWait(50)
    assert not win.ctl.busy() and not win.ctl.statuses["hvci"]["on"] and win.ctl.changed_count() == 0


def test_measure_updates_the_gauge(win, monkeypatch):
    monkeypatch.setattr(pages.fps, "fake_capture", lambda *a, **k: None)
    monkeypatch.setattr(pages.fps, "analyze", lambda p: {"frames": 9, "seconds": 1, "avg": 128.0, "low1": 94.0,
                                                         "low01": 70.0})
    monkeypatch.setattr(pages.sys, "platform", "linux")
    win.measure.exe = None
    win.measure.load()
    assert wait(lambda: win.measure.games.currentData() == "cs2")
    win.measure.start()
    assert wait(lambda: win.dash.gauge.avg == 128.0)
    assert win.measure.history.items[-1]["title"] == "Counter-Strike 2"


def test_texts():
    assert set(META) == {t.id for t in ALL}
    assert values(BY_ID["refresh"], {"on": False, "note": "60 Hz sur 165 Hz possibles"}) == ("60 Hz", "165 Hz")
    assert values(BY_ID["nv_fps_cap"], {"on": False, "note": "Aucune limite"}, 144) == ("Aucune", "141 FPS")
    ultra = {"on": True, "by_app": False, "note": "Activé ou Ultra"}
    assert values(BY_ID["nv_low_latency"], ultra)[0] == "Activée ou Ultra" and locked(BY_ID["nv_low_latency"], ultra)
    assert not locked(BY_ID["nv_low_latency"], {**ultra, "by_app": True})
    assert locked(BY_ID["power_mode"], {"on": True, "note": "Plan haute performance"})
    assert not locked(BY_ID["power_mode"], {"on": True, "note": ""})
    assert pages.readable_name("gg.metabot.desktop", "C:\\MetaBot\\MetaBot.exe") == "MetaBot"
    assert pages.readable_name("Fluent Search", "C:\\x\\y.exe") == "Fluent Search"
    now = datetime.now()
    assert human_date(now.strftime("%Y-%m-%d 20:31")) == "Aujourd'hui à 20:31"
    assert human_date((now - timedelta(days=1)).strftime("%Y-%m-%d 09:05")) == "Hier à 09:05"
    assert pages.driver_name({"name": "NVIDIA GeForce RTX 3060", "driver": "32.0.15.6636"}) == "566.36"
    assert pages.exe_path('"C:\\Discord\\Update.exe" --processStart Discord.exe') == "C:\\Discord\\Update.exe"
    for hz, avg in ((144, 128), (165, 300), (75, 60), (60, 0), (240, 610)):
        top, step = scale_for(hz, avg)
        assert top >= max(hz, avg) and 2 <= top / step <= 8
