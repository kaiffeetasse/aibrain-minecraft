#!/usr/bin/env python3
"""A local Minecraft test server for this machine: 1.21.1, offline mode so the bot can join.

  python3 scripts/server.py --eula      # first time: accept the Minecraft EULA
  python3 scripts/server.py             # afterwards. Ctrl+C or "stop" ends it, the world stays

Then connect with your own Minecraft 1.21.1 client on the address printed at start. Invite Blockmate:
  BLOCKMATE_OWNERS=YourName python3 brain/blockmate.py     and open http://127.0.0.1:8421 "New Agent"
If 25565 is taken (for example by a server of another version), it picks the next free port.

The server comes from the Gradle cache, otherwise once from Mojang (50 MB, checksum verified). Offline mode lets
anyone join with any name, so it listens on this machine only. --open exposes it to the home network.
Become op: in the server window type "op YourName".
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Callable

REPO = Path(__file__).resolve().parent.parent
ORDNER = REPO / "run/testserver"  # run/ steht in .gitignore
# Minecraft 1.21.1, wie body/: https://piston-meta.mojang.com/mc/game/version_manifest_v2.json
URL = "https://piston-data.mojang.com/v1/objects/59353fb40c36d304f2035d51e7d6e6baa98dc05c/server.jar"
SHA1 = "59353fb40c36d304f2035d51e7d6e6baa98dc05c"
CACHE = [Path.home() / ".gradle/caches/fabric-loom/1.21.1/minecraft-server.jar"]
EULA = "https://aka.ms/MinecraftEULA"


def lese(datei: Path) -> dict[str, str]:
    werte = {}
    if datei.exists():
        for zeile in datei.read_text(encoding="utf-8").splitlines():
            if "=" in zeile and not zeile.lstrip().startswith("#"):
                schluessel, wert = zeile.split("=", 1)
                werte[schluessel.strip()] = wert.strip()
    return werte


def einstellen(ordner: Path, port: int, flach: bool, offen: bool) -> None:
    """Only what the bot needs. Everything else stays as it is in server.properties."""
    werte = lese(ordner / "server.properties")
    werte.update({
        "online-mode": "false",  # the bot has no paid account
        "enforce-secure-profile": "false",
        "spawn-protection": "0",  # otherwise it cannot break blocks around spawn
        "server-port": str(port),
        "server-ip": "" if offen else "127.0.0.1",
    })
    if not (ordner / "world").exists():
        werte["level-type"] = "minecraft\\:flat" if flach else "minecraft\\:normal"
        werte.setdefault("motd", "Blockmate test server")
        werte.setdefault("difficulty", "easy")
    (ordner / "server.properties").write_text("".join(f"{k}={v}\n" for k, v in werte.items()), encoding="utf-8")


def belegt(port: int) -> bool:
    with socket.socket() as probe:
        return probe.connect_ex(("127.0.0.1", port)) == 0


LABOR = range(25571, 25574)  # body/lab/world.py


def freier_port(ab: int) -> int:
    """The next free port after start, skipping the lab ports."""
    for port in range(ab + 1, ab + 100):
        if port not in LABOR and not belegt(port):
            return port
    sys.exit(f"No free port between {ab} and {ab + 99}.")


def eula(ordner: Path, zugestimmt: bool) -> bool:
    """Only a human may accept, with --eula. Once is enough."""
    datei = ordner / "eula.txt"
    if lese(datei).get("eula") == "true":
        return True
    if zugestimmt:
        datei.write_text(f"# Accepted with scripts/server.py --eula, see {EULA}\neula=true\n", encoding="utf-8")
    return zugestimmt


def _pruefsumme(daten: bytes) -> str:
    return hashlib.sha1(daten).hexdigest()


def besorgen(ordner: Path, caches: list[Path], sha1: str, laden: Callable[[], bytes]) -> Path:
    jar = ordner / "server.jar"
    if jar.exists() and _pruefsumme(jar.read_bytes()) == sha1:
        return jar
    for cache in caches:
        if cache.exists() and _pruefsumme(cache.read_bytes()) == sha1:
            shutil.copyfile(cache, jar)
            return jar
    print("Downloading the Minecraft 1.21.1 server from Mojang (50 MB) ...", flush=True)
    daten = laden()
    if _pruefsumme(daten) != sha1:
        sys.exit("The download has the wrong checksum. Nothing saved.")
    neu = jar.with_suffix(".neu")
    neu.write_bytes(daten)
    os.replace(neu, jar)
    return jar


def herunterladen() -> bytes:
    with urllib.request.urlopen(URL, timeout=120) as antwort:  # noqa: S310  feste https-Adresse von Mojang
        return antwort.read()


def hauptversion(ausgabe: str) -> int:
    treffer = re.search(r'version "(\d+)(?:\.(\d+))?', ausgabe)
    if not treffer:
        return 0
    return int(treffer[2]) if treffer[1] == "1" else int(treffer[1])


def java() -> str:
    """Java 21 or newer: JAVA_HOME, PATH, otherwise the Java used to build body/."""
    kandidaten = [str(Path(os.environ["JAVA_HOME"]) / "bin/java")] if os.environ.get("JAVA_HOME") else []
    kandidaten.append(shutil.which("java") or "")
    try:
        kandidaten.append(json.loads((REPO / "body/build/lab.json").read_text())["server"]["command"][0])
    except (OSError, ValueError, KeyError, IndexError):
        pass
    for kandidat in filter(None, kandidaten):
        try:
            ausgabe = subprocess.run([kandidat, "-version"], capture_output=True, text=True, timeout=30).stderr
        except (OSError, subprocess.TimeoutExpired):
            continue
        if hauptversion(ausgabe) >= 21:
            return kandidat
    sys.exit("No Java 21 found. Set JAVA_HOME or install Java 21.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--eula", action="store_true", help=f"I accept the Minecraft EULA ({EULA})")
    parser.add_argument("--folder", type=Path, default=ORDNER, help="where server and world live")
    parser.add_argument("--port", type=int, help="otherwise last used or 25565, or the next free if taken")
    parser.add_argument("--flat", action="store_true", help="flat world, only when none exists yet")
    parser.add_argument("--open", action="store_true", help="also for other machines on the network. No authentication!")
    parser.add_argument("--memory", default="2G", help="memory for the server")
    parser.add_argument("--setup-only", action="store_true", help="prepare everything, but do not start")
    args = parser.parse_args()
    ordner = args.folder.expanduser().resolve()
    ordner.mkdir(parents=True, exist_ok=True)
    jar = besorgen(ordner, CACHE, SHA1, herunterladen)
    port = args.port or int(lese(ordner / "server.properties").get("server-port") or 25565)
    if belegt(port):
        if args.port:
            sys.exit(f"Port {port} is taken. Another server? Choose a different port with --port.")
        frei = freier_port(port)
        print(f"Something is already running on port {port}, maybe another Minecraft server. This one uses {frei}.")
        port = frei
    einstellen(ordner, port, args.flat, args.open)
    if not eula(ordner, args.eula):
        print(f"Minecraft servers only run after accepting the EULA: {EULA}\n"
              f"Read and agree? Then: python3 scripts/server.py --eula", file=sys.stderr)
        return 2
    if args.setup_only:
        print(f"Ready in {ordner}")
        return 0
    print(f"Server starting in {ordner}. Stop: stop or Ctrl+C\n"
          f"  In your own Minecraft (1.21.1): localhost:{port}\n"
          f"  For the agent in the UI: 127.0.0.1:{port}", flush=True)
    try:
        return subprocess.call([java(), f"-Xmx{args.memory}", "-jar", str(jar), "nogui"], cwd=ordner)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
