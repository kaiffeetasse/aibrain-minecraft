#!/usr/bin/env python3
"""Mine the N lowest reachable jungle_log blocks around the bot (mod API only).

Usage: python3 -u scripts/log_gather.py --count 2 [--radius 10]
Stops as soon as N logs are actually gone (verified via /block), so it never
burns the whole time budget on unreachable crowns.
"""
import argparse, json, time, urllib.parse, urllib.request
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
    return call("/block", x=x, y=y, z=z)


def main():
    ap = argparse.ArgumentParser()
    connector_target.add_argument(ap)
    ap.add_argument("--count", type=int, default=2)
    ap.add_argument("--radius", type=int, default=10)
    a = ap.parse_args()
    global BASE
    BASE = connector_target.target(a.port)
    connector_target.require_client()

    st = call("/state")
    px, py, pz = st["pos"]
    print(f"pos {px:.1f}/{py:.1f}/{pz:.1f}", flush=True)
    logs = []
    for x in range(int(px) - a.radius, int(px) + a.radius + 1):
        for z in range(int(pz) - a.radius, int(pz) + a.radius + 1):
            for y in range(60, 72):
                if str(blk(x, y, z).get("id")) == LOG:
                    logs.append((x, y, z))
    print(f"{len(logs)} logs im Radius", flush=True)
    logs.sort(key=lambda p: (p[1], (p[0] - px) ** 2 + (p[2] - pz) ** 2))
    done = 0
    for x, y, z in logs:
        if done >= a.count:
            break
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            spot = (x + dx, y, z + dz)
            here = blk(*spot)
            ground = blk(spot[0], spot[1] - 1, spot[2])
            if here.get("passable") and not ground.get("passable"):
                call("/goto", x=spot[0], y=spot[1], z=spot[2])
                time.sleep(3)
                call("/mine", x=x, y=y, z=z)
                t0 = time.time()
                detail = ""
                while time.time() - t0 < 20:
                    detail = str(call("/state").get("detail", ""))
                    if detail.startswith(("mined", "failed")):
                        break
                    time.sleep(0.4)
                ok = str(blk(x, y, z).get("id")) != LOG
                print(f"mine {x}/{y}/{z} von {spot} -> {detail} {'OK' if ok else 'offen'}", flush=True)
                if ok:
                    done += 1
                break
    print(f"gemined {done}/{a.count}", flush=True)


if __name__ == "__main__":
    main()
