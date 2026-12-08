# Capability status

Evidence is read back over RCON (inventory NBT, entity queries, block state), not from the
agent's own summary. "Verified" means an independent check passed in a live server run.

| Capability | Tool | Status | Evidence |
|---|---|---|---|
| Walk / pathfind | `move_to` | verified | walked to portal, builds, across terrain |
| Mine by hand | `mine_nearest` | verified | 6 oak logs mined in a fresh survival world, 0 cheats |
| Mine with tool requirements | `mine_nearest` | verified | aborts with "needs a pickaxe" instead of spinning |
| Craft (2x2 and 3x3) | `craft` | verified | planks, sticks, crafting table, wooden sword from raw logs |
| Place blocks / build | `place_block`, `build_box` | verified | `shelter-night` 3× PASS 2026-12-07: 21 blocks, `gaps=0`, `entered=true`, bot on the middle cell (`distance 0.000`); earlier: house from a spoken description, 5/5 checks |
| Precise arrival | `move_to`, `build_box` | verified | last waypoint consumed at ≤ 0.25 (`FINAL_ARRIVE`); `arrived:false` with `cell` instead of a claimed neighbour cell |
| Containers | `container` | verified | deposit + withdraw with filter, 4/4 |
| Melee combat | `attack` | verified | zombie + 3 skeletons killed, drops collected |
| Reflexe (unterbrechen → kämpfen → weiterarbeiten) | automatisch (TOK-3) | verified (FIGHT) 2026-12-08 | `wood-under-attack` 3/3: `interrupts 2/1/1`, `gained 8/6`, `floating 0`, Mob-Tag weg, HP 20, `llm_calls 0`; FLEE/EAT/ESCAPE gebaut, live offen |
| Ranged combat | `shoot` | verified | blaze killed, 2 arrows fired, arrows consumed, entity gone |
| Portal travel | `enter_portal` | verified | dimension changed to `minecraft:the_nether`, position checked |
| Taming | `interact_entity` | verified | wolf `Owner` + `Sitting:1b` in NBT |
| Item acquisition chain | `ensure_item` | verified | inventory → block source → mob drop |
| Wiki/guide knowledge | `guide_search`, `guide_read` | verified | `/aibrain guide blaze rod` returns 5 categorized hits |
| Web research | `web_search`, `fetch_url`, `github_file` | verified | recipe + mod source lookups |
| Skill memory | `save_skill`, `recall_skills` | verified | JSON store under `config/aibrain/skills` |
| Dig through obstacles (server bot) | `move_to`, `mine_nearest` | verified (pit climb: unit tests only) | survival run 5: `move_to` 0,67,0 → -4,67,-3 arrived with `dug:2`; climbing out of 2+ deep pits is covered by `NavigatorTest`, not yet seen live |
| Dig through obstacles (connector) | `/goto` | verified | 17/17 hill-tunnel cells air; closed forest ring at -10,72,37: oak_log at -11,72,37 air, 7/8 other ring cells intact, log in inventory |
| Remote body (connector) | `move_to`, `mine_block`, `place_block` with `body.mode=remote` | verified | headlessbot moved; mined block air + oak_log in its inventory; placed planks checked by `execute if block`, planks 4→3 |
| Auto-respawn | — | verified | server bot and connector bot respawn after death (`Auto-respawned` log, connector `/state` `respawned`) |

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
5. **Remote body is partial.** With `body.mode=remote` only movement, mining and placing go
   to the connector; inventory, crafting, attack and state tools still act on the local
   virtual player (KNOWN_ISSUES #22).
6. **Survival run not yet 6/6 in Docker.** Run 5 scored 4/6; see KNOWN_ISSUES #2.
7. **Dependent on the mod.** A truly unmodified vanilla server cannot run a Java agent; the
   bot is a server-side Fabric mod. Gameplay itself uses no commands, no creative mode and no
   prepared arenas.

## Test harness vs. gameplay

`/give`, `/summon` and `/fill` appear only in unit-style tests (blaze, combat, building) to
create a scenario quickly. The survival acceptance test (`scripts/survival_test.py`) uses
nothing but `aibrain spawn`; every item the bot owns there was gathered and crafted by itself.
