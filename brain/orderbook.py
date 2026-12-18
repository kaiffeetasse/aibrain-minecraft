"""Das Auftragsbuch: ein Stand fuer Chat und Web. Ueberlebt einen Neustart."""
from __future__ import annotations

import copy
import json
import os
import threading
import time
from dataclasses import asdict
from pathlib import Path

import todos as todo_labels
from understand import Etappe, titel

OFFEN = ("plant", "wartet", "laeuft")
BEHALTEN = 50


class Auftragsbuch:
    def __init__(self, pfad: Path) -> None:
        self.pfad, self.lock = pfad, threading.RLock()
        self.auftraege: list[dict] = []
        self.orte: list[dict] = []  # {name, von, server, pos, dim}. Jeder Spieler hat sein eigenes Zuhause
        self.truhen: list[dict] = []  # {pos, von, server, seit}: B20, freigegeben mit "ja", fuer die Oberflaeche
        self.server = ""  # Orte und "nochmal" gelten nur, wo sie gesagt wurden
        if pfad.exists():
            try:
                inhalt = json.loads(pfad.read_text(encoding="utf-8"))
                self.auftraege, self.orte = list(inhalt["auftraege"]), list(inhalt.get("orte", []))
                self.truhen = list(inhalt.get("truhen", []))
            except (ValueError, KeyError, TypeError):
                os.replace(pfad, pfad.with_suffix(".kaputt"))
        for auftrag in self.auftraege:  # die Antwort des Modells kommt nach einem Neustart nicht mehr
            if auftrag["status"] == "plant":
                auftrag.update(status="abgebrochen", grund="Restarted while planning")

    def sichern(self) -> None:
        with self.lock:
            for auftrag in self.auftraege:
                todo_labels.sync(auftrag)
            offen = [a for a in self.auftraege if a["status"] in OFFEN]
            zu = [a for a in self.auftraege if a["status"] not in OFFEN][-BEHALTEN:]
            self.auftraege = sorted(zu + offen, key=lambda a: a["nr"])
            self.pfad.parent.mkdir(parents=True, exist_ok=True)
            neu = self.pfad.with_suffix(".neu")
            neu.write_text(json.dumps({"auftraege": self.auftraege, "orte": self.orte, "truhen": self.truhen}, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(neu, self.pfad)

    def neu(self, text: str, von: str, weg: str, etappen: list[Etappe] | None,
            todos: list[dict] | None = None) -> dict:
        """etappen=None: ein Modell plant noch."""
        with self.lock:
            auftrag = {"nr": max((a["nr"] for a in self.auftraege), default=0) + 1, "text": text, "von": von, "weg": weg, "server": self.server,
                       "status": "plant", "grund": None, "seit": round(time.time()), "etappen": [], "todos": []}
            self.auftraege.append(auftrag)
            if etappen is not None:
                self.planen(auftrag, etappen, todos)
            self.sichern()
            return auftrag

    def planen(self, auftrag: dict, etappen: list[Etappe], todos: list[dict] | None = None) -> None:
        auftrag["titel"] = titel(etappen) or auftrag["text"]
        auftrag["etappen"] = [{**asdict(e), "text": e.text(), "status": "offen", "ist": None, "basis": None,
                               "befehl": None, "runden": 0} for e in etappen]
        auftrag["todos"] = todo_labels.bereinigen(todos, len(auftrag["etappen"])) if todos else []
        auftrag["status"] = "wartet"
        todo_labels.sync(auftrag)

    def todos_setzen(self, nummer: int, todos: list[dict], ersetzen: bool = False) -> bool:
        with self.lock:
            auftrag = next((a for a in self.auftraege if a["nr"] == nummer), None)
            if auftrag is None or (auftrag.get("todos") and not ersetzen):
                return False
            sauber = todo_labels.bereinigen(todos, len(auftrag.get("etappen", [])))
            if not sauber:
                return False
            auftrag["todos"] = sauber
            todo_labels.sync(auftrag)
            self.sichern()
            return True

    def aktuell(self) -> dict | None:
        """Der laufende, sonst der aelteste wartende Auftrag."""
        with self.lock:
            auftrag = next((a for status in ("laeuft", "wartet") for a in self.auftraege if a["status"] == status), None)
            if auftrag is not None:
                todo_labels.sync(auftrag)
            return auftrag

    def wartet_jemand(self) -> bool:
        return any(a["status"] == "wartet" for a in self.auftraege)

    def entfernen(self, nummer: int) -> None:
        """Drop a temporary order that was never accepted (for example a chat answer from the model)."""
        with self.lock:
            self.auftraege = [a for a in self.auftraege if a["nr"] != nummer]
            self.sichern()

    def abbrechen(self, grund: str, von: str | None = None) -> int:
        """von: nur die Auftraege dieses Spielers."""
        with self.lock:
            offene = [a for a in self.auftraege if a["status"] in OFFEN and von in (None, a["von"])]
            for auftrag in offene:
                auftrag.update(status="abgebrochen", grund=grund)
            self.sichern()
            return len(offene)

    def letzter(self, von: str) -> dict | None:
        """Der juengste Auftrag dieses Spielers, aus dem Etappen geworden sind."""
        with self.lock:
            return next((a for a in reversed(self.auftraege) if a["von"] == von and a["etappen"] and self._hier(a)), None)

    def _hier(self, eintrag: dict) -> bool:
        return eintrag.get("server", "") == self.server

    def merken(self, name: str, von: str, pos: list[int], dim: str) -> None:
        with self.lock:
            self.orte = [o for o in self.orte if (o["name"], o["von"]) != (name, von) or not self._hier(o)]
            self.orte.append({"name": name, "von": von, "server": self.server, "pos": pos, "dim": dim})
            self.sichern()

    def vergessen(self, name: str, von: str) -> bool:
        """Den eigenen Ort, sonst den gleichnamigen eines anderen."""
        with self.lock:
            treffer = sorted((o for o in self.orte if o["name"] == name and self._hier(o)), key=lambda o: o["von"] != von)[:1]
            self.orte = [o for o in self.orte if o not in treffer]
            self.sichern()
            return bool(treffer)

    def vergessen_genau(self, name: str, von: str) -> bool:
        """Aus der Oberflaeche: genau diesen Ort, egal wer fragt."""
        with self.lock:
            vorher = len(self.orte)
            self.orte = [o for o in self.orte if (o["name"], o["von"]) != (name, von) or not self._hier(o)]
            self.sichern()
            return len(self.orte) < vorher

    def ort_aendern(self, alt: tuple[str, str] | None, name: str, von: str, pos: list[int], dim: str) -> bool:
        """Aus der Oberflaeche: alt=None legt an, sonst wird dieser Ort ersetzt. False, wenn es alt nicht gibt."""
        with self.lock:
            if alt is not None:
                vorher = len(self.orte)
                self.orte = [o for o in self.orte if (o["name"], o["von"]) != alt or not self._hier(o)]
                if len(self.orte) == vorher:
                    return False
            self.merken(name, von, pos, dim)
            return True

    def freigegeben(self, pos: list[int], von: str) -> None:
        with self.lock:
            self.truhen = [t for t in self.truhen if t["pos"] != list(pos) or not self._hier(t)]
            self.truhen.append({"pos": list(pos), "von": von, "server": self.server, "seit": round(time.time())})
            self.sichern()

    def gesperrt(self, pos: list[int]) -> None:
        with self.lock:
            self.truhen = [t for t in self.truhen if t["pos"] != list(pos) or not self._hier(t)]
            self.sichern()

    def gedaechtnis(self) -> dict:
        """Was er auf diesem Server weiss, fuer die Oberflaeche."""
        with self.lock:
            return {"orte": [{k: o[k] for k in ("name", "von", "pos", "dim")} for o in self.orte if self._hier(o)],
                    "truhen": [{k: t[k] for k in ("pos", "von", "seit")} for t in self.truhen if self._hier(t)]}

    def orte_fuer(self, von: str) -> dict[str, list]:
        """Name -> [x, y, z, Dimension]. Bei gleichem Namen gilt der eigene Ort."""
        with self.lock:
            return {o["name"]: [*o["pos"], o["dim"]] for o in sorted(self.orte, key=lambda o: o["von"] == von) if self._hier(o)}

    def liste(self) -> list[dict]:
        with self.lock:
            for auftrag in self.auftraege:
                todo_labels.sync(auftrag)
            return copy.deepcopy(self.auftraege)
