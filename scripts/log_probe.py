#!/usr/bin/env python3
"""Probe nearby blocks for jungle_log and mine the ones a standing player can reach.

Only mod API: /block, /goto, /mine, /state. No RCON writes.
"""
import json, time, urllib.parse, urllib.request
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import connector_target  # noqa: E402  (F-103)
BASE = connector_target.base_url()  # F-103: --port / AIBRAIN_PORT
LOG = "minecraft:jungle_log"

def call(path, **p):
    url = BASE + path + ("?" + urllib.parse.urlencode(p) if p else "")
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            return json.loads(r.read().decode() or "{}")
    except Exception as e:
        return {"ok": False, "detail": str(e)}

def blk(x, y, z):
    return str(call("/block", x=x, y=y, z=z).get("id") or "?")

def state():
    return call("/state")

def main():
    st = state()
    px, py, pz = st["pos"][0], st["pos"][1], st["pos"][2]
    print(f"pos {px:.1f}/{py:.1f}/{pz:.1f}")
    logs = []
    for x in range(int(px) - 9, int(px) + 10):
        for z in range(int(pz) - 9, int(pz) + 10):
            for y in range(int(py) - 1, int(py) + 6):
                if blk(x, y, z) == LOG:
                    logs.append((x, y, z))
    print(f"{len(logs)} logs gefunden")
    for x, y, z in logs:
        print(f"  {x}/{y}/{z}")
    # mine nearest reachable ones
    done = 0
    logs.sort(key=lambda p: (p[1], (p[0]-px)**2 + (p[2]-pz)**2))
    for x, y, z in logs[:12]:
        # stand next to it, on the same level
        for dx, dz in ((1,0),(-1,0),(0,1),(0,-1)):
            spot = (x+dx, y, z+dz)
            here = call("/block", x=spot[0], y=spot[1], z=spot[2])
            ground = call("/block", x=spot[0], y=spot[1]-1, z=spot[2])
            # Vines are passable but not air — a player walks through them.
            if here.get("passable") and not ground.get("passable"):
                call("/goto", x=spot[0], y=spot[1], z=spot[2])
                time.sleep(4)
                call("/mine", x=x, y=y, z=z)
                t0 = time.time()
                while time.time() - t0 < 25:
                    d = str(state().get("detail", ""))
                    if d.startswith(("mined", "failed")):
                        break
                    time.sleep(0.4)
                ok = blk(x, y, z) != LOG
                print(f"mine {x}/{y}/{z} von {spot} -> {d} {'OK' if ok else 'offen'}")
                if ok:
                    done += 1
                break
    print(f"gemined {done}")

if __name__ == "__main__":
    main()
