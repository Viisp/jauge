"""Double de winsys.py, tout en mémoire : sert aux tests et à l'aperçu de l'interface hors Windows.

Mêmes fonctions que winsys ; rien ne touche au vrai système. `restart()` simule un redémarrage :
les réglages qui attendent un redémarrage prennent effet.
"""
import copy


class Demo:
    def __init__(self, admin=True, build=26100):
        self.reg = {}                       # (hive, path) -> {name: [value, kind]}
        self.admin, self._build = admin, build
        self.mouse = [6, 10, 1]
        self.screens = [{"id": r"\\.\DISPLAY1", "name": "Écran principal", "primary": True,
                         "width": 2560, "height": 1440, "hz": 60, "max_hz": 165}]
        self.power = {"scheme": "381b4222-f694-41f0-9685-ff5bb260df2e",
                      "overlay": "00000000-0000-0000-0000-000000000000"}
        self.hvci = True
        self.caps = {"supported": True, "enabled": False, "default": False}
        self.features = {"VirtualMachinePlatform": "Enabled"}
        self.folders = {"user": ["Discord.lnk"], "all": []}
        self.nv = {}                        # réglages du profil global NVIDIA : {id: valeur}
        self.has_nv = True
        self.ram = [{"speed": 3200, "configured": 2133, "part": "CMK16GX4M2B3200C16", "capacity": 8589934592, "type": 26}] * 2
        self.bar = {"bar1_mib": 256, "vram_mib": 12288}
        self.fail = set()                   # noms de fonctions qui doivent échouer (tests)
        self.ignore = set()                 # écritures acceptées mais sans effet (tests de vérification)
        key = r"Software\Microsoft\Windows\CurrentVersion\Run"
        self.reg[("HKCU", key)] = {"Discord": ['"C:\\Discord\\Update.exe" --processStart Discord.exe', "sz"],
                                   "Steam": ['"C:\\Steam\\steam.exe" -silent', "sz"],
                                   "gg.metabot.desktop": ['"C:\\MetaBot\\MetaBot.exe" --hidden', "sz"],
                                   "AF_counter_41": ["22", "sz"],
                                   "AF_uuid_41": ["6f9619ff-8b86-d011-b42d-00c04fc964ff", "sz"]}
        self.reg[("HKLM", key)] = {"RtkAudUService": ['"C:\\Windows\\System32\\RtkAudUService64.exe" -background', "sz"]}
        self.reg[("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run")] = {
            "Steam": ["030000000000000000000000", "binary"]}
        self.reg[("HKLM", r"SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity")] = {
            "Enabled": [1, "dword"]}

    def _check(self, name):
        if name in self.fail:
            raise OSError(f"échec simulé : {name}")

    # registre
    def reg_get(self, hive, path, name):
        v = self.reg.get((hive, path), {}).get(name)
        return copy.deepcopy(v)

    def reg_set(self, hive, path, name, value, kind):
        self._check("reg_set")
        if (path, name) in self.ignore:
            return
        self.reg.setdefault((hive, path), {})[name] = [value, kind]

    def reg_del(self, hive, path, name):
        self._check("reg_del")
        self.reg.get((hive, path), {}).pop(name, None)

    def reg_values(self, hive, path):
        return copy.deepcopy(self.reg.get((hive, path), {}))

    # système
    def is_admin(self):
        return self.admin

    def build(self):
        return self._build

    def sysinfo(self):
        return {"os": "Microsoft Windows 11 Famille", "build": self._build, "ram": 33554432,
                "cpu": "AMD Ryzen 7 7800X3D 8-Core Processor", "battery": False,
                "gpus": [{"name": "NVIDIA GeForce RTX 4070", "driver": "32.0.15.6636", "date": "2026-11-04"}]}

    def mouse_get(self):
        return list(self.mouse)

    def mouse_set(self, values):
        self._check("mouse_set")
        self.mouse = list(values)

    def displays(self):
        return copy.deepcopy(self.screens)

    def set_refresh(self, device, hz):
        self._check("set_refresh")
        for s in self.screens:
            if s["id"] == device:
                s["hz"] = hz

    def power_get(self):
        return dict(self.power)

    def power_overlay_supported(self):
        return True

    def power_set(self, scheme=None, overlay=None):
        self._check("power_set")
        if scheme:
            self.power["scheme"] = scheme
        if overlay is not None:
            self.power["overlay"] = overlay

    def hvci_running(self):
        return self.hvci

    def hags_caps(self):
        return dict(self.caps)

    def feature_state(self, name):
        return self.features.get(name)

    def feature_set(self, name, enable):
        self._check("feature_set")
        cur = self.features[name]
        if enable:
            self.features[name] = "Enabled" if cur == "Disable Pending" else "Enable Pending"
        else:
            self.features[name] = "Disabled" if cur == "Enable Pending" else "Disable Pending"

    def startup_folder(self, scope):
        return list(self.folders.get(scope, []))

    def startup_file(self, hive, name):
        return name

    def file_exists(self, path):
        return "metabot" not in path.lower()

    def file_description(self, path):
        return {"RtkAudUService64.exe": "Realtek HD Audio Universal Service",
                "steam.exe": "Steam"}.get(str(path).split("\\")[-1], "")

    def restore_point(self, description):
        return True, "Point de restauration créé."

    def open_target(self, target):
        pass

    def nv_available(self):
        return self.has_nv

    def nv_get(self, sid):
        return {"value": self.nv[sid], "own": True} if sid in self.nv else None

    def nv_set(self, sid, value):
        self._check("nv_set")
        self.nv[sid] = value

    def nv_delete(self, sid):
        self.nv.pop(sid, None)

    def memory_modules(self):
        return [dict(m) for m in self.ram]

    def nvidia_bar(self):
        return dict(self.bar) if self.bar else None

    def restart(self):
        """Simule un redémarrage de Windows."""
        v = self.reg_get("HKLM", r"SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity",
                         "Enabled")
        self.hvci = bool(v and v[0] == 1)
        v = self.reg_get("HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "HwSchMode")
        self.caps["enabled"] = (v[0] == 2) if v else self.caps["default"]
        for k, s in self.features.items():
            self.features[k] = {"Enable Pending": "Enabled", "Disable Pending": "Disabled"}.get(s, s)
