"""The UI: one page and a few routes.

GET /api/agenten, GET /api/stand?agent=ID, POST /api/agenten {name, server, rolle, chefs, wechseln},
POST /api/agent {agent, tun, ...} with tun: beitreten, verlassen, auftrag {text}, stopp, aendern, loeschen,
vergessen {name, von}, truhe {pos}. If another one is already playing, 409 returns "belegt" and "wechseln": true helps.
GET /bild/NAME.png: an item image, from Minecraft itself when it is on this machine.
/api/anmelden {kennwort}, /api/abmelden. With a token: sign in first, then the cookie is enough.

Older, for a single bot: GET /api/stand, POST /api/auftrag {text}, /api/stopp, /api/beitreten {server},
/api/verlassen.
"""
from __future__ import annotations

import glob
import hmac
import json
import re
import threading
import time
import urllib.parse
import zipfile
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from agents import Belegt
from game import Geht_nicht

SEITE = Path(__file__).with_name("index.html")
LOKAL = ("127.0.0.1", "localhost", "::1")
BREMSE = 1.0  # Sekunden je falschem Kennwort, immer nur eins zugleich
BILD = re.compile(r"/bild/([a-z0-9_]{1,64})\.png")
SONDER = {"herz": "gui/sprites/hud/heart/full", "herz_halb": "gui/sprites/hud/heart/half",  # aus der Leiste im Spiel
          "herz_leer": "gui/sprites/hud/heart/container", "hunger": "gui/sprites/hud/food_full",
          "hunger_halb": "gui/sprites/hud/food_half", "hunger_leer": "gui/sprites/hud/food_empty"}
SEITEN = ("layer0", "front", "north", "side", "all")  # diese Seite eines Blocks erkennt man am besten
TUN = ("beitreten", "verlassen", "auftrag", "stopp", "aendern", "loeschen", "vergessen", "truhe", "ort", "freigeben")


def finde_bilder() -> Path | None:
    """Das Minecraft des Labors hat alle Bilder dabei. Ins Repo gehoeren sie nicht, sie gehoeren Mojang."""
    body = Path(__file__).resolve().parent.parent / "body"
    kandidaten = sorted(glob.glob(str(body / ".gradle/loom-cache/minecraftMaven/net/minecraft/minecraft-merged*/*/*.jar")))
    kandidaten += sorted(glob.glob(str(Path.home() / ".gradle/caches/fabric-loom/1.21.1/minecraft-client.jar")))
    return Path(kandidaten[0]) if kandidaten else None


def _aus_modell(jar: zipfile.ZipFile, vorhanden: set[str], name: str) -> list[str]:
    """Werkbank, Ofen, Treppen: Das Bild heisst anders als das Item, der Name steht im Modell oder in dessen Vorlage.
    Nur "particle" (Truhe, Schild, Bett) zeigt das falsche Bild, dann lieber keins."""
    bilder: dict[str, str] = {}
    modell, gesehen = f"item/{name}", set()
    while modell not in gesehen and f"assets/minecraft/models/{modell}.json" in vorhanden:
        gesehen.add(modell)
        inhalt = json.loads(jar.read(f"assets/minecraft/models/{modell}.json"))
        bilder = {**inhalt.get("textures", {}), **bilder}
        modell = inhalt.get("parent", "").removeprefix("minecraft:")
    orte = []
    for seite in sorted(bilder, key=lambda s: SEITEN.index(s) if s in SEITEN else len(SEITEN)):
        ort, schritte = bilder[seite], 0
        while ort.startswith("#") and schritte < len(bilder):
            ort, schritte = bilder.get(ort[1:], ""), schritte + 1
        if seite != "particle" and ort and not ort.startswith("#"):
            orte.append(ort.removeprefix("minecraft:"))
    return orte


class Oberflaeche(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, arbeiter, adresse: str, port: int, token: str = "", spiel=None, leitung=None,
                 bilder: Path | None = None) -> None:
        if adresse not in LOKAL and len(token) < 16:
            raise ValueError("On the network only with a token: set BLOCKMATE_WEB_TOKEN to at least 16 characters")
        self.arbeiter, self.token, self.spiel, self.leitung, self.bilder = arbeiter, token, spiel, leitung, bilder
        self.bildlager: dict[str, bytes | None] = {}
        self.sitzung = hmac.digest(token.encode(), b"blockmate-sitzung", "sha256").hex()  # neues Token, alle abgemeldet
        self.bremse = threading.Lock()
        super().__init__((adresse, port), Anfrage)


def _gleich(gegeben: str, richtig: str) -> bool:
    return bool(richtig) and hmac.compare_digest(gegeben.encode(), richtig.encode())


class Anfrage(BaseHTTPRequestHandler):
    server: Oberflaeche

    def log_message(self, *_args) -> None:
        pass

    def _antwort(self, code: int, inhalt, art: str = "application/json", cookie: str = "") -> None:
        daten = inhalt if isinstance(inhalt, bytes) else json.dumps(inhalt, ensure_ascii=False).encode()
        self.send_response(code)
        for name, wert in (("Content-Type", f"{art}; charset=utf-8"), ("Content-Length", str(len(daten))),
                           ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                           ("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src "
                            "'unsafe-inline'; connect-src 'self'; img-src 'self'; frame-ancestors 'none'; base-uri 'none'")):
            self.send_header(name, wert)
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(daten)

    def _verboten(self, kopf: bool = True) -> bool:
        """Ohne Token schuetzt nur, dass die Seite lokal ist: kein fremder Hostname, kein Aufruf von fremden Seiten."""
        if self.server.token:
            if not self._angemeldet():
                self._antwort(401, {"fehler": "Please sign in"})
                return True
        elif self.headers.get("Host", "").rsplit(":", 1)[0].strip("[]") not in LOKAL:
            self._antwort(403, {"fehler": "Local access only"})
            return True
        # Diesen Kopf kann eine fremde Seite nicht mitschicken, ohne dass der Browser vorher fragt.
        if kopf and self.headers.get("X-Blockmate") != "1":
            self._antwort(403, {"fehler": "Only from its own page"})
            return True
        return False

    def _angemeldet(self) -> bool:
        try:
            cookie = SimpleCookie(self.headers.get("Cookie", "")).get("blockmate")
        except CookieError:
            cookie = None
        return (_gleich(self.headers.get("X-Blockmate-Token", ""), self.server.token)
                or _gleich(cookie.value if cookie else "", self.server.sitzung))

    def _anmelden(self, kennwort) -> None:
        with self.server.bremse:
            if not _gleich(kennwort if isinstance(kennwort, str) else "", self.server.token):
                time.sleep(BREMSE)
                self._antwort(401, {"fehler": "The password is wrong"})
                return
        self._antwort(200, {"ok": True}, cookie=self._cookie(self.server.sitzung, 180 * 86400))

    def _cookie(self, wert: str, sekunden: int) -> str:
        sicher = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
        return f"blockmate={wert}; Path=/; Max-Age={sekunden}; HttpOnly; SameSite=Strict{sicher}"

    def _bild(self, name: str) -> None:
        """Bilder verraten nichts und steuern nichts: Ein <img> darf sie ohne eigenen Kopf holen."""
        if self._verboten(kopf=False):
            return
        lager = self.server.bildlager
        if name not in lager and self.server.bilder is not None:
            try:
                with zipfile.ZipFile(self.server.bilder) as jar:
                    vorhanden = set(jar.namelist())
                    orte = [SONDER[name]] if name in SONDER else [f"item/{name}", f"block/{name}", *_aus_modell(jar, vorhanden, name)]
                    datei = next((f"assets/minecraft/textures/{o}.png" for o in orte
                                  if f"assets/minecraft/textures/{o}.png" in vorhanden), None)
                    lager[name] = jar.read(datei) if datei else None
            except (OSError, ValueError, zipfile.BadZipFile):
                lager[name] = None
        bild = lager.get(name) if self.server.bilder is not None else None
        if bild is None:
            self._antwort(404, {"fehler": "No image"})
            return
        self.send_response(200)
        for kopf, wert in (("Content-Type", "image/png"), ("Content-Length", str(len(bild))),
                           ("Cache-Control", "max-age=86400"), ("X-Content-Type-Options", "nosniff")):
            self.send_header(kopf, wert)
        self.end_headers()
        self.wfile.write(bild)

    def do_GET(self) -> None:
        bild = BILD.fullmatch(self.path)
        if bild:
            self._bild(bild[1])
        elif self.path == "/":
            self._antwort(200, SEITE.read_bytes(), "text/html")
        elif self.path.startswith("/api/plan?") and "/api/plan_suche" not in self.path:
            if not self._verboten():
                params = urllib.parse.parse_qs(self.path.split("?", 1)[1])
                name = (params.get("name") or [""])[0]
                try:
                    if self.server.leitung is not None:
                        arbetter = self.server.leitung.aktiver()
                    else:
                        arbetter = self.server.arbeiter
                    info = arbetter.plan_info(name)
                except Exception as fehler:
                    self._antwort(404, {"fehler": str(fehler)})
                else:
                    self._antwort(200, {"plan": info})
        elif self.path == "/api/plaene" or self.path.startswith("/api/plaene?agent="):
            if not self._verboten():
                try:
                    if self.server.leitung is not None:
                        arbetter = self.server.leitung.aktiver()
                    else:
                        arbetter = self.server.arbeiter
                    plaene = arbetter.bauplaene() if arbetter is not None and hasattr(arbetter, "bauplaene") else []
                except Exception:
                    plaene = []
                self._antwort(200, {"plaene": plaene or []})
        elif self.path == "/api/agenten" or self.path.startswith("/api/stand?agent="):
            if self.server.leitung is None:
                self._antwort(404, {"fehler": "Does not exist"})
            elif not self._verboten():
                if self.path == "/api/agenten":
                    self._antwort(200, {**self.server.leitung.uebersicht(), "anmeldung": bool(self.server.token)})
                else:
                    self._leite(lambda: self.server.leitung.stand(self.path.split("=", 1)[1]))
        elif self.path != "/api/stand":
            self._antwort(404, {"fehler": "Does not exist"})
        elif not self._verboten():
            spiel = self.server.spiel
            self._antwort(200, {**self.server.arbeiter.stand(), "spiel": spiel.stand() if spiel else None,
                                "anmeldung": bool(self.server.token)})

    def do_POST(self) -> None:
        anmelden = self.path == "/api/anmelden" and self.server.token and self.headers.get("X-Blockmate") == "1"
        if not anmelden and self._verboten():
            return
        try:
            daten = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length", 0)), 10_000))) or b"{}")
        except ValueError:
            daten = None
        if anmelden:
            self._anmelden(daten.get("kennwort") if isinstance(daten, dict) else None)
            return
        if self.path == "/api/abmelden":
            self._antwort(200, {"ok": True}, cookie=self._cookie("", 0))
            return
        if self.path == "/api/plan_suche":
            if not isinstance(daten, dict) or not isinstance(daten.get("text"), str) or not 0 < len(daten["text"].strip()) <= 200:
                self._antwort(400, {"fehler": "Say what plan to search for"})
                return
            try:
                if self.server.leitung is not None:
                    arbetter = self.server.leitung.aktiver()
                else:
                    arbetter = self.server.arbeiter
                result = arbetter.bauplan_suchen(daten["text"].strip())
            except Exception as fehler:
                self._antwort(200, {"ok": False, "fehler": str(fehler)})
            else:
                self._antwort(200, result)
            return
        if self.path in ("/api/agenten", "/api/agent"):
            if self.server.leitung is None:
                self._antwort(404, {"fehler": "Does not exist"})
            elif not isinstance(daten, dict):
                self._antwort(400, {"fehler": "I do not understand that"})
            elif self.path == "/api/agenten":
                self._leite(lambda: {"agent": self.server.leitung.anlegen(daten, daten.get("wechseln") is True)})
            else:
                self._agent(daten)
            return
        if self.path in ("/api/beitreten", "/api/verlassen") and self.server.spiel:
            try:
                if self.path == "/api/verlassen":
                    self.server.arbeiter.verlassen()
                    self.server.spiel.verlassen()
                else:
                    self.server.spiel.beitreten(daten.get("server") if isinstance(daten, dict) else None)
                self._antwort(200, {"ok": True})
            except Geht_nicht as fehler:
                self._antwort(409, {"fehler": str(fehler)})
            return
        if self.path == "/api/stopp":
            self.server.arbeiter.stopp()
            self._antwort(200, {"ok": True})
        elif self.path != "/api/auftrag":
            self._antwort(404, {"fehler": "Does not exist"})
        elif not isinstance(daten, dict) or not isinstance(daten.get("text"), str) or not 0 < len(daten["text"].strip()) <= 300:
            self._antwort(400, {"fehler": "A sentence with 1 to 300 characters, please"})
        else:
            self.server.arbeiter.hoere(daten["text"])
            self._antwort(200, {"ok": True})

    def _leite(self, tun) -> None:
        """Geht_nicht ist immer ein Satz fuer den Menschen."""
        try:
            self._antwort(200, tun() or {"ok": True})
        except Belegt as fehler:
            self._antwort(409, {"fehler": str(fehler), "belegt": True})
        except Geht_nicht as fehler:
            self._antwort(409, {"fehler": str(fehler)})

    def _agent(self, daten: dict) -> None:
        leitung, nummer, tun = self.server.leitung, daten.get("agent"), daten.get("tun")
        text, pos = daten.get("text"), daten.get("pos")
        if not isinstance(nummer, str) or tun not in TUN:
            self._antwort(400, {"fehler": "I do not understand that"})
        elif tun == "auftrag" and not (isinstance(text, str) and 0 < len(text.strip()) <= 300):
            self._antwort(400, {"fehler": "A sentence with 1 to 300 characters, please"})
        elif tun in ("truhe", "freigeben") and not (isinstance(pos, list) and len(pos) == 3 and all(type(z) is int for z in pos)):
            self._antwort(400, {"fehler": "The chest needs three whole numbers"})
        elif tun == "vergessen" and not all(isinstance(daten.get(k), str) for k in ("name", "von")):
            self._antwort(400, {"fehler": "Which place?"})
        else:
            wechseln = daten.get("wechseln") is True
            self._leite({"beitreten": lambda: leitung.beitreten(nummer, wechseln),
                         "verlassen": lambda: leitung.verlassen(nummer),
                         "auftrag": lambda: leitung.auftrag(nummer, text),
                         "stopp": lambda: leitung.stopp(nummer),
                         "aendern": lambda: {"agent": leitung.aendern(nummer, daten)},
                         "loeschen": lambda: leitung.loeschen(nummer),
                         "vergessen": lambda: leitung.vergessen(nummer, daten["name"], daten["von"]),
                         "truhe": lambda: leitung.zuruecknehmen(nummer, pos),
                         "ort": lambda: leitung.ort(nummer, daten),
                         "freigeben": lambda: leitung.freigeben(nummer, pos)}[tun])
