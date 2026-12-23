"""Accès réel à Windows : registre, souris, écrans, mode d'alimentation, fonctionnalités, WMI.

Chaque fonction lit ou écrit un seul réglage et ne décide rien : les règles (quoi écrire, comment vérifier,
comment revenir en arrière) sont dans tweaks.py. Un double de ce module pour les tests et l'aperçu hors
Windows est dans demo.py ; les deux ont exactement les mêmes fonctions.
"""
import ctypes
import json
import os
import subprocess
import sys
import uuid
from ctypes import wintypes
from pathlib import Path

import winreg

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
HIVES = {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE}
TYPES = {"dword": winreg.REG_DWORD, "sz": winreg.REG_SZ, "binary": winreg.REG_BINARY}
TYPE_NAMES = {v: k for k, v in TYPES.items()}


# ---------- registre ----------
def reg_get(hive, path, name):
    """(valeur, type) ou None si la valeur n'existe pas. Toujours la vue 64 bits du registre."""
    try:
        with winreg.OpenKey(HIVES[hive], path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
            value, kind = winreg.QueryValueEx(k, name)
    except FileNotFoundError:
        return None
    if isinstance(value, bytes):
        value = value.hex()
    return [value, TYPE_NAMES.get(kind, "sz")]


def reg_set(hive, path, name, value, kind):
    if kind == "binary":
        value = bytes.fromhex(value)
    with winreg.CreateKeyEx(HIVES[hive], path, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as k:
        winreg.SetValueEx(k, name, 0, TYPES[kind], value)


def reg_del(hive, path, name):
    try:
        with winreg.OpenKey(HIVES[hive], path, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as k:
            winreg.DeleteValue(k, name)
    except FileNotFoundError:
        pass


def reg_values(hive, path):
    """Toutes les valeurs d'une clé : {nom: (valeur, type)}."""
    out = {}
    try:
        with winreg.OpenKey(HIVES[hive], path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
            i = 0
            while True:
                try:
                    name, value, kind = winreg.EnumValue(k, i)
                except OSError:
                    break
                if isinstance(value, bytes):
                    value = value.hex()
                out[name] = [value, TYPE_NAMES.get(kind, "sz")]
                i += 1
    except FileNotFoundError:
        pass
    return out


# ---------- système ----------
def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def build():
    return sys.getwindowsversion().build


def powershell(script, timeout=60):
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                       capture_output=True, text=True, timeout=timeout, creationflags=NO_WINDOW,
                       encoding="utf-8", errors="replace")
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def sysinfo():
    """Résumé du PC pour le tableau de bord (une seule requête PowerShell, ~1 s)."""
    script = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
              "$o=@{};$os=Get-CimInstance Win32_OperatingSystem;$o.os=$os.Caption;$o.ram=$os.TotalVisibleMemorySize;"
              "$o.cpu=(Get-CimInstance Win32_Processor|Select -First 1).Name;"
              "$o.gpus=@(Get-CimInstance Win32_VideoController|%{@{name=$_.Name;driver=$_.DriverVersion;"
              "date=if($_.DriverDate){$_.DriverDate.ToString('yyyy-MM-dd')}else{''}}});"
              "$o.battery=[bool](Get-CimInstance Win32_Battery);"
              "$o|ConvertTo-Json -Depth 3 -Compress")
    try:
        code, out, _ = powershell(script, 30)
        data = json.loads(out) if code == 0 and out else {}
    except Exception:
        data = {}
    data["build"] = build()
    return data


# ---------- souris : « Améliorer la précision du pointeur » ----------
SPI_GETMOUSE, SPI_SETMOUSE = 0x0003, 0x0004
SPIF_UPDATEINIFILE, SPIF_SENDCHANGE = 0x01, 0x02


def mouse_get():
    arr = (ctypes.c_int * 3)()
    if not ctypes.windll.user32.SystemParametersInfoW(SPI_GETMOUSE, 0, arr, 0):
        raise OSError("lecture des réglages de la souris impossible")
    return list(arr)                       # [seuil 1, seuil 2, accélération]


def mouse_set(values):
    arr = (ctypes.c_int * 3)(*values)
    if not ctypes.windll.user32.SystemParametersInfoW(SPI_SETMOUSE, 0, arr, SPIF_UPDATEINIFILE | SPIF_SENDCHANGE):
        raise OSError("Windows a refusé le réglage de la souris")


# ---------- écrans : fréquence de rafraîchissement ----------
class DEVMODEW(ctypes.Structure):
    _fields_ = [("dmDeviceName", wintypes.WCHAR * 32), ("dmSpecVersion", wintypes.WORD),
                ("dmDriverVersion", wintypes.WORD), ("dmSize", wintypes.WORD), ("dmDriverExtra", wintypes.WORD),
                ("dmFields", wintypes.DWORD), ("dmPositionX", wintypes.LONG), ("dmPositionY", wintypes.LONG),
                ("dmDisplayOrientation", wintypes.DWORD), ("dmDisplayFixedOutput", wintypes.DWORD),
                ("dmColor", ctypes.c_short), ("dmDuplex", ctypes.c_short), ("dmYResolution", ctypes.c_short),
                ("dmTTOption", ctypes.c_short), ("dmCollate", ctypes.c_short), ("dmFormName", wintypes.WCHAR * 32),
                ("dmLogPixels", wintypes.WORD), ("dmBitsPerPel", wintypes.DWORD), ("dmPelsWidth", wintypes.DWORD),
                ("dmPelsHeight", wintypes.DWORD), ("dmDisplayFlags", wintypes.DWORD),
                ("dmDisplayFrequency", wintypes.DWORD), ("dmICMMethod", wintypes.DWORD),
                ("dmICMIntent", wintypes.DWORD), ("dmMediaType", wintypes.DWORD), ("dmDitherType", wintypes.DWORD),
                ("dmReserved1", wintypes.DWORD), ("dmReserved2", wintypes.DWORD),
                ("dmPanningWidth", wintypes.DWORD), ("dmPanningHeight", wintypes.DWORD)]


class DISPLAY_DEVICEW(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("DeviceName", wintypes.WCHAR * 32), ("DeviceString", wintypes.WCHAR * 128),
                ("StateFlags", wintypes.DWORD), ("DeviceID", wintypes.WCHAR * 128), ("DeviceKey", wintypes.WCHAR * 128)]


ENUM_CURRENT_SETTINGS = -1
DM_DISPLAYFREQUENCY = 0x400000
CDS_UPDATEREGISTRY = 0x1
ATTACHED_TO_DESKTOP, PRIMARY = 0x1, 0x4


def _devmode():
    dm = DEVMODEW()
    dm.dmSize = ctypes.sizeof(DEVMODEW)
    return dm


def displays():
    """Écrans allumés : [{id, name, primary, width, height, hz, max_hz}] (max = à la résolution actuelle)."""
    user32 = ctypes.windll.user32
    out = []
    i = 0
    while True:
        dd = DISPLAY_DEVICEW()
        dd.cb = ctypes.sizeof(dd)
        if not user32.EnumDisplayDevicesW(None, i, ctypes.byref(dd), 0):
            break
        i += 1
        if not dd.StateFlags & ATTACHED_TO_DESKTOP:
            continue
        cur = _devmode()
        if not user32.EnumDisplaySettingsW(dd.DeviceName, ENUM_CURRENT_SETTINGS, ctypes.byref(cur)):
            continue
        best = cur.dmDisplayFrequency
        j = 0
        while True:
            m = _devmode()
            if not user32.EnumDisplaySettingsW(dd.DeviceName, j, ctypes.byref(m)):
                break
            j += 1
            if (m.dmPelsWidth, m.dmPelsHeight, m.dmBitsPerPel, m.dmDisplayFlags) == \
                    (cur.dmPelsWidth, cur.dmPelsHeight, cur.dmBitsPerPel, cur.dmDisplayFlags):
                best = max(best, m.dmDisplayFrequency)
        out.append({"id": dd.DeviceName, "name": dd.DeviceString, "primary": bool(dd.StateFlags & PRIMARY),
                    "width": cur.dmPelsWidth, "height": cur.dmPelsHeight, "hz": cur.dmDisplayFrequency, "max_hz": best})
    return out


def set_refresh(device, hz):
    user32 = ctypes.windll.user32
    dm = _devmode()
    if not user32.EnumDisplaySettingsW(device, ENUM_CURRENT_SETTINGS, ctypes.byref(dm)):
        raise OSError("écran introuvable")
    dm.dmDisplayFrequency = int(hz)
    dm.dmFields = DM_DISPLAYFREQUENCY
    r = user32.ChangeDisplaySettingsExW(device, ctypes.byref(dm), None, CDS_UPDATEREGISTRY, None)
    if r != 0:
        raise OSError(f"Windows a refusé {hz} Hz (code {r})")


# ---------- mode d'alimentation (curseur « Mode d'alimentation » des Paramètres) ----------
class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8)]

    @classmethod
    def of(cls, text):
        g = cls()
        ctypes.memmove(ctypes.byref(g), uuid.UUID(text).bytes_le, 16)
        return g

    def text(self):
        return str(uuid.UUID(bytes_le=bytes(self)))


def power_get():
    """{scheme, overlay} : plan d'alimentation actif et position du curseur « Mode d'alimentation »."""
    pp = ctypes.windll.powrprof
    ptr = ctypes.POINTER(GUID)()
    if pp.PowerGetActiveScheme(None, ctypes.byref(ptr)) != 0:
        raise OSError("plan d'alimentation illisible")
    scheme = ptr.contents.text()
    ctypes.windll.kernel32.LocalFree(ptr)
    overlay = None
    fn = getattr(pp, "PowerGetEffectiveOverlayScheme", None)
    if fn:
        g = GUID()
        if fn(ctypes.byref(g)) == 0:
            overlay = g.text()
    return {"scheme": scheme, "overlay": overlay}


def power_overlay_supported():
    return hasattr(ctypes.windll.powrprof, "PowerSetActiveOverlayScheme")


def power_set(scheme=None, overlay=None):
    pp = ctypes.windll.powrprof
    if scheme:
        g = GUID.of(scheme)
        if pp.PowerSetActiveScheme(None, ctypes.byref(g)) != 0:
            raise OSError("Windows a refusé le plan d'alimentation")
    if overlay is not None:
        fn = pp.PowerSetActiveOverlayScheme
        fn.argtypes = [GUID]
        if fn(GUID.of(overlay)) != 0:
            raise OSError("Windows a refusé le mode d'alimentation")


# ---------- intégrité de la mémoire (HVCI) ----------
def hvci_running():
    """True si l'intégrité de la mémoire tourne en ce moment, False sinon, None si on ne sait pas."""
    code, out, _ = powershell("(Get-CimInstance -ClassName Win32_DeviceGuard -Namespace "
                              "root\\Microsoft\\Windows\\DeviceGuard).SecurityServicesRunning -join ','", 30)
    if code != 0:
        return None
    return "2" in out.split(",")


# ---------- planification GPU (HAGS) : ce que le pilote déclare ----------
class _AdapterInfo(ctypes.Structure):
    _fields_ = [("hAdapter", wintypes.UINT), ("LowPart", wintypes.DWORD), ("HighPart", wintypes.LONG),
                ("NumOfSources", wintypes.ULONG), ("bPrecisePresentRegionsPreferred", wintypes.BOOL)]


class _EnumAdapters2(ctypes.Structure):
    _fields_ = [("NumAdapters", wintypes.ULONG), ("pAdapters", ctypes.POINTER(_AdapterInfo))]


class _QueryAdapterInfo(ctypes.Structure):
    _fields_ = [("hAdapter", wintypes.UINT), ("Type", ctypes.c_int), ("pPrivateDriverData", ctypes.c_void_p),
                ("PrivateDriverDataSize", wintypes.UINT)]


KMTQAITYPE_WDDM_2_7_CAPS = 70


def hags_caps():
    """{supported, enabled, default} pour la carte qui gère la planification GPU, ou None si inconnu."""
    try:
        gdi = ctypes.windll.gdi32
        e = _EnumAdapters2()
        if gdi.D3DKMTEnumAdapters2(ctypes.byref(e)) != 0 or not e.NumAdapters:
            return None
        arr = (_AdapterInfo * e.NumAdapters)()
        e.pAdapters = arr
        if gdi.D3DKMTEnumAdapters2(ctypes.byref(e)) != 0:
            return None
        best = None
        for a in arr[:e.NumAdapters]:
            caps = wintypes.UINT(0)
            q = _QueryAdapterInfo(a.hAdapter, KMTQAITYPE_WDDM_2_7_CAPS, ctypes.cast(ctypes.byref(caps), ctypes.c_void_p),
                                  ctypes.sizeof(caps))
            if gdi.D3DKMTQueryAdapterInfo(ctypes.byref(q)) == 0:
                v = caps.value
                info = {"supported": bool(v & 1), "enabled": bool(v & 2), "default": bool(v & 4)}
                if info["supported"] and (best is None or not best["supported"]):
                    best = info
                elif best is None:
                    best = info
            close = wintypes.UINT(a.hAdapter)
            gdi.D3DKMTCloseAdapter(ctypes.byref(close))
        return best
    except Exception:
        return None


# ---------- fonctionnalités Windows (DISM) ----------
def feature_state(name):
    """'Enabled', 'Disabled', 'Enable Pending', 'Disable Pending' ou None (fonctionnalité absente)."""
    r = subprocess.run(["dism", "/online", "/English", "/get-featureinfo", f"/featurename:{name}"],
                       capture_output=True, text=True, timeout=120, creationflags=NO_WINDOW, errors="replace")
    for line in r.stdout.splitlines():
        if line.strip().lower().startswith("state :"):
            return line.split(":", 1)[1].strip()
    return None


def feature_set(name, enable):
    verb = "/enable-feature" if enable else "/disable-feature"
    r = subprocess.run(["dism", "/online", "/English", verb, f"/featurename:{name}", "/norestart", "/quiet"],
                       capture_output=True, text=True, timeout=600, creationflags=NO_WINDOW, errors="replace")
    if r.returncode not in (0, 3010):              # 3010 : réussi, redémarrage nécessaire
        raise OSError(f"DISM a échoué (code {r.returncode})")


# ---------- dossiers « Démarrage » ----------
def startup_folder(scope):
    base = os.environ.get("APPDATA" if scope == "user" else "PROGRAMDATA", "")
    sub = "Microsoft\\Windows\\Start Menu\\Programs\\Startup" if scope == "user" else \
        "Microsoft\\Windows\\Start Menu\\Programs\\StartUp"
    folder = Path(base) / sub
    try:
        return sorted(p.name for p in folder.iterdir() if p.is_file() and p.name.lower() != "desktop.ini")
    except OSError:
        return []


def startup_file(hive, name):
    """Chemin d'un élément du dossier Démarrage (utilisateur ou commun)."""
    base = os.environ.get("APPDATA" if hive == "HKCU" else "PROGRAMDATA", "")
    return str(Path(base) / "Microsoft\\Windows\\Start Menu\\Programs\\Startup" / name)


def file_exists(path):
    """lexists : les raccourcis du Microsoft Store (WindowsApps) existent mais ne s'ouvrent pas comme un fichier."""
    return os.path.lexists(path)


def file_description(path):
    """Nom lisible d'un programme (« Description du fichier » dans ses propriétés), ou ''."""
    try:
        ver = ctypes.WinDLL("version")
        size = ver.GetFileVersionInfoSizeW(str(path), None)
        if not size:
            return ""
        buf = ctypes.create_string_buffer(size)
        if not ver.GetFileVersionInfoW(str(path), 0, size, buf):
            return ""
        ptr, n = ctypes.c_void_p(), wintypes.UINT()
        if not ver.VerQueryValueW(buf, "\\VarFileInfo\\Translation", ctypes.byref(ptr), ctypes.byref(n)) or n.value < 4:
            return ""
        lang, page = ctypes.cast(ptr, ctypes.POINTER(wintypes.WORD * 2)).contents
        key = f"\\StringFileInfo\\{lang:04x}{page:04x}\\FileDescription"
        if not ver.VerQueryValueW(buf, key, ctypes.byref(ptr), ctypes.byref(n)) or not n.value:
            return ""
        return ctypes.wstring_at(ptr.value).strip()
    except (OSError, ValueError):
        return ""


# ---------- point de restauration ----------
def restore_point(description):
    """Crée un point de restauration et vérifie qu'il existe vraiment (Windows en refuse un par 24 h)."""
    script = ("$before=(Get-ComputerRestorePoint|Measure-Object).Count;"
              f"Checkpoint-Computer -Description '{description}' -RestorePointType MODIFY_SETTINGS -ErrorAction Stop "
              "-WarningAction SilentlyContinue;"
              "$after=(Get-ComputerRestorePoint|Measure-Object).Count;if($after -gt $before){'ok'}else{'skip'}")
    code, out, err = powershell(script, 300)
    if code != 0:
        if "disabled" in err.lower() or "désactiv" in err.lower() or "0x80042306" in err:
            return False, "La protection du système est désactivée sur ce PC : Windows ne peut pas créer de point."
        return False, "Windows n'a pas pu créer le point de restauration."
    if out.endswith("skip"):
        return False, "Windows n'a pas créé de nouveau point : il en accepte un seul toutes les 24 heures."
    return True, "Point de restauration créé."


def open_target(target):
    """Ouvre une page des Paramètres (ms-settings:...) ou un programme."""
    os.startfile(target)


# ---------- pilote NVIDIA : NVAPI (outil officiel de NVIDIA, licence MIT) ----------
# Réglages du profil global du pilote, ceux de « Gérer les paramètres 3D > Paramètres globaux ».
# Identifiants des fonctions : nvapi_interface.h ; structure : nvapi.h (github.com/NVIDIA/nvapi).
_NV_IDS = {"Initialize": 0x0150E828, "CreateSession": 0x0694D52E, "DestroySession": 0xDAD9CFF8,
           "LoadSettings": 0x375DBD6B, "SaveSettings": 0xFCBC7E14, "GetCurrentGlobalProfile": 0x617BFF9F,
           "GetSetting": 0x73BF8338, "SetSetting": 0x577DD202, "DeleteProfileSetting": 0xE4A26362}
NVAPI_SETTING_NOT_FOUND = -160
NVAPI_INVALID_USER_PRIVILEGE = -137


class NVDRS_SETTING(ctypes.Structure):
    _pack_ = 4
    _fields_ = [("version", ctypes.c_uint32), ("settingName", ctypes.c_uint16 * 2048),
                ("settingId", ctypes.c_uint32), ("settingType", ctypes.c_int), ("settingLocation", ctypes.c_int),
                ("isCurrentPredefined", ctypes.c_uint32), ("isPredefinedValid", ctypes.c_uint32),
                ("predefined", ctypes.c_uint8 * 4100), ("current", ctypes.c_uint8 * 4100)]


NVDRS_SETTING_VER = ctypes.sizeof(NVDRS_SETTING) | (1 << 16)
_nv = {}


def _nvfn(name, *argtypes):
    if "qi" not in _nv:
        dll = ctypes.WinDLL("nvapi64.dll")
        qi = dll.nvapi_QueryInterface
        qi.restype = ctypes.c_void_p
        qi.argtypes = [ctypes.c_uint32]
        _nv["qi"] = qi
    ptr = _nv["qi"](_NV_IDS[name])
    if not ptr:
        raise OSError(f"NVAPI : fonction {name} absente de ce pilote")
    return ctypes.CFUNCTYPE(ctypes.c_int, *argtypes)(ptr)


def _nv_check(code, what):
    if code == NVAPI_INVALID_USER_PRIVILEGE:
        raise PermissionError("le pilote NVIDIA demande les droits administrateur")
    if code != 0:
        raise OSError(f"NVAPI {what} : code {code}")


def nv_available():
    """True si une carte NVIDIA et son pilote répondent."""
    try:
        if not _nv.get("init"):
            _nv_check(_nvfn("Initialize")(), "Initialize")
            _nv["init"] = True
        return True
    except Exception:
        return False


class _NvSession:
    def __enter__(self):
        if not nv_available():
            raise OSError("pas de carte NVIDIA ou pilote absent")
        self.h = ctypes.c_void_p()
        _nv_check(_nvfn("CreateSession", ctypes.POINTER(ctypes.c_void_p))(ctypes.byref(self.h)), "CreateSession")
        _nv_check(_nvfn("LoadSettings", ctypes.c_void_p)(self.h), "LoadSettings")
        self.p = ctypes.c_void_p()
        _nv_check(_nvfn("GetCurrentGlobalProfile", ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))(
            self.h, ctypes.byref(self.p)), "GetCurrentGlobalProfile")
        return self

    def save(self):
        _nv_check(_nvfn("SaveSettings", ctypes.c_void_p)(self.h), "SaveSettings")

    def __exit__(self, *exc):
        _nvfn("DestroySession", ctypes.c_void_p)(self.h)


def nv_get(setting_id):
    """{value, own} : valeur en vigueur dans le profil global, own=True si elle y est réglée (pas la valeur
    par défaut du pilote). None si le pilote ne connaît pas ce réglage."""
    with _NvSession() as s:
        st = NVDRS_SETTING()
        st.version = NVDRS_SETTING_VER
        code = _nvfn("GetSetting", ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(NVDRS_SETTING))(
            s.h, s.p, setting_id, ctypes.byref(st))
        if code == NVAPI_SETTING_NOT_FOUND:
            return None
        _nv_check(code, "GetSetting")
        value = int.from_bytes(bytes(st.current[:4]), "little")
        return {"value": value, "own": st.settingLocation == 0}


def nv_set(setting_id, value):
    with _NvSession() as s:
        st = NVDRS_SETTING()
        st.version = NVDRS_SETTING_VER
        st.settingId = setting_id
        st.settingType = 0                         # NVDRS_DWORD_TYPE
        ctypes.memmove(st.current, int(value).to_bytes(4, "little"), 4)
        _nv_check(_nvfn("SetSetting", ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(NVDRS_SETTING))(
            s.h, s.p, ctypes.byref(st)), "SetSetting")
        s.save()


def nv_delete(setting_id):
    """Retire le réglage du profil global : le pilote reprend sa valeur par défaut."""
    with _NvSession() as s:
        code = _nvfn("DeleteProfileSetting", ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32)(s.h, s.p, setting_id)
        if code != NVAPI_SETTING_NOT_FOUND:
            _nv_check(code, "DeleteProfileSetting")
        s.save()


# ---------- matériel : mémoire vive et Resizable BAR (lecture seule) ----------
def memory_modules():
    """[{speed, configured, part, capacity}] : vitesse annoncée et vitesse réelle en MT/s de chaque barrette."""
    code, out, _ = powershell("[Console]::OutputEncoding=[Text.Encoding]::UTF8;@(Get-CimInstance Win32_PhysicalMemory|"
                              "%{@{speed=$_.Speed;configured=$_.ConfiguredClockSpeed;part=$_.PartNumber;"
                              "capacity=$_.Capacity;type=$_.SMBIOSMemoryType}})|ConvertTo-Json -Compress", 30)
    if code != 0 or not out:
        return []
    data = json.loads(out)
    return [data] if isinstance(data, dict) else data


def nvidia_bar():
    """{bar1_mib, vram_mib} lus par nvidia-smi (livré avec le pilote NVIDIA), ou None."""
    exe = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "nvidia-smi.exe"
    if not exe.exists():
        return None
    r = subprocess.run([str(exe), "--query-gpu=memory.total", "--format=csv,noheader,nounits"], capture_output=True,
                       text=True, timeout=20, creationflags=NO_WINDOW)
    q = subprocess.run([str(exe), "-q", "-d", "MEMORY"], capture_output=True, text=True, timeout=20,
                       creationflags=NO_WINDOW)
    try:
        vram = int(r.stdout.strip().splitlines()[0])
        lines = q.stdout.splitlines()
        i = next(n for n, line in enumerate(lines) if "BAR1 Memory Usage" in line)
        bar1 = int(next(line for line in lines[i:i + 4] if "Total" in line).split(":")[1].split()[0])
    except (ValueError, IndexError, StopIteration):
        return None
    return {"bar1_mib": bar1, "vram_mib": vram}
