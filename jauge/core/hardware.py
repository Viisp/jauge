"""Deux vérifications du matériel, en lecture seule : vitesse de la mémoire vive (XMP / EXPO) et Resizable BAR.

Les deux se règlent dans le BIOS : Jauge ne change rien, il constate et explique quoi faire.
"""
import re

SOURCES_RAM = (("Intel : qu'est-ce que XMP", "https://www.intel.com/content/www/us/en/gaming/extreme-memory-profile-xmp.html"),
               ("AMD : EXPO pour Ryzen", "https://www.amd.com/en/products/processors/technologies/expo.html"))
SOURCES_BAR = (("NVIDIA : Resizable BAR sur les GeForce RTX 30",
                "https://www.nvidia.com/en-us/geforce/news/geforce-rtx-30-series-resizable-bar-support/"),)
DDR = {26: "DDR4", 34: "DDR5", 24: "DDR3"}
BASE = {"DDR4": 2666, "DDR5": 4800}      # vitesses de base courantes sans profil XMP / EXPO


def rated_from_part(part):
    """Vitesse annoncée lue dans la référence de la barrette (ex. CMK16GX4M2B3200C16 -> 3200), ou None."""
    for m in re.findall(r"(\d{4})", part or ""):
        n = int(m)
        if 2400 <= n <= 9600 and n % 100 in (0, 33, 66, 67):
            return n
    return None


def check_ram(S):
    """{state: ok | warn | unknown, value, text}"""
    try:
        mods = S.memory_modules()
    except Exception:
        mods = []
    if not mods:
        return {"state": "unknown", "value": "Inconnue", "text": "Windows n'a pas donné la vitesse de la mémoire."}
    configured = min(int(m.get("configured") or 0) for m in mods)
    kind = DDR.get(int(mods[0].get("type") or 0), "")
    rated = max((rated_from_part(m.get("part")) or 0) for m in mods) or None
    value = f"{configured} MT/s" + (f" ({kind})" if kind else "")
    if rated and configured < rated - 100:
        return {"state": "warn", "value": value, "speed": configured, "rated": rated,
                "text": f"Tes barrettes sont vendues pour {rated} MT/s mais tournent à {configured} MT/s : le profil "
                        "XMP (Intel) ou EXPO (AMD) est sans doute désactivé. Active-le dans le BIOS (une seule option, "
                        "souvent sur la première page). Une mémoire plus rapide améliore surtout les 1 % low dans les "
                        "jeux limités par le processeur."}
    if not rated and kind in BASE and configured <= BASE[kind]:
        return {"state": "warn", "value": value, "speed": configured,
                "text": f"{configured} MT/s est la vitesse de base de la {kind}. Si tes barrettes sont vendues plus "
                        "rapides (regarde l'étiquette ou la facture), active XMP / EXPO dans le BIOS."}
    return {"state": "ok", "value": value, "speed": configured,
            "text": "La mémoire tourne à sa vitesse prévue." if rated else
                    "La mémoire tourne au-dessus de la vitesse de base : un profil XMP / EXPO semble actif."}


def check_rebar(S):
    try:
        bar = S.nvidia_bar()
    except Exception:
        bar = None
    if not bar:
        return {"state": "unknown", "value": "Non vérifiable",
                "text": "Vérification possible seulement avec une carte NVIDIA. Sur AMD, regarde « Smart Access Memory » "
                        "dans AMD Software > Performances."}
    if bar["bar1_mib"] >= 0.9 * bar["vram_mib"]:
        return {"state": "ok", "value": "Actif", "text": "Resizable BAR est actif : le processeur accède à toute la "
                                                         "mémoire de la carte graphique."}
    return {"state": "warn", "value": "Inactif",
            "text": "Resizable BAR est coupé. Dans le BIOS, active « Above 4G Decoding » puis « Re-Size BAR Support » "
                    "(Windows doit démarrer en mode UEFI). NVIDIA mesure des gains dans une partie des jeux seulement : "
                    "le pilote ne l'utilise que pour les jeux où il aide."}
