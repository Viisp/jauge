"""Programmes lancés au démarrage de Windows : même mécanisme que l'onglet « Démarrage » du Gestionnaire des tâches.

Jauge ne supprime rien : il marque le programme « désactivé » dans la clé StartupApproved, exactement comme
le Gestionnaire des tâches ou Paramètres > Applications > Démarrage. On peut le réactiver ici ou là-bas.
"""
import re
import struct
import time

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN32 = r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run"
APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved"

# (hive de la liste, chemin de la liste ou dossier, hive de l'approbation, sous-clé d'approbation, libellé)
SOURCES = [
    ("HKCU", RUN, "HKCU", "Run", "Registre (utilisateur)"),
    ("HKLM", RUN, "HKLM", "Run", "Registre (tous les utilisateurs)"),
    ("HKLM", RUN32, "HKLM", "Run32", "Registre (tous les utilisateurs, 32 bits)"),
    ("HKCU", "folder:user", "HKCU", "StartupFolder", "Dossier Démarrage (utilisateur)"),
    ("HKLM", "folder:all", "HKLM", "StartupFolder", "Dossier Démarrage (tous les utilisateurs)"),
]


def enabled_from(raw):
    """Valeur d'approbation -> activé ? Absente = activé. Octet de tête pair = activé, impair = désactivé."""
    if not raw:
        return True
    value = raw[0]
    try:
        return int(str(value)[:2], 16) % 2 == 0
    except ValueError:
        return True


def is_program(command):
    """Faux pour les données que certains logiciels rangent dans cette liste : rien, un nombre, un identifiant."""
    text = str(command or "").strip()
    return bool(text) and not (re.fullmatch(r"\{?[0-9a-fA-F-]+\}?", text) and re.search(r"\d", text))


def _filetime_now():
    return struct.pack("<Q", int((time.time() + 11644473600) * 10_000_000)).hex()


def entries(S):
    out = []
    for hive, where, ahive, asub, label in SOURCES:
        if where.startswith("folder:"):
            names = {n: "" for n in S.startup_folder(where.split(":", 1)[1])}
        else:
            names = {n: v[0] for n, v in S.reg_values(hive, where).items() if n and is_program(v[0])}
        for name, command in names.items():
            path = f"{APPROVED}\\{asub}"
            raw = S.reg_get(ahive, path, name)
            display = name.rsplit(".", 1)[0] if where.startswith("folder:") else name
            out.append({"key": f"{ahive}|{asub}|{name}", "name": display, "value_name": name, "command": str(command),
                        "source": label, "hive": ahive, "approved": path, "enabled": enabled_from(raw)})
    out.sort(key=lambda e: e["name"].lower())
    return out


def set_enabled(S, entry, on):
    value = ("02" + "00" * 11) if on else ("03000000" + _filetime_now())
    try:
        S.reg_set(entry["hive"], entry["approved"], entry["value_name"], value, "binary")
        ok = enabled_from(S.reg_get(entry["hive"], entry["approved"], entry["value_name"])) == on
    except Exception as e:
        return False, f"{entry['name']} : échec ({e})."
    if not ok:
        return False, f"{entry['name']} : Windows n'a pas pris la modification en compte."
    return True, f"{entry['name']} : {'se lancera' if on else 'ne se lancera plus'} au démarrage de Windows."
