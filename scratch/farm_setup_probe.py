"""Verify the farm-wheat deterministic setup + farm_plot => 6/6 (no LLM)."""
import sys
sys.path.insert(0, "scripts")
from rcon import run

def c(cmd, t=15.0):
    try:
        return run("127.0.0.1", 25577, "aibrain-test", cmd, t)
    except Exception as e:  # noqa: BLE001
        return f"RCON error: {e}"

BOT = "AIBrain"
setup = [
    "tp AIBrain 600.5 101 600.5",
    "fill 601 100 599 601 100 601 minecraft:grass_block",
    "fill 603 100 599 603 100 601 minecraft:grass_block",
    "fill 602 100 599 602 100 601 minecraft:water",
    "fill 601 101 599 603 102 601 minecraft:air",
    "fill 594 100 596 599 100 604 minecraft:grass_block",
    "fill 594 101 596 599 102 604 minecraft:air",
    "fill 594 101 596 599 101 604 minecraft:short_grass",
    "execute at AIBrain run fill ~-16 ~-4 ~-16 ~16 ~6 ~16 minecraft:air replace minecraft:wheat",
    "gamerule random_tick_speed 120",
]
print("== spawn/clear/give ==")
c("difficulty peaceful"); print(c("aibrain spawn").strip()[:120])
import time; time.sleep(3)
c(f"clear {BOT}")
c(f"give {BOT} minecraft:wooden_hoe 1")
c(f"give {BOT} minecraft:wheat_seeds 16")
print("== setup ==")
for s in setup:
    print(" ", s, "->", c(s).strip()[:70])

def isblk(x,y,z,n):
    return "game time" in c(f"execute if block {x} {y} {z} {n} run time query gametime")

print("\n== pre-check soil ==")
for x,z in [(601,599),(601,600),(601,601),(603,599),(603,600),(603,601)]:
    print(f"  {x},100,{z} grass={isblk(x,100,z,'minecraft:grass_block')} water_neighbor={'water at 602,100,'+str(z)}={isblk(602,100,z,'minecraft:water')}")

print("\n== farm_plot col1 ==")
print(" ", c('aibrain tool farm_plot {"x1":601,"z1":599,"x2":601,"z2":601,"crop":"wheat"}').strip()[:300])
time.sleep(2)
print("== farm_plot col2 ==")
print(" ", c('aibrain tool farm_plot {"x1":603,"z1":599,"x2":603,"z2":601,"crop":"wheat"}').strip()[:300])
time.sleep(2)

farm=crops=0
for x,z in [(601,599),(601,600),(601,601),(603,599),(603,600),(603,601)]:
    f=isblk(x,100,z,'minecraft:farmland'); w=isblk(x,101,z,'minecraft:wheat')
    farm+=f; crops+=w
    print(f"  cell {x},{z}: farmland={f} wheat={w}")
print(f"\nRESULT farmland={farm}/6 crops={crops}/6")
print("teardown:", c("gamerule random_tick_speed 3").strip()[:60])
