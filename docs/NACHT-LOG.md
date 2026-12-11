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

## 01:24 Lauf: Schacht-Versuch endet im Wasser — Guard nachgerüstet
**Echter Lauf, ehrlich:** `python3 scripts/toolchain.py --stone 10` (01:26). Die Säule
672/-490 war trocken (Gras 62, Dirt 61–60, Stein ab 59), der Schacht lief trotzdem voll und
der Bot **ertrank um 01:27:58** (Serverchat „SuperAnii drowned"). Journal zeigt vorher
„SuperAnii has made the advancement [Stone Age]" — Stein wurde also wirklich erreicht und
abgebaut; die Items (Pickaxe, Planks, Cobblestone) sind mit dem Tod am Schachtboden weg.

Ursache: `dig_shaft` prüfte nur den Block **unter** den Füßen. Eine Wasserader grenzte
**seitlich** an die Schachtwand → Wasser lief von der Seite in die 1-Block-Säule, in der der
Bot stand. Neu in `scripts/toolchain.py`:
- `is_wet()`/`dry_stand_near()` — vor dem Graben trockene Säule suchen (Boden fest, 2 Blöcke
  Luft, kein Wasser) und dorthin laufen;
- je Etage: Wasser/Lava **am Spieler** (Füße + Kopf) und in **allen 4 Nachbarn** des Blocks
  unter den Füßen = sofortiger Stopp statt Graben bis zum Ertrinken;
- Start-/End-y im Log statt nur der Anzahl (die alte Zeile „25 Blöcke tief, y=61.88" war
  irreführend: gezählt wurden Versuche, nicht erfolgreiche Abbrüche).

**Zusatzbefund (offen, echter Bug):** Nach dem Tod stand der Bot in einer 1-Block-Pfütze
(667/62/-489, mud darunter) und kam nicht heraus. `/move` und `/goto` antworteten mit
`"no path to BlockPos{x=668, y=70, z=-495}"` (altes Ziel bleibt im Mod hängen), `/stop`
half nicht. Rettung nur per Admin-`tp` (erlaubt: Infrastruktur, kein Material) auf
674/63/-490, RCON belegt `execute if block 674 62 -490 minecraft:grass_block` → „Test passed".
→ Für den nächsten Lauf: Pfadfinder/Goal-Reset im Mod prüfen, nicht nur das Skript.

**Status jetzt:** Inventar leer (Tod), Bot auf trockenem Gras 674/63/-490, Werkzeugkette
muss neu gebaut werden (`--pickaxe`, dann `--stone`). Kein Stein im Inventar — Ziel 1 ist
**nicht** erreicht.

**Handover 01:56:** Inventar `minecraft:oak_log: 1` (Werkzeugkette neu gestartet, Skript-Timeout
nach 170 s). Der `/job` (Holz) läuft im Mod weiter — Stand `/state`: pos 682/62/-500,
`path 0/6`. Bitte nicht neu starten, solange der Job läuft. Tempo ist das nächste Problem:
1 Stamm in ~3 Minuten (Laufen/Abbau), das ist für 3 Stämme + Tisch + Pickaxe zu langsam.
Nichts von Ziel 1 (Stein) ist belegt; keine Häkchen gesetzt.
