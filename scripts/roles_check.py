#!/usr/bin/env python3
"""BIZ-2 live check: specialist roles narrower than the all-rounder.

Every assertion runs against the real test server over RCON plus the running
web console, and each one is named so a failure says which promise broke:

  presets      the jar carries lumberjack/miner/builder and `aibrain role list` shows them
  switch       `aibrain role lumberjack` narrows the registry (and refuses while busy)
  forbidden    a place_block/build_box call under lumberjack is refused *by name*
  json-reload  a tool added to <server>/config/aibrain/roles/lumberjack.json works
               after `aibrain role reload` — no restart, no code change (AC5)
  web-roles    GET /api/roles answers with the presets and the capability mask
  web-mask     POST /api/session skill=build_box under lumberjack → 400
               skill_not_in_role and the monthly counter does not move

Usage:
  python3 scripts/roles_check.py            # run + record in state/runs.jsonl
  python3 scripts/roles_check.py --no-record
"""
from __future__ import annotations

import argparse
import http.cookiejar
import json
import os
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import lab  # noqa: E402  (RUNS/PROGRESS/append_run live there)
import mcenv  # noqa: E402
from rcon import run as rcon  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
JAR = ROOT / "build" / "libs" / "aibrain-0.1.0.jar"
WEB = os.environ.get("AIBRAIN_WEB_URL", "http://127.0.0.1:3101")
TOKEN = os.environ.get("AIBRAIN_WEB_TOKEN", "")
ROLES = ("lumberjack", "miner", "prospector", "builder",
         "alchemist", "farmer", "guard", "angler")
# One tool each new profession must *not* have (the neighbour's signature tool).
FORBIDDEN = {
    "prospector": "build_box",
    "alchemist": "mine_block",
    "farmer": "attack",
    "guard": "place_block",
    "angler": "attack",
}


class Checks:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, name: str, ok: bool, detail: str) -> None:
        self.items.append({"name": name, "ok": bool(ok), "detail": detail})
        print(f"[{'ok  ' if ok else 'FAIL'}] {name}: {detail}")

    @property
    def passed(self) -> bool:
        return all(item["ok"] for item in self.items)


def cmd(command: str) -> str:
    host, port, password = mcenv.rcon_settings()
    return rcon(host, port, password, command)


# WEB-5: the console keeps one session per browser, identified by an httpOnly
# cookie. A CLI client therefore has to behave like one: remember the cookie of
# `connect` and send it with the follow-up calls.
COOKIES = http.cookiejar.CookieJar()
OPENER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(COOKIES), urllib.request.HTTPSHandler())
OPENER.addheaders = [("content-type", "application/json")]


def http(path: str, body: dict | None = None, method: str = "GET") -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(WEB + path, data=data, method=method)
    request.add_header("content-type", "application/json")
    if TOKEN:
        request.add_header("x-aibrain-token", TOKEN)
    try:
        with OPENER.open(request, timeout=20) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}")


def role_line() -> str:
    return cmd("aibrain role")


def set_role(name: str) -> str:
    return cmd(f"aibrain role {name}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-record", action="store_true")
    args = parser.parse_args()

    checks = Checks()

    # presets ----------------------------------------------------------------
    try:
        names = zipfile.ZipFile(JAR).namelist()
        bundled = sorted(Path(n).stem for n in names if n.startswith("roles/") and n.endswith(".json"))
        checks.add("presets", bundled == sorted(ROLES), f"jar roles: {', '.join(bundled) or 'none'}")
    except (OSError, zipfile.BadZipFile) as exc:
        checks.add("presets", False, f"jar unreadable: {exc}")

    listing = cmd("aibrain role list")
    checks.add("presets-list", all(role in listing for role in ROLES), listing[:160])

    # a running task must not be re-roled ------------------------------------
    busy_refusal = ""
    if "Task idle" not in cmd("aibrain status"):
        busy_refusal = set_role("miner")
        checks.add("switch-busy", busy_refusal.startswith("FAIL role: agent busy"), busy_refusal[:120])

    # switch -----------------------------------------------------------------
    switched = set_role("lumberjack")
    line = role_line()
    allowed = switched.split("tools ")[-1] if "tools " in switched else "?"
    checks.add(
        "switch",
        switched.startswith("ROLE lumberjack") and line.startswith("ROLE lumberjack") and allowed.startswith("15/"),
        f"{switched[:100]} | echo: {line[:60]}",
    )

    # all eight professions switch, and each refuses the neighbour's tool ------
    failures: list[str] = []
    for role in ROLES:
        answer = set_role(role)
        if not answer.startswith(f"ROLE {role}"):
            failures.append(f"{role}: {answer[:60]}")
    checks.add("switch-all", not failures, "8 Rollen schaltbar" if not failures else "; ".join(failures))

    refusals: list[str] = []
    for role, tool in FORBIDDEN.items():
        set_role(role)
        answer = cmd(f"aibrain tool {tool} {{}}")
        if not answer.startswith(f"tool not available for role '{role}': {tool}"):
            refusals.append(f"{role}/{tool}: {answer[:60]}")
    checks.add("forbidden-new", not refusals,
               "5 Rollen lehnen das Nachbar-Tool mit Namen ab" if not refusals else "; ".join(refusals))
    set_role("lumberjack")

    # forbidden tool by name -------------------------------------------------
    refusal = cmd('aibrain tool place_block {"x":600,"y":101,"z":602,"item":"minecraft:dirt"}')
    checks.add(
        "forbidden",
        "tool not available for role 'lumberjack'" in refusal and "place_block" in refusal,
        refusal[:160],
    )

    # AC5: JSON override + reload --------------------------------------------
    override = mcenv.server_dir() / "config" / "aibrain" / "roles" / "lumberjack.json"
    source = ROOT / "config" / "aibrain" / "roles" / "lumberjack.json"
    payload = json.loads(source.read_text())
    payload["tools"].insert(payload["tools"].index("mine_nearest") + 1, "place_block")
    override.parent.mkdir(parents=True, exist_ok=True)
    override.write_text(json.dumps(payload, indent=2, ensure_ascii=False))
    try:
        reloaded = cmd("aibrain role reload")
        widened = cmd(
            'aibrain tool place_block {"x":600,"y":101,"z":602,"item":"minecraft:dirt"}')
        no_role_error = "tool not available for role" not in widened
        checks.add(
            "json-reload",
            "tools 16/" in reloaded and no_role_error,
            f"{reloaded[:90]} | place_block answer: {widened[:90]}",
        )
    finally:
        override.unlink(missing_ok=True)
        try:
            override.parent.rmdir()
        except OSError:
            pass
        restored = cmd("aibrain role reload")
        strict = cmd('aibrain tool place_block {"x":600,"y":101,"z":602,"item":"minecraft:dirt"}')
        checks.add(
            "json-revert",
            "tools 15/" in restored and "tool not available for role 'lumberjack'" in strict,
            restored[:90],
        )

    # web: presets + capability mask -----------------------------------------
    status, answer = http("/api/roles")
    ids = [role["id"] for role in answer.get("roles", [])]
    masks = {role["id"]: role.get("capabilities", {}).get("cannot", []) for role in answer.get("roles", [])}
    checks.add(
        "web-roles",
        status == 200 and "allrounder" in ids and all(role in ids for role in ROLES) and masks.get("lumberjack"),
        f"HTTP {status} ids={ids} lumberjack.cannot={masks.get('lumberjack')}",
    )

    # web: capability mask in the execution path, quota untouched ------------
    host, port, password = mcenv.rcon_settings()
    before = http("/api/quota")[1].get("quota", {}).get("used")
    status, connected = http(
        "/api/session",
        {"action": "connect", "host": host, "port": port, "password": password, "bot": "AIBrain", "role": "lumberjack"},
        "POST",
    )
    try:
        run_status, refused = http(
            "/api/session",
            {"action": "skill", "skill": "build_box", "args": {"x1": 600, "y1": 101, "z1": 600,
                                                              "x2": 601, "y2": 102, "z2": 601}},
            "POST",
        )
        after = http("/api/quota")[1].get("quota", {}).get("used")
        checks.add(
            "web-mask",
            status == 200 and run_status == 400 and refused.get("error") == "skill_not_in_role" and before == after,
            f"connect {status} role={connected.get('session', {}).get('role')} "
            f"skill {run_status} {refused.get('error')} used {before}->{after}",
        )
    finally:
        http("/api/session", None, "DELETE")

    # leave the shared server as found ---------------------------------------
    final = set_role("allrounder")
    checks.add("restore", final.startswith("ROLE allrounder"), final[:100])

    record = {"id": "web-biz2", "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "passed": checks.passed,
              "checks": checks.items}
    if not args.no_record:
        lab.append_run(record)
    print(json.dumps(record, ensure_ascii=False)[:300])
    return 0 if checks.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
