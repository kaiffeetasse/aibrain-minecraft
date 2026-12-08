#!/usr/bin/env python3
"""TOK-1 benchmark: eight small tasks, N repetitions, verified over RCON.

Compares approaches (variant A = the agent of the day) on success rate, LLM
calls, tokens, USD and wall time. Records every run in ``state/runs.jsonl``
(kind ``bench``) and writes the per-task summary as a markdown table.

Usage:
  python3 scripts/bench.py --task B6-torches-8 --reps 2
  python3 scripts/bench.py --task all --reps 5 --variant A --lang mix
  python3 scripts/bench.py --report
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import threading
import time
from pathlib import Path

from lab import (
    BOT,
    ROOT,
    append_run,
    bot_status,
    cmd,
    ensure_server,
    inventory,
    load_runs,
    offline_detail,
    reset_inventory,
    server_lock,
    wait_for_agent,
)

TASKS_FILE = Path(__file__).resolve().parent / "bench_tasks.json"
STARTS_FILE = ROOT / "config" / "bench" / "starts.json"

# RCON cannot resolve item tags, so the log family is spelled out (TOK-1 step 7).
_LOG_SPECIES = ["oak", "birch", "spruce", "jungle", "acacia", "dark_oak",
                "mangrove", "cherry", "pale_oak"]
LOG_FAMILY = [item for species in _LOG_SPECIES
              for item in (f"minecraft:{species}_log", f"minecraft:{species}_wood",
                           f"minecraft:stripped_{species}_log",
                           f"minecraft:stripped_{species}_wood")]
LOG_FAMILY += ["minecraft:crimson_stem", "minecraft:crimson_hyphae",
               "minecraft:warped_stem", "minecraft:warped_hyphae",
               "minecraft:stripped_crimson_stem", "minecraft:stripped_crimson_hyphae",
               "minecraft:stripped_warped_stem", "minecraft:stripped_warped_hyphae"]


# --- pure helpers (unit-tested in scripts/test_bench.py) --------------------

def load_tasks() -> list[dict]:
    return json.loads(TASKS_FILE.read_text(encoding="utf-8"))


def load_starts() -> list[list[float]]:
    if not STARTS_FILE.is_file():
        raise SystemExit(f"missing {STARTS_FILE}; generate start points first")
    return json.loads(STARTS_FILE.read_text(encoding="utf-8"))["starts"]


def pick_start(starts: list, task_id: str, rep: int, variant: str) -> list:
    """Deterministic rotation: every (task, rep, variant) gets its own start point."""
    key = f"{variant}:{task_id}:{rep}"
    return starts[sum(key.encode("utf-8")) % len(starts)]


def family_count(items: dict[str, int], tag: str) -> int:
    if tag not in ("#minecraft:logs", "#logs"):
        raise ValueError(f"unknown item tag {tag}")
    return sum(count for name, count in items.items() if name in LOG_FAMILY)


def evaluate_checks(specs: list[dict], ctx: dict) -> list[dict]:
    """Turns check specs plus observed world state into pass/fail rows.

    ctx keys: before (dict), after (dict), scores (dict objective->int),
    alive (bool). Only world data decides; the agent's wording never does.
    """
    rows = []
    for spec in specs:
        kind = spec["type"]
        if kind == "gained":
            item = spec["item"]
            got = ctx["after"].get(item, 0) - ctx["before"].get(item, 0)
            need = spec.get("min", 1)
            rows.append({"name": f"gained {item}", "ok": got >= need, "detail": f"{got:+d}"})
        elif kind == "gained_tag":
            tag = spec["tag"]
            got = family_count(ctx["after"], tag) - family_count(ctx["before"], tag)
            need = spec.get("min", 1)
            rows.append({"name": f"gained_tag {tag}", "ok": got >= need, "detail": f"{got:+d}"})
        elif kind == "score":
            objective = spec["objective"]
            value = ctx["scores"].get(objective, 0)
            need = spec.get("min", 1)
            rows.append({"name": f"score {objective}", "ok": value >= need, "detail": f"{value}"})
        elif kind == "alive":
            rows.append({"name": "alive", "ok": bool(ctx.get("alive")), "detail": ""})
        else:
            rows.append({"name": f"unknown check {kind}", "ok": False, "detail": "unsupported"})
    return rows


def classify_infra(final: str, alive: bool) -> str | None:
    """Infrastructure trouble is not a benchmark result (same rule as lab.py)."""
    text = (final or "").lower()
    if "no api key" in text:
        return "no api key"
    if "model request timed out" in text:
        return "model request timed out"
    # Network blips to the API are infrastructure too: measured 2026-12-08,
    # B1 rep 1 died with "model call failed: Connection reset" after 8 calls.
    # Classified as FAIL it would look like an agent weakness.
    if "connection reset" in text or "connection error" in text:
        return "model connection reset"
    # Provider overload is not an agent result either: measured 2026-12-08,
    # B1 rep 3 ended in "LLM HTTP 503 … Service is too busy" after 40 calls.
    if "http 503" in text or "http 429" in text or "service is too busy" in text:
        return "model overloaded (http 503)"
    if not alive:
        return "bot offline"
    return None


def wilson(successes: int, n: int, z: float = 1.96) -> tuple[float, float, float]:
    """Point estimate and 95 % Wilson interval for a share."""
    if n == 0:
        return 0.0, 0.0, 0.0
    p = successes / n
    denominator = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denominator
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return p, max(0.0, centre - half), min(1.0, centre + half)


def quantile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    if len(ordered) == 1:
        return ordered[0]
    position_ = fraction * (len(ordered) - 1)
    low = math.floor(position_)
    high = math.ceil(position_)
    if low == high:
        return ordered[int(position_)]
    return ordered[low] + (ordered[high] - ordered[low]) * (position_ - low)


def median_iqr(values: list[float]) -> tuple[float, float]:
    if not values:
        return 0.0, 0.0
    return statistics.median(values), quantile(values, 0.75) - quantile(values, 0.25)


def fmt_usd(value: float) -> str:
    return f"~{value:.4f}" if value and value < 0.0001 else f"{value:.4f}"


# --- live run ---------------------------------------------------------------

def read_usage() -> dict | None:
    raw = cmd("aibrain usage")
    start = raw.find("{")
    end = raw.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        return json.loads(raw[start:end + 1])
    except json.JSONDecodeError:
        return None


def read_skill_json(text: str) -> dict | None:
    """The skill result rides in /aibrain status after the 'OK ' / 'FAIL ' prefix."""
    if not text:
        return None
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None


def wait_for_skill(timeout: int, previous_last: str) -> str:
    """Poll /aibrain status until the queued macro skill finished.

    The agent loop is idle during a skill run, so wait_for_agent would return at
    once; the signal is the Task line plus a changed 'Last' payload.
    """
    deadline = time.time() + timeout
    idle = 0
    while time.time() < deadline:
        time.sleep(3)
        offline = offline_detail()
        if offline is not None:
            print(f"  … bot offline ({offline})")
            return f"bot offline: {offline}"
        line = cmd("aibrain status")
        last = line.split("| Last ", 1)[1] if "| Last " in line else line
        if "| Task idle" in line and last != previous_last:
            idle += 1
            if idle >= 2:
                return last
        else:
            idle = 0
        print("  …", line.strip()[:110])
    return cmd("aibrain status")


def skill_consistency(task: dict, ctx: dict, skill: dict) -> dict:
    """AC7: the skill's own 'gained' must equal the NBT difference, and ok:true
    must not be reported for a shortfall."""
    spec = next((row for row in task["checks"] if row["type"] in ("gained", "gained_tag")), None)
    if spec is None:
        return {"name": "skill gained == nbt delta", "ok": True, "detail": "no item check"}
    if spec["type"] == "gained":
        observed = ctx["after"].get(spec["item"], 0) - ctx["before"].get(spec["item"], 0)
    else:
        observed = (family_count(ctx["after"], spec["tag"])
                    - family_count(ctx["before"], spec["tag"]))
    reported = skill.get("gained")
    need = spec.get("min", 1)
    honest = skill.get("ok") is not True or observed >= need
    return {"name": "skill gained == nbt delta",
            "ok": reported == observed and honest,
            "detail": f"reported {reported}, nbt {observed:+d}, stopped {skill.get('stopped')}"}


def read_scores(objectives: list[str]) -> dict[str, int]:
    scores: dict[str, int] = {}
    for objective in objectives:
        raw = cmd(f"scoreboard players get {BOT} {objective}")
        digits = [part for part in raw.replace("\n", " ").split() if part.lstrip("-").isdigit()]
        scores[objective] = int(digits[0]) if digits else 0
    return scores


def run_one(task: dict, rep: int, variant: str, lang: str, start: list[float],
            world_template: str | None, stop_after: float | None = None) -> dict:
    prompts = task["prompts"][lang]
    prompt = prompts[rep % len(prompts)]
    record = {
        "id": f"bench-{task['id']}", "kind": "bench", "variant": variant, "rep": rep,
        "lang": lang, "prompt": prompt, "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "passed": False, "checks": [], "usage": None, "duration_s": 0.0,
        "start": start, "world_template": world_template, "infra": None,
        "control": stop_after is not None,
    }
    print(f"\n=== {task['id']} rep {rep} ({lang}) start {start} ===")
    print("  prompt:", prompt)
    if not ensure_server():
        record["infra"] = "server unreachable"
        append_run(record)
        return record

    reset_inventory(task.get("start_inventory") or {})
    print(" ", cmd("aibrain spawn").strip()[:90])
    time.sleep(2)
    cmd(f"tp {BOT} {start[0]} {start[1]} {start[2]}")
    time.sleep(1)
    for setup in task.get("setup", []):
        cmd(setup.replace("{bot}", BOT))
    time.sleep(1)

    before = inventory()
    cmd(f"aibrain usage tag {task['id']} {rep} {variant}")
    started = time.time()
    # AC2: the zombie has to show up while the task runs, not before it is
    # even queued (otherwise the reflex is over before the skill starts and
    # "interrupts: 0" proves nothing). delayed_setup runs in its own thread.
    delayed = task.get("delayed_setup") or []
    if delayed:
        def _delayed_steps():
            for step in delayed:
                time.sleep(float(step.get("after_s", 0)))
                for command in step.get("commands", []):
                    cmd(command.replace("{bot}", BOT))
        threading.Thread(target=_delayed_steps, daemon=True).start()
    skill_call = task.get("skill_call") if variant.lower() == "skill" else None
    skill_result = None
    if skill_call:
        payload = json.dumps(skill_call.get("args") or {}, separators=(",", ":"))
        print(" ", cmd(f"aibrain tool {skill_call['tool']} {payload}").strip()[:130])
        if stop_after is not None:
            time.sleep(stop_after)
            cmd("aibrain stop")
        previous = cmd("aibrain status")
        previous_last = previous.split("| Last ", 1)[1] if "| Last " in previous else previous
        final = wait_for_skill(task.get("timeout_s", 600), previous_last)
        skill_result = read_skill_json(final)
    else:
        print(" ", cmd(f"aibrain task {prompt}").strip()[:110])
        if stop_after is not None:
            # AC5 negative control: cut the run short; the checks must still fail
            # even if the agent claims success.
            time.sleep(stop_after)
            cmd("aibrain stop")
        final = wait_for_agent(task.get("timeout_s", 600))
    record["duration_s"] = round(time.time() - started, 1)

    after = inventory()
    alive, alive_detail = bot_status()
    objectives = [spec["objective"] for spec in task["checks"] if spec["type"] == "score"]
    ctx = {"before": before, "after": after, "scores": read_scores(objectives), "alive": alive}
    record["checks"] = evaluate_checks(task["checks"], ctx)
    record["usage"] = read_usage()
    record["model"] = (record["usage"] or {}).get("model")
    if skill_result is not None:
        record["skill"] = skill_result
        record["checks"].append(skill_consistency(task, ctx, skill_result))

    infra = classify_infra(final, alive)
    if infra:
        record["infra"] = infra
    record["passed"] = infra is None and all(row["ok"] for row in record["checks"])
    if infra and not alive:
        record["checks"].append({"name": "bot", "ok": False, "detail": alive_detail[:120]})

    append_run(record)
    print(f"  -> {'PASS' if record['passed'] else 'FAIL'}"
          + (f" (INFRA: {record['infra']})" if record["infra"] else ""))
    for row in record["checks"]:
        print(f"     [{'PASS' if row['ok'] else 'FAIL'}] {row['name']} {row['detail']}")
    if record["usage"]:
        llm = record["usage"].get("llm", {})
        print(f"     usage: calls={llm.get('calls')} prompt={llm.get('prompt')} "
              f"completion={llm.get('completion')} usd={llm.get('usd')}")
    else:
        print("     usage: missing (no usage.jsonl line for this task)")
    return record


# --- report -----------------------------------------------------------------

def report(variant: str | None) -> str:
    tasks = load_tasks()
    runs = [run for run in load_runs()
            if run.get("kind") == "bench" and not run.get("control")
            and (variant is None or run.get("variant") == variant)]
    lines = [
        "| Aufgabe | n | Erfolg (95 %-Wilson) | Median Calls | Median Tokens | Median USD | Median Dauer |",
        "|---|---|---|---|---|---|---|",
    ]
    for task in tasks:
        matching = [run for run in runs if run.get("id") == f"bench-{task['id']}"]
        valid = [run for run in matching if not run.get("infra")]
        infra = len(matching) - len(valid)
        if not valid:
            lines.append(f"| {task['id']} | 0 | \u2014 | \u2014 | \u2014 | \u2014 | \u2014 |")
            continue
        passed = sum(1 for run in valid if run.get("passed"))
        share, low, high = wilson(passed, len(valid))
        calls = [run["usage"]["llm"]["calls"] for run in valid if run.get("usage")]
        tokens = [(run["usage"]["llm"]["prompt"] + run["usage"]["llm"]["completion"])
                  for run in valid if run.get("usage")]
        usd = [run["usage"]["llm"]["usd"] for run in valid if run.get("usage")]
        durations = [run.get("duration_s", 0.0) for run in valid]
        calls_median, _ = median_iqr(calls)
        tokens_median, _ = median_iqr(tokens)
        usd_median, _ = median_iqr(usd)
        duration_median, _ = median_iqr(durations)
        suffix = f" (+{infra} INFRA)" if infra else ""
        lines.append(
            f"| {task['id']} | {len(valid)}{suffix} | {passed}/{len(valid)} "
            f"({share * 100:.0f} % [{low * 100:.0f}\u2013{high * 100:.0f}]) | "
            f"{calls_median:.0f} | {tokens_median:.0f} | {fmt_usd(usd_median)} | "
            f"{duration_median:.0f} s |")
    return "\n".join(lines)


# --- main -------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", default="all",
                        help="task id(s) from bench_tasks.json, comma separated, or 'all'")
    parser.add_argument("--reps", type=int, default=5)
    parser.add_argument("--variant", default="A")
    parser.add_argument("--lang", default="mix", choices=["de", "en", "mix"])
    parser.add_argument("--reset", default="none", choices=["template", "none"],
                        help="'template' needs OPS-1; without it every run reuses the world")
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--stop-after", type=float, default=None,
                        help="negative control (AC5): stop the run after N seconds")
    parser.add_argument("--resume", action="store_true",
                        help="skip (task, rep, variant) tuples already recorded in state/runs.jsonl")
    args = parser.parse_args()

    if args.report:
        print(report(args.variant))
        return 0

    tasks = load_tasks()
    if args.task != "all":
        wanted = {part.strip() for part in args.task.split(",") if part.strip()}
        tasks = [task for task in tasks if task["id"] in wanted]
        if not tasks:
            print(f"unknown task {args.task}", file=sys.stderr)
            return 2
    if args.reset == "template":
        print("OPS-1 is not implemented yet; falling back to --reset none", file=sys.stderr)

    starts = load_starts()
    langs = ["de", "en"] if args.lang == "mix" else [args.lang]
    done = set()
    if args.resume:
        done = {(run.get("id", "").removeprefix("bench-"), run.get("rep"), run.get("variant"))
                for run in load_runs()
                if run.get("kind") == "bench" and not run.get("infra")
                and not run.get("control")}
    records = []
    try:
        with server_lock("bench"):
            for task in tasks:
                for rep in range(args.reps):
                    if (task["id"], rep, args.variant) in done:
                        print(f"skip {task['id']} rep {rep} (already recorded)")
                        continue
                    lang = langs[rep % len(langs)]
                    start = pick_start(starts, task["id"], rep, args.variant)
                    records.append(run_one(task, rep, args.variant, lang, start, None,
                                           args.stop_after))
    except Exception as error:  # noqa: BLE001
        print(f"bench aborted: {error}", file=sys.stderr)
        return 1

    valid = [record for record in records if not record.get("infra")]
    print(f"\n{len(records)} runs, {len(valid)} valid, "
          f"{sum(1 for record in valid if record['passed'])} passed")
    print(report(args.variant))
    return 0


if __name__ == "__main__":
    sys.exit(main())
