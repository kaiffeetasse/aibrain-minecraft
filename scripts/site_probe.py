#!/usr/bin/env python3
"""Probe the surface height and block ids for a square region (read only)."""
import json
import os
import sys
import urllib.request


BASE = "http://127.0.0.1:" + str(os.environ.get("AIBRAIN_PORT", "18799"))  # F-103


def block(x, y, z):
    url = f"{BASE}/block?x={x}&y={y}&z={z}"
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            return json.loads(r.read().decode())
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "id": f"err:{exc}"}


VEG = ("minecraft:oak_leaves", "minecraft:jungle_leaves", "minecraft:vine",
       "minecraft:short_grass", "minecraft:fern", "minecraft:jungle_log",
       "minecraft:oak_log", "minecraft:bamboo", "minecraft:air")


def surface(x, z, ytop=72, ybottom=58):
    for y in range(ytop, ybottom - 1, -1):
        b = block(x, y, z)
        if b.get("id") not in VEG:
            return y, b.get("id"), b.get("passable")
    return None, block(x, ybottom, z).get("id"), None


if __name__ == "__main__":
    x0, x1, z0, z1 = map(int, sys.argv[1:5])
    heights = {}
    for x in range(x0, x1 + 1):
        row = []
        for z in range(z0, z1 + 1):
            y, bid, _ = surface(x, z)
            heights[(x, z)] = (y, bid)
            row.append(f"{y if y else '--'}{'w' if bid and 'water' in str(bid) else ''}")
        print(x, " ".join(row))
    vals = [v[0] for v in heights.values() if v[0]]
    print("min", min(vals), "max", max(vals), "spread", max(vals) - min(vals))
    ids = {}
    for (y, bid) in heights.values():
        ids[bid] = ids.get(bid, 0) + 1
    print(ids)
