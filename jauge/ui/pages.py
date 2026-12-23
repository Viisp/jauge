"""Les pages de Jauge : accueil, optimisations, carte graphique, mesure, réseau, démarrage, réglages."""
import os
import re
import sys
import time
from html import escape
from pathlib import PureWindowsPath

from PySide6.QtCore import QFileInfo, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QFileIconProvider, QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

from ..config import ASSETS, DATA_DIR
from ..core import fps, guides, hardware, network
from ..core.tweaks import ALL, CATEGORIES
from ..version import VERSION
from .dialogs import ask
from .gauge import Gauge
from .parts import (META, DetailPanel, Fold, ItemRow, Line, NowAfter, StateToggle, clear, effect_text, flush,
                    gains_text, heading, human_date, icon_button, icon_label, kv, link_html, locked, more_text, rich,
                    section, small_button, values)
from .theme import C
from .widgets import Segmented, Select, Toggle, button, label

IMPACT_ORDER = {"Élevé": 0, "Modéré": 1, "Variable": 2, "Faible": 3}


def scroll(content):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    area.setWidget(content)
    return area


def page_box(right=32):
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(32, 26, right, 24)
    lay.setSpacing(0)
    return w, lay


def fill(page, inner):
    outer = QVBoxLayout(page)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(0)
    outer.addWidget(scroll(inner), 1)
    return outer


def main_gpu(info):
    gpus = (info or {}).get("gpus") or []
    if isinstance(gpus, dict):
        gpus = [gpus]
    known = ("nvidia", "amd", "radeon", "arc")
    return next((g for g in gpus if any(k in g.get("name", "").lower() for k in known)), gpus[0] if gpus else {})


def gpu_name(g):
    return re.sub(r"^(NVIDIA|AMD|Intel(\(R\))?)\s+", "", g.get("name") or "Inconnue")


def driver_name(g):
    """Le numéro tel que NVIDIA l'écrit (32.0.15.6636 -> 566.36) ; les autres marques gardent celui de Windows."""
    v = g.get("driver") or ""
    if "nvidia" in (g.get("name") or "").lower():
        digits = "".join(v.split(".")[-2:])[-5:]
        if len(digits) == 5 and digits.isdigit():
            return f"{digits[:3]}.{digits[3:]}"
    return v


class Footer(QFrame):
    """Bande du bas : ce que Jauge a changé, et le retour en arrière."""

    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        self.setObjectName("foot")
        self.setFixedHeight(48)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(32, 0, 28, 0)
        lay.setSpacing(8)
        lay.addWidget(icon_label("shield", C.t3, 14))
        self.text = label("", "faint")
        lay.addWidget(self.text, 1)
        self.rp = self._link("Point de restauration", lambda: ctl.make_restore_point(self.rp))
        self.undo = self._link("Tout remettre comme avant", ctl.restore_all)
        lay.addWidget(self.rp)
        lay.addWidget(self.undo)
        ctl.all_read.connect(self.refresh)
        self.refresh()

    def _link(self, text, slot):
        b = QPushButton(text)
        b.setObjectName("link")
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(slot)
        return b

    def refresh(self):
        n = self.ctl.changed_count()
        self.text.setText("Jauge n'a encore rien changé sur ce PC." if not n else
                          f"Jauge a changé {n} réglage{'s' if n > 1 else ''}. Les valeurs d'avant sont gardées.")
        self.undo.setVisible(bool(n))


# ============================================================ accueil
class DashboardPage(QWidget):
    go = Signal(str)                    # nom de la page à ouvrir

    def __init__(self, ctl, history):
        super().__init__()
        self.ctl, self.history = ctl, history
        self.show_all = False
        inner, lay = page_box()
        measure = button("Mesurer un jeu", "primary", "play")
        measure.clicked.connect(lambda: self.go.emit("Mesure"))
        self.head = heading("Lecture de ton PC…", " ", measure)
        lay.addWidget(self.head)
        lay.addSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(36)
        self.gauge = Gauge()
        top.addWidget(self.gauge)
        self.side = QVBoxLayout()
        self.side.setSpacing(0)
        top.addLayout(self.side, 1)
        lay.addLayout(top)

        self.todo_title = section("À faire", 6)
        lay.addWidget(self.todo_title)
        self.todo = QVBoxLayout()
        self.todo.setSpacing(0)
        lay.addLayout(self.todo)

        lay.addWidget(section("Ton PC", 20))
        pc = QHBoxLayout()
        pc.setSpacing(16)
        self.facts = {}
        for key, icon, title in (("gpu", "cpu", "Carte graphique"), ("screens", "monitor", "Écrans"),
                                 ("ram", "ram", "Mémoire"), ("bar", "bars", "Resizable BAR")):
            col = QVBoxLayout()
            col.setSpacing(3)
            t = QHBoxLayout()
            t.setSpacing(7)
            t.addWidget(icon_label(icon, C.t3, 14))
            t.addWidget(label(title, "faint"), 1)
            col.addLayout(t)
            val = label("…", wrap=True)
            val.setStyleSheet("font-size: 15px; font-weight: 500;")
            col.addWidget(val)
            s = QHBoxLayout()
            s.setSpacing(5)
            mark, sub = QLabel(), label("", "faint", wrap=True)
            s.addWidget(mark, 0, Qt.AlignTop)
            s.addWidget(sub, 1)
            col.addLayout(s)
            col.addStretch()
            self.facts[key] = (val, mark, sub)
            pc.addLayout(col, 1)
        lay.addLayout(pc)
        lay.addStretch()
        fill(self, inner).addWidget(Footer(ctl))
        ctl.all_read.connect(self.update_todo)
        ctl.hardware.connect(self.update_pc)
        ctl.measured.connect(self.update_gauge)
        self.update_gauge()

    # ---------- jauge ----------
    def update_gauge(self):
        clear(self.side)
        self.side.addStretch()
        items = self.history.items
        if not items:
            self.gauge.set_values(0, 0)
            self.side.addWidget(label("Mesure ton premier jeu", "value"))
            t = label("Lance un jeu, clique sur « Mesurer un jeu », puis joue une minute. Jauge compte les images et te "
                      "montre ici si ton PC suit ton écran.", "muted", wrap=True)
            t.setContentsMargins(0, 6, 0, 0)
            self.side.addWidget(t)
            self.side.addStretch()
            return
        it = items[-1]
        self.gauge.set_values(it["avg"], it["low1"])
        self.side.addWidget(label(it.get("title") or it["game"], "value", wrap=True))
        self.side.addWidget(label("Mesuré " + human_date(it["date"]).replace("Aujourd'hui", "aujourd'hui")
                                  .replace("Hier", "hier"), "faint"))
        self.side.addSpacing(10)
        rows = [("Dans les moments lents", f"{it['low1']:.0f} FPS")]
        if self.ctl.hz:
            rows.append(("Ton écran peut afficher", f"{self.ctl.hz} Hz"))
        prev = self.history.previous(it)
        if prev:
            rows.append(("Depuis la mesure d'avant", signed(fps.compare(prev, it, {})["avg"])))
        for k, v in rows:
            f = QFrame()
            f.setObjectName("line")
            f.setFixedHeight(44)
            h = QHBoxLayout(f)
            h.setContentsMargins(0, 0, 0, 0)
            h.addWidget(label(k, "muted"), 1)
            h.addWidget(label(v, "value"))
            self.side.addWidget(f)
        self.side.addStretch()

    # ---------- matériel ----------
    def _fact(self, key, value, sub="", state="ok"):
        val, mark, s = self.facts[key]
        val.setText(value)
        s.setText(sub)
        color = C.accent if state == "warn" else C.t3
        s.setStyleSheet(f"color: {color}; font-size: 12px;")
        from . import icons
        if state == "unknown" or not sub:
            mark.clear()
        else:
            mark.setPixmap(icons.pixmap("alert" if state == "warn" else "check", color, 13))

    def update_pc(self, hw):
        info, screens, ram, bar = (hw.get(k) for k in ("info", "screens", "ram", "bar"))
        if info is not None:
            g = main_gpu(info)
            d = driver_name(g)
            self._fact("gpu", re.sub(r"^GeForce\s+", "", gpu_name(g)), f"Pilote {d}" if d else "")
        if screens is not None:
            if screens:
                low = any(s["hz"] < s["max_hz"] for s in screens)
                self._fact("screens", " et ".join(str(s["hz"]) for s in screens) + " Hz",
                           "Pas au maximum" if low else "Au maximum", "warn" if low else "ok")
            else:
                self._fact("screens", "Inconnu", "", "unknown")
            if self.gauge.hz != self.ctl.hz:
                self.gauge.set_hz(self.ctl.hz)
                self.update_gauge()
        if ram is not None:
            size = f"{round(int(info['ram']) / 1048576)} Go" if info and info.get("ram") else ""
            speed = f"{ram['speed']} MT/s" if ram.get("speed") else ""
            sub = {"warn": "XMP / EXPO sans doute coupé", "ok": "À sa vitesse prévue"}.get(ram["state"], "Vitesse inconnue")
            self._fact("ram", ", ".join(x for x in (size, speed) if x) or "Inconnue", sub, ram["state"])
        if bar is not None:
            self._fact("bar", bar["value"], {"warn": "À activer dans le BIOS", "ok": "Rien à faire"}.get(bar["state"], ""),
                       bar["state"])
        self.update_todo()

    def _guide(self, title, res, sources):
        ask(self.ctl.window, title, res["text"], (("ok", "Compris", "primary"),), body=rich(link_html(sources)), width=500)

    # ---------- à faire ----------
    def update_todo(self):
        if not self.ctl.statuses:
            return
        usable, on = self.ctl.advised()
        lines = []
        ram, bar = self.ctl.hw.get("ram"), self.ctl.hw.get("bar")
        if ram and ram["state"] == "warn":
            title = (f"Ta mémoire tourne à {ram['speed']} au lieu de {ram['rated']}" if ram.get("rated")
                     else "Ta mémoire est peut-être bridée")
            lines.append(Line(title, "Ça se règle dans le BIOS. Jauge ne peut pas le changer, mais il te guide.",
                              small_button("Voir comment", lambda: self._guide(title, ram, hardware.SOURCES_RAM)), "ram", 58))
        for t in sorted((t for t in usable if t not in on), key=lambda t: IMPACT_ORDER[t.impact]):
            b = small_button("Activer", lambda _=False, tw=t: self.ctl.request(tw, True))
            b.setEnabled(not self.ctl.statuses[t.id].get("busy"))
            lines.append(Line(t.name, t.short, b, META[t.id][0], 58))
        if bar and bar["state"] == "warn":
            lines.append(Line("Resizable BAR est coupé", "Ça se règle dans le BIOS. Utile dans une partie des jeux seulement.",
                              small_button("Voir comment", lambda: self._guide("Activer Resizable BAR", bar,
                                                                              hardware.SOURCES_BAR)), "bars", 58))
        n = len(lines)
        self.head.title_label.setText("Ton PC est au point" if not n else "Ton PC est presque au point" if n <= 3
                                      else "Ton PC peut mieux faire")
        self.head.desc_label.setText(f"{len(on)} réglage{'s' if len(on) > 1 else ''} utile{'s' if len(on) > 1 else ''} "
                                     f"sur {len(usable)} en place. " +
                                     ("Rien à faire." if not n else "Il te reste une chose à faire." if n == 1
                                      else f"Il te reste {n} choses à faire."))
        clear(self.todo)
        self.todo_title.setVisible(bool(n))
        for w in lines if self.show_all else lines[:3]:
            self.todo.addWidget(w)
        if n > 3 and not self.show_all:
            for w in lines[3:]:
                w.deleteLater()
            more = QPushButton(f"Voir les {n - 3} autres" if n > 4 else "Voir la dernière")
            more.setObjectName("link")
            more.setCursor(Qt.PointingHandCursor)
            more.setStyleSheet("text-align: left; padding: 0;")
            more.clicked.connect(self._show_all)
            self.todo.addWidget(more)

    def _show_all(self):
        self.show_all = True
        QTimer.singleShot(0, self.update_todo)          # pas pendant le clic : le bouton va être retiré


# ============================================================ liste + fiche
class ListPage(QWidget):
    """Lignes à gauche, fiche fixe à droite. Sert aux optimisations et à la carte graphique."""

    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        self.rows, self.current = {}, None
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        inner, self.list = page_box(20)
        self.list.setContentsMargins(20, 26, 16, 24)        # les lignes débordent de 12 px : texte aligné à 32
        lay.addWidget(scroll(inner), 1)
        self.panel = DetailPanel()
        lay.addWidget(self.panel)
        ctl.status.connect(self.on_status)

    def add_heading(self, title, desc, *buttons):
        w = heading(title, desc, *buttons)
        w.layout().setContentsMargins(12, 0, 12, 14)
        self.list.addWidget(w)
        return w

    def add_section(self, title, top=16):
        s = section(title, top)
        s.setContentsMargins(12, top, 0, 4)
        self.list.addWidget(s)

    def add_tweak(self, t):
        icon, name, _, _ = META[t.id]
        row = ItemRow(icon, name, t.impact, True, " ".join((t.name, t.short, *t.gains)), t)
        row.toggle.wanted.connect(lambda _: row.select())          # la fiche suit l'interrupteur
        row.toggle.wanted.connect(lambda want, tw=t: self.ctl.request(tw, want))
        row.set_state("Lecture…")
        self.add_row(row, lambda animate=True: self.show_tweak(t, animate))
        self.rows[t.id] = row
        return row

    def add_row(self, row, show):
        row.show_detail = show
        row.chosen.connect(self.choose)
        self.list.addWidget(row)
        if self.current is None:
            self.choose(row)

    def choose(self, row):
        if self.current is row:
            return
        if self.current is not None:
            self.current.set_selected(False)
        self.current = row
        row.set_selected(True)
        row.show_detail()

    def on_status(self, tid, st):
        row = self.rows.get(tid)
        if row is None:
            return
        t = row.data
        if st.get("busy"):
            if row.toggle.hasFocus():              # sinon Qt passe la sélection à une autre ligne
                row.setFocus(Qt.OtherFocusReason)
            row.toggle.setEnabled(False)
            row.set_state("En cours…")
        elif "ok" in st:
            row.toggle.setEnabled(st["ok"] and not locked(t, st))
            row.toggle.show_state(st["on"])
            why = st["reason"] if not st["ok"] else t.no_off if locked(t, st) else ""
            row.setToolTip(f"<qt>{escape(why)}</qt>" if why else "")      # <qt> : coupé en plusieurs lignes
            if not st["ok"]:
                row.set_state("Indisponible")
            elif st["pending"]:
                row.set_state("Redémarre le PC", True)
            else:
                row.set_state(values(t, st, self.ctl.hz)[0], t.cat == "security" and st["on"])
        if self.current is row:
            self.show_tweak(t, False)

    def show_tweak(self, t, animate=True):
        st = self.ctl.statuses.get(t.id, {})
        icon, name, off, _ = META[t.id]
        ok, on, busy = st.get("ok"), st.get("on"), st.get("busy")
        parts = []
        if ok:
            now, after = values(t, st, self.ctl.hz)
            if locked(t, st):
                parts.append(kv("Maintenant", now))
            elif on:
                before = "Comme avant" if st.get("by_app") or not off else off
                parts.append(NowAfter(now, before, "Maintenant", "Si tu coupes"))
            else:
                parts.append(NowAfter(now, after))
        elif st:
            parts.append(kv("Indisponible sur ce PC", st.get("reason", "")))
        parts += [kv("Ce que tu y gagnes", gains_text(t.gains)), kv("Effet", effect_text(t.impact, t.proof)),
                  kv("Risque", t.risk if t.risk == "Faible" else f"{t.risk}. {t.downsides}"),
                  kv("Redémarrage", "Oui" if t.restart else "Non")]
        rows = [("Fonctionnement", t.how), ("Avantage", t.benefit)]
        if t.risk == "Faible":
            rows.append(("Inconvénients", t.downsides))
        parts.append(Fold("Comment ça marche et sources", more_text(rows, t.sources), "kv"))
        action, hint = None, ""
        if ok and locked(t, st):
            hint = "Déjà au maximum : rien à faire." if t.id == "refresh" else t.no_off
        elif ok:
            action = button("En cours…" if busy else "Désactiver" if on else "Activer", "secondary" if on else "primary")
            action.setEnabled(not busy)
            action.clicked.connect(lambda: self.ctl.request(t, not on))
            hint = ("Réglé par Jauge : la valeur d'avant est gardée." if on and st.get("by_app") else
                    "Déjà réglé comme ça, pas par Jauge." if on else "Tu peux revenir en arrière ici.")
        self.panel.show_item(icon, name, t.short, parts, action, hint, animate)


class OptimPage(ListPage):
    def __init__(self, ctl):
        super().__init__(ctl)
        self.add_heading("Optimisations", "Clique sur une ligne pour savoir ce qu'elle fait.")
        first = True
        for cat, title, _ in CATEGORIES:
            if cat == "nvidia":                       # dans la page Carte graphique
                continue
            self.add_section(title, 4 if first else 16)
            first = False
            for t in (x for x in ALL if x.cat == cat):
                self.add_tweak(t)
        self.list.addStretch()


class GpuPage(ListPage):
    def __init__(self, ctl):
        super().__init__(ctl)
        self.loaded = False
        self.head = self.add_heading("Carte graphique", "Recherche de la carte…")
        self.nv = QWidget()
        ctl.hardware.connect(lambda hw: self._build(hw) if "info" in hw and "bar" in hw else None)

    def _build(self, hw):
        if self.loaded:
            return
        self.loaded = True
        info = hw["info"]
        gpus = info.get("gpus") or []
        gpus = [gpus] if isinstance(gpus, dict) else gpus
        g = main_gpu(info)
        self.head.title_label.setText(gpu_name(g) if g else "Carte graphique")
        names = " ".join(x.get("name", "") for x in gpus).lower()
        vendors = [v for v, keys in (("nvidia", ("nvidia", "geforce", "rtx", "gtx")), ("amd", ("amd", "radeon")),
                                     ("intel", ("intel",))) if any(k in names for k in keys)]
        d = driver_name(g)
        self.head.desc_label.setText((f"Pilote {d}. " if d else "") + (
            "Les réglages du pilote valent pour tous les jeux." if "nvidia" in vendors else
            "Jauge te dit quoi régler et où."))
        self.apps = []
        for v in vendors:
            for text, targets in guides.GPU_APPS.get(v, []):
                target = next((os.path.expandvars(x) for x in targets
                               if x.startswith("shell:") or os.path.exists(os.path.expandvars(x))), None)
                if target:
                    self.apps.append((text, target))
        first = True
        if "nvidia" in vendors:
            self.add_section("Réglages du pilote", 4)
            first = False
            for t in (x for x in ALL if x.cat == "nvidia"):
                self.add_tweak(t)
                if t.id in self.ctl.statuses:
                    self.on_status(t.id, self.ctl.statuses[t.id])
        bar = hw["bar"]
        if bar["state"] != "unknown":
            self.add_section("Vérification", 4 if first else 16)
            first = False
            row = ItemRow("bars", "Resizable BAR", desc="BIOS")
            row.set_state(bar["value"], bar["state"] == "warn")
            self.add_row(row, lambda animate=True: self.panel.show_item(
                "bars", "Resizable BAR", bar["text"], [kv("État", bar["value"]), kv("Où", "Dans le BIOS du PC"),
                                                      more_text((), hardware.SOURCES_BAR)],
                hint="Jauge vérifie seulement, il ne change rien.", animate=animate))
        if any(guides.GPU_GUIDES.get(v) for v in vendors + ["all"]):
            self.add_section("À régler toi-même", 4 if first else 16)
        for v in vendors + ["all"]:
            for guide in guides.GPU_GUIDES.get(v, []):
                row = ItemRow("gamepad" if "jeu" in guide["name"] else "monitor" if "SYNC" in guide["name"].upper()
                              else "cpu", guide["name"], guide["impact"], desc=" ".join((guide["what"], *guide["gains"])))
                self.add_row(row, lambda animate=True, gd=guide, r=row: self._show_guide(gd, animate))
        self.list.addStretch()

    def _show_guide(self, g, animate):
        parts = [kv("Où", g["where"]), kv("Ce que tu y gagnes", gains_text(g["gains"])),
                 kv("Effet", effect_text(g["impact"], g["proof"])), kv("Risque", g["risk"]),
                 Fold("Pourquoi, et sources", more_text([("Avantage", g["benefit"]), ("Inconvénients", g["downsides"])],
                                                         g["sources"]), "kv")]
        action = None
        if self.apps and "dans le jeu" not in g["name"]:
            text, target = self.apps[-1 if "SYNC" in g["name"] else 0]
            action = button(text, "secondary", "external")
            action.clicked.connect(lambda: self._open(target))
        self.panel.show_item("cpu", g["name"], g["what"], parts, action, "À régler toi-même : Jauge ne le change pas.",
                             animate)

    def _open(self, target):
        try:
            self.ctl.S.open_target(target)
        except Exception as e:
            self.ctl.say(f"Impossible d'ouvrir : {e}", False)


# ============================================================ mesure
def signed(pct):
    return f"{pct:+.1f} %".replace(".", ",").replace("-", "−")


class Bars(QWidget):
    """Deux barres superposées : avant (gris) et après (blanc)."""

    def __init__(self, a, b, top):
        super().__init__()
        self.a, self.b, self.top = a, b, top or 1
        self.setFixedHeight(18)

    def paintEvent(self, _):
        p = QPainter(self)
        w = self.width()
        p.fillRect(QRectF(0, 1, w * self.a / self.top, 6), QColor("#4a4a4a"))
        p.fillRect(QRectF(0, 11, w * self.b / self.top, 6), QColor(C.t1))


class MeasurePage(QWidget):
    """Mesure des FPS d'un jeu, avant et après un réglage."""

    def __init__(self, ctl, history):
        super().__init__()
        self.ctl, self.history = ctl, history
        self.exe = fps.presentmon_path(ASSETS.parent)
        self.titles = {}
        inner, lay = page_box()
        lay.addWidget(heading("Mesure", "Mesure ton jeu, change un réglage, puis mesure au même endroit."))
        lay.addSpacing(18)

        self.games = Select([])
        self.games.setMinimumWidth(200)
        self.games.setMaximumWidth(16777215)
        self.duration = Segmented([("30", "30 s"), ("60", "1 min"), ("120", "2 min")], "60")
        self.length = 60
        self.duration.changed.connect(lambda k: setattr(self, "length", int(k)))
        self.go = button("Mesurer", "primary", "play")
        self.go.clicked.connect(self.start)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(self.games, 1)
        row.addWidget(icon_button("refresh", "Relire la liste des jeux ouverts", self.load))
        row.addWidget(self.duration)
        row.addLayout(flush(self.go))
        lay.addLayout(row)
        self.progress = label("", "muted", wrap=True)
        self.progress.setContentsMargins(0, 10, 0, 0)
        lay.addWidget(self.progress)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(4)
        self.bar.hide()
        lay.addSpacing(8)
        lay.addWidget(self.bar)
        lay.addSpacing(8)
        self.result = QVBoxLayout()
        lay.addLayout(self.result)
        self.past_title = section("Tes mesures", 22)
        lay.addWidget(self.past_title)
        self.past = QVBoxLayout()
        self.past.setSpacing(0)
        lay.addLayout(self.past)
        lay.addStretch()
        fill(self, inner)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.refresh()
        self.missing = not self.exe and sys.platform == "win32"
        if self.missing:
            self.go.setEnabled(False)
            self.progress.setText("PresentMon est introuvable dans le dossier de Jauge : réinstalle Jauge.")

    def load(self):
        def done(apps):
            if isinstance(apps, Exception):
                apps = []
            cur = self.games.currentData()
            self.games.clear()
            self.titles = {a["name"]: a["title"] for a in apps}
            for a in apps:
                self.games.addItem(a["title"], a["name"])
            if not apps:
                self.games.addItem("Aucun jeu ouvert", None)
            if cur:
                self.games.set_data(cur)
            if not self.timer.isActive() and not self.missing:
                self.progress.setText("" if apps else "Lance ton jeu d'abord : il apparaîtra dans la liste.")
        self.ctl.run(fps.windows_apps, done)

    def start(self):
        game = self.games.currentData()
        if not game:
            self.ctl.say("Lance ton jeu, reviens ici, puis choisis-le dans la liste.", False)
            return
        if sys.platform == "win32" and not self.ctl.S.is_admin():
            self.ctl.say("Il faut lancer Jauge en administrateur pour mesurer.", False)
            return
        title = self.titles.get(game, "")
        title = title if len(title) <= 40 else ""
        self.go.setEnabled(False)
        self.t0, self.delay, self.seconds = time.monotonic(), 10, self.length
        self.bar.setRange(0, (self.delay + self.seconds) * 10)
        self.bar.show()
        self._tick()
        self.timer.start(500)
        active = [tid for tid, st in self.ctl.statuses.items() if st.get("on")]
        out, seconds, delay = DATA_DIR / "derniere-mesure.csv", self.seconds, self.delay

        def work():
            if self.exe:
                fps.capture(self.exe, game, seconds, delay, out)
            else:
                fps.fake_capture(seconds, delay, out)
            return fps.analyze(out)

        def done(res):
            self.timer.stop()
            self.bar.hide()
            self.go.setEnabled(True)
            self.progress.setText("")
            if isinstance(res, Exception):
                self.ctl.say(f"Mesure impossible : {res}", False)
                return
            self.history.add(game, res, active, title)
            self.refresh()
            self.ctl.measured.emit()
            self.ctl.notice.show_text(f"Mesure terminée : {res['avg']:.0f} FPS en moyenne.")
        self.ctl.run(work, done)

    def _tick(self):
        spent = time.monotonic() - self.t0
        self.bar.setValue(int(min(spent, self.delay + self.seconds) * 10))
        left = self.delay - spent
        if left > 0:
            self.progress.setText(f"Retourne dans le jeu et joue normalement. La mesure commence dans {left:.0f} s.")
        else:
            self.progress.setText(f"Mesure en cours, encore {max(0, self.seconds + left):.0f} s. Reste dans le jeu.")

    def refresh(self):
        clear(self.result)
        clear(self.past)
        items = list(reversed(self.history.items))[:12]
        self.past_title.setVisible(bool(items))
        if not items:
            self.result.addWidget(label("Aucune mesure pour l'instant. La première te sert de point de départ.", "muted",
                                        wrap=True))
            return
        self.result.addWidget(self._result(items[0]))
        for it in items:
            f = QFrame()
            f.setObjectName("line")
            f.setFixedHeight(42)
            h = QHBoxLayout(f)
            h.setContentsMargins(0, 0, 0, 0)
            when = label(human_date(it["date"]), "muted")
            when.setFixedWidth(150)
            h.addWidget(when)
            h.addWidget(label(it.get("title") or it["game"]), 1)
            h.addWidget(label(f"{it['avg']:.0f} FPS", "item"))
            low = label(f"{it['low1']:.0f} au plus lent", "muted")
            low.setFixedWidth(120)
            low.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            h.addWidget(low)
            self.past.addWidget(f)

    def _number(self, caption, value, faded=False):
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(label(caption, "faint"))
        h = QHBoxLayout()
        h.setSpacing(8)
        n = label(f"{value:.0f}", "big")
        if faded:
            n.setStyleSheet(f"color: {C.t3};")
        h.addWidget(n)
        u = label("FPS", "faint")
        u.setContentsMargins(0, 0, 0, 12)
        h.addWidget(u, 0, Qt.AlignBottom)
        col.addLayout(h)
        return col

    def _result(self, item):
        prev = self.history.previous(item)
        cmp = fps.compare(prev, item, {t.id: META[t.id][1] for t in ALL}) if prev else None
        box = QFrame()
        box.setObjectName("block")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(24, 18, 24, 14)
        lay.setSpacing(0)
        lay.addWidget(label(item.get("title") or item["game"], "section"))
        lay.addSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(30)
        short = lambda d: human_date(d).split(" à ")[-1] if prev and prev["date"][:10] == item["date"][:10] \
            else human_date(d)                                                               # noqa: E731
        if cmp:
            top.addLayout(self._number(f"Avant, {short(prev['date'])}", prev["avg"], True))
            top.addWidget(icon_label("right", C.t3, 24))
            top.addLayout(self._number(f"Après, {short(item['date'])}", item["avg"]))
        else:
            top.addLayout(self._number(human_date(item["date"]), item["avg"]))
        top.addStretch()
        if cmp:
            d = cmp["avg"]
            col = QVBoxLayout()
            col.setSpacing(2)
            verdict = "Presque pareil" if abs(d) < 3 else "Plus rapide" if d > 0 else "Moins rapide"
            v = label(verdict, "faint")
            v.setAlignment(Qt.AlignRight)
            num = label(signed(d))
            num.setAlignment(Qt.AlignRight)
            num.setStyleSheet(f"font-size: 30px; font-weight: 600; color: {C.accent if d <= -3 else C.t1};")
            col.addStretch()
            col.addWidget(v)
            col.addWidget(num)
            col.addStretch()
            top.addLayout(col)
        lay.addLayout(top)
        lay.addSpacing(12)
        ref = max(x[k] for x in (item, prev or item) for k in ("avg", "low1", "low01"))
        for key, title, tech in (("low1", "Moments lents", "1 % low"), ("low01", "Pires saccades", "0,1 % low")):
            f = QFrame()
            f.setObjectName("kv")
            f.setFixedHeight(62)
            h = QHBoxLayout(f)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(12)
            name = QWidget()
            name.setFixedWidth(150)
            nl = QVBoxLayout(name)
            nl.setContentsMargins(0, 10, 0, 10)
            nl.setSpacing(1)
            nl.addWidget(label(title, "item"))
            nl.addWidget(label(tech, "faint"))
            h.addWidget(name)
            if cmp:
                h.addWidget(Bars(prev[key], item[key], ref), 1)
                h.addWidget(label(f"{prev[key]:.0f}", "muted"))
                h.addWidget(icon_label("right", C.t3, 13))
                h.addWidget(label(f"{item[key]:.0f}", "item"))
                pct = label(signed(cmp[key]), "item")
                pct.setFixedWidth(70)
                pct.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                h.addWidget(pct)
            else:
                h.addWidget(Bars(0, item[key], ref), 1)
                h.addWidget(label(f"{item[key]:.0f} FPS", "item"))
            lay.addWidget(f)
        foot = QFrame()
        foot.setObjectName("kv")
        fl = QVBoxLayout(foot)
        fl.setContentsMargins(0, 12, 0, 0)
        fl.setSpacing(4)
        if cmp:
            changes = [f"{n} (activé)" for n in cmp["turned_on"]] + [f"{n} (coupé)" for n in cmp["turned_off"]]
            fl.addWidget(label("Changé entre les deux : " + (", ".join(changes) if changes else "rien dans Jauge."),
                               wrap=True))
            fl.addWidget(label("Le jeu varie d'une partie à l'autre. Refais la mesure une fois pour en être sûr.", "faint",
                               wrap=True))
        else:
            fl.addWidget(label("Change un réglage, puis mesure encore au même endroit du jeu pour comparer.", "muted",
                               wrap=True))
        lay.addWidget(foot)
        return box


# ============================================================ démarrage
SOURCE = {"Registre (utilisateur)": "Pour ton compte", "Registre (tous les utilisateurs)": "Pour tous les comptes",
          "Registre (tous les utilisateurs, 32 bits)": "Pour tous les comptes",
          "Dossier Démarrage (utilisateur)": "Pour ton compte, dossier Démarrage",
          "Dossier Démarrage (tous les utilisateurs)": "Pour tous les comptes, dossier Démarrage"}


def exe_path(command):
    """Chemin du programme dans une ligne de commande de démarrage."""
    text = os.path.expandvars((command or "").strip())
    m = re.match(r'"([^"]+)"', text) or re.match(r"(.+?\.exe)\b", text, re.I)
    return m.group(1) if m else text


def readable_name(name, path):
    """« gg.metabot.desktop » -> « MetaBot » : nom du fichier quand celui du registre est un identifiant technique."""
    stem = PureWindowsPath(path).stem
    return stem if stem and re.fullmatch(r"[a-z]{2,}(\.[\w-]+){2,}", name) else name


class StartupPage(QWidget):
    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        self.provider = QFileIconProvider()
        inner, lay = page_box()
        self.head = heading("Démarrage", "Lecture…", small_button("Relire", lambda: self.load()))
        lay.addWidget(self.head)
        lay.addSpacing(16)
        self.box = QVBoxLayout()
        self.box.setSpacing(0)
        lay.addLayout(self.box)
        note = label("Couper un programme ne le supprime pas. L'effet sur les FPS est faible, sauf s'il travaille pendant "
                     "que tu joues. Les applis du Microsoft Store se règlent dans Paramètres > Applications > Démarrage.",
                     "faint", wrap=True)
        note.setContentsMargins(0, 14, 0, 0)
        lay.addWidget(note)
        lay.addStretch()
        fill(self, inner)

    def load(self):
        def work():
            items = self.ctl.engine.startup_entries()
            for e in items:
                path = exe_path(e["command"]) or self.ctl.S.startup_file(e["hive"], e["value_name"])
                e["path"] = path
                e["title"] = self.ctl.S.file_description(path) or readable_name(e["name"], path)
                target = path
                if path.lower().endswith(".lnk"):     # raccourci : c'est le programme visé qui compte
                    target = QFileInfo(path).symLinkTarget().replace("/", "\\")
                e["missing"] = bool(re.match(r"[A-Za-z]:\\.*\.exe$", target, re.I)) and not self.ctl.S.file_exists(target)
            return items
        self.ctl.run(work, self._fill)

    def _fill(self, items):
        clear(self.box)
        if isinstance(items, Exception):
            self.head.desc_label.setText(f"Lecture impossible : {items}")
            return
        gone = sum(e["missing"] for e in items)
        on = sum(e["enabled"] and not e["missing"] for e in items)
        self.head.desc_label.setText("Aucun programme ne se lance avec Windows." if not on else
                                     f"{on} programme{'s se lancent' if on > 1 else ' se lance'} avec Windows, "
                                     f"sur {len(items) - gone}."
                                     + (f" {gone} introuvable{'s' if gone > 1 else ''}." if gone else ""))
        for e in sorted(items, key=lambda x: (x["missing"], not x["enabled"], x["title"].lower())):
            tg = StateToggle()
            tg.set_checked(e["enabled"])
            tg.setAccessibleName(e["title"])
            if e["hive"] == "HKLM" and not self.ctl.S.is_admin():
                tg.setEnabled(False)
            tg.wanted.connect(lambda want, en=e, t=tg: self._set(en, want, t))
            icon = "alert" if e["missing"] else "app"
            info = QFileInfo(e["path"])
            if info.exists():
                pm = self.provider.icon(info).pixmap(20, 20)
                if not pm.isNull():
                    icon = QLabel()
                    icon.setPixmap(pm)
                    icon.setFixedSize(20, 20)
            line = Line(e["title"], "Programme introuvable : sans doute désinstallé ou déplacé" if e["missing"]
                        else SOURCE.get(e["source"], e["source"]), tg, icon)
            line.setToolTip(f"<qt>{escape(e['command'] or e['path'])}</qt>")
            self.box.addWidget(line)

    def _set(self, entry, want, tg):
        tg.setEnabled(False)

        def done(res):
            ok, msg = res if not isinstance(res, Exception) else (False, str(res))
            self.ctl.say(msg, ok)
            self.ctl.all_read.emit()
            self.load()
        self.ctl.run(lambda: self.ctl.engine.set_startup(entry, want), done)


# ============================================================ réseau
class NetworkPage(QWidget):
    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        inner, lay = page_box()
        self.go = button("Mesurer ma connexion", "primary", "wifi")
        self.go.clicked.connect(self.measure)
        self.head = heading("Réseau", "Trouve d'où vient un problème : ta box ou Internet.", self.go)
        lay.addWidget(self.head)
        lay.addSpacing(18)
        self.results = QVBoxLayout()
        lay.addLayout(self.results)
        lay.addWidget(section("Ce qui marche vraiment", 22))
        for title, text in [
            ("Le câble plutôt que le Wi-Fi", "Le Wi-Fi fait varier le ping et perd des données, surtout loin de la box."),
            ("Pas de gros téléchargement pendant la partie", "Une mise à jour ou un film remplit la ligne et fait monter le "
             "ping de toute la maison."),
            ("Un serveur de jeu proche", "Le ping dépend surtout de la distance. Choisis la région la plus proche.")]:
            lay.addWidget(Line(title, text))
        note = label("Les réglages réseau de Windows qui circulent n'ont pas de gain prouvé : Jauge ne les applique pas.",
                     "faint", wrap=True)
        note.setContentsMargins(0, 14, 0, 0)
        lay.addWidget(note)
        lay.addStretch()
        fill(self, inner)

    def measure(self):
        self.go.setEnabled(False)
        self.go.setText("Mesure en cours…")

        def work():
            gw = network.gateway()
            return gw, (network.measure(gw, 20) if gw else None), network.measure("1.1.1.1", 20)

        def done(res):
            self.go.setEnabled(True)
            self.go.setText("Mesurer ma connexion")
            if isinstance(res, Exception):
                self.ctl.say(f"Mesure impossible : {res}", False)
                return
            self.show_result(*res)
        self.ctl.run(work, done)

    def show_result(self, gw, box, net):
        clear(self.results)
        block = QFrame()
        block.setObjectName("block")
        bl = QVBoxLayout(block)
        bl.setContentsMargins(24, 18, 24, 18)
        bl.setSpacing(12)
        row = QHBoxLayout()
        row.setSpacing(60)
        for name, r in (("Jusqu'à ta box", box), ("Jusqu'à Internet", net)):
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addWidget(label(name, "faint"))
            if r is None or r["avg"] is None:
                col.addWidget(label("Pas de réponse", "value"))
            else:
                h = QHBoxLayout()
                h.setSpacing(8)
                h.addWidget(label(f"{r['avg']:.0f}" if r["avg"] >= 1 else "< 1", "big"))
                u = label("ms", "faint")
                u.setContentsMargins(0, 0, 0, 12)
                h.addWidget(u, 0, Qt.AlignBottom)
                h.addStretch()
                col.addLayout(h)
                lost = "aucune perte" if not r["lost"] else f"{r['lost']} perdu{'s' if r['lost'] > 1 else ''} sur {r['sent']}"
                col.addWidget(label(f"Variation {r['jitter']:.1f} ms, ".replace(".", ",") + lost, "faint"))
            row.addLayout(col)
        row.addStretch()
        bl.addLayout(row)
        bl.addWidget(label(network.verdict(box, net), wrap=True))
        self.results.addWidget(block)


# ============================================================ réglages
class SettingsPage(QWidget):
    def __init__(self, ctl, cfg):
        super().__init__()
        inner, lay = page_box()
        lay.addWidget(heading("Réglages"))
        lay.addSpacing(12)
        auto = Toggle(cfg["auto_update"])
        auto.setAccessibleName("Mettre à jour automatiquement")
        auto.toggled.connect(lambda on: cfg.set("auto_update", on))
        lay.addWidget(Line("Mettre à jour automatiquement", "Sinon, Jauge demande avant d'installer une nouvelle version.",
                           auto))
        rp = small_button("Créer", lambda: ctl.make_restore_point(rp))
        lay.addWidget(Line("Point de restauration de Windows", "Une photo de Windows, pour revenir en arrière en cas de "
                           "gros problème.", rp))
        folder = small_button("Ouvrir", lambda: ctl.S.open_target(str(DATA_DIR)))
        lay.addWidget(Line("Dossier des données", "Tes mesures et la valeur d'avant de chaque réglage changé.", folder))
        lay.addWidget(Line("Version", "", label(VERSION, "muted")))
        self.pc = label("…", "muted")
        lay.addWidget(Line("Ce PC", "", self.pc))
        ctl.hardware.connect(self._pc)
        lay.addWidget(section("Ce que Jauge ne fait pas, et pourquoi", 26))
        for title, why in guides.REJECTED:
            lay.addWidget(Fold(title, label(why, "muted", wrap=True)))
        lay.addStretch()
        fill(self, inner)

    def _pc(self, hw):
        info = hw.get("info")
        if info:
            cpu = re.sub(r"\s+\d+-Core Processor|\(R\)|\(TM\)", "", (info.get("cpu") or "").strip())
            self.pc.setText(" · ".join(x for x in (cpu, (info.get("os") or "").replace("Microsoft ", ""),
                                                   f"build {info.get('build', '?')}") if x))
