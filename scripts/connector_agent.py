#!/usr/bin/env python3
"""LLM agent that drives a REAL Minecraft client through the connector API.

The client (Fabric + aibrain-connector) joined a server like a normal player.
This script gives an LLM tools that talk to that client over localhost HTTP:
state, block lookup, pathfinding walk, mining, placing, chat.

Usage:
    python3 scripts/connector_agent.py --task "mine the stone at 213 100 215" \
        --verify "air:213,100,215"
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

try:  # liegt neben diesem Skript in scripts/
    import agent_trace
except ImportError:  # pragma: no cover - Live-Log ist optional
    class _NoTrace:
        @staticmethod
        def emit(*_args, **_kwargs) -> None:
            return None

    agent_trace = _NoTrace()

API = os.environ.get("CONNECTOR_API", "http://127.0.0.1:18799")
MODEL = os.environ.get("CONNECTOR_MODEL", "deepseek-chat")
ENDPOINT = os.environ.get("CONNECTOR_ENDPOINT", "https://api.deepseek.com/v1/chat/completions")


def load_env() -> None:
    env_file = Path.home() / ".hermes" / ".env"
    if not env_file.is_file():
        return
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def call(path: str, **params) -> dict:
    query = urllib.parse.urlencode(params)
    url = f"{API}{path}" + (f"?{query}" if query else "")
    with urllib.request.urlopen(url, timeout=30) as response:
        body = response.read().decode("utf-8", "replace")
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        return {"raw": body}


def is_current() -> bool:
    """Läuft dieser Prozess noch als Aufgabe des aktuellen Client-Laufs?

    Wird der Client neu gestartet, belegt die neue Aufgabe denselben lokalen
    API-Port. Ein alter Agent würde sonst gegen den neuen Client (und damit
    einen anderen Server) weiterarbeiten — er beendet sich stattdessen.
    """
    data_dir = os.environ.get("AIBRAIN_DATA_DIR")
    if not data_dir:
        return True
    try:
        run = json.loads((Path(data_dir) / "client-run.json").read_text())
    except (OSError, ValueError):
        return True
    task = (run or {}).get("task") or {}
    pid = task.get("pid")
    return pid in (None, os.getpid())


def state() -> dict:
    return call("/state")


def block(x: int, y: int, z: int) -> dict:
    return call("/block", x=x, y=y, z=z)


def wait_arrival(timeout: float = 90.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        current = state()
        detail = current.get("detail", "")
        if detail.startswith("arrived") or detail.startswith("stuck") or detail.startswith("no path"):
            return current
        if detail.startswith("block broken"):
            return current
        time.sleep(1.0)
    return state()


def do_goto(x: int, y: int, z: int) -> dict:
    call("/goto", x=x, y=y, z=z)
    return wait_arrival()


def do_mine(x: int, y: int, z: int) -> dict:
    call("/mine", x=x, y=y, z=z)
    deadline = time.time() + 120
    while time.time() < deadline:
        current = state()
        target = block(x, y, z)
        if target.get("id") == "minecraft:air":
            return {"ok": True, "state": current, "block": target}
        if "stuck" in current.get("detail", ""):
            return {"ok": False, "state": current, "block": target}
        time.sleep(1.5)
    return {"ok": False, "timeout": True, "block": block(x, y, z)}


def do_place(x: int, y: int, z: int) -> dict:
    call("/place", x=x, y=y, z=z)
    deadline = time.time() + 60
    while time.time() < deadline:
        target = block(x, y, z)
        if target.get("id") not in ("minecraft:air", None):
            return {"ok": True, "block": target}
        time.sleep(1.5)
    return {"ok": False, "block": block(x, y, z)}


def do_scan(block: str, radius: int = 24, limit: int = 8) -> dict:
    if ":" not in block:
        block = "minecraft:" + block
    return call("/scan", block=block, radius=int(radius), limit=int(limit))


def do_inventory() -> dict:
    return call("/inventory")


TOOL_IMPLS = {
    "get_state": lambda **kw: state(),
    "get_block": lambda x, y, z, **kw: block(int(x), int(y), int(z)),
    "goto": lambda x, y, z, **kw: do_goto(int(x), int(y), int(z)),
    "mine": lambda x, y, z, **kw: do_mine(int(x), int(y), int(z)),
    "place": lambda x, y, z, **kw: do_place(int(x), int(y), int(z)),
    "chat": lambda text, **kw: (call("/chat", text=text), {"ok": True})[1],
    "scan": lambda block, radius=24, limit=8, **kw: do_scan(block, radius, limit),
    "inventory": lambda **kw: do_inventory(),
}

TOOLS = [
    {"type": "function", "function": {
        "name": "get_state",
        "description": "Current player position, health, dimension and what the client is doing.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "get_block",
        "description": "Block id and whether it is walkable at a world position.",
        "parameters": {"type": "object", "properties": {
            "x": {"type": "integer"}, "y": {"type": "integer"}, "z": {"type": "integer"}},
            "required": ["x", "y", "z"]},
    }},
    {"type": "function", "function": {
        "name": "goto",
        "description": "Walk to a block position using A* pathfinding. Blocks until arrived, stuck or no path.",
        "parameters": {"type": "object", "properties": {
            "x": {"type": "integer"}, "y": {"type": "integer"}, "z": {"type": "integer"}},
            "required": ["x", "y", "z"]},
    }},
    {"type": "function", "function": {
        "name": "mine",
        "description": "Break the block at a position (walks into reach first). Returns the resulting block.",
        "parameters": {"type": "object", "properties": {
            "x": {"type": "integer"}, "y": {"type": "integer"}, "z": {"type": "integer"}},
            "required": ["x", "y", "z"]},
    }},
    {"type": "function", "function": {
        "name": "place",
        "description": "Right-click to place the held block at a position (walks into reach first).",
        "parameters": {"type": "object", "properties": {
            "x": {"type": "integer"}, "y": {"type": "integer"}, "z": {"type": "integer"}},
            "required": ["x", "y", "z"]},
    }},
    {"type": "function", "function": {
        "name": "chat",
        "description": "Send a chat message or a slash command as the player.",
        "parameters": {"type": "object", "properties": {"text": {"type": "string"}},
            "required": ["text"]},
    }},
    {"type": "function", "function": {
        "name": "scan",
        "description": "Find the nearest blocks of one type around the player (ids like minecraft:sand). "
                       "Returns world positions, nearest first.",
        "parameters": {"type": "object", "properties": {
            "block": {"type": "string"},
            "radius": {"type": "integer"},
            "limit": {"type": "integer"}}, "required": ["block"]},
    }},
    {"type": "function", "function": {
        "name": "inventory",
        "description": "Current inventory as item id -> count. Use it to prove that something was collected.",
        "parameters": {"type": "object", "properties": {}},
    }},
]


def llm(messages: list[dict]) -> dict:
    payload = {
        "model": MODEL,
        "messages": messages,
        "tools": TOOLS,
        "tool_choice": "auto",
        "temperature": 0.2,
    }
    request = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(payload).encode(),
        headers={
            "content-type": "application/json",
            "authorization": f"Bearer {os.environ.get('DEEPSEEK_API_KEY') or os.environ.get('AIBRAIN_API_KEY')}",
        },
    )
    started = time.time()
    agent_trace.emit("llm_request", model=MODEL, messages=messages[-6:], tools=[t["function"]["name"] for t in TOOLS])
    with urllib.request.urlopen(request, timeout=120) as response:
        answer = json.loads(response.read())
    choice = (answer.get("choices") or [{}])[0].get("message") or {}
    trace_fields = {
        "model": answer.get("model", MODEL),
        "content": choice.get("content"),
        "tool_calls": choice.get("tool_calls"),
        "usage": answer.get("usage"),
        "duration_ms": int((time.time() - started) * 1000),
    }
    # DeepSeek-Reasoner liefert den Denkweg getrennt; wenn vorhanden, gehört er ins Log.
    if choice.get("reasoning_content"):
        trace_fields["reasoning"] = choice["reasoning_content"]
    agent_trace.emit("llm_response", **trace_fields)
    return answer


MATERIALS = {
    "sand": "minecraft:sand", "sandstein": "minecraft:sandstone", "stone": "minecraft:stone",
    "stein": "minecraft:stone", "dirt": "minecraft:dirt", "erde": "minecraft:dirt",
    "gravel": "minecraft:gravel", "kies": "minecraft:gravel", "holz": "minecraft:oak_log",
    "log": "minecraft:oak_log", "wood": "minecraft:oak_log", "coal": "minecraft:coal_ore",
}


def run_simple(task: str):
    """Deterministische Kurzaufgaben; None = das LLM übernimmt."""
    text = task.strip().lower()
    match = re.search(r"(?:hole|mine|collect|grab|bau(?:e)?|mine)\D*?(\d+)\s*([a-zäöü]+)", text)
    if match:
        count, material = int(match.group(1)), match.group(2)
        block_id = MATERIALS.get(material, f"minecraft:{material}")
        # Ein Job statt Pingpong pro Block: der Client entscheidet im Tick,
        # welcher Block dran ist, haelt das Werkzeug und graebt ohne Pause.
        started = call("/job", block=block_id, count=count, radius=32)
        if not started.get("ok"):
            call("/chat", text=f"Ich finde kein {material} in der Naehe.")
            return (False, f"kein {material} in Reichweite")
        print(f"[agent] Job: {count} {block_id}, {started.get('targets')} Ziele", flush=True)
        last = -1
        while True:
            status = call("/job/status")
            mined = int(status.get("mined") or 0)
            if mined != last:
                last = mined
                print(f"[agent] {mined}/{count} {block_id}", flush=True)
            if not status.get("active"):
                done = int(status.get("have") or 0) - int(status.get("baseline") or 0)
                detail = f"{done}/{count} {block_id} gesammelt"
                call("/chat", text=("Fertig: " if done >= count else "Nur ") + detail)
                return (done >= count, detail)
            time.sleep(1)

    match = re.search(r"(?:geh|goto|lauf)\D*(-?\d+)\D+(-?\d+)\D+(-?\d+)", text)
    if match:
        x, y, z = (int(match.group(i)) for i in (1, 2, 3))
        do_goto(x, y, z)
        return (True, f"bei {x},{y},{z} angekommen")

    match = re.search(r"(?:sag|say|schreib)\s+(.+)", task, re.IGNORECASE)
    if match:
        call("/chat", text=match.group(1))
        return (True, "Chat gesendet")
    return None


def wait_for_play(timeout: float = 240.0) -> tuple[bool, dict]:
    """Wartet, bis der Client das Spiel betreten hat (Server-Login ist langsam).

    Die Aufgabe startet mit dem Client, nicht mit einer offenen Browser-Seite:
    so bleibt sie nicht liegen, wenn der Tab zu ist. Bei einer klaren Ablehnung
    (Whitelist, Bann) brechen wir sofort mit dem Grund ab statt 4 Minuten zu warten.
    """
    print("[agent] warte auf den Server …", flush=True)
    deadline = time.time() + timeout
    last: dict = {}
    while time.time() < deadline:
        try:
            last = call("/connection")
        except Exception:  # API noch nicht bereit
            last = {}
            time.sleep(1.0)
            continue
        phase = last.get("phase")
        if phase == "PLAY":
            return True, last
        reason = (last.get("lastDisconnect") or {}).get("reason") if isinstance(last.get("lastDisconnect"), dict) else None
        if phase == "disconnected" and reason:
            print(f"[agent] Server hat den Client abgelehnt: {reason}", flush=True)
            return False, last
        time.sleep(1.0)
    print("[agent] keine Verbindung zum Server", flush=True)
    return False, last


def verify(spec: str) -> tuple[bool, str]:
    if not spec:
        return True, "keine Prüfung angefordert"
    kind, _, coords = spec.partition(":")
    x, y, z = (int(part) for part in coords.split(","))
    if kind == "air":
        current = block(x, y, z)
        return current.get("id") == "minecraft:air", f"block at {x},{y},{z} is {current.get('id')}"
    if kind == "solid":
        current = block(x, y, z)
        return current.get("id") not in ("minecraft:air", None), f"block at {x},{y},{z} is {current.get('id')}"
    if kind == "near":
        current = state()
        px, py, pz = current.get("pos", [0, 0, 0])
        distance = ((px - x) ** 2 + (pz - z) ** 2) ** 0.5
        return distance <= 2.5, f"player is {distance:.1f} blocks from {x},{z}"
    return False, f"unknown verification {spec!r}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--task", required=True)
    parser.add_argument("--verify", default="")
    parser.add_argument("--max-steps", type=int, default=14)
    args = parser.parse_args()

    load_env()
    if not (os.environ.get("DEEPSEEK_API_KEY") or os.environ.get("AIBRAIN_API_KEY")):
        print("FAIL: no API key (DEEPSEEK_API_KEY)")
        return 2

    connected, connection = wait_for_play()
    if not connected:
        reason = ""
        if isinstance(connection.get("lastDisconnect"), dict):
            reason = connection["lastDisconnect"].get("reason") or ""
        if reason:
            print(f"FAIL: Der Server hat den Client abgelehnt: {reason}")
        else:
            print("FAIL: Der Client ist nicht auf dem Server angekommen.")
        return 3
    try:
        print(f"[agent] verbunden als {state().get('name', '?')}", flush=True)
    except Exception:
        print("[agent] verbunden", flush=True)

    # 2026-12-10: Einfache Aufgaben deterministisch ausführen, bevor das LLM
    # entscheidet. Das Modell hatte "hole 3 sand" als Chat-Auftrag verstanden
    # und mit "Hallo" geantwortet. Sammeln/Laufen/Sagen brauchen kein LLM.
    simple = run_simple(args.task)
    if simple is not None:
        ok, detail = simple
        print(f"[agent] final: {detail}", flush=True)
        print(("PASS" if ok else "FAIL") + ": " + detail, flush=True)
        return 0 if ok else 2

    agent_trace.emit("run_start", task=args.task, verify=args.verify, model=MODEL,
                     state=state(), inventory=call("/inventory"))
    messages = [
        {"role": "system", "content": (
            "You control a real Minecraft player through tools. Work strictly step by step.\n"
            "COLLECT TASKS (\"hole/mine/collect N <material>\"):\n"
            "1. inventory -> remember the count of that material.\n"
            "2. scan(block=<material>, radius=24) -> nearest positions.\n"
            "3. goto the nearest position, then mine it. If goto reports stuck, take the next position.\n"
            "4. inventory again after each mine; repeat until count increased by N.\n"
            "5. Only then finish with one short German sentence that names the real number.\n"
            "Never answer a collect task with chat alone. If scan finds nothing, say so explicitly.\n"
            "Coordinates are absolute block positions. Never claim success without a tool result."
        )},
        {"role": "user", "content": args.task},
    ]

    for step in range(args.max_steps):
        response = llm(messages)
        message = response["choices"][0]["message"]
        messages.append(message)
        calls = message.get("tool_calls") or []
        if not calls:
            print(f"[agent] final: {message.get('content')}")
            break
        if not is_current():
            print("[agent] Lauf wurde ersetzt — beende.", flush=True)
            return 4
        for tool_call in calls:
            name = tool_call["function"]["name"]
            arguments = json.loads(tool_call["function"].get("arguments") or "{}")
            tool_started = time.time()
            implementation = TOOL_IMPLS.get(name)
            if implementation is None:
                result = {"error": f"unknown tool {name}"}
            else:
                try:
                    result = implementation(**arguments)
                except Exception as error:  # noqa: BLE001 - report to the model
                    result = {"error": str(error)}
            print(f"[tool] {name} {arguments} -> {json.dumps(result)[:300]}")
            agent_trace.emit("tool_call", name=name, args=arguments, result=result,
                             duration_ms=int((time.time() - tool_started) * 1000))
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call["id"],
                "content": json.dumps(result)[:4000],
            })

    ok, detail = verify(args.verify)
    agent_trace.emit("run_end", ok=ok, detail=detail, steps=args.max_steps)
    print(("PASS" if ok else "FAIL") + f": {detail}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
