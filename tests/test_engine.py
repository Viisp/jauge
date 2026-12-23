"""Logique des optimisations, sur un faux Windows en mémoire (jauge.core.demo)."""
import ctypes
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jauge.core import startup, tweaks  # noqa: E402
from jauge.core.demo import Demo  # noqa: E402
from jauge.core.engine import Engine  # noqa: E402

T = tweaks.BY_ID


def make(tmp_path, **kw):
    S = Demo(**kw)
    return S, Engine(S, tmp_path / "etat.json")


def test_every_tweak_has_a_full_sheet():
    for t in tweaks.ALL:
        for field in ("name", "short", "how", "benefit", "impact", "proof", "risk", "downsides", "cat"):
            assert getattr(t, field), (t.id, field)
        assert t.sources, t.id
        assert t.impact in ("Faible", "Modéré", "Élevé", "Variable")
        assert t.proof in ("Mesurable", "Variable", "Théorique")


def test_refresh_apply_then_restore_exact(tmp_path):
    S, e = make(tmp_path)
    t = T["refresh"]
    assert not e.status(t)["on"]
    ok, _ = e.set(t, True)
    assert ok and S.screens[0]["hz"] == 165 and e.status(t)["on"]
    ok, _ = e.set(t, False)
    assert ok and S.screens[0]["hz"] == 60 and not e.status(t)["on"]


def test_refresh_off_without_snapshot_is_refused(tmp_path):
    S, e = make(tmp_path)
    S.screens[0]["hz"] = 165
    ok, msg = e.set(T["refresh"], False)
    assert not ok and "rien à remettre" in msg and S.screens[0]["hz"] == 165


def test_snapshot_survives_restart_of_app(tmp_path):
    S, e = make(tmp_path)
    e.set(T["mouse"], True)
    e2 = Engine(S, tmp_path / "etat.json")
    ok, _ = e2.set(T["mouse"], False)
    assert ok and S.mouse == [6, 10, 1]


def test_registry_value_absent_is_deleted_again(tmp_path):
    S, e = make(tmp_path)
    t = T["windowed"]
    S.reg_set("HKCU", t.path, t.value_name, "AutoHDREnable=1;", "sz")
    e.set(t, True)
    assert S.reg_get("HKCU", t.path, t.value_name)[0] == "AutoHDREnable=1;SwapEffectUpgradeEnable=1;"
    e.set(t, False)
    assert S.reg_get("HKCU", t.path, t.value_name)[0] == "AutoHDREnable=1;"     # l'autre réglage n'est pas touché


def test_dx_string_removed_when_empty(tmp_path):
    S, e = make(tmp_path)
    t = T["vrr"]
    e.set(t, True)
    e.set(t, False)
    assert S.reg_get("HKCU", t.path, t.value_name) is None


def test_write_ignored_by_windows_is_reported_and_rolled_back(tmp_path):
    S, e = make(tmp_path)
    t = T["windowed"]
    S.ignore.add((t.path, t.value_name))
    ok, msg = e.set(t, True)
    assert not ok and "pas pris" in msg and not e.status(t)["on"] and "windowed" not in e.state["tweaks"]


def test_failure_rolls_back(tmp_path):
    S, e = make(tmp_path)
    S.fail.add("power_set")
    ok, msg = e.set(T["power_mode"], True)
    assert not ok and S.power["overlay"] == tweaks.OVERLAY_NONE


def test_admin_required(tmp_path):
    S, e = make(tmp_path, admin=False)
    ok, msg = e.set(T["hags"], True)
    assert not ok and "administrateur" in msg


def test_restart_tweak_pending_until_reboot(tmp_path):
    S, e = make(tmp_path)
    t = T["hvci"]
    assert not e.status(t)["on"]
    ok, msg = e.set(t, True)
    assert ok and "Redémarre" in msg
    st = e.status(t)
    assert st["on"] and st["pending"]
    S.restart()
    st = e.status(t)
    assert st["on"] and not st["pending"]


def test_vmp_feature(tmp_path):
    S, e = make(tmp_path)
    t = T["vmp"]
    e.set(t, True)
    assert S.features["VirtualMachinePlatform"] == "Disable Pending" and e.status(t)["pending"]
    e.set(t, False)
    assert S.features["VirtualMachinePlatform"] == "Enabled"


def test_hags_unsupported(tmp_path):
    S, e = make(tmp_path)
    S.caps = {"supported": False, "enabled": False, "default": False}
    st = e.status(T["hags"])
    assert not st["ok"] and "ne gère pas" in st["reason"]


def test_game_mode_default_on_and_explicit_off(tmp_path):
    S, e = make(tmp_path)
    t = T["game_mode"]
    assert e.status(t)["on"]                       # valeur absente = Windows l'active par défaut
    ok, _ = e.set(t, False)
    assert ok and S.reg_get(t.hive, t.path, t.value_name)[0] == 0
    ok, _ = e.set(t, True)
    assert ok and S.reg_get(t.hive, t.path, t.value_name)[0] == 1


def test_power_mode_high_perf_plan_counts_as_on(tmp_path):
    S, e = make(tmp_path)
    S.power["scheme"] = tweaks.HIGH_PERF
    t = T["power_mode"]
    assert e.status(t)["on"]
    ok, msg = e.set(t, False)
    assert not ok and S.power["scheme"] == tweaks.HIGH_PERF


def test_startup_toggle_and_restore_all(tmp_path):
    S, e = make(tmp_path)
    es = {x["name"]: x for x in e.startup_entries()}
    assert es["Steam"]["enabled"] is False and es["Discord"]["enabled"] is True
    ok, _ = e.set_startup(es["Discord"], False)
    assert ok and not {x["name"]: x for x in e.startup_entries()}["Discord"]["enabled"]
    e.set(T["refresh"], True)
    results = e.restore_all()
    assert all(r[0] for r in results), results
    es = {x["name"]: x for x in e.startup_entries()}
    assert es["Discord"]["enabled"] and S.screens[0]["hz"] == 60 and not e.state["tweaks"] and not e.state["startup"]


def test_startup_approved_bytes():
    assert startup.enabled_from(None)
    assert startup.enabled_from(["020000000000000000000000", "binary"])
    assert startup.enabled_from(["060000000000000000000000", "binary"])
    assert not startup.enabled_from(["03000000aabbccddeeff0011", "binary"])
    assert len(bytes.fromhex("03000000" + startup._filetime_now())) == 12


def test_devmode_size():
    if sys.platform != "win32":
        import types
        sys.modules.setdefault("winreg", types.SimpleNamespace(HKEY_CURRENT_USER=1, HKEY_LOCAL_MACHINE=2,
                                                               REG_DWORD=4, REG_SZ=1, REG_BINARY=3))
    from jauge.core import winsys
    if sys.platform == "win32":                    # tailles Windows (WCHAR = 2 octets, LONG = 4)
        assert ctypes.sizeof(winsys.DEVMODEW) == 220
        assert ctypes.sizeof(winsys.GUID) == 16
        g = winsys.GUID.of(tweaks.OVERLAY_BEST)
        assert g.text() == tweaks.OVERLAY_BEST


def test_vmp_without_admin_says_so(tmp_path):
    S, e = make(tmp_path, admin=False)
    st = e.status(T["vmp"])
    assert not st["ok"] and "administrateur" in st["reason"]


def test_fps_analysis_and_compare(tmp_path):
    from jauge.core import fps
    p = tmp_path / "m.csv"
    rows = ["Application,ProcessID,SwapChainAddress,MsBetweenPresents"]
    rows += ["game.exe,1,0x1,10.0"] * 990 + ["game.exe,1,0x1,20.0"] * 10
    rows += ["game.exe,1,0x2,NA"] + ["overlay.exe,2,0x9,5.0"] * 50
    p.write_text("\n".join(rows))
    r = fps.analyze(p)
    assert r["frames"] == 1000
    assert abs(r["avg"] - 1000 / 10.1) < 0.01
    assert 50 < r["low1"] < 100 and abs(r["low01"] - 50) < 0.01
    h = fps.History(tmp_path / "h.json")
    a = h.add("game", r, ["mouse"])
    b = h.add("game", {**r, "avg": r["avg"] * 1.1}, ["mouse", "windowed"])
    assert h.previous(b) is a
    c = fps.compare(a, b, {"windowed": "Fenêtre"})
    assert abs(c["avg"] - 10) < 0.01 and c["turned_on"] == ["Fenêtre"] and c["turned_off"] == []


def test_nvidia_tweaks(tmp_path):
    S, e = make(tmp_path)
    cap = T["nv_fps_cap"]
    ok, _ = e.set(cap, True)
    assert ok and S.nv[cap.setting_id] == 162            # écran 165 Hz -> 162
    ok, _ = e.set(cap, False)
    assert ok and cap.setting_id not in S.nv             # retour à la valeur par défaut du pilote
    S.nv[T["nv_low_latency"].setting_id] = 3
    e.set(T["nv_low_latency"], True)
    e.set(T["nv_low_latency"], False)
    assert S.nv[T["nv_low_latency"].setting_id] == 3     # valeur d'avant remise
    S.has_nv = False
    assert not e.status(T["nv_power"])["ok"]


def test_hardware_checks(tmp_path):
    from jauge.core import hardware
    S = Demo()
    r = hardware.check_ram(S)
    assert r["state"] == "warn" and "3200" in r["text"]
    S.ram = [{"speed": 3200, "configured": 3200, "part": "CMK16GX4M2B3200C16", "type": 26}]
    assert hardware.check_ram(S)["state"] == "ok"
    assert hardware.check_rebar(S)["state"] == "warn"
    S.bar = {"bar1_mib": 16384, "vram_mib": 12288}
    assert hardware.check_rebar(S)["state"] == "ok"
    S.bar = None
    assert hardware.check_rebar(S)["state"] == "unknown"
    assert hardware.rated_from_part("F5-6000J3038F16GX2-TZ5RK") == 6000


def test_nv_low_latency_set_outside_is_not_cut(tmp_path):
    S, e = make(tmp_path)
    t = T["nv_low_latency"]
    S.nv[t.setting_id] = 1                       # « Activé » ou « Ultra » choisi dans le panneau NVIDIA
    st = e.status(t)
    assert st["on"] and st["note"] == "Activé ou Ultra"
    ok, msg = e.set(t, False)
    assert not ok and "panneau NVIDIA" in msg and S.nv[t.setting_id] == 1


def test_nv_vsync_blocked_when_gsync_off(tmp_path):
    S, e = make(tmp_path)
    S.nv[T["nv_vsync"].VRR_MODE] = 0
    st = e.status(T["nv_vsync"])
    assert not st["ok"] and "G-SYNC" in st["reason"]


def test_startup_ignores_stored_data():
    for text in ("", None, "22", "6f9619ff-8b86-d011-b42d-00c04fc964ff", "{6F9619FF-8B86-D011-B42D-00C04FC964FF}"):
        assert not startup.is_program(text)
    for text in ("ctfmon", "ctfmon.exe", '"C:\\a b\\c.exe" -x', "%windir%\\x.exe"):
        assert startup.is_program(text)
