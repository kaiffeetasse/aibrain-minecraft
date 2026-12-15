# NEXT-TASK — Stand 15.12.2026 17:00 (Planer, RCON `100.72.111.97:25575`, `/state`, `/inventory`, `field_map.py`)

Quelle aller Zahlen: eigene RCON-Proben 17:00 (`execute if block …`), `data get entity SuperAnii Inventory`,
`field_map.py --x 675 679 --z -481 -477 --y 63 64`. Nichts hier ist „erledigt", was nicht „Test passed" liefert.

## Geprüft 17:00 (Abweichungen zu 15:35)

- **Tür `677/64/-488` war 17:00 OFFEN, ist seit 17:37 wieder ZU** — Cron-Lauf hat sie per `/use` geschlossen;
  RCON 17:37: `jungle_door[open=false]` 64/-488 und 65/-488 je *Test passed*, `[open=true]` *Test failed* (OFFEN F-174 Nachtrag 17:37).
  Vor dem nächsten Beet-Lauf erneut prüfen; offen stehen lassen ist verboten.
- F-175 Quelle: `677/63/-479` = `dirt` *passed*, `water` *failed* — Quelle bleibt zu.
- Beet y63: **8 `farmland`** (nicht 9; `678/-481` ist `grass_block`), **14 `water`**, 1 `dirt`, 1 `air` (`679/-477`).
  y64: **2 `wheat`** (`676/-477` `age=7`, `679/-480`) + `vine` auf `675/64/-481` und `679/64/-481`.
- F-176: `640/-54/-493` = `obsidian` *passed* (1/14), `641/-54/-493` = `cobblestone` *passed* (nicht frei),
  `640/-50/-492` `nether_portal` *failed* (0 Portalblöcke).
- Bench: letzter voller Lauf 15.12. 16:24 = **9/13** (`docs/BENCH.md`); rot: 2 Fackeln, 2 Weizen pflanzen, 2 Brot, Brot in Kiste.

## 1) Nächste Aufgabe: F-175 Beet — ZUERST Dirt beschaffen, dann Wasserzellen füllen, eggen, pflanzen

**Material-Engpass (Inventar 17:00): `dirt: 0`** (gebraucht: **15**), `wheat_seeds: 1`, `wheat: 3`, `coal: 0`,
`iron_ingot: 0`, `bucket: 0`, `flint_and_steel: 0`; vorhanden `wooden_hoe` (dmg 2), `wooden_pickaxe` (dmg 14),
`stick: 48`, `jungle_planks: 8`, `torch: 12`, `crafting_table: 7`, `mangrove_planks: 6`, `moss_carpet: 4`.
Moss-Carpet/Gras außerhalb des Beetes zählt nicht — Boden muss per `/mine` auf `grass_block`/`dirt` **außerhalb**
von `x675…679 / z−481…−477` abgebaut werden (Drops einsammeln), Ziel `dirt ≥ 15` im Inventar (RCON).

Schritte (nur Mod-API):
1. 15 `dirt` sammeln (Bot steht weit weg bei `662/63/-551`), Beweis: Inventar `dirt ≥ 15`.
2. 15 Zellen auf y63 mit `minecraft:dirt` füllen (`/place?x=<x>&y=63&z=<z>&item=minecraft:dirt`),
   Zellen: `676/-481`, `677/-481`, `675/-480`, `676/-480`, `677/-480`, `678/-480`, `675/-479`, `676/-479`,
   `678/-479`, `679/-479`, `676/-478`, `677/-478`, `677/-477`, `678/-477` (heute `water`) + `679/-477` (heute `air`).
3. Ranken auf `675/64/-481` und `679/64/-481` per `/mine` entfernen, dann von Beet-Mitte `677/63/-479` eggen
   (`wooden_hoe` per `/hotbar`), nicht auf Farmland `/goto`en (zertrampelt); `678/-481` mit eggen.
4. Ausgereiften Weizen `676/64/-477` (`age=7`) ernten (Drops einsammeln → 1 Weizen + 1–3 Samen), Samen mit
   vorhandenem `wheat_seeds: 1` auf so viele Farmland-Zellen wie Samen vorhanden pflanzen.

**Erfolgsbeweis:** 25× `execute if block <x> 63 <z> minecraft:farmland` → *Test passed* (alle 25 Zellen),
`execute if block <x> 64 <z> minecraft:wheat` für jede bepflanzte Zelle → *Test passed*; Tür am Ende schließen
(`/use 677/64/-488`) und `execute if block 677 64 -488 minecraft:jungle_door[open=false]` → *Test passed*.

## 2) Folgeaufgaben

- **F-176 Portal (erst nach Beet):** `641/-54/-493` per `/mine` freimachen (`cobblestone` *passed*), 4 Roheisen aus
  `656/-59/-512` / `657/-60/-512` / `656/-59/-513` (Decken-Check `y+2` wie F-165, `selected item = stone_pickaxe`),
  schmelzen am Ofen `679/64/-492`, `bucket` (3) + `flint_and_steel` (1) craften, dann 13 Güsse nach `pour_test.py`
  (Standkante West, Wasserdepot `643/-55/-492`), anzünden. Beweis: 10+ `obsidian` im Rahmen + `nether_portal` *passed*.
- **F-177 / Bench (9/13):** rot „2 Fackeln" (`coal: 0`), „2 Weizen pflanzen" (Samen 1, `678/-481` kein Farmland),
  „2 Brot" (Brot 0, Weizen 3 — Rezept braucht 3, aber Tisch/Status prüfen) und „Brot in Kiste" als Folge. Erst Beet
  liefern, dann `scripts/bench_tasks.py --only 8` reproduzieren; Craft-Task braucht `coal`/`wheat` real im Inventar.
- **Kern-Track F-186 (t264, RCON 25577, unabhängig):** Abstieg Arena→Taiga als eigene Kante (Schacht abwärts/graben)
  + Gegenprobe `gather_wood spruce_log`. Nicht mit dem Prod-Client mischen.

## 3) Was ausdrücklich NICHT zu tun ist

- **Kein Portal-Guss/-Anzünden vor Beet** (F-175 → F-176), kein Guss ohne `bucket` + `flint_and_steel`.
- Kein neues Wasser ins Beet, keine zweite Wasserquelle, kein Guss/Depot im Aufstellraum (F-151/F-152/F-158).
- Garten nicht betreten über `/goto` auf Farmland (zertrampelt zu `dirt`/`grass_block`, 678/-481 belegt).
- Kein `/give`, `/setblock`, `/fill`, kein Kreativmodus; `tp` nur als Rettung/Standzelle.
- Tür `677/64/-488` ist zuletzt zu schließen und per RCON `[open=false]` zu belegen; nicht offen stehen lassen.
