# TOOLS — 50-Tool-Pfad „Survival bis Drachen" (Review + Übernahme)

Stand 15.12.2026. Vorlage: `mc.txt` (LangChain-50-Tool-Liste).
Geprüft gegen `scripts/toolbox.py` (36 Tools, seit W1 mit Vertrag
`{ok,value,evidence,error,retryable}`), `scripts/*.py` (91 Einmal-Skripte) und `docs/CAPABILITIES.md`.

Legende: **ja** = Tool vorhanden und getestet · **teil** = vorhanden, Parameter/Verifikation fehlen ·
**fehlt** = nur Einmal-Skript oder nichts · **neu** = muss neu gebaut werden.

## Übernommen (unser Stack, nicht LangChain/Mineflayer)
Die mc.txt baut auf Python-LangChain + Node-Mineflayer-Bridge. Unser System ist ein
Fabric-Mod mit HTTP-API (127.0.0.1:18799) + Python-Toolbox + RCON-Beweis. Die **Ideen**
übernehmen wir, den Stack nicht:
1. **Phasen-Filter** statt 50 Tools im Prompt → haben wir schon (`ROLES`, `tools_for()`),
   erweitern auf Dimension + Quest-Phase.
2. **Quest-Checkpoint** (`update_quest_checkpoint`) → `state/quest.json` (deterministisch,
   eine Zeile pro Phase) + `docs/NEXT-TASK.md`; der Agent liest es nur.
3. **Vertrag + Evidence** (W1) bleibt Pflicht für jedes neue Tool.
4. **Kein blindes Graben/Stürzen**: `check_area_safety` ist Pflicht-Vorbedingung für
   `mine_block_safely`, `move_to`(digging) und `bridge_across_gap`.

## Mapping der 50 Tools
| # | Tool | Status | Notiz |
|---|---|---|---|
| 1 | get_bot_status → `state` | teil | health/food/dim/pos ja; air, saturation, XP, Tageszeit, Effekte fehlen (`/state` erweitern) |
| 2 | get_inventory_and_equipment → `inventory` | teil | nur Zählungen; Slots, Rüstung, Haltbarkeit fehlen |
| 3 | scan_blocks → `scan` | teil | nur ein Blocktyp; Liste, `only_exposed`, Distanz fehlen |
| 4 | scan_entities → `scan_entities` | teil | Entity-Typ-Filter, HP, Blickrichtung fehlen |
| 5 | inspect_block_at → `inspect_block` | ja | — |
| 6 | check_area_safety | **ja** | `check_area_safety(x,y,z,radius)` in toolbox; live: 965/70/-642 → „sicher" |
| 7 | find_biome_or_structure_direction | fehlt | `explore` + `village_walk.py`; braucht `/locate` |
| 8 | check_line_of_sight | neu | Strahl/Raycast gegen Blöcke |
| 9 | move_to → `move_to` | ja | RCON-Ankunftsbeweis seit W1 |
| 10 | explore_direction → `explore` | teil | `stop_on_targets` fehlt |
| 11 | bridge_across_gap | fehlt | Ansatz in `bridge_plan.py` |
| 12 | pillar_up_or_down | fehlt | `dig_tunnel` kann nur waagerecht |
| 13 | escape_liquid_or_fire | neu | **Korrektur:** im Nether verdampft Wasser → nur Goldapfel/Trank/Schwimmen |
| 14 | use_portal_and_wait | fehlt | Mod kann `enter_portal` (CAPABILITIES); Tool fehlt |
| 15 | return_to_waypoint | teil | `waypoint` + `move_to`; Rückweg Nether↔Overworld (1:8!) fehlt |
| 16 | mine_block_safely → `mine` | teil | Werkzeug-Tier/Haltbarkeit/Lava-Check fehlen |
| 17 | strip_mine_at_y | fehlt | `iron_tunnel.py` / `deep_ore_tunnel.py` als Vorlage |
| 18 | collect_nearby_drops → `collect_drops` | ja | — |
| 19 | obtain_flint | **ja** | `obtain_flint(max_cycles)` in toolbox (Job-Engine gravel + Inventarzählung); live 0→0 ehrlich „failed" als kein Kies da war |
| 20 | fill_bucket | neu | `/bucket/fill` existiert (pour_test); Tool + Quelle suchen fehlt |
| 21 | harvest_crops_or_food | teil | `make_farm`/`plant_wheat.py`; Ernten fehlt |
| 22 | shear_or_gather_beds | fehlt | `bed_hunt.py`; Bett braucht 3 Wolle + 3 Bretter |
| 23 | ensure_workstation | **ja** | `ensure_workstation(station)` findet/platziert/craftet Tisch+Ofen; live Tisch platziert 964/70/-642, `t_place` legt Items jetzt selbst in die Hotbar |
| 24 | craft_item → `craft` | ja | Inventar-Delta-Beweis seit W1 |
| 25 | smelt_and_collect → `smelt` | teil | Entnahme/Warten nicht verifiziert |
| 26 | equip_best_gear | teil | `equip` nur Hand; Rüstung/Schild/Schmuck fehlen |
| 27 | eat_food → `eat`/`consume` | **ja** | `t_eat` nutzt `/hotbar`+`/hold`+`/eat`; live „kein Essen im Inventar" (Stub ersetzt), Rollensatz `smelter` neu |
| 28 | manage_chest → `manage_chest`/`deposit` | teil | loot_all fehlt |
| 29 | drop_junk_items | teil | `inventory_move` drop; keep_list fehlt |
| 30 | place_block → `place` | ja | — |
| 31 | build_protective_shelter → `build_structure` | ja | Blueprint shelter/wall |
| 32 | set_spawn_point_with_bed | fehlt | Bett setzen + `/use`; Respawn-Beweis per RCON |
| 33 | use_block → `use_block` | ja | — |
| 34 | build_and_ignite_portal | fehlt | `pour_test.py`/`portal_frame.py` → Tool heben (F-176f/g) |
| 35 | barter_with_piglins | fehlt | Goldrüstung tragen + Gold werfen + Drops sammeln |
| 36 | fight_target_mob → `attack` | teil | Zielwahl, Schild, Essen unter 12 HP fehlen |
| 37 | hunt_food_animals | fehlt | `attack` + `collect_drops` + `smelt` kombinieren |
| 38 | farm_blaze_rods | fehlt | Spawner-Box, Schild, 7 Ruten |
| 39 | hunt_endermen_safely | fehlt | 2-Blöcke-Schutzdach, Blickkontakt |
| 40 | block_or_deflect_projectile | fehlt | Schild heben / Feuerball reflektieren |
| 41 | retreat_and_heal → `flee` | teil | Weg blocken + Essen fehlt |
| 42 | throw_and_track_ender_eye | fehlt | Flugwinkel messen (Achtung: MC-Yaw, 0°=Süd) |
| 43 | triangulate_stronghold | fehlt | Mathe reine Python-Funktion (testbar ohne Server!) |
| 44 | locate_and_activate_end_portal | fehlt | 12 Rahmen prüfen, Augen setzen, `end_portal` beweisen |
| 45 | destroy_end_crystals | fehlt | Bogen + Käfig (Eisengitter abbauen) |
| 46 | defeat_ender_dragon | fehlt | Strategie + Drachenatem ausweichen |
| 47 | save_waypoint → `waypoint` | ja | Dimension als Feld ergänzen |
| 48 | list_waypoints → `waypoint` | teil | eigener Aufruf fehlt |
| 49 | update_quest_checkpoint | neu | `state/quest.json` + Reviewer liest es |
| 50 | send_chat → `say` | ja | — |

**Bilanz:** ja 10 · teil 17 · fehlt 21 (davon 5 „neu" mit Mod-API-Lücke) = 50.
Es fehlen also ~23 Tools für einen vollständigen Durchlauf; für F-176 (Portal) sind es
konkret W2: `check_area_safety`, `obtain_flint`, `ensure_workstation` (Ofen),
`find_portal_site`, `build_and_ignite_portal`.

## Ergänzungen, die in mc.txt fehlen (kritisch für echte Läufe)
- **Nether-Koordinaten 1:8** — Portal in Overworld X/Z → Nether X/8, Z/8; sonst findet der
  Bot sein Rückportal nicht. Gehört in `return_to_waypoint` und `save_waypoint`.
- **Tod & Respawn (unser F-178):** Inventarverlust, `LastDeathLocation` lesen, zurücklaufen,
  Drops einsammeln. Neues Tool `recover_death_drops`.
- **Inventar voll:** `inventory_space()` + automatisches Ablegen in Kiste vor langen Ketten.
- **Schlafen/Nacht:** `sleep_in_bed` (nur wenn kein Monster in der Nähe, sonst Fehlercode).
- **Wasser-MLG / Sturzrettung** und **Kriechen/Sprint** sind Mod-seitig nicht testbar —
  als „nicht unterstützt" markieren statt bauen.
- **Zaubertränke/Braustand** und **Verzauberungstisch** sind optional (Phase 5+), aber
  Feuerresistenz gegen Lohen ist praktisch Pflicht → `brew_fire_resistance` als nice-to-have.
- **Fackeln/Licht** in Stollen und Basis (Spawn-Schutz) fehlt in beiden Listen.

## Tests (W3)
`make test-tools` → `scripts/test_toolbox_contract.py` + `scripts/test_toolbox_w2.py`.
Die W2-Tools haben je Erfolg- und Fehlerfall: `check_area_safety` (sicher / Lava / Fall / Mob),
`obtain_flint` (Treffer / keine Quelle), `ensure_workstation` (vorhanden / platziert / nicht craftbar),
`eat` (isst / kein Essen / ohne Wirkung), `t_place` (Hotbar-Retry). Offline mit Fake-Client, plus Live-Check.

## Reihenfolge
1. **W2 (jetzt):** `check_area_safety`, `obtain_flint`, `ensure_workstation`, `find_portal_site`,
   `build_and_ignite_portal` + `eat`-Stub fixen.
2. **W3:** je 1 Test (Erfolg + Fehlerfall), Muster wie `scripts/test_toolbox_contract.py`.
3. **W4:** `plans/f176_portal.json` (13 Schritte, a..g) geschrieben; `mcdo.py` um Aktionen `script` und `smelt` erweitert, `place`/`hold` legen Items jetzt selbst in die Hotbar; Tests `scripts/test_mcdo.py` (6/6) + `make test-mcdo`. `plans/f175_beet.json` offen.
4. **W5:** 23 fehlende Tools nach Phasen (Overworld → Nether → End), immer mit Vertrag + Evidence.

---

## Älterer Stand (14.12.2026): 25 generische Agenten-Tools
Prinzip war schon damals „generische Verben statt Sonderfälle" (`move_to("home"|"spieler"|"x,y,z")`,
`inventory_move(item, to="hotbar"|"chest"|"drop")`). Offen damals: `eat`, `smelt`, `brew`,
`trade`, `sleep`, `build` (Schematic). Nacht-Messung: `scripts/bench_tasks.py` → `docs/BENCH.md`,
Cron `aibrain-bench` alle 2 h, Bewertung am Weltzustand.
