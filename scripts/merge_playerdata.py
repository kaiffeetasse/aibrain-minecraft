#!/usr/bin/env python3
"""Zwei playerdata-Dateien zu einer machen (F-129: Offline-UUID vs. Online-UUID).

Der Bot hat zwei Identitäten: die Offline-UUID (``md5("OfflinePlayer:<name>")``,
Server laeuft mit ``online-mode=false``) und die Online-UUID aus dem Account-File.
Jede hat eigene ``world/players/data/<uuid>.dat`` — Werkzeug "verschwindet", weil
es in der jeweils anderen Datei liegt.

Dieses Werkzeug schreibt **eine** Zieldatei: Inventar der Zieldatei bleibt Basis,
jedes Item der Quelldatei, dessen ``id`` dort fehlt, kommt in den ersten freien Slot;
gleiche ``id`` ohne Components wird zusammengezaehlt (Deckel 64 je Stack).
Position, Gesundheit und alles andere kommen unveraendert aus der Zieldatei.

Braucht ``nbtlib`` (nicht in der System-Python)::

    python3 -m venv ~/.hermes/cache/scratch/nbtvenv
    ~/.hermes/cache/scratch/nbtvenv/bin/pip install nbtlib
    ~/.hermes/cache/scratch/nbtvenv/bin/python scripts/merge_playerdata.py \
        --source online.dat --target offline.dat --out merged.dat [--dry-run]
"""
from __future__ import annotations

import argparse
import sys

SLOTS = 36
MAX_STACK = 64


def load(path: str):
    import nbtlib  # lokal, damit das Modul ohne Dependency importierbar bleibt

    return nbtlib.load(path)


def inv_ids(inv) -> dict[str, int]:
    return {str(item.get("id")): int(item.get("count", 1)) for item in inv}


def free_slots(inv) -> list[int]:
    used = {int(item.get("Slot", -1)) for item in inv}
    return [s for s in range(SLOTS) if s not in used]


def merge(target, source):
    """Gibt (inventar, bericht) zurueck; mutiert target nicht."""
    import copy

    import nbtlib

    inv = copy.deepcopy(target.get("Inventory", []))  # bleibt nbtlib.List[Compound]
    have = inv_ids(inv)
    added, merged = [], []
    for item in source.get("Inventory", []):
        iid = str(item.get("id"))
        count = int(item.get("count", 1))
        components = item.get("components")
        if iid in have:
            if components:
                continue  # gleiche id, andere Components: nicht zusammenlegen
            same = next(i for i in inv if str(i.get("id")) == iid and not i.get("components"))
            room = MAX_STACK - int(same.get("count", 1))
            if room > 0:
                take = min(room, count)
                same["count"] = nbtlib.Int(int(same.get("count", 1)) + take)
                count -= take
                merged.append(f"{iid} +{take}")
            if count <= 0:
                continue
            # Stack voll: Rest als neuer Stack, damit nichts verloren geht.
            item = copy.deepcopy(item)
            item["count"] = nbtlib.Int(count)
        slots = free_slots(inv)
        if not slots:
            break
        neu = copy.deepcopy(item)
        neu["Slot"] = nbtlib.Byte(slots[0])
        inv.append(neu)
        have[iid] = count
        added.append(f"{iid} x{count}")
    return inv, {"added": added, "merged": merged}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", required=True, help="playerdata, aus der Items kommen")
    ap.add_argument("--target", required=True, help="playerdata, die Basis bleibt (Position/Health)")
    ap.add_argument("--out", required=True, help="neue Datei (nie target ueberschreiben)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    target, source = load(args.target), load(args.source)
    inv, bericht = merge(target, source)
    print(f"Ziel {len(target.get('Inventory', []))} Items, Quelle {len(source.get('Inventory', []))} Items")
    print(f"uebernommen ({len(bericht['added'])}): {', '.join(bericht['added']) or '-'}")
    print(f"zusammengelegt ({len(bericht['merged'])}): {', '.join(bericht['merged']) or '-'}")
    print(f"Ergebnis: {len(inv)} Stacks, {sum(int(i.get('count', 1)) for i in inv)} Items")
    if args.dry_run:
        return 0
    target["Inventory"] = inv
    target.save(args.out, gzipped=True)
    print(f"geschrieben: {args.out}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ModuleNotFoundError as exc:  # nbtlib fehlt
        print(f"FEHLT: {exc.name} — siehe Modul-Docstring (venv + pip install nbtlib)", file=sys.stderr)
        raise SystemExit(5) from exc
