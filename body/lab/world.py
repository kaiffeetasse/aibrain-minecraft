"""Testwelt: startet Server und Client aus build/lab.json und beendet beide immer wieder.

Wegwerfwelt auf 127.0.0.1: flach fuers Labor (Serverbefehle erlaubt), normal fuer echte Laeufe (nur lesen).
"""
from __future__ import annotations

import errno
import json
import os
import re
import secrets
import shutil
import signal
import socket
import struct
import subprocess
import sys
import time
from collections.abc import Sequence
from pathlib import Path

BODY = Path(__file__).resolve().parent.parent
PORT, RCON_PORT, API_PORT = 25571, 25572, 25573
PROPERTIES = """server-ip=127.0.0.1
server-port={port}
enable-rcon=true
rcon.port={rcon}
rcon.password={password}
online-mode=false
enforce-secure-profile=false
level-type=minecraft\\:{world}
generate-structures={structures}
spawn-protection=0
view-distance={view}
simulation-distance=6
difficulty=easy
"""
OPTIONS = """version:3955
pauseOnLostFocus:false
soundCategory_master:0.0
renderDistance:6
maxFps:30
enableVsync:false
tutorialStep:none
skipMultiplayerWarning:true
joinedFirstServer:true
onboardAccessibility:false
narrator:0
graphicsMode:0
guiScale:2
"""


class LabError(RuntimeError):
    pass


class Rcon:
    def __init__(self, port: int, password: str) -> None:
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=20)
        if self._send(3, password)[0] == -1:
            raise LabError("RCON-Anmeldung abgelehnt")

    def _send(self, kind: int, text: str) -> tuple[int, str]:
        body = struct.pack("<ii", 7, kind) + text.encode() + b"\0\0"
        self.sock.sendall(struct.pack("<i", len(body)) + body)
        data = self._read(struct.unpack("<i", self._read(4))[0])
        return struct.unpack("<i", data[:4])[0], data[8:-2].decode(errors="replace")

    def _read(self, size: int) -> bytes:
        data = b""
        while len(data) < size:
            part = self.sock.recv(size - len(data))
            if not part:
                raise LabError("Server hat die RCON-Verbindung beendet")
            data += part
        return data

    def run(self, command: str) -> str:
        return self._send(2, command)[1]


def headless(command: list[str]) -> list[str]:
    """Linux ohne Bildschirm: der Client bekommt einen virtuellen, gerechnet wird ohne Grafikkarte."""
    if not sys.platform.startswith("linux") or os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
        return command
    if not shutil.which("xvfb-run"):
        raise LabError("xvfb-run fehlt: sudo apt install xvfb libgl1-mesa-dri libglx-mesa0")
    return ["env", "LIBGL_ALWAYS_SOFTWARE=1", "xvfb-run", "-a", "-s", "-screen 0 1280x720x24", *command]


def stop(process: subprocess.Popen, seconds: float) -> None:
    """Die ganze Prozessgruppe beenden und warten, bis niemand mehr darin ist. Nur auf das Startskript zu warten
    reicht nicht: Minecraft darunter hielt noch Port und session.lock, und das naechste Labor brach ab."""
    for sign in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, sign)
        except ProcessLookupError:
            return
        except PermissionError:
            if process.poll() is not None:
                return
            continue
        ende = time.monotonic() + seconds
        while time.monotonic() < ende:
            process.poll()  # den Anfuehrer abholen, sonst zaehlt er als Zombie mit
            try:
                os.killpg(process.pid, 0)
            except ProcessLookupError:
                return
            except PermissionError:
                pass  # macOS: Gruppe im Abbau, noch nicht verschwunden
            time.sleep(0.2)


def wait_free(ports: Sequence[int], seconds: float) -> None:
    """Minecraft haelt einen Port nach dem Beenden oft noch ein paar Sekunden. Erst danach gilt er als belegt."""
    ende = time.monotonic() + seconds
    while True:
        try:
            for port in ports:
                with socket.socket() as probe:
                    # Wie der Java-Server: Verbindungen in TIME_WAIT dürfen bleiben.
                    probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                    probe.bind(("127.0.0.1", port))
            return
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE:
                raise
            rest = ende - time.monotonic()
            if rest <= 0:
                raise LabError(f"Port {port} ist belegt, läuft noch ein Labor?") from exc
            time.sleep(min(0.25, rest))


class Lab:
    def __init__(self, flat: bool = True) -> None:
        self.flat = flat

    def __enter__(self) -> Lab:
        self.started: list[subprocess.Popen] = []
        commands = json.loads((BODY / "build/lab.json").read_text())
        self.server, self.client = Path(commands["server"]["dir"]), Path(commands["client"]["dir"])
        self.server_log, self.client_log = self.server / "lab.log", self.client / "lab.log"
        wait_free((PORT, RCON_PORT, API_PORT), 30)
        shutil.rmtree(self.server / "world", ignore_errors=True)
        # Baritone merkt sich Bloecke je Serveradresse. Ohne das kennt der Bot noch die Welt vom letzten Mal.
        shutil.rmtree(self.client / "baritone" / f"127.0.0.1:{PORT}", ignore_errors=True)
        self.server.mkdir(parents=True, exist_ok=True)
        (self.client / "altoclef").mkdir(parents=True, exist_ok=True)
        password, self.api_token = secrets.token_hex(12), secrets.token_hex(16)
        (self.server / "eula.txt").write_text("eula=true\n")
        (self.server / "server.properties").write_text(PROPERTIES.format(
            port=PORT, rcon=RCON_PORT, password=password, world="flat" if self.flat else "normal",
            structures=str(not self.flat).lower(), view=6 if self.flat else 10))
        (self.client / "options.txt").write_text(OPTIONS)
        (self.client / "altoclef/command.txt").write_text("@idle")
        try:
            self._start(commands["server"], self.server_log)
            self.wait(lambda: "RCON running" in self.server_log.read_text(errors="replace"), 300, "Server startet nicht")
            self.rcon = Rcon(RCON_PORT, password)
            if self.flat:
                self.rc("gamerule doMobSpawning false", "gamerule doDaylightCycle false",
                        "gamerule keepInventory true", "setworldspawn 0 -60 0")
            self._start({**commands["client"], "command": headless(commands["client"]["command"])}, self.client_log,
                        {"BODY_API_PORT": str(API_PORT), "BODY_API_TOKEN": self.api_token})
            self.wait(lambda: "[lab] Befehl @idle" in self.client_log.read_text(errors="replace"), 300,
                      "Client kommt nicht ins Spiel")
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_error) -> None:
        for process in reversed(self.started):  # erst der Client
            stop(process, 20)

    def _start(self, run: dict, log: Path, env: dict[str, str] | None = None) -> None:
        with log.open("w") as out:
            self.started.append(subprocess.Popen(run["command"], cwd=run["dir"], stdout=out, stderr=subprocess.STDOUT,
                                                 stdin=subprocess.DEVNULL, start_new_session=True,
                                                 env={**os.environ, **(env or {})}))

    def wait(self, ready, seconds: float, problem: str) -> None:
        end = time.time() + seconds
        while not ready():
            dead = [p for p in self.started if p.poll() is not None]
            if dead or time.time() > end:
                raise LabError(f"{problem}{' (Prozess beendet)' if dead else ''}\n{self.tail()}")
            time.sleep(0.3)

    def tail(self, count: int = 25) -> str:
        return "\n".join(f"--- {log.parent.name}\n" + "\n".join(log.read_text(errors="replace").splitlines()[-count:])
                         for log in (self.server_log, self.client_log) if log.exists())

    def rc(self, *commands: str) -> list[str]:
        return [self.rcon.run(command) for command in commands]

    def number(self, player: str, path: str) -> float:
        answer = self.rc(f"data get entity {player} {path}")[0]
        match = re.search(r"data: (-?[\d.]+)", answer)
        if not match:
            raise LabError(f"{player}.{path} nicht lesbar: {answer}\n{self.tail()}")
        return float(match[1])

    def deaths(self, player: str) -> int:
        """Aus der Spielstatistik, nicht aus Chatzeilen."""
        self.rc("scoreboard objectives add labDeaths deathCount")
        match = re.search(r"has (\d+)", self.rc(f"scoreboard players get {player} labDeaths")[0])
        return int(match[1]) if match else 0

    def mark(self) -> int:
        return self.client_log.stat().st_size

    def lines(self, mark: int) -> list[str]:
        with self.client_log.open("rb") as log:
            log.seek(mark)
            return log.read().decode(errors="replace").splitlines()
