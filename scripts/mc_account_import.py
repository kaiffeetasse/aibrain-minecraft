#!/usr/bin/env python3
"""Minecraft-Account für den Connector holen — ohne Azure-App.

Drei Wege, alle ohne eigene Azure-Registrierung:

1. ``--from-process``: Der offizielle Launcher übergibt das Session-Token als
   ``--accessToken`` an den Java-Prozess. Wir lesen es dort ab (nur eigene Prozesse,
   Linux/macOS). Minecraft muss dafür einmal gestartet sein.
2. ``--from-prism [pfad]``: PrismLauncher/MultiMC speichern den Token in
   ``accounts.json``. Nach dem Microsoft-Login in Prism direkt importierbar.
3. ``--from-json datei``: bereits vorhandene Datei prüfen und normalisieren.

Ergebnis: ``~/.secrets/mc-account.json`` (0600) mit ``name``, ``uuid``, ``access_token``.
Das Token gilt ~24 h; danach erneut importieren.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

OUT = Path(os.environ.get("MC_ACCOUNT_FILE", Path.home() / ".secrets/mc-account.json"))
PRISM_DEFAULTS = [
    Path.home() / ".local/share/PrismLauncher/accounts.json",
    Path.home() / ".local/share/multimc/accounts.json",
    Path.home() / "Library/Application Support/PrismLauncher/accounts.json",
    Path(os.environ.get("APPDATA", "")) / "PrismLauncher/accounts.json",
]


def write(name: str, uuid: str, token: str) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"name": name, "uuid": uuid, "access_token": token}, indent=1))
    os.chmod(OUT, 0o600)
    print(f"gespeichert: {OUT} (Account {name}, UUID {uuid})")


def from_process() -> int:
    try:
        output = subprocess.check_output(["ps", "-eo", "args"], text=True)
    except (OSError, subprocess.CalledProcessError) as error:
        print("ps fehlgeschlagen:", error, file=sys.stderr)
        return 1
    for line in output.splitlines():
        if "--accessToken" not in line or "net.minecraft" not in line:
            continue
        token = re.search(r"--accessToken\s+(\S+)", line)
        name = re.search(r"--username\s+(\S+)", line)
        uuid = re.search(r"--uuid\s+(\S+)", line)
        if token and name and uuid and token.group(1) != "0":
            write(name.group(1), uuid.group(1), token.group(1))
            return 0
    print(
        "Kein laufender Minecraft-Prozess mit Token gefunden.\n"
        "Starte Minecraft einmal über den offiziellen Launcher (im Menü reicht) und "
        "führe den Befehl erneut aus.",
        file=sys.stderr,
    )
    return 1


def from_prism(path: str | None) -> int:
    candidates = [Path(path)] if path else PRISM_DEFAULTS
    for candidate in candidates:
        if not candidate.is_file():
            continue
        data = json.loads(candidate.read_text())
        accounts = data.get("accounts") or []
        active = data.get("activeAccount") or (accounts[0] if accounts else None)
        for entry in accounts:
            if entry is active or entry.get("active"):
                profile = entry.get("profile") or {}
                token = entry.get("accessToken") or entry.get("access_token")
                if profile.get("name") and token:
                    write(profile["name"], profile.get("id", ""), token)
                    return 0
    print("Keine Prism-/MultiMC-accounts.json mit aktivem Account gefunden.", file=sys.stderr)
    return 1


def from_json(path: str) -> int:
    data = json.loads(Path(path).expanduser().read_text())
    token = data.get("access_token") or data.get("accessToken")
    name = data.get("name") or (data.get("profile") or {}).get("name")
    uuid = data.get("uuid") or (data.get("profile") or {}).get("id", "")
    if not (token and name):
        print(f"{path}: name/access_token fehlen", file=sys.stderr)
        return 1
    write(name, uuid, token)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--from-process", action="store_true")
    group.add_argument("--from-prism", nargs="?", const="")
    group.add_argument("--from-json", metavar="DATEI")
    args = parser.parse_args()
    if args.from_process:
        return from_process()
    if args.from_prism is not None:
        return from_prism(args.from_prism or None)
    return from_json(args.from_json)


if __name__ == "__main__":
    sys.exit(main())
