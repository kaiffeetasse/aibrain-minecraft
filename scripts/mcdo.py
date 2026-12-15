#!/usr/bin/env python3
"""mcdo — deterministische Minecraft-Aktionen + Plan-Runner. KEIN LLM.

Jeder Schritt hat: Aktion, Vorpruefung, Nachpruefung (Beweis), Retries.
Der Plan ist JSON; der Runner arbeitet ihn ab und schreibt ein JSONL-Journal.

    python3 scripts/mcdo.py run plans/e1_portal.json [--port 18799] [--dry]

Aktionen (alle ueber die Mod-API):
  job        {"block": "...", "count": n, "radius": r}
  mine       {"x":..,"y":..,"z":..}
  place      {"x":..,"y":..,"z":..,"item":"..."}        # item optional: vorher halten
  craft      {"item":"...","count":n}                    # oeffnet Tisch bei 3x3 selbst
  use        {"x":..,"y":..,"z":..}
  hold       {"item":"..."}
  goto       {"x":..,"y":..,"z":..}
  bucket     {"mode":"fill|empty","x":..,"y":..,"z":..}
  attack     {"seconds":n}
  chat       {"text":"..."}
  wait       {"seconds":n}
  script     {"cmd":"python3 scripts/portal_dig.py --execute --budget 120","timeout":900}
  smelt      {"x":..,"y":..,"z":..,"item":"...","fuel":"...","count":n,"timeout":240}

Pruefungen (verify): "inv:<id>>=<n>", "block:<x>,<y>,<z>=<id>", "empty:<x>,<y>,<z>",
                     "dim:the_nether", "screen:none"
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request

PORT = int(os.environ.get("CONNECTOR_PORT", "18799"))
BASE = f"http://127.0.0.1:{PORT}"
JOURNAL = os.environ.get("MCDO_JOURNAL", "/tmp/mcdo.jsonl")


def set_port(port: int) -> None:
    global PORT, BASE
    PORT, BASE = port, f"http://127.0.0.1:{port}"


def call(path: str, **params) -> dict:
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    try:
        with urllib.request.urlopen(url, timeout=25) as response:
            body = response.read().decode() or "{}"
        return json.loads(body)
    except Exception as error:  # noqa: BLE001
        return {"ok": False, "detail": str(error)}


# ---------------------------------------------------------------- Wahrnehmung
def state() -> dict:
    return call("/state")


def pos() -> list[float]:
    return state().get("pos") or [0.0, 0.0, 0.0]


def items() -> dict[str, int]:
    return call("/inventory").get("items", {})


def count(item: str) -> int:
    if ":" not in item:
        item = "minecraft:" + item
    return int(items().get(item, 0))


def block(x: int, y: int, z: int) -> dict:
    return call("/block", x=x, y=y, z=z)


def block_id(x: int, y: int, z: int) -> str:
    return str(block(x, y, z).get("id", ""))


def wait_idle(timeout: float = 180) -> None:
    end = time.time() + timeout
    while time.time() < end:
        if not call("/job/status").get("active"):
            return
        time.sleep(1)


# ------------------------------------------------------- Entscheider-Anbindung
def state_summary(limit: int = 12) -> dict:
    """Kompakter Zustand fuer das Decision-Modell (klein halten = wenig Tokens)."""
    p = pos()
    inv = {k.split(":")[-1]: v for k, v in items().items() if v}
    top = dict(sorted(inv.items(), key=lambda kv: -kv[1])[:limit])
    st = state()
    return {"pos": [round(v, 1) for v in p], "hp": st.get("health"), "dim": st.get("dimension"),
            "below": block(int(p[0]), int(p[1]) - 1, int(p[2])).get("id"), "inv": top}


def ask_decider(options: list[str], model: str = "perplexity/pplx-decider-v1.3:free") -> tuple[str, dict]:
    """Ein Entscheid, gecacht. Faellt ohne Key/Modell auf die erste Option zurueck."""
    try:
        import decide as decide_mod  # lokal, damit mcdo ohne Netz/Key lauffaehig bleibt
    except Exception as error:  # noqa: BLE001
        return options[0], {"fallback": f"import: {error}"}
    try:
        action = decide_mod.decide(state_summary(), options, model)
        return action if action in options else options[0], {"model": model, "action": action}
    except Exception as error:  # noqa: BLE001
        return options[0], {"fallback": str(error)[:120]}


# ------------------------------------------------------------------- Aktionen
def a_job(args: dict) -> dict:
    started = call("/job", block=args["block"], count=int(args.get("count", 1)),
                   radius=int(args.get("radius", 24)))
    if not started.get("ok"):
        return started
    wait_idle(float(args.get("timeout", 240)))
    return call("/job/status")


def a_mine(args: dict) -> dict:
    return call("/mine", x=int(args["x"]), y=int(args["y"]), z=int(args["z"]))


def a_place(args: dict) -> dict:
    if args.get("item"):
        call("/hotbar", item=args["item"])  # Item ggf. erst in die Hotbar legen
        hold = call("/hold", item=args["item"])
        if not hold.get("ok"):
            return hold
    return call("/place", x=int(args["x"]), y=int(args["y"]), z=int(args["z"]))


def a_craft(args: dict) -> dict:
    item = args["item"]
    if ":" not in item:
        item = "minecraft:" + item
    before = count(item)
    started = call("/craft", item=item, count=int(args.get("count", 1)))
    if not started.get("ok") and started.get("detail") == "crafting_table_noetig":
        table = find_table()
        if not table:
            made = make_table()
            if not made:
                return {"ok": False, "detail": "kein Tisch"}
        else:
            call("/use", x=table[0], y=table[1], z=table[2])
            time.sleep(1)
        started = call("/craft", item=item, count=int(args.get("count", 1)))
    if not started.get("ok"):
        return started
    end = time.time() + 60
    while time.time() < end:
        if not call("/craft/status").get("active"):
            break
        time.sleep(0.5)
    after = count(item)
    call("/close")
    return {"ok": after > before, "detail": f"{before}->{after} {item}"}


def a_use(args: dict) -> dict:
    return call("/use", x=int(args["x"]), y=int(args["y"]), z=int(args["z"]))


def a_hold(args: dict) -> dict:
    call("/hotbar", item=args["item"])  # /hold waehlt nur aus der Hotbar aus
    return call("/hold", item=args["item"])


def a_script(args: dict) -> dict:
    """Ein getestetes Skript aus scripts/ ausfuehren (deterministisch, Exitcode = Ergebnis)."""
    import shlex
    import subprocess
    cmd = shlex.split(args["cmd"])
    if cmd and cmd[0] in ("python3", "python"):
        cmd[0] = sys.executable
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        done = subprocess.run(cmd, cwd=root, capture_output=True, text=True,
                              timeout=float(args.get("timeout", 600)))
    except subprocess.TimeoutExpired:
        return {"ok": False, "detail": f"Zeitlimit {args.get('timeout', 600)}s: {args['cmd']}"}
    lines = (done.stdout or "").strip().splitlines()
    tail = " | ".join(lines[-3:]) if lines else (done.stderr or "").strip()[-200:]
    return {"ok": done.returncode == 0, "returncode": done.returncode, "detail": tail[-300:]}


def a_smelt(args: dict) -> dict:
    count = int(args.get("count", 1))
    started = call("/smelt", x=int(args["x"]), y=int(args["y"]), z=int(args["z"]),
                   item=args["item"], fuel=args.get("fuel", "minecraft:coal"), count=count)
    if not started.get("ok"):
        return started
    end = time.time() + float(args.get("timeout", 240))
    while time.time() < end:
        st = call("/smelt/status")
        if not st.get("active"):
            return {"ok": int(st.get("made", 0)) >= count, "detail": f"{st.get('made')}/{count} {args['item']}",
                    "made": st.get("made")}
        time.sleep(2)
    return {"ok": False, "detail": "Ofen zu langsam"}


def a_goto(args: dict) -> dict:
    return call("/goto", x=int(args["x"]), y=int(args["y"]), z=int(args["z"]))


def a_bucket(args: dict) -> dict:
    return call(f"/bucket/{args.get('mode', 'fill')}",
                x=int(args["x"]), y=int(args["y"]), z=int(args["z"]))


def dry_spot(radius: int = 14) -> tuple[int, int, int] | None:
    """Festen, trockenen Boden in der Naehe finden (kein Wasser in der Saeule)."""
    for block_id_wanted in ("minecraft:grass_block", "minecraft:dirt", "minecraft:stone"):
        found = call("/scan", block=block_id_wanted, radius=radius, limit=6)
        for x, y, z in found.get("pos") or []:
            above = block(x, y + 1, z)
            if not above.get("passable"):
                continue
            if "water" in str(above.get("id", "")):
                continue
            return x, y, z
    return None


def a_shaft(args: dict) -> dict:
    """Senkrechter Schacht nach unten — mit Wasser/Lava-Stopp und Bodenpruefung."""
    depth = int(args.get("depth", 30))
    dug = 0
    spot = dry_spot(int(args.get("find_radius", 14)))
    if spot:
        call("/goto", x=spot[0], y=spot[1] + 1, z=spot[2])
        time.sleep(1.5)
    for _ in range(depth):
        p = [int(v) for v in pos()]
        below = block(p[0], p[1] - 1, p[2])
        if "water" in str(below.get("id", "")) or "lava" in str(below.get("id", "")):
            return {"ok": False, "detail": f"{below.get('id')} unter mir — kein Schacht", "dug": dug}
        if below.get("passable"):
            # Schon offen: einen Block tiefer steigen, sonst graebt er ins Leere.
            call("/move", x=p[0], y=p[1] - 1, z=p[2])
            time.sleep(0.6)
            if pos()[1] <= p[1] - 0.7:
                dug += 1
            else:
                return {"ok": dug > 0, "dug": dug, "detail": "komme nicht tiefer", "y": pos()[1]}
            continue
        blob = str(below.get("id", ""))
        if "water" in blob or "lava" in blob:
            return {"ok": False, "detail": f"{blob} unter mir — Stopp", "dug": dug}
        call("/hold", item="minecraft:stone_pickaxe")
        call("/mine", x=p[0], y=p[1] - 1, z=p[2])
        for _ in range(25):
            time.sleep(0.3)
            if block(p[0], p[1] - 1, p[2]).get("passable"):
                break
        # In die Grube steigen: sonst graebt der Bot Loecher unter sich, ohne tiefer zu kommen.
        call("/move", x=p[0], y=p[1] - 1, z=p[2])
        for _ in range(12):
            time.sleep(0.25)
            if pos()[1] <= p[1] - 0.7:
                break
        dug += 1
    return {"ok": dug > 0, "dug": dug, "y": pos()[1]}


def a_attack(args: dict) -> dict:
    return call("/fight", seconds=int(args.get("seconds", 10)))


def a_chat(args: dict) -> dict:
    return call("/chat", text=args["text"])


def a_wait(args: dict) -> dict:
    time.sleep(float(args.get("seconds", 1)))
    return {"ok": True}


ACTIONS = {"job": a_job, "mine": a_mine, "place": a_place, "craft": a_craft, "use": a_use,
           "hold": a_hold, "goto": a_goto, "bucket": a_bucket, "attack": a_attack,
           "chat": a_chat, "wait": a_wait, "shaft": a_shaft, "script": a_script, "smelt": a_smelt}


# -------------------------------------------------------------------- Helfer
def find_table() -> list[int] | None:
    found = call("/scan", block="minecraft:crafting_table", radius=24, limit=1)
    return (found.get("pos") or [None])[0]


def make_table() -> bool:
    if count("crafting_table") == 0:
        made = a_craft({"item": "minecraft:crafting_table", "count": 1})
        if not made.get("ok"):
            return False
    p = [int(v) for v in pos()]
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        spot = (p[0] + dx, p[1], p[2] + dz)
        if not block(*spot).get("passable"):
            continue
        placed = a_place({"x": spot[0], "y": spot[1], "z": spot[2], "item": "crafting_table"})
        if placed.get("ok") and find_table():
            return True
    return False


# ------------------------------------------------------------- Pruefungen
def verify(expr: str) -> tuple[bool, str]:
    kind, _, rest = expr.partition(":")
    if kind == "inv":
        item, _, need = rest.partition(">=")
        have = count(item)
        return have >= int(need), f"inv {item}={have} (>= {need})"
    if kind == "block":
        coords, _, wanted = rest.partition("=")
        x, y, z = (int(v) for v in coords.split(","))
        got = block_id(x, y, z)
        return got == wanted, f"block {coords}={got} (== {wanted})"
    if kind == "empty":
        x, y, z = (int(v) for v in rest.split(","))
        got = block_id(x, y, z)
        return got in ("minecraft:air", "minecraft:cave_air"), f"empty {rest}={got}"
    if kind == "dim":
        got = str(state().get("dimension", ""))
        return rest in got, f"dim {got}"
    if kind == "screen":
        got = str(state().get("screen", ""))
        return (got == "" if rest == "none" else got == rest), f"screen {got}"
    return False, f"unbekannte Pruefung {expr}"


def journal(record: dict) -> None:
    record["t"] = time.strftime("%H:%M:%S")
    with open(JOURNAL, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def run_step(step: dict, dry: bool) -> bool:
    name = step.get("id", step.get("do", "?"))
    # "skip_if": Ziel schon erreicht -> Schritt gilt als erledigt.
    if step.get("skip_if") and all(verify(check)[0] for check in step["skip_if"]):
        journal({"step": name, "result": "already-done", "checks": step["skip_if"]})
        return True
    # "pre": Voraussetzung; fehlt sie, ist der Plan an dieser Stelle nicht ausfuehrbar.
    for check in step.get("pre", []):
        ok, detail = verify(check)
        if not ok:
            journal({"step": name, "result": "pre-failed", "detail": detail})
            return False
    if dry:
        journal({"step": name, "result": "dry", "do": step.get("do")})
        return True

    # Mehrdeutiger Schritt: das Decision-Modell waehlt zwischen benannten Optionen.
    if "decide" in step and "do" not in step:
        spec = step["decide"]
        options = list(spec.get("options") or {})
        if not options:
            journal({"step": name, "result": "decide-empty"})
            return False
        choice, meta = ask_decider(options, spec.get("model", "perplexity/pplx-decider-v1.3:free"))
        journal({"step": name, "result": "decided", "choice": choice, **meta})
        chosen = spec["options"][choice]
        step = {**step, **chosen}

    action = ACTIONS.get(step["do"])
    if action is None:
        journal({"step": name, "result": "unknown-action", "do": step.get("do")})
        return False

    for attempt in range(1, int(step.get("retries", 2)) + 1):
        result = action(step.get("args", {}))
        checks = step.get("verify", [])
        ok = bool(result.get("ok", True)) if not checks else True
        details = []
        for check in checks:
            passed, detail = verify(check)
            details.append(detail)
            ok = ok and passed
        journal({"step": name, "attempt": attempt, "do": step["do"],
                 "result": "ok" if ok else "failed", "checks": details,
                 "action": {k: v for k, v in result.items() if k != "state"}})
        if ok:
            return True
        time.sleep(1.5)

    # Rettungs-Entscheid: das Modell waehlt aus den erlaubten Auswegen.
    rescue = step.get("on_fail")
    if rescue:
        options = list(rescue.get("options") or {})
        if options:
            choice, meta = ask_decider(options, rescue.get("model", "perplexity/pplx-decider-v1.3:free"))
            journal({"step": name, "result": "rescue", "choice": choice, **meta})
            sub = rescue["options"][choice]
            return run_step({"id": f"{name}:{choice}", **sub}, dry)
    return False


def run_plan(path: str, dry: bool = False) -> int:
    plan = json.load(open(path, encoding="utf-8"))
    print(f"[plan] {plan.get('name', path)} — {len(plan['steps'])} Schritte", flush=True)
    for step in plan["steps"]:
        if not run_step(step, dry):
            print(f"[plan] STOP bei {step.get('id')}", flush=True)
            return 1
    print("[plan] fertig", flush=True)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run")
    run.add_argument("plan")
    run.add_argument("--port", type=int, default=PORT)
    run.add_argument("--dry", action="store_true")
    args = parser.parse_args()
    set_port(args.port)
    return run_plan(args.plan, args.dry)


if __name__ == "__main__":
    sys.exit(main())
