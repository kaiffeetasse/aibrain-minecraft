# Capability status

Evidence is read back over RCON (inventory NBT, entity queries, block state), not from the
agent's own summary. "Verified" means an independent check passed in a live server run.

| Capability | Tool | Status | Evidence |
|---|---|---|---|
| Walk / pathfind | `move_to` | verified | walked to portal, builds, across terrain |
| Mine by hand | `mine_nearest` | verified | 6 oak logs mined in a fresh survival world, 0 cheats |
| Mine with tool requirements | `mine_nearest` | verified | aborts with "needs a pickaxe" instead of spinning |
| Craft (2x2 and 3x3) | `craft` | verified | planks, sticks, crafting table, wooden sword from raw logs |
| Place blocks / build | `place_block`, `build_box` | verified | house built from a spoken description, 5/5 checks |
| Containers | `container` | verified | deposit + withdraw with filter, 4/4 |
| Melee combat | `attack` | verified | zombie + 3 skeletons killed, drops collected |
| Ranged combat | `shoot` | verified | blaze killed, 2 arrows fired, arrows consumed, entity gone |
| Portal travel | `enter_portal` | verified | dimension changed to `minecraft:the_nether`, position checked |
| Taming | `interact_entity` | verified | wolf `Owner` + `Sitting:1b` in NBT |
| Item acquisition chain | `ensure_item` | verified | inventory → block source → mob drop |
| Wiki/guide knowledge | `guide_search`, `guide_read` | verified | `/aibrain guide blaze rod` returns 5 categorized hits |
| Web research | `web_search`, `fetch_url`, `github_file` | verified | recipe + mod source lookups |
| Skill memory | `save_skill`, `recall_skills` | verified | JSON store under `config/aibrain/skills` |

## Known limitations (honest list)

1. **Inventory is not persisted across a server restart.** The virtual player is recreated by
   `aibrain spawn` and starts empty; death handling keeps items only within one session.
2. **Step budget.** A multi-stage survival task (gather → craft → hunt) needs more than the
   default 60 steps; `maxSteps` in `config/aibrain.json` is the knob (200 used for the
   survival test).
3. **Pathfinding** is a simple A* with stuck detection. Portals, lava edges and 1-block gaps
   need dedicated tasks (`enter_portal` builds its own arrival platform).
4. **No client rendering.** The bot has no skin/visuals in a normal client unless the client
   also installs the mod; it exists server-side only.
5. **Dependent on the mod.** A truly unmodified vanilla server cannot run a Java agent; the
   bot is a server-side Fabric mod. Gameplay itself uses no commands, no creative mode and no
   prepared arenas.

## Test harness vs. gameplay

`/give`, `/summon` and `/fill` appear only in unit-style tests (blaze, combat, building) to
create a scenario quickly. The survival acceptance test (`scripts/survival_test.py`) uses
nothing but `aibrain spawn`; every item the bot owns there was gathered and crafted by itself.
