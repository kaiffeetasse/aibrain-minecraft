#!/usr/bin/env python3
"""End-to-end live test harness for AIBrain.

Builds the mod, starts a real Minecraft 26.3 Fabric server, drives it over
RCON, asserts world state, and stops the server again. No mocks: every
assertion is read back from the running game.

Usage:
    python3 scripts/live_test.py                  # build + selftest
    python3 scripts/live_test.py --no-build       # reuse current jar
    python3 scripts/live_test.py --scenario task --task "mine 3 dirt"
    python3 scripts/live_test.py --keep-server    # leave it running
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER_DIR = ROOT / "testserver"
JAVA = Path.home() / ".local" / "jdk-25" / "bin" / "java"
RCON_HOST = "127.0.0.1"
RCON_PORT = 25575
RCON_PASSWORD = "aibrain-test"
BOT = "SelftestBot"

sys.path.insert(0, str(ROOT / "scripts"))
from rcon import run as rcon  # noqa: E402
from serverlock import ServerBusy, server_lock  # noqa: E402


class Server:
    def __init__(self, log_path: Path):
        self.log_path = log_path
        self.proc: subprocess.Popen | None = None
        self.log = None

    def start(self, timeout: float = 180.0) -> None:
        self.log = self.log_path.open("w", encoding="utf-8")
        self.proc = subprocess.Popen(
            [str(JAVA), "-Xms1G", "-Xmx2G", "-jar", "fabric-server-launch.jar", "nogui"],
            cwd=SERVER_DIR,
            stdout=self.log,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
        )
        deadline = time.time() + timeout
        while time.time() < deadline:
            text = self.log_path.read_text(encoding="utf-8", errors="replace")
            if "Done (" in text and "For help, type" in text:
                return
            if self.proc.poll() is not None:
                raise RuntimeError("server exited during startup:\n" + text[-3000:])
            time.sleep(1.0)
        raise TimeoutError("server did not finish startup in time")

    def cmd(self, command: str, timeout: float = 20.0) -> str:
        return rcon(RCON_HOST, RCON_PORT, RCON_PASSWORD, command, timeout)

    def stop(self) -> None:
        if self.proc is None:
            return
        try:
            self.cmd("stop", timeout=10)
        except Exception:
            pass
        try:
            self.proc.wait(timeout=90)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=20)
        if self.log:
            self.log.close()
        self.proc = None

    def log_text(self) -> str:
        return self.log_path.read_text(encoding="utf-8", errors="replace")


class Checks:
    def __init__(self) -> None:
        self.results: list[tuple[str, bool, str]] = []

    def check(self, name: str, ok: bool, detail: str = "") -> bool:
        self.results.append((name, bool(ok), detail))
        print(("  PASS  " if ok else "  FAIL  ") + name + (f"  [{detail}]" if detail else ""))
        return ok

    def report(self) -> int:
        failed = [r for r in self.results if not r[1]]
        print(f"\n{len(self.results) - len(failed)}/{len(self.results)} checks passed")
        if failed:
            print("FAILED: " + ", ".join(r[0] for r in failed))
            return 1
        return 0


def build() -> None:
    print("== build ==")
    env = dict(os.environ)
    result = subprocess.run(
        [str(ROOT / "gradlew"), "build", "--console=plain", "-q"],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=900,
    )
    if result.returncode != 0:
        print(result.stdout[-4000:])
        print(result.stderr[-4000:])
        raise SystemExit("gradle build failed")
    jar = ROOT / "build" / "libs" / "aibrain-0.1.0.jar"
    shutil.copy2(jar, SERVER_DIR / "mods" / "aibrain.jar")
    print(f"copied {jar.name} -> testserver/mods/aibrain.jar")


def parse_status(text: str) -> dict:
    """Parses /aibrain status into a dict."""
    out: dict[str, object] = {}
    m = re.search(r"Pos (-?[\d.]+) (-?[\d.]+) (-?[\d.]+)", text)
    if m:
        out["pos"] = tuple(float(x) for x in m.groups())
    m = re.search(r"HP ([\d.]+)", text)
    if m:
        out["hp"] = float(m.group(1))
    m = re.search(r"Task (.*?) \| Last (.*)$", text)
    if m:
        out["task"] = m.group(1)
        out["last"] = m.group(2)
    return out


def wait_task_done(server: Server, previous_last: str, timeout: float = 240.0) -> dict:
    """Waits until a task has finished: task idle AND the result line changed."""
    deadline = time.time() + timeout
    status: dict = {}
    while time.time() < deadline:
        status = parse_status(server.cmd("aibrain status"))
        last = str(status.get("last", ""))
        if status.get("task") == "idle" and last != previous_last and last != "no task yet":
            return status
        time.sleep(1.0)
    return status


def _top_level_compounds(raw: str) -> list[str]:
    """Splits a printed NBT list into its top-level {...} compounds."""
    items: list[str] = []
    depth = 0
    start = None
    for index, char in enumerate(raw):
        if char == "{":
            if depth == 0:
                start = index
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0 and start is not None:
                items.append(raw[start:index + 1])
                start = None
    return items


def count_inventory(server: Server, item: str) -> int:
    """Sum of a given item id in the player's inventory, read via NBT.

    The printed NBT order is not stable (count may precede id), so each
    top-level compound is parsed on its own instead of with one regex.
    """
    raw = server.cmd(f"data get entity {BOT} Inventory")
    total = 0
    for compound in _top_level_compounds(raw):
        id_match = re.search(r'id:\s*"([^"]+)"', compound)
        count_match = re.search(r'count:\s*(\d+)', compound)
        if id_match and count_match and id_match.group(1) == item:
            total += int(count_match.group(1))
    return total


def block_at(server: Server, x: int, y: int, z: int) -> str:
    raw = server.cmd(f"execute if block {x} {y} {z} minecraft:air")
    return "air" if "Test passed" in raw or "passed" in raw.lower() else "not-air"


def scenario_selftest(server: Server, checks: Checks) -> None:
    print("\n== scenario: deterministic selftest ==")
    server.cmd("gamerule sendCommandFeedback true")
    print(server.cmd(f"aibrain spawn {BOT}").strip())
    time.sleep(1.0)
    listing = server.cmd("list")
    checks.check("bot appears in player list", BOT in listing, listing.strip())

    status = parse_status(server.cmd("aibrain status"))
    checks.check("bot has full health", status.get("hp") == 20.0, str(status.get("hp")))

    previous = str(status.get("last", "no task yet"))
    print(server.cmd("aibrain selftest").strip())
    status = wait_task_done(server, previous)
    last = str(status.get("last", ""))
    checks.check("selftest reported OK", last.startswith("OK selftest"), last)

    logs = server.log_text()
    checks.check("server log contains SELFTEST PASS", "SELFTEST PASS" in logs)
    checks.check("no SELFTEST FAIL in log", "SELFTEST FAIL" not in logs)

    logs_count = count_inventory(server, "minecraft:oak_log")
    checks.check("bot picked up the mined oak_log", logs_count >= 1, f"oak_log={logs_count}")

    pos = status.get("pos")
    if pos:
        checks.check("bot actually moved", abs(pos[2]) >= 1.0, f"pos={pos}")
    else:
        checks.check("bot actually moved", False, "no position in status")


def scenario_actions(server: Server, checks: Checks) -> None:
    print("\n== scenario: pathfinding + targeted mining ==")
    server.cmd(f"aibrain spawn {BOT}")
    time.sleep(1.0)

    previous = str(parse_status(server.cmd("aibrain status")).get("last", "no task yet"))
    print(server.cmd("aibrain goto 8 -60 8").strip())
    status = wait_task_done(server, previous, timeout=180)
    last = str(status.get("last", ""))
    checks.check("pathfinding reported arrival", '"arrived":true' in last, last)
    pos = status.get("pos")
    if pos:
        distance = ((pos[0] - 8.5) ** 2 + (pos[2] - 8.5) ** 2) ** 0.5
        checks.check("bot physically reached the goal", distance <= 2.5, f"distance={distance:.2f} pos={pos}")
    else:
        checks.check("bot physically reached the goal", False, "no position")

    before_dirt = count_inventory(server, "minecraft:dirt")
    server.cmd("setblock 10 -61 8 minecraft:dirt")
    time.sleep(0.5)
    checks.check("test block prepared", block_matches(server, 10, -61, 8, "minecraft:dirt"))
    previous = str(parse_status(server.cmd("aibrain status")).get("last", ""))
    print(server.cmd("aibrain mine 10 -61 8").strip())
    status = wait_task_done(server, previous, timeout=180)
    last = str(status.get("last", ""))
    checks.check("mining task reported success", '"ok":true' in last, last)
    checks.check("block is gone in the world", block_at(server, 10, -61, 8) == "air")
    after_dirt = count_inventory(server, "minecraft:dirt")
    checks.check("dirt drop was collected", after_dirt > before_dirt, f"dirt {before_dirt}->{after_dirt}")


def wait_agent_done(server: Server, timeout: float = 420.0) -> dict:
    """Waits until the agent reports idle with a final OK/FAIL result."""
    deadline = time.time() + timeout
    status: dict = {"last": "", "agent": ""}
    while time.time() < deadline:
        raw = server.cmd("aibrain agent").strip()
        status["agent"] = raw
        parts = [part.strip() for part in raw.split("||")]
        if len(parts) >= 3:
            state = parts[0].replace("AGENT", "").strip()
            last = "||".join(parts[2:]).strip()
            status["last"] = last
            if state == "idle" and (last.startswith("OK agent:") or last.startswith("FAIL agent:")):
                return status
        time.sleep(1.5)
    return status


def block_matches(server: Server, x: int, y: int, z: int, block: str) -> bool:
    raw = server.cmd(f"execute if block {x} {y} {z} {block}")
    return "Test passed" in raw or "passed" in raw.lower()


def count_container(server: Server, x: int, y: int, z: int, item: str) -> int:
    raw = server.cmd(f"data get block {x} {y} {z} Items")
    total = 0
    for compound in _top_level_compounds(raw):
        id_match = re.search(r'id:\s*"([^"]+)"', compound)
        count_match = re.search(r'count:\s*(\d+)', compound)
        if id_match and count_match and id_match.group(1) == item:
            total += int(count_match.group(1))
    return total


def scenario_task(server: Server, checks: Checks, task: str, give: str = "", expect: list[str] | None = None,
                  pre: list[str] | None = None, no_entity: list[str] | None = None,
                  expect_chest: list[str] | None = None) -> None:
    print(f"\n== scenario: agent task '{task}' ==")
    server.cmd(f"aibrain spawn {BOT}")
    time.sleep(1.0)
    if give:
        print(server.cmd(f"give {BOT} {give}").strip())
        time.sleep(0.5)
    for command in pre or []:
        print(server.cmd(command).strip())
    time.sleep(0.5)
    print(server.cmd(f"aibrain task {task}").strip())
    status = wait_agent_done(server, timeout=420)
    last = str(status.get("last", ""))
    checks.check("agent reached a final state", last.startswith("OK agent:") or last.startswith("FAIL agent:"), last)
    checks.check("agent reported success", last.startswith("OK agent:"), last)

    trace = [line for line in server.log_text().splitlines() if "Tool " in line or "Agent " in line]
    print("--- agent trace (last 12) ---")
    for line in trace[-12:]:
        print("  " + line.split("]: ", 1)[-1][:200])

    for spec in expect or []:
        x, y, z, block = spec.split(",")
        ok = block_matches(server, int(x), int(y), int(z), block.strip())
        checks.check(f"world contains {block.strip()} at {x},{y},{z}", ok)

    for entity_id in no_entity or []:
        raw = server.cmd(f"execute if entity @e[type={entity_id}]")
        gone = "Test passed" not in raw and "passed" not in raw.lower()
        checks.check(f"no {entity_id} left alive", gone, raw.strip()[:80])

    for spec in expect_chest or []:
        x, y, z, item, count = spec.split(",")
        actual = count_container(server, int(x), int(y), int(z), item.strip())
        checks.check(f"container at {x},{y},{z} holds {count}x {item.strip()}", actual == int(count), f"actual={actual}")


def run_live() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-build", action="store_true")
    parser.add_argument("--scenario", default="selftest", choices=["selftest", "actions", "task"])
    parser.add_argument("--task", default="")
    parser.add_argument("--give", default="", help="Items to give the bot before the task, e.g. 'minecraft:oak_planks 8'")
    parser.add_argument("--expect", action="append", default=[], help="x,y,z,blockid that must exist after the task")
    parser.add_argument("--pre", action="append", default=[], help="RCON command to run before the task (e.g. summon)")
    parser.add_argument("--no-entity", action="append", default=[], help="entity id that must not exist after the task")
    parser.add_argument("--expect-chest", action="append", default=[], help="x,y,z,item,count that a container must hold")
    parser.add_argument("--keep-server", action="store_true")
    parser.add_argument("--log", default=str(ROOT / "testserver" / "live_test.log"))
    args = parser.parse_args()

    if not args.no_build:
        build()

    # Stop a server that may still be running from a previous run.
    try:
        rcon(RCON_HOST, RCON_PORT, RCON_PASSWORD, "stop", 5)
        time.sleep(8)
    except Exception:
        pass

    log_path = Path(args.log)
    server = Server(log_path)
    checks = Checks()
    try:
        print("== starting server ==")
        server.start()
        print("server ready")
        if args.scenario == "selftest":
            scenario_selftest(server, checks)
        elif args.scenario == "actions":
            scenario_actions(server, checks)
        else:
            scenario_task(server, checks, args.task, args.give, args.expect, args.pre, args.no_entity, args.expect_chest)
    finally:
        if not args.keep_server:
            print("== stopping server ==")
            server.stop()

    return checks.report()


def main() -> int:
    # live_test stops and starts the server in testserver/ itself; the flock
    # keeps a parallel tame/blaze run from driving the same RCON port (OPS-6).
    try:
        with server_lock("live", SERVER_DIR):
            return run_live()
    except ServerBusy as busy:
        print(f"{busy.message}; refusing to start", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
