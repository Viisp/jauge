"""Les optimisations : fiche (texte pour l'utilisateur) + lecture / écriture / retour en arrière du vrai réglage.

Règle commune : un interrupteur n'est « activé » que si le réglage Windows lu à l'instant a la valeur
optimisée. Les textes sont écrits pour un débutant ; aucun gain chiffré n'est promis quand aucune source
sérieuse ne le mesure.

Chaque optimisation sait :
- check(S)        -> None si utilisable ici, sinon la raison en clair ;
- read(S)         -> une photo du réglage actuel (enregistrable en JSON) ;
- is_on(snap)     -> la photo correspond-elle à l'optimisation appliquée ?
- turn_on(S)      -> appliquer ;
- put_back(S, s)  -> remettre exactement la photo `s` (l'état d'avant) ;
- turn_off(S, s)  -> désactiver quand aucune photo d'avant n'existe (False si aucune valeur neutre n'existe) ;
- pending(S, s)   -> écrit mais pas encore en service (attend un redémarrage).
`S` est le module winsys (vrai Windows) ou un objet demo.Demo (tests, aperçu).
"""

# ---------- sources ----------
SRC = {
    "gamemode": ("Microsoft : utiliser le mode Jeu", "https://support.microsoft.com/en-us/help/4028293/windows-using-game-mode-on-your-pc"),
    "windowed": ("Microsoft : optimisations pour les jeux en fenêtre", "https://support.microsoft.com/en-us/topic/3f006843-2c7e-4ed0-9a5e-f9389e535952"),
    "dx_graphics": ("Microsoft DirectX : la page Graphiques de Windows", "https://devblogs.microsoft.com/directx/navigating-the-redesigned-graphics-settings-page/"),
    "dx_vrr": ("Microsoft DirectX : VRR géré par Windows", "https://devblogs.microsoft.com/directx/os-variable-refresh-rate/"),
    "dx_hags": ("Microsoft DirectX : planification GPU matérielle", "https://devblogs.microsoft.com/directx/hardware-accelerated-gpu-scheduling/"),
    "gn_hags": ("Gamers Nexus : tests de la planification GPU", "https://gamersnexus.net/guides/3599-windows-10-hardware-accelerated-gpu-scheduling-benchmarks"),
    "ms_gaming": ("Microsoft : options pour optimiser les jeux sous Windows 11", "https://support.microsoft.com/en-us/topic/a255f612-2949-4373-a566-ff6f3f474613"),
    "learn_hvci": ("Microsoft Learn : intégrité de la mémoire", "https://learn.microsoft.com/en-us/windows/security/hardware-security/enable-virtualization-based-protection-of-code-integrity"),
    "th_vbs": ("Tom's Hardware : conseils de Microsoft pour les joueurs", "https://www.tomshardware.com/news/microsoft-windows-11-gaming-boost-tips"),
    "power": ("Microsoft Learn : curseur « Mode d'alimentation »", "https://learn.microsoft.com/en-us/windows-hardware/customize/desktop/customize-power-slider"),
    "xbox_dvr": ("Xbox Wire : enregistrement de jeu et performances", "https://news.xbox.com/en-us/2016/10/14/tips-on-windows-10-and-game-dvr-optimization"),
    "refresh": ("Microsoft : changer la fréquence de l'écran", "https://support.microsoft.com/en-us/help/4583945"),
    "bb_gsync": ("Blur Busters : réglages G-SYNC optimaux (tests de latence)", "https://blurbusters.com/gsync/gsync101-input-lag-tests-and-settings/14/"),
    "mouse": ("Microsoft Learn : réglage SPI_SETMOUSE", "https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-systemparametersinfow"),
    "nvapi": ("NVIDIA : NVAPI, l'outil officiel pour régler le pilote", "https://github.com/NVIDIA/nvapi"),
    "nv_ll": ("NVIDIA : mode faible latence (pilote 436.02)", "https://www.nvidia.com/en-us/geforce/news/gamescom-2019-game-ready-driver/"),
    "nv_3d": ("NVIDIA : référence des paramètres 3D", "https://www.nvidia.com/content/Control-Panel-Help/vLatest/en-us/mergedProjects/nv3D/Manage_3D_Settings_(reference).htm"),
    "rawinput": ("Microsoft Learn : souris haute définition (Raw Input)", "https://learn.microsoft.com/en-us/windows/win32/dxtechart/taking-advantage-of-high-dpi-mouse-movement"),
}

BALANCED = "381b4222-f694-41f0-9685-ff5bb260df2e"
HIGH_PERF = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
ULTIMATE = "e9a42b02-d5df-448d-aa00-03f14749eb61"
OVERLAY_BEST = "ded574b5-45a0-4f42-8737-46345c09c238"
OVERLAY_NONE = "00000000-0000-0000-0000-000000000000"


class Tweak:
    id = ""
    cat = ""
    name = ""
    short = ""          # une phrase sous le nom
    how = ""            # ce qui est modifié, techniquement
    benefit = ""        # FPS, 1 % low, latence, stabilité...
    gains = ()          # étiquettes courtes
    impact = "Faible"   # Faible / Modéré / Élevé / Variable
    proof = "Variable"  # Mesurable / Variable / Théorique
    risk = "Faible"
    restart = False
    admin = False
    slow = False
    downsides = ""
    sources = ()
    min_build = 0
    no_off = "Jauge n'a pas changé ce réglage : il n'y a rien à remettre."

    @property
    def confirm(self):
        return self.risk != "Faible" or self.restart

    def check(self, S):
        if self.min_build and S.build() < self.min_build:
            return "Ta version de Windows ne propose pas ce réglage."
        return None

    def pending(self, S, snap):
        return False

    def note(self, S, snap):
        """Petite précision affichée sous l'interrupteur (ou '')."""
        return ""


class RegTweak(Tweak):
    hive = path = value_name = ""
    kind = "dword"
    on_value = 1
    off_value = 0          # None : désactiver = supprimer la valeur
    default_on = False     # valeur absente = réglage de Windows par défaut

    def read(self, S):
        return S.reg_get(self.hive, self.path, self.value_name)

    def is_on(self, snap):
        if snap is None:
            return self.default_on
        return snap[0] == self.on_value

    def turn_on(self, S):
        S.reg_set(self.hive, self.path, self.value_name, self.on_value, self.kind)

    def put_back(self, S, snap):
        if snap is None:
            S.reg_del(self.hive, self.path, self.value_name)
        else:
            S.reg_set(self.hive, self.path, self.value_name, snap[0], snap[1])

    def turn_off(self, S, snap):
        if self.off_value is None:
            S.reg_del(self.hive, self.path, self.value_name)
        else:
            S.reg_set(self.hive, self.path, self.value_name, self.off_value, self.kind)

    def note(self, S, snap):
        return "Valeur par défaut de Windows" if snap is None else ""


# ======================================================================== Windows
class GameMode(RegTweak):
    id, cat = "game_mode", "windows"
    name = "Mode Jeu"
    short = "Windows donne la priorité au jeu en cours."
    how = ("Écrit AutoGameModeEnabled = 1 dans HKCU\\Software\\Microsoft\\GameBar, comme l'interrupteur "
           "Paramètres > Jeux > Mode Jeu.")
    benefit = ("Pendant une partie, Windows évite d'installer des pilotes par Windows Update, de montrer des "
               "notifications de redémarrage, et réserve plus de processeur au jeu. Le bénéfice porte surtout sur "
               "la régularité (moins de saccades dues à une tâche de fond), pas sur les FPS moyens.")
    gains = ("Stabilité",)
    impact, proof = "Faible", "Variable"
    downsides = ("Activé par défaut sur Windows 10 et 11. Quelques tests indépendants n'ont mesuré aucun gain sur des PC "
                 "puissants, et de rares jeux ont eu des saccades avec : dans ce cas, le couper suffit.")
    sources = (SRC["gamemode"],)
    hive, path, value_name = "HKCU", r"Software\Microsoft\GameBar", "AutoGameModeEnabled"
    default_on = True


class BackgroundRecording(RegTweak):
    id, cat = "game_dvr", "windows"
    name = "Pas d'enregistrement en arrière-plan"
    short = "Coupe « Enregistrer ce qui s'est passé » de la Xbox Game Bar."
    how = ("Écrit HistoricalCaptureEnabled = 0 dans HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\GameDVR "
           "(Paramètres > Jeux > Captures).")
    benefit = ("Quand cette option est active, Windows filme en continu les dernières minutes de jeu. Cet encodage "
               "vidéo permanent utilise la carte graphique et le disque, ce qui peut coûter des FPS. Si l'option était "
               "déjà coupée (c'est le réglage par défaut), il n'y a rien à gagner.")
    gains = ("FPS", "Stabilité")
    impact, proof = "Faible", "Mesurable"
    downsides = "Tu ne peux plus sauvegarder après coup un moment de jeu avec Win + Alt + G."
    sources = (SRC["xbox_dvr"],)
    hive, path, value_name = "HKCU", r"Software\Microsoft\Windows\CurrentVersion\GameDVR", "HistoricalCaptureEnabled"
    on_value, off_value, default_on = 0, 1, True


class PowerMode(Tweak):
    id, cat = "power_mode", "windows"
    name = "Mode d'alimentation : performances optimales"
    short = "Le processeur reste prêt à monter en fréquence."
    how = ("Place le curseur Paramètres > Système > Alimentation > Mode d'alimentation sur « Performances "
           "optimales » (le plan Équilibré est choisi d'abord s'il ne l'était pas). Si le plan « Performances "
           "élevées » ou « Performances ultimes » est déjà actif, rien n'est changé.")
    benefit = ("Le processeur baisse moins sa fréquence et se réveille plus vite. Sur un PC portable ou un PC réglé en "
               "économie d'énergie, ça peut améliorer les 1 % low et la réactivité. Sur un PC fixe déjà en "
               "« Équilibré », l'écart est souvent faible.")
    gains = ("1 % low", "Latence")
    impact, proof = "Variable", "Variable"
    downsides = "Consommation et chaleur un peu plus élevées. Sur batterie, l'autonomie baisse nettement."
    sources = (SRC["power"],)

    def check(self, S):
        if not S.power_overlay_supported():
            return "Ta version de Windows ne propose pas le curseur « Mode d'alimentation »."
        return None

    def read(self, S):
        return S.power_get()

    def is_on(self, snap):
        return snap["scheme"] in (HIGH_PERF, ULTIMATE) or snap.get("overlay") == OVERLAY_BEST

    def turn_on(self, S):
        if S.power_get()["scheme"] != BALANCED:
            S.power_set(scheme=BALANCED)
        S.power_set(overlay=OVERLAY_BEST)

    def put_back(self, S, snap):
        if S.power_get()["scheme"] != snap["scheme"]:
            S.power_set(scheme=snap["scheme"])
        if snap.get("overlay"):
            S.power_set(overlay=snap["overlay"])

    def turn_off(self, S, snap):
        if snap["scheme"] in (HIGH_PERF, ULTIMATE):
            return False
        S.power_set(overlay=OVERLAY_NONE)

    def note(self, S, snap):
        return "Plan haute performance" if snap["scheme"] in (HIGH_PERF, ULTIMATE) else ""

    no_off = ("Un plan « Performances élevées » est actif sur ce PC, et ce n'est pas Jauge qui l'a choisi : "
              "change-le dans Paramètres > Système > Alimentation si tu le souhaites.")


class MousePrecision(Tweak):
    id, cat = "mouse", "windows"
    name = "Souris sans accélération"
    short = "Coupe « Améliorer la précision du pointeur »."
    how = ("Met l'accélération de la souris de Windows à 0 (seuils 0 et 0), comme la case « Améliorer la précision "
           "du pointeur » des propriétés de la souris. Appliqué tout de suite.")
    benefit = ("Avec l'accélération, la distance parcourue par le pointeur dépend de la vitesse du geste. Sans, un même "
               "geste donne toujours le même mouvement : la visée est plus régulière. Aucun effet sur les FPS ni sur la "
               "latence. La plupart des jeux récents lisent la souris directement (Raw Input) et ignorent déjà ce réglage.")
    gains = ("Précision",)
    impact, proof = "Faible", "Mesurable"
    downsides = "Sur le bureau, le pointeur paraît plus lent au début : on peut monter la vitesse du pointeur."
    sources = (SRC["mouse"], SRC["rawinput"])

    def read(self, S):
        return S.mouse_get()

    def is_on(self, snap):
        return snap[2] == 0

    def turn_on(self, S):
        S.mouse_set([0, 0, 0])

    def put_back(self, S, snap):
        S.mouse_set(snap)

    def turn_off(self, S, snap):
        S.mouse_set([6, 10, 1])        # valeurs de Windows par défaut


# ======================================================================== Affichage
class MaxRefresh(Tweak):
    id, cat = "refresh", "display"
    name = "Écran à sa fréquence maximale"
    short = "Règle chaque écran sur le nombre de Hz le plus haut qu'il accepte."
    how = ("Choisit, pour chaque écran et à sa résolution actuelle, la fréquence la plus haute que le pilote propose "
           "(Paramètres > Système > Écran > Écran avancé). Si l'image ne s'affiche pas bien, Jauge revient tout seul "
           "à l'ancienne fréquence au bout de 15 secondes.")
    benefit = ("Un écran 144 Hz réglé sur 60 Hz n'affiche que 60 images par seconde, quel que soit le nombre de FPS. "
               "Passer à la fréquence maximale rend l'image plus fluide et réduit nettement le délai d'affichage. "
               "C'est le réglage le plus rentable quand il était mal réglé, ce qui arrive souvent.")
    gains = ("Fluidité", "Latence")
    impact, proof = "Élevé", "Mesurable"
    downsides = ("Avec un câble ou un port trop ancien, une fréquence proposée peut ne pas passer (écran noir quelques "
                 "secondes, puis retour automatique). Sans effet si l'écran était déjà au maximum.")
    sources = (SRC["refresh"], SRC["bb_gsync"])
    no_off = ("La fréquence n'a pas été changée par Jauge : il n'y a rien à remettre. Tu peux la choisir dans "
              "Paramètres > Système > Écran > Écran avancé.")

    def check(self, S):
        if not S.displays():
            return "Aucun écran détecté."
        return None

    def read(self, S):
        return {s["id"]: [s["hz"], s["max_hz"]] for s in S.displays()}

    def is_on(self, snap):
        return all(hz >= top for hz, top in snap.values())

    def turn_on(self, S):
        for s in S.displays():
            if s["hz"] < s["max_hz"]:
                S.set_refresh(s["id"], s["max_hz"])

    def put_back(self, S, snap):
        now = self.read(S)
        for dev, (hz, _top) in snap.items():
            if dev in now and now[dev][0] != hz:
                S.set_refresh(dev, hz)

    def turn_off(self, S, snap):
        return False

    def note(self, S, snap):
        return " · ".join(f"{hz} Hz sur {top} Hz possibles" for hz, top in snap.values())


class DxTweak(Tweak):
    """Une entrée de la chaîne DirectXUserGlobalSettings (page Paramètres > Écran > Graphiques)."""
    path = r"Software\Microsoft\DirectX\UserGpuPreferences"
    value_name = "DirectXUserGlobalSettings"
    key = ""

    @staticmethod
    def parse(text):
        out = {}
        for part in (text or "").split(";"):
            if "=" in part:
                k, v = part.split("=", 1)
                out[k.strip()] = v.strip()
        return out

    @staticmethod
    def join(d):
        return "".join(f"{k}={v};" for k, v in d.items())

    def _all(self, S):
        v = S.reg_get("HKCU", self.path, self.value_name)
        return self.parse(v[0] if v else "")

    def _write(self, S, value):
        d = self._all(S)
        if value is None:
            d.pop(self.key, None)
        else:
            d[self.key] = value
        if d:
            S.reg_set("HKCU", self.path, self.value_name, self.join(d), "sz")
        else:
            S.reg_del("HKCU", self.path, self.value_name)

    def read(self, S):
        return self._all(S).get(self.key)

    def is_on(self, snap):
        return snap == "1"

    def turn_on(self, S):
        self._write(S, "1")

    def put_back(self, S, snap):
        self._write(S, snap)

    def turn_off(self, S, snap):
        self._write(S, "0")

    def note(self, S, snap):
        return "Non réglé : Windows décide (valeur par défaut)" if snap is None else ""


class WindowedOptimizations(DxTweak):
    id, cat = "windowed", "display"
    key = "SwapEffectUpgradeEnable"
    name = "Optimisations pour les jeux en fenêtre"
    short = "Mode d'affichage moderne pour les jeux DirectX 10 et 11 en fenêtre ou fenêtré sans bordure."
    how = ("Écrit SwapEffectUpgradeEnable=1 dans HKCU\\Software\\Microsoft\\DirectX\\UserGpuPreferences, comme "
           "Paramètres > Système > Écran > Graphiques. Windows fait passer ces jeux du vieux mode de présentation "
           "« blt » au mode « flip ».")
    benefit = ("Microsoft indique une latence d'image nettement plus faible pour les jeux DirectX 10 et 11 en fenêtre ou "
               "sans bordure, et ça permet le VRR (G-SYNC / FreeSync) et l'Auto HDR dans ces modes. Aucun effet en plein "
               "écran exclusif ni pour les jeux DirectX 12 ou Vulkan.")
    gains = ("Latence",)
    impact, proof = "Modéré", "Mesurable"
    downsides = ("Rares soucis avec certains jeux ou logiciels de capture : on peut le couper pour un seul jeu dans "
                 "Paramètres > Écran > Graphiques. Le jeu doit être relancé.")
    sources = (SRC["windowed"], SRC["dx_graphics"])
    min_build = 22000


class WindowsVrr(DxTweak):
    id, cat = "vrr", "display"
    key = "VRROptimizeEnable"
    name = "Fréquence variable pour les jeux DirectX 11"
    short = "Active G-SYNC / FreeSync pour les jeux qui ne le gèrent pas eux-mêmes."
    how = ("Écrit VRROptimizeEnable=1 dans HKCU\\Software\\Microsoft\\DirectX\\UserGpuPreferences (Paramètres > "
           "Écran > Graphiques > Fréquence d'actualisation variable).")
    benefit = ("Avec un écran G-SYNC ou FreeSync, l'écran suit le rythme du jeu : plus de déchirure d'image et moins de "
               "saccades quand les FPS varient, sans la latence du V-Sync classique. Sans écran compatible, ce réglage "
               "ne fait rien.")
    gains = ("Fluidité",)
    impact, proof = "Variable", "Mesurable"
    downsides = ("Il faut aussi activer G-SYNC ou FreeSync dans le pilote et dans le menu de l'écran (voir « Carte "
                 "graphique »). Rare scintillement sur certains écrans.")
    sources = (SRC["dx_vrr"], SRC["dx_graphics"])
    min_build = 18362


class GpuScheduling(RegTweak):
    id, cat = "hags", "display"
    name = "Planification GPU à accélération matérielle"
    short = "La carte graphique gère elle-même sa file de travail."
    how = ("Écrit HwSchMode = 2 dans HKLM\\SYSTEM\\CurrentControlSet\\Control\\GraphicsDrivers, comme Paramètres > "
           "Écran > Graphiques. Prend effet après un redémarrage.")
    benefit = ("Une partie de l'ordonnancement passe du processeur à la carte graphique. Les tests indépendants "
               "mesurent un effet très faible sur les FPS, parfois nul. C'est surtout obligatoire pour la génération "
               "d'images DLSS (NVIDIA RTX 40 et plus récentes).")
    gains = ("Latence",)
    impact, proof = "Faible", "Variable"
    restart, admin = True, True
    downsides = "Quelques jeux ou logiciels de capture ont eu des saccades avec : on peut revenir en arrière."
    sources = (SRC["dx_hags"], SRC["gn_hags"])
    hive, path, value_name = "HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "HwSchMode"
    on_value, off_value = 2, 1
    min_build = 19041

    def check(self, S):
        why = super().check(S)
        if why:
            return why
        caps = S.hags_caps()
        if caps is None:
            return "Impossible de savoir si ta carte graphique gère ce réglage (pilote trop ancien ?)."
        if not caps["supported"]:
            return "Ta carte graphique ou son pilote ne gère pas ce réglage."
        return None

    def read(self, S):
        caps = S.hags_caps() or {}
        return {"reg": S.reg_get(self.hive, self.path, self.value_name), "default": caps.get("default", False)}

    def is_on(self, snap):
        if snap["reg"] is None:
            return snap["default"]
        return snap["reg"][0] == self.on_value

    def put_back(self, S, snap):
        super().put_back(S, snap["reg"])

    def pending(self, S, snap):
        caps = S.hags_caps()
        return bool(caps) and caps["enabled"] != self.is_on(snap)

    def note(self, S, snap):
        return "Valeur par défaut de Windows" if snap["reg"] is None else ""


# ======================================================================== Sécurité contre performances
class MemoryIntegrity(RegTweak):
    id, cat = "hvci", "security"
    name = "Couper l'intégrité de la mémoire"
    short = "Protection de Windows contre les pilotes malveillants, qui coûte des performances."
    how = ("Écrit Enabled = 0 dans HKLM\\SYSTEM\\CurrentControlSet\\Control\\DeviceGuard\\Scenarios\\"
           "HypervisorEnforcedCodeIntegrity (Sécurité Windows > Sécurité de l'appareil > Isolation du noyau). "
           "Prend effet après un redémarrage.")
    benefit = ("Microsoft le cite lui-même comme une option pour gagner en performances en jeu. Les tests de presse sur "
               "Windows 11 ont mesuré des écarts de l'ordre de 5 à 10 % dans certains jeux, beaucoup moins dans "
               "d'autres. Le gain dépend du processeur et du jeu.")
    gains = ("FPS", "1 % low")
    impact, proof = "Modéré", "Variable"
    risk = "Modéré"
    restart, admin = True, True
    downsides = ("Windows est moins protégé contre un pilote malveillant ou vulnérable. Microsoft conseille de la "
                 "réactiver quand on ne joue pas. Certains anti-triche peuvent exiger qu'elle soit active.")
    sources = (SRC["ms_gaming"], SRC["learn_hvci"], SRC["th_vbs"])
    hive = "HKLM"
    path = r"SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity"
    value_name = "Enabled"
    on_value, off_value, default_on = 0, 1, True

    def check(self, S):
        if S.reg_get("HKLM", self.path, "Locked") and S.reg_get("HKLM", self.path, "Locked")[0] == 1:
            return "Verrouillée par le firmware (UEFI) : impossible de la changer depuis Windows."
        if S.reg_get("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\DeviceGuard", "HypervisorEnforcedCodeIntegrity"):
            return "Imposée par une stratégie (PC géré) : à changer par l'administrateur."
        return None

    def pending(self, S, snap):
        running = S.hvci_running()
        return running is not None and running == self.is_on(snap)

    def note(self, S, snap):
        return ""


class VirtualMachinePlatform(Tweak):
    id, cat = "vmp", "security"
    name = "Couper la plateforme de machine virtuelle"
    short = "Fonctionnalité de Windows utilisée par WSL 2 et le sous-système Android."
    how = ("Désactive la fonctionnalité Windows « VirtualMachinePlatform » (DISM, comme « Activer ou désactiver des "
           "fonctionnalités Windows »). Prend effet après un redémarrage. Peut prendre une minute.")
    benefit = ("Microsoft la cite avec l'intégrité de la mémoire parmi les options qui peuvent améliorer les "
               "performances en jeu, car elle maintient la couche de virtualisation de Windows active. Le gain dépend "
               "du PC et n'est pas chiffré par Microsoft.")
    gains = ("FPS",)
    impact, proof = "Variable", "Variable"
    risk = "Modéré"
    restart, admin, slow = True, True, True
    downsides = ("WSL 2, le sous-système Android et certains émulateurs (en mode Hyper-V) ne marchent plus tant "
                 "qu'elle est coupée.")
    sources = (SRC["ms_gaming"], SRC["th_vbs"])
    feature = "VirtualMachinePlatform"

    def check(self, S):
        if not S.is_admin():                       # DISM ne répond pas sans droits administrateur
            return "Il faut lancer Jauge en administrateur pour lire ce réglage."
        if S.feature_state(self.feature) is None:
            return "Cette fonctionnalité n'existe pas sur ce PC."
        return None

    def read(self, S):
        return S.feature_state(self.feature)

    def is_on(self, snap):
        return snap in ("Disabled", "Disable Pending")

    def turn_on(self, S):
        S.feature_set(self.feature, False)

    def put_back(self, S, snap):
        if snap in ("Enabled", "Enable Pending"):
            S.feature_set(self.feature, True)

    def turn_off(self, S, snap):
        S.feature_set(self.feature, True)

    def pending(self, S, snap):
        return bool(snap) and snap.endswith("Pending")


# ======================================================================== Pilote NVIDIA (NVAPI)
class NvTweak(Tweak):
    """Un réglage du profil global du pilote NVIDIA (« Gérer les paramètres 3D > Paramètres globaux »)."""
    cat = "nvidia"
    admin = True
    setting_id = 0
    on_value = 0
    default = 0            # valeur du pilote quand le réglage n'est pas défini

    def check(self, S):
        if not S.nv_available():
            return "Pas de carte NVIDIA, ou son pilote ne répond pas."
        return None

    def read(self, S):
        return S.nv_get(self.setting_id)

    def value(self, snap):
        return snap["value"] if snap else self.default

    def target(self, S):
        return self.on_value

    def is_on(self, snap):
        return self.value(snap) == self.on_value

    def turn_on(self, S):
        S.nv_set(self.setting_id, self.target(S))

    def put_back(self, S, snap):
        if snap is None or not snap["own"]:
            S.nv_delete(self.setting_id)
        else:
            S.nv_set(self.setting_id, snap["value"])

    def turn_off(self, S, snap):
        S.nv_delete(self.setting_id)       # valeur par défaut du pilote

    def note(self, S, snap):
        return "" if snap and snap["own"] else "Valeur par défaut du pilote"


class NvLowLatency(NvTweak):
    id = "nv_low_latency"
    name = "Mode faible latence"
    short = "Le processeur prépare une seule image d'avance (réglage « Activé » de NVIDIA)."
    how = ("Règle « Nombre maximal d'images pré-rendues » sur 1 dans le profil global du pilote NVIDIA, par l'outil "
           "officiel NVAPI. C'est ce que fait « Mode faible latence : Activé » dans le panneau NVIDIA.")
    benefit = ("Moins d'images en file d'attente, donc moins de délai entre ton clic et l'écran. NVIDIA indique que ça "
               "aide surtout quand la carte graphique est à fond, autour de 60 à 100 FPS. Effet seulement dans les jeux "
               "DirectX 9 et 11 ; les jeux avec Reflex font mieux et passent par-dessus.")
    gains = ("Latence",)
    impact, proof = "Variable", "Mesurable"
    downsides = ("Peut baisser un peu les FPS quand c'est le processeur qui limite. NVAPI ne documente pas le mode "
                 "« Ultra » : Jauge ne sait pas le distinguer de « Activé ». Si le réglage a été fait dans le panneau "
                 "NVIDIA, Jauge ne le coupe pas, pour ne pas perdre un éventuel « Ultra ».")
    sources = (SRC["nv_ll"], SRC["nvapi"])
    setting_id, on_value, default = 0x007BA09E, 1, 0
    no_off = ("Ce réglage a été fait dans le panneau NVIDIA (« Activé » ou « Ultra », Jauge ne peut pas savoir "
              "lequel) : change-le là-bas pour ne pas perdre un éventuel « Ultra ».")

    def turn_off(self, S, snap):
        return False          # seulement remettre la valeur d'avant quand c'est Jauge qui l'a posé

    def note(self, S, snap):
        if snap and snap["own"] and snap["value"] == 1:
            return "Activé ou Ultra"
        return super().note(S, snap)


class NvFrameCap(NvTweak):
    id = "nv_fps_cap"
    name = "Limite de FPS sous la fréquence de l'écran"
    short = "Plafonne les FPS 3 images sous les Hz de l'écran principal (ex. 141 pour 144 Hz)."
    how = ("Règle « Fréquence d'images maximale » du profil global du pilote NVIDIA (NVAPI) sur la fréquence de l'écran "
           "principal moins 3.")
    benefit = ("Avec G-SYNC ou FreeSync, les tests de Blur Busters montrent qu'une limite juste sous la fréquence de "
               "l'écran garde la synchronisation variable active et évite le surcroît de latence du V-Sync. La carte "
               "graphique n'est plus à 100 %, ce qui rend aussi les temps d'image plus réguliers.")
    gains = ("Latence", "Stabilité")
    impact, proof = "Variable", "Mesurable"
    downsides = ("Tu ne dépasseras plus cette limite : sans écran G-SYNC / FreeSync, des FPS plus hauts que la fréquence "
                 "peuvent encore réduire un peu la latence en jeu compétitif. Un jeu avec Reflex pose sa propre limite.")
    sources = (SRC["bb_gsync"], SRC["nv_3d"], SRC["nvapi"])
    setting_id, default = 0x10835002, 0

    def target(self, S):
        screens = S.displays()
        main = next((x for x in screens if x["primary"]), screens[0] if screens else None)
        hz = main["max_hz"] if main else 60
        return max(30, hz - 3)

    def is_on(self, snap):
        return self.value(snap) != 0

    def note(self, S, snap):
        v = self.value(snap)
        return f"Limite actuelle : {v} FPS" if v else "Aucune limite"


class NvVsync(NvTweak):
    id = "nv_vsync"
    name = "V-Sync du pilote (avec G-SYNC)"
    short = "Synchronisation verticale forcée par le pilote, à utiliser seulement avec G-SYNC."
    how = "Règle « Synchronisation verticale » sur « Activé » dans le profil global du pilote NVIDIA (NVAPI)."
    benefit = ("Avec G-SYNC et une limite de FPS juste sous la fréquence, Blur Busters mesure que le V-Sync du pilote "
               "supprime la déchirure d'image qui reste en haut de la plage, presque sans latence en plus. Penser à "
               "couper le V-Sync dans le jeu.")
    gains = ("Fluidité",)
    impact, proof = "Variable", "Mesurable"
    downsides = ("Sans écran G-SYNC ou « compatible G-SYNC », ce réglage AJOUTE de la latence : ne l'active pas dans ce "
                 "cas.")
    sources = (SRC["bb_gsync"], SRC["nvapi"])
    risk = "Modéré"
    setting_id, on_value, default = 0x00A879CF, 0x47814940, 0x60925292
    VRR_MODE = 0x1194F158          # « Enable G-SYNC globally » : 0 = coupé

    def check(self, S):
        why = super().check(S)
        if why:
            return why
        vrr = S.nv_get(self.VRR_MODE)
        if vrr and vrr["value"] == 0 and not self.is_on(self.read(S)):
            return "G-SYNC est coupé dans le pilote : ici, le V-Sync du pilote ajouterait de la latence."
        return None


class NvPower(NvTweak):
    id = "nv_power"
    name = "Carte NVIDIA en performances maximales"
    short = "La carte graphique garde ses fréquences hautes au lieu d'économiser."
    how = ("Règle « Mode de gestion de l'alimentation » sur « Privilégier les performances maximales » dans le profil "
           "global du pilote NVIDIA (NVAPI).")
    benefit = ("Dans les jeux légers (jeux compétitifs très rapides), la carte peut baisser ses fréquences et créer des "
               "variations de temps d'image. En performances maximales, elle reste prête. Dans un jeu exigeant, la carte "
               "est déjà à fond : aucun effet.")
    gains = ("Stabilité",)
    impact, proof = "Faible", "Variable"
    downsides = ("Consommation et chaleur plus élevées, même sur le bureau, car le réglage est global. Le régler pour un "
                 "seul jeu dans le panneau NVIDIA est plus économe.")
    sources = (SRC["nv_3d"], SRC["nvapi"])
    setting_id, on_value, default = 0x1057EB71, 1, 5


ALL = [MaxRefresh(), WindowedOptimizations(), WindowsVrr(), GpuScheduling(),
       GameMode(), PowerMode(), BackgroundRecording(), MousePrecision(),
       NvLowLatency(), NvFrameCap(), NvVsync(), NvPower(),
       MemoryIntegrity(), VirtualMachinePlatform()]
BY_ID = {t.id: t for t in ALL}

CATEGORIES = [
    ("display", "Affichage", "Ce qui se passe entre le jeu et l'écran : fréquence, VRR, latence d'image."),
    ("windows", "Windows", "Réglages de Windows qui jouent sur la régularité et la réactivité."),
    ("nvidia", "Carte NVIDIA",
     "Réglages du pilote NVIDIA, pour tous les jeux, par l'outil officiel de NVIDIA (NVAPI). Un réglage fait pour un "
     "seul jeu dans le panneau NVIDIA garde la priorité."),
    ("security", "Sécurité contre performances",
     "Protections de Windows qui coûtent des performances. À couper en connaissance de cause."),
]
