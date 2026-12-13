#!/usr/bin/env python3
"""Identitaets-Waechter (F-129): spielt der Bot noch unter der festgeschriebenen UUID?

Der Server laeuft mit ``online-mode=false``; der Server vergibt dann die **Offline-UUID**
``md5("OfflinePlayer:<name>")``. Das Account-File traegt dagegen die Online-UUID. Beide
haben eigene ``playerdata`` — Werkzeug liegt dann "in der anderen Datei".

Festgeschrieben ist die kanonische UUID in ``state/identity.json``::

    {"name": "SuperAnii", "uuid": "2e744f06-…", "mode": "offline", "pinned": "2026-12-13"}

    python3 scripts/identity_check.py            # Exit 0 = passt, 1 = Wechsel, 3 = kein Spieler
    python3 scripts/identity_check.py --log      # eine Zeile, Exit immer 0 (fuer den Bau-Gate-Text)
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PIN_FILE = ROOT / "state" / "identity.json"
UINT_RE = re.compile(r"-?\d+")


def uuid_from_ints(raw: str) -> str | None:
    """``[I; 779374342, -684311295, -1808728868, 1578793556]`` -> ``2e744f06-d736-3d01-…``."""
    if "[I;" not in raw:
        return None
    ints = [int(x) & 0xFFFFFFFF for x in UINT_RE.findall(raw.split("[I;", 1)[1])][:4]
    if len(ints) != 4:
        return None
    h = "".join(f"{i:08x}" for i in ints)
    return f"{h[0:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"


def live_uuid(name: str = "SuperAnii") -> str | None:
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "rcon.py"),
                          f"data get entity {name} UUID"],
                         capture_output=True, text=True, timeout=60).stdout
    return uuid_from_ints(out)


def pin() -> dict:
    return json.loads(PIN_FILE.read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--log", action="store_true", help="immer Exit 0, nur die Statuszeile")
    ap.add_argument("--name", default=None)
    args = ap.parse_args()

    pinned = pin()
    name = args.name or pinned.get("name", "SuperAnii")
    want = str(pinned.get("uuid", "")).lower()
    try:
        got = live_uuid(name)
    except Exception as exc:  # RCON nicht erreichbar
        print(f"UUID ? — RCON-Fehler: {exc}", file=sys.stderr)
        return 0 if args.log else 3

    if got is None:
        # Kein Spieler online: kein Identitaetswechsel, nur "nicht messbar".
        print(f"UUID -- kein Spieler {name} online (Pin {want[:8]}…)")
        return 0 if args.log else 3
    if got.lower() == want:
        print(f"UUID OK {name} {got} ({pinned.get('mode', '?')})")
        return 0
    print(f"UUID WECHSEL {name} ist {got}, festgeschrieben {want} "
          f"(state/identity.json, {pinned.get('pinned', '?')}) — Inventar liegt in einer anderen playerdata (F-129)")
    return 0 if args.log else 1


if __name__ == "__main__":
    raise SystemExit(main())
