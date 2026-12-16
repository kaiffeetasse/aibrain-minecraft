"""Startet und beendet Minecraft: einem Server beitreten, ihn verlassen, nach einem Absturz zurueckkommen.

Solange der Bot spielt, haelt er dieselbe Sperre wie ein Testlauf. Beides zugleich passt nicht in den Speicher.
"""
from __future__ import annotations

import json
import os
import re
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Callable

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "scripts"), str(REPO / "body/lab")]
import nachtlauf  # noqa: E402
import world  # noqa: E402

DRAUSSEN = 300  # Sekunden, die der erste Beitritt samt Start von Minecraft dauern darf
GEDULD = 45     # so lange darf das Verbinden selbst dauern, oder eine Unterbrechung, bis Minecraft neu startet
LANGE_WEG = 1800  # wer schon drin war, versucht es so lange wieder, etwa bei einem Neustart des Servers
PROTOKOLL = 767   # Minecraft 1.21 und 1.21.1
VERSUCHE = 3    # so oft hintereinander darf Minecraft abstuerzen
ADRESSE = re.compile(r"([A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?)(?::(\d{1,5}))?")
GRUND = re.compile(r"(?:disconnected with reason: |Couldn't connect to server: ?)(.+)", re.IGNORECASE)


class Geht_nicht(RuntimeError):
    """Mit einem Satz, den die Oberflaeche anzeigen kann."""


def client(start: list[str], server: str, konto: dict) -> list[str]:
    """Der Startbefehl aus dem Labor, aber mit eigenem Server und Namen und ohne Laborbefehle."""
    befehl = [teil for teil in start if teil != "-Dbody.lab=true"]
    befehl[befehl.index("--username") + 1] = konto["name"]
    befehl[befehl.index("--quickPlayMultiplayer") + 1] = server
    if konto.get("access_token"):
        befehl += ["--accessToken", konto["access_token"], "--uuid", konto["uuid"]]
    return befehl


def startbefehl() -> list[str]:
    datei = world.BODY / "build/lab.json"
    if not datei.exists():
        raise Geht_nicht("Der Mod ist noch nicht gebaut: cd body && ./gradlew labCommands")
    return json.loads(datei.read_text())["client"]["command"]


def freier_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def _zahl(wert: int) -> bytes:
    """VarInt, Minecrafts Zahlenformat."""
    teile = bytearray()
    while wert > 127:
        teile.append(wert & 127 | 128)
        wert >>= 7
    return bytes(teile + bytes([wert]))


def version(server: str) -> int | None:
    """Fragt den Server wie die Serverliste im Spiel. None: keine Antwort."""
    treffer = ADRESSE.fullmatch(server)
    host, port = treffer[1], int(treffer[2] or 25565)

    def lies_zahl(strom) -> int:
        wert = 0
        for stelle in range(5):
            byte = strom.read(1)[0]
            wert |= (byte & 127) << 7 * stelle
            if byte < 128:
                break
        return wert

    try:
        with socket.create_connection((host, port), 5) as verbindung, verbindung.makefile("rb") as strom:
            name = host.encode()
            gruss = b"\x00" + _zahl(PROTOKOLL) + _zahl(len(name)) + name + port.to_bytes(2, "big") + b"\x01"
            verbindung.sendall(_zahl(len(gruss)) + gruss + b"\x01\x00")
            lies_zahl(strom), lies_zahl(strom)
            return int(json.loads(strom.read(min(lies_zahl(strom), 1_000_000)))["version"]["protocol"])
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return None


def pruefe(server) -> str:
    treffer = ADRESSE.fullmatch(server.strip()) if isinstance(server, str) else None
    if not treffer or (treffer[2] and not 1 <= int(treffer[2]) <= 65535):
        raise Geht_nicht("Das ist keine Serveradresse. Beispiel: mc.example.de oder 192.168.1.5:25565")
    return server.strip()


class Spiel:
    def __init__(self, ordner: Path, name: str, umgebung: dict[str, str], konto: Path | None = None,
                 vorschlag: str = "", start: Callable[[], list[str]] = startbefehl, uhr: Callable[[], float] = time.monotonic,
                 huelle: Callable[[list[str]], list[str]] = world.headless) -> None:
        self.ordner, self.name, self.umgebung, self.konto = ordner, name, umgebung, konto
        self.start, self.uhr, self.huelle = start, uhr, huelle
        self.lock = threading.RLock()
        self.log, self.datei = ordner / "minecraft.log", ordner / "spiel.json"
        self.prozess: subprocess.Popen | None = None
        self.sperre = None
        self.wie, self.grund, self.abstuerze, self.zuletzt = "aus", None, 0, 0.0
        self.raus: float | None = None  # seit wann er verbindet oder unterbrochen ist
        ordner.mkdir(parents=True, exist_ok=True)
        try:
            gemerkt = json.loads(self.datei.read_text(encoding="utf-8"))
            self.server, self.soll = pruefe(gemerkt["server"]), gemerkt["soll"] is True
        except (OSError, ValueError, KeyError, TypeError, Geht_nicht):
            self.server, self.soll = vorschlag, False
        self.war_drin = self.soll  # nach einem Neustart des Gehirns so hartnaeckig wie nach einer Unterbrechung

    def stand(self) -> dict:
        return {"stand": self.wie, "server": self.server, "grund": self.grund}

    def beitreten(self, server: str) -> None:
        server = pruefe(server)
        with self.lock:
            if self.soll:
                raise Geht_nicht(f"Ich bin schon bei {self.server}. Erst verlassen.")
            vorher, self.server = self.server, server
            try:
                self._starten()
            except Geht_nicht:
                self.server = vorher
                self._frei()
                raise
            self.abstuerze, self.war_drin = 0, False
            self._merken(True)

    def verlassen(self) -> None:
        with self.lock:
            self._merken(False)
            self.beenden()
            self.wie, self.grund = "aus", None

    def beenden(self) -> None:
        """Nur anhalten. Wer vorher im Spiel war, kommt nach dem naechsten Start zurueck."""
        with self.lock:
            if self.prozess is not None:
                for zeichen in (signal.SIGTERM, signal.SIGKILL):
                    try:
                        os.killpg(self.prozess.pid, zeichen)  # auch xvfb-run und alles darunter
                        self.prozess.wait(15)
                    except (ProcessLookupError, PermissionError):
                        break
                    except subprocess.TimeoutExpired:
                        continue
                self.prozess.poll()
                self.prozess = None
            self._frei()

    def takt(self, im_spiel: bool) -> None:
        with self.lock:
            if not self.soll:
                return
            if self.prozess is None:  # nach einem Neustart des Gehirns
                try:
                    self._starten()
                except Geht_nicht as fehler:
                    self.wie, self.grund = "wartet", str(fehler)
            elif self.prozess.poll() is not None:
                self.abstuerze += 1
                if self.abstuerze >= VERSUCHE:
                    self._aufgeben("Minecraft stürzt immer wieder ab. Mehr steht im Protokoll.")
                    return
                self.beenden()
                self.takt(False)
            elif im_spiel:
                self.wie, self.grund, self.zuletzt = "drin", None, self.uhr()
                self.abstuerze, self.war_drin, self.raus = 0, True, None
            else:
                if self.raus is None and (self.wie == "drin" or "Connecting to" in self._protokoll()):
                    self.raus = self.uhr()
                self.wie = "startet"
                verbindet_zu_lange = self.raus is not None and self.uhr() - self.raus > GEDULD
                if self.uhr() - self.zuletzt > (LANGE_WEG if self.war_drin else DRAUSSEN) \
                        or verbindet_zu_lange and not self.war_drin:
                    self._aufgeben(self._warum())
                elif verbindet_zu_lange:  # Minecraft selbst bleibt nach einem Rauswurf im Menue stehen
                    zuletzt = self.zuletzt
                    self.beenden()
                    self._starten()
                    self.zuletzt = zuletzt

    def _starten(self) -> None:
        if self.sperre is None:
            try:
                self.sperre = nachtlauf.lock()
            except nachtlauf.Stop:
                raise Geht_nicht("Auf diesem Rechner läuft gerade ein Testlauf. Danach geht es.") from None
        konto = {"name": self.name}
        if self.konto:
            import mc_token
            try:
                konto = mc_token.ensure_account(self.konto)
            except mc_token.TokenError as fehler:
                raise Geht_nicht(f"Anmeldung bei Minecraft klappt nicht: {str(fehler)[:120]}") from fehler
        if not (self.ordner / "options.txt").exists():
            (self.ordner / "options.txt").write_text(world.OPTIONS)
        try:
            befehl = self.huelle(client(self.start(), self.server, konto))
            with self.log.open("w") as ausgabe:
                self.prozess = subprocess.Popen(befehl, cwd=self.ordner, env={**os.environ, **self.umgebung},
                                                stdin=subprocess.DEVNULL, stdout=ausgabe, stderr=subprocess.STDOUT,
                                                start_new_session=True)
        except (OSError, world.LabError) as fehler:
            raise Geht_nicht(f"Minecraft startet nicht: {fehler}") from fehler
        self.wie, self.grund, self.zuletzt, self.raus = "startet", None, self.uhr(), None

    def _aufgeben(self, grund: str) -> None:
        self._merken(False)
        self.beenden()
        self.wie, self.grund = "fehler", grund
        print(f"[spiel] {grund}", file=sys.stderr, flush=True)

    def _warum(self) -> str:
        treffer = GRUND.findall(self._protokoll())
        if treffer:
            return f"Der Server sagt: {treffer[-1].strip()[:160]}"
        protokoll = version(self.server)
        if protokoll is None:
            return f"{self.server} ist nicht erreichbar."
        if protokoll != PROTOKOLL:
            return f"{self.server} läuft mit einer anderen Version. Ich spiele Minecraft 1.21.1."
        return (f"{self.server} ist da, lässt mich aber nicht rein. Steht mein Name ({self.name}) auf der Whitelist? "
                "Oder verlangt der Server ein gekauftes Konto?")

    def _protokoll(self) -> str:
        return self.log.read_text(errors="replace") if self.log.exists() else ""

    def _frei(self) -> None:
        if self.sperre is not None:
            self.sperre.close()
            self.sperre = None

    def _merken(self, soll: bool) -> None:
        self.soll = soll
        neu = self.datei.with_suffix(".neu")
        neu.write_text(json.dumps({"server": self.server, "soll": soll}), encoding="utf-8")
        os.replace(neu, self.datei)
