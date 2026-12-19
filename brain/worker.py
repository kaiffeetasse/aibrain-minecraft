"""Arbeitet das Auftragsbuch ab: hoert zu, gibt dem Koerper Befehle und misst, ob etwas passiert ist.

schritt() laeuft einmal je Sekunde. Haken setzt nur die Messung aus /zustand, nie eine Meldung des Koerpers.
"""
from __future__ import annotations

import json
import math
import queue
import re
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass, fields, replace
from typing import Callable

from orderbook import Auftragsbuch
from body_client import Abgelehnt, KoerperWeg
from plans import Plans
from telemetry import Spuren
import todos as todo_labels
from tools import Werkzeuge
from understand import DIMENSIONEN, HOECHSTENS, KANN, Etappe, Verstanden, bestand, verstehe, wort
from verlauf import Verlauf
import plan_search
from plan_search import ist_bauwunsch, lokale_wahl

RUNDEN = 3             # so oft darf eine Etappe ohne messbare Aenderung neu starten
STILL = 180            # Sekunden ohne Bewegung und ohne neues Inventar. Ein Ofen braucht 10 je Barren
OHNE_ZUWACHS = 900     # Sekunden ohne neues Inventar, auch wenn er herumlaeuft
OHNE_ZIEL = 3600       # Sekunden, in denen das Gesuchte nicht mehr wird, egal was sonst passiert
ZUSAGE = "On it: "  # die Seite blendet diese Meldung aus, der Plan steht dort schon als Karte
ENDLOS = ("folgen", "warten", "schuetzen")
HALTEN = 2             # B2: Bloecke, so weit darf er beim Warten von seiner Stelle weg sein
SPRUNG, TEMPO = 16, 8  # Bloecke, dazu je Sekunde. Weiter kommt er zwischen zwei Blicken nur durch Tod oder ein Portal
NICHT_IM_SPIEL = "I am not in the game right now."
PLAETZE, STAPEL = 36, 64  # B4.1: Inventar ohne Ruestung und zweite Hand
SPUR, SCHRITT = 300, 4    # Punkte auf der Karte, und so viele Bloecke liegen mindestens dazwischen
RESERVE = 2               # Plaetze frei fuer Setzlinge, Stoecke und was sonst beim Sammeln anfaellt


@dataclass
class Vorschlag:
    """B12, B20: gezeigt oder gefragt, gilt nur nach "ja" vom selben Spieler."""
    text: str
    etappen: list[Etappe]
    zeit: float
    nein: str                       # Antwort auf "nein"
    truhe: list[int] | None = None  # B20: diese Truhe wird mit dem Ja freigegeben
VORSCHLAG = 300        # Sekunden, so lange gilt eine Frage wie ein gezeigter Bauplan. Danach zaehlt ein "ja" nicht mehr
ABSTAND = 2            # Bloecke zwischen Spieler und der Westseite des Bauplans
BAUSTOFFE = {"planks": "planks", "log": "logs", "cobblestone": "cobblestone", "glass_pane": "glass panes",
             "door": "doors", "torch": "torches"}


class Arbeiter:
    def __init__(self, koerper, buch: Auftragsbuch, chefs: list[str], planer: Callable | None = None,
                 uhr: Callable[[], float] = time.monotonic, spuren: Spuren | None = None,
                 sucher: Callable | None = None, plans: Plans | None = None,
                 agent: Callable | None = None, agent_force: bool = False,
                 agent_timeout: float = 120.0, beschreiber: Callable | None = None) -> None:
        self.koerper, self.buch, self.chefs, self.planer, self.uhr = koerper, buch, chefs, planer, uhr
        self.spuren, self.sucher, self.plans = spuren, sucher, plans
        self.agent, self.agent_force, self.agent_timeout = agent, agent_force, agent_timeout
        self.beschreiber = beschreiber
        self.lock = threading.RLock()
        self.zustand: dict | None = None
        self.katalog: dict[str, list[str]] = {}
        self.protokoll: deque[dict] = deque(maxlen=200)
        self.spur: deque[list] = deque(maxlen=SPUR)  # [x, z, Dimension] fuer die Karte der Oberflaeche
        self.geplant: queue.Queue = queue.Queue()
        self.gecacht: set[int] = set()
        self.bau_ergebnisse: queue.Queue = queue.Queue()
        self.agent_nr = 0
        self.agent_events: dict[int, threading.Event] = {}
        self.agent_starts: dict[int, float] = {}
        self.agent_fertig: queue.Queue = queue.Queue()
        self.agent_plaene: dict[str, list[str]] = {}
        self.todo_ergebnisse: queue.Queue = queue.Queue()
        self.verlauf = Verlauf()
        self.start, self.seit = None, 0
        self.offen: dict[str, str] = {}      # Spieler -> Satz mit Luecke, nach einer Rueckfrage
        self.plan_offen: dict[str, str] = {}  # Spieler -> Bauwunsch, nach einer Rueckfrage zur Planauswahl
        self.suche: dict[str, int] = {}
        self.suche_nr = 0
        self.vorschlaege: dict[str, Vorschlag] = {}  # Spieler -> Bauplan oder Frage, wartet aufs Ja
        self.abgewiesen: set[str] = set()
        self.geblickt, self.gestorben = uhr(), -math.inf  # wann zuletzt
        self._ruhe()

    # ---------------------------------------------------------------- Takt

    def schritt(self) -> None:
        with self.lock:
            try:
                vorher, self.zustand = self.zustand, self.koerper.zustand()
                if self._tot(vorher, self.zustand, self.uhr() - self.geblickt):
                    self.gestorben = self.uhr()
                self.geblickt = self.uhr()
                self._spuren()
                if not self.katalog:
                    self.katalog = self.koerper.gegenstaende()
                self._zuhoeren()
                self._geplantes()
                self._bauplaene_fertig()
                self._agent_fertig()
                self._todos_fertig()
                if self.zustand["imSpiel"]:
                    self._arbeiten()
                else:
                    self._ruhe()
            except KoerperWeg:
                self.zustand = None
                self._ruhe()

    @staticmethod
    def _tot(vorher: dict | None, jetzt: dict, sekunden: float) -> bool:
        if not vorher or not vorher["imSpiel"] or not jetzt["imSpiel"]:
            return False
        return jetzt["leben"] <= 0 or math.dist(vorher["pos"], jetzt["pos"]) > SPRUNG + TEMPO * sekunden

    def _spuren(self) -> None:
        if not self.zustand["imSpiel"]:
            return
        punkt = [round(self.zustand["pos"][0]), round(self.zustand["pos"][2]), self.zustand["dimension"]]
        letzter = self.spur[-1] if self.spur else None
        if letzter is None or letzter[2] != punkt[2] or math.dist(letzter[:2], punkt[:2]) >= SCHRITT:
            self.spur.append(punkt)

    def _ruhe(self) -> None:
        """Ab jetzt neu messen, wie lange sich nichts tut."""
        self.bild = self._bild()
        self.bewegt = self.zuwachs = self.naeher = self.uhr()

    def _bild(self) -> tuple | None:
        if not self.zustand or not self.zustand["imSpiel"]:
            return None
        return (self.zustand["inventar"], [round(zahl / 3) for zahl in self.zustand["pos"]], self.zustand["dimension"])

    # ---------------------------------------------------------------- Reden

    def _zuhoeren(self) -> None:
        post = self.koerper.ereignisse(self.seit)
        if self.start is None:  # was vor dem Start gesagt wurde, ist kein Auftrag mehr
            self.start, self.seit = post["start"], post["naechstes"]
            return
        if post["start"] != self.start:  # Minecraft neu gestartet, die Zaehlung beginnt von vorn
            self.start, self.seit = post["start"], 0
            post = self.koerper.ereignisse(0)
        self.seit = post["naechstes"]
        for zeile in post["ereignisse"]:
            text = zeile["text"]
            if not zeile["fluestern"] and not self._angesprochen(text) and \
                    zeile["von"].lower() not in (chef.lower() for chef in self.chefs):
                continue  # offener Chat: Chefs brauchen den Namen nicht, alle anderen schon
            self._hoere(text, zeile["von"], "chat")

    def _angesprochen(self, text: str) -> re.Match | None:
        """"Blockmate, ..." oder "@Blockmate: ..." am Anfang."""
        name = (self.zustand or {}).get("name")
        return re.match(rf"\s*@?{re.escape(name)}\b[\s,:!]*", text, re.IGNORECASE) if name else None

    def hoere(self, text: str, weg: str = "web") -> None:
        """Aus dem Web spricht der erste freigegebene Spieler."""
        with self.lock:
            self._hoere(text, self.chefs[0] if self.chefs else "Web", weg)

    def _hoere(self, text: str, von: str, weg: str) -> None:
        start = self.uhr()
        angesprochen = self._angesprochen(text)  # ob offen, gefluestert oder im Browser: der Name gehoert nicht zum Auftrag
        self._notiz(von, text.strip()[:300])  # so, wie er es gesagt hat
        text = (text[angesprochen.end():] if angesprochen else text).strip()[:300]
        if weg == "chat" and von.lower() not in (chef.lower() for chef in self.chefs):
            if von not in self.abgewiesen:
                self.abgewiesen.add(von)
                self._sag("I only take orders from approved players.", von, weg)
            self._metrik("rule", start)
            return
        verlauf = self.verlauf.fuer(von)
        self.verlauf.add(von, "user", text)
        luecke = self.offen.pop(von, "")
        # Wen er sieht, zuletzt: dort steht der Name so, wie der Koerper ihn braucht.
        bekannte = [*self.chefs, *((self.zustand or {}).get("spieler") or {})]
        wissen = {"inventar": (self.zustand or {}).get("inventar"), "orte": self.buch.orte_fuer(von)}
        verstanden = verstehe(text, von, self.katalog, bekannte, **wissen)
        if luecke and verstanden.art == "unklar":
            ergaenzt = verstehe(luecke.format(text.strip(" .!")), von, self.katalog, bekannte, **wissen)
            if ergaenzt.art != "unklar" or ergaenzt.offen or ergaenzt.antwort != KANN:
                verstanden = ergaenzt
        if verstanden.art != "stopp":
            self._agent_abbrechen()  # ein neuer Satz/Auftrag beendet die laufende Agentensitzung
        if verstanden.art != "ja":
            self.agent_plaene.pop(von, None)
        vorschlag = self.vorschlaege.pop(von, None)  # jeder neue Satz beantwortet ihn, nur "ja" gilt
        geplant = False
        if von in self.plan_offen and verstanden.art not in ("stopp", "status", "ja", "nein", "nochmal", "weiter", "menge"):
            basis = self.plan_offen.pop(von)
            # Nur eine kurze Antwort wie "mittelalterlich" gehoert zur Suche. Alles andere ist ein neuer Wunsch.
            if verstanden.art == "unklar" and len(text.split()) <= 3 and not ist_bauwunsch(text):
                self._suche_bauplan(f"{basis} {text}".strip(), von, weg)
                self._metrik("rule", start)
                return
        if self.agent_force and self.agent and verstanden.art != "stopp" and self._im_spiel() \
                and len(text) > 3 and not text.isdigit():
            self._unbekannt(text, "agent")
            self._agent_starten(text, von, weg, start, verlauf)
            return
        if vorschlag and verstanden.art in ("stopp", "nein") and self.buch.aktuell() is None:
            self._sag(vorschlag.nein, von, weg)
        elif verstanden.art == "stopp":
            self._stopp(von, weg)
        elif verstanden.art in ("ja", "nein"):
            if vorschlag and verstanden.art == "ja" and self.uhr() - vorschlag.zeit <= VORSCHLAG:
                self._zusage(vorschlag, von, weg)
            else:
                self._sag("OK." if verstanden.art == "nein" else
                          "Yes to what? I did not suggest anything." if not vorschlag else
                          "That was too long ago. Please say it again.", von, weg)
        elif verstanden.art == "status":
            self._sag(self.bericht(), von, weg)
        elif verstanden.art == "frage":
            self.offen[von] = verstanden.offen
            self._sag(verstanden.antwort, von, weg)
        elif verstanden.art == "unklar" and verstanden.antwort != KANN:
            if verstanden.offen:
                self.offen[von] = verstanden.offen
            self._sag(verstanden.antwort, von, weg)
        elif verstanden.art in ("truhe_inhalt", "truhe_sortieren"):
            self._truhe_sehen(text, verstanden, von, weg)
        elif verstanden.art in ANTWORTEN:
            self._sag(ANTWORTEN[verstanden.art](self, verstanden, von), von, weg)
        elif self.zustand is None or not self.katalog:
            self._sag("I am not on a server. Use \"Join\" in the browser.", von, weg)
        elif verstanden.art in ("nochmal", "weiter", "menge"):
            self._wieder(verstanden, von, weg)
        elif verstanden.art == "auftrag":
            self._annehmen(text, von, weg, verstanden.etappen, verstanden.ersetzt)
        elif verstanden.art == "bauen":
            self._vorschlagen(text, verstanden, von, weg)
        elif verstanden.art == "truhe":
            self._truhe(text, verstanden, von, weg)
        elif ist_bauwunsch(text) and (lokal := self._lokaler_bauplan(text)):
            self._vorschlagen(text, Verstanden("bauen", was=lokal["name"]), von, weg,
                              hinweis=f"library: {lokal.get('titel', lokal['name'])}")
        elif self.sucher and ist_bauwunsch(text):
            self._suche_bauplan(text, von, weg)
        elif len(text) > 3 and not text.isdigit() and self.plans is not None and (
                gecacht := self.plans.holen_mit_todos(text, self.katalog, (self.zustand or {}).get("inventar") or {})):
            geplant = True
            self._unbekannt(text, "cache")
            auftrag = self.buch.neu(text, von, weg, None)
            self.gecacht.add(auftrag["nr"])
            self.geplant.put((auftrag["nr"], gecacht[0], gecacht[1], gecacht[2]))
            self._metrik("cache", start, tokens=0, cache_hit=True, model=None)
        elif self.agent and len(text) > 3 and not text.isdigit() and self._im_spiel():
            geplant = True
            self._unbekannt(text, "agent")
            self._agent_starten(text, von, weg, start, verlauf)
        elif self.planer and len(text) > 3 and not text.isdigit():
            geplant = True
            self._unbekannt(text, "planner")
            auftrag = self.buch.neu(text, von, weg, None)
            self.planer(text, self.katalog, self.zustand or {},
                        lambda etappen, antwort, todos=None, nr=auftrag["nr"]:
                            self.geplant.put((nr, etappen, antwort, todos or [])))
        else:
            if verstanden.art == "unklar" and verstanden.antwort == KANN:
                self._unbekannt(text, "none")
            self._sag("I don't understand that. " + verstanden.antwort, von, weg)
        if not geplant:
            self._metrik("rule", start)

    def _metrik(self, route: str, start: float, **werte) -> None:
        if self.spuren is not None:
            self.spuren.metrik(route=route, ms=(self.uhr() - start) * 1000, **werte)

    def _unbekannt(self, text: str, route: str) -> None:
        if self.spuren is not None:
            self.spuren.unbekannt(text, route)

    # ---------------------------------------------------------------- Agent

    def _agent_starten(self, text: str, von: str, weg: str, start: float | None = None,
                       verlauf: list[dict] | None = None) -> None:
        if not self.agent:
            return
        self._agent_abbrechen()
        self.agent_nr += 1
        nr = self.agent_nr
        abbruch = threading.Event()
        self.agent_events[nr] = abbruch
        self.agent_starts[nr] = self.uhr() if start is None else start
        werkzeuge = Werkzeuge(self, von, weg, text, abbruch, timeout=self.agent_timeout, verlauf=verlauf)

        def spur(zeile: dict) -> None:
            self._agent_spur(zeile)

        def arbeit() -> None:
            try:
                ergebnis = self.agent(text, werkzeuge, abbruch, spur, self.agent_timeout)
            except Exception as fehler:
                print(f"[agent] {type(fehler).__name__}: {fehler}", file=sys.stderr, flush=True)
                ergebnis = {"antwort": "Something went wrong while planning.", "ok": False, "info": {}, "trace": []}
            if not isinstance(ergebnis, dict):
                ergebnis = {"antwort": str(ergebnis or ""), "ok": False, "info": {}, "trace": []}
            self.agent_fertig.put((nr, von, weg, ergebnis))

        threading.Thread(target=arbeit, daemon=True).start()

    def _agent_abbrechen(self) -> None:
        for ereignis in list(self.agent_events.values()):
            ereignis.set()

    def _agent_spur(self, zeile: dict) -> None:
        with self.lock:
            text = json.dumps(zeile, ensure_ascii=False, separators=(",", ":"))[:300]
            self._notiz("Blockmate", f"Agent: {text}")

    def _agent_fertig(self) -> None:
        while not self.agent_fertig.empty():
            nr, von, weg, ergebnis = self.agent_fertig.get()
            ereignis = self.agent_events.pop(nr, None)
            start = self.agent_starts.pop(nr, None)
            info = ergebnis.get("info") if isinstance(ergebnis.get("info"), dict) else {}
            if self.spuren is not None:
                ms = (self.uhr() - start) * 1000 if start is not None else 0.0
                self.spuren.metrik(route="agent", ms=ms, tokens=info.get("tokens", 0),
                                   usd=info.get("usd", 0.0), cache_hit=False, model=info.get("model"))
            if nr != self.agent_nr or (ereignis is not None and ereignis.is_set()):
                continue
            if info:
                self._notiz("Blockmate", f"Agent: {info.get('steps', 0)} steps, "
                                         f"{info.get('tokens', 0)} tokens, model {info.get('model')}")
            antwort = str(ergebnis.get("antwort") or "").strip()
            if antwort:
                self._sag(antwort, von, weg)

    # ---------------------------------------------------------------- Schnittstelle fuer Werkzeuge

    def agent_snapshot(self, von: str = "") -> dict:
        with self.lock:
            z = self.zustand
            if not z or not z.get("imSpiel"):
                return {"in_game": False}
            spieler = z.get("spieler") or {}
            namen = sorted({*self.chefs, *spieler}, key=len, reverse=True)

            def ohne_namen(wert: str) -> str:
                for name in namen:
                    if name:
                        wert = re.sub(rf"\b{re.escape(name)}\b", "Player", wert, flags=re.IGNORECASE)
                return wert

            auftrag = self.buch.aktuell()
            aktiv = None
            if auftrag:
                etappe = next((e for e in auftrag.get("etappen", []) if e.get("status") != "fertig"), None)
                aktiv = {"title": ohne_namen(auftrag.get("titel") or auftrag.get("text", "")),
                         "status": auftrag.get("status")}
                if etappe:
                    aktiv["stage"] = ohne_namen(etappe.get("text", ""))
                    if etappe.get("art") in ("holen", "bringen"):
                        aktiv["progress"] = [etappe.get("ist") or 0, etappe.get("anzahl") or 0]
            inventar = {name: int(zahl) for name, zahl in sorted((z.get("inventar") or {}).items())
                        if isinstance(zahl, (int, float)) and zahl > 0}
            orte = self.buch.orte_fuer(von) if von else {}
            truhen = self.buch.gedaechtnis().get("truhen", []) if von else []
            return {"in_game": True, "position": [round(float(x)) for x in z.get("pos", [])],
                    "health": z.get("leben"), "food": z.get("hunger"), "dimension": z.get("dimension"),
                    "inventory": inventar, "active_order": aktiv, "players_visible": len(spieler),
                    "player_visible": von in spieler if von else False,
                    "player_position": list(spieler[von]) if von in spieler else None,
                    "places": sorted(orte), "chests": [list(t["pos"]) for t in truhen],
                    "food_score": z.get("essen"), "stumps": int(z.get("stuempfe") or 0)}

    def agent_katalog(self) -> dict:
        with self.lock:
            return {name: list(werte) for name, werte in self.katalog.items()}

    def agent_orte(self, von: str) -> dict:
        with self.lock:
            return self.buch.orte_fuer(von)

    def agent_spieler(self) -> list[str]:
        with self.lock:
            z = self.zustand or {}
            return sorted({*self.chefs, *((z.get("spieler") or {}).keys())})

    def agent_starte(self, text: str, von: str, weg: str, etappen: list[Etappe]) -> int:
        with self.lock:
            if not self._im_spiel():
                raise ValueError("not in the game right now")
            return self._annehmen(text, von, weg, etappen)["nr"]

    def agent_warte(self, nr: int, timeout: float, abbruch: threading.Event | None = None,
                    endlos: bool = False) -> dict:
        ende = time.monotonic() + max(0.0, float(timeout))
        while True:
            if abbruch is not None and abbruch.is_set():
                with self.lock:
                    auftrag = next((a for a in self.buch.auftraege if a["nr"] == nr), None)
                    if auftrag and auftrag["status"] in ("plant", "wartet", "laeuft"):
                        auftrag.update(status="abgebrochen", grund="Agent session stopped")
                        self.buch.sichern()
                        if self.buch.aktuell() is None:
                            self._anhalten()
                return {"status": "abgebrochen", "grund": "stopped"}
            with self.lock:
                auftrag = next((a for a in self.buch.auftraege if a["nr"] == nr), None)
                if auftrag is None:
                    return {"status": "abgebrochen", "grund": "order disappeared"}
                if endlos and auftrag["status"] == "laeuft":
                    etappe = next((e for e in auftrag.get("etappen", []) if e.get("status") == "laeuft"), None)
                    if etappe and etappe.get("befehl"):
                        koerper = (self.zustand or {}).get("auftrag") or {}
                        if koerper.get("id") == etappe["befehl"]:
                            stand = koerper.get("status")
                            if stand == "laeuft" or (etappe.get("art") == "warten" and stand == "fertig"):
                                return {"status": "fertig", "grund": None}
                            if stand == "fehler":
                                return {"status": "gescheitert", "grund": koerper.get("grund") or "body error"}
                            if stand != "laeuft" and etappe.get("art") != "warten":
                                return {"status": "gescheitert", "grund": f"I lost {etappe.get('ziel') or 'target'}."}
                if auftrag["status"] not in ("plant", "wartet", "laeuft"):
                    return {"status": auftrag["status"], "grund": auftrag.get("grund")}
            if time.monotonic() >= ende:
                with self.lock:
                    auftrag = next((a for a in self.buch.auftraege if a["nr"] == nr), None)
                    if auftrag and auftrag["status"] in ("plant", "wartet", "laeuft"):
                        auftrag.update(status="abgebrochen", grund=f"tool timed out after {float(timeout):g} s")
                        self.buch.sichern()
                        if self.buch.aktuell() is None:
                            self._anhalten()
                return {"status": "timeout", "grund": f"timed out after {float(timeout):g} s"}
            time.sleep(0.05)

    def agent_merken(self, name: str, von: str) -> bool:
        with self.lock:
            if not self._im_spiel():
                return False
            self._merken(Verstanden("merken", was=name), von)
            return True

    def agent_vergessen(self, name: str, von: str) -> bool:
        with self.lock:
            return self.buch.vergessen(name, von)

    def agent_bauplan(self, people: int, holz: str, von: str, weg: str, text: str) -> dict:
        with self.lock:
            if not self._im_spiel():
                return {"ok": False, "done": True, "delta": 0, "reason": "not in the game right now"}
            verstanden = Verstanden("bauen", was=f"for_{people}", anzahl=people, holz=holz)
            if self._vorschlagen(text, verstanden, von, weg):
                return {"ok": True, "done": False, "delta": 0, "reason": "plan shown; waiting for yes"}
            return {"ok": False, "done": True, "delta": 0, "reason": "could not prepare a building plan"}

    def agent_truhe(self, item: str, count: int, von: str, weg: str, text: str) -> dict:
        with self.lock:
            verstanden = Verstanden("truhe", etappen=[Etappe("truhe", was=item, anzahl=count),
                                                        Etappe("bringen", was=item, anzahl=count, ziel=von)])
            return self._truhe(text, verstanden, von, weg)

    def agent_stopp(self, von: str, weg: str) -> None:
        with self.lock:
            self._stopp(von, weg)

    def agent_plan(self, todos: list[str], von: str) -> bool:
        with self.lock:
            sauber = todo_labels.bereinigen([{"text": text} for text in todos], 0)
            if not sauber:
                return False
            self.agent_plaene[von] = [todo["text"] for todo in sauber]
            return True

    def _agent_aktiv(self) -> bool:
        return any(not ereignis.is_set() for ereignis in self.agent_events.values())

    def _todos_anfragen(self, auftrag: dict) -> None:
        if not self.beschreiber or not auftrag.get("etappen"):
            return
        satz, nr, anzahl = auftrag["text"], auftrag["nr"], len(auftrag["etappen"])
        stufen = todo_labels.stufen(auftrag["etappen"])

        def arbeit() -> None:
            start = time.monotonic()
            info = {"tokens": 0, "usd": 0.0, "model": None, "cache_hit": False}
            ergebnis: list[dict] = []
            try:
                gecacht = self.plans.todos_holen(satz, stufen, anzahl) if self.plans is not None else None
                if gecacht is not None:
                    ergebnis, info["cache_hit"] = gecacht, True
                else:
                    ergebnis = todo_labels.bereinigen(self.beschreiber(satz, stufen, info) or [], anzahl)
                    if ergebnis and self.plans is not None:
                        self.plans.todos_merken(satz, stufen, ergebnis, anzahl)
            except Exception as fehler:
                print(f"[todos] {type(fehler).__name__}: {fehler}", file=sys.stderr, flush=True)
                ergebnis = []
            if self.spuren is not None:
                self.spuren.metrik(route="todos", ms=(time.monotonic() - start) * 1000,
                                   tokens=info.get("tokens", 0), usd=info.get("usd", 0.0),
                                   cache_hit=bool(info.get("cache_hit")), model=info.get("model"))
            if ergebnis:
                self.todo_ergebnisse.put((nr, ergebnis))

        threading.Thread(target=arbeit, daemon=True).start()

    def _todos_fertig(self) -> None:
        while not self.todo_ergebnisse.empty():
            nr, todos = self.todo_ergebnisse.get()
            self.buch.todos_setzen(nr, todos)

    def _annehmen(self, text: str, von: str, weg: str, etappen: list[Etappe], ersetzt: bool = False) -> dict:
        if ersetzt and self.buch.abbrechen(f"{von} preferred something else", von):
            self._anhalten()
        geplant = self.agent_plaene.pop(von, None)
        todos = [{"text": label} for label in geplant] if geplant else None
        auftrag = self.buch.neu(text, von, weg, self._vorbereiten(etappen), todos)
        self._sag(ZUSAGE + self._plan(auftrag), von, weg)
        if not auftrag.get("todos") and not self._agent_aktiv():
            self._todos_anfragen(auftrag)
        return auftrag

    def _vorbereiten(self, etappen: list[Etappe]) -> list[Etappe]:
        """B4: grosse Mengen in Touren, und wo Holz geschlagen wird, danach nachpflanzen."""
        return nachpflanzen(aufteilen(etappen, freie_plaetze((self.zustand or {}).get("inventar") or {})))

    def bauplaene(self) -> list[dict]:
        """Curated and imported plans from the body; empty if the body is old or gone."""
        try:
            return self.koerper.plaene()
        except (KoerperWeg, Abgelehnt, AttributeError, TypeError, ValueError, KeyError):
            return []

    def _lokaler_bauplan(self, text: str) -> dict | None:
        return lokale_wahl(text, self.bauplaene())

    def plan_info(self, name: str) -> dict:
        return self.koerper.plan(name)

    def bauplan_suchen(self, text: str) -> dict:
        """Search web sources, import one plan and return its metadata for the UI."""
        try:
            if self.sucher:
                name, info, offen = self.sucher(text)
            else:
                name, info, offen = plan_search.suche_und_waehle(text, llm=lambda *_: "")
        except Exception as fehler:
            return {"ok": False, "fehler": str(fehler)}
        if not name:
            return {"ok": False, "frage": info, "offen": offen}
        try:
            plan = self.koerper.plan(name)
        except (KoerperWeg, Abgelehnt) as fehler:
            return {"ok": False, "fehler": str(fehler)}
        return {"ok": True, "name": name, "info": info, "titel": plan.get("titel", name),
                "art": plan.get("art", ""), "tags": plan.get("tags", []), "quelle": plan.get("quelle", ""),
                "konvertiert": plan.get("konvertiert", {}), "breite": plan.get("breite"),
                "hoehe": plan.get("hoehe"), "laenge": plan.get("laenge"), "material": plan.get("material", {})}

    def _suche_bauplan(self, text: str, von: str, weg: str) -> None:
        if not self.sucher:
            return
        self.suche_nr += 1
        nr = self.suche_nr
        self.suche[von] = nr
        self._sag(f"Searching blueprint sources for \"{text[:120]}\"...", von, weg)

        def arbeit() -> None:
            try:
                name, info, offen = self.sucher(text)
            except Exception as fehler:  # network failure must still answer chat
                print(f"[plans] {type(fehler).__name__}: {fehler}", file=sys.stderr, flush=True)
                name, info, offen = "", f"Blueprint search failed: {fehler}", False
            self.bau_ergebnisse.put((nr, von, weg, text, name, info, offen))

        threading.Thread(target=arbeit, daemon=True).start()

    def _bauplaene_fertig(self) -> None:
        while not self.bau_ergebnisse.empty():
            nr, von, weg, text, name, info, offen = self.bau_ergebnisse.get()
            if self.suche.get(von) != nr:
                continue
            del self.suche[von]
            if name:
                self._vorschlagen(text, Verstanden("bauen", was=name), von, weg, hinweis=info)
            else:
                if offen:
                    self.plan_offen[von] = text
                self._sag(info or "I found no matching blueprint.", von, weg)

    def _vorschlagen(self, text: str, verstanden: Verstanden, von: str, weg: str, hinweis: str = "") -> bool:
        """B12: Erst den Plan zeigen. Ort, Groesse und Holz stehen dann fest und werden genau so gebaut."""
        if not self._im_spiel():
            self._sag(NICHT_IM_SPIEL, von, weg)
            return False
        wo = self.zustand["spieler"].get(von)
        if wo is None:
            wo = self.zustand["pos"]  # dann baut er dort, wo er gerade steht
        try:
            plan = self.koerper.plan(verstanden.was, verstanden.holz)
        except (KoerperWeg, Abgelehnt) as fehler:
            self._sag(f"I cannot get the plan: {fehler}", von, weg)
            return False
        ecke = [math.floor(wo[0]) + ABSTAND, math.floor(wo[1]), math.floor(wo[2]) - plan["laenge"] // 2]
        etappe = Etappe("bauen", verstanden.was, verstanden.anzahl, ecke, holz=plan["holz"], titel=plan["titel"])
        self.vorschlaege[von] = Vorschlag(text, [etappe], self.uhr(), "OK, I won't build it.")
        holz = plan["holz"].replace("_", " ").capitalize()
        gefunden = f"Found: {hinweis}. " if hinweis else ""
        extra = []
        if plan.get("art"):
            extra.append(str(plan["art"]))
        if plan.get("tags"):
            extra.append("tags " + ", ".join(str(tag) for tag in plan["tags"][:4]))
        if plan.get("konvertiert"):
            extra.append("simplified " + ", ".join(f"{key} x{value}" for key, value in
                                                    list(plan["konvertiert"].items())[:3]))
        meta_text = (" [" + "; ".join(extra) + "]") if extra else ""
        self._sag(gefunden + f"Plan: {plan['titel']} made of {holz}, {plan['breite']} × {plan['laenge']} blocks, "
                  f"{plan['hoehe']} high, at {' '.join(map(str, ecke))}.{meta_text} "
                  f"Needs {_baustoffe(plan['material'])}. "
                  "Should I build it? Say yes or no.", von, weg)
        return True

    def _zusage(self, vorschlag: "Vorschlag", von: str, weg: str) -> None:
        if vorschlag.truhe is not None:
            try:
                self.koerper.freigeben(vorschlag.truhe)
                self.buch.freigegeben(vorschlag.truhe, von)
            except (KoerperWeg, Abgelehnt) as fehler:
                self._sag(f"I cannot release the chest: {fehler}", von, weg)
                return
        self._annehmen(vorschlag.text, von, weg, vorschlag.etappen)

    def _truhe(self, text: str, verstanden: Verstanden, von: str, weg: str) -> dict:
        """B20: aus der Truhe neben dem Spieler. Eine fremde oeffnet er erst nach „ja“."""
        if not self._im_spiel():
            self._sag(NICHT_IM_SPIEL, von, weg)
            return {"fehler": NICHT_IM_SPIEL}
        wo = self.zustand["spieler"].get(von)
        hier = self.zustand["pos"]
        gemerkt = sorted((t["pos"] for t in self.buch.gedaechtnis()["truhen"]), key=lambda pos: math.dist(pos, hier))
        truhe = None
        for stelle in [wo] * bool(wo) + gemerkt[:3]:  # erst die neben dem Spieler, dann die, die er kennt
            try:
                truhe = self.koerper.truhe(*(math.floor(zahl) for zahl in stelle))
                break
            except Abgelehnt:
                continue
            except KoerperWeg as fehler:
                grund = f"I cannot inspect the chest right now: {fehler}"
                self._sag(grund, von, weg)
                return {"fehler": grund}
        if truhe is None:
            grund = ("I do not see a chest next to you. Stand next to it and say it again." if wo else
                     "I cannot see you. Stand next to the chest and say it again.")
            self._sag(grund, von, weg)
            return {"fehler": grund}
        holen, *rest = verstanden.etappen
        etappen = [replace(holen, ziel=truhe["pos"]), *rest]
        if truhe["frei"]:
            auftrag = self._annehmen(text, von, weg, etappen)
            return {"nr": auftrag["nr"]}
        self.vorschlaege[von] = Vorschlag(text, etappen, self.uhr(), "OK, the chest stays closed.", truhe["pos"])
        self._sag(f"The chest at {' '.join(map(str, truhe['pos']))} is not mine. May I open it? "
                  "Say yes or no.", von, weg)
        return {"vorschlag": True, "grund": "waiting for yes to open the chest"}

    def _truhe_sehen(self, text: str, verstanden: Verstanden, von: str, weg: str) -> None:
        if not self._im_spiel():
            self._sag(NICHT_IM_SPIEL, von, weg)
            return
        wo = self.zustand["spieler"].get(von)
        hier = self.zustand["pos"]
        gemerkt = sorted((t["pos"] for t in self.buch.gedaechtnis()["truhen"]), key=lambda pos: math.dist(pos, hier))
        truhe = None
        for stelle in [wo] * bool(wo) + gemerkt[:3]:
            try:
                truhe = self.koerper.truhe(*(math.floor(zahl) for zahl in stelle))
                break
            except Abgelehnt:
                continue
            except KoerperWeg as fehler:
                self._sag(f"I cannot inspect the chest right now: {fehler}", von, weg)
                return
        if truhe is None:
            self._sag("I do not see a chest next to you. Stand next to it and say it again.", von, weg)
            return
        art = "truhe_lesen" if verstanden.art == "truhe_inhalt" else "truhe_sortieren"
        self._annehmen(text, von, weg, [Etappe(art, ziel=truhe["pos"])])

    def _wieder(self, verstanden: Verstanden, von: str, weg: str) -> None:
        """ "nochmal", "mach weiter" und "lieber 20" meinen den letzten Auftrag dieses Spielers."""
        alt = self.buch.letzter(von)
        offen = bool(alt) and alt["status"] in ("wartet", "laeuft")
        if alt is None or (verstanden.art == "menge" and not offen):
            self._sag("What exactly? I do not have an order from you right now.", von, weg)
            return
        etappen = [Etappe(**{f.name: e[f.name] for f in fields(Etappe) if f.name in e}) for e in alt["etappen"]]
        etappen = [replace(e, art="bringen") if e.art == "ablegen" and e.ziel else e for e in etappen]  # B20.3
        if verstanden.art == "weiter":
            if offen:
                self._sag("Working on it: " + self.bericht(), von, weg)
                return
            etappen = [replace(e, anzahl=e.anzahl if e.vorhanden else max(1, e.anzahl - int(roh["ist"] or 0)))
                       for e, roh in zip(etappen, alt["etappen"]) if roh["status"] != "fertig"]
            if not etappen:
                self._sag("Nothing was left open. Say \"again\" if you want me to repeat it.", von, weg)
                return
        elif verstanden.art == "menge":
            if len({e.was for e in etappen if e.art in ("holen", "bringen")}) != 1 or not 1 <= verstanden.anzahl <= HOECHSTENS:
                self._sag("Of what exactly, and how much?", von, weg)
                return
            etappen = [replace(e, anzahl=verstanden.anzahl) if e.art in ("holen", "bringen") else e
                       for e in zusammenfassen(etappen)]
        elif not any(e.art == "holen" for e in etappen) and any(e.art == "bringen" for e in etappen):
            self._hoere(alt["text"], von, weg)  # "gib mir dein Eisen" haengt davon ab, was er jetzt hat
            return
        self._annehmen(alt["text"], von, weg, etappen, verstanden.ersetzt)

    # ---------------------------------------------------------------- Antworten ohne Auftrag

    def _inventar(self, _was: Verstanden, _von: str) -> str:
        if not self._im_spiel():
            return NICHT_IM_SPIEL
        dinge = [f"{zahl} {wort(name)}" for name, zahl in self.zustand["inventar"].items() if zahl > 0]
        return "I have " + ", ".join(dinge) + "." if dinge else "I don't have anything with me."

    def _wie_viel(self, was: Verstanden, _von: str) -> str:
        if not self._im_spiel():
            return NICHT_IM_SPIEL
        anzahl = bestand(was.was, self.katalog, self.zustand["inventar"])
        return f"I have {anzahl} {wort(was.was)}." if anzahl else f"I don't have any {wort(was.was)}."

    def _befinden(self, _was: Verstanden, _von: str) -> str:
        if not self._im_spiel():
            return NICHT_IM_SPIEL
        return f"Health {self.zustand['leben']:g} of 20, food {self.zustand['hunger']:g} of 20."

    def _uhrzeit(self, _was: Verstanden, _von: str) -> str:
        if not self._im_spiel():
            return NICHT_IM_SPIEL
        zeit = int(self.zustand.get("zeit", 0)) % 24000
        return "It is night." if 13000 <= zeit < 23000 else "It is day."

    def _online(self, _was: Verstanden, _von: str) -> str:
        if not self._im_spiel():
            return NICHT_IM_SPIEL
        namen = sorted(self.zustand.get("online") or self.zustand.get("spieler") or {})
        return "Online: " + ", ".join(namen) + "." if namen else "I cannot see who is online."

    def _hunger(self, _was: Verstanden, _von: str) -> str:
        if not self._im_spiel():
            return NICHT_IM_SPIEL
        hunger = self.zustand["hunger"]
        if hunger >= 20:
            return "I am full, food 20 of 20. I eat on my own when I get hungry."
        return f"I am hungry, food {hunger:g} of 20. I eat on my own when I get hungry."

    def _wo(self, was: Verstanden, von: str) -> str:
        if was.was in (orte := self.buch.orte_fuer(von)):
            return f"{was.was.capitalize()} is at {' '.join(map(str, orte[was.was][:-1]))}."
        if not self._im_spiel():
            return NICHT_IM_SPIEL
        pos = self.zustand["spieler"].get(was.was)
        wer = "You are" if was.was == von else f"{was.was} is"
        return f"{wer} at {_ort(pos)}." if pos else "I cannot see you." if was.was == von else f"I cannot see {was.was}."

    def _orte(self, _was: Verstanden, von: str) -> str:
        orte = self.buch.orte_fuer(von)
        return ("I know: " + ", ".join(f"{name.capitalize()} ({' '.join(map(str, ort[:-1]))})" for name, ort in orte.items())
                + "." if orte else "I do not know any places yet. Say \"remember this as base\".")

    def _merken(self, was: Verstanden, von: str) -> str:
        if not self._im_spiel():
            return NICHT_IM_SPIEL
        hier = self.zustand["spieler"].get(von)
        pos = was.ort or [math.floor(zahl) for zahl in hier or self.zustand["pos"]]
        dim = next((name for name, (pfad, _) in DIMENSIONEN.items() if pfad == self.zustand["dimension"]), "")
        self.buch.merken(was.was, von, pos, dim)
        return (f"Remembered: \"{was.was.capitalize()}\" is at {' '.join(map(str, pos))}."
                + ("" if was.ort or hier else " That is where I am standing, because I cannot see you."))

    def _vergessen(self, was: Verstanden, von: str) -> str:
        return (f"Forgot \"{was.was.capitalize()}\"." if self.buch.vergessen(was.was, von) else
                f"I don't know \"{was.was.capitalize()}\".")

    def _im_spiel(self) -> bool:
        return bool(self.zustand and self.zustand["imSpiel"])

    def stopp(self) -> None:
        with self.lock:
            self._stopp("Web", "web")

    def verlassen(self) -> None:
        """Offenes gilt nur fuer diesen Server."""
        with self.lock:
            self._agent_abbrechen()
            self.verlauf.loeschen()
            self.buch.abbrechen("Left the server")
            self.zustand = None

    def _anhalten(self) -> None:
        try:
            self.koerper.stopp()
        except KoerperWeg:
            pass  # _arbeiten haelt ihn an, sobald er wieder da ist

    def _stopp(self, von: str, weg: str) -> None:
        aktiv = any(not ereignis.is_set() for ereignis in self.agent_events.values())
        self._agent_abbrechen()
        anzahl = self.buch.abbrechen(f"Stop from {von}")
        self.suche.pop(von, None)
        self.plan_offen.pop(von, None)
        self._anhalten()
        self._sag("Stopped." if anzahl or aktiv else "I am not doing anything.", von, weg)

    def _geplantes(self) -> None:
        while not self.geplant.empty():
            eintrag = self.geplant.get()
            nr, etappen, antwort = eintrag[0], eintrag[1], eintrag[2]
            todos = eintrag[3] if len(eintrag) > 3 else []
            aus_cache = nr in self.gecacht
            self.gecacht.discard(nr)
            auftrag = next((a for a in self.buch.auftraege if a["nr"] == nr and a["status"] == "plant"), None)
            if auftrag is None:  # inzwischen gestoppt
                continue
            if not aus_cache and self.plans is not None:
                self.plans.merken(auftrag["text"], etappen, antwort, self.katalog,
                                  (self.zustand or {}).get("inventar") or {}, todos=todos)
            for etappe in etappen:  # ans Modell gehen keine Spielernamen, es schreibt "Spieler"
                if etappe.art in ("bringen", "kommen", "folgen", "schuetzen"):
                    etappe.ziel = auftrag["von"]
            if etappen:
                self.buch.planen(auftrag, self._vorbereiten(etappen), todos)
                self._sag(ZUSAGE + self._plan(auftrag), auftrag["von"], auftrag["weg"])
                self.buch.sichern()
            else:
                self.buch.entfernen(nr)
                self._sag(antwort or "I don't understand that. " + KANN, auftrag["von"], auftrag["weg"])

    def _sag(self, text: str, an: str, weg: str) -> None:
        text = re.sub(r"[\x00-\x1f\x7f§]+", " ", text).strip()[:1000]
        self._notiz("Blockmate", text)  # die Oberflaeche zeigt alles, der Chat nur 200 Zeichen
        if an and (an == "Web" or an.lower() in {chef.lower() for chef in self.chefs}):
            self.verlauf.add(an, "bot", text)
        if len(text) > 200:
            text = text[:197] + "..."
        if weg == "chat":
            try:
                self.koerper.chat(text)
            except (KoerperWeg, Abgelehnt):
                pass  # steht im Protokoll

    def _notiz(self, von: str, text: str) -> None:
        self.protokoll.append({"zeit": round(time.time()), "von": von, "text": text})

    @staticmethod
    def _plan(auftrag: dict) -> str:
        return ", then ".join(etappe["text"] for etappe in auftrag["etappen"]) + "."

    def bericht(self) -> str:
        if not self.zustand or not self.zustand["imSpiel"]:
            return NICHT_IM_SPIEL
        ort = _ort(self.zustand["pos"])
        auftrag = self.buch.aktuell()
        if auftrag is None:
            return f"I am not doing anything and I am standing at {ort}."
        etappe = next((e for e in auftrag["etappen"] if e["status"] != "fertig"), auftrag["etappen"][-1])
        stand = f" ({etappe['ist']} of {etappe['anzahl']})" if etappe["art"] in ("holen", "bringen") and etappe["ist"] else ""
        return f"{etappe['text']}{stand}. I am at {ort}."

    def stand(self) -> dict:
        """Alles fuer die Oberflaeche."""
        with self.lock:
            return {"koerper": self.zustand is not None, "zustand": self.zustand, "auftraege": self.buch.liste(),
                    "protokoll": list(self.protokoll), "chefs": self.chefs, "modell": self.planer is not None,
                    "spur": list(self.spur)}

    # ---------------------------------------------------------------- Arbeiten

    def _arbeiten(self) -> None:
        auftrag = self.buch.aktuell()
        if auftrag is None:
            if self.zustand["auftrag"]["status"] == "laeuft":  # gestoppt, waehrend der Koerper weg war
                self.koerper.stopp()
            return
        auftrag["status"] = "laeuft"
        etappe = next((e for e in auftrag["etappen"] if e["status"] != "fertig"), None)
        if etappe is None:
            self._ende(auftrag, "fertig")
            return
        if etappe["art"] in ENDLOS and etappe["befehl"] and self.buch.wartet_jemand():
            etappe["status"] = "fertig"
            self._ende(auftrag, "fertig")
            return
        try:
            self._etappe(auftrag, etappe)
        except Abgelehnt as fehler:
            self._ende(auftrag, "gescheitert", str(fehler))

    def _etappe(self, auftrag: dict, etappe: dict) -> None:
        if etappe["art"] == "kommen" and etappe["ziel"] not in self.zustand["spieler"]:
            if etappe["ziel"] == auftrag["von"]:  # B2: die Antwort allein reicht, die Luecke macht den Satz ganz
                self.offen[auftrag["von"]] = "geh zu {}, dann komm her"
                grund = "I cannot see you. Where are you? Give me your coordinates, e.g. \"100 64 -20\"."
            else:
                grund = f"I cannot see {etappe['ziel']}. Tell me where that is, e.g. \"go to 100 64 -20\"."
            self._ende(auftrag, "gescheitert", grund)
            return
        if etappe["basis"] is None:
            etappe["basis"] = 0 if etappe["vorhanden"] else self._bestand(etappe)
            etappe["status"] = "laeuft"
            if etappe["art"] == "warten":
                etappe["zu"] = [math.floor(zahl) for zahl in self.zustand["pos"]]
            if etappe.get("relativ"):
                etappe["zu"] = [math.floor(self.zustand["pos"][0]) + etappe["ziel"][0],
                                math.floor(self.zustand["pos"][2]) + etappe["ziel"][1]]
            self._ruhe()
        # Inventar und Ort aendern sich nach einem Tod nicht unbedingt im selben Blick, darum die 3 Sekunden.
        if self.uhr() - self.gestorben <= 3 and etappe["art"] == "bringen" and self._bestand(etappe) < etappe["basis"] - (etappe["ist"] or 0):
            self._verloren(auftrag)
            return
        vorher, (etappe["ist"], geschafft) = etappe["ist"], self._messen(etappe)
        if geschafft:
            etappe["status"] = "fertig"
            if etappe["art"] == "ablegen":
                self._abgelegt(auftrag, etappe)
            for folgende in auftrag["etappen"][auftrag["etappen"].index(etappe) + 1:]:
                if folgende["art"] != "pflanzen" or not self._messen(folgende)[1]:
                    break
                folgende["status"] = "fertig"  # B4: kein Stumpf offen, da ist nichts zu tun
            if self.zustand["auftrag"]["status"] == "laeuft":
                self.koerper.stopp()
            if all(e["status"] == "fertig" for e in auftrag["etappen"]):
                self._ende(auftrag, "fertig")
            self.buch.sichern()
            return
        if vorher is not None and etappe["ist"] is not None and etappe["ist"] > vorher:
            etappe["runden"] = 0
            self.naeher = self.uhr()
        if vorher and etappe["art"] == "holen" and etappe["ist"] < vorher and self.uhr() - self.gestorben <= 3:
            self._sag(f"I died and lost {vorher - etappe['ist']} {wort(etappe['was'])}. I will go on collecting.",
                      auftrag["von"], auftrag["weg"])
        if etappe["art"] == "bringen" and self._empfaenger_fehlt(auftrag, etappe):
            return
        koerper = self.zustand["auftrag"]
        if koerper["id"] != etappe["befehl"] or etappe["befehl"] is None:  # neu, oder Minecraft wurde neu gestartet
            self._befehl(auftrag, etappe)
        elif koerper["status"] == "fehler" and etappe["art"] == "ablegen" and etappe["ziel"]:
            self._neue_runde(auftrag, etappe)
        elif koerper["status"] == "fehler":
            self._ende(auftrag, "gescheitert", koerper["grund"] or "The body reports an error")
        elif koerper["status"] != "laeuft":
            if etappe["art"] == "warten":  # angekommen, oder weggeschoben: dann zurueck
                if math.dist(self.zustand["pos"], [zahl + 0.5 for zahl in etappe["zu"]]) > HALTEN:
                    self._befehl(auftrag, etappe)
            elif etappe["art"] in ENDLOS:
                self._ende(auftrag, "gescheitert", f"I lost {etappe['ziel']}.")
            elif etappe["art"] == "kommen" and math.dist(etappe["zu"], self.zustand["spieler"][etappe["ziel"]]) > 5:
                self._befehl(auftrag, etappe)  # der Spieler ist weitergelaufen, das ist kein Fehlversuch
            else:
                self._neue_runde(auftrag, etappe)
        elif etappe["art"] not in ENDLOS and self._steht_still():
            self.koerper.stopp()
            self._neue_runde(auftrag, etappe)

    def _empfaenger_fehlt(self, auftrag: dict, etappe: dict) -> bool:
        """Ohne sichtbaren Empfaenger wuerde der Koerper ihn endlos suchen. Darum kommen die Sachen in eine Truhe (B20.3),
        und wenn das nicht geht, wartet er damit am Ort."""
        wen = "you" if etappe["ziel"] == auftrag["von"] else etappe["ziel"]
        if etappe["ziel"] in self.zustand["spieler"]:
            if etappe.get("wartet"):
                etappe["wartet"] = False
                self._befehl(auftrag, etappe)
                return True
            return False
        if not etappe.get("wartet"):
            rest = etappe["anzahl"] - int(etappe["ist"] or 0)
            if not auftrag.get("truhe_gesagt"):
                auftrag["truhe_gesagt"] = True
                self._sag(f"I have {rest} {wort(etappe['was'])}, but I cannot see {wen}. I will put it in a chest.",
                          auftrag["von"], auftrag["weg"])
            etappe.update(art="ablegen", anzahl=rest, basis=self._bestand(etappe), ist=None, runden=0, vorhanden=False)
            etappe["text"] = f"put {rest} {wort(etappe['was'])} in a chest"
            self._befehl(auftrag, etappe)
            return True
        if self.buch.wartet_jemand():
            self._ende(auftrag, "gescheitert", f"I could not see {wen}. I still have the {wort(etappe['was'])}.")
            return True
        koerper = self.zustand["auftrag"]
        if koerper["id"] != etappe["befehl"] or koerper["status"] != "laeuft" and math.dist(
                self.zustand["pos"], [zahl + 0.5 for zahl in etappe["zu"]]) > HALTEN:
            self._befehl(auftrag, etappe)
        self._ruhe()  # Warten ist kein Stillstand
        return True

    def _doch_warten(self, auftrag: dict, etappe: dict) -> None:
        """B20.3: keine Truhe moeglich, etwa kein Holz in der Naehe. Dann behaelt er die Sachen und wartet."""
        etappe.update(art="bringen", wartet=True, zu=[math.floor(zahl) for zahl in self.zustand["pos"]], runden=0,
                      text=f"bring {etappe['anzahl']} {wort(etappe['was'])} to {etappe['ziel']}")
        self._sag(f"I could not put the {wort(etappe['was'])} in a chest. I will wait at {_ort(self.zustand['pos'])}.",
                  auftrag["von"], auftrag["weg"])
        self._befehl(auftrag, etappe)

    def _abgelegt(self, auftrag: dict, etappe: dict) -> None:
        """B20.3: merken, wo es liegt, und es sagen. Bei mehreren Sachen einmal am Ende."""
        wo = self.zustand.get("ablage")
        liste = auftrag.setdefault("abgelegt", [])
        liste.append([etappe["anzahl"], wort(etappe["was"]), wo])
        if wo:
            self.buch.freigegeben(wo, auftrag["von"])
        if any(e["art"] in ("bringen", "ablegen") and e["status"] != "fertig" for e in auftrag["etappen"]):
            return
        self._sag_abgelegt(auftrag)

    def _sag_abgelegt(self, auftrag: dict) -> None:
        orte: dict[str, list[str]] = {}
        for anzahl, was, wo in auftrag.pop("abgelegt", []):
            orte.setdefault(" ".join(map(str, wo)) if wo else "", []).append(f"{anzahl} {was}")
        for wo, dinge in orte.items():
            self._sag(f"{', '.join(dinge)} is in the chest" + (f" at {wo}." if wo else " next to me."),
                      auftrag["von"], auftrag["weg"])

    def _verloren(self, auftrag: dict) -> None:
        """Auf dem Weg zum Spieler gestorben. Dass die Sachen weg sind, heisst nicht, dass sie ankamen."""
        offen = {e["was"] for e in auftrag["etappen"] if e["art"] == "bringen" and e["status"] != "fertig"}
        noch_mal = [e for e in auftrag["etappen"] if e["was"] in offen and e["art"] in ("holen", "bringen")]
        if auftrag.get("tode") or not any(e["art"] == "holen" for e in noch_mal):
            self._ende(auftrag, "gescheitert", "I died and lost the items.")
            return
        auftrag["tode"] = 1
        for etappe in noch_mal:
            etappe.update(status="offen", ist=None, basis=None, befehl=None, runden=0, wartet=False)
        self._sag("I died and lost everything. I will get it again.", auftrag["von"], auftrag["weg"])
        self.buch.sichern()

    def _neue_runde(self, auftrag: dict, etappe: dict) -> None:
        etappe["runden"] += 1
        if etappe["runden"] >= RUNDEN and etappe["art"] == "ablegen" and etappe["ziel"]:
            self._doch_warten(auftrag, etappe)
        elif etappe["runden"] >= RUNDEN:
            woran = self.zustand.get("kette") or []
            self._ende(auftrag, "gescheitert", f"{etappe['text']}: {RUNDEN} attempts without measurable progress."
                       + (f" Last: {woran[-1][:80]}" if woran else ""))
        else:
            self._befehl(auftrag, etappe)

    def _steht_still(self) -> bool:
        jetzt = self.uhr()
        bild = self._bild()
        if self.bild is None or bild[0] != self.bild[0]:
            self.zuwachs = self.bewegt = jetzt
        elif bild != self.bild:
            self.bewegt = jetzt
        self.bild = bild
        return (jetzt - self.bewegt > STILL or jetzt - self.zuwachs > OHNE_ZUWACHS or jetzt - self.naeher > OHNE_ZIEL)

    def _bestand(self, etappe: dict) -> float:
        if etappe["art"] == "springen":
            return int(self.zustand.get("spruenge", 0))
        if etappe["art"] in ("bauen", "pflanzen", "schlafen", "anziehen", "ausziehen", "platzieren", "toeten", "hintier", "truhe_lesen", "truhe_sortieren", "ernten", "saen", "loch", "wegraeumen", "fuellen", "mauer", "bruecke", "portal", "benutzen", "dorf", "erkunden", "zuechten", "fuettern", "zahmen", "angeln", "licht"):
            return 0
        if etappe["art"] == "essen":
            return self.zustand["essen"]
        return bestand(etappe["was"], self.katalog, self.zustand["inventar"])

    def _messen(self, etappe: dict) -> tuple[float | None, bool]:
        """(wie viel schon, geschafft?)"""
        art, pos = etappe["art"], self.zustand["pos"]
        if art in ("holen", "essen", "truhe"):
            ist = max(0, self._bestand(etappe) - etappe["basis"])
            if art == "truhe":  # B20: was er in der Hand haelt, legt er vielleicht gleich zurueck
                koerper = self.zustand["auftrag"]
                return ist, ist >= etappe["anzahl"] and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig"
            return ist, ist >= etappe["anzahl"]
        if art == "ablegen":  # B20.3: fuer Truhe und Werkbank geht selbst Holz weg, darum zaehlt erst "fertig"
            ist, koerper = max(0, etappe["basis"] - self._bestand(etappe)), self.zustand["auftrag"]
            fertig = koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig"
            # Holt er unterwegs Holz nach, sinkt der Bestand zu wenig. Dann gilt, was der Koerper in den Truhenfaechern zaehlte.
            return ist, fertig and max(ist, self.zustand.get("abgelegt") or 0) >= etappe["anzahl"]
        if art == "bringen":
            ist = max(0, etappe["basis"] - self._bestand(etappe))
            return ist, ist >= etappe["anzahl"]
        if art == "kommen":
            return None, math.dist(pos, self.zustand["spieler"][etappe["ziel"]]) <= 5
        if art == "pflanzen":  # B4: der Koerper sieht nach, ob an jedem Stumpf ein Setzling steht
            offen = self.zustand.get("stuempfe", 0)
            return -offen, offen == 0  # jeder Stumpf weniger ist Fortschritt
        if art == "bauen":  # der Koerper meldet fertig erst, wenn er jeden Block des Plans in der Welt nachgesehen hat
            koerper = self.zustand["auftrag"]
            return None, koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig"
        if art == "schlafen":
            return None, bool(self.zustand.get("schlaeft"))
        if art == "anziehen":
            getragen, koerper = self.zustand.get("getragen") or {}, self.zustand["auftrag"]
            return len(getragen), bool(getragen) and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig"
        if art == "ausziehen":
            getragen, koerper = self.zustand.get("getragen") or {}, self.zustand["auftrag"]
            return None, (etappe["was"] not in getragen and koerper["id"] == etappe["befehl"]
                          and koerper["status"] == "fertig")
        if art == "halten":
            return None, (self.zustand.get("hand") or "") == etappe["was"]
        if art == "platzieren":
            gestellt, koerper = self.zustand.get("gestellt") or {}, self.zustand["auftrag"]
            return None, (gestellt.get("block") == etappe["was"] and koerper["id"] == etappe["befehl"]
                          and koerper["status"] == "fertig")
        if art == "toeten":
            got, koerper = self.zustand.get("getoetet") or {}, self.zustand["auftrag"]
            count = int(got.get("count") or 0) if got.get("mob") == etappe["was"] else 0
            return count, (got.get("mob") == etappe["was"] and count >= etappe["anzahl"]
                           and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig")
        if art == "hintier":
            ziel, koerper = self.zustand.get("tier") or {}, self.zustand["auftrag"]
            dort = ziel.get("pos") or [1e9, 1e9, 1e9]
            return None, (ziel.get("mob") == etappe["was"]
                          and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig"
                          and math.dist(pos, dort) <= 6)
        if art == "portal":
            koerper = self.zustand["auftrag"]
            return None, (bool(self.zustand.get("portal"))
                          and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig")
        if art == "benutzen":
            info, koerper = self.zustand.get("benutzt") or {}, self.zustand["auftrag"]
            return None, (info.get("art") == etappe["was"]
                          and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig")
        if art == "dorf":
            info, koerper = self.zustand.get("dorf") or {}, self.zustand["auftrag"]
            dort = info.get("pos") or [1e9, 1e9, 1e9]
            ok = (bool(info.get("pos")) and koerper["id"] == etappe["befehl"]
                  and koerper["status"] == "fertig" and math.dist(pos, dort) <= 8)
            if ok:
                etappe["dorf"] = list(dort)
            return None, ok
        if art == "erkunden":
            info, koerper = self.zustand.get("erkundet") or {}, self.zustand["auftrag"]
            strecke = int(info.get("strecke") or 0)
            ok = (strecke >= 15 and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig")
            if ok:
                etappe["ort"] = list(info.get("pos") or pos)
            return strecke, ok
        if art in ("zuechten", "fuettern", "zahmen"):
            soll = {"zuechten": "breed", "fuettern": "feed", "zahmen": "tame"}[art]
            info, koerper = self.zustand.get("tierarbeit") or {}, self.zustand["auftrag"]
            count = int(info.get("count") or 0) if (info.get("art") == soll and info.get("mob") == etappe["was"]) else 0
            return count, (count >= int(etappe.get("anzahl") or 1)
                           and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig")
        if art == "angeln":
            info, koerper = self.zustand.get("geangelt") or {}, self.zustand["auftrag"]
            count = int(info.get("count") or 0) if info.get("item") == etappe["was"] else 0
            return count, (count >= int(etappe.get("anzahl") or 1)
                           and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig")
        if art == "handeln":
            info, koerper = self.zustand.get("gehandelt") or {}, self.zustand["auftrag"]
            count = int(info.get("count") or 0)
            return count, (count >= int(etappe.get("anzahl") or 1)
                           and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig")
        if art == "verzaubern":
            info, koerper = self.zustand.get("verzaubert") or {}, self.zustand["auftrag"]
            count = int(info.get("count") or 0) if info.get("item") == etappe["was"] else 0
            return count, (count >= int(etappe.get("anzahl") or 1)
                           and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig")
        if art == "brauen":
            info, koerper = self.zustand.get("gebraut") or {}, self.zustand["auftrag"]
            count = int(info.get("count") or 0) if info.get("item") == etappe["was"] else 0
            return count, (count >= int(etappe.get("anzahl") or 1)
                           and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig")
        if art == "licht":
            koerper = self.zustand["auftrag"]
            return None, koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig"
        if art in ("mauer", "bruecke"):
            info, koerper = self.zustand.get("gebaut") or {}, self.zustand["auftrag"]
            soll = "wall" if art == "mauer" else "bridge"
            count = int(info.get("count") or 0) if (info.get("art") == soll and info.get("item") == etappe["was"]) else 0
            return count, (count >= int(etappe["anzahl"] or 1)
                           and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig")
        if art == "loch":
            info, koerper = self.zustand.get("gearbeitet") or {}, self.zustand["auftrag"]
            count = int(info.get("count") or 0) if info.get("kind") == "dig" else 0
            return count, (count >= int(etappe["anzahl"] or 1) ** 2
                           and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig")
        if art == "wegraeumen":
            info, koerper = self.zustand.get("gearbeitet") or {}, self.zustand["auftrag"]
            count = int(info.get("count") or 0) if (info.get("kind") == "clear" and info.get("item") == etappe["was"]) else 0
            return count, (count >= 1 and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig")
        if art == "fuellen":
            info, koerper = self.zustand.get("gearbeitet") or {}, self.zustand["auftrag"]
            count = int(info.get("count") or 0) if (info.get("kind") == "fill" and info.get("item") == etappe["was"]) else 0
            return count, (count >= 1 and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig")
        if art == "ernten":
            info, koerper = self.zustand.get("geerntet") or {}, self.zustand["auftrag"]
            count = int(info.get("count") or 0) if info.get("item") == etappe["was"] else 0
            return count, (count >= 1 and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig")
        if art == "saen":
            info, koerper = self.zustand.get("gepflanzt") or {}, self.zustand["auftrag"]
            count = int(info.get("count") or 0) if info.get("item") == etappe["was"] else 0
            return count, (count >= 1 and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig")
        if art in ("truhe_lesen", "truhe_sortieren"):
            info, koerper = self.zustand.get("truhe_inhalt") or {}, self.zustand["auftrag"]
            soll = "look" if art == "truhe_lesen" else "sort"
            ok = (info.get("pos") == list(etappe["ziel"]) and info.get("art") == soll
                  and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig")
            if ok:
                etappe["inhalt"] = info.get("items") or {}
            return None, ok
        if art == "springen":
            ist = max(0, int(self.zustand.get("spruenge", 0)) - int(etappe["basis"] or 0))
            koerper = self.zustand["auftrag"]
            return ist, ist >= 1 and koerper["id"] == etappe["befehl"] and koerper["status"] == "fertig"
        if art == "gehen":
            ziel, dim = etappe["zu"] if etappe.get("relativ") else etappe["ziel"], etappe.get("dim")
            if dim and self.zustand["dimension"] != DIMENSIONEN[dim][0]:
                return None, False
            hier = {3: pos, 2: (pos[0], pos[2]), 1: (pos[1],), 0: ()}[len(ziel)]
            return None, math.dist(hier, ziel) <= 3
        return None, False

    def _befehl(self, auftrag: dict, etappe: dict) -> None:
        art, was, rest = etappe["art"], etappe["was"], etappe["anzahl"] - (etappe["ist"] or 0)
        if art == "kommen":
            etappe["zu"] = self.zustand["spieler"][etappe["ziel"]]
            ziel = " ".join(str(math.floor(zahl)) for zahl in etappe["zu"])
        befehl = {"holen": lambda: f"get {was} {etappe['basis'] + etappe['anzahl']}",
                  "bringen": lambda: (" ".join(["goto", *map(str, etappe["zu"])]) if etappe.get("wartet") else
                                      f"give {etappe['ziel']} {was} {rest}"),
                  "ablegen": lambda: f"store {was} {etappe['anzahl']}",
                  "gehen": lambda: " ".join(["goto", *map(str, etappe["zu"] if etappe.get("relativ") else etappe["ziel"]),
                                             *filter(None, [etappe.get("dim")])]),
                  "kommen": lambda: f"goto {ziel}",
                  "folgen": lambda: f"follow {etappe['ziel']}",
                  "schuetzen": lambda: f"protect {etappe['ziel']}",
                  "pflanzen": lambda: "replant",
                  "warten": lambda: " ".join(["goto", *map(str, etappe["zu"])]),
                  "bauen": lambda: " ".join(["build", was, *map(str, etappe["ziel"]), etappe["holz"]]),
                  "essen": lambda: f"food {etappe['basis'] + etappe['anzahl']}",
                  "schlafen": lambda: "sleep",
                  "anziehen": lambda: "wear",
                  "ausziehen": lambda: f"takeoff {was}",
                  "halten": lambda: f"hold {was}",
                  "platzieren": lambda: f"place {was}",
                  "toeten": lambda: f"kill {was} {etappe['anzahl']}",
                  "hintier": lambda: f"gotomob {was}",
                  "springen": lambda: "jump",
                  "truhe_lesen": lambda: " ".join(["lookchest", *map(str, etappe["ziel"])]),
                  "truhe_sortieren": lambda: " ".join(["sortchest", *map(str, etappe["ziel"])]),
                  "ernten": lambda: "harvest",
                  "saen": lambda: f"plantseeds {was}",
                  "loch": lambda: self._befehl_loch(auftrag, etappe),
                  "wegraeumen": lambda: "clearstone",
                  "fuellen": lambda: f"fillhole {was}",
                  "mauer": lambda: self._befehl_mauer(auftrag, etappe),
                  "bruecke": lambda: self._befehl_bruecke(auftrag, etappe),
                  "portal": lambda: self._befehl_portal(auftrag, etappe),
                  "benutzen": lambda: f"use{etappe['was']}",
                  "dorf": lambda: "findvillage",
                  "erkunden": lambda: "explore",
                  "zuechten": lambda: f"breed {etappe['was']}",
                  "fuettern": lambda: f"feed {etappe['was']}",
                  "zahmen": lambda: f"tame {etappe['was']}",
                  "angeln": lambda: "fish",
                  "handeln": lambda: "trade",
                  "verzaubern": lambda: f"enchant {etappe['was']}",
                  "brauen": lambda: f"brew {etappe['was']}",
                  "licht": lambda: f"light {int(etappe['anzahl'] or 16)}",
                  "truhe": lambda: " ".join(["take", *map(str, etappe["ziel"]), was,
                                             str(etappe["basis"] + etappe["anzahl"])])}[art]()
        # Die Zeit macht die Nummer eindeutig, auch nach einem Neustart des Gehirns.
        etappe["befehl"] = f"{auftrag['nr']}-{auftrag['etappen'].index(etappe)}-{time.time_ns() // 1000}"
        self.koerper.auftrag(etappe["befehl"], befehl)
        self._ruhe()
        self.buch.sichern()

    def _sprecher(self, auftrag: dict) -> list[float]:
        return self.zustand["spieler"].get(auftrag["von"]) or self.zustand["pos"]

    def _befehl_mauer(self, auftrag: dict, etappe: dict) -> str:
        laenge, hoehe = etappe["ziel"]
        wo = self._sprecher(auftrag)
        x = math.floor(wo[0]) - laenge // 2
        y = math.floor(wo[1])
        z = math.floor(wo[2]) - 2
        return f"buildwall {laenge} {hoehe} {etappe['was']} {x} {y} {z}"

    def _befehl_portal(self, auftrag: dict, etappe: dict) -> str:
        wo = self.zustand["pos"]
        x, y, z = math.floor(wo[0]), math.floor(wo[1]), math.floor(wo[2]) - 3
        return f"buildportal {x} {y} {z}"

    def _befehl_bruecke(self, auftrag: dict, etappe: dict) -> str:
        wo = self._sprecher(auftrag)
        return f"buildbridge {etappe['was']} {math.floor(wo[0])} {math.floor(wo[1]) - 1} {math.floor(wo[2])}"

    def _befehl_loch(self, auftrag: dict, etappe: dict) -> str:
        n = int(etappe.get("anzahl") or 3)
        wo = self.zustand["spieler"].get(auftrag["von"]) or self.zustand["pos"]
        cx, cz, y = math.floor(wo[0]), math.floor(wo[2]), math.floor(wo[1]) - 1
        x0, z0 = cx - n // 2, cz - n // 2
        return f"digarea {x0} {y} {z0} {x0 + n - 1} {y} {z0 + n - 1}"

    def _ende(self, auftrag: dict, status: str, grund: str | None = None) -> None:
        auftrag.update(status=status, grund=grund)
        for etappe in auftrag["etappen"]:
            if status == "gescheitert" and etappe["status"] == "laeuft":
                etappe["status"] = "gescheitert"
        self.buch.sichern()
        self._sag_abgelegt(auftrag)
        if status == "fertig" and len(auftrag["etappen"]) == 1 and auftrag["etappen"][0].get("art") == "ausziehen":
            text = f"Took off your {auftrag['etappen'][0]['was']}."
        elif status == "fertig" and len(auftrag["etappen"]) == 1 and auftrag["etappen"][0].get("art") == "springen":
            text = "Jumped."
        elif status == "fertig" and len(auftrag["etappen"]) == 1 and auftrag["etappen"][0].get("art") == "truhe_lesen":
            inhalt = auftrag["etappen"][0].get("inhalt") or {}
            dinge = ", ".join(f"{zahl} {name}" for name, zahl in sorted(inhalt.items()) if zahl)
            text = f"The chest contains {dinge}." if dinge else "The chest is empty."
        elif status == "fertig" and len(auftrag["etappen"]) == 1 and auftrag["etappen"][0].get("art") == "truhe_sortieren":
            text = "Sorted the chest."
        elif status == "fertig" and len(auftrag["etappen"]) == 1 and auftrag["etappen"][0].get("art") == "dorf":
            ort = auftrag["etappen"][0].get("dorf") or [0, 0, 0]
            text = f"Found a village at {' '.join(map(str, ort))}."
        elif status == "fertig" and len(auftrag["etappen"]) == 1 and auftrag["etappen"][0].get("art") == "erkunden":
            ort = auftrag["etappen"][0].get("ort") or [0, 0, 0]
            text = f"Explored the area around {' '.join(map(str, ort))}."
        elif status == "fertig" and len(auftrag["etappen"]) == 1 and auftrag["etappen"][0].get("art") == "zahmen":
            text = f"Tamed the {auftrag['etappen'][0]['was']}."
        elif status == "fertig" and len(auftrag["etappen"]) == 1 and auftrag["etappen"][0].get("art") == "verzaubern":
            ding = auftrag["etappen"][0]["was"].replace("_", " ")
            text = f"Enchanted the {ding}."
        else:
            text = f"Completed: {auftrag['text']}" if status == "fertig" else f"Failed: {grund}"
        self._sag(text, auftrag["von"], auftrag["weg"])


def freie_plaetze(inventar: dict[str, int]) -> int:
    """B4.1: Ungefaehr. Werkzeug zaehlt je Name einen Platz, alles andere stapelt sich zu 64."""
    return max(0, PLAETZE - sum(math.ceil(zahl / STAPEL) for zahl in inventar.values() if zahl > 0))


def touren(anzahl: int, frei: int, stapel: int = STAPEL) -> list[int]:
    """B4.1: so viel je Tour, wie in die freien Plaetze passt. Mindestens ein Stapel, sonst kommt er nie an."""
    je = max(1, frei - RESERVE) * stapel
    return [min(je, anzahl - start) for start in range(0, anzahl, je)]


def aufteilen(etappen: list[Etappe], frei: int) -> list[Etappe]:
    """B4.1: "hol mir 1000 Holz" bei vollem Inventar wird holen, bringen, holen, bringen."""
    neu: list[Etappe] = []
    i = 0
    while i < len(etappen):
        etappe, danach = etappen[i], etappen[i + 1] if i + 1 < len(etappen) else None
        if (etappe.art == "holen" and not etappe.vorhanden and danach and danach.art == "bringen"
                and (danach.was, danach.anzahl) == (etappe.was, etappe.anzahl)):
            for stueck in touren(etappe.anzahl, frei):
                neu += [replace(etappe, anzahl=stueck), replace(danach, anzahl=stueck)]
            i += 2
            continue
        neu.append(etappe)
        i += 1
    return neu


def nachpflanzen(etappen: list[Etappe]) -> list[Etappe]:
    """B4: nach dem Holz, und wenn er es bringt, erst danach. Gibt es schon, kommt kein zweites dazu."""
    neu: list[Etappe] = []
    for i, etappe in enumerate(etappen):
        neu.append(etappe)
        if etappe.art not in ("holen", "bringen") or not _holz(etappe.was):
            continue
        danach = etappen[i + 1] if i + 1 < len(etappen) else None
        if danach and (danach.art == "pflanzen" or (etappe.art == "holen" and danach.art == "bringen" and danach.was == etappe.was)):
            continue
        if etappe.art == "holen" or any(e.art == "holen" and e.was == etappe.was for e in etappen[:i]):
            neu.append(Etappe("pflanzen"))
    return neu


def zusammenfassen(etappen: list[Etappe]) -> list[Etappe]:
    """Fuer "lieber 100": Touren und Nachpflanzen wieder weg, die kommen mit der neuen Menge neu dazu."""
    neu: list[Etappe] = []
    for etappe in etappen:
        if etappe.art == "pflanzen" or (etappe.art in ("holen", "bringen") and any((e.art, e.was) == (etappe.art, etappe.was) for e in neu)):
            continue
        neu.append(etappe)
    return neu


def _holz(was: str) -> bool:
    return was == "log" or (was.endswith("_log") and not was.startswith("stripped_"))


def _baustoffe(material: dict[str, int]) -> str:
    """ "spruce_planks": 90 wird "90 Bretter". Holzart steht schon vorne."""
    teile = {}
    for name, zahl in material.items():
        art = next((art for art in BAUSTOFFE if name == art or name.endswith("_" + art)), name)
        teile[art] = teile.get(art, 0) + zahl
    return ", ".join(f"{zahl} {BAUSTOFFE.get(art, art)}" for art, zahl in teile.items())


def _ort(pos: list[float]) -> str:
    return " ".join(str(round(zahl)) for zahl in pos)


ANTWORTEN = {"inventar": Arbeiter._inventar, "wie_viel": Arbeiter._wie_viel, "befinden": Arbeiter._befinden,
             "hunger": Arbeiter._hunger, "wo": Arbeiter._wo, "orte": Arbeiter._orte, "merken": Arbeiter._merken,
             "vergessen": Arbeiter._vergessen, "uhrzeit": Arbeiter._uhrzeit, "online": Arbeiter._online,
             "hilfe": lambda *_: KANN, "antwort": lambda _, verstanden, __: verstanden.antwort}

__all__ = ["Arbeiter", "Etappe", "STILL", "OHNE_ZUWACHS", "wort"]
