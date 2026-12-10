# 26.4-Lab: Craft-Zählung und Monster-Gamerule (2026-12-09)

Zwei Lab-Fails auf dem 26.4-Server (`t264`) hatten Ursachen außerhalb des Ports.
Beide sind jetzt behoben; Belege sind RCON-/Log-Zeilen mit Zeitstempel.

## 1. `craft` zählte Craft-Operationen, nicht Ergebnis-Items

**Symptom** (`state/lab264_runner.log`, 05:34 und 05:47; Serverlog `latest.log`):

```
Tool craft {"count":4,"item":"minecraft:oak_planks"} -> {"ok":true,"crafted":3,
  "requested":4,"note":"ran out of ingredients after 3"}
Tool container {"action":"deposit","item":"minecraft:oak_log","count":1}
  -> {"ok":false,"error":"nothing matched or no space"}
```

Der Bot hatte 3 Oak-Logs. `craft planks 4` bedeutete intern **4 Craft-Operationen**;
jede verbraucht 1 Log und liefert 4 Planks. Ergebnis: 12 Planks, **0 Logs**. Damit war
der Ofen-Input weg, und der Agent pendelte 20+ Steps zwischen Plank-Deposit und
-Withdraw, bis das Step-Limit griff. Das war reiner Werkzeug-Effekt, kein MC-26.4-API-Problem.

**Fix** (`CraftingHelper`, `CoreTools`):

- Neuer agenten-seitiger Pfad `CraftingHelper.craftItems(bot, item, items)`:
  `craftsNeeded(items, per) = ceil(items / per)` mit `per` = Ergebnisgröße des Rezepts
  (Preview-Stack). „craft 4 planks“ = 1 Log; „craft 8 planks“ = 2 Logs.
- JSON meldet `crafted` = Ergebnis-Items, `requested` = gewünschte Items, `crafts` = Operationen.
- Interne Aufrufer (`ObtainItemTask`/`RecipePlanner`) bleiben bei `craft(..., crafts)`,
  weil der Planner die Operationszahl bereits berechnet.
- Unit-Test: `src/test/java/gg/kai/aibrain/bot/CraftCountTest.java` (4→1, 8→2, 5→2, per=0-Fallback).

**Beleg nach Fix** (07:11:31–07:11:58, `t264/logs/latest.log`):

```
craft planks 4 -> crafted 4, crafts 1
container deposit oak_log 1 -> moved 1
container deposit oak_planks 2 -> moved 2       (Fuel-Slot)
container withdraw charcoal 1 -> moved 1        (nach ~20 s Schmelze)
craft stick 1   -> crafted 4, crafts 1
craft torch 4   -> crafted 4, crafts 1
```

**Nebenbefund/Fix:** `container insert` ignorierte `Container.canPlaceItem` und hätte
Fuel auch in den Ofen-Input bzw. Items in den Result-Slot gelegt. Jetzt wird pro Slot
`canPlaceItem` geprüft (Chest/Barrel antworten weiterhin `true` für alles).

## 2. `spawn_monsters` stand auf `false`

`gamerule spawn_monsters` war auf `t264` **false** (RCON, 07:07). Damit konnten
`bow-from-spider` und `kill-zombie-drops` keine natürlichen Mobs finden; der Bow-Lauf
(05:54–06:01) suchte 64 Blöcke weit, grub sich in ein Loch bei 596,96,596 und lief ins
Step-Limit. Ursache: Die Reflex-Szenarien (`wood-under-attack`, `flee-low-hp`,
`eat-while-working`) setzen das Gamerule im Setup auf `false` und im Teardown zurück;
ein abgebrochener Lauf hinterlässt `false` in `level.dat` (überlebt Serverneustarts).

**Fix:**

- Welt: `gamerule spawn_monsters true` (RCON 07:09, `save-all flush`).
- `scripts/lab.py`: `kill-zombie-drops` und `bow-from-spider` setzen das Gamerule im
  Setup selbst auf `true` (selbstheilend statt weltzustandsabhängig).
- `bow-from-spider` startet jetzt deterministisch auf der Wiese `570.5 110 602.5`
  (gleiche Zelle wie `charcoal-torch`) statt in dem Loch, das das vorige Szenario hinterließ.

## 3. Step-Budget und Weltkopie (Kontext)

- `agent.maxSteps` auf `t264` von 40 auf **120** (`t264/config/aibrain.json`, Server-lokal,
  gitignored). Die grünen 26.3-Läufe brauchten 101–114 Steps (`farm-wheat` 114,
  `charcoal-torch` 101); 24/40 war ein Harness-Artefakt, keine Port-Anforderung.
  Kosten bei deepseek-flash: ~0,0002 USD/Step → < 0,03 USD je langem Lauf.
- `bread-from-wheat`-Fail um 04:55 war die alte, frische 26.4-Welt (Spawn 739/102/39):
  der TP nach 570,110,602 endete über Sand auf y=52, der Bot fiel. Seit der Kopie von
  `world-survival` (Spawn 600/101/600, DV 5136) läuft dasselbe Szenario auf festem Boden.
