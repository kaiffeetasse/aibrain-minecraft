# HANDBUCH — Technik, Betrieb, Regeln (Stand 15.12.2026)

Zusammen mit `docs/ROADMAP.md` die gesamte Doku. Alte Doku geloescht (Historie: `git log -- docs/`).

## 1. Was das System ist

Ein Minecraft-Client (Fabric-Mod, MC 26.4, Spieler `SuperAnii`) auf `mc.kai.gg` (Server
`aibrain-mc` auf pils, Docker, peaceful) wird ueber eine lokale HTTP-API ferngesteuert.
Der Mod kann: laufen (A*), graben, platzieren, craften, schmelzen, Kisten, Kaempfen,
Essen, Inventar, Bloecke scannen, Entities, Job-Engine (mine/find/attack) mit Hazard-Check.
Die "Intelligenz" liegt in Python: `scripts/toolbox.py` (41 Tools), `scripts/mcdo.py`
(Plan-Runner), `scripts/bench_tasks.py` (Bench), Cron-Selbstverbesserer.

    cron (stuendlich) -> Bench (13 Aufgaben, 0 Tokens) -> 1 FAIL -> Test+Fix -> Commit
    Chat/Web -> mc_agent/chat_responder -> toolbox-Tools -> HTTP :18799 -> Mod im Client

## 2. Fakten & Zugaenge

| Sache | Wert |
|---|---|
| Repo | `/home/kai/workspace/minecraft-aibrain`, Branch `main`, Autor `kaiffeetasse <qyp@web.de>` |
| Client-API | `http://127.0.0.1:18799` (`/state /inventory /scan /block /goto /move /mine /place /use /craft /smelt /hotbar /hold /eat /job /job/status /deposit /entities /fight /chat /stop ...`) |
| Dev-Client | Port 18800 (Parallel-Agenten), Prod 18799 |
| Dienst | `aibrain-client.service` (systemd, system); Neustart nur ueber `scripts/safe_restart.sh --reason "..." --timeout 60` (wartet auf Idle) |
| Mod-Jar | `connector/mod/build/libs/aibrain-connector-0.1.0.jar` -> `connector/client/mods/` |
| Build | `./gradlew -p connector/mod build` (Java 25 unter `/home/kai/.local/jdk-25`) |
| RCON | `100.72.111.97:25575`, PW in `~/.secrets/aibrain-mc.env`; `python3 scripts/rcon.py "<cmd>"` |
| Secrets | `~/.secrets/aibrain-mc.env`, `~/.secrets/aibrain-web.env`, `~/.hermes/.env` (nie committen) |
| Lock | `scripts/cron_lock.py acquire --ttl 2700` / `status` / `release`; busy = exit 3 |
| Bench | `python3 scripts/bench_tasks.py` (voll, schreibt `docs/BENCH.md`+`bench.json`); `--only N` (Teillauf, aendert Score NICHT) |
| Tests | `python3 scripts/test_toolbox_w2.py` (6/6), `python3 scripts/test_mcdo.py` (6/6), `make test-tools` |
| CI (`.github/workflows/build.yml`) | 3 Jobs je Push: `build` (Server-Mod), `connector-mod` (Client-Mod), `python-tools` (= `scripts/check.sh --quick`: ruff + alle `scripts/test_*.py`) |
| Entscheidungsmodelle | `scripts/decision_gate.py` (OpenRouter `/api/v1/decisions`, `morph/reflex`, Fallback `liquid/d1.3-ultra`) |
| Web | `aibrain.kai.gg` (Deploy `bash scripts/deploy_web.sh`) |

### Cron-Jobs (Hermes, `hermes cron edit <id> --prompt ...`)

| ID | Name | Takt | Zweck |
|---|---|---|---|
| `361abe754d5c` | aibrain-bench | 60m | Selbstverbesserer: Bench -> 1 FAIL -> Test zuerst, dann Fix, Commit |
| `1ae55c6da1d5` | aibrain-welt-bau | 60m | baut offene Welt-Aufgabe (Prompt = `Naechster Schritt` aus ROADMAP), :free-Modell |
| `c7e74029ef87` | aibrain-plan-verify | 17:00 | prueft Behauptungen per RCON, schreibt `Naechster Schritt` in ROADMAP |
| `39ce7d747605` | aibrain-morgenbericht | 06:00 | Morgenbericht, pflegt ROADMAP-Offen-Liste |
| `67cde043508a` | aibrain-review | 120m | Betriebs-Review (Lock, Branch, Modell, stockende Laeufe) |
| `985e71246af6` | aibrain-client-waechter | 10m | restartet Client wenn nicht im Spiel |
| `79a75ab2e1e1` | aibrain-selbsttest | 08:00 | 1 Sand sammeln + melden |

## 3. Tools (`scripts/toolbox.py`, 41 Handler)

Vertrag jeder Antwort: `{"ok": bool, "value": ..., "evidence": "...", "error": "<code>", "retryable": bool}`.
`ok:true` ohne Beweis (Inventar/Weltzustand) gilt nicht. Vor Grab-Tools `check_area_safety`.

- `state` · `inventory` · `scan` · `inspect_block` · `scan_entities`
- `move_to` (Koordinaten/Spieler/"home") · `goto` · `move` · `walk_to_house` · `walk_to_player` · `explore` · `waypoint` (save/recall, `docs/waypoints.json`)
- `mine` · `mine_block_at` · `collect_drops` · `dig_tunnel` · `check_area_safety` · `find_coal` · `ensure_wood` · `obtain_flint`
- `place` · `build_structure` · `door` · `use_block`
- `craft` · `equip` · `hold` · `ensure_workstation` · `smelt` · `eat` · `consume`
- `manage_chest` · `deposit` · `inventory_move`
- `attack` · `flee` · `follow` · `stop` · `wait` · `say`
- `make_farm` · `run_plan`

Rollen (`ROLES`/`tools_for`): miner/builder/guard/farmer/explorer/smelter — kleine Modelle
bekommen nur die Tool-Teilmenge ihrer Rolle (sonst >15-20 Tools zu viel).

Wichtige interne Regeln (schon eingebaut):
- `t_craft`: „fehlt: planks" → craftet erst Bretter aus vorhandenem Stamm; „crafting_table_noetig" → `ensure_table_here()` craftet Tisch (Stamm→Bretter→Tisch→`t_place` mit Hotbar) und platziert ihn mit fester Unterlage; „kein Tisch verfuegbar" ist kein Fehler.
- `t_place`/`t_use` holen das Item selbst per `/hotbar` in die Hand; `t_place` wartet bei `pending`.
- `t_make_farm`: sucht Gras/Dirt mit **Luft** darueber (Ranken blockieren die Hacke), hackt, besorgt Samen per `t_get_seeds` (kurzes Gras abbauen).
- `approach()`: 12er-Etappen per `/goto`, bei Stillstand `/move`.

## 4. Plaene & Plan v2

- `scripts/recherche.py suche "<Begriff>" [Quelle]` / `lies "<Titel>" ["<Abschnitt>"] [Quelle]`: Minecraft-Wiki, Mod-Wikis, Stack Exchange, Modrinth. Chat- und Web-Agent nutzen es als `wiki_search`/`wiki_read`. Reddit geht nur mit Konto (403).
- `scripts/skilltree.py`: rechnet die Balken aus `docs/skilltree/{skills,runs,tests}.json` und schreibt README-Block und Seiten. `--check` prueft nur. Nach jedem Lauf oder neuen Test ausfuehren.
- `scripts/mcdo.py run plans/<x>.json`: Aktionen `job/mine/place/craft/use/hold/goto/bucket/attack/chat/wait/script/smelt`, je Schritt `pre`, `verify`, `skip_if`, `retries`; Journal `/tmp/mcdo.jsonl`; Decision-Hook.
- Plan v2 (Zielformat, `docs/schemas/plan_v2.schema.json`): DAG (`after`), `vars`, `when`/`branch`, `loop`, `decide`, `detour`, `repair`, `timeout_s`. Ausfuehrung in mcdo.py steht noch aus (ROADMAP R-1).
- `plans/f176_portal.json` (13 Schritte, offline getestet, Dry stoppt ehrlich bei fehlender Steinpicke).

## 5. Bench (`scripts/bench_tasks.py`, 13 Aufgaben, 0 Tokens)

Zustand/Inventar · 3 Sand · 2 Holz · Bretter · Stoecke · Werkbank · 2 Fackeln · 2 Weizen
pflanzen · 2 Brot · Brot in Kiste · Zum Haus laufen · 3x2-Wand · 2 Stollen.
Letzter voller Lauf 15.12. 16:24: **9/13** (`docs/BENCH.md`). Rot: Fackeln (coal 0),
Weizen, Brot, Brot in Kiste, Hausweg.
Regel: jeder gefundene Fehler wird ZUERST ein Bench-Task, dann gefixt.

## 6. Welt-Koordinaten (Basis)

| Ort | Position |
|---|---|
| Basis/Haus | x 674..680, y 63..67, z -494..-488; Tuer `677/64/-488` (Tuer immer als LETZTER Schritt schliessen) |
| Beet | x 675..679, y 63, z -481..-477 (25 Zellen; Wasserzellen fuellen) |
| Ofen | `679/64/-492` |
| Portal-Schacht | `641/-54/-493`, `642/-54/-492`, `641/-53/-493`; Rahmenzelle `640/-54/-493` (1 Obsidian) |
| Kohle/Erz | y ~55-56 bei `750/-530`; Eisen `656/-59/-512`, `657/-60/-512`, `656/-59/-513` |
| Sumpf-Wasser (Test) | `748.9/62.2/-532.6` |
| Wegpunkte | `docs/waypoints.json` (`basis` = 677.5/64/-489.2) |

## 7. Harte Regeln (aus Fehlern gelernt)

- Keine Cheats: kein `/give`, `/setblock`, `/fill`, kein Kreativ. Admin-`tp` nur zum Befreien (Infrastruktur).
- `ok:true` ist kein Beweis — Weltzustand pruefen (`/block`, `/inventory`, RCON `execute if block ...` → „Test passed").
- Welt ist `peaceful`, aber Wasser/Lava/Abgrund bleiben toedlich: Hazard-Check vor jedem Gang; Lava unter einer Zelle ist immer Hindernis.
- Wasser: Ufer-Ziel (`nearestDry`) hat Vorrang; `/goto` und `/move` werden im Wasser verworfen; „angekommen" nur mit `onGround` und |dy| ≤ 0,5. (Fix 15.12. gegen Sumpf-Oszillation.)
- Ranken sind begehbar (Terrain), blockieren aber das Ackern (Luft darueber verlangen).
- `/locate` ist unzuverlaessig (findet nur plains) -> Rasterscan statt locate.
- A*: kurze Etappen (5 Bloecke) laufen zuverlaessig; lange Spruenge -> „no path". Aus Wasserzellen findet A* keinen Pfad (deshalb Ufersteuerung geradeaus).
- `/job` filtert streng (Standplatz/Hoehe) — fuer einzelne Erze `mine_block_wait` + `dig_stairs` nutzen.
- Eisentools: LLM-Aufgaben rufen `make_iron_tools` (`scripts/iron_tools.py`) auf — deterministische Kette Steinspitzhacke -> Treppe/Stollen zum Erz -> Drop einsammeln -> Ofen -> 3 Barren schmelzen -> Eisenspitzhacke, am Inventar geprueft (15.12. live 1->2 Eisenspitzhacken in ~40 s).
- Ziel im Fels (z.B. Tunnel->Haus): `Pathfinder` akzeptiert nur Knoten mit Manhattan-Abstand <=2 zum Ziel und sucht keinen fernen Luft-Loch als Ersatzziel; sonst blieb der Bot nach 1 Schritt mit „stopped short“ stehen (15.12. live: 300 s Kreis, danach Abstieg/Aufstieg per Treppe in 68 s zum Haus).
- Tueren: `openDoorOnPath` oeffnet auf dem Weg; jedes Rausgehen oeffnet die Haustuer wieder -> am Ende schliessen.
- `/smelt` kann (noch) nur Eisen; Glas/Fenster fehlt.
- Craft: Server verwirft manchmal Cobble-Rezepte (F-132) — Grid/Cursor pruefen, `/close`.
- Client-Wahrheit != Server-Wahrheit bei Bewegung (Positionen per RCON gegenpruefen).
- Parallel-Agenten: nie fremde Dateien stagen; `git add <files>` gezielt; Lock nur fuer Cron/Agent-Laeufe (TTL 2700).
- Secrets nie in Dateien/Commits/Ausgaben; immer aus `~/.secrets/...` bzw. `~/.hermes/.env` laden.
- Antworten an Kai: deutsch, knapp; keine Doppel-Dashboards; Zahlen belegen.
- Cron-Regel: jeder neue Befund wird eine Zeile `- [ ] **F-NNN** (Prio, Datum) ... [x/y/z]` in ROADMAP (Abschnitt Offene Befunde) — Skripte parsen dieses Format (`task_review.py`, `aibrain_world_state.py`).
- Klippen/Fall ins Wasser: erst Ziel-Standplatz pruefen (RCON `execute if block <ziel> water`) — ein Wasserziel ohne Land-Ausstieg laesst den Planner 120k Knoten auf dem Plateau suchen (15.12. t264, F-186/F-187); Fallkante als eigenes Etappenziel mit trockenem Folgeziel ansteuern.

## 8. Web & Produkt (Kurz)

`web/` = Next.js-Konsole (`aibrain.kai.gg`): Instanzen, Agenten-Detail (Tabs, Karte,
Log, Inventar), Aufgaben. Deploy: `bash scripts/deploy_web.sh`. Legal/Preise-Texte
liegen in `web/src/lib/legal.ts` / `tiers.ts` / `billing.ts`; Produkt ist geparkt
(PO: erst Funktionen). LLM-Kosten: guenstigste Stufe, :free-Modelle wo moeglich,
Decision-Modelle fuer Mini-Urteile.
