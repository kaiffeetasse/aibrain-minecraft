"""Direct RCON proof that farm_plot works on 26.4 (no LLM).

Replicates the farm-wheat test setup, spawns the bot, gives hoe+seeds, then
calls the macro skill twice (two 1x3 strips either side of the water strip)
and reads the world back over RCON.
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from rcon import run  # noqa: E402

HOST = "127.0.0.1"
PORT = 25577
PW = "aibrain-test"
BOT = "AIBrain"


def cmd(c, timeout=15.0):
    try:
        return run(HOST, PORT, PW, c, timeout)
    except Exception as e:  # noqa: BLE001
        return f"RCON error: {e}"


def block(x, y, z, name):
    out = cmd(f"execute if block {x} {y} {z} {name} run time query gametime")
    return "game time" in out


def main():
    seq = [
        "difficulty peaceful",
        "aibrain spawn",
    ]
    for c in seq:
        print(f"> {c}\n  {cmd(c).strip()[:200]}")
    time.sleep(3)
    print("> status\n ", cmd("aibrain status").strip()[:200])

    # Fresh inventory: only the tools this scenario is about.
    print("> clear\n ", cmd(f"clear {BOT}").strip()[:120])
    for g in [f"give {BOT} minecraft:wooden_hoe 1",
              f"give {BOT} minecraft:wheat_seeds 16"]:
        print(f"> {g}\n  {cmd(g).strip()[:120]}")

    setup = [
        f"tp {BOT} 600.5 101 600.5",
        f"execute at {BOT} run fill ~-3 ~ ~-3 ~3 ~ ~3 minecraft:short_grass keep",
        f"execute at {BOT} run fill ~-16 ~-4 ~-16 ~16 ~6 ~16 minecraft:air replace minecraft:wheat",
        f"execute at {BOT} run fill ~2 ~-1 ~-1 ~2 ~-1 ~1 minecraft:water replace minecraft:grass_block",
        "gamerule random_tick_speed 120",
    ]
    for c in setup:
        print(f"> {c}\n  {cmd(c).strip()[:120]}")

    # Show the soil before tilling.
    for x, z in [(601, 599), (601, 600), (601, 601), (603, 599), (603, 600), (603, 601)]:
        print(f"  before {x},100,{z}: grass={block(x,100,z,'minecraft:grass_block')} dirt={block(x,100,z,'minecraft:dirt')}")

    tool = 'farm_plot {"x1":601,"z1":599,"x2":601,"z2":601,"crop":"wheat"}'
    print(f"> aibrain tool {tool}\n  {cmd('aibrain tool ' + tool).strip()[:400]}")
    time.sleep(3)
    print("> status\n ", cmd("aibrain status").strip()[:400])
    tool2 = 'farm_plot {"x1":603,"z1":599,"x2":603,"z2":601,"crop":"wheat"}'
    print(f"> aibrain tool {tool2}\n  {cmd('aibrain tool ' + tool2).strip()[:400]}")
    time.sleep(3)

    # Read the world back: farmland below, young wheat above.
    farm = crops = 0
    for x, z in [(601, 599), (601, 600), (601, 601), (603, 599), (603, 600), (603, 601)]:
        f = block(x, 100, z, "minecraft:farmland")
        w = cmd(f"execute if block {x} 101 {z} minecraft:wheat run time query gametime")
        planted = "game time" in w
        farm += f
        crops += planted
        print(f"  cell {x},100,{z}: farmland={f} wheat_above={planted}")
    print(f"\nRESULT farmland={farm}/6 crops={crops}/6")
    print("teardown gamerule:", cmd("gamerule random_tick_speed 3").strip()[:80])


if __name__ == "__main__":
    main()
