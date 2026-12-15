# NEXT-TASK — Stand 15.12.2026 09:47 (Autopilot-Reviewer, RCON `100.72.111.97:25575`, `/state`)

Quelle aller Zahlen: RCON `execute if block …`, `data get entity SuperAnii Inventory`, `/state` (09:40–09:47).
Nichts hier ist als erledigt zu lesen, was nicht als „Test passed" belegt ist.

## 1) Nächste Aufgabe: Haustür schließen (F-174, P1) — zwei Befehle

Ist 09:46 (RCON): `execute if block 677 64 -488 minecraft:jungle_door[open=true]` → *Test passed*,
`…[open=false]` → *Test failed* ⇒ **Tür ist wieder offen** (09:30 war sie zu; der 09:32-Lauf ist
durchgelaufen und hat sie geöffnet). Bot steht `678.18/64/-488.3` (Haus, `onGround:true`, `path:0`).

1. `curl -s "http://127.0.0.1:18799/use?x=677&y=64&z=-488"` (Bot steht im Haus in Reichweite; sonst vorher
   `curl -s "http://127.0.0.1:18799/goto?x=677&y=64&z=-491"`, warten bis `/state` `path=0` zeigt).
2. Beweis: RCON `execute if block 677 64 -488 minecraft:jungle_door[open=false]` → *Test passed*.
**Regel:** Tür immer als **letzten** Schritt eines Laufs schließen — jeder Weg nach draußen öffnet sie wieder.

## 2) Danach: Beet F-175 (P1) — Teil-Erfolg 9/25, blockiert an Dirt + Seeds

Ist 09:46 (RCON, `python3 scripts/field_map.py --x 675 679 --z -481 -477 --y 63 63`): **9 `farmland`**
(675/-481, 678/-481, 679/-481, 679/-480, 675/-478, 678/-478, 679/-478, 675/-477, 676/-477), **16 `water`**
(Quelle `677/63/-479` = `water[level=0]` *passed*), 0 `crafting_table`; y64: **2 `wheat`** (675/-481, 676/-477),
0 `wheat_seeds` im Inventar.
Inventar (RCON 09:46): `sand 13`, `dirt 1`, `stick 2`, `wooden_hoe` (damage 21), `crafting_table 1`,
`moss_carpet 1`, `mangrove_roots 1` — **kein** Dirt-Vorrat, keine Seeds, kein Pickel (Ertrinkungstod F-178
04:19, Inventar weg; Morgenbericht liegt auf Branch `mc-26.4-fix`, Cherry-pick auf main konfliktet in `docs/OFFEN.md`).

Nächste Schritte (erst nach F-174; nur Mod-API):
1. Material erarbeiten: Dirt/Gras per `/job block=minecraft:dirt` bzw. `/mine` sammeln (16 Wasserzellen
   brauchen Dirt zum Füllen), Seeds per `/job block=minecraft:short_grass` (2 Seeds wurden so schon gewonnen + gepflanzt).
2. Quelle schließen: `dirt` auf `677/63/-479` platzieren, Beweis `execute if block 677 63 -479 minecraft:dirt`
   → *Test passed*, `… minecraft:water` → *Test failed*; ~30 s warten bis Fließzellen leer sind.
3. Wasserzellen mit `dirt` füllen, von Beet-Mitte aus mit der Hacke eggen (`python3 scripts/farm.py --x 675 679
   --z -481 -477 --y 63`) — **nicht** auf Farmland `/goto`en (trampelt 6/8 → 4/8 zurück), dann pflanzen
   (nur so viele Seeds wie vorhanden).
Erfolgsbeweis F-175: 25× `farmland` y63 + `wheat` auf 24 Zellen y64 (heute 2/25).

## 3) F-176 Portal (P1) — unverändert, erst nach Beet + Tür

RCON 09:46: `641/-54/-493` = `cobblestone` (*passed*), Rahmen **1/14 obsidian**, **0 `nether_portal`**;
Inventar 0 `iron_ingot`, 0 `bucket`, 0 `flint_and_steel` (F-178). Reihenfolge: Zelle `641/-54/-493` freimachen
(`pour_test.py --dry-run` → 6/6) → 4 Eisen (`656/-59/-512`-Cluster, Decken-Check F-165) → `/smelt` am Ofen
`679/64/-492` → `bucket` + `flint_and_steel` → 13 Güsse nach `pour_test.py` → anzünden.

## 4) Was ausdrücklich NICHT zu tun ist

- **Kein Portal-Guss/-Anzünden vor Tür + Beet**; kein Obsidian-Guss ohne `bucket` + `flint_and_steel`.
- **Kein Wasser-Depot im Aufstellraum, kein Guss von der Kante über Lava** (F-151/F-152/F-158); kein neues
  Wasser ins Beet (F-175), keine zweite Quelle.
- Kein `/give`, `/setblock`, `/fill`, kein Kreativmodus. `tp` nur als Infrastruktur (Rettung/Standzelle).
