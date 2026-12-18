#!/usr/bin/env python3
"""Ein Minecraft-Server zum Ausprobieren, auf diesem Rechner: 1.21.1, ohne Anmeldung, damit der Bot hinein darf.

  python3 scripts/server.py --eula      # beim ersten Mal: du stimmst der Minecraft-EULA zu
  python3 scripts/server.py             # danach. Strg+C oder "stop" beendet ihn, die Welt bleibt

Dann im eigenen Minecraft (1.21.1) Mehrspieler, die Adresse sagt das Skript beim Start. Blockmate dazuholen:
  BLOCKMATE_CHEFS=DeinName python3 brain/blockmate.py     und in http://127.0.0.1:8421 "Neuer Agent"
Ist 25565 schon belegt, etwa von einem Server mit anderer Version, nimmt er den naechsten freien Port.

Der Server kommt aus dem Gradle-Cache, sonst einmal von Mojang (50 MB, Pruefsumme wird verglichen). Ohne Anmeldung
kann jeder mit jedem Namen hinein, darum hoert er nur auf diesen Rechner. --offen oeffnet ihn fuers Heimnetz.
Op werden: im Server-Fenster "op DeinName".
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
    """Nur was der Bot braucht. Alles andere bleibt, wie es in server.properties steht."""
    werte = lese(ordner / "server.properties")
    werte.update({
        "online-mode": "false",  # der Bot hat kein gekauftes Konto
        "enforce-secure-profile": "false",
        "spawn-protection": "0",  # sonst darf er um den Spawn nichts abbauen
        "server-port": str(port),
        "server-ip": "" if offen else "127.0.0.1",
    })
    if not (ordner / "world").exists():
        werte["level-type"] = "minecraft\\:flat" if flach else "minecraft\\:normal"
        werte.setdefault("motd", "Blockmate Testserver")
        werte.setdefault("difficulty", "easy")
    (ordner / "server.properties").write_text("".join(f"{k}={v}\n" for k, v in werte.items()), encoding="utf-8")


def belegt(port: int) -> bool:
    with socket.socket() as probe:
        return probe.connect_ex(("127.0.0.1", port)) == 0


LABOR = range(25571, 25574)  # body/lab/world.py


def freier_port(ab: int) -> int:
    """Der naechste freie Port nach ab, ohne die des Labors."""
    for port in range(ab + 1, ab + 100):
        if port not in LABOR and not belegt(port):
            return port
    sys.exit(f"Zwischen {ab} und {ab + 99} ist kein Port frei.")


def eula(ordner: Path, zugestimmt: bool) -> bool:
    """Zustimmen darf nur der Mensch, mit --eula. Einmal reicht."""
    datei = ordner / "eula.txt"
    if lese(datei).get("eula") == "true":
        return True
    if zugestimmt:
        datei.write_text(f"# Zugestimmt mit scripts/server.py --eula, siehe {EULA}\neula=true\n", encoding="utf-8")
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
    print("Lade den Minecraft-Server 1.21.1 von Mojang (50 MB) ...", flush=True)
    daten = laden()
    if _pruefsumme(daten) != sha1:
        sys.exit("Der Download hat die falsche Pruefsumme. Nichts gespeichert.")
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
    """Java 21 oder neuer: JAVA_HOME, PATH, sonst das Java, mit dem body/ gebaut wurde."""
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
    sys.exit("Kein Java 21 gefunden. JAVA_HOME setzen oder Java 21 installieren.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--eula", action="store_true", help=f"Ich stimme der Minecraft-EULA zu ({EULA})")
    parser.add_argument("--ordner", type=Path, default=ORDNER, help="Wo Server und Welt liegen")
    parser.add_argument("--port", type=int, help="Sonst der vom letzten Mal oder 25565, ist er belegt, der naechste freie")
    parser.add_argument("--flach", action="store_true", help="Flache Welt, nur wenn es noch keine gibt")
    parser.add_argument("--offen", action="store_true", help="Auch fuer andere Rechner im Netz. Ohne Anmeldung!")
    parser.add_argument("--speicher", default="2G", help="Arbeitsspeicher fuer den Server")
    parser.add_argument("--nur-einrichten", action="store_true", help="Alles vorbereiten, aber nicht starten")
    args = parser.parse_args()
    ordner = args.ordner.expanduser().resolve()
    ordner.mkdir(parents=True, exist_ok=True)
    jar = besorgen(ordner, CACHE, SHA1, herunterladen)
    port = args.port or int(lese(ordner / "server.properties").get("server-port") or 25565)
    if belegt(port):
        if args.port:
            sys.exit(f"Port {port} ist belegt. Ein anderer Server? Anderen Port mit --port waehlen.")
        frei = freier_port(port)
        print(f"Auf Port {port} laeuft schon etwas, vielleicht ein anderer Minecraft-Server. Dieser nimmt {frei}.")
        port = frei
    einstellen(ordner, port, args.flach, args.offen)
    if not eula(ordner, args.eula):
        print(f"Minecraft-Server laufen nur nach Zustimmung zur EULA: {EULA}\n"
              f"Gelesen und einverstanden? Dann: python3 scripts/server.py --eula", file=sys.stderr)
        return 2
    if args.nur_einrichten:
        print(f"Eingerichtet in {ordner}")
        return 0
    print(f"Server startet in {ordner}. Beenden: stop oder Strg+C\n"
          f"  Im eigenen Minecraft (1.21.1): localhost:{port}\n"
          f"  Fuer den Agenten in der Oberflaeche: 127.0.0.1:{port}", flush=True)
    try:
        return subprocess.call([java(), f"-Xmx{args.speicher}", "-jar", str(jar), "nogui"], cwd=ordner)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
