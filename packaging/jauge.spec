# PyInstaller : programme autonome (sans Python installé).
# Lancer depuis la racine du projet :  .venv\Scripts\pyinstaller packaging\jauge.spec --noconfirm
# uac_admin : Windows demande les droits administrateur au lancement (une seule fois), nécessaires pour
# les réglages de la machine (planification GPU, intégrité de la mémoire, fonctionnalités Windows).
from pathlib import Path

ROOT = Path(SPECPATH).parent

datas = [(str(ROOT / "assets" / "icon.ico"), "assets"), (str(ROOT / "assets" / "logo.png"), "assets")]
# PresentMon (packaging/get_presentmon.ps1) : outil de mesure des FPS, avec sa licence
for f in (ROOT / "presentmon").glob("*"):
    datas.append((str(f), "presentmon"))
hidden = ["PySide6.QtSvg", "PySide6.QtNetwork"]

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    datas=datas,
    hiddenimports=hidden,
    excludes=["tkinter", "matplotlib", "numpy", "PIL", "scipy", "pytest", "IPython"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="Jauge",
    console=False,
    uac_admin=True,
    icon=str(ROOT / "assets" / "icon.ico"),
)
coll = COLLECT(exe, a.binaries, a.datas, name="Jauge", upx=False)
