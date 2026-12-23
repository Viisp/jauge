"""Contrôleur : point unique pour lire et changer les réglages, toutes les pages passent par lui."""
from PySide6.QtCore import QObject, QTimer, Signal

from ..core.tweaks import ALL
from .dialogs import Ask, ask, tell
from .parts import META, NowAfter, Runner, values

ADVISED = ("display", "windows")            # le reste touche à la sécurité ou dépend de l'écran : jamais poussé


class Controller(QObject):
    status = Signal(str, dict)          # id, état (ou {"busy": True})
    all_read = Signal()
    hardware = Signal(dict)             # {"info", "screens", "ram", "bar"} au fur et à mesure
    measured = Signal()                 # une mesure de FPS vient de finir

    def __init__(self, engine, S):
        super().__init__()
        self.engine, self.S = engine, S
        self.runner = Runner()
        self.statuses = {}
        self.hw = {}
        self.jobs = 0
        self.window = None
        self.notice = None

    @property
    def hz(self):
        screens = self.hw.get("screens") or []
        main = next((x for x in screens if x["primary"]), screens[0] if screens else None)
        return main["max_hz"] if main else 0

    def busy(self):
        return self.jobs > 0

    def run(self, fn, done):
        self.jobs += 1

        def finish(res):
            self.jobs -= 1
            done(res)
        self.runner.run(fn, finish)

    # ---------- lecture ----------
    def refresh_all(self):
        def got(res):
            if isinstance(res, Exception):
                return
            for tid, st in res.items():
                self.statuses[tid] = st
                self.status.emit(tid, st)
            self.all_read.emit()
        self.run(lambda: {t.id: self.engine.status(t) for t in ALL}, got)

    def refresh_one(self, t):
        def got(st):
            if isinstance(st, Exception):
                return
            self.statuses[t.id] = st
            self.status.emit(t.id, st)
            self.all_read.emit()
        self.run(lambda: self.engine.status(t), got)

    def read_screens(self):
        def got(res):
            if not isinstance(res, Exception):
                self.hw["screens"] = res
                self.hardware.emit(self.hw)
        self.run(self.S.displays, got)

    def read_hardware(self):
        from ..core import hardware

        def keep(key):
            def got(res):
                if not isinstance(res, Exception):
                    self.hw[key] = res
                    self.hardware.emit(self.hw)
            return got
        self.read_screens()
        self.run(self.S.sysinfo, keep("info"))
        self.run(lambda: hardware.check_ram(self.S), keep("ram"))
        self.run(lambda: hardware.check_rebar(self.S), keep("bar"))

    def advised(self):
        """(réglages conseillés possibles ici, ceux déjà en place)."""
        usable = [t for t in ALL if t.cat in ADVISED and self.statuses.get(t.id, {}).get("ok")]
        return usable, [t for t in usable if self.statuses[t.id].get("on")]

    def changed_count(self):
        tweaks, starts = self.engine.changed()
        return len(tweaks) + len(starts)

    def say(self, text, ok=True):
        if ok:
            self.notice.show_text(text, True)
        else:
            tell(self.window, "Ça n'a pas marché", text, warn=True)

    # ---------- interrupteur ----------
    def request(self, t, want):
        if self.statuses.get(t.id, {}).get("busy"):
            return
        if want and t.confirm and not self._confirm(t):
            self.status.emit(t.id, self.statuses.get(t.id, {}))
            return
        self.statuses[t.id] = {**self.statuses.get(t.id, {}), "busy": True}
        self.status.emit(t.id, {"busy": True})

        def done(res):
            ok, msg = res if not isinstance(res, Exception) else (False, f"Erreur inattendue : {res}")
            self.say(msg, ok)
            self.refresh_one(t)
            if t.id == "refresh":
                self.read_screens()
                if ok and want:
                    QTimer.singleShot(300, lambda: self._keep_refresh(t))
        self.run(lambda: self.engine.set(t, want), done)

    def _confirm(self, t):
        now, after = values(t, self.statuses.get(t.id, {}), self.hz)
        text = f"Risque : {t.risk.lower()}. {t.downsides}"
        if t.restart:
            text += "\n\nCe réglage prend effet après un redémarrage du PC."
        text += "\n\nTu peux revenir en arrière ici à tout moment."
        name = META.get(t.id, ("", t.name))[1]
        choice = ask(self.window, f"{name} ?", text, (
            ("no", "Annuler", "secondary"), ("go", "Activer", "secondary"),
            ("safe", "Point de restauration et activer", "primary")),
            body=NowAfter(now, after), warn=t.risk != "Faible", width=520)
        if choice == "safe":
            ok, msg = self.S.restore_point("Jauge : avant " + t.name)
            if not ok:
                return ask(self.window, "Pas de point de restauration", msg + "\n\nActiver quand même ?", (
                    ("no", "Annuler", "secondary"), ("go", "Activer quand même", "primary")), warn=True) == "go"
            self.notice.show_text(msg)
            return True
        return choice == "go"

    def _keep_refresh(self, t):
        """Comme Windows : si l'image ne revient pas, l'ancienne fréquence est remise après 15 secondes."""
        box = Ask(self.window, "L'image s'affiche bien ?", " ", (
            ("back", "Revenir", "secondary"), ("keep", "Garder", "primary")))
        left = [15]

        def tick():
            box.text.setText(f"Sans réponse, l'ancienne fréquence revient dans {left[0]} s.")
            left[0] -= 1
            if left[0] < 0:
                box.reject()
        timer = QTimer(box)
        timer.timeout.connect(tick)
        tick()
        timer.start(1000)
        choice = box.run()
        timer.stop()
        if choice != "keep":
            self.request(t, False)

    # ---------- actions globales ----------
    def make_restore_point(self, button=None):
        if button:
            button.setEnabled(False)
        self.notice.show_text("Création du point de restauration… (jusqu'à une minute)", True, 60000)

        def done(res):
            if button:
                button.setEnabled(True)
            ok, msg = res if not isinstance(res, Exception) else (False, str(res))
            self.notice.hide()
            self.say(msg, ok)
        self.run(lambda: self.S.restore_point("Jauge"), done)

    def restore_all(self):
        tweaks, starts = self.engine.changed()
        if not tweaks and not starts:
            self.say("Jauge n'a rien changé sur ce PC : il n'y a rien à remettre.")
            return
        names = [t.name for t in tweaks]
        if starts:
            names.append("1 programme au démarrage" if len(starts) == 1 else f"{len(starts)} programmes au démarrage")
        if ask(self.window, "Tout remettre comme avant ?",
               "Ces réglages reprennent leur valeur d'avant Jauge :\n\n• " + "\n• ".join(names),
               (("no", "Annuler", "secondary"), ("go", "Tout remettre", "primary"))) != "go":
            return
        for t in tweaks:
            self.status.emit(t.id, {"busy": True})

        def done(res):
            if isinstance(res, Exception):
                self.say(f"Erreur inattendue : {res}", False)
            else:
                bad = [m for ok, m in res if not ok]
                if bad:
                    self.say("Certains réglages n'ont pas pu être remis :\n\n" + "\n".join(bad), False)
                else:
                    restart = any(t.restart for t in tweaks)
                    self.say("Tout est revenu comme avant." + (" Redémarre le PC pour finir." if restart else ""))
            self.refresh_all()
            self.read_screens()
        self.run(self.engine.restore_all, done)
