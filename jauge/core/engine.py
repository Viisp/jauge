"""Applique, vérifie et annule les optimisations. Garde l'état d'avant de chaque réglage changé par Jauge.

Activer : compatibilité -> lecture -> photo de l'état d'avant enregistrée -> écriture -> relecture.
          Si la relecture ne montre pas le réglage appliqué, l'état d'avant est remis et c'est un échec.
Désactiver : si Jauge a une photo d'avant, il la remet telle quelle ; sinon il écrit la valeur neutre de
          Windows (ou refuse quand il n'en existe pas). Puis relecture pour vérifier.
"""
import json
import os
from pathlib import Path

from . import startup as startup_mod
from .tweaks import ALL, BY_ID


class Engine:
    def __init__(self, S, state_path):
        self.S = S
        self.path = Path(state_path)
        self.state = {"tweaks": {}, "startup": {}}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self.state.update(data)
        except (OSError, ValueError):
            pass

    def _save(self):
        tmp = self.path.with_suffix(".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps(self.state, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            pass

    # ---------- lecture ----------
    def status(self, t):
        """{ok, on, pending, reason, note, by_app}. ok=False : réglage indisponible ici (reason dit pourquoi)."""
        try:
            reason = t.check(self.S)
            if reason:
                return {"ok": False, "on": False, "pending": False, "reason": reason, "note": "", "by_app": False}
            snap = t.read(self.S)
            on = t.is_on(snap)
            return {"ok": True, "on": on, "pending": bool(t.restart and t.pending(self.S, snap)), "reason": "",
                    "note": t.note(self.S, snap), "by_app": t.id in self.state["tweaks"]}
        except Exception as e:
            return {"ok": False, "on": False, "pending": False, "reason": f"Lecture impossible : {e}", "note": "",
                    "by_app": False}

    def needs_admin(self, t):
        return t.admin and not self.S.is_admin()

    # ---------- écriture ----------
    def set(self, t, want):
        """Renvoie (réussi, message clair)."""
        if self.needs_admin(t):
            return False, "Il faut lancer Jauge en administrateur pour changer ce réglage."
        try:
            reason = t.check(self.S)
        except Exception as e:
            reason = f"vérification impossible ({e})"
        if reason:
            return False, reason
        return self._apply(t) if want else self._revert(t)

    def _apply(self, t):
        S = self.S
        before = t.read(S)
        if t.is_on(before):
            return True, f"{t.name} : déjà actif, rien à changer."
        self.state["tweaks"][t.id] = {"before": before}
        self._save()                                  # la photo d'avant est sur le disque AVANT d'écrire
        try:
            t.turn_on(S)
            after = t.read(S)
            if not t.is_on(after):
                raise RuntimeError("Windows n'a pas pris la modification en compte")
        except Exception as e:
            try:
                t.put_back(S, before)
            except Exception:
                pass
            self.state["tweaks"].pop(t.id, None)
            self._save()
            return False, f"{t.name} : échec ({e}). Le réglage d'origine a été remis."
        msg = f"{t.name} : activé et vérifié."
        if t.restart:
            msg += " Redémarre le PC pour qu'il prenne effet."
        return True, msg

    def _revert(self, t):
        S = self.S
        now = t.read(S)
        if not t.is_on(now):
            self.state["tweaks"].pop(t.id, None)
            self._save()
            return True, f"{t.name} : déjà désactivé."
        saved = self.state["tweaks"].get(t.id)
        try:
            if saved is not None and not t.is_on(saved["before"]):
                t.put_back(S, saved["before"])
                how = "remis comme avant"
            else:
                if t.turn_off(S, now) is False:
                    return False, t.no_off
                how = "désactivé"
            after = t.read(S)
            if t.is_on(after):
                raise RuntimeError("le réglage est toujours actif")
        except Exception as e:
            return False, f"{t.name} : la restauration n'a pas fonctionné ({e})."
        self.state["tweaks"].pop(t.id, None)
        self._save()
        msg = f"{t.name} : {how} et vérifié."
        if t.restart:
            msg += " Redémarre le PC pour qu'il prenne effet."
        return True, msg

    # ---------- démarrage ----------
    def startup_entries(self):
        return startup_mod.entries(self.S)

    def set_startup(self, entry, on):
        if entry["hive"] == "HKLM" and not self.S.is_admin():
            return False, "Il faut lancer Jauge en administrateur pour changer ce programme."
        first = entry["key"] not in self.state["startup"]
        if first:
            self.state["startup"][entry["key"]] = entry["enabled"]
            self._save()
        ok, msg = startup_mod.set_enabled(self.S, entry, on)
        if not ok and first:
            self.state["startup"].pop(entry["key"], None)
        elif ok and self.state["startup"].get(entry["key"]) == on:
            self.state["startup"].pop(entry["key"], None)     # revenu à son état d'origine
        self._save()
        return ok, msg

    # ---------- tout remettre ----------
    def changed(self):
        return [BY_ID[i] for i in self.state["tweaks"] if i in BY_ID], dict(self.state["startup"])

    def restore_all(self):
        """Remet tout ce que Jauge a changé. Renvoie [(réussi, message)]."""
        results = []
        tweaks, starts = self.changed()
        for t in tweaks:
            results.append(self.set(t, False))
        if starts:
            by_key = {e["key"]: e for e in self.startup_entries()}
            for key, was in starts.items():
                e = by_key.get(key)
                if e is None:
                    self.state["startup"].pop(key, None)
                    continue
                results.append(self.set_startup(e, was))
            self._save()
        return results


def all_tweaks():
    return list(ALL)
