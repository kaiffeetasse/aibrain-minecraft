# TOOLS-KATALOG — 25+ generische Agenten-Tools (14.12.2026)

Vorbild: Werkzeugkasten aus Voyager / Mindcraft / Mineflayer-MCP, aber **generisch
zusammengefasst** (`move_to` statt vier Lauf-Tools, `inventory_move` statt Hotbar+Deposit).

## Rollen statt 34 Tools im Prompt
Ab ~15–20 Tools sinkt die Treffsicherheit kleiner Modelle. `mc_agent` wählt die Rolle
aus der Aufgabe und gibt nur 8–12 Tools mit:

| Rolle | Tools | Auslöser |
|---|---|---|
| miner | 12 | hole, mine, sammle, Erz, Stein, Sand |
| builder | 11 | baue, Haus, Wand, Brücke |
| farmer | 8 | pflanz, ernt, Weizen, Brot, Kiste |
| guard | 8 | kämpf, verteidig, flieh |
| explorer | 10 | erkund, finde, lauf, folge |

## Katalog (Beispiel-Name → unser Tool)
| Beispiel | Unser Tool | Status |
|---|---|---|
| get_bot_status | `state` | ✅ |
| get_inventory | `inventory` | ✅ |
| scan_nearby_blocks | `scan` | ✅ |
| scan_nearby_entities | `scan_entities` | ✅ live (leer = Peaceful) |
| inspect_block_at | `inspect_block` | ✅ cobblestone @677,63,-491 |
| move_to | `move_to` | ✅ „home" 677,64,-488 |
| follow_entity | `follow` | ✅ (gleiche Entity-Abfrage) |
| explore_direction | `explore` | ✅ Hazard-Abbruch |
| look_at | `look_at` | ✅ |
| mine_block | `mine` | ✅ 64 Sand, 10 Stämme |
| collect_nearby_drops | `collect_drops` | ✅ |
| dig_tunnel | `dig_tunnel` | ✅ 4 Blöcke für Länge 2 |
| place_block | `place` | ✅ (Hotbar-Auto) |
| build_structure | `build_structure` | ✅ Wand 5/8 (shelter/wall/bridge) |
| use_block | `use` | ✅ Tür/Tisch/Kiste/Feld |
| craft_item | `craft` | ✅ Pickaxe, Brot, Tisch |
| smelt_item | `smelt` | ✅ Client-Engine, Test offen (kein Ofen) |
| equip_item | `equip` | ✅ Hand; Rüstung/Offhand offen |
| manage_chest | `manage_chest` | ✅ deposit, ❌ withdraw |
| consume_item | `consume` | ✅ `/eat` („kein Essen in der Hand") |
| attack_entity | `attack` | ✅ hostile |
| flee_from_danger | `flee` | ✅ Mobs + Lava/Wasser |
| send_chat | `say` | ✅ |
| read_recent_chat | `read_chat` | ✅ |
| save_or_recall_waypoint | `waypoint` | ✅ save/recall/list |

Zusätzlich: `mine_at`, `wait`, `stop`, `run_plan` (deterministische Pläne), `deposit` (Alt).

## Offene Lücken (ehrlich)
`manage_chest(withdraw)` (Container-Phasenmaschine fehlt), `equip` für Rüstung/Offhand,
`drop`, gezieltes `attack_entity(type)`, größere Blueprint-Bibliothek.

## Messung
`scripts/bench_tasks.py` (13 Aufgaben, 0 Tokens) → `docs/BENCH.md`; Cron `aibrain-bench` 2 h.
