#!/usr/bin/env python3
"""Flint sammeln: Kies abbauen, Drops einsammeln (Mod-API only, kein /give).

Kies droppt zu ~10 % Flint (ohne Glueck). Nach jedem Abbau auf die Zelle
laufen, sonst despawnt der Drop. Pruefung ausschliesslich per RCON-Inventar.

Usage: python3 -u scripts/flint_hunt.py --target 2 --minutes 6 --radius 32
"""
import argparse, json, os, sys, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import connector_target  # noqa: E402  (F-103)
import rcon
from nbt_inventory import parse_inventory

BASE = connector_target.base_url()  # F-103: --port / AIBRAIN_PORT
GRAVEL = "minecraft:gravel"
PLAYER = os.environ.get("AIBRAIN_MC_PLAYER", "SuperAnii")
# Zellen, die als "oben offen" gelten. Wasser zaehlt bewusst NICHT dazu:
# Kies unter Wasser ist die Uferfalle aus F-024/F-005 (Wasser laeuft beim Abbau nach).
OPEN_ABOVE = ("minecraft:air", "minecraft:cave_air")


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


def flint():
    return inventory().get("minecraft:flint", 0)


def block(x, y, z):
    return str(call("/block", x=x, y=y, z=z).get("id"))


def surface_candidates(candidates, feet_y, open_above):
    """Nur oberflaechlicher Kies: nicht unter der Bot-Ebene, oben Luft.

    F-003: `/scan` liefert die naechsten Treffer, also zuerst den Untergrund
    (alte Tunnel bei y55) -> 11x no path. Hier fallen Zellen unter
    ``feet_y - 1`` raus (eine Stufe unter den Fuessen ist noch erreichbar),
    ebenso alles, was von oben nicht offen ist (Stein/Erde/Wasser).
    ``open_above(x, y, z)`` liefert True, wenn die Zelle darueber offen ist.
    """
    picked = []
    for cell in candidates:
        x, y, z = cell
        if y < feet_y - 1:
            continue
        if not open_above(x, y, z):
            continue
        picked.append((x, y, z))
    return picked


def wait_idle(limit=12.0):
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
    ap.add_argument("--target", type=int, default=2)
    ap.add_argument("--minutes", type=float, default=6.0)
    ap.add_argument("--radius", type=int, default=32)
    a = ap.parse_args()
    global BASE
    BASE = connector_target.target(a.port)
    connector_target.require_client()

    deadline = time.time() + a.minutes * 60
    have = flint()
    print(f"start: {have} flint, Ziel {a.target}", flush=True)
    mined = failed = 0
    while time.time() < deadline and have < a.target:
        st = call("/state", timeout=10)
        feet_y = float((st.get("pos") or [0, 70, 0])[1])
        sc = call("/scan", block=GRAVEL, radius=a.radius, limit=64)
        raw = [tuple(c) for c in (sc.get("pos") or [])]
        pos = surface_candidates(
            raw, feet_y, lambda x, y, z: block(x, y + 1, z) in OPEN_ABOVE
        )
        if not pos:
            print(
                f"kein oberflaechlicher Kies im Radius {a.radius} "
                f"({len(raw)} Treffer, alle unter y{int(feet_y) - 1} oder verdeckt) — F-003-Filter greift",
                flush=True,
            )
            break
        print(f"{len(pos)} von {len(raw)} Kies-Treffern oberflaechlich", flush=True)
        for x, y, z in pos[:24]:
            if time.time() > deadline or have >= a.target:
                break
            if block(x, y, z) != GRAVEL:
                continue
            call("/mine", x=x, y=y, z=z)
            detail = ""
            t0 = time.time()
            while time.time() - t0 < 25:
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
            if abs(px - (x + 0.5)) > 1.3 or abs(pz - (z + 0.5)) > 1.3:
                call("/goto", x=x, y=int(round(py)), z=z)
                wait_idle()
            time.sleep(0.25)
            have = flint()
            if mined % 4 == 0 or have:
                print(f"{mined} gravel gemined, {failed} failed, flint={have}", flush=True)
        have = flint()
        print(f"Runde fertig: mined={mined} failed={failed} flint={have}", flush=True)
    have = flint()
    print(f"ENDE: mined={mined} failed={failed} flint={have}", flush=True)


if __name__ == "__main__":
    main()
