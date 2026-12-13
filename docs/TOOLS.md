# TOOLS — 25 generische Agenten-Tools (Stand 14.12.2026)

Prinzip: **generische Verben** statt Sonderfälle. `move_to("home" | "spieler" | "x,y,z")`
und `inventory_move(item, to="hotbar"|"chest"|"drop")` ersetzen viele Einzel-Tools.

| # | Tool | Minecraft-Aktivität | Status | Beleg |
|---|---|---|---|---|
| 1 | `state` | Orientierung | ✅ | Bench |
| 2 | `inventory` | Inventar prüfen | ✅ | Bench |
| 3 | `scan` | Blöcke finden | ✅ | Bench |
| 4 | `move_to` | Laufen (Ziel generisch) | ✅ | 677,64,-488 erreicht |
| 5 | `mine` | Rohstoffe abbauen | ✅ | 64 Sand, 10 Stämme |
| 6 | `mine_at` | gezielt ein Block | ✅ | Schacht |
| 7 | `place` | Bauen | ✅ | Haus, Dach, Beet |
| 8 | `use` | Tür/Tisch/Kiste/Feld/Bett | ✅ | Tür zu (RCON `open=false`) |
| 9 | `craft` | Handwerk (2×2/3×3) | ✅ | Pickaxe, Brot, Tisch |
| 10 | `inventory_move` | Hotbar/Kiste/Boden | ✅ | Weizen in Kiste |
| 11 | `equip` | Werkzeug in die Hand | ✅ | Pickaxe/Hacke |
| 12 | `attack` | Nahkampf | ✅ | Zombie-Test |
| 13 | `eat` | Essen/Heilung | ❌ offen | — |
| 14 | `smelt` | Ofen/Schmelzen | ❌ offen | — |
| 15 | `brew` | Tränke | ❌ offen | — |
| 16 | `trade` | Dorfbewohner | ❌ offen | — |
| 17 | `sleep` | Bett/Nacht | ❌ offen | — |
| 18 | `build` | Blockliste/Schematic | ❌ offen | Haus noch pro Block |
| 19 | `say` | Chat | ✅ | Antworten live |
| 20 | `read_chat` | Chat lesen | ✅ | Inbox |
| 21 | `wait` | Timing | ✅ | Bench |
| 22 | `stop` | Not-Aus | ✅ | Bench |
| 23 | `run_plan` | lange deterministische Kette | ✅ | mcdo |
| 24 | `look_at` | Ziel prüfen/Entfernung | ✅ | Bench |
| 25 | `deposit` (Alt-Tool) | Kiste | ✅ (via `inventory_move`) | — |

## Top-Aktivitäten, die die Auswahl bestimmt haben
Sammeln (Holz/Stein/Erz), Bauen, Craften, Laufen/Erkunden, Kämpfen, Essen,
Schlafen, Handeln, Schmelzen, Brauen, Lagern, Chatten. Die 12 offenen Tools
decken genau die Lücken, die der Nacht-Bench jede Runde neu ausweist.

## Nacht-Messung (10 Aufgaben, deterministisch, 0 Tokens)
`scripts/bench_tasks.py` → `docs/BENCH.md` + `docs/bench.json`, Cron `aibrain-bench`
alle 2 h. Gemessen wird am Weltzustand (Inventar/Position), nicht an Behauptungen.

Letzte Messung: siehe `docs/BENCH.md`.
