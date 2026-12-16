import json
import os
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)  # True une fois empaquetée avec PyInstaller (sans Python installé)
APP_DIR = Path(sys._MEIPASS) if FROZEN else Path(__file__).resolve().parent.parent
ASSETS = APP_DIR / "assets"
DATA_DIR = Path(os.environ.get("JAUGE_DATA") or (Path(os.environ.get("APPDATA", str(Path.home()))) / "Jauge"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

DEFAULTS = {
    "auto_update": False,        # False = demander « Mettre à jour ? », True = toute seule
}


class Config:
    def __init__(self, path=None):
        self.path = Path(path) if path else DATA_DIR / "config.json"
        self.data = dict(DEFAULTS)
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                self.data.update(saved)
        except (OSError, ValueError):
            pass

    def __getitem__(self, key):
        return self.data[key]

    def set(self, key, value):
        self.data[key] = value
        tmp = self.path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            pass
