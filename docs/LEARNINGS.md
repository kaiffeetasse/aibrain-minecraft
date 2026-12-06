# Erkenntnisse

Jede Zeile ist aus einem echten Lauf belegt (RCON-Prüfung oder Log), keine Vermutung.
Der Stunden-Cronjob ergänzt diese Datei.

## 2026-12-05 · Bogen-Angriff serverseitig

- **Erkenntnis:** `releaseUsingItem()` löst bei einem rein serverseitigen Spieler nichts aus; es wird kein Pfeil gespawnt und kein Pfeil verbraucht.
- **Ursache:** Der Vanilla-Bogen wartet auf ein „release use item"-Paket, das nur ein echter Client schickt.
- **Fix:** `ShootTask` erzeugt die `Arrow`-Entity selbst (`new Arrow(level, bot, …)`, `shoot(dx, dy, dz, 2.6f, 0.4f)`) und zieht einen Pfeil aus dem Inventar ab.
- **Beleg:** Blaze getötet, `target health 0.0`, Pfeile 32 → 14, danach kein Blaze-Entity mehr in der Welt.

## 2026-12-05 · Doppelte virtuelle Spieler

- **Erkenntnis:** `aibrain spawn` erzeugte bei jedem Aufruf einen weiteren `ServerPlayer` mit gleichem Namen; bis zu vier „AIBrain" waren gleichzeitig online.
- **Ursache:** Der statische Handle überlebt keinen Serverneustart, die Spielerliste behält die alten Einträge.
- **Fix:** `spawn` entfernt zuerst alle Spieler mit diesem Namen (`getPlayerList().remove`).
- **Beleg:** Drei Spawns hintereinander → `list` zeigt genau einen Spieler; Inventarabfragen liefern wieder echte Werte.

## 2026-12-05 · Falsche Ankunft beim Laufen

- **Erkenntnis:** `move_to` meldete `arrived=true, ticks:1`, ohne dass sich der Bot bewegte.
- **Ursache:** Ein zusammengeklappter Pfad (Start = Ziel) wurde als Ankunft gewertet.
- **Fix:** `WalkTask` prüft die echte Distanz zum Ziel und scheitert, wenn mehr als zwei Blöcke fehlen.
- **Beleg:** Nach dem Fix lief der Bot von x=96.0 nach x=88.0 (acht Blöcke West) und meldete korrekt Erfolg.

## 2026-12-06 · Collect meldete Erfolg ohne Item

- **Erkenntnis:** `collect_items` lief 30 Sekunden in den Timeout und gab `ok:true` zurück, auch wenn nichts aufgesammelt wurde — der Agent wiederholte dieselbe hoffnungslose Suche.
- **Ursache:** Keine Fortschrittsprüfung; `finish()` setzte immer `ok:true`.
- **Fix:** Drops, die 80 Ticks nicht näher kommen, werden übersprungen (`skipping unreachable drop`); `ok` hängt jetzt am Inventar-Delta (`gained`) und wird sonst `false` mit `unreachable`.
- **Beleg:** Log „CollectItemsTask ok after 179 ticks: unreachable drops skipped" statt 600 Ticks Timeout.

## 2026-12-06 · Inventar überlebt Neustart

- **Erkenntnis:** Nach `aibrain remove` + `aibrain spawn` war das Inventar leer.
- **Fix:** `BotManager.remove()` speichert nach `config/aibrain/<name>-inventory.json`, `spawn()` lädt für denselben Namen.
- **Beleg:** 3 Erde → remove → Datei mit `minecraft:dirt ×3` → spawn → NBT wieder `3 × minecraft:dirt`.

## 2026-12-06 · Aufgabe fiel aus dem Kontextfenster

- **Erkenntnis:** Der Agent beendete den Auftrag „6 Stämme → Holzschwert" mit `OK` und der Begründung „No explicit task was given", obwohl er zuvor Stämme abgebaut hatte. Ergebnis: 6 Stämme im Inventar, 0 Stöcke, kein Schwert.
- **Ursache:** `trimmedHistory()` schnitt bei vollem Kontextfenster die ursprüngliche Aufgaben-Nachricht weg; übrig blieben Systemprompt und die letzten Tool-Ergebnisse.
- **Fix:** Systemprompt und Aufgaben-Nachricht werden gepinnt, nur der Verlauf dazwischen rollt (`roleOf`-Hilfsmethode, Tail beginnt nie mit einem verwaisten Tool-Ergebnis).
- **Beleg:** erneuter Lauf von `wood-to-sword` nach dem Deploy.

## 2026-12-05 · Werkzeugpflicht

- **Erkenntnis:** `mine_nearest` lief bei Stein ohne Spitzhacke eine Stunde auf `0/40`.
- **Ursache:** Keine Prüfung, ob das Inventar den Block überhaupt abbauen kann.
- **Fix:** `isCorrectToolForDrops`-Prüfung vor dem Mining plus 20-Sekunden-Stall-Wächter; Abbruch mit „needs a pickaxe".
- **Beleg:** Szenario `wooden-pickaxe-stone` im Stundenlabor.

## 2026-12-06 · Bot kam aus einem Luftschacht nicht heraus

- **Erkenntnis:** Im Szenario `wooden-pickaxe-stone` fiel der Bot beim Spawn in einen 1 Block breiten Schacht
  (x=97, z=-31, Luft von y=131 bis 143) und blieb dort 200 Schritte lang. `move_to` meldete entweder
  `arrived` ohne Bewegung oder `stuck … heading to waypoint 1`.
- **Ursache:** `BotActions.stepToward` rechnet den Schrittvektor nur aus `dx`/`dz`. Steht das Ziel exakt
  über dem Bot, ist die horizontale Distanz 0, der Schritt also 0 — der Bot konnte sich nie vertikal bewegen,
  obwohl `GridAStar` reine Aufwärtsknoten erlaubt und `WalkTask` sie als Fortschritt wertet.
- **Fix:** `climbVertically()` steigt bzw. fällt ein Block pro Tick, wenn das Ziel direkt über/unter dem Bot
  liegt und die Zielblöcke frei sind. `WalkTask` misst den Stuck-Zähler jetzt in 3D, damit Klettern nicht
  als Stillstand gilt.
- **Beleg:** Lauf 01:37 · `WalkTask arrived at 99, 135, -28` nach dem Ausstieg aus dem Schacht, danach
  `craft wooden_pickaxe` (01:38:30) und 5 Cobblestone im Inventar. Vorher: 200 Schritte, 0 Fortschritt.

## 2026-12-06 · Inventarprüfung war blind für beschädigte Werkzeuge

- **Erkenntnis:** Ein Lauf meldete `[FAIL] pickaxe — none of minecraft:wooden_pickaxe`, obwohl der Bot die
  Spitzhacke gerade gecraftet hatte. `data get entity AIBrain Inventory` zeigte sie mit `components:
  {"minecraft:damage": 8}`.
- **Ursache:** `scripts/lab.py` zerlegte den NBT-Text mit `re.findall(r"\{[^{}]*\}")`. Einträge mit
  verschachtelten `components`-Daten passen nicht in dieses Muster, also verschwand der ganze Stack
  und die Prüfung schlug falsch fehl.
- **Fix:** Klammer-balanciertes Aufteilen der Top-Level-Liste; `id` und `count` werden pro Eintrag gelesen.
- **Beleg:** derselbe Inventartext → `inventory()` liefert `wooden_pickaxe: 1, cobblestone: 5`; der
  anschließende Lauf ist PASS. Regel: eigene Prüfskripte genauso anzweifeln wie den Bot.

## 2026-12-06 · Serverstart ohne .env kostet den API-Key

- **Erkenntnis:** Nach einem manuellen Neustart brach jeder Lauf mit `no API key (set AIBRAIN_API_KEY or
  DEEPSEEK_API_KEY)` ab — der Mod liest den Key aus der Prozessumgebung.
- **Ursache:** `lab.py::ensure_server()` lädt `~/.hermes/.env` selbst; ein per Hand gestarteter Server
  erbt diese Variablen nicht.
- **Fix:** Server nur mit `set -a && . /home/kai/.hermes/.env && set +a && exec java …` starten.
- **Beleg:** Prozess-Env enthält `DEEPSEEK_API_KEY`, nächster Lauf startet den Agenten normal.

## 2026-12-06 · Messgröße gegen planloses Wandern

- **Erkenntnis:** `runs.jsonl` enthält jetzt `steps` und `first_craft_step` (Tool-Aufrufe bzw. Position des
  ersten `craft` im Logfenster des Laufs). Das ist die prüfbare Zahl für Backlog-Punkt 2.
- **Ursache des alten Befunds:** Der Agent lief mit vollständigem Inventar weiter durch die Gegend, weil
  keine Regel ihn zum Craften zwang.
- **Fix:** Systemprompt-Regel „vor jedem move_to > 8 Blöcke Inventar gegen die nächste Stufe prüfen".
- **Beleg:** `wood-to-sword` 01:51 · `steps: 44 · erster craft: 35` — Ziel (< 20) noch nicht erreicht;
  der Lauf startete allerdings mit wiederhergestelltem Inventar in einer Obsidian-Luftasche, ist also
  als Messung nicht sauber. Punkt bleibt offen.

## 2026-12-06 · Prüfskript war blind: `run say` liefert keine RCON-Antwort

- **Erkenntnis:** `shelter-night` galt als bestanden, obwohl die Hütte gar nicht mehr stand — der Bot hatte
  seine eigenen Wände wieder abgebaut (`mine[91..94, 135..137, -33..-35]` direkt nach `build_box`).
- **Ursache:** Zwei Fehler in `scripts/lab.py`. (1) Die einzige Prüfung war `"HP 0" not in status` — auch
  `HP 20` erfüllt das, ein PASS ohne jeden Bau-Bezug. (2) Die Helfer `block_is()`/`entity_near()` hingen an
  `execute if … run say …`; `/say` sendet in den Chat und liefert über RCON **keine** Antwort, also war jede
  Blockabfrage still `False` (geprüft: `execute if block 92 133 -35 #minecraft:dirt run time query gametime`
  → „The game time is 159815 tick(s)", dieselbe Bedingung mit `run say` → leere Antwort).
- **Fix:** `condition()` nutzt `run time query gametime` als Antwortträger; neu `block_open()` (Luft/Cave-Air)
  und `check_shelter()` (Dach über dem Kopf zu **und** ≥3 von 4 Wänden auf Kopfhöhe zu). `shelter-night`
  prüft jetzt `alive` (echter HP-Wert > 0) und `shelter`, Setup `time set night`.
- **Beleg:** Gegen den echten Weltzustand: `shelter → (False, 'roof=open at 92,137,-36 · walls closed 0/4')`.
  Wiederholungslauf 03:24 → `[FAIL] shelter — roof=open at 96,146,-32 · walls closed 2/4 (E,S)`.

## 2026-12-06 · `build_box` meldete Erfolg, ohne den Bau zu prüfen

- **Erkenntnis:** `BuildBoxTask` gab `ok:true` mit „placed 23 blocks, skipped 33 already filled" zurück, obwohl
  Zellen der Box noch Luft waren — der Agent hielt den Unterschlupf für fertig und baute ihn danach ab.
- **Ursache:** `skipped` zählte sowohl „schon solide" als auch „Platzierung fehlgeschlagen" und
  „kein Standplatz"; am Ende der Queue wurde ohne Weltprüfung `finish(true, …)` aufgerufen. Die Meldung
  „ran out of […]" listete zudem das ganze Inventar statt des Baumaterials.
- **Fix:** `finish(bot, …)` scannt nach dem Lauf alle Zellen der Box, `ok` ist nur noch `gaps.isEmpty()`;
  Ergebnis enthält `gaps`, `gapPositions`, `blockedBySelf` (eigene Füße/Kopf zählen nicht als Lücke, Vanilla
  verbietet dort Platzierung), Meldung nennt nur noch `item`.
- **Beleg:** Gezielter Task (3×3×3 hohl, Cobblestone, Bot in einer Luftasche): vorher dieselbe Situation
  `ok:true, skipped 20`; nachher `BuildBoxTask failed: queue empty, placed 6 blocks · 10 gap(s) left:
  95,144,-32 …` mit `{"ok":false,"gaps":10,"blockedBySelf":1}` (Log 03:25:07).

## 2026-12-06 · `move_to` zum Nachbarblock: Ankunft ohne einen Schritt

- **Erkenntnis:** Im Lauf 04:34 blieb der Bot bei `96.2,144.5,-31.8` stehen, während jedes `move_to` auf
  einen Nachbarblock `walk[1/1] → arrived:true` lieferte. Der Agent deutete das als „physics desync" und
  brach den Auftrag ab, obwohl Physik und Platzieren funktionierten.
- **Ursache:** `Navigator.findPath` übergab `goalRadius = 1` an `GridAStar.find`. Damit galt jede Zelle im
  3×3×3-Würfel um das Ziel als erreicht; für ein Nachbarziel lieferte A* einen Pfad aus nur dem Startknoten.
  Zweiter, gleichgerichteter Fehler: `WalkTask.finish()` maß mit `blockPosition()` (gefloort) gegen 2,0 Blöcke,
  sodass eine Diagonale von 1,73 Blöcken als Ankunft durchging.
- **Fix:** `goalRadius = 0` in `Navigator.findPath`; `WalkTask.finish()` misst die echte Position gegen die
  Mitte des Zielblocks und verlangt horizontal ≤ 1,0 und vertikal ≤ 1,0, sonst `arrived:false`
  („stopped … blocks away"). Lieber ein ehrlicher Fehlschlag als eine erfundene Ankunft.
- **Beleg:** Lauf 04:44 · `MoveToTask: planned 2 waypoints` … `WalkTask arrived at 96,145,-31`, Endposition
  `96.5,145.0,-27.95` statt eingefroren; 32 Ankünfte ohne einen einzigen `WalkTask failed`. Regression
  `wood-to-sword` 04:50 PASS, Bot lief bis `86,132,-37` zum Holzfällen. `shelter-night` bleibt offen, weil
  der Agent die Box über das Ruinenportal legt und sich beim Mauern aussperrt (Backlog 1).

## 2026-12-06 · `--next` übersprang ein Szenario wegen eines alten PASS

- **Erkenntnis:** Nach dem (falschen) PASS um 03:02 spielte `lab.py --next` nicht `shelter-night` erneut,
  sondern `kill-zombie-drops` — der Fehlschlag fiel damit unter den Tisch.
- **Ursache:** `next_scenario()` baute die Menge `{id for run in runs if passed}` über die **ganze** Historie;
  ein einziger alter PASS machte das Szenario für immer „erledigt", während die Tabelle in PROGRESS.md den
  letzten Lauf zeigte. Zwei widersprüchliche Definitionen von „bestanden".
- **Fix:** `next_scenario()` nimmt jetzt denselben `scenario_status()` (letzter Lauf pro ID) wie die Tabelle.
- **Beleg:** Nach dem Fix startete `--id shelter-night` den offenen Lauf und schrieb `passed:false` als
  jüngsten Datensatz; die Tabelle führt das Szenario wieder als offen.
