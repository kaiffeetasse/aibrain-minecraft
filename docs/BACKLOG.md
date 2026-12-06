# Backlog

Offene Punkte, die das Stundenlabor abarbeitet. Reihenfolge = Priorität.
Der Cronjob liest diese Datei und nimmt sich bei einem bestandenen Szenario den obersten Punkt.

## 1. Bauen wird nicht versucht, obwohl das Material im Inventar liegt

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
- **Nächster Angriff:** Der Bot darf sich beim Bauen nicht einschließen (Eingang offen lassen bzw. Dach
  zuerst von innen schließen) und der Agent muss eine von innen erreichbare Dachzelle auch versuchen,
  statt „pathfinder stuck" zu erklären. Messgröße: Lauf endet mit `roof=closed`, `above roof=open`,
  `walls ≥3/4` und `build_box` wird vor Schritt 20 aufgerufen.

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

## 3. `place_block` hämmert 40 Ticks gegen eine fehlende Stützfläche

- **Beobachtung:** 45 × `PlaceBlockTask failed: no supporting face allowed placement at 96, 143, -32` im
  Lauf 03:24, jedes Mal die volle `attempts > 40`-Schleife.
- **Ursache:** `PlaceBlockTask.tick()` prüft nicht, ob überhaupt ein Nachbar mit Kollisionsfläche existiert;
  es wiederholt denselben hoffnungslosen Versuch 40-mal.
- **Ziel:** Wenn kein Nachbar eine Kollisionsfläche hat, sofort `failed` mit „no support"; wenn sich die
  Welt zwischen zwei Versuchen nicht ändert, nach ≤ 3 Versuchen aufgeben.

## 4. `kill-zombie-drops` gräbt statt zu suchen

- **Beobachtung:** Lauf 2026-12-06 03:17 · 305 Tool-Schritte, 0 Drops, Bot bei y=60 in einem selbst
  gegrabenen Schacht; `mine_block` mit „no standable spot next to 91, 67, -30" mehrfach.
- **Ziel:** Bei Nacht-Szenarien mit Mob-Ziel muss `find_entities` vor dem Graben kommen; Graben ohne
  Zielbezug (kein Erz, kein Drop) soll der Agent unterlassen.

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

## Erledigt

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
