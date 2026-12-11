# Nacht-Log 2026-12-11

Ziel: morgens Haus, Weizenfarm, Nether-Portal. Reihenfolge siehe BAUKASTEN.md.

## 00:15 Start
- Weltspawn = Basis im Dschungel (672/70/-480), Difficulty peaceful, Zeit Tag.
- Werkzeugkette bewiesen: 4 Stämme → 8 Planks → Sticks → Tisch → **Holz-Pickaxe** (Inventar belegt).
- Fehler gefunden und behoben: Sicherheitsfilter killte Bäume (Stamm über Stamm);
  Crafting-Tisch-Check nutzte /block statt /scan; 2×2-Tisch fälschlich als 3×3 erkannt.
- **Ertrunken** im Dschungelwasser (00:24) → Wasser/Lava sind jetzt für den Pfad blockiert.
- Crash-Kurs als PO: Baritone bewertet Abgrund/Lava; unser /move hatte keinen Hazard-Check.
  Neu: Hazard-Stopp vor Abgrund/Wasser/Lava; Todo H1–H3 im Plan.

## Offen (Nacht-Cron arbeitet weiter)
- [x] Holz + Pickaxe neu bauen (Inventar nach Tod leer) — 01:04 erledigt, siehe unten
- [ ] Schacht + Stein
- [ ] Haus 7×7
- [ ] Farm 5×5
- [ ] Portal (Eisen/Feuerstein/Obsidian)

## 00:54 Lauf: Werkzeugkette repariert — Holz-Pickaxe steht
Beleg (echter Lauf 01:04, Inventar): `minecraft:wooden_pickaxe: 1`, `minecraft:jungle_planks: 9`;
Serverchat „Ich habe jetzt eine Holzspitzhacke." Ausgangslage war leer nach dem Ertrinken (00:24).
RCON 01:13: `execute if block 673 62 -488 minecraft:crafting_table` → „Test passed".

Drei echte Fehler gefunden, alle mit Beleg:
1. **Falsches Rezept, falsches Item.** `--craft wooden_pickaxe` produzierte eine **Holz-Hacke**:
   mit 2 Stämmen (8 Planks) reichten die Planks nicht (Bedarf 2 Sticks + 4 Tisch + 3 Pickaxe = 9),
   das Restmuster 2 Planks + 2 Sticks ist genau die Hacke. Fix: 3 Stämme, Plank-Budget bis 12,
   und `craft()` erkennt jetzt „gecraftet, aber anderes Item" statt Erfolg zu melden.
2. **Holzart-Falle.** Rezept hieß `oak_planks`, der Stamm war Dschungel → Inventar hatte
   `jungle_planks`, `count()` sah 0. Fix: Rezept für beliebige `*_planks` in der Mod,
   `planks_id()` wählt die Planks zur vorhandenen Holzart.
3. **Negativ-Koordinaten.** `int(-488.7)` = -488, der Block ist -489 → der Schacht prüfte die
   falsche Säule und grub 0 Blöcke. Fix: `block_pos()` mit `math.floor`.

Dazu neu: `/close` in der Mod (Tisch-Menü blieb offen, danach nimmt der Client keine
Grab-/Lauf-Eingaben mehr an) und `ensure_table()` benutzt einen Tisch in der Nähe statt
4 Planks zu verbrennen. Jar neu gebaut und deployt (Restart 01:06).

**Offen / ehrlich:** Stein fehlt. Der Bot steht in einer Wasserzelle (672/62/-489 = water);
dort einen Schacht zu graben flutet ihn (Ertrinkungsgefahr wie 00:24). Nächster Lauf:
erst an Land laufen (trockene Säule suchen), dann Schacht. `/close` ist gebaut, aber
sein Effekt auf ein offenes Tisch-Menü wurde noch nicht isoliert getestet.
