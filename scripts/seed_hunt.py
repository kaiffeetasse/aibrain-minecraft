#!/usr/bin/env python3
"""Collect wheat_seeds by harvesting short_grass (mod API only, no /give).

Walks a dense grass area around the bot: /mine the nearest short_grass, then
step onto the mined cell so the drop is collected (grass drops wheat_seeds 1/8).

Usage: python3 -u scripts/seed_hunt.py --target 24 --minutes 6
"""
import argparse, json, os, sys, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import connector_target  # noqa: E402  (F-103)
import rcon
from nbt_inventory import parse_inventory

BASE = connector_target.base_url()  # F-103: --port / AIBRAIN_PORT
GRASS = "minecraft:short_grass"
PLAYER = os.environ.get("AIBRAIN_MC_PLAYER", "SuperAnii")


def call(path, timeout=20, **p):
    url = BASE + path + ("?" + urllib.parse.urlencode(p) if p else "")
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read().decode() or "{}")
    except Exception as e:
        return {"ok": False, "detail": str(e)}


def rcon_cmd(command):
    host = os.environ["AIBRAIN_MC_RCON_HOST"]
    port = int(os.environ["AIBRAIN_MC_RCON_PORT"])
    pw = os.environ.get("AIBRAIN_MC_RCON_PASSWORD") or os.environ["AIBRAIN_MC_RCON_PASS"]
    return rcon.run(host, port, pw, command)


def inventory():
    return parse_inventory(rcon_cmd(f"data get entity {PLAYER} Inventory"))


def seeds():
    return inventory().get("minecraft:wheat_seeds", 0)


def block(x, y, z):
    return str(call("/block", x=x, y=y, z=z).get("id"))


def wait_idle(limit=10.0):
    t0 = time.time()
    while time.time() - t0 < limit:
        st = call("/state", timeout=10)
        if st.get("path", 0) == 0 and st.get("screen", "") == "":
            return st
        time.sleep(0.3)
    return call("/state", timeout=10)


def main():
    ap = argparse.ArgumentParser()
    connector_target.add_argument(ap)
    ap.add_argument("--target", type=int, default=24)
    ap.add_argument("--minutes", type=float, default=6.0)
    ap.add_argument("--radius", type=int, default=24)
    a = ap.parse_args()
    global BASE
    BASE = connector_target.target(a.port)
    connector_target.require_client()

    deadline = time.time() + a.minutes * 60
    have = seeds()
    print(f"start: {have} wheat_seeds, Ziel {a.target}", flush=True)
    mined = failed = 0
    while time.time() < deadline and have < a.target:
        sc = call("/scan", block=GRASS, radius=a.radius, limit=24)
        pos = sc.get("pos") or []
        if not pos:
            print(f"kein short_grass im Radius {a.radius}", flush=True)
            break
        for x, y, z in pos:
            if time.time() > deadline or have >= a.target:
                break
            if block(x, y, z) != GRASS:
                continue
            call("/mine", x=x, y=y, z=z)
            detail = ""
            t0 = time.time()
            while time.time() - t0 < 20:
                detail = str(call("/state", timeout=10).get("detail", ""))
                if detail.startswith(("mined", "failed")):
                    break
                time.sleep(0.25)
            if not detail.startswith("mined"):
                failed += 1
                print(f"mine {x}/{y}/{z} -> {detail} (uebersprungen)", flush=True)
                continue
            mined += 1
            st = call("/state", timeout=10)
            px, py, pz = st.get("pos", [0, 0, 0])
            if abs(px - (x + 0.5)) > 1.2 or abs(pz - (z + 0.5)) > 1.2:
                call("/goto", x=x, y=int(round(py)), z=z)
                wait_idle(12)
            time.sleep(0.2)
            if mined % 5 == 0:
                have = seeds()
                print(f"{mined} gemined, {failed} failed, seeds={have}", flush=True)
        have = seeds()
        print(f"Runde fertig: mined={mined} failed={failed} seeds={have}", flush=True)
    have = seeds()
    print(f"ENDE: mined={mined} failed={failed} wheat_seeds={have}", flush=True)


if __name__ == "__main__":
    main()
