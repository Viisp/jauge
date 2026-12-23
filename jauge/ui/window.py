"""Fenêtre de Jauge : menu à gauche, tableau de bord, optimisations, carte graphique, démarrage, réseau, réglages."""
import os
import sys
import time

from PySide6.QtCore import QObject, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
                               QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

from ..config import ASSETS, DATA_DIR
from ..core import fps, guides, hardware, network
from ..core.tweaks import ALL, CATEGORIES
from ..version import VERSION
from . import icons
from .parts import (ItemCard, Notice, Runner, StateToggle, TweakCard, chip, chips_for, link_html, section_title)
from .theme import C
from .widgets import Card, Row, Segmented, Select, Toggle, button, label

IMPACT_ORDER = {"Élevé": 0, "Modéré": 1, "Variable": 2, "Faible": 3}


def scroll(content):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    area.setWidget(content)
    return area


def page_box():
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(36, 32, 36, 36)
    lay.setSpacing(12)
    return w, lay


def sub_title(title, desc=""):
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 18, 0, 2)
    lay.setSpacing(3)
    t = label(title, "h2")
    t.setStyleSheet("font-size: 16px;")
    lay.addWidget(t)
    if desc:
        lay.addWidget(label(desc, "muted", wrap=True))
    return w


# ============================================================ contrôleur
class Controller(QObject):
    """Point unique pour lire et changer les réglages : toutes les pages passent par lui."""
    status = Signal(str, dict)          # id, état (ou {"busy": True})
    all_read = Signal()

    def __init__(self, engine, S):
        super().__init__()
        self.engine, self.S = engine, S
        self.runner = Runner()
        self.statuses = {}
        self.jobs = 0
        self.window = None
        self.notice = None

    def busy(self):
        return self.jobs > 0

    def run(self, fn, done):
        self.jobs += 1

        def finish(res):
            self.jobs -= 1
            done(res)
        self.runner.run(fn, finish)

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

    def say(self, text, ok=True):
        if ok:
            self.notice.show_text(text, True)
        else:
            QMessageBox.warning(self.window, "Jauge", text)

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
            if ok and want and t.id == "refresh":
                QTimer.singleShot(300, lambda: self._keep_refresh(t))
        self.run(lambda: self.engine.set(t, want), done)

    def _confirm(self, t):
        box = QMessageBox(self.window)
        box.setWindowTitle(t.name)
        box.setIcon(QMessageBox.Warning if t.risk != "Faible" else QMessageBox.Question)
        text = f"Risque : {t.risk.lower()}.\n\n{t.downsides}"
        if t.restart:
            text += "\n\nCe réglage prend effet après un redémarrage du PC."
        box.setText(text)
        box.setInformativeText("Tu pourras le désactiver ici à tout moment pour revenir comme avant.")
        go = box.addButton("Activer", QMessageBox.AcceptRole)
        safe = box.addButton("Point de restauration, puis activer", QMessageBox.AcceptRole)
        box.addButton("Annuler", QMessageBox.RejectRole)
        box.setDefaultButton(safe)
        box.exec()
        clicked = box.clickedButton()
        if clicked is safe:
            ok, msg = self.S.restore_point("Jauge : avant " + t.name)
            if not ok:
                again = QMessageBox.question(self.window, "Jauge", msg + "\n\nContinuer quand même ?")
                return again == QMessageBox.Yes
            self.notice.show_text(msg)
            return True
        return clicked is go

    def _keep_refresh(self, t):
        """Comme Windows : si l'image ne revient pas, l'ancienne fréquence est remise après 15 secondes."""
        box = QMessageBox(self.window)
        box.setWindowTitle("Jauge")
        box.setIcon(QMessageBox.Question)
        keep = box.addButton("Garder", QMessageBox.AcceptRole)
        box.addButton("Revenir", QMessageBox.RejectRole)
        left = [15]

        def tick():
            box.setText(f"L'image s'affiche correctement ?\n\nRetour à l'ancienne fréquence dans {left[0]} s.")
            left[0] -= 1
            if left[0] < 0:
                box.reject()
        timer = QTimer(box)
        timer.timeout.connect(tick)
        tick()
        timer.start(1000)
        box.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        box.exec()
        timer.stop()
        if box.clickedButton() is not keep:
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
        names = [t.name for t in tweaks] + ([f"{len(starts)} programme(s) au démarrage"] if starts else [])
        if QMessageBox.question(self.window, "Tout remettre comme avant",
                                "Jauge va remettre ces réglages comme ils étaient avant lui :\n\n• "
                                + "\n• ".join(names)) != QMessageBox.Yes:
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
        self.run(self.engine.restore_all, done)


# ============================================================ pages
class DashboardPage(QWidget):
    go_optim = Signal()

    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        inner, lay = page_box()
        lay.addWidget(section_title("Tableau de bord", "Ce que Jauge voit sur ton PC, et ce qui peut être amélioré."))

        if not ctl.S.is_admin():
            warn = QFrame()
            warn.setObjectName("card")
            wl = QHBoxLayout(warn)
            wl.setContentsMargins(16, 12, 12, 12)
            ic = QLabel()
            ic.setPixmap(icons.pixmap("alert", C.accent, 16))
            wl.addWidget(ic)
            wl.addWidget(label("Jauge ne tourne pas en administrateur : les réglages marqués « Admin » sont bloqués.",
                               "muted", wrap=True), 1)
            again = button("Relancer en administrateur", "secondary")
            again.clicked.connect(relaunch_as_admin)
            wl.addWidget(again)
            lay.addWidget(warn)

        grid = QGridLayout()
        grid.setSpacing(10)
        self.stats = {}
        for i, (key, title) in enumerate([("gpu", "Carte graphique"), ("cpu", "Processeur"), ("screen", "Écran"),
                                          ("os", "Windows"), ("ram", "Mémoire"), ("active", "Optimisations actives")]):
            card = QFrame()
            card.setObjectName("card")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(16, 12, 16, 12)
            cl.setSpacing(4)
            cl.addWidget(label(title, "faint"))
            val = label("…", "h2", wrap=True)
            sub = label("", "faint", wrap=True)
            cl.addWidget(val)
            cl.addWidget(sub)
            self.stats[key] = (val, sub)
            grid.addWidget(card, i // 3, i % 3)
        for c in range(3):
            grid.setColumnStretch(c, 1)
        lay.addLayout(grid)

        lay.addWidget(sub_title("À regarder en premier",
                                "Les optimisations utiles qui ne sont pas encore en place, les plus efficaces d'abord. "
                                "Celles qui touchent à la sécurité ou qui dépendent de ton écran (carte NVIDIA) ne "
                                "sont jamais proposées ici."))
        self.todo = Card()
        lay.addWidget(self.todo)

        lay.addWidget(sub_title("Matériel", "Deux points qui se règlent dans le BIOS. Jauge vérifie seulement, il ne "
                                            "change rien."))
        self.hw = Card()
        self.hw.add_row(Row("Vérification…"))
        lay.addWidget(self.hw)

        lay.addWidget(sub_title("Filet de sécurité",
                                "Chaque réglage changé par Jauge garde sa valeur d'avant. Tu peux tout remettre d'un clic."))
        row = QHBoxLayout()
        self.rp = button("Créer un point de restauration", "secondary", "history")
        self.rp.clicked.connect(lambda: ctl.make_restore_point(self.rp))
        undo = button("Tout remettre comme avant", "secondary", "undo")
        undo.clicked.connect(ctl.restore_all)
        row.addWidget(self.rp)
        row.addWidget(undo)
        row.addStretch()
        lay.addLayout(row)
        lay.addStretch()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll(inner))
        ctl.all_read.connect(self.update_todo)

    def load(self):
        def done(res):
            if isinstance(res, Exception):
                return
            info, screens = res
            gpus = info.get("gpus") or []
            if isinstance(gpus, dict):
                gpus = [gpus]
            main = next((g for g in gpus if any(k in g.get("name", "").lower() for k in ("nvidia", "amd", "radeon",
                                                                                         "arc"))), gpus[0] if gpus else {})
            self._set("gpu", main.get("name", "Inconnue"),
                      f"Pilote {main.get('driver', '?')} du {main.get('date', '?')}" if main else "")
            self._set("cpu", (info.get("cpu") or "Inconnu").strip(), "")
            self._set("os", (info.get("os") or "Windows").replace("Microsoft ", ""), f"Build {info.get('build', '?')}")
            ram = info.get("ram")
            self._set("ram", f"{round(int(ram) / 1048576)} Go" if ram else "?", "")
            if screens:
                s = next((x for x in screens if x["primary"]), screens[0])
                low = s["hz"] < s["max_hz"]
                self._set("screen", f"{s['hz']} Hz", f"{s['width']} × {s['height']} · jusqu'à {s['max_hz']} Hz"
                          + (" : pas au maximum" if low else ""), low)
            else:
                self._set("screen", "?", "")
        self.ctl.run(lambda: (self.ctl.S.sysinfo(), self.ctl.S.displays()), done)
        self.ctl.run(lambda: (hardware.check_ram(self.ctl.S), hardware.check_rebar(self.ctl.S)), self._hardware)

    def _hardware(self, res):
        while self.hw.box.count():
            w = self.hw.box.takeAt(0).widget()
            if w:
                w.deleteLater()
        if isinstance(res, Exception):
            self.hw.add_row(Row(f"Vérification impossible : {res}"))
            return
        for (title, sources), r in zip(((("Vitesse de la mémoire vive (XMP / EXPO)"), hardware.SOURCES_RAM),
                                        (("Resizable BAR"), hardware.SOURCES_BAR)), res):
            w = QWidget()
            wl = QVBoxLayout(w)
            wl.setContentsMargins(18, 12, 18, 12)
            wl.setSpacing(4)
            top = QHBoxLayout()
            top.addWidget(label(title, "h2"), 1)
            val = label(r["value"], "mono")
            val.setStyleSheet(f"color: {C.accent if r['state'] == 'warn' else C.t2};")
            top.addWidget(val)
            wl.addLayout(top)
            wl.addWidget(label(r["text"], "muted", wrap=True))
            links = QLabel(link_html(sources))
            links.setOpenExternalLinks(True)
            links.setStyleSheet("font-size: 12px;")
            wl.addWidget(links)
            self.hw.add_row(w)

    def _set(self, key, value, sub, warn=False):
        val, s = self.stats[key]
        val.setText(value)
        s.setText(sub)
        s.setStyleSheet(f"color: {C.accent if warn else C.t3}; font-size: 12px;")

    def update_todo(self):
        st = self.ctl.statuses
        usable = [t for t in ALL if st.get(t.id, {}).get("ok")]
        on = [t for t in usable if st[t.id].get("on")]
        self._set("active", f"{len(on)} sur {len(usable)}", "réglages disponibles sur ce PC")
        while self.todo.box.count():
            w = self.todo.box.takeAt(0).widget()
            if w:
                w.deleteLater()
        todo = sorted((t for t in usable if not st[t.id].get("on") and t.cat not in ("security", "nvidia")),
                      key=lambda t: IMPACT_ORDER[t.impact])
        if not todo:
            self.todo.add_row(Row("Tout ce que Jauge recommande est déjà en place."))
            return
        for t in todo[:5]:
            w = QWidget()
            hl = QHBoxLayout(w)
            hl.setContentsMargins(18, 8, 12, 8)
            hl.setSpacing(10)
            texts = QVBoxLayout()
            texts.setSpacing(2)
            texts.addWidget(label(t.name, "h2"))
            texts.addWidget(label(t.short, "faint", wrap=True))
            hl.addLayout(texts, 1)
            hl.addWidget(chip(f"Impact : {t.impact.lower()}", "strong" if t.impact == "Élevé" else "plain"))
            b = button("Activer", "secondary")
            b.clicked.connect(lambda _=False, tw=t: self.ctl.request(tw, True))
            hl.addWidget(b)
            self.todo.add_row(w)


class OptimPage(QWidget):
    def __init__(self, ctl):
        super().__init__()
        self.cards = {}
        inner, lay = page_box()
        lay.addWidget(section_title(
            "Optimisations",
            "Chaque interrupteur montre l'état relu dans Windows à l'instant. Activer : Jauge applique, puis vérifie. "
            "Désactiver : Jauge remet la valeur d'avant. Ouvre « Fiche » pour tout savoir, avec les sources."))
        for cat, title, desc in CATEGORIES:
            lay.addWidget(sub_title(title, desc))
            for t in [x for x in ALL if x.cat == cat]:
                card = TweakCard(t)
                card.toggle.wanted.connect(lambda want, tw=t: ctl.request(tw, want))
                self.cards[t.id] = card
                lay.addWidget(card)
        lay.addStretch()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll(inner))
        ctl.status.connect(self.on_status)

    def on_status(self, tid, st):
        card = self.cards.get(tid)
        if not card:
            return
        if st.get("busy"):
            card.show_status(st, busy=True)
        elif "ok" in st:
            card.show_status(st)


class GpuPage(QWidget):
    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        inner, self.lay = page_box()
        self.lay.addWidget(section_title(
            "Carte graphique",
            "Les réglages du pilote NVIDIA (faible latence, limite de FPS, V-Sync, alimentation) se règlent dans la "
            "page Optimisations, par l'outil officiel de NVIDIA. Restent ici ce qui se fait dans le jeu ou sur "
            "l'écran, et le pilote AMD : AMD a aussi un outil officiel (ADLX), pas encore branché dans Jauge. Jauge "
            "t'explique quoi faire et ouvre le bon panneau, sans faire semblant de l'avoir fait."))
        self.found = label("Recherche de la carte graphique…", "muted")
        self.lay.addWidget(self.found)
        self.apps_row = QHBoxLayout()
        self.lay.addLayout(self.apps_row)
        self.body = QVBoxLayout()
        self.body.setSpacing(12)
        self.lay.addLayout(self.body)
        self.lay.addStretch()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll(inner))
        self.loaded = False

    def load(self):
        if self.loaded:
            return
        self.loaded = True

        def done(info):
            gpus = [] if isinstance(info, Exception) else (info.get("gpus") or [])
            if isinstance(gpus, dict):
                gpus = [gpus]
            names = " ".join(g.get("name", "") for g in gpus).lower()
            vendors = [v for v, keys in (("nvidia", ("nvidia", "geforce", "rtx", "gtx")),
                                         ("amd", ("amd", "radeon")), ("intel", ("intel",))) if any(k in names for k in keys)]
            self.found.setText("Détectée : " + (" · ".join(f"{g.get('name')} (pilote {g.get('driver', '?')})"
                                                          for g in gpus) or "aucune carte reconnue"))
            for v in vendors:
                for text, targets in guides.GPU_APPS.get(v, []):
                    target = next((os.path.expandvars(x) for x in targets
                                   if x.startswith("shell:") or os.path.exists(os.path.expandvars(x))), None)
                    if target:
                        b = button(text, "secondary", "external")
                        b.clicked.connect(lambda _=False, tg=target: self._open(tg))
                        self.apps_row.addWidget(b)
            self.apps_row.addStretch()
            for v in vendors + ["all"]:
                items = guides.GPU_GUIDES.get(v, [])
                if not items:
                    continue
                self.body.addWidget(sub_title({"nvidia": "NVIDIA", "amd": "AMD", "intel": "Intel",
                                               "all": "Pour toutes les cartes"}[v]))
                for g in items:
                    rows = [("Où", g["where"]), ("Quoi régler", g["what"]), ("Avantage", g["benefit"]),
                            ("Impact estimé", f"{g['impact']} · gain {g['proof'].lower()}"), ("Risque", g["risk"]),
                            ("Inconvénients", g["downsides"]), ("Sources", link_html(g["sources"]))]
                    tag = chip("À régler toi-même")
                    self.body.addWidget(ItemCard(g["name"], g["what"], chips_for(g), rows, tag))
        self.ctl.run(self.ctl.S.sysinfo, done)

    def _open(self, target):
        try:
            self.ctl.S.open_target(target)
        except Exception as e:
            self.ctl.say(f"Impossible d'ouvrir : {e}", False)


class MeasurePage(QWidget):
    """Mesure des FPS d'un jeu, avant et après un réglage."""

    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        self.history = fps.History(DATA_DIR / "mesures.json")
        self.exe = fps.presentmon_path(ASSETS.parent)
        inner, lay = page_box()
        lay.addWidget(section_title(
            "Mesure",
            "Pour savoir si un réglage fait vraiment gagner quelque chose. Mesure ton jeu, change un réglage, puis "
            "mesure encore au même endroit du jeu. Jauge compare les deux. L'outil de mesure est PresentMon (Intel) : "
            "il lit l'affichage de Windows, sans toucher au jeu, donc sans souci d'anti-triche."))

        form = Card()
        self.games = Select([])
        self.games.setFixedWidth(340)
        again = button("Actualiser", "secondary", "undo")
        again.clicked.connect(self.load)
        pick = QWidget()
        pl = QHBoxLayout(pick)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.setSpacing(8)
        pl.addWidget(self.games)
        pl.addWidget(again)
        form.add_row(Row("Jeu", "Lance ton jeu d'abord : il apparaît dans la liste.", pick))
        self.duration = Segmented([("30", "30 s"), ("60", "60 s"), ("120", "2 min")], "60")
        self.length = 60
        self.duration.changed.connect(lambda k: setattr(self, "length", int(k)))
        form.add_row(Row("Durée", "Plus c'est long, plus le résultat est fiable.", self.duration))
        lay.addWidget(form)

        row = QHBoxLayout()
        self.go = button("Mesurer", "primary", "play")
        self.go.clicked.connect(self.start)
        row.addWidget(self.go)
        self.progress = label("", "muted", wrap=True)
        row.addWidget(self.progress, 1)
        lay.addLayout(row)

        self.result = Card()
        self.result.hide()
        lay.addWidget(self.result)
        lay.addWidget(label("1 % low : la vitesse des images les plus lentes (le 1 % le plus lent). Plus il est proche "
                            "du FPS moyen, plus le jeu est fluide. Un écart de quelques % entre deux mesures peut venir "
                            "de la scène : mesure 2 ou 3 fois au même endroit avant de conclure.", "faint", wrap=True))
        lay.addWidget(sub_title("Mesures précédentes"))
        self.past = Card()
        lay.addWidget(self.past)
        lay.addStretch()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll(inner))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self._fill_past()
        if not self.exe and sys.platform == "win32":
            self.go.setEnabled(False)
            self.progress.setText("PresentMon est introuvable dans le dossier de Jauge : réinstalle Jauge.")

    def load(self):
        def done(apps):
            if isinstance(apps, Exception):
                apps = []
            cur = self.games.currentData()
            self.games.clear()
            for a in apps:
                self.games.addItem(f"{a['title']}  ·  {a['name']}.exe", a["name"])
            if not apps:
                self.games.addItem("Aucun jeu ouvert", None)
            self.games.set_data(cur)
        self.ctl.run(fps.windows_apps, done)

    def start(self):
        game = self.games.currentData()
        if not game:
            self.ctl.say("Lance ton jeu, puis clique sur « Actualiser » et choisis-le.", False)
            return
        if sys.platform == "win32" and not self.ctl.S.is_admin():
            self.ctl.say("Il faut lancer Jauge en administrateur pour mesurer.", False)
            return
        seconds = self.length
        delay = 10
        self.go.setEnabled(False)
        self.t0, self.delay, self.seconds = time.monotonic(), delay, seconds
        self._tick()
        self.timer.start(500)
        active = [tid for tid, st in self.ctl.statuses.items() if st.get("on")]
        out = DATA_DIR / "derniere-mesure.csv"

        def work():
            if self.exe:
                fps.capture(self.exe, game, seconds, delay, out)
            else:
                fps.fake_capture(seconds, delay, out)
            return fps.analyze(out)

        def done(res):
            self.timer.stop()
            self.go.setEnabled(True)
            self.progress.setText("")
            if isinstance(res, Exception):
                self.ctl.say(f"Mesure impossible : {res}", False)
                return
            item = self.history.add(game, res, active)
            self._show(item)
            self._fill_past()
            self.ctl.notice.show_text(f"Mesure terminée : {res['avg']:.0f} FPS en moyenne.")
        self.ctl.run(work, done)

    def _tick(self):
        left = self.delay - (time.monotonic() - self.t0)
        if left > 0:
            self.progress.setText(f"Retourne dans le jeu et joue normalement : la mesure commence dans {left:.0f} s.")
        else:
            rest = max(0, self.seconds + left)
            self.progress.setText(f"Mesure en cours… encore {rest:.0f} s. Reste dans le jeu.")

    def _show(self, item):
        while self.result.box.count():
            w = self.result.box.takeAt(0).widget()
            if w:
                w.deleteLater()
        prev = self.history.previous(item)
        names = {t.id: t.name for t in ALL}
        cmp = fps.compare(prev, item, names) if prev else None
        grid = QWidget()
        gl = QHBoxLayout(grid)
        gl.setContentsMargins(18, 14, 18, 14)
        gl.setSpacing(36)
        for key, title in (("avg", "FPS moyen"), ("low1", "1 % low"), ("low01", "0,1 % low")):
            col = QVBoxLayout()
            col.setSpacing(2)
            col.addWidget(label(title, "faint"))
            col.addWidget(label(f"{item[key]:.0f}", "stat"))
            if cmp:
                d = cmp[key]
                tone = C.t1 if d > 0 else (C.accent if d < 0 else C.t3)
                lb = label(f"{d:+.1f} % vs la mesure d'avant", "faint")
                lb.setStyleSheet(f"color: {tone}; font-size: 12px;")
                col.addWidget(lb)
            gl.addLayout(col)
        gl.addStretch()
        self.result.add_row(grid)
        info = f"{item['game']} · {item['frames']} images sur {item['seconds']} s · {item['date']}"
        if cmp:
            changes = ([f"activé : {n}" for n in cmp["turned_on"]] + [f"désactivé : {n}" for n in cmp["turned_off"]])
            info += "\nEntre les deux mesures, " + ("; ".join(changes) if changes else
                                                    "aucune optimisation de Jauge n'a changé.")
        else:
            info += "\nPremière mesure de ce jeu : change un réglage puis mesure à nouveau pour comparer."
        w = QWidget()
        wl = QVBoxLayout(w)
        wl.setContentsMargins(18, 10, 18, 12)
        wl.addWidget(label(info, "muted", wrap=True))
        self.result.add_row(w)
        self.result.show()

    def _fill_past(self):
        while self.past.box.count():
            w = self.past.box.takeAt(0).widget()
            if w:
                w.deleteLater()
        items = list(reversed(self.history.items))[:12]
        if not items:
            self.past.add_row(Row("Aucune mesure pour l'instant."))
            return
        for it in items:
            text = f"{it['avg']:.0f} FPS · 1 % low {it['low1']:.0f} · 0,1 % low {it['low01']:.0f}"
            self.past.add_row(Row(f"{it['game']}  ·  {it['date']}", "", label(text, "mono"), compact=True))


class StartupPage(QWidget):
    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        inner, lay = page_box()
        lay.addWidget(section_title(
            "Démarrage",
            "Les programmes qui se lancent avec Windows. En couper allège le démarrage et ce qui tourne en fond. "
            "Effet sur les FPS : faible, sauf si le programme travaille pendant que tu joues. Rien n'est supprimé : "
            "c'est le même réglage que le Gestionnaire des tâches."))
        top = QHBoxLayout()
        self.count = label("", "muted")
        top.addWidget(self.count, 1)
        again = button("Relire", "secondary", "undo")
        again.clicked.connect(self.load)
        top.addWidget(again)
        lay.addLayout(top)
        self.card = Card()
        lay.addWidget(self.card)
        lay.addWidget(label("Les applis du Microsoft Store (ex. Spotify version Store) ne sont pas listées ici : "
                            "Paramètres > Applications > Démarrage.", "faint", wrap=True))
        lay.addStretch()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll(inner))

    def load(self):
        self.ctl.run(self.ctl.engine.startup_entries, self._fill)

    def _fill(self, items):
        while self.card.box.count():
            w = self.card.box.takeAt(0).widget()
            if w:
                w.deleteLater()
        if isinstance(items, Exception):
            self.count.setText(f"Lecture impossible : {items}")
            return
        on = sum(e["enabled"] for e in items)
        self.count.setText(f"{on} programme(s) se lancent avec Windows, sur {len(items)}.")
        for e in items:
            tg = StateToggle()
            tg.set_checked(e["enabled"])
            if e["hive"] == "HKLM" and not self.ctl.S.is_admin():
                tg.setEnabled(False)
            tg.wanted.connect(lambda want, en=e, t=tg: self._set(en, want, t))
            row = Row(e["name"], e["command"], tg, compact=True)
            row.layout().itemAt(0).layout().addWidget(label(e["source"], "faint"))
            self.card.add_row(row)

    def _set(self, entry, want, tg):
        tg.setEnabled(False)

        def done(res):
            ok, msg = res if not isinstance(res, Exception) else (False, str(res))
            self.ctl.say(msg, ok)
            self.load()
        self.ctl.run(lambda: self.ctl.engine.set_startup(entry, want), done)


class NetworkPage(QWidget):
    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        inner, lay = page_box()
        lay.addWidget(section_title(
            "Réseau",
            "Les « tweaks réseau » de Windows qui circulent (Nagle, NetworkThrottlingIndex...) n'ont pas de gain prouvé "
            "pour les jeux récents : Jauge ne les applique pas. Il mesure plutôt ta connexion, pour savoir d'où vient "
            "un problème."))
        row = QHBoxLayout()
        self.go = button("Mesurer ma connexion", "primary", "wifi")
        self.go.clicked.connect(self.measure)
        row.addWidget(self.go)
        self.progress = label("", "faint")
        row.addWidget(self.progress, 1)
        lay.addLayout(row)
        self.results = Card()
        lay.addWidget(self.results)
        self.results.hide()
        self.verdict = label("", "muted", wrap=True)
        lay.addWidget(self.verdict)
        lay.addWidget(sub_title("Ce qui marche vraiment"))
        tips = Card()
        for title, text in [
            ("Câble Ethernet plutôt que Wi-Fi", "Le Wi-Fi ajoute des variations de ping et des pertes, surtout loin de la "
             "box. Le câble les supprime presque toujours."),
            ("Pas de gros téléchargement pendant la partie", "Une mise à jour Steam, un film ou une sauvegarde en ligne "
             "remplissent la ligne et font monter le ping de tout le monde à la maison."),
            ("Serveur de jeu proche", "Le ping dépend surtout de la distance jusqu'au serveur : choisis la région la "
             "plus proche dans le jeu.")]:
            w = QWidget()
            wl = QVBoxLayout(w)
            wl.setContentsMargins(18, 10, 18, 10)
            wl.setSpacing(2)
            wl.addWidget(label(title, "h2"))
            wl.addWidget(label(text, "muted", wrap=True))
            tips.add_row(w)
        lay.addWidget(tips)
        lay.addStretch()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll(inner))

    def measure(self):
        self.go.setEnabled(False)
        self.progress.setText("Mesure en cours… (environ 10 secondes)")

        def work():
            gw = network.gateway()
            box = network.measure(gw, 20) if gw else None
            net = network.measure("1.1.1.1", 20)
            return gw, box, net

        def done(res):
            self.go.setEnabled(True)
            self.progress.setText("")
            if isinstance(res, Exception):
                self.ctl.say(f"Mesure impossible : {res}", False)
                return
            gw, box, net = res
            while self.results.box.count():
                w = self.results.box.takeAt(0).widget()
                if w:
                    w.deleteLater()
            for name, r in ((f"Ta box ({gw})" if gw else "Ta box (introuvable)", box), ("Internet (1.1.1.1)", net)):
                if r is None:
                    continue
                if r["avg"] is None:
                    text = "aucune réponse"
                else:
                    text = (f"{r['avg']:.0f} ms en moyenne · variation {r['jitter']:.1f} ms · "
                            f"{r['lost']} perdu(s) sur {r['sent']}")
                self.results.add_row(Row(name, "", label(text, "mono")))
            self.results.show()
            self.verdict.setText(network.verdict(box, net))
        self.ctl.run(work, done)


class SettingsPage(QWidget):
    def __init__(self, ctl, cfg):
        super().__init__()
        inner, lay = page_box()
        lay.addWidget(section_title("Réglages"))
        card = Card()
        auto = Toggle(cfg["auto_update"])
        auto.toggled.connect(lambda on: cfg.set("auto_update", on))
        card.add_row(Row("Mettre à jour automatiquement", "Sinon, Jauge demande avant d'installer une nouvelle version.",
                         auto))
        card.add_row(Row("Version", "", label(VERSION, "mono")))
        card.add_row(Row("Dossier des données", "Réglages de Jauge et valeurs d'avant de chaque réglage changé.",
                         label(str(DATA_DIR), "mono")))
        lay.addWidget(card)
        lay.addWidget(sub_title("Ce que Jauge ne fait pas, et pourquoi",
                                "Des réglages très partagés sur YouTube ou dans des scripts, écartés faute de gain "
                                "prouvé ou à cause du risque."))
        rej = Card()
        for title, why in guides.REJECTED:
            w = QWidget()
            wl = QVBoxLayout(w)
            wl.setContentsMargins(18, 10, 18, 10)
            wl.setSpacing(2)
            wl.addWidget(label(title, "h2"))
            wl.addWidget(label(why, "muted", wrap=True))
            rej.add_row(w)
        lay.addWidget(rej)
        lay.addStretch()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll(inner))


def relaunch_as_admin():
    import ctypes
    if getattr(sys, "frozen", False):
        exe, params = sys.executable, ""
    else:
        exe, params = sys.executable, f'"{os.path.abspath(sys.argv[0])}"'
    if ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1) > 32:
        from PySide6.QtWidgets import QApplication
        QApplication.quit()


# ============================================================ fenêtre
class MainWindow(QMainWindow):
    def __init__(self, ctl, cfg):
        super().__init__()
        self.ctl = ctl
        ctl.window = self
        self.setWindowTitle("Jauge")
        self.setWindowIcon(QIcon(str(ASSETS / "icon.ico")))
        self.resize(1120, 780)
        self.setMinimumSize(940, 620)

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        lay = QHBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        side = QWidget()
        side.setObjectName("sidebar")
        side.setFixedWidth(184)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(16, 20, 16, 16)
        sl.setSpacing(2)
        brand = QHBoxLayout()
        brand.setContentsMargins(4, 0, 0, 0)
        brand.setSpacing(10)
        logo = QLabel()
        pm = QPixmap(str(ASSETS / "logo.png"))
        if not pm.isNull():
            pm = pm.scaled(56, 56, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            pm.setDevicePixelRatio(2)
        else:
            pm = icons.pixmap("gauge", C.accent, 24)
        logo.setPixmap(pm)
        logo.setFixedSize(28, 28)
        brand.addWidget(logo)
        name = label("Jauge", "h2")
        name.setStyleSheet("font-size: 15px;")
        brand.addWidget(name)
        brand.addStretch()
        sl.addLayout(brand)
        sl.addSpacing(24)

        self.stack = QStackedWidget()
        self.dash = DashboardPage(ctl)
        self.optim = OptimPage(ctl)
        self.measure = MeasurePage(ctl)
        self.gpu = GpuPage(ctl)
        self.startup = StartupPage(ctl)
        self.net = NetworkPage(ctl)
        self.settings = SettingsPage(ctl, cfg)
        pages = [("Tableau de bord", "gauge", self.dash), ("Optimisations", "zap", self.optim),
                 ("Mesure", "play", self.measure),
                 ("Carte graphique", "cpu", self.gpu), ("Démarrage", "power", self.startup),
                 ("Réseau", "wifi", self.net), ("Réglages", "sliders", self.settings)]
        self.group = QButtonGroup(self)
        for i, (text, ic, page) in enumerate(pages):
            b = QPushButton(text)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setIcon(icons.icon(ic, C.t2, C.t1))
            b.setIconSize(QSize(16, 16))
            b.setChecked(i == 0)
            b.clicked.connect(lambda _=False, idx=i: self.show_page(idx))
            self.group.addButton(b, i)
            if text == "Réglages":
                sl.addStretch()
            sl.addWidget(b)
            self.stack.addWidget(page)
        sl.addSpacing(8)
        sl.addWidget(label("Administrateur : " + ("oui" if ctl.S.is_admin() else "non"), "faint"))
        lay.addWidget(side)
        lay.addWidget(self.stack, 1)
        ctl.notice = Notice(root)

    def show_page(self, idx):
        self.stack.setCurrentIndex(idx)
        self.group.button(idx).setChecked(True)
        page = self.stack.currentWidget()
        if page is self.gpu:
            self.gpu.load()
        elif page is self.startup:
            self.startup.load()
        elif page is self.measure:
            self.measure.load()

    def start(self):
        self.ctl.refresh_all()
        self.dash.load()

    def showEvent(self, e):
        super().showEvent(e)
        try:
            from .. import winutil
            winutil.style_titlebar(int(self.winId()))
        except Exception:
            pass
