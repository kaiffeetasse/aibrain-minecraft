"""Spricht mit dem Koerper (body/, gg.kai.body.api). Kennt keine Interna des Mods."""
from __future__ import annotations

import json
import urllib.error
import urllib.request


class KoerperWeg(RuntimeError):
    """Minecraft laeuft nicht oder antwortet nicht. Spaeter noch einmal versuchen."""


class Abgelehnt(RuntimeError):
    """Der Koerper hat geantwortet und nein gesagt. Noch einmal versuchen hilft nicht."""


class Koerper:
    def __init__(self, port: int, token: str) -> None:
        self.url, self.token = f"http://127.0.0.1:{port}", token
        self.ohne_proxy = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _frage(self, pfad: str, daten: dict | None = None) -> dict:
        anfrage = urllib.request.Request(self.url + pfad, None if daten is None else json.dumps(daten).encode(),
                                         {"X-Blockmate-Token": self.token, "Content-Type": "application/json"})
        try:
            with self.ohne_proxy.open(anfrage, timeout=8) as antwort:
                return json.loads(antwort.read())
        except urllib.error.HTTPError as fehler:
            text = fehler.read().decode(errors="replace")
            try:
                text = json.loads(text)["fehler"]
            except (ValueError, KeyError, TypeError):
                pass
            # 409: nicht im Spiel, 5xx: das Spiel haengt gerade. Beides geht vorbei.
            raise (Abgelehnt if fehler.code in (400, 401, 404) else KoerperWeg)(text) from fehler
        except (OSError, ValueError) as fehler:
            raise KoerperWeg(str(fehler)) from fehler

    def zustand(self) -> dict:
        return self._frage("/zustand")

    def gegenstaende(self) -> dict[str, list[str]]:
        return self._frage("/gegenstaende")

    def ereignisse(self, seit: int) -> dict:
        return self._frage(f"/ereignisse?seit={seit}")

    def plan(self, name: str, holz: str = "") -> dict:
        """B12: Bauplan ansehen, bevor gebaut wird. Ist holz leer, waehlt der Koerper es jetzt, nicht erst beim Bauen."""
        return self._frage(f"/plan?name={name}&holz={holz}")

    def plaene(self) -> list[dict]:
        """Built-in and imported plans available in the body."""
        return self._frage("/plaene").get("plaene", [])

    def truhe(self, x: int, y: int, z: int) -> dict:
        """B20: die Truhe nahe x y z, und ob er sie oeffnen darf: {"pos": [x, y, z], "frei": bool}."""
        return self._frage(f"/truhe?x={x}&y={y}&z={z}")

    def freigeben(self, pos: list[int], frei: bool = True) -> dict:
        return self._frage("/truhe", {"x": pos[0], "y": pos[1], "z": pos[2], "frei": frei})

    def auftrag(self, nummer: str, befehl: str) -> None:
        self._frage("/auftrag", {"id": nummer, "befehl": befehl})

    def stopp(self) -> None:
        self._frage("/stopp", {})

    def chat(self, text: str, an: str | None = None) -> None:
        self._frage("/chat", {"text": text, "an": an or ""})
