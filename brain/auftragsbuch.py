"""Das Auftragsbuch: ein Stand fuer Chat und Web. Ueberlebt einen Neustart."""
from __future__ import annotations

import copy
import json
import os
import threading
import time
from dataclasses import asdict
from pathlib import Path

from verstehen import Etappe

OFFEN = ("plant", "wartet", "laeuft")
BEHALTEN = 50


class Auftragsbuch:
    def __init__(self, pfad: Path) -> None:
        self.pfad, self.lock = pfad, threading.RLock()
        self.auftraege: list[dict] = []
        if pfad.exists():
            try:
                self.auftraege = list(json.loads(pfad.read_text(encoding="utf-8"))["auftraege"])
            except (ValueError, KeyError, TypeError):
                os.replace(pfad, pfad.with_suffix(".kaputt"))
        for auftrag in self.auftraege:  # die Antwort des Modells kommt nach einem Neustart nicht mehr
            if auftrag["status"] == "plant":
                auftrag.update(status="abgebrochen", grund="Neustart beim Planen")

    def sichern(self) -> None:
        with self.lock:
            offen = [a for a in self.auftraege if a["status"] in OFFEN]
            zu = [a for a in self.auftraege if a["status"] not in OFFEN][-BEHALTEN:]
            self.auftraege = sorted(zu + offen, key=lambda a: a["nr"])
            self.pfad.parent.mkdir(parents=True, exist_ok=True)
            neu = self.pfad.with_suffix(".neu")
            neu.write_text(json.dumps({"auftraege": self.auftraege}, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(neu, self.pfad)

    def neu(self, text: str, von: str, weg: str, etappen: list[Etappe] | None) -> dict:
        """etappen=None: ein Modell plant noch."""
        with self.lock:
            auftrag = {"nr": max((a["nr"] for a in self.auftraege), default=0) + 1, "text": text, "von": von, "weg": weg,
                       "status": "plant", "grund": None, "seit": round(time.time()), "etappen": []}
            self.auftraege.append(auftrag)
            if etappen is not None:
                self.planen(auftrag, etappen)
            self.sichern()
            return auftrag

    def planen(self, auftrag: dict, etappen: list[Etappe]) -> None:
        auftrag["etappen"] = [{**asdict(e), "text": e.text(), "status": "offen", "ist": None, "basis": None,
                               "befehl": None, "runden": 0} for e in etappen]
        auftrag["status"] = "wartet"

    def aktuell(self) -> dict | None:
        """Der laufende, sonst der aelteste wartende Auftrag."""
        with self.lock:
            return next((a for status in ("laeuft", "wartet") for a in self.auftraege if a["status"] == status), None)

    def wartet_jemand(self) -> bool:
        return any(a["status"] == "wartet" for a in self.auftraege)

    def abbrechen(self, grund: str) -> int:
        with self.lock:
            offene = [a for a in self.auftraege if a["status"] in OFFEN]
            for auftrag in offene:
                auftrag.update(status="abgebrochen", grund=grund)
            self.sichern()
            return len(offene)

    def liste(self) -> list[dict]:
        with self.lock:
            return copy.deepcopy(self.auftraege)
