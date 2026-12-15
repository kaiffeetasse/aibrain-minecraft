# NEXT-TASK — Stand 15.12.2026 15:45 (Autopilot-Reviewer, RCON `100.72.111.97:25575`, `/state`)

Quelle aller Zahlen: RCON `execute if block …`, `data get entity SuperAnii Inventory`, `scripts/field_map.py` (15:42–15:44).
Nichts hier ist als erledigt zu lesen, was nicht als „Test passed" belegt ist.

## Erledigt seit 13:40 (belegt): F-174 Tür zu, F-175 Schritt 1 Wasserquelle zu

- RCON 15:42: `677 64 -488 minecraft:jungle_door[open=false]` → *Test passed*, `[open=true]` → *Test failed*.
- RCON 15:42: `677 63 -479 minecraft:dirt` → *Test passed*, `… water` → *Test failed* (Dirt-Quelle statt Wasser).
- Bot: `pos [678.19, 64.0, -478.6]`, `onGround:true`, `path:0`, `detail:"stopped"`, hp 20, food 20.

## Offen (Reihenfolge, aus docs/OFFEN.md): F-175 → F-176 → F-177; Kern-Track F-184/F-185

## 1) Nächste Aufgabe: Beet F-175 (P1) — 14 Wasserzellen füllen, eggen, pflanzen

Ist 15:43 (`python3 scripts/field_map.py --x 675 679 --z -481 -477 --y 63 64`):
y63: **9 `farmland`**, **14 `water`**, **1 `dirt`** (Quelle `677/63/-479`), **1 `air`** (`679/63/-477`) = 25 Zellen;
y64: **2 `wheat`** (675/-481, 676/-477), 0 Seeds.
Inventar 15:43: `dirt 10`, `sand 11`, `stick 38`, `torch 12`, `crafting_table 6`, `jungle_log 2`, `oak_log 1`,
`mangrove_log 1`, `jungle_planks 4`, `wheat 1`, `wooden_hoe` (damage 47), `wooden_pickaxe` (damage 14) — **keine `wheat_seeds`**.

Schritte (nur Mod-API, keine `/setblock`/`/fill`):
1. **Dirt reicht nicht für 14 Zellen (10 vorhanden):** erst 4+ Dirt nachholen (Boden außerhalb Haus/Beet abbauen, `/mine`),
   Ziel mindestens 14 `dirt` im Inventar.
2. 14 Wasserzellen + `679/63/-477` mit `dirt` füllen: `curl -s "http://127.0.0.1:18799/place?x=<x>&y=63&z=<z>&item=minecraft:dirt"`
   je Zelle; Beweis `execute if block <x> 63 <z> minecraft:dirt` → *Test passed*, `… water` → *Test failed*.
3. Eggen von Beet-Mitte (`677/63/-479`), nicht auf Farmland `/goto`en: `python3 scripts/farm.py --x 675 679 --z -481 -477 --y 63`.
4. Seeds per `/job block=minecraft:short_grass` erarbeiten, dann pflanzen (nur so viele Seeds wie vorhanden).
Erfolgsbeweis F-175: 25× `farmland` y63 + 24 `wheat` y64 (heute 9/25, 2).

## 2) F-176 Portal (P1) — unverändert, erst nach Beet

Rahmen **1/14 obsidian** (`640/-54/-493`), 0 `nether_portal`, Zelle `641/-54/-493` noch belegt; Inventar
0 `iron_ingot`, 0 `bucket`, 0 `flint_and_steel` (seit F-178 fehlt auch `flint`). Reihenfolge: Zelle freimachen
(`pour_test.py --dry-run`) → 4 Eisen (`656/-59/-512`-Cluster, Decken-Check F-165) → `/smelt` am Ofen `679/64/-492`
→ `bucket` + `flint_and_steel` → 13 Güsse nach `pour_test.py` → anzünden.

## 3) F-177 Bench: letzter voller Lauf 15.12. 14:08 = **9/13** (docs/BENCH.md)

Rot: 2 Fackeln (kein `coal`), 2 Brot, Brot in Kiste, zum Haus laufen (300 s, 26 Blöcke Abstand).

## 4) Was ausdrücklich NICHT zu tun ist

- **Kein Portal-Guss/-Anzünden vor Beet**; kein Obsidian-Guss ohne `bucket` + `flint_and_steel`.
- **Kein Wasser-Depot im Aufstellraum, kein Guss von der Kante über Lava** (F-151/F-152/F-158); kein neues
  Wasser ins Beet (F-175), keine zweite Quelle.
- **Tür (`677/64/-488`) immer als letzten Schritt eines Laufs schließen** — jeder Weg nach draußen öffnet sie wieder.
- Kein `/give`, `/setblock`, `/fill`, kein Kreativmodus. `tp` nur als Infrastruktur (Rettung/Standzelle).
