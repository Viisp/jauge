"""Mesure de la connexion : ping vers la box et vers Internet (ICMP de Windows, aucune dépendance).

On ne règle rien ici : aucune modification réseau de Windows n'a de gain prouvé pour les jeux récents.
Mesurer permet en revanche de savoir d'où vient un problème (Wi-Fi, box, ou au-delà).
"""
import ctypes
import random
import socket
import statistics
import sys
import time

TARGETS = [("box", "Ta box (réseau local)"), ("1.1.1.1", "Cloudflare (1.1.1.1)"), ("8.8.8.8", "Google (8.8.8.8)")]


class _Options(ctypes.Structure):
    _fields_ = [("Ttl", ctypes.c_ubyte), ("Tos", ctypes.c_ubyte), ("Flags", ctypes.c_ubyte),
                ("OptionsSize", ctypes.c_ubyte), ("OptionsData", ctypes.c_void_p)]


class _Reply(ctypes.Structure):
    _fields_ = [("Address", ctypes.c_ulong), ("Status", ctypes.c_ulong), ("RoundTripTime", ctypes.c_ulong),
                ("DataSize", ctypes.c_ushort), ("Reserved", ctypes.c_ushort), ("Data", ctypes.c_void_p),
                ("Options", _Options)]


def gateway():
    """Adresse de la box (passerelle par défaut), ou None."""
    if sys.platform != "win32":
        return "192.168.1.1"
    row = (ctypes.c_ulong * 14)()
    dest = int.from_bytes(socket.inet_aton("1.1.1.1"), "little")
    if ctypes.windll.iphlpapi.GetBestRoute(dest, 0, ctypes.byref(row)) != 0:
        return None
    hop = row[3]
    return socket.inet_ntoa(int(hop).to_bytes(4, "little")) if hop else None


def ping_once(handle, ip, timeout_ms=1000):
    """Temps aller-retour en ms, ou None si perdu."""
    if handle is None:                                    # hors Windows : valeurs d'exemple
        time.sleep(0.05)
        return None if random.random() < 0.02 else max(1, int(random.gauss(18, 3)))
    data = b"jauge-ping-32-octets-de-donnees!"
    size = ctypes.sizeof(_Reply) + len(data) + 8
    buf = ctypes.create_string_buffer(size)
    addr = int.from_bytes(socket.inet_aton(ip), "little")
    n = ctypes.windll.iphlpapi.IcmpSendEcho(handle, addr, data, len(data), None, buf, size, timeout_ms)
    if not n:
        return None
    reply = _Reply.from_buffer(buf)
    return int(reply.RoundTripTime) if reply.Status == 0 else None


def measure(ip, count=20, gap=0.2, progress=None):
    """{sent, lost, avg, min, max, jitter} en ms."""
    handle = None
    if sys.platform == "win32":
        ctypes.windll.iphlpapi.IcmpCreateFile.restype = ctypes.c_void_p
        ctypes.windll.iphlpapi.IcmpSendEcho.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_char_p,
                                                        ctypes.c_ushort, ctypes.c_void_p, ctypes.c_void_p,
                                                        ctypes.c_ulong, ctypes.c_ulong]
        handle = ctypes.windll.iphlpapi.IcmpCreateFile()
    times = []
    try:
        for i in range(count):
            t = ping_once(handle, ip)
            if t is not None:
                times.append(t)
            if progress:
                progress(i + 1, count)
            time.sleep(gap)
    finally:
        if handle:
            ctypes.windll.iphlpapi.IcmpCloseHandle(ctypes.c_void_p(handle))
    return summarize(times, count)


def summarize(times, sent):
    if not times:
        return {"sent": sent, "lost": sent, "avg": None, "min": None, "max": None, "jitter": None}
    jitter = statistics.mean(abs(a - b) for a, b in zip(times, times[1:])) if len(times) > 1 else 0.0
    return {"sent": sent, "lost": sent - len(times), "avg": statistics.mean(times), "min": min(times),
            "max": max(times), "jitter": jitter}


def verdict(box, internet):
    """Phrase simple qui explique les résultats."""
    lines = []
    if box and box["avg"] is not None:
        if box["avg"] > 5 or (box["jitter"] or 0) > 3 or box["lost"]:
            lines.append("La liaison avec ta box est irrégulière : c'est typique du Wi-Fi. Un câble Ethernet ou le "
                         "Wi-Fi 5 GHz près de la box règle généralement ce problème.")
        else:
            lines.append("La liaison avec ta box est bonne.")
    if internet and internet["avg"] is not None:
        if internet["lost"]:
            lines.append(f"{internet['lost']} paquet(s) perdu(s) vers Internet : en jeu, ça se voit par des "
                         "téléportations. Si la box est bonne, le souci vient de la ligne ou du fournisseur.")
        elif (internet["jitter"] or 0) > 10:
            lines.append("Le ping vers Internet varie beaucoup. Un téléchargement ou une vidéo en cours sur le "
                         "réseau peut en être la cause.")
        else:
            lines.append("La connexion Internet est stable.")
    elif internet:
        lines.append("Aucune réponse d'Internet : vérifie la connexion.")
    return " ".join(lines)
