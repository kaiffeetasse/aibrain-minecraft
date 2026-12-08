# Backlog

Offene Punkte, die das Stundenlabor abarbeitet. Reihenfolge = Priorität.
Der Cronjob liest diese Datei und nimmt sich bei einem bestandenen Szenario den obersten Punkt.

## 1. ~~Bauen wird nicht versucht, obwohl das Material im Inventar liegt~~ — erledigt 2026-12-07 (BOT-1)

- **Beobachtung:** `shelter-night` 2026-12-06 03:24 · Startinventar `17 × birch_planks, 44 × cobblestone,
  2 × apple` — genug für eine Hütte. Trotzdem **0** `build_box`-Aufrufe in 200 Schritten; stattdessen ein
  senkrechter Schacht von y=130 bis y=66 (`mine[91, …]`) und 45 × `place_block` mit
  „no supporting face allowed placement at 96, 143, -32".
- **Ziel:** Wenn Aufgabe = bauen und Baumaterial im Inventar, muss der erste `build_box`-Aufruf vor Schritt 20
  kommen; Platzieren ins Leere (keine Stützfläche) darf nicht wiederholt werden.
- **Prüfung:** `scripts/lab.py` zählt `build_box`-Aufrufe je Lauf (wie `first_craft_step`).
- **Neu 04:44 (erster Lauf nach dem Pfad-Fix):** `build_box` kommt jetzt überhaupt (Schritt 66 von 184),
  aber mit `95..97 × 144..148 × -32..-30 hollow` — die Box überlappt das Ruinenportal, Ergebnis `placed 0,
  queue empty, 2 gaps`. Danach setzt der Agent die Wände manuell, baut sich dabei aus (`no path from 96,145,-28
  to 96,145,-31`) und beendet den Lauf bei z=-28 ohne Dach über dem Kopf: `roof=open at 96,147,-28 · walls 0/4`.
  Der Punkt bleibt offen; neu ist die Teilmessung „erster build_box-Schritt" (66, Ziel < 20).
- **Neu 06:15 (nach dem Schwerkraft-Fix):** Der Bot erreicht jetzt den Boden (y=130 im selbst gegrabenen
  Krater) und arbeitet dort, aber `build_box` wird weiter **nie** aufgerufen: er setzt die Wand per
  Einzel-`place_block` (`96..98,130..132,-30`) und zwei Dachzellen (`97,132,-30`, `99,132,-27/-28`).
  Danach meldet er „Built and verified … roof (y133) solid dirt" — die Prüfung traf natürlichen Fels
  (`already occupied by stone/dirt`), nicht die Hütte. Ergebnis: `roof=open at 97,132,-29 · walls 1/4`.
- **Ziel (verschärft):** (a) Bauen läuft über `build_box`, erster Aufruf vor Schritt 20; (b) Erfolg wird
  nur über `BuildBoxTask`-`gaps`/`scan_blocks` der **eigenen** Box-Zellen gemeldet, nie über
  „already occupied" an beliebigen Koordinaten; (c) `PlaceBlockTask` soll `already occupied` nur dann als
  `ok` melden, wenn der Block dort vom eigenen Bauauftrag stammt.
- **(c) erledigt 2026-12-06 07:35:** `PlaceBlockTask.finishOccupied()` — belegte Zelle liefert
  `{"ok":true,"changed":false,"placed":false,"occupied":true}` und die Logzeile
  `PlaceBlockTask no-op: already occupied by …, nothing placed`. End-zu-End belegt: gezielte Agent-Aufgabe
  auf `96 136 -32` (Crafting Table) → Agent meldet „Could not place … already occupied" mit genau diesem
  JSON, statt einen Bau zu behaupten.
- **Neu 07:24 (Lauf mit allen 200 Schritten):** erstmals `walls closed 4/4`, nur eine Dachzelle fehlte
  (`97,139,-36`). Kernbefund: Der Bot **mauert sich selbst in einer 1×1-Zelle ein** (Boden y136, Wände
  y137+y138 rundum); danach `no path from 97,137,-36 to 97,137,-37` für den direkt angrenzenden Block.
  Der Agent brach bei Schritt 98/200 ab mit „the pathfinder is completely stuck", obwohl die fehlende
  Dachzelle 2 Blöcke über seinen Füßen lag und von dort erreichbar war. Dazu 10 ×
  `place_block 96,137,-36` mit „no supporting face" (je 40 Versuche ≈ 20 s verbrannt) — Backlog 3.
- **Neu 07:52 (strengere Prüfung, gleiche Welt):** `roof=open at 100,132,-30 · above roof=buried ·
  walls closed 3/4 (W,E,S)` — der Bot gräbt wieder, diesmal reicht es nicht mehr.
- **Falsifiziert:** „die Bodenschicht der Hohlbox ist überflüssig" — übersprungen setzte der Bot 0 statt 14
  Blöcke, weil die Wände ohne Boden keine Ansetzfläche haben (Details in `docs/LEARNINGS.md`, Änderung
  zurückgenommen).
- **Teil (b) erledigt 07:50:** `check_shelter()` verlangt jetzt offene Luft über dem Dach
  (`above roof=open`) — ein Erdloch erfüllt die Prüfung nicht mehr (PASS 07:41 war genau das).
- **Neu 09:03 (Lauf 256 Schritte, 2 × `build_box`):** Nach dem zweiten `build_box`
  (`100..102 × 134..136 × -32..-30 hollow`, Bot stand **in** der Box) war der Bot eingeschlossen:
  ab 09:00 rund 60 × `move_to` auf Nachbarzellen mit `no path` (die Ziele waren seine eigenen
  Wände) und 20 × `place_block` mit `no supporting face` (Zielzellen ohne Nachbarfläche). Ergebnis
  `roof=closed at 101,133,-31 · above roof=buried · walls 3/4`, danach Step-Limit.
- **(neu) erledigt 09:07:** `BuildBoxTask.preflight()` — `build_box` prüft **vor** dem ersten
  Block zwei Dinge, die in diesem Szenario beide nachweislich zum Fehlschlag führen:
  (1) Zelle direkt über der Dachschicht muss Luft sein (sonst ist die „Hütte" ein Loch im Hang,
  Prüfung: `above roof=buried`); (2) der eigene Körper darf nicht in der Box stehen (sonst mauert
  sich der Bot ein und jedes `move_to` endet `no path`). Verstöße liefern `ok:false` mit
  Koordinate und Begründung, statt Blöcke zu setzen.
  - **Beleg (Ende-zu-Ende, 3 Aufgaben):** überdeckte Box `103..105 × 128..130 × -31..-29` →
    `{"ok":false,"error":"build_box refused before placing anything: the site is covered:
    103, 131, -31 above the roof would be minecraft:stone …"}`, 0 Blöcke; Box um den Bot
    `95..97 × 137..139 × -33..-31` → „you are standing inside the box (feet 96, 137, -32) …
    step outside the footprint first, e.g. move_to 99 137 -32"; Positivkontrolle mit offenem
    Himmel `99..101 × 137..139 × -32..-30` → `{"ok":true,"placed":15,"skipped":11,"gaps":0}`.
    Die Testhütte wurde danach zellenweise wieder abgeräumt (nur selbst gesetzte Erde).
- **Neu 09:22 (Wiederholungslauf mit Preflight):** Fehlermodus verschoben, aber weiter FAIL:
  alle **6** `build_box`-Aufrufe wurden abgelehnt (Boxen lagen im selbst gegrabenen Krater bzw.
  um den Bot), danach 247 Schritte aus 76 × `place_block`, 72 × `move_to`, 67 × `mine_block`.
  Endstand `roof=open at 107,132,-30 · above roof=open · walls 3/4` — der Bot ist nicht mehr
  überdeckt (der `buried`-Fehler ist weg), schließt das Dach aber nicht.
- **Neu 11:20 (Material-Preflight, PASS-Lauf 11:10):** `preflight` prüft jetzt zusätzlich den Vorrat
  (benötigte leere Schalenzellen vs. `InventoryTools.count`). Beleg: vor dem Fix **10 ×**
  `ran out of minecraft:dirt` im Log 10:30–10:42, danach **0** im Log 10:42–10:53. Der Bot sammelte
  erst 26 Bruchstein und `build_box` lief als Task (`placed 24`) statt mittendrin abzubrechen.
  **(a) erfüllt:** erster `build_box`-Aufruf im PASS-Lauf bei Schritt **11** von 202 (Ziel < 20).
- **Neu 11:20 (Lücken in der Bot-Spalte):** `MineBlockTask.findStandSpot(…, reject)` +
  `BuildBoxTask.standsInBox()` verhindern, dass der Bot im Baukörper steht oder dorthin läuft.
  Lauf 11:16: erster Aufruf `placed 21`, 6 Lücken an der x=100-Wand; derselbe Aufruf ein zweites Mal →
  `ok: queue empty, placed 6`, Endprüfung `roof=closed · above roof=open · walls 3/4` → PASS.
- **Nächster Angriff:** Die Ablehnung nennt keine Alternative und die verbleibenden 6 Lücken entstanden,
  weil `findStandSpot` für diese Zellen keinen Standplatz außerhalb der Box fand — der Task übersprang
  sie still (`skipped++`). `build_box` soll (a) beim Refusal eine konkrete, in ≤ 8 Blöcken erreichbare
  Säule mit offenem Himmel vorschlagen und (b) unerreichbare Zellen **benennen** (`unreachable: …`),
  damit der Agent sie gezielt per `place_block` nachsetzen kann, statt einen zweiten Vollaufruf zu
  brauchen. Messgröße: `skipped`-Zellen erscheinen namentlich im Ergebnis; Refusals werden seit 11:25
  als `build_box refused: …` geloggt (vorher `-> immediate` ohne Grund).
- **Neu 20:07 — (a) und (b) umgesetzt, belegt:**
  - **(a) Ausweich-Vorschlag:** `suggestBuildSite()` sucht im Ring 1..8 um die angefragte Box eine
    gleich große Box, deren Zellen über dem Dach alle Luft sind und deren Standplatz per
    `MineBlockTask.findStandSpot` + `Navigator.findPath` erreichbar ist. Beleg: Box
    `90..92 × 130..132 × -38..-36` → `the site is covered: 90, 133, -36 … minecraft:grass_block …
    try the same box at 88 130 -40 .. 90 132 -38 instead (open sky over the roof, stand spot
    88, 131, -40 reachable from here)`; die 9 Dach-Nachbarzellen dieser Ausweich-Box wurden per
    `execute if block … air` als Luft bestätigt (die eine belegte Zelle ist `leaf_litter`, also
    ersetzbar). Wenn nichts Erreichbares frei ist, sagt der Text das ausdrücklich.
  - **(b) Unerreichbare Zellen:** `BuildBoxTask` sammelt Zellen ohne Standplatz (`unreachable`) und
    Zellen, an denen `tryPlaceAt` scheitert (`unplaced`), nennt sie in `status`/Log **und** im
    Ergebnis-JSON (`"unreachable":"…","unplaced":"…"`). Ein `Navigator`-Fehlschlag bricht den Lauf
    nicht mehr komplett ab, sondern zählt als unerreichbar. Beleg: 1×1×1-Box auf einer Lufttasche
    (85,115,-45; Testaufbau per `/setblock`, danach wieder Stein) → Log
    `BuildBoxTask unreachable cell 85, 115, -45: no standable spot beside it` und
    `queue empty, placed 0 blocks · 1 gap(s) left: 85, 115, -45 · unreachable (no stand spot):
    85, 115, -45 — set these yourself with place_block from an adjacent cell`.
  - **Nebenfund (c) behoben:** `preflight` meldete „you are standing in a wall cell", sobald die Füße
    **eine** Koordinate mit einer Box-Ebene teilten, auch sechs Blöcke außerhalb der Box (gemessen:
    Box `90..92 × 130..132 × -38..-36`, Füße `96 131 -32`). `shellCell()` prüft nur die sechs Ebenen,
    nicht den Innenraum; jetzt geht der Check nur noch über `inside()`-Punkte. Vorher: Refusal mit
    falscher Begründung; nachher erreicht dieselbe Anfrage die echte Covered-Prüfung.
  - **Offen bleibt:** der Agent muss die benannten Zellen auch tatsächlich per `place_block` nachsetzen
    (bisher hat kein Szenariolauf diesen Zweig erreicht); Messgröße dafür ist ein `build_box`-Ergebnis
    mit `unreachable` ≠ leer, auf das im selben Lauf `place_block`-Aufrufe auf genau diese Zellen folgen.
- **Neu 21:20 — `shelter-night` wieder PASS, mit einem einzigen `build_box`-Aufruf:** Lauf 21:20:08
  (30 Schritte, `runs.jsonl`): laut Agentenbericht ein `build_box`-Aufruf auf 95,136,-33 .. 97,139,-31
  hollow mit Tür; unabhängig per RCON geprüft: `roof=closed at 96,139,-32 · above roof=open · walls 3/4 (W,E,N)`,
  `alive HP 20`. Damit ist der Dauerfehlschlag „Dach bleibt offen / Bot mauert sich ein" in diesem Lauf
  nicht reproduzierbar. Die Punkte (a)/(b) sind belegt, offen bleibt nur der Nachsetz-Zweig (siehe oben).

**Abschluss 2026-12-07 (BOT-1):** Der Shelter-Lauf ruft `build_box` als ersten Bauschritt
(5–7 Agenten-Schritte, 21 Blöcke, `gaps=0`, `entered=true`) und die Prüfliste `wood` zählt jetzt die
ganze Holz-Familie statt nur Eiche. Belege: `state/runs.jsonl` 23:42:23/23:42:47/23:43:22,
`scratch/verify_bot1.py`, `docs/stories/BOT-1-shelter-night-gruen.md`.

## 2. Planloses Wandern vor dem ersten Crafting

- **Beobachtung:** Zwischen Schritt 9 und 29 lief der Agent kreuz und quer (`planning to 97,134,-27`,
  `planning to 91,126,-26`), obwohl sechs Stämme im Inventar lagen.
- **Ziel:** Wenn das Inventar die Zutaten für den nächsten Schritt bereits enthält, darf kein
  `move_to` mehr als 8 Blöcke entfernt geplant werden; der Agent soll craften.
- **Prüfung:** `first_craft_step` im Lauf-Datensatz soll < 20 liegen (neu: `scripts/lab.py` misst die
  Tool-Aufrufe und den ersten `craft` im Logfenster des Laufs).
- **Stand 2026-12-06:** Systemprompt-Regel ergänzt (Inventar vor weitem `move_to` prüfen) und Messgröße
  gebaut. Lauf `wood-to-sword` 01:51 zeigt `first_craft_step: 35` → Ziel verfehlt. Der Lauf startete
  jedoch mit wiederhergestelltem Inventar in einer Obsidian-Luftasche, taugt also nicht als saubere
  Messung. Punkt bleibt offen, nächste Messung mit leerem Startinventar wiederholen.
- **Neu 03:24:** `shelter-night` zeigt dasselbe Muster härter — `first_craft_step: None` (kein einziger
  Craft-Aufruf), obwohl Planken und Bruchstein im Inventar lagen. Der Punkt ist damit nicht nur ein
  Crafting-, sondern ein „Inventar → Handlung"-Problem.

## 3. ~~`place_block` hämmert 40 Ticks gegen eine fehlende Stützfläche~~ — erledigt 2026-12-06 21:26

- **Beobachtung:** 45 × `PlaceBlockTask failed: no supporting face allowed placement at 96, 143, -32` im
  Lauf 03:24, jedes Mal die volle `attempts > 40`-Schleife.
- **Ursache:** `PlaceBlockTask.tick()` prüft nicht, ob überhaupt ein Nachbar mit Kollisionsfläche existiert;
  es wiederholt denselben hoffnungslosen Versuch 40-mal und nennt im Ergebnis keinen Grund.
- **Fix:** `hasSolidNeighbour()` prüft vor dem ersten Versuch alle sechs Nachbarn; sind alle Luft/nicht
  solide, endet der Task **im selben Tick** mit „no supporting face near … all six neighbours are air or
  non-solid … choose a cell directly next to a solid block". Zusätzlich bricht der Task nach
  **3 Versuchen ohne Weltänderung** ab und nennt die Nachbarn samt Block-IDs (`neighbourSignature()`),
  statt auf den 40-Versuche-Backstop zu warten.
- **Beleg (Ende-zu-Ende, neuer Build 21:21):** Zielzelle `96 142 -32` (alle 7 Zellen inkl. Nachbarn vorher
  per RCON als Luft bestätigt) → Log `21:24:10 Tool place_block … -> task` und **in derselben Sekunde**
  `PlaceBlockTask failed: no supporting face near 96, 142, -32: all six neighbours are air or non-solid …`;
  Agent gab das JSON wörtlich weiter, kein Blockverbrauch. Positivkontrolle `99 131 -34` (Luft, darunter
  fester Boden) → `{"ok":true,"changed":true,…}` und RCON `execute if block 99 131 -34 minecraft:dirt`
  bestätigt den Block; Testblock danach per `setblock … air` entfernt.

## 4. ~~`kill-zombie-drops` gräbt statt zu suchen~~ — erledigt 2026-12-06 18:56

- **Beobachtung (03:17):** 305 Tool-Schritte, 0 Drops, Bot bei y=60 in einem selbst gegrabenen Schacht;
  `mine_block` mit „no standable spot next to 91, 67, -30" mehrfach.
- **Ziel:** `find_entities` vor dem Graben; kein Graben ohne Zielbezug.
- **Stand 11:09:** Reihenfolge erfüllt, aber `difficulty=peaceful` (siehe Erledigt-Liste).
- **Stand 18:56 (PASS):** Der Agent fand Zombies, tötete **zwei** im Nahkampf (je 6 Treffer mit dem
  Holzschwert), leerte den vollen Rucksack mit `drop` (leaf_litter/dirt/stick) und sammelte
  `minecraft:rotten_flesh x2`. Belege: `runs.jsonl` 18:56:35 `passed:true`, `drops — minecraft:rotten_flesh x2`,
  Log `AttackTask ok: defeated 1 target(s)` zweimal. Der Punkt ist damit inhaltlich erreicht.

## 8. ~~`AttackTask` kommt nach dem ersten Treffer nicht mehr heran~~ — erledigt 2026-12-06 18:43

- **Beobachtung:** Lauf 15:55 · ein einziger Treffer, danach **124 s ohne eine einzige Logzeile** und kein
  `Task finished: attack…`; der Agent lief in sein Tool-Timeout. Am 18:33 dasselbe Bild erneut: fünf
  Treffer bis hp 1.5, dann 122 s Funkstille; der Skeleton stand bei `101.9 129 -31.6`, der Bot fünf Blöcke
  höher auf einer Kante — `stepToward` läuft nur horizontal und protokolliert nichts.
- **Ursache:** `AttackTask.tick()` hielt den einmal gefundenen Gegner fest und rief bei `distance > 3.0`
  nur `BotActions.stepToward(target.position())`: kein Pfad, kein Abstieg, keine Logzeile, keine Grenze.
  Ein Ziel, das eine Kante hinunterfällt oder wegläuft, blockierte den Task, bis der Agent sein Timeout
  (120 s) erreichte; der Task selbst hatte nur die 5-Minuten-Obergrenze.
- **Fix:** (a) Annäherung über `Navigator.findPath` auf die Gegnerzelle (neu geplant, wenn der Gegner die
  Zelle wechselt oder der Pfad 100 Ticks alt ist), (b) Ziel wird verworfen und neu gesucht, wenn es
  weiter als 24 Blöcke entfernt ist, (c) `no hit in 200 ticks` → `ok:false` mit Position und Distanz,
  (d) Feststeck-Erkennung (60 Ticks ohne 0,3 Blöcke Bewegung), (e) jede Zielaufnahme wird geloggt.
- **Beleg:** Lauf 18:45:53 `AttackTask target minecraft:skeleton at 96, 134, -47 (4.8 blocks away)`
  → 18:46:03 `AttackTask failed: no hit in 200 ticks; target at … (bot at 92, 132, -45)` — nach **10 s**
  statt nach 120 s Agent-Timeout, mit Grund und Koordinaten. Im PASS-Lauf 18:56 zwei Kills mit je
  6 Treffern (`AttackTask ok: defeated 1 target(s)` zweimal).

## 5. ~~`WalkTask` akzeptiert 2 Blöcke Fehlabstand als Ankunft~~ — erledigt 2026-12-06

- **Beobachtung:** `walk[3/3] -> OK {"arrived":true,"pos":[99,135,-28],"goal":[99,133,-28]}` — der Bot
  stand zwei Blöcke über dem Ziel und meldete Erfolg.
- **Ursache (tiefer als notiert):** `Navigator.findPath` rief `GridAStar.find(…, goalRadius = 1)`, also galt
  jede Zelle im 3×3×3-Würfel um das Ziel als erreicht. Bei einem Nachbarziel lieferte A* nur den Startknoten
  (`walk[1/1]`) und `WalkTask` meldete Ankunft, ohne einen Tick zu laufen. Zusätzlich rechnete
  `WalkTask.finish()` mit `blockPosition()` (gefloorte Zelle), sodass eine Diagonale von 1,73 Blöcken unter
  der 2,0-Grenze lag.
- **Fix:** `goalRadius = 0`; `finish()` misst die echte Position gegen die Blockmitte des Ziels
  (horizontal ≤ 1,0 **und** vertikal ≤ 1,0), sonst `arrived:false` mit „stopped … blocks away".
- **Beleg:** Lauf 04:44 · `MoveToTask: planned 2/3 waypoints` + `WalkTask arrived at 96,145,-31` nach echtem
  Lauf, Position 96,145,-32 → 96,145,-28; 32 Ankünfte, 0 `WalkTask failed`; Regression `wood-to-sword`
  04:50 PASS (Bot lief bis 86,132,-37 zum Holzfällen). Szenario `shelter-night` bleibt aus Planungsgründen
  offen (siehe Punkt 1).

## 6. Guides für Drittmods

- **Ziel:** `scripts/fetch_guides.py` um Kategorien für installierte Fremdmods erweitern
  (`list_mods` liefert die IDs), damit der Agent Mod-Mechaniken nachschlagen kann.

## 7. Labor-Läufe starten nicht reproduzierbar

- **Beobachtung:** Ein Lauf startete mit `Restored 8 inventory stacks`, ein anderer mit leerem Inventar,
  ohne dass der Datensatz das ausweist.
- **Stand 2026-12-06:** `runs.jsonl` schreibt jetzt `inventory_start` (vor dem Task erfasst). Offen bleibt
  das bewusste Zurücksetzen für Szenarien mit Werkzeugpflicht (Testaufbau im Lauf dokumentieren).
- **Stand 2026-12-07 15:35:** `farm-wheat` setzt jetzt `start_inventory {wooden_hoe: 1}`; die Samen
  müssen weiterhin durch Abbauen von `short_grass` verdient werden, also bleibt der „Samen holen“-Schritt
  im Test. Vorher erbte jeder Lauf den Rucksack des vorigen Tasks (1 Samen, 3 Schwerter, 35 Stöcke …).
- **Neu 20:09 — zwei Läufe gleichzeitig, doppelter Datensatz:** Nach einem manuell gestarteten Server
  (ohne `DEEPSEEK_API_KEY`) brach Lauf 1 mit „no API key" ab, lief aber weiter und wertete um 20:08:29
  die Prüfungen gegen den inzwischen von Lauf 2 gestarteten Server aus — `runs.jsonl` enthält deshalb
  zwei `shelter-night`-Einträge (20:08:28 `steps 14` und 20:08:29 `steps 0`), beide FAIL.
  - **Fix:** `state/lab.lock` (PID-Datei, `O_CREAT|O_EXCL`, stale-Erkennung über `/proc/<pid>`) —
    ein zweiter Lauf bricht mit Exit 3 und „another lab.py run is active" ab; belegt: während des Laufs
    20:09 `cat state/lab.lock` → PID, zweiter Aufruf `--id wood-to-sword` → genau diese Meldung, Exit 3.
  - **Fix 2:** Endet der Agent mit „no API key", schreibt `run_scenario()` **keinen** Datensatz mehr
    (Infrastruktur, kein Szenario-Ergebnis) — sonst entstehen FAILs, die nichts über den Bot aussagen.
  - **Offen:** `virtual player disappeared` (Tod) und andere Infrastrukturfälle sind weiterhin nicht
    markiert (siehe Backlog 10).
- **Neu 23:20 — doppelte Zeilen sind jetzt erkennbar, nicht nur vermeidbar (OPS-6 Schritt 1):** Jeder
  Datensatz trägt `run_id` (uuid4), `host` und `commit`; `load_runs()` sortiert nach `ts` und verwirft
  eine doppelte `run_id`, `state/runs.jsonl` und `docs/PROGRESS.md` werden per `merge=union` konfliktfrei
  gemergt. Belegt mit zwei echten Klonen (Merge Exit 0, beide Zeilen da, `PROGRESS.md` nach Regeneration
  byte-gleich). Der PID-Lock aus 20:09 bleibt plattformabhängig (`/proc`) — `flock`-Lock ist OPS-6
  Schritt 2.
- **Neu 23:50 — der Lock ist jetzt ein `flock`, kein PID-File mehr (OPS-6 Schritt 2):** `scripts/serverlock.py`
  sperrt `<server_dir>/aibrain-lab.lock` (`fcntl.flock`, Linux und macOS, Freigabe durch den Kernel auch nach
  `kill -9`). `lab.py`, `survival_test.py`, `live_test.py`, `tame_test.py`, `blaze_test.py` nehmen ihn; ein
  zweiter Lauf endet mit Exit 3 und `server busy: <purpose> (pid …)`. Belegt: survival_test hielt den Lock →
  `lab.py --id wood-to-sword` Exit 3; nach `kill -9` startete `lab.py` ohne manuelles Aufräumen (Datei blieb
  liegen). Offen bleibt nur der macOS-Lauf von `scripts/test_serverlock.py`.

## 8. `AttackTask` kommt nach dem ersten Treffer nicht mehr heran

- **Beobachtung:** Lauf 15:55 · ein einziger Treffer (15:52:37 `AttackTask hit minecraft:skeleton:
  scale=1.00 hp 20.0 -> 16.0`), danach **124 s ohne eine einzige Logzeile** und **kein**
  `Task finished: attack…`; der Agent lief in sein Tool-Timeout und arbeitete weiter. Der Skeleton starb
  nie → `drops✗`.
- **Ursache (Hypothese aus dem Code, noch nicht isoliert):** `AttackTask.tick()` läuft nach dem Treffer
  nur noch in den Zweig `distance > 3.0 → BotActions.stepToward(target.position())`. `stepToward` geht
  geradeaus und hat keinen Pfad; steht der Gegner hinter einer Kante oder wurde er weggeschlagen, läuft
  der Bot gegen die Wand, ohne zu loggen und ohne aufzugeben. Der `attackStrengthScale`-Zweig würde
  dagegen jede Sekunde „AttackTask waiting" loggen (fehlt).
- **Ziel:** Nach jedem Treffer (a) Ziel neu suchen statt festzuhalten, (b) Weg über `Navigator` planen,
  (c) nach ≤ 200 Ticks ohne Treffer mit `ok:false` und Grund abbrechen, damit der Agent neu entscheiden
  kann statt in ein Timeout zu laufen.
- **Prüfung:** Läufe mit `Tool attack` müssen ein `Task finished: attack[…]` enthalten; `hits` im
  Ergebnis-JSON > 1, wenn der Gegner > 4 HP hat.

## 9. Gespeicherte Monster laden nicht („Skipping Entity with id …")

- **Beobachtung:** Seit 13:55 protokolliert jeder Serverstart 71–87 Zeilen `Skipping Entity with id
  minecraft:zombie|skeleton|creeper|spider|enderman|witch|zombie_villager`; in den Logs vom 05.12. und
  06.12. bis 12:50 kommt die Zeile **nicht** vor. `find_entities` fand danach minutenlang nichts, obwohl
  der Server nach `time set night` + `difficulty normal` innerhalb von 60 s neue Zombies spawnt.
- **Wirkung:** Ein Mob-Szenario startet praktisch mit leerer Monster-Population; der Agent muss auf neue
  Spawns warten. Die gespeicherten Entities gehen beim Laden verloren (Vanilla `EntityType.create`
  verwirft sie, wenn der `id`-Codec nicht auflöst).
- **Ziel:** Ursache der nicht auflösbaren `id` in `world-survival/entities` klären (Formatwechsel in
  26.3?) und entweder die Region-Dateien migrieren oder die Welt neu aufsetzen, damit die alte
  Population wieder lädt.

## 10. ~~Prüfungen melden „kein Drop", wenn der Bot gar nicht mehr da ist~~ — erledigt 2026-12-06 22:34

- **Beobachtung:** Bei allen acht Todes-Läufen lautete das Prüfergebnis `drops: none of
  minecraft:rotten_flesh, minecraft:bone`, obwohl die eigentliche Ursache der Spielertod war.
- **Ursache:** `condition()` liefert `False`, wenn die Befehlskette leer zurückkommt — das passiert auch,
  wenn der Chunk um die Zielkoordinate nicht geladen ist, weil der Bot tot/entfernt ist. `check_any_item`
  liest dann ein leeres Inventar und meldet „nichts dabei" statt „Bot offline".
- **Fix:** `bot_status()` / `offline_detail()` lesen `aibrain status` (die Autorität, über die das Labor
  den Bot steuert). `check_items`, `check_any_item` und `check_alive` antworten bei fehlendem Bot
  `bot offline (<Grund>) — no inventory to judge`. `wait_for_agent()` bricht die Poll-Schleife nach
  höchstens einem 10-s-Intervall ab (vorher lief sie in den vollen Timeout, weil ein verschwundener Bot
  nie `AGENT idle` meldet). `run_scenario()` schreibt den Lauf mit `"infra": "bot offline: …"`;
  `scenario_status()` überspringt solche Sätze, `docs/PROGRESS.md` markiert sie `INFRA`, `lab.py` endet
  mit `RESULT: INFRA (not counted as a scenario run)`.
- **Beleg (vorher/nachher, gleiche simulierte Lage „Entity weg" + „Kein AIBrain aktiv"):**
  alter Stand (`git show HEAD:scripts/lab.py`) → `none of minecraft:rotten_flesh, minecraft:bone` bzw.
  `no HP in aibrain status`; neuer Stand → `bot offline (Kein AIBrain aktiv) — no inventory to judge`
  bzw. `bot offline (Kein AIBrain aktiv)`.
- **Beleg (Ende-zu-Ende):** `farm-wheat`-Lauf gestartet, Bot nach 14 s per `aibrain remove` entfernt →
  Log `… bot offline (Kein AIBrain aktiv)`, Prüfung `wheat — bot offline …`, Datensatz
  `{"id":"farm-wheat","infra":"bot offline: Kein AIBrain aktiv","passed":false}`, `scenario_status()`
  liefert für `farm-wheat` `None` (bleibt „noch nie gelaufen"), `next_scenario()` → `bow-from-spider`,
  PROGRESS-Zeile `farm-wheat · INFRA · bot offline: Kein AIBrain aktiv`.

## 13. ~~Startinventar macht Item-Prüfungen wertlos (falscher PASS 22:33)~~ — erledigt 2026-12-07 05:11

- **Beobachtung:** `wood-to-sword` 2026-12-06 22:33:15 wurde mit **PASS** gewertet, obwohl der Agent nach
  13 Schritten als „agent is looping: the same call (drop) repeated four times" abbrach und **keinen
  einzigen** Craft ausführte (`first_craft_step: null`). `inventory_start` enthielt bereits
  `3 × wooden_sword`, `376 × dark_oak_planks`, `568 × stick` — alle drei Prüfungen (`sticks`, `sword`,
  `wood`) waren beim Start schon erfüllt.
- **Ursache:** `check_items`/`check_any_item` prüfen absolute Bestände, nicht den Zuwachs. Solange das
  Inventar den Serverneustart überlebt (Punkt 7), kann jedes Produktions-Szenario ohne eine einzige
  Handlung „bestehen".
- **Ziel:** (a) `lab.py` kann je Szenario ein definiertes Startinventar setzen (Szenario-Schlüssel
  `start_inventory`, ohne `/give`: überschüssige Stacks per `drop` ablegen bzw. Inventar-Datei
  `config/aibrain/AIBrain-inventory.json` vor dem Spawn ersetzen — Testaufbau im Lauf dokumentieren);
  (b) Produktions-Prüfungen messen `Zuwachs = Ende − Start` (`check_gained`), nicht den Absolutbestand;
  (c) `runs.jsonl` markiert Datensätze mit unverändertem Startinventar als `stale_start`.
- **Prüfung:** `wood-to-sword` darf nur PASS sein, wenn `first_craft_step != null` **und**
  `sword_gained >= 1`. Der Datensatz von 22:33:15 ist als ungültige Messung zu behandeln.
- **Erledigt 2026-12-07 05:11:** `lab.py` hat jetzt `start_inventory` je Szenario. Der Testaufbau
  ist `aibrain remove` + Schreiben von `config/aibrain/AIBrain-inventory.json` + `aibrain spawn`
  (kein `/give`); die Prüfungen sind auf `check_gained`/`check_gained_any` umgestellt
  (`Zuwachs = Ende − Start`) und `runs.jsonl` schreibt `inventory_start` + `start_inventory_reset`.
  - **Beleg 1:** Lauf `bow-from-spider` 04:00:12 wurde mit `"invalid": "start inventory already
    satisfied the check (18 string + bow: crafted at step 2, no spider hunted)"` markiert und
    zählt nicht als PASS (PROGRESS-Zeile `INVALID`).
  - **Beleg 2:** Lauf 05:11:21 startete mit `start_inventory_reset {stick 8, wooden_sword 1}`;
    die Prüfung lautete `gained none of minecraft:bow (minecraft:bow +0)` — absolute Altbestände
    können keinen PASS mehr erzeugen.

## 14. ~~`aibrain remove` lässt die Spieler-Entity samt Inventar in der Welt~~ — erledigt 2026-12-07 17:30

- **Beobachtung:** Nach `aibrain remove` (Antwort `AIBrain entfernt.`) meldet `aibrain status`
  `Kein AIBrain aktiv.`, aber `list` zeigt weiter `1 of a max of 20 players online: AIBrain` und
  `data get entity AIBrain Inventory` liefert alle **36** Stacks. `kill AIBrain` antwortet
  `Killed AIBrain`, danach stehen `Pos` und `Health 20.0f` unverändert — die Entity überlebt den Kill.
- **Wirkung:** Prüfungen können den Phantom-Körper lesen (genau das passierte 22:34: `check_any_item`
  fand `minecraft:iron_ingot x3` bei „kein AIBrain aktiv"), und ein erneutes `aibrain spawn` kann auf
  einem doppelten Namen landen (siehe „Mehrfaches `aibrain spawn` erzeugte Doppelgänger" in HANDOVER).
- **Ziel:** `BotManager.remove()` soll die Entity wirklich aus der Welt nehmen (`player.discard()` /
  `server.getPlayerList().remove(...)`), `AIBrainPlayer.die()` darf nicht stillschweigend respawnen;
  Prüfung: nach `remove` muss `data get entity AIBrain Pos` mit „No entity was found" antworten.
- **Ursache (2026-12-07 17:22 nachgestellt):** `discard()` war längst vorhanden, wurde aber durch
  `if (!removed.isRemoved())` übersprungen, und `connection.disconnect()` bleibt bei einer
  `FakeConnection` folgenlos (`handleDisconnection()` ist ein No-op, es gibt keinen Client-Listener,
  der die Vanilla-Abmeldung ausführt). Der `ServerPlayer` blieb damit in `PlayerList.players` —
  `list` und `data get entity <Name>` lösen über diese Liste auf, obwohl die Entity nicht mehr in der
  Welt stand. Vorher gemessen: `aibrain remove` → `list` = `1 … AIBrain`, `data get entity AIBrain Pos`
  = `[570.5d, 110.0d, 602.5d]`.
- **Fix:** `remove()` entfernt den Spieler jetzt explizit aus der `PlayerList`
  (`list.getPlayer(uuid) != null → list.remove(removed)`) und ruft anschließend immer `discard()`.
- **Beleg:** Build mit dem Fix, Serverneustart, `aibrain spawn` → `data get entity AIBrain Pos`
  = `[600.5d, 101.0d, 601.5d]`; `aibrain remove` → `list` = `0 of a max of 20 players online`,
  `data get entity AIBrain Pos` = **`No entity was found`**, `aibrain status` = `Kein AIBrain aktiv.`;
  erneutes `spawn` stellt das Inventar aus `AIBrain-inventory.json` wieder her
  (wooden_hoe 1, bread 1, wheat_seeds 9).


## 11. `inventory`-Tool zeigt nach `drop` veraltete Zahlen

- **Beobachtung:** PASS-Lauf 18:56 — der Agent meldet im Abschlussbericht: „the inventory tool showed
  stale counts after drops; get_state gave the true inventory".
- **Ziel:** Nach einem `drop` (oder `craft`/`collect`) muss `inventory` denselben Stand liefern wie
  `get_state`; sonst plant der Agent mit Phantom-Stacks und hält den Rucksack für voll, obwohl Platz ist.
- **Prüfung:** `drop 64 dirt` → `inventory` und `get_state` müssen beide die um 64 reduzierte Zahl zeigen.

## 12. Der Agent stirbt an Fernkämpfern, weil er sie nicht erreicht

- **Beobachtung:** Lauf 18:46 — Skeleton auf `96, 134, -47`, Bot auf `92, 132, -45`; AttackTask fand
  keinen Weg (`no hit in 200 ticks`), der Skeleton schoss den Bot tot („AIBrain was shot by Skeleton"),
  Lauf abgebrochen mit `virtual player disappeared`. Zusätzlich meldet der Navigator in genau dieser
  Grube `no path from 92, 132, -45 to 95, 133, -45` — drei Blöcke Abstand.
- **Ziel:** (a) A* muss aus selbst gegrabenen Kratern herausfinden (Testfall: Nachbarblock auf gleicher
  Höhe); (b) gegen Fernkämpfer entweder Deckung suchen oder mit `shoot` antworten, statt in Reichweite
  stehen zu bleiben; (c) `lab.py` soll einen Spielertod als Infrastruktur-Ereignis ausweisen
  (Backlog 10), damit dieser Fall nicht als Szenario-FAIL zählt.

## 15. Agent stirbt auf dem Weg zum Ziel an einem Zombie (23:54)

- **Beobachtung:** Wiederholungslauf `bow-from-spider` 2026-12-06 23:53: `find_entities(spider, radius=96)`
  lief, danach Reise in Richtung Ziel — nach **34** Schritten `AIBrain was slain by Zombie` (23:54:09),
  `Agent failed: virtual player disappeared`, Prüfung `bow — none of minecraft:bow`. Anschließend **12 Tode**
  in Folge (23:54:21–23:56:03): der Auto-Respawn setzte den Bot auf den „last safe spot" (85.8, 118.7, -25.1),
  mitten in dieselbe Zombie-Gruppe; erst `difficulty peaceful` beendete die Schleife.
- **Ziel:** (a) Bei HP-Verlust mit Hostile in Reichweite kämpfen (Schwert ist ausgerüstet) oder Abstand
  gewinnen, statt weiterzulaufen; (b) `Auto-respawn`-Ziel prüfen (kein Hostile im 16-Block-Radius, sonst
  nächsten Kandidaten nehmen); (c) `lab.py` markiert Spielertod als INFRA (Backlog 12c), damit ein Mob-Tod
  nicht als Szenario-FAIL zählt — hier war es jedoch ein echter Bot-Fehler, deshalb bleibt der Lauf FAIL.
- **Prüfung:** `difficulty normal`, Zombie ≤ 10 Blöcke → entweder `AttackTask ok: defeated` oder Bot
  > 16 Blöcke entfernt mit HP > 10; `runs.jsonl` ohne `virtual player disappeared` in einem PASS-Lauf.

## 16. `move_to` auf ein 96 Blöcke entferntes Ziel endet sofort in „no path" (2026-12-07)

- **Beobachtung:** Lauf `bow-from-spider` 2026-12-07 00:58: `find_entities(type=spider, radius=32)` lieferte
  den Hint auf eine Spinne bei `140, 133, -120` (≈97 Blöcke); der Agent rief direkt
  `move_to {x:140,y:133,z:-120}` → Log 00:59:39 `MoveToTask: no path from 96, 128, -32 to 140, 133, -120`,
  Task nach <1 s FAIL. Danach unternahm der Agent **keinen** zweiten Anlauf (kein Zwischenziel, kein
  Etappenschritt) und grub sich stattdessen ein. Derselbe Hint-Text empfiehlt ausdrücklich „move_to calls
  of at most 128 blocks" — genau das schlug fehl.
- **Ziel:** `MoveToTask`/`Navigator` sollen weite Ziele (> 32 Blöcke) in Etappen laufen: A* je ≤ 32 Blöcke
  auf ein Zwischenziel in Richtung Ziel (y aus dem Gelände), Abbruch mit dem **letzten erreichbaren Punkt**
  im Ergebnis. Messgröße: `move_to` auf ein per `find_entities` gemeldetes Ziel > 90 Blöcke erzeugt
  mindestens eine erfolgreiche Etappe (`walk[… ] -> OK`) oder nennt einen erreichbaren Zwischenpunkt.
- **Hinweis:** Die 6000-Knoten-Grenze (`Navigator.DEFAULT_NODES`) und die reine Boden-Navigation
  (kein Graben) sind die naheliegenden Ursachen; vor dem Fix messen, ob ein Etappenziel von 20–30 Blöcken
  überhaupt erreichbar ist.
- **Neu 02:21 (Ursache war eine andere):** Der `no path` von `107,134,-33` nach `115,138,-45` (15 Blöcke)
  und die `stuck`-Meldungen an 1-Block-Stufen kamen **nicht** von der Distanz, sondern vom Körperbreiten-
  Fehler in `BotActions.stepToward` (behoben 02:31, siehe Erledigt und `docs/LEARNINGS.md`). Nach dem Fix
  lief der Bot im selben Terrain ohne Zwischenziel über die Oberfläche und tötete eine Spinne. Die
  Etappen-Frage für **> 90 Blöcke** (Etappenziel, letzter erreichbarer Punkt) ist damit noch ungemessen.

## 17. `bow-from-spider`: eine Spinne pro Lauf, dann LLM-Timeout (02:41)

- **Beobachtung:** Lauf 2026-12-07 02:41 (158 Schritte): genau **ein** `AttackTask ok: defeated 1 target(s)`,
  danach `minecraft:string x2` im Inventar (Bogen braucht 3), Rest des Laufs Graben und Suchen; Ende mit
  `Agent failed: model request timed out` (02:40:45), Prüfung `bow — none of minecraft:bow`.
- **Ziel:** (a) `lab.py` markiert `model request timed out` als **INFRA** (wie „no API key") — der Lauf sagt
  nichts über den Bot aus; (b) nach einem Kill muss die Suche nach weiteren Spinnen (Radius 32) vor dem
  Weiterreisen kommen, statt einen Tunnel zu graben; (c) Messgröße: `runs.jsonl` mit ≤ 2 Kills und
  `string < 3` ist FAIL **mit** Ursache, aber ohne Timeout.
- **Prüfung:** Lauf mit `model request timed out` erzeugt `"infra"` und keine PROGRESS-Zeile; ein Lauf mit
  zwei Kills endet mit `minecraft:string ≥ 3` oder nennt „keine weitere Spinne im 32-Block-Radius".

## 18. Diagonale 1-Block-Stufe blockiert den Körper; A* antwortet von dort `no path`

- **Beobachtung (Lauf 2026-12-07 05:16, Build mit dem Divergenz-Fix):** Der Bot stand in
  `102,137,-31` (Körper `102.7,137.0,-30.1`) und kam 81 Ticks **0,0 Blöcke** weit auf dem Weg zum
  Wegpunkt `103.5,138.0,-29.5`. Drei Re-Plaans (`MoveToTask: re-planning 1/3 … 3/3`, Log
  05:17:47–05:18:06) lieferten denselben Wegpunkt, jeder Lauf endete nach 81 Ticks `stuck`;
  danach `move_to 110,137,-20` mit demselben Ergebnis. Später starb der Bot dort an einem Zombie.
- **Weltprobe (RCON, `execute if block … minecraft:air run data get entity AIBrain Health`):**
  Zelle `103,137,-30` **fest**, `103,138,-30` und `103,139,-30` **Luft** — eine gewöhnliche
  1-Block-Stufe, keine Wand und kein Loch. Der Weg dorthin ist diagonal (x+1, z+1), der 0,6 breite
  Körper stößt an die Ecke, bevor `stepStraight` die Stufe sieht.
- **Zweiter Befund:** `/aibrain goto 104 138 -29` antwortete aus derselben Zelle mit
  `MoveToTask: no path from 102, 137, -31 to 104, 138, -29` (05:19:05), obwohl 9 Sekunden vorher
  `planned 13 waypoints from 102, 137, -31 to 110, 137, -20` durchlief. Der 6000-Knoten-Deckel
  (`Navigator.DEFAULT_NODES`) macht Pfadfindung aus dieser Grube unzuverlässig.
- **Ziel:** (a) Die Stufenprüfung muss auch den **diagonalen** Fall abdecken: beide Nachbarzellen
  auf Fußhöhe prüfen und, wenn eine davon fest ist, die Stufe über die freie Achse nehmen
  (nicht zweimal `refuse`). (b) `no path` bei ≤ 8 Blöcken Abstand muss den Knoten-Deckel nennen
  (und ihn für kurze Ziele anheben), damit „unerreichbar" nicht mit „Budget aufgebraucht"
  verwechselt wird.
- **Messgröße:** Ein Lauf, in dem `WalkTask` aus `102,137,-31` mindestens eine Zelle nach
  `103,138,-30` kommt (`walk[…] -> OK`) oder ein `no path` mit `nodes exhausted` im Text.
- **Hinweis:** Der Fix aus 05:11 (Divergenz nur noch „Körper unter dem Pfad") ist davon
  unabhängig und belegt: derselbe Plan, der 05:10:42 mit `body 3D-off by 2.0 blocks` dreimal in
  einer Sekunde abbrach, wurde 05:16 nicht mehr verworfen; der Lauf plante 43 Wegpunkte und
  erreichte Wegpunkt 5 auf dem Boden.

## 19. Wegpunkte wurden 1,5 Blöcke unter dem Pfad verbraucht (falsche Ankunft)

- **Beobachtung:** Lauf 06:22 (`bow-from-spider`) · Körper fiel in eine Grube, „lief" aber die
  Oberflächen-Wegpunkte 1,5 Blöcke über sich ab (`reached 6/45`), und 06:23:53 meldete
  `WalkTask arrived at 119,133,-10` für das Ziel `118,134,-10` (ein Block tiefer, 0,6 daneben).
- **Ursache:** `WalkTask` akzeptierte Wegpunkte mit **1,2** Blöcken Höhendifferenz, `finish()`
  **1,0**; Movement ist kinematisch, ein echter Treffer liegt exakt auf Fußhöhe.
- **Fix:** `util/ReachRule` (horizontal 0,6 / vertikal 0,35) für Wegpunkt und Ziel; Index rückt
  nur bei erfüllter Regel vor. Unit-Test `ReachRuleTest` (5 Fälle, grün).
- **Offen (aus demselben Lauf):** `stuck at 602,102,603 … bot at 602.5,102.0,603.5` — der Körper
  stand auf der Zielzelle, der Walk lief trotzdem in den Timeout. Nächste Messung: hat die
  Zielzelle eine Stützfläche, und warum greift `ReachRule` dort nicht? (Log 07:02:52)

## 20. 1-Block-Stufe galt als Ankunft — der Bot kletterte nie (erledigt 2026-12-07 07:02)

- **Beobachtung:** Lauf 06:37 `stuck at 124,136,-18 … next waypoint 124.5,137.0,-17.5, bot at
  124.5,136.0,-17.5` — 81 Ticks Stillstand, drei Re-Plaans mit demselben Ergebnis; dasselbe
  Muster an jeder Stufe (`104.3,141.0` unter `104.5,142.0`).
- **Ursache:** `BotActions.stepStraight` behandelte `|dy| <= 1.0` bei horizontaler Distanz ≤ 0,25
  als „angekommen" (`return true`) und rief `climbVertically` nur für > 1,0 auf — genau die
  1-Block-Stufe wurde also nie geklettert.
- **Fix:** Nur `|dy| <= 0.001` ist eine Ankunft; alles andere geht durch `climbVertically`.
- **Beleg:** `aibrain goto 602 102 603` → Körper von y=101.0 auf **y=102.0** (vorher `arrived`
  bei 101.5 ohne Bewegung).

## 21. Auto-Respawn setzte den Bot in dieselbe Mob-Gruppe (Fix eingebaut, Beleg offen)

- **Beobachtung:** Zehn Tode in zwei Minuten (`06:48:01`–`06:49:48`), jeder ~12 s nach dem
  Respawn an derselben Stelle („was slain by Zombie"), Lauf endet `virtual player disappeared`.
- **Ursache:** `lastSafePos` bleibt bei Nacht in einer Zombie-Gruppe auf einem alten Wert
  stehen und wurde beim Respawn ungeprüft benutzt.
- **Fix:** `BotManager.safeRespawnSpot()` prüft beim Respawn erneut (Monster im 12-Block-Radius)
  und sucht ringförmig (8–64 Blöcke) eine freie, standfeste Zelle; sonst ehrliche Warnung.
- **Beleg:** Build/Deploy 07:02, Logzeile erwartet: `Auto-respawn: … is not safe any more,
  searching for a hostile-free cell`. Bis jetzt kein Tod mit Monstern in Reichweite → offen.

## 22. Laborwelt am alten Spawn ist ausgehöhlt — Weltspawn verlegt (Testaufbau)

- **Beobachtung:** Lauf 06:52 · Bot auf schwebender Obsidian-Plattform `98,146,-32`, jedes
  `move_to` (auch 1 Block) `no path`; der Agent brach nach 2 Minuten korrekt ab.
- **Ursache:** Hunderte Läufe haben den Bereich bis y=137 abgetragen; der Weltspawn zeigt
  weiterhin dorthin.
- **Testaufbau:** `setworldspawn 600 101 600` (unberührtes Gelände; Spawn landet auf festem
  Boden `602.5,101,603.5`). Kein `/give`, kein `/summon`, im Lauf dokumentiert.
- **Offen:** Prüfen, ob die neue Umgebung Spinnen in erreichbarer Nähe hat (erste Probe im
  nächsten Lauf; sonst Spawn weiter verschieben).


## 23. ~~`fish` meldet `fish_caught:0`, obwohl der Fang im Inventar liegt~~ — erledigt 2026-12-07 21:06

- **Beobachtung:** PASS-Lauf 2026-12-07 12:33:56: Der Agent meldet „the fish tool reported
  fish_caught:0 but the cod was actually in the inventory“; `minecraft:cod +1` lag im
  Inventar, die Szenario-Prüfung bestand unabhängig.
- **Ursache:** `FishingTask` zählt direkt nach `useRod` + `BotActions.pickupNearbyItems`;
  der Item-Drop wird erst im Folgetick aufgesammelt. `after == before` → Task castet weiter
  und meldet am Ende „0 Fische“, obwohl einer gefangen wurde.
- **Ziel:** Nach einem Biss höchstens ~40 Ticks auf Inventar-Zuwachs warten (oder einen
  Drop in Reichweite als Fang zählen), bevor der Task weiter castet oder „0“ meldet.
- **Messgröße:** `/aibrain fish` an einem See mit Angel: `fish_caught` im Ergebnis-JSON ist
  ≥ 1, sobald `minecraft:cod|salmon|tropical_fish|pufferfish` im Inventar liegt.
- **Fix eingebaut 2026-12-07 15:20, belegt 21:05:44:** `FishingTask.pendingCatch` wartet nach dem
  Einholen bis zu 40 Ticks auf `fishCount`-Zuwachs und meldet den Fang dann, statt neu zu casten.
  - **Beleg (Ende-zu-Ende, Szenariolauf 21:03–21:06):** Log 21:05:44 `Task finished: fish[5 cast(s),
    bobber out] -> OK {"ok":true,"casts":5,"fish_caught":1,"ticks":1355,"caught_at_tick":1355,
    "detail":"caught 1 fish (no drop within 6 blocks) on cast 5"}`; `state/runs.jsonl` 21:06:06
    `passed:true`, `minecraft:salmon +1 (had 0)`, 15 Schritte.
  - **Härtung der Prüfung:** Die Inventar-Prüfung allein war in beiden Fällen grün (vorher wie nachher),
    der Werkzeugfehler also unsichtbar. `scripts/lab.py` liest jetzt das Task-JSON aus dem Logfenster
    (`task_results_since`) und prüft es als zweiten Check `fish_tool` (`check_fish_tool_report`):
    mindestens ein `ok:true`-Task mit `fish_caught >= 1`. Beleg: Parser gegen das echte Log liefert
    `fish_caught=1 in 2 call(s), 1 failed`; mit Offset am Logende `no finished fish task in this run's
    log window` (Negativkontrolle). Details in `docs/LEARNINGS.md`.
  - **Restkosmetik (offen, klein):** `describe()` ist eine Momentaufnahme beim Task-Ende und druckt
    „no drop within 6 blocks", obwohl der Fisch schon im Inventar liegt — der Agent musste das im
    Bericht erklären. Nächster Fix: den Inventar-Zuwachs nennen, nicht die Boden-Drops.
  - **Hinweis zum Datensatz 21:11:12:** Dieser Lauf ist ein **Harness-FAIL** (erster Versuch des neuen
    Checks als `check_fish_tool_report()` statt ohne Klammern eingetragen → `check error: 'tuple'
    object is not callable`), kein Bot-Ergebnis. Bot-Prüfung war `minecraft:cod +1`. Fix und Regel
    stehen in `docs/LEARNINGS.md`; der nächste Lauf wertet wieder korrekt.

## 24. Labor-Spawn ohne erreichbares Wasser und ohne Faden-Quelle

- **Beobachtung:** `fish-with-rod` 11:17: `find_entities(spider, 128)` → 0, `cobweb` → 0,
  `cave_air` im 16er-Radius → 0, nächster River 409 Blöcke entfernt; Wasser nur in
  Höhlenseen (`609,70,587`, `620,58,590`, ehemals `611,25,604`).
- **Folge:** Jedes Wasser-Szenario braucht derzeit einen Testaufbau (`tp`), sonst gräbt der
  Bot einen Schacht und wirft den Bobber auf den Schachtboden (Läufe 11:57, 12:26).
- **Ziel:** Einen Labor-Spawn an einem verifizierten offenen Gewässer (Flussufer/See) wählen
  oder das Szenario dauerhaft mit dokumentiertem `tp` an den Höhlensee starten. Vor dem
  Verschieben des Weltspawns die Zielspalten mit `execute if block … minecraft:water`
  prüfen (nicht mit `fill … replace`).
- **Caveat:** Eine eigene Wasser-Probe mit `fill … air replace water` hat am 2026-12-07
  12:44 **22 Wasserblöcke** im Bereich `607..615 × 22..28 × 600..608` entfernt; der See bei
  `611,25,604` ist damit beschädigt. Das Szenario nutzt jetzt den intakten See bei
  `620,58,590` (`tp 619.5 59 590.5`).

## 25. ~~Neues Szenario `bread-from-wheat` (angelegt 2026-12-07 15:35)~~ — erledigt 2026-12-07 17:10

- **Ziel:** Drei Weizen anbauen und daraus ein Brot craften — prüft die Ackerbau-Kette aus
  `farm-wheat` plus Crafting über eine 3-Zutaten-Reihe im 3×3-Grid.
- **Testaufbau (dokumentiert):** `start_inventory {wooden_hoe 1, wheat_seeds 3, crafting_table 1}`,
  `gamerule random_tick_speed 120` (Teardown auf 3). Kein `/give`, kein `/summon`; die Samen sind
  Startmaterial, weil `farm-wheat` das Sammeln bereits prüft.
- **Messgröße:** `check_gained_any("minecraft:bread")` — `bread +1` bei Startwert 0.
- **Erwartete Fallen:** Stützfläche für den Crafting-Table, drei Farmland-Zellen mit Luft darüber,
  `use_block` auf Farmland mit Samen, Reifegrad `age=7`; der Agent muss drei Zellen tillen.
- **Lauf 1 (2026-12-07 15:39–15:51, FAIL):** Startinventar und Setup griffen
  (`inventory_start {wooden_hoe 1, wheat_seeds 3, crafting_table 1}`, `test_setup … random_tick_speed 120`),
  aber der Bot verließ den Krater am Spawn nicht: 203 Schritte, `WalkTask stuck at 605, 99, 604
  heading to waypoint 606.5,100.0,604.5` (1-Block-Diagonale, BACKLOG 18) und
  `MoveToTask … search budget exhausted after 24000 nodes (6 blocks to the goal)`.
  Er pflanzte/erntete 1 Weizen (`minecraft:wheat 1`), holzte 3 Stämme (101 Planken, 9 Setzlinge),
  baute aber kein Brot. Teardown hat `random_tick_speed` wieder auf 3 gesetzt.
- **Nächster Angriff:** Startzelle weg vom ausgehöhlten Spawn. Per RCON verifiziert (2026-12-07 15:29,
  `forceload` + `execute if block`): Wiese bei `570,602` (Grasblock auf y=109, Luft darüber, kein Schnee),
  ebenso `575,595` (y=102), `565,605` (y=107), `572,596` (y=108), `558,608` (y=104); `locate biome
  minecraft:meadow` → 568,101,600. Vorschlag: Szenario-`setup` `tp AIBrain 570.5 110 602.5`, dann
  tillen/pflanzen; das entfernt Krater, Schneeschicht und Baumhindernisse aus dem Test.
- **Erledigt 2026-12-07 17:10, PASS:** Die Startzelle ist per `setup` gesetzt
  (`tp AIBrain 570.5 110 602.5`, vorher per `execute if block` geprüft: Gras auf 569/570/571 y=109,
  `570 110 602` Luft). Der Lauf brauchte **48 Schritte** statt 203, tilling/pflanzen/ernten liefen,
  `minecraft:bread +1 (had 0)`, `first_craft_step 46`. Der eigentliche Blocker war aber nicht der
  Krater allein: ein zweiter Lauf am selben Tag (16:56–16:59) pflanzte drei Weizen und wurde dann vom
  Loop-Guard beendet, weil er `scan_blocks` wiederholte, statt auf das Wachstum zu warten — behoben
  durch das neue `wait`-Tool (siehe LEARNINGS, Abschnitt „Kein Warte-Primitiv“).
  - **Beleg:** `state/runs.jsonl` 17:10:49 `passed:true`; Log 17:05:24/17:07:06/17:08:49 drei
    `Tool wait`-Aufrufe, `Task finished: wait[2000/2000 ticks]`, 17:10:27 `Tool craft
    {"item":"minecraft:bread"}`.
  - **Restzustand der Welt:** drei Farmland-/Weizen-Zellen bei `566/567/570, 110/111, 601/602`
    (`random_tick_speed` per Teardown wieder 3, `forceload` der Probelieferung wieder entfernt).

## 26. Neues Szenario `charcoal-torch` (angelegt 2026-12-07 18:36) — bestanden 18:42

- **Ziel:** Ofen aus 8 Bruchstein craften, Holz zu Holzkohle schmelzen (Ofen öffnen, Einlage + Brennstoff,
  warten, Holzkohle entnehmen) und daraus 4 Fackeln craften und zwei setzen.
- **Testaufbau (dokumentiert, kein `/give`, kein `/summon`):** `start_inventory {cobblestone 8, oak_log 3,
  crafting_table 1}`; `tp AIBrain 570.5 110 602.5` plus zwei `fill`-Aufrufe, die eine 5×5-Fläche einebnen
  und drei Blöcke Luft darüber freilegen. Grund: der Hang fällt in eine Spruce-Schlucht; Lauf 1 fiel in
  eine zwei Blöcke hohe Spalte und lief in eine Navigationsschleife (BACKLOG 27). Die Fills zerstören die
  Weizen-Reste des `bread-from-wheat`-Laufs bei 570,110,601/602 (Testaufbau, im Lauf dokumentiert).
- **Messgröße:** `check_gained_any("minecraft:torch", minimum=2)`.
- **Lauf 1 (18:15–18:35, FAIL):** Die Kette lief bis zum Ende (Ofen 569,110,602, `container deposit
  spruce_log`, `wait 15 s`, `withdraw charcoal`, `craft torch 4` → `minecraft:torch +2`), aber die
  Prüfung `charcoal +1` musste scheitern: **das Craften der Fackeln verbraucht die Holzkohle**. Der Lauf
  endete zusätzlich mit „step limit reached (200)“, weil der Bot nach erledigter Aufgabe weiter durch die
  Schlucht irrte (57-s-`WalkTask`-Timeouts, BACKLOG 27).
- **Fix am Szenario:** Holzkohle-Prüfung entfernt (Zwischenprodukt, nicht messbar); Beweis ist
  `torch +2` (4 gecraftet, 2 gesetzt). Dazu die Einebnung im Setup.
- **Lauf 2 (18:37–18:42, PASS):** 101 Schritte, `first_craft_step 2`, `minecraft:torch +2 (had 0)`.
  Belege im Log: `craft furnace` (der erste Ofen war schräg neben dem Bot und wurde nicht geöffnet),
  `mine_nearest stone` (8 Bruchstein), `craft furnace` → `place 576,99,607` → `container deposit
  spruce_log` + `spruce_planks` → `wait` → `container withdraw charcoal` → `craft torch 4`.
  `state/runs.jsonl` 18:42:59 `passed:true`.
- **Offen:** der erste, schräg platzierte Ofen blieb ungeöffnet (BACKLOG 28).

## 27. A* plante eine Stufe, unter der die Decke zu niedrig war (erledigt 2026-12-07 18:36)

- **Beobachtung:** Lauf `charcoal-torch` 18:23: `WalkTask failed: timeout after 1149 ticks at waypoint 1/9`
  zweimal hintereinander auf demselben Wegpunkt `576.5,101.0,604.5` (Körper `576.6,100.0,605.5`); jeder
  Versuch verbrannte 57 s, drei Re-Plaans lieferten denselben Wegpunkt.
- **Weltprobe (RCON):** Zielzelle `576,101,604` Luft, Boden `576,100,604` fest — aber die Kopfzelle der
  **Quellspalte** `576,102,605` war Stein. Der Körper konnte weder hochsteigen (Decke) noch seitwärts
  (Stufenblock auf Fußhöhe).
- **Ursache:** `Navigator.walkCost()` erlaubte `dy > 0`, ohne die Luft im Quellfeld auf der neuen Fußhöhe
  zu prüfen. `GridAStar` kennt nur ±1 in y, aber die Stufe ist für einen 1,8 hohen Körper unpassierbar.
- **Fix:** Bei `dy > 0` zusätzlich `passable(fromX, y, fromZ)` und `passable(fromX, y+1, fromZ)` verlangen;
  eine zerbrechbare Decke bleibt über die `digUp`-Kante erreichbar (Decke abbauen, dann steigen).
- **Beleg:** Unit-Test `NavigatorTest.stepUpNeedsHeadroomInTheSourceColumn` (Decke blockiert → kein Pfad;
  ohne Decke → Pfad); `./gradlew test` grün. End-zu-End: der Wiederholungslauf 18:37–18:42 enthält
  **0** `timeout after … ticks at waypoint` (vorher 2 × 57 s); die verbleibenden 14
  `left the planned path` werden sofort neu geplant und führen zu keinen Hängern.

## 28. ~~`use_block` auf einen schräg platzierten Ofen wird nicht wiederholt~~ — erledigt 2026-12-07 19:59

- **Beobachtung:** Lauf 2 (18:37): Ofen bei `571,110,603` platziert (diagonal neben dem Bot auf
  `570.5,110,602.5`), `use_block` auf genau diese Zelle — danach **kein** `container`-Aufruf. Der Agent
  holte sich stattdessen Holz und Bruchstein und baute um 18:42 einen zweiten Ofen an einer erreichbaren
  Stelle, der dann funktionierte.
- **Offen (jetzt geschlossen):** Die Antwort des `use_block`-Aufrufs wird nicht geloggt (`Tool use_block … -> immediate`,
  aber kein Ergebnis-JSON); damit ist nicht belegt, ob die Reichweite (`block out of reach`) oder der
  Menü-Zustand die Ursache war.
- **Ziel:** Bei `out of reach` soll der Agent einen Schritt auf die Nachbarzelle gehen und erneut öffnen,
  statt einen zweiten Ofen zu bauen.
- **Ursache (drei Teile, alle am selben Werkzeug):** (1) `AgentController` loggte bei `immediate`-Tools nur das
  Wort `immediate`, nicht das JSON — jede fehlgeschlagene Interaktion war im Serverlog unsichtbar.
  (2) `use_block` außer Reichweite antwortete nur `block out of reach, use move_to first` ohne Zielzelle.
  (3) Ein Rechtklick auf einen Block ohne Funktion (`grass_block`) kam als `{"ok":false,"result":"Fail[]"}`
  zurück, ohne den Block zu nennen — vom „falsche Zelle erwischt" nicht unterscheidbar.
- **Fix:** (1) `AgentController` loggt `immediate <json>` (auf 600 Zeichen gekürzt, `abbreviate()`).
  (2) `CoreTools.useBlockTool` liefert bei zu großer Distanz `stand_at` + `hint: move_to <x> <y> <z>, then call
  use_block on … again` (Standzelle über `MineBlockTask.findStandSpot`, sonst ehrlicher Hinweis).
  (3) Ohne Wirkung nennt das Ergebnis den tatsächlich angeklickten Block samt Regel „do not retry it".
- **Beleg (Ende-zu-Ende, Build 19:53, Log `testserver-survival/logs/latest.log`):**
  - Logging: `19:49:35 Tool use_block {"x":600,"y":101,"z":596} -> immediate {"ok":true,…,"block":"minecraft:crafting_table",…}`
    (vorher stand dort nur `-> immediate`).
  - Distanz: Block bei `600 101 588`, Bot auf `600.5 101 601.5` → `{"ok":false,"error":"block out of reach",
    "stand_at":"600, 101, 589","hint":"move_to 600 101 589, then call use_block on 600, 101, 588 again"}`.
  - Schleife: Agent folgte dem Hinweis, `19:51:27 move_to {"x":600,"y":101,"z":589}`, `19:51:34` zweites
    `use_block` → `ok:true`. Das ist genau der vorher fehlende Zweig (statt Zweitofen).
  - No-op: `19:54:19 use_block 600 101 586` (Gras) → `{"ok":false,"result":"Fail[]","block":"minecraft:grass_block",
    "hint":"nothing happened: minecraft:grass_block at 600, 101, 586 did not react to a right-click (Fail[]). …"}`.
  - Regression: `use_block` auf `crafting_table` weiter `ok:true`; kompletter Szenariolauf `charcoal-torch`
    19:56–19:58 **PASS** in 38 Schritten, diesmal mit `19:57:57 Tool use_block … minecraft:furnace … ok:true`
    und direkt folgendem `container deposit`.
  - Testaufbau: zwei `setblock … crafting_table` als Klickziele, danach per `setblock … air` entfernt;
    `tp AIBrain 600.5 101 589.5` für die Nahdistanz. Kein `/give`, kein `/summon`.
- **Offen bleibt:** Der ursprüngliche Ofenfall vom 18:42 ist nach dem Fix nicht reproduzierbar (der Ofen war
  mit ≤ 5 Blöcken erreichbar — die Reichweitenprüfung akzeptiert rund 4,5–5 Blöcke). Nächstes Mal zeigt das
  Log-JSON die echte Antwort; dann ist die Ursache belegbar statt vermutet.

## 29. Angel-Cast landet über dem Wasser statt darin (6–8 Casts pro Angelstelle)

- **Beobachtung:** Lauf `fish-with-rod` 21:03:53–21:06:06 (PASS, 15 Schritte): der erste `fish`-Aufruf
  verbrauchte **6 Casts in 21 s**, jeder mit `FishingTask cast N landed at … on Block{minecraft:air}
  (not water), reeling in`. Der Bobber stand jedes Mal auf `619,60,590`, während der Bot auf
  `619.5,59,590.5` stand und das angepeilte Wasser bei `619,59,588` bzw. `620,59,589` lag
  (Log 21:04:13–21:04:34). Erfolg gab es erst, nachdem der Bot beim Ausweichen elf Blöcke tiefer auf
  `623,48,590` stand: `cast 4: aimed at water 623,48,592` → `bite after 504 ticks` → `fish_caught:1`.
- **Nebenwirkung:** Beim Ausweichen stürzte der Bot in den See; `get_state` 21:05:45 meldet
  `health:13.166677` (vorher 20). Das Szenario besteht, der Lauf ist aber nicht sauber.
- **Ursache (offen):** Der Wurf ist kurz und flach. Zielvektor `619,59,588` (2 Blöcke nördlich),
  Landung `621,58,591` (2 Blöcke östlich, 1 südlich) — nicht nur zu kurz, sondern in eine andere
  Richtung. Ob `face()` vor `gameMode.useItem` wirkt oder die Blickrichtung/der Wurfvektor beim
  serverseitigen Fake-Spieler anders berechnet wird, ist nicht gemessen.
- **Ziel:** Ein Cast von einem Ufer auf 2–4 Blöcke Entfernung landet im Wasser (kein
  `landed … not water`), ohne dass der Bot den Standort wechseln muss.
- **Messgröße:** `FishingTask cast 1: aimed at water …` gefolgt von einem Biss statt
  `cast 1 landed … on Block{minecraft:air}`; `fish_caught >= 1` beim ersten `fish`-Aufruf.
- **Nächster Schritt:** Nach dem Cast `hook.getDeltaMovement()`, `bot.getYRot()/getXRot()` und die
  Bobber-Position über 5 Ticks loggen (eine Logzeile pro Tick). Erst danach einen Fix bauen —
  Kandidaten: Wurfvektor explizit setzen (`hook.setDeltaMovement(dir * 0.8)`) oder Bobber nach dem
  Cast auf die angepeilte Wasserzelle setzen und die Physik übernehmen lassen.

- **Neu 22:34 — Messung widerlegt den Wurfvektor-Verdacht; die Wasserprüfung war falsch.**
  - **Instrumentierung:** `FishingTask` loggt die ersten 10 Ticks je Cast: `yaw`, `pitch`, `look`,
    Bobber-Position, Block, `inWater`, `delta`, Distanz. (Log 22:18/22:34.)
  - **Befund 1 (Wurf stimmt):** `look = 0.00/-0.49/-0.87` bei Ziel `619,59,588`; `delta` t=1 =
    `0.00/-0.55/-0.95`; t=2 `hook=619.50,59.44,588.23 block=water`, t=3 `inWater=true`. Der Bobber
    landet 2 Blöcke entfernt im Wasser — der frühere Fehlbefund „in die falsche Richtung" kam aus
    dem **Endstand** nach dem Aufschwimmen.
  - **Befund 2 (Fehlurteil):** Ab t=15 steigt der Bobber auf y=60,59 (Block darunter weiter Wasser),
    `inWater` wird false → die Prüfung `!isInWater && !block.water` reelte bei jedem Cast und
    verwarf gültige Würfe (6 Casts, 21 s, 0 Fische).
  - **Fix:** `touchedWater`-Latch (eine Wasserberührung genügt) + `MAX_BLANK_CASTS = 2` mit
    handlungsfähigem Hinweis; `describe()` meldet den Inventarstand. **Beleg:** 22:34:02 mit
    `aibrain fish` bei `623.5 48 590.5` → 1 Cast, `bite after 560 ticks`, `fish_caught:1`
    (`caught 1 fish (inventory now holds 1 fish) on cast 1`).
  - **Befund 3 (offen):** Am Ufer (Bot `619.5 59`, Bobber schwimmt auf) beißt es nie — 2 × 701 Ticks.
    Den Bobber jeden Tick unter die Oberfläche zu setzen half **nicht** (22:31: wieder 2 × 701);
    die Positionskorrektur ist wieder ausgebaut. Im tiefen Becken (`623,48`, Bobber bleibt unter
    Wasser) beißt es nach 386–560 Ticks.
  - **Nächste Messung:** Trennversuch „Wassertiefe" gegen „Bot im Wasser": von einem Ufer auf eine
    Wassersäule mit ≥ 2 Wasserblöcken casten und im selben Lauf `hook.blockPosition()` sowie
    `isOpenWater`-Kriterien (5×4×5 Wasser, Luft darüber) prüfen. Erwartung: entweder Tiefe oder die
    Oberflächenlage entscheidet; erst danach ein zweiter Fix.
  - **Nebenbefund:** Im tiefen Becken verliert der Bot beim Angeln HP (20 → 13,2, er steht unter
    Wasser). Ein sauberer Lauf braucht einen Angelplatz mit Luft über dem Kopf; offen.



## Erledigt

### `farm-wheat` — Tilling und Ernte (erledigt 2026-12-07 15:28, PASS)

- **Beobachtung:** Läufe 13:49/14:03 erzeugten **0** Farmland; der Agent erklärte Tilling für
  eine „Werkzeug-Grenze“ (`use_block` → `Pass[]`, teils NPE) und speicherte diese Fehlannahme
  als Skill/Memory.
- **Ursache:** (a) `BotActions.facing` lieferte bei Achsen-Gleichstand `null` (NPE) und für
  Blöcke unter Augenhöhe `DOWN` — die eine Fläche, die die Hacke ablehnt. (b) Vanilla verlangt
  Luft über der Erde; die Zielzellen waren mit Gras/Schnee bedeckt. (c) Das geplante
  Wachstums-Setup `gamerule randomTickSpeed 120` greift in 26.3 nicht (snake_case).
- **Fix:** Blickrichtungs-Fix + `above`/`hint` in `use_block`, `scan_blocks` liefert `state`
  (Alter), Szenario nutzt `random_tick_speed 120` mit Teardown auf 3.
- **Beleg:** `state/runs.jsonl` 15:28:15 `passed:true`, `minecraft:wheat +1 (had 0)`; Log
  15:14:26 „A Seedy Place“, 15:22:40 Hint auf Schnee, 15:23 Pflanzung, 15:27:35 Ernte von
  `minecraft:wheat[age=7]` bei `613,85,608`; PROGRESS 9/9.

### Spawn fiel durch einen alten 1×1-Schacht — erledigt 2026-12-07 02:30

- **Beobachtung:** 01:09 `Spawned virtual player 'AIBrain' at 96.5 145.0 -31.5`; um 01:09:21 stand der Bot
  auf `96,128,-32`, danach 14 × `move_to` mit `no path`/`stuck` (Wände auf allen vier Fußseiten).
- **Ursache:** Der RCON-Spawnpunkt liegt auf dem Weltspawn, den frühere Läufe 17 Blöcke tief ausgehöhlt haben.
- **Fix:** `BotManager.safeStandPosition()` verlegt auf die nächste Zelle mit zwei Luftblöcken, festem Boden
  darunter und freiem horizontalem Nachbarn; Log `Spawn point (96.5, 145.0, -31.5) is not standable,
  using (95.5, 145.0, -31.5) instead`.
- **Beleg:** Lauf 02:21 startete auf `[95.5, 145.0, -31.5]`, 189 Schritte auf der Oberfläche (vorher 0
  brauchbare Bewegungen).

### 1-Block-Aufstieg war unbaubar (Körperbreite vs. Zellraster) — erledigt 2026-12-07 02:31

- **Beobachtung:** `walk[1/2: stuck at 112,133,-32 heading to waypoint 1]` bei Ziel `113,134,-32`; der Agent
  notierte danach fälschlich „bot cannot jump".
- **Ursache:** Die 0,6 breite Box stößt 0,3 Blöcke vor der Zellmitte an die Stufe; `stepToward` prüfte nur die
  Zelle der Mitte, zentrierte danach zurück und kam nie hoch.
- **Fix:** Bei blockierter Box und fester Zelle 0,35 voraus auf Fußhöhe (zwei Zellen darüber Luft) wird
  `nextY` um 1.0 angehoben.
- **Beleg:** Kontrollierte Stufe `setblock 99 146 -31 minecraft:dirt` → `/aibrain goto 99 147 -31` →
  `WalkTask arrived at 99, 147, -31 in 4 ticks`, `Pos 99.1 147.0 -30.9`; im Lauf 02:34:04–06 vier Treffer
  an einer Spinne bis `0.0` und `minecraft:string x2` (vorher `no hit in 200 ticks` bei 17 Blöcken).

### `craft` verlor das Ergebnis bei vollem Rucksack — erledigt 2026-12-07 01:07

- **Beobachtung:** `bow-from-spider` 01:04 FAIL; Agent behauptete „crafting is broken". `craft` antwortete
  `ok:true`, verbrauchte 44 Planken, aber kein gecraftetes Item war im Inventar (36/36 Slots laut
  `data get entity AIBrain Inventory`).
- **Ursache:** `CraftingHelper.craft()` rief `Inventory.add()`; bei vollem Hauptrucksack liefert das
  `false`, der Code warf das Ergebnis per `spawnAtLocation` auf den Boden und meldete trotzdem Erfolg.
- **Fix:** Platzprüfung (`canHold`) **vor** dem Verbrauch, `free_slots` in jeder Antwort, ehrlicher Fehler
  `main inventory full (36/36 slots): drop something first — nothing was crafted`; neues Prüfkommando
  `/aibrain craft <item> <count>`.
- **Beleg:** 36/36-Inventar → `{"ok":false,"free_slots":0,…}`, Planken unverändert 340; nach `drop 64 dirt`
  → `{"ok":true,"crafted":4}`, Sticks 576→592, Planken 340→332 (NBT-geprüft). Details in `docs/LEARNINGS.md`.

### `find_entities` blind jenseits von 64 Blöcken — erledigt 2026-12-06 23:52

- **Beobachtung:** `bow-from-spider` 23:43 · 14 × `find_entities(spider, radius=64)` → `count 0`, während
  Spinnen bei `107.5, 129, -96.5` (≈86 Blöcke) und `147.5, 118, 69.5` (≈96) standen. Kein `attack`, 295
  Schritte, Bot blieb im Krater.
- **Ursache:** Radius-Deckel 64 (größere Anfragen wurden still gekappt) plus `entitySearchEmpty`, das nach
  einer leeren Suche jedes `move_to` > 24 Blöcke verweigerte — die Reise zum Mob war damit gesperrt.
- **Fix:** Deckel 128; typisierte Suche ohne Treffer scannt bis 192 Blöcke und antwortet
  `nearest_beyond_radius` + `hint` (Richtung, Koordinaten). `entitySearchEmpty` nur noch wahr, wenn kein
  Ziel bekannt ist.
- **Beleg:** `find_entities(type=minecraft:spider, radius=16)` → `{"ok":true,"radius":16,"count":0,"entities":[],
  "nearest_beyond_radius":{"type":"minecraft:spider","pos":[163.0,143.0,-96.2],"block_pos":"163, 143, -97",
  "distance":87.8,"direction":"northeast"},"hint":"… 87.8 blocks northeast at 163, 143, -97 …"}`; direkt danach
  `Tool move_to {"x":103,"y":136,"z":-37} -> task` ohne Verweigerung (Log 23:50:47). Im echten Lauf 23:53
  `find_entities {"type":"minecraft:spider","radius":96}` akzeptiert. Offen bleibt der Tod auf dem Weg
  (Backlog 15).


### Voller Rucksack wurde als „kann nicht aufheben" gemeldet — erledigt 2026-12-06 18:43

- **Beobachtung:** `kill-zombie-drops` 18:40 · Skeleton getötet (Knochen lag bei `103, 128, -32`), aber
  `collect_items` scheiterte 12 × mit „cannot pick up minecraft:bone … although it is within reach".
  Der Agent probierte Umwege (Blöcke abbauen, y-Ebenen wechseln, Radius 3–8), fand den Grund nie.
- **Ursache:** `BotActions.hasFreeSlot()`/`usedSlots()` zählten bis `Inventory.getContainerSize()` = **43**.
  Das sind 36 Hauptslots **plus** Kopf/Brust/Beine/Füße/Offhand/Body/Sattel; `Inventory.add()` — und damit
  `ItemEntity.playerTouch()` — füllt nur die **36** Hauptslots. Ein Rucksack mit 36/36 vollen Hauptslots
  galt damit als „Platz frei", der ehrliche Zweig „inventory full … drop something first" wurde nie erreicht.
  Beleg: `data get entity AIBrain Inventory` → genau **36** Einträge, Logzeile `slots 36/43`.
- **Fix:** `BotActions.mainSlotCount()` (= `min(Inventory.INVENTORY_SIZE, getContainerSize())`);
  `hasFreeSlot`/`usedSlots` zählen nur noch Hauptslots. `CollectItemsTask` bricht beim ersten vergeblichen
  Griff mit `main inventory full (36/36 slots): use drop to free a slot first, <item> stays at <pos>` ab,
  statt 40 Ticks zu warten. `drop`-Tool-Beschreibung nennt den Anlass.
- **Beleg:** Nach dem Fix im Lauf 18:56 zweimal exakt diese Zeile, der Agent reagierte mit `drop` und
  sammelte anschließend `minecraft:rotten_flesh x2` (PASS).

### `drop` legte Items vor die Füße und sammelte sie sofort wieder ein — erledigt 2026-12-06 18:49

- **Beobachtung:** Lauf 18:45 · Agent reagiert korrekt auf „main inventory full" mit
  `drop dark_oak_sapling 192` und `drop oak_sapling 128`; eine Sekunde später meldet `collect_items`
  erneut **36/36** Slots voll. Der Rucksack wurde also nicht leerer.
- **Ursache:** `CoreTools.dropTool()` rief `bot.spawnAtLocation(level, stack)`: der Stack entsteht in der
  Bot-Hitbox, der frei gewordene Slot wird im selben Tick wieder befüllt (Vanilla-Pickup).
- **Fix:** Der Stack wird jetzt 0,9 Blöcke **vor** dem Bot in Blickrichtung erzeugt, mit
  `setDeltaMovement(±0.35, 0.12, ±0.35)` geworfen und `setPickUpDelay(100)` (5 s) gesperrt.
- **Beleg:** Im PASS-Lauf 18:56 vier `drop`-Aufrufe (leaf_litter/dirt/stick/leaf_litter) und danach
  `minecraft:rotten_flesh x2` im Inventar — der Agent konnte die Slots tatsächlich freimachen.
  (Grenze: nach 5 s kann der Bot die eigenen Abfälle wieder aufheben; `collect_items` nimmt den
  nächstgelegenen Drop, auch den eigenen.)

### Ersticken in einem 1×1-Schacht — erledigt 2026-12-06

- **Beobachtung:** acht `kill-zombie-drops`-Läufe endeten mit `virtual player disappeared`; Ursache war
  `AIBrain suffocated in a wall` nach dem Selbstgraben eines Schachts (Log 14:26–14:27).
- **Ursache:** Bewegung prüfte nur die Zelle unter dem Körpermittelpunkt; der 0,6 breite Körper stand bei
  x=92,2 in einem 1 Block breiten Schacht und ragte in die Wand. `ensureNotEmbedded()` hob nur senkrecht.
- **Fix:** `ensureNotEmbedded()` zentriert zuerst auf die eigene Zelle; `BotActions.fits()` prüft die
  echte Hitbox, `stepToward`/`climbVertically` zentrieren oder verweigern den Schritt.
- **Beleg:** `tp AIBrain 92.2 124 -48.5` → vorher HP 20→0 in 12 s, nachher zentriert auf 92.5 und HP 20
  über 16 s; im Szenariolauf 15:39–15:55 null Todesfälle (vorher Tod nach 50 Schritten).

### `--next` übersprang gefailte Szenarien — erledigt 2026-12-06

- **Beobachtung:** Nach dem FAIL 10:51 startete der nächste Lauf `kill-zombie-drops` statt erneut
  `shelter-night`.
- **Ursache:** `scenario_status` aggregiert `passed` als OR über alle Läufe; `next_scenario` las dieses
  Aggregat statt `last["passed"]`. Der alte PASS von 07:41 machte `shelter-night` dauerhaft unsichtbar.
- **Fix:** `next_scenario` prüft `entry["last"].get("passed")`.
- **Beleg:** direkter Aufruf lieferte vorher `kill-zombie-drops` bei `passed: False` im letzten
  shelter-Lauf, nachher startete `=== shelter-night: Unterschlupf bauen ===`.

### Mob-Szenarien durch `difficulty=peaceful` unpassierbar — erledigt 2026-12-06

- **Beobachtung:** `kill-zombie-drops` suchte korrekt, fand aber nie einen Mob; `bow-from-spider` hätte
  dasselbe Problem.
- **Ursache:** `server.properties` stand auf `peaceful` — kein Hostile spawnt, die Drop-Prüfung ist
  strukturell unerfüllbar.
- **Fix:** `lab.py` setzt vor jedem Lauf `difficulty peaceful` zurück und Mob-Szenarien heben die
  Schwierigkeit per `setup` auf `normal` (kein `/give`, kein `/summon`).
- **Beleg:** nach `time set night` + `difficulty normal` in 45 s `Test passed. Count: 25` für
  `@e[type=zombie]`, danach wieder `The difficulty is Peaceful`.

### Fehlende Schwerkraft: Bot blieb nach dem Abgraben in der Luft stehen — erledigt 2026-12-06

- **Beobachtung:** Lauf 05:58 · Bot bei `97.259,143.5,-30.087`, `OnGround 1b`, darunter 14 Blöcke Luft;
  `move_to` auf den Nachbarblock 12 Minuten lang `no path`, 205 Schritte, 0 `build_box`.
- **Ursache:** `AIBrainPlayer` ist ein `ServerPlayer` ohne Client — in Vanilla kommt die Bewegung
  (und damit der Fall) vom Client; der `Navigator` modelliert aber einen Spieler auf festem Grund.
- **Fix:** `applyMissingGravity()` in `AIBrainPlayer.tick()`: sinkt 0,5 Blöcke/Tick bis zur ersten festen
  Fläche, führt `fallDistance` mit und wendet ab 3 Blöcken `causeFallDamage` an (Peaceful ⇒ kein Schaden).
- **Beleg:** `spawn` bei y=145,0 → 2 s später y=137,0 auf Block `96,136,-32`; Wiederholungslauf 06:15
  arbeitet 204 Schritte auf y=130 statt zu hängen.

### Prüfungen und Erfolgsmeldungen logen — erledigt 2026-12-06

- **Beobachtung:** `shelter-night` PASS um 03:02, obwohl das Dach offen und keine Wand mehr stand;
  `build_box` meldete `ok:true, skipped 33 already filled`, während Zellen der Box Luft waren.
- **Fix 1:** `scripts/lab.py` — `condition()` über `run time query gametime` (statt `run say`, das über RCON
  keine Antwort liefert), neue Prüfungen `check_alive()` (HP-Wert) und `check_shelter()` (Dach + 3/4 Wände),
  Setup `time set night` für `shelter-night`.
- **Fix 2:** `BuildBoxTask.finish()` prüft den Bau gegen die Welt; `ok` nur bei `gaps.isEmpty()`, Ergebnis
  führt `gaps`, `gapPositions`, `blockedBySelf`.
- **Fix 3:** `next_scenario()` richtet sich nach dem letzten Lauf pro Szenario statt nach einem PASS in der
  gesamten Historie.
- **Beleg:** `shelter → (False, 'roof=open at 92,137,-36 · walls closed 0/4')`; Wiederholungslauf 03:24
  `[FAIL] shelter — roof=open at 96,146,-32 · walls closed 2/4 (E,S)`; gezielter 3×3×3-Test
  `{"ok":false,"gaps":10,"blockedBySelf":1}`.

### Collect-Schleifen bei unerreichbaren Drops — erledigt 2026-12-06

- **Beobachtung:** Im Lauf `wood-to-sword` (bestanden) lief `collect` dreimal in den Timeout
  (`collect[ticks=188] … [ticks=588]`), weil Drops hinter einem Hindernis lagen.
- **Fix:** `CollectItemsTask` merkt sich Drops, die 80 Ticks lang nicht näher kommen, überspringt sie
  und meldet `ok:false` mit `unreachable`, wenn das Inventar nicht gewachsen ist.
- **Beleg:** Log „skipping unreachable drop minecraft:dirt at 98, 134, -32" und Abschluss nach 179
  Ticks (vorher 600), plus Test mit einem Drop in einem Obsidian-Käfig.

### Inventar überlebt keinen Serverneustart — erledigt 2026-12-06

- **Beobachtung:** `aibrain spawn` erzeugte einen neuen Spieler mit leerem Inventar.
- **Fix:** `BotManager.remove()` schreibt das Inventar nach `config/aibrain/<name>-inventory.json`,
  `spawn()` liest es für denselben Namen wieder ein.
- **Beleg:** 3 Erde abgebaut → `aibrain remove` → Datei `{"items":[{"id":"minecraft:dirt","count":3}]}`
  → `aibrain spawn` → NBT zeigt wieder `3 × minecraft:dirt`.
- **Nachtrag:** Beim Serverstop (`/stop`) wird das Inventar ebenfalls gespeichert; dadurch starten Läufe
  nicht zwangsläufig leer (siehe Punkt 7).

### Shelter: Hülle ohne Tür — erledigt 2026-12-06

- **Ursache:** `build_box` baute geschlossen; der Bot musste zum Bauen hinaustreten und stand danach
  draußen. Zusätzlich zielte `tryPlaceAt` auf die leere Zielzelle statt auf die angeklickte Fläche
  (Dachzellen blieben offen), und 3×3×3 hat keinen begehbaren Innenraum.
- **Fix:** `door=n|s|e|w` (zwei Blöcke hoch auf Fuß-/Kopfhöhe), Bau von innen erlaubt, Blick auf den
  Trefferpunkt, Szenario auf 3×4×3 umgestellt, `/aibrain buildbox` zum direkten Testen.
- **Beleg:** `BuildBoxTask ok`; Dachmitte + Dach-Süd gesetzt, Tür Luft, Wände N/O/W gesetzt,
  Zelle über dem Dach Luft.

## 9. „Server-IP eingeben, Bot joint" — offen, Architekturentscheidung nötig

- **Anforderung:** Auf unserer Webseite einloggen, Server-IP eintragen, ein virtueller Spieler
  betritt diesen Server — ohne dass wir Zugriff darauf haben.
- **Stand (2026-12-08):** Als Web-MVP gebaut (`/connect` + `/api/session`, WEB-2). Dort steht der
  Server-Mod mit RCON auf dem **eigenen** Server des Spielers; der Connector-Client im
  Fremdserver-Modus ist lauffähig, aber noch nicht an die Konsole angebunden (Prozessmanager =
  WEB-1). Jedes `/api/*` verlangt einen Control-Token, Ziele im Privatnetz sind gesperrt. Der
  heutige Bot ist ein serverseitiger Fabric-Mod (`aibrain.jar`) und braucht Installation + RCON
  auf dem Zielserver.
- **Warum das ein zweites Produkt ist:** Ohne Zugriff auf den Server muss der Bot als **Client**
  sprechen (Minecraft-Protokoll). Dann entfällt `ServerPlayer`, und fast alle Tool-Implementierungen
  (Blockabbau, Platzieren, Inventar, Pathfinding) brauchen eine zweite Umsetzung.
- **Blocker:** Bibliothekssupport für 26.3. mineflayer liegt bei 1.21.6 (Issue #3679), MCProtocolLib
  zieht meist schneller nach — muss geprüft werden.
- **Auth-Frage:** Offline-Mode-Server gehen ohne Konto; Online-Mode braucht ein echtes Microsoft-Konto
  (Device-Code-Flow) — niemals Nutzerpasswörter speichern.
- **Nächster Schritt:** Prototyp „Connector" als eigener Container (Java, MCProtocolLib): verbinden,
  Position/Inventar lesen, einen Block abbauen. Erst wenn das steht, lohnt der Umbau der Tools.
