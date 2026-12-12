#!/usr/bin/env python3
"""Spielerdaten offline lesen — Inventar-Wahrheit aus dem Server-Save (nur lesend).

Warum: ohne Client (F-048) ist `data get entity` per RCON tot ("No entity was found")
und `/inventory` der Mod ist ohnehin unzuverlaessig. Der Server schreibt das Inventar
beim Verlassen in `world/players/data/<uuid>.dat` (gzip-NBT). Dieses Skript liest die
Datei und zaehlt Items — es schreibt nichts und braucht keinen laufenden Client.

Beispiel (Datei vorher vom Server holen, siehe docs/LEARNINGS.md):
    ssh pils 'docker exec aibrain-mc cat /data/world/players/data/<uuid>.dat' > spieler.dat
    python3 scripts/playerdata.py --file spieler.dat
    python3 scripts/playerdata.py --file spieler.dat --slot 0 --json

NBT-Parser bewusst minimal (nur die Typen, die in Playerdata vorkommen).
"""
from __future__ import annotations

import argparse
import gzip
import json
import struct
import sys
from typing import Any

TAG_END, TAG_BYTE, TAG_SHORT, TAG_INT, TAG_LONG = 0, 1, 2, 3, 4
TAG_FLOAT, TAG_DOUBLE, TAG_BYTE_ARRAY, TAG_STRING = 5, 6, 7, 8
TAG_LIST, TAG_COMPOUND, TAG_INT_ARRAY, TAG_LONG_ARRAY = 9, 10, 11, 12


class Reader:
    def __init__(self, data: bytes) -> None:
        self.data = data
        self.i = 0

    def take(self, n: int) -> bytes:
        if self.i + n > len(self.data):
            raise ValueError(f"NBT zu kurz: brauche {n} Bytes bei {self.i}")
        chunk = self.data[self.i:self.i + n]
        self.i += n
        return chunk

    def unpack(self, fmt: str) -> Any:
        size = struct.calcsize(fmt)
        return struct.unpack(fmt, self.take(size))[0]

    def string(self) -> str:
        return self.take(self.unpack(">H")).decode("utf-8", "replace")


def read_payload(r: Reader, tag: int) -> Any:
    if tag == TAG_BYTE:
        return r.unpack(">b")
    if tag == TAG_SHORT:
        return r.unpack(">h")
    if tag == TAG_INT:
        return r.unpack(">i")
    if tag == TAG_LONG:
        return r.unpack(">q")
    if tag == TAG_FLOAT:
        return r.unpack(">f")
    if tag == TAG_DOUBLE:
        return r.unpack(">d")
    if tag == TAG_BYTE_ARRAY:
        return list(r.take(r.unpack(">i")))
    if tag == TAG_STRING:
        return r.string()
    if tag == TAG_LIST:
        inner = r.unpack(">b")
        length = r.unpack(">i")
        return [read_payload(r, inner) for _ in range(length)]
    if tag == TAG_COMPOUND:
        out: dict[str, Any] = {}
        while True:
            child = r.unpack(">b")
            if child == TAG_END:
                return out
            name = r.string()
            out[name] = read_payload(r, child)
    if tag == TAG_INT_ARRAY:
        return [r.unpack(">i") for _ in range(r.unpack(">i"))]
    if tag == TAG_LONG_ARRAY:
        return [r.unpack(">q") for _ in range(r.unpack(">i"))]
    raise ValueError(f"unbekannter NBT-Typ {tag} bei {r.i}")


def load_file(path: str) -> dict[str, Any]:
    with open(path, "rb") as fh:
        raw = fh.read()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    r = Reader(raw)
    root_tag = r.unpack(">b")
    if root_tag != TAG_COMPOUND:
        raise ValueError(f"Wurzel ist kein Compound (Typ {root_tag})")
    r.string()  # Wurzelname, meist leer
    return read_payload(r, TAG_COMPOUND)


def _damage(entry: dict[str, Any]) -> int | None:
    """Abnutzung eines Items, beide NBT-Formate (alt `Damage`, neu `components`)."""
    if "Damage" in entry:
        return int(entry["Damage"])
    comps = entry.get("components")
    if isinstance(comps, dict) and "minecraft:damage" in comps:
        return int(comps["minecraft:damage"])
    return None


def inventory(root: dict[str, Any]) -> list[dict[str, Any]]:
    """Inventory-Liste als [{slot, id, count, damage}] — fehlende Felder werden ergaenzt."""
    out = []
    for entry in root.get("Inventory", []) or []:
        if not isinstance(entry, dict) or "id" not in entry:
            continue
        out.append({
            "slot": int(entry.get("Slot", -1)),
            "id": str(entry["id"]),
            "count": int(entry.get("count", entry.get("Count", 1))),
            "damage": _damage(entry),
        })
    return sorted(out, key=lambda e: e["slot"])


def totals(items: list[dict[str, Any]]) -> dict[str, int]:
    sums: dict[str, int] = {}
    for it in items:
        sums[it["id"]] = sums.get(it["id"], 0) + it["count"]
    return dict(sorted(sums.items(), key=lambda kv: (-kv[1], kv[0])))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Inventar aus einer Playerdata-.dat lesen (nur lesend)")
    ap.add_argument("--file", required=True, help="Pfad zur <uuid>.dat (gzip-NBT)")
    ap.add_argument("--slot", type=int, help="nur diesen Inventar-Slot zeigen")
    ap.add_argument("--json", action="store_true", help="Maschinenlesbare Ausgabe")
    args = ap.parse_args(argv)

    try:
        root = load_file(args.file)
    except (OSError, ValueError, EOFError) as exc:
        print(f"FEHLER: {args.file} nicht lesbar: {exc}", file=sys.stderr)
        return 2

    items = inventory(root)
    if args.slot is not None:
        items = [it for it in items if it["slot"] == args.slot]

    payload = {
        "file": args.file,
        "pos": root.get("Pos"),
        "health": root.get("Health"),
        "food": root.get("foodLevel"),
        "selected_slot": root.get("SelectedItemSlot"),
        "xp_level": root.get("XpLevel"),
        "dimension": root.get("Dimension"),
        "slots": items,
        "totals": totals(items),
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False))
        return 0

    pos = payload["pos"]
    if isinstance(pos, list) and len(pos) == 3:
        print(f"Position: {pos[0]:.2f}/{pos[1]:.2f}/{pos[2]:.2f}")
    print(f"Health: {payload['health']}  Food: {payload['food']}  "
          f"SelectedSlot: {payload['selected_slot']}  XP: {payload['xp_level']}  "
          f"Dimension: {payload['dimension']}")
    print(f"{len(items)} belegte Slots, {sum(it['count'] for it in items)} Items:")
    for it in items:
        wear = f"  (Schaden {it['damage']})" if it["damage"] else ""
        print(f"  Slot {it['slot']:>2}: {it['count']:>3} x {it['id']}{wear}")
    print("Summe je Item:")
    for name, count in payload["totals"].items():
        print(f"  {count:>3} x {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
