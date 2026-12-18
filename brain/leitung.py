"""Verbindet die Agentenliste mit Minecraft und den Arbeitern. Die Oberflaeche fragt nur hier.

Jeder Agent hat seinen eigenen Arbeiter mit eigenem Auftragsbuch. Den Koerper gibt es einmal: Nur der Arbeiter des
aktiven Agenten darf ihn erreichen, alle anderen sehen ihn als weg. So haelt ein "stopp" an einen ruhenden Agenten
nie den an, der gerade spielt.
"""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable

from agenten import ROLLEN, Agenten, Belegt
from arbeiter import Arbeiter
from auftragsbuch import Auftragsbuch
from koerper import Abgelehnt, KoerperWeg
from spiel import Geht_nicht

GLEICHZEITIG = 1  # Schritt 1. Mehr braucht je Agent ein eigenes Minecraft, siehe ROADMAP


class _NurAktiv:
    """Der Koerper, aber nur fuer den aktiven Agenten."""

    def __init__(self, koerper, darf: Callable[[], bool]) -> None:
        self._koerper, self._darf = koerper, darf

    def __getattr__(self, name: str):
        methode = getattr(self._koerper, name)

        def nur_aktiv(*args, **kwargs):
            if not self._darf():
                raise KoerperWeg("Dieser Agent spielt gerade nicht")
            return methode(*args, **kwargs)
        return nur_aktiv


class _Vertreter:
    """Fuer die alten Wege der Oberflaeche ohne Agentennummer: der aktive Agent."""

    def __init__(self, leitung: "Leitung") -> None:
        self._leitung = leitung

    def stand(self) -> dict:
        arbeiter = self._leitung.aktiver()
        return arbeiter.stand() if arbeiter else {"koerper": False, "zustand": None, "auftraege": [], "protokoll": [],
                                                  "chefs": [], "modell": False, "spur": []}

    def hoere(self, text: str) -> None:
        if self._leitung.agenten.aktiv:
            self._leitung.auftrag(self._leitung.agenten.aktiv, text)

    def stopp(self) -> None:
        if self._leitung.agenten.aktiv:
            self._leitung.stopp(self._leitung.agenten.aktiv)

    def verlassen(self) -> None:
        if self._leitung.agenten.aktiv:
            self._leitung.verlassen(self._leitung.agenten.aktiv)


class Leitung:
    def __init__(self, agenten: Agenten, koerper, spiel=None, planer: Callable | None = None,
                 kosten: Callable[[], dict] | None = None) -> None:
        self.agenten, self.koerper, self.spiel, self.planer, self.kosten = agenten, koerper, spiel, planer, kosten
        self.lock = threading.RLock()
        self._arbeiter: dict[str, Arbeiter] = {}
        if spiel is not None and agenten.aktiv:
            try:
                spiel.name = agenten.finde(agenten.aktiv)["name"]  # nach einem Neustart kommt er so zurueck
            except Geht_nicht:
                pass

    def vertreter(self) -> _Vertreter:
        return _Vertreter(self)

    def arbeiter(self, nummer: str) -> Arbeiter:
        with self.lock:
            agent = self.agenten.finde(nummer)
            if nummer not in self._arbeiter:
                buch = Auftragsbuch(Path(agent["buch"]))
                koerper = _NurAktiv(self.koerper, lambda: self._spielt(nummer))
                self._arbeiter[nummer] = Arbeiter(koerper, buch, list(agent["chefs"]), self.planer)
            arbeiter = self._arbeiter[nummer]
            arbeiter.buch.server = agent["server"]
            return arbeiter

    def aktiver(self) -> Arbeiter | None:
        with self.lock:
            try:
                return self.arbeiter(self.agenten.aktiv) if self.agenten.aktiv else None
            except Geht_nicht:
                return None

    def _spielt(self, nummer: str) -> bool:
        """Er soll auf dem Server sein, auch wenn Minecraft gerade erst startet."""
        if self.agenten.aktiv != nummer:
            return False
        if self.spiel is None:
            return True  # im Labor gibt es nur ihn
        return bool(self.spiel.soll)

    def _stand(self, nummer: str) -> str:
        if self.agenten.aktiv != nummer:
            return "aus"
        if self.spiel is not None:
            return self.spiel.stand()["stand"]
        zustand = self.arbeiter(nummer).zustand
        return "drin" if zustand and zustand["imSpiel"] else "aus"

    # ---------------------------------------------------------------- fuer die Oberflaeche

    def uebersicht(self) -> dict:
        with self.lock:
            agenten = [{k: a[k] for k in ("id", "name", "server", "rolle", "chefs")} | {"stand": self._stand(a["id"])}
                       for a in self.agenten.liste()]
            return {"agenten": agenten, "aktiv": self.agenten.aktiv, "vorschlag": self.agenten.zuletzt(),
                    "rollen": list(ROLLEN), "gleichzeitig": GLEICHZEITIG, "beitreten": self.spiel is not None,
                    "konto": bool(self.spiel is not None and getattr(self.spiel, "konto", None))}

    def stand(self, nummer: str) -> dict:
        with self.lock:
            agent, arbeiter = self.agenten.finde(nummer), self.arbeiter(nummer)
            aktiv = self.agenten.aktiv == nummer
            spiel = self.spiel.stand() if aktiv and self.spiel is not None else None
            return {**arbeiter.stand(), "agent": {k: agent[k] for k in ("id", "name", "server", "rolle", "chefs")},
                    "aktiv": aktiv, "spiel": spiel, "stand": self._stand(nummer),
                    "gedaechtnis": {**arbeiter.buch.gedaechtnis(), "chefs": list(arbeiter.chefs)},
                    "kosten": self.kosten() if self.kosten and self.planer else None}

    def anlegen(self, daten, wechseln: bool = False) -> dict:
        with self.lock:
            self._frei(wechseln)
            agent = self.agenten.neu(daten)
            if self.spiel is not None:
                self.beitreten(agent["id"], wechseln=True)
            return agent

    def _frei(self, wechseln: bool, ausser: str | None = None) -> None:
        """Spielt ein anderer, hoert er nur auf, wenn der Mensch das so will."""
        aktiv = self.agenten.aktiv
        if aktiv and aktiv != ausser and self._spielt(aktiv) and self.spiel is not None:
            name = self.agenten.finde(aktiv)["name"]
            if not wechseln:
                raise Belegt(f"{name} spielt gerade. Es spielt immer nur einer, soll {name} aufhören?")
            self.verlassen(aktiv)

    def beitreten(self, nummer: str, wechseln: bool = False) -> None:
        with self.lock:
            if self.spiel is None:
                raise Geht_nicht("Hier startet jemand anders Minecraft, etwa das Labor.")
            agent = self.agenten.finde(nummer)
            if self._spielt(nummer):
                return
            self._frei(wechseln, nummer)
            self.spiel.name = agent["name"]
            self.agenten.setze_aktiv(nummer)
            self.arbeiter(nummer)
            self.spiel.beitreten(agent["server"])

    def verlassen(self, nummer: str) -> None:
        with self.lock:
            self.agenten.finde(nummer)
            if self.agenten.aktiv != nummer:
                return
            self.arbeiter(nummer).verlassen()
            if self.spiel is not None:
                self.spiel.verlassen()

    def aendern(self, nummer: str, daten) -> dict:
        with self.lock:
            alt = self.agenten.finde(nummer)
            if self._spielt(nummer) and isinstance(daten, dict) and \
                    (str(daten.get("name", "")).strip(), str(daten.get("server", "")).strip()) != (alt["name"], alt["server"]):
                raise Geht_nicht("Name und Server ändern geht erst, wenn er den Server verlassen hat.")
            agent = self.agenten.aendern(nummer, daten)
            if nummer in self._arbeiter:
                self._arbeiter[nummer].chefs[:] = agent["chefs"]
            return agent

    def loeschen(self, nummer: str) -> None:
        with self.lock:
            if self._spielt(nummer):
                raise Geht_nicht("Er spielt gerade. Erst den Server verlassen, dann löschen.")
            self.agenten.loeschen(nummer)
            self._arbeiter.pop(nummer, None)

    def auftrag(self, nummer: str, text: str) -> None:
        self.arbeiter(nummer).hoere(text)

    def stopp(self, nummer: str) -> None:
        self.arbeiter(nummer).stopp()

    def vergessen(self, nummer: str, name: str, von: str) -> None:
        if not self.arbeiter(nummer).buch.vergessen_genau(name, von):
            raise Geht_nicht("Diesen Ort kennt er nicht.")

    def zuruecknehmen(self, nummer: str, pos: list[int]) -> None:
        """Die Truhe sperrt der Koerper. Darum geht das nur, solange dieser Agent spielt."""
        arbeiter = self.arbeiter(nummer)
        try:
            arbeiter.koerper.freigeben(pos, False)
        except KoerperWeg:
            raise Geht_nicht("Das geht nur, während er auf dem Server ist.") from None
        except Abgelehnt as fehler:
            raise Geht_nicht(str(fehler)) from None
        arbeiter.buch.gesperrt(pos)

    def mitspielen(self, name: str, server: str, chefs: list[str]) -> None:
        """scripts/mitspielen.py und BLOCKMATE_BEITRETEN: derselbe Name wird wiederverwendet."""
        with self.lock:
            daten = {"name": name, "server": server, "chefs": chefs}
            agent = next((a for a in self.agenten.liste() if a["name"].lower() == name.lower()), None)
            if agent is None:
                agent = self.agenten.neu(daten)
            else:
                self.verlassen(agent["id"])
                agent = self.agenten.aendern(agent["id"], {**agent, **daten})
                if agent["id"] in self._arbeiter:
                    self._arbeiter[agent["id"]].chefs[:] = agent["chefs"]
            self.beitreten(agent["id"], wechseln=True)

    # ---------------------------------------------------------------- Takt

    def schritt(self) -> None:
        arbeiter = self.aktiver()
        if arbeiter is not None:
            arbeiter.schritt()
        if self.spiel is not None:
            self.spiel.takt(bool(arbeiter and arbeiter.zustand and arbeiter.zustand["imSpiel"]))
