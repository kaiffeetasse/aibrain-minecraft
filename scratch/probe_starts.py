#!/usr/bin/env python3
"""One-off probe: find tree trunks near spawn and derive safe start points."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import mcenv  # noqa: E402
from rcon import run  # noqa: E402

_, PORT, PW = mcenv.rcon_settings()


def rcon(command: str) -> str:
    return run("127.0.0.1", PORT, PW, command, 8)


def is_log(x, y, z) -> bool:
    return bool(rcon(f"execute if block {x} {y} {z} #minecraft:logs run time query gametime"))


def solid(x, y, z) -> bool:
    # Anything but air/water counts as ground; the earlier #minecraft:dirt check
    # missed stone slopes and snow layers (measured 2026-12-08).
    if rcon(f"execute if block {x} {y} {z} minecraft:air run time query gametime"):
        return False
    if rcon(f"execute if block {x} {y} {z} minecraft:water run time query gametime"):
        return False
    return True


def air(x, y, z) -> bool:
    return bool(rcon(f"execute if block {x} {y} {z} minecraft:air run time query gametime"))


columns = []
for x in range(580, 650):
    for z in range(556, 626):
        levels = [y for y in range(100, 104) if is_log(x, y, z)]
        if levels:
            columns.append((x, min(levels), max(levels), z))

print(f"{len(columns)} log columns")
starts = []
for x, low, high, z in columns:
    # Feet cell next to the trunk base, on solid ground with air for the body.
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        sx, sz = x + dx, z + dz
        if air(sx, low, sz) and air(sx, low + 1, sz) and solid(sx, low - 1, sz):
            starts.append([sx + 0.5, low, sz + 0.5])
            break
    if len(starts) >= 16:
        break

# Keep points at least 4 blocks apart so two repetitions do not share a tree.
kept = []
for point in starts:
    if all(abs(point[0] - other[0]) + abs(point[2] - other[2]) >= 3 for other in kept):
        kept.append(point)

print(json.dumps(kept, indent=1))
out = Path(__file__).resolve().parent.parent / "config" / "bench" / "starts.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({"note": "Probed tree bases near spawn 600,101,600 on 2026-12-08; OPS-1 replaces this with a world template.",
                           "starts": kept}, indent=1) + "\n")
print("wrote", out, len(kept), "points")
