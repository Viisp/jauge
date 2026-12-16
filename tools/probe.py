"""Lecture seule : affiche ce que Jauge lit sur ce PC (aucune écriture). python tools/probe.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from jauge.core import network, startup, winsys  # noqa: E402
from jauge.core.engine import Engine  # noqa: E402
from jauge.core.tweaks import ALL  # noqa: E402

e = Engine(winsys, Path(__file__).resolve().parent / "probe-etat.json")
out = {"admin": winsys.is_admin(), "build": winsys.build(), "displays": winsys.displays(),
       "power": winsys.power_get(), "overlay_api": winsys.power_overlay_supported(), "hags_caps": winsys.hags_caps(),
       "hvci_running": winsys.hvci_running(), "vmp": winsys.feature_state("VirtualMachinePlatform"),
       "mouse": winsys.mouse_get(), "gateway": network.gateway(),
       "ping": network.measure("1.1.1.1", 5, 0.1),
       "startup": [(x["name"], x["source"], x["enabled"]) for x in startup.entries(winsys)],
       "status": {t.id: e.status(t) for t in ALL}, "sysinfo": winsys.sysinfo()}
print(json.dumps(out, indent=1, ensure_ascii=False, default=str))
