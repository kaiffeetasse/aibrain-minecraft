"""Die Oberflaeche: eine Seite und drei Wege, GET /api/stand, POST /api/auftrag {text}, POST /api/stopp."""
from __future__ import annotations

import hmac
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SEITE = Path(__file__).with_name("index.html")
LOKAL = ("127.0.0.1", "localhost", "::1")


class Oberflaeche(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, arbeiter, adresse: str, port: int, token: str = "") -> None:
        if adresse not in LOKAL and len(token) < 16:
            raise ValueError("Im Netz nur mit Token: BLOCKMATE_WEB_TOKEN mit mindestens 16 Zeichen setzen")
        self.arbeiter, self.token = arbeiter, token
        super().__init__((adresse, port), Anfrage)


class Anfrage(BaseHTTPRequestHandler):
    server: Oberflaeche

    def log_message(self, *_args) -> None:
        pass

    def _antwort(self, code: int, inhalt, art: str = "application/json") -> None:
        daten = inhalt if isinstance(inhalt, bytes) else json.dumps(inhalt, ensure_ascii=False).encode()
        self.send_response(code)
        for name, wert in (("Content-Type", f"{art}; charset=utf-8"), ("Content-Length", str(len(daten))),
                           ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                           ("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src "
                            "'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")):
            self.send_header(name, wert)
        self.end_headers()
        self.wfile.write(daten)

    def _verboten(self) -> bool:
        """Ohne Token schuetzt nur, dass die Seite lokal ist: kein fremder Hostname, kein Aufruf von fremden Seiten."""
        if self.server.token:
            gegeben = self.headers.get("X-Blockmate-Token", "")
            if not hmac.compare_digest(gegeben.encode(), self.server.token.encode()):
                self._antwort(401, {"fehler": "Token fehlt oder ist falsch"})
                return True
        elif self.headers.get("Host", "").rsplit(":", 1)[0].strip("[]") not in LOKAL:
            self._antwort(403, {"fehler": "Nur lokal erreichbar"})
            return True
        # Diesen Kopf kann eine fremde Seite nicht mitschicken, ohne dass der Browser vorher fragt.
        if self.headers.get("X-Blockmate") != "1":
            self._antwort(403, {"fehler": "Nur aus der eigenen Seite"})
            return True
        return False

    def do_GET(self) -> None:
        if self.path == "/":
            self._antwort(200, SEITE.read_bytes(), "text/html")
        elif self.path != "/api/stand":
            self._antwort(404, {"fehler": "Gibt es nicht"})
        elif not self._verboten():
            self._antwort(200, self.server.arbeiter.stand())

    def do_POST(self) -> None:
        if self._verboten():
            return
        try:
            daten = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 10_000)) or b"{}")
        except ValueError:
            daten = None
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
