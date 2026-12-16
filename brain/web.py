"""Die Oberflaeche: eine Seite und ein paar Wege.

GET /api/stand, POST /api/auftrag {text}, /api/stopp, /api/beitreten {server}, /api/verlassen,
/api/anmelden {kennwort}, /api/abmelden. Mit Token gilt: erst anmelden, danach reicht das Cookie.
"""
from __future__ import annotations

import hmac
import json
import threading
import time
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from spiel import Geht_nicht

SEITE = Path(__file__).with_name("index.html")
LOKAL = ("127.0.0.1", "localhost", "::1")
BREMSE = 1.0  # Sekunden je falschem Kennwort, immer nur eins zugleich


class Oberflaeche(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, arbeiter, adresse: str, port: int, token: str = "", spiel=None) -> None:
        if adresse not in LOKAL and len(token) < 16:
            raise ValueError("Im Netz nur mit Token: BLOCKMATE_WEB_TOKEN mit mindestens 16 Zeichen setzen")
        self.arbeiter, self.token, self.spiel = arbeiter, token, spiel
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
                            "'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")):
            self.send_header(name, wert)
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(daten)

    def _verboten(self) -> bool:
        """Ohne Token schuetzt nur, dass die Seite lokal ist: kein fremder Hostname, kein Aufruf von fremden Seiten."""
        if self.server.token:
            if not self._angemeldet():
                self._antwort(401, {"fehler": "Bitte anmelden"})
                return True
        elif self.headers.get("Host", "").rsplit(":", 1)[0].strip("[]") not in LOKAL:
            self._antwort(403, {"fehler": "Nur lokal erreichbar"})
            return True
        # Diesen Kopf kann eine fremde Seite nicht mitschicken, ohne dass der Browser vorher fragt.
        if self.headers.get("X-Blockmate") != "1":
            self._antwort(403, {"fehler": "Nur aus der eigenen Seite"})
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
                self._antwort(401, {"fehler": "Das Kennwort stimmt nicht"})
                return
        self._antwort(200, {"ok": True}, cookie=self._cookie(self.server.sitzung, 180 * 86400))

    def _cookie(self, wert: str, sekunden: int) -> str:
        sicher = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
        return f"blockmate={wert}; Path=/; Max-Age={sekunden}; HttpOnly; SameSite=Strict{sicher}"

    def do_GET(self) -> None:
        if self.path == "/":
            self._antwort(200, SEITE.read_bytes(), "text/html")
        elif self.path != "/api/stand":
            self._antwort(404, {"fehler": "Gibt es nicht"})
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
            self._antwort(404, {"fehler": "Gibt es nicht"})
        elif not isinstance(daten, dict) or not isinstance(daten.get("text"), str) or not 0 < len(daten["text"].strip()) <= 300:
            self._antwort(400, {"fehler": "Ein Satz mit 1 bis 300 Zeichen, bitte"})
        else:
            self.server.arbeiter.hoere(daten["text"])
            self._antwort(200, {"ok": True})
