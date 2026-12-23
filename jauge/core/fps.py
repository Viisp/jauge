"""Mesure des images par seconde d'un jeu avec PresentMon (Intel, licence MIT, livré avec Jauge).

PresentMon lit les événements d'affichage de Windows (ETW) : il ne s'injecte pas dans le jeu, donc pas de
souci d'anti-triche. Il faut les droits administrateur (ou le groupe « Utilisateurs du journal de performances »).

Calcul, le même que les outils de test reconnus :
- FPS moyen = 1000 / temps moyen entre deux images ;
- 1 % low = 1000 / 99e centile des temps d'image (l'image la plus lente parmi les 99 % meilleures) ;
- 0,1 % low = pareil au 99,9e centile.
"""
import csv
import glob
import json
import os
import random
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
IGNORED = {"explorer", "applicationframehost", "textinputhost", "systemsettings", "jauge", "claude", "searchhost",
           "shellexperiencehost", "startmenuexperiencehost", "lockapp", "msedgewebview2"}


def presentmon_path(base):
    """PresentMon livré avec Jauge (dossier presentmon à côté des assets), ou None."""
    found = sorted(glob.glob(str(Path(base) / "presentmon" / "PresentMon*.exe")))
    return found[-1] if found else None


def windows_apps():
    """Programmes qui ont une fenêtre visible : [{name, title, pid}], le jeu est dedans."""
    if sys.platform != "win32":
        return [{"name": "cs2", "title": "Counter-Strike 2", "pid": 4242},
                {"name": "Discord", "title": "Discord", "pid": 1200}]
    script = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
              "@(Get-Process|?{$_.MainWindowHandle -ne 0 -and $_.MainWindowTitle}|"
              "%{@{name=$_.ProcessName;title=$_.MainWindowTitle;pid=$_.Id}})|ConvertTo-Json -Compress")
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=30, creationflags=NO_WINDOW)
    try:
        data = json.loads(r.stdout or "[]")
    except ValueError:
        return []
    if isinstance(data, dict):
        data = [data]
    return sorted((d for d in data if d.get("name", "").lower() not in IGNORED), key=lambda d: d["name"].lower())


def capture(exe, process, seconds, delay, out_csv):
    """Lance PresentMon et attend la fin. Renvoie le chemin du CSV. Lève OSError avec une raison claire."""
    out_csv = Path(out_csv)
    out_csv.unlink(missing_ok=True)
    args = [exe, "--process_name", f"{process}.exe", "--output_file", str(out_csv), "--timed", str(int(seconds)),
            "--delay", str(int(delay)), "--terminate_after_timed", "--stop_existing_session", "--no_console_stats",
            "--session_name", "Jauge"]
    r = subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=seconds + delay + 60,
                       creationflags=NO_WINDOW)
    if not out_csv.exists() or out_csv.stat().st_size == 0:
        why = (r.stderr or r.stdout or "").strip().splitlines()
        hint = why[-1] if why else f"code {r.returncode}"
        if "access" in hint.lower() or "denied" in hint.lower():
            raise OSError("PresentMon n'a pas les droits nécessaires : lance Jauge en administrateur.")
        raise OSError(f"Aucune image enregistrée. Le jeu était-il ouvert et au premier plan ? ({hint})")
    return out_csv


def fake_capture(seconds, delay, out_csv, base_ms=6.9):
    """Hors Windows : CSV d'exemple, pour l'aperçu et les tests."""
    time.sleep(min(2, delay + 0.5))
    rng = random.Random()
    with open(out_csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Application", "ProcessID", "SwapChainAddress", "MsBetweenPresents"])
        t = 0.0
        while t < seconds * 1000:
            ms = max(2.0, rng.gauss(base_ms, 0.6) + (rng.random() < 0.01) * rng.uniform(8, 20))
            w.writerow(["cs2.exe", 4242, "0x1", f"{ms:.3f}"])
            t += ms
    return Path(out_csv)


def percentile(sorted_values, p):
    """Centile p (0-100) par interpolation linéaire, sur une liste déjà triée."""
    if not sorted_values:
        return None
    k = (len(sorted_values) - 1) * p / 100
    lo = int(k)
    hi = min(lo + 1, len(sorted_values) - 1)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (k - lo)


def analyze(csv_path):
    """{frames, seconds, avg, low1, low01} à partir du CSV de PresentMon (chaîne d'affichage la plus active)."""
    chains = {}
    with open(csv_path, newline="", encoding="utf-8", errors="replace") as f:
        for row in csv.DictReader(f):
            try:
                ms = float(row.get("MsBetweenPresents") or "nan")
            except ValueError:
                continue
            if ms > 0 and ms == ms:                      # écarte NA et zéros
                chains.setdefault((row.get("ProcessID"), row.get("SwapChainAddress")), []).append(ms)
    if not chains:
        raise ValueError("Le fichier de mesure ne contient aucune image.")
    times = max(chains.values(), key=len)
    if len(times) < 30:
        raise ValueError("Trop peu d'images enregistrées pour un résultat fiable.")
    s = sorted(times)
    mean = sum(times) / len(times)
    return {"frames": len(times), "seconds": round(sum(times) / 1000, 1), "avg": 1000 / mean,
            "low1": 1000 / percentile(s, 99), "low01": 1000 / percentile(s, 99.9)}


class History:
    """Mesures gardées dans mesures.json, avec la liste des optimisations actives au moment de chacune."""

    def __init__(self, path):
        self.path = Path(path)
        try:
            self.items = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(self.items, list):
                self.items = []
        except (OSError, ValueError):
            self.items = []

    def add(self, game, result, active, title=""):
        item = {"date": datetime.now().strftime("%Y-%m-%d %H:%M"), "game": game, **result, "active": sorted(active)}
        if title:
            item["title"] = title
        self.items.append(item)
        self.items = self.items[-200:]
        tmp = self.path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(self.items, indent=1, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            pass
        return item

    def previous(self, item):
        """Mesure précédente du même jeu, ou None."""
        same = [x for x in self.items if x["game"].lower() == item["game"].lower() and x is not item]
        before = [x for x in same if x["date"] <= item["date"]]
        return before[-1] if before else None


def compare(old, new, names):
    """Écarts en % et optimisations qui ont changé entre deux mesures."""
    pct = lambda a, b: (b - a) / a * 100 if a else 0.0           # noqa: E731
    on = [names.get(i, i) for i in sorted(set(new["active"]) - set(old["active"]))]
    off = [names.get(i, i) for i in sorted(set(old["active"]) - set(new["active"]))]
    return {"avg": pct(old["avg"], new["avg"]), "low1": pct(old["low1"], new["low1"]),
            "low01": pct(old["low01"], new["low01"]), "turned_on": on, "turned_off": off}
