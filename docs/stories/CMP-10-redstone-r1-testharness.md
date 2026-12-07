# CMP-10 · Redstone R1 und Schaltungs-Testharness (Fundament für R2–R8)

| Feld | Wert |
|---|---|
| **Epic** | CMP – Spielfähigkeiten (Companion) |
| **Priorität** | P2 |
| **Horizont** | H3 (S4, R1; Harness gilt für R1–R8) |
| **Aufwand** | L (Harness M, Bot-Bau M) |
| **Abhängig von** | TOK-2 (Makro-Skill-Rahmen; `obtain_item` für Redstone-Teile), TOK-3 (Reflexe); P1-5 (reproduzierbare Laborwelt) hilfreich, nicht zwingend |
| **Quelle** | CURRICULUM S4 (Grundfakten, Stufen, „So baut der Bot eine Schaltung", Bausteinbibliothek, automatischer Schaltungstest), VISION §2 („in allen 4 Richtungen"), TODO P2 „Redstone" |
| **Status** | offen |

## User Story
Als Spieler möchte ich sagen „bau mir einen Lichtschalter" oder „mach eine Tür mit Druckplatte". Als Entwickler möchte ich jede Schaltung automatisch per Wahrheitstabelle in allen vier Richtungen prüfen können. So baut der Companion Redstone wie Elektronik aus geprüften Bausteinen, und R2–R8 setzen später auf demselben Harness auf.

## Ausgangslage (Ist-Zustand)
- `place_block` (`CoreTools.placeTool()`, `bot/tasks/PlaceBlockTask.java`) kennt keine Ausrichtung. Die `facing`-Eigenschaft ergibt sich aus der zufälligen Blickrichtung (CURRICULUM S4, Schritt 4 warnt genau davor). Wand- oder Bodenmontage (Hebel, Knopf, Fackel) lässt sich nicht wählen.
- `use_block` schaltet Hebel und Knöpfe um. Es gibt keine Rückmeldung zur Signalstärke.
- Es gibt keine Schaltungsbibliothek, kein Testskript mit `tick freeze/step` und keine Rotation.
- `guides/redstone/` enthält die Wiki-Texte zu Redstone, Kolben, Beobachter und Schaltungen.

## Ziel (Soll-Zustand)
1. **Schaltungsformat** (JSON) mit relativen Koordinaten, Eingängen, Ausgängen und Wahrheitstabelle. Das Mod (Bot baut) und das Python-Harness (RCON prüft) lesen dieselben Dateien.
2. **Harness** `scripts/circuit_harness.py`: baut Referenzschaltungen per `setblock` in 4 Richtungen und prüft sie im eingefrorenen Takt. Es prüft auch vom Bot gebaute Schaltungen, ohne an ihnen etwas zu verändern.
3. **Makro-Skill `build_circuit`** (TOK-2): Der Bot baut eine Bibliotheksschaltung in gewünschter Richtung, setzt jeden Block mit kontrollierter Ausrichtung und prüft `facing` nach jedem gerichteten Block.
4. **R1-Bibliothek** mit 8 geprüften Bausteinen.

## Umsetzung
**Schritt 0 · Gemeinsame Infrastruktur:** wie in `CMP-5-stripmining-baumfarm.md`, Schritt 0.

**Schritt 1 · Schaltungsformat** `src/main/resources/aibrain/circuits/<id>.json` (im Jar, das Harness liest denselben Pfad aus dem Repo):
```json
{
  "id": "r1_not_torch", "level": "R1", "title": "Fackel-Inverter (NOT)",
  "frame": "Lokales Koordinatensystem: +x = Signalrichtung (vorwärts), +y = oben, +z = rechts. facing='east' ist die Grundausrichtung.",
  "size": [4, 2, 1],
  "blocks": [
    {"pos": [0,0,0], "block": "minecraft:lever", "state": {"face": "floor", "facing": "east", "powered": "false"}, "role": "input:A"},
    {"pos": [1,0,0], "block": "minecraft:redstone_wire"},
    {"pos": [2,0,0], "block": "minecraft:stone"},
    {"pos": [3,0,0], "block": "minecraft:redstone_wall_torch", "state": {"facing": "east"}},
    {"pos": [3,1,0], "block": "minecraft:redstone_lamp", "role": "output:Q"}
  ],
  "support": "Alle Blöcke stehen auf einer Bodenschicht y=-1 aus minecraft:stone (vom Harness gesetzt, vom Bot erwartet).",
  "inputs":  {"A": {"pos": [0,0,0], "drive": ["block", "use"]}},
  "outputs": {"Q": {"pos": [3,1,0], "probe": "minecraft:redstone_lamp[lit=true]"}},
  "truth_table": [ {"in": {"A": 0}, "out": {"Q": 1}}, {"in": {"A": 1}, "out": {"Q": 0}} ],
  "settle_gt": 4,
  "timing": [ {"after_input": "A:0->1", "output": "Q", "changes_at_gt": 2, "tolerance_gt": 1} ]
}
```
- `drive: "block"` heißt: Das Harness ersetzt die Eingangszelle durch `minecraft:redstone_block` (an) bzw. die Ruhestellung des Eingangs (aus). Das ist nur gültig, wenn der Block unter dem Eingang nichts versorgt, was nur ein Hebel (stark geladener Block) versorgen würde. Das Harness prüft diese Regel beim Laden (`validate()`).
- `drive: "use"` heißt: Das Harness schaltet den echten Hebel über `/aibrain tool use_block {"x":..,"y":..,"z":..}` (Spieleraktion, siehe Schritt 4). Ausgänge liest es danach rein vanilla.
- `probe` ist ein Blockzustand für `execute if block`. Alternativ `{"comparator_signal": n}` → `data get block x y z OutputSignal`.

**Schritt 2 · Rotation** (Python `scripts/circuit_rotate.py` und Java `bot/redstone/CircuitRotation.java`, gleiches Verhalten, gemeinsamer Testvektor `scripts/testdata/circuit_rotation.json`):
- Positionen: east = (x,z), south = (−z,x), west = (−x,−z), north = (z,−x), jeweils relativ zum Ursprung.
- Zustände: `facing` und `horizontal_facing` drehen im Uhrzeigersinn E→S→W→N. `axis` tauscht x↔z bei S/N. `rotation` (0–15, Schilder/Köpfe) +4 je Vierteldrehung. Redstone-Staub `north/east/south/west` rotieren mit. `face` (floor/wall/ceiling) bleibt.
- Unbekannte gerichtete Eigenschaften erzeugen einen Fehler, kein stilles Ignorieren.

**Schritt 3 · Harness `scripts/circuit_harness.py`**
```
python3 scripts/circuit_harness.py validate r1_not_torch               # Format + drive-Regel
python3 scripts/circuit_harness.py reference r1_not_torch --at 200 100 200 --all-facings
python3 scripts/circuit_harness.py verify r1_not_torch --at X Y Z --facing south --drive use
python3 scripts/circuit_harness.py reference --level R1 --all-facings   # alle R1-Bausteine
```
Ablauf `reference` je Richtung:
1. `forceload add` auf den Testbereich (Größe + 2 Rand), Fläche mit `fill … minecraft:air` leeren, Bodenschicht `stone`.
2. `tick freeze`.
3. Blöcke in Reihenfolge per `setblock x y z <block>[state] strict` setzen. `strict` verhindert Updates und erzwingt die Ausgangslage (?: `strict` ist ab 1.21.2 verfügbar). Danach `tick step 2`.
4. Je Zeile der Wahrheitstabelle: Eingänge setzen (`block`-Modus mit `setblock … replace`, mit Updates), dann `tick step <settle_gt>` und warten, bis `tick query` keine offenen Schritte mehr meldet (?). Danach jeden Ausgang per `execute if block x y z <probe>` prüfen (Feedback-Trick wie `lab.condition()`: `run time query gametime`).
5. Zeitverhalten (`timing`): Schritte von je `tick step 1`, nach jedem Schritt messen, `changes_at_gt` ± Toleranz prüfen.
6. `tick unfreeze`, `forceload remove`, Fläche leeren.
7. Ausgabe: JSON-Zeile pro Richtung `{"id":..,"facing":"south","rows":[{"in":{"A":1},"want":{"Q":0},"got":{"Q":0},"ok":true}],"timing_ok":true,"ok":true}`, angehängt an `state/circuits.jsonl`. Exit-Code 0 nur bei allen 4 Richtungen ok.
`verify` macht dasselbe ab Schritt 2 an einer vorhandenen (vom Bot gebauten) Schaltung, ohne Blöcke zu setzen. Vorher vergleicht es jede Zelle mit der rotierten Spezifikation (`execute if block` je Zelle mit Zustand, **ohne** `powered`/`lit`/`power`-Eigenschaften, die sich durch Betrieb ändern). Abweichungen kommen als `layout_diff`.

**Schritt 4 · Ausrichtung beim Platzieren**
- `place_block` bekommt optional `facing` (north|east|south|west|up|down) und `attach` (floor|wall|ceiling).
- Neue Klasse `bot/redstone/PlacementOrientation.java`: `static Placement plan(Block block, Direction facing, String attach, BlockPos target)` liefert Yaw/Pitch und die Stützfläche (Nachbarblock + Klickseite). Regeltabelle als Konstante, je Blocktyp aus Vanilla `getStateForPlacement` abgeleitet (?: jede Zeile im Live-Test gegen 26.3 bestätigen):
  - Verstärker, Komparator: Zustand `facing` = Gegenrichtung der Blickrichtung → Blick = Gegenrichtung von `facing`.
  - Kolben, klebriger Kolben, Spender, Werfer: `facing` = Gegenrichtung der nächsten Blickrichtung inkl. oben/unten.
  - Beobachter: `facing` = Blickrichtung (?).
  - Wandfackel, Wandknopf, Wandhebel: Stützblock = Zelle gegenüber `facing`, Klick auf deren Seite `facing`.
  - Bodenhebel/-knopf: Klick auf die Oberseite des Blocks darunter, Blick bestimmt `facing`.
- `PlaceBlockTask` setzt vor dem Klick `bot.setYRot/setXRot` aus dem Plan und prüft danach den Zustand. Bei falschem `facing` baut er ab, legt neu und versucht es höchstens zweimal, sonst `ok:false, error:"orientation"`.
- Neues sofortiges Tool `redstone_probe(x,y,z)` liefert `{"block":"minecraft:redstone_wire","power":7}` bzw. `lit`/`powered`/`extended`. Das entspricht dem, was ein Spieler sieht (Staubhelligkeit, Lampe an).

**Schritt 5 · Makro-Skill `build_circuit`** (`bot/tasks/BuildCircuitTask.java`, Tool in `agent/tools/RedstoneTools.java`)
```json
{"name":"build_circuit","parameters":{"type":"object","properties":{
  "id":{"type":"string","description":"Baustein-ID aus der Bibliothek, z. B. r1_not_torch"},
  "x":{"type":"integer"},"y":{"type":"integer"},"z":{"type":"integer"},
  "facing":{"type":"string","description":"north|east|south|west (Signalrichtung)"},
  "self_test":{"type":"boolean","description":"nach dem Bau Hebel umlegen und Ausgang beobachten, Default true"}},
 "required":["id","x","y","z","facing"],"additionalProperties":false}}
```
- Materialliste aus der Spezifikation (inkl. Bodenschicht) gegen das Inventar prüfen, sonst `stopped:"missing"` mit Liste (TOK-2 `obtain_item`).
- Bauraum prüfen: Alle Zellen sind Luft oder ersetzbar, sonst `stopped:"occupied"` mit Zellen (keine Spielerbauten abreißen).
- Bauen in Reihenfolge Boden → Stützblöcke → Bauteile ohne Ausrichtung → gerichtete Bauteile → Staub zuletzt (Staub verbindet sich sonst falsch).
- Selbsttest (Spielerverhalten): je Wahrheitstabellen-Zeile Eingangshebel per `use_block` setzen, 10 Ticks warten, Ausgänge mit `redstone_probe` lesen. Hebel wieder in Ausgangslage.
- Gebaute Schaltung als Wegpunkt/Gedächtnis `circuit.<id>.<x>_<y>_<z>` mit Richtung speichern.

Rückgabe:
```json
{"ok":true,"id":"r1_not_torch","facing":"south","origin":[10,64,10],"placed":6,"orientation_fixes":1,
 "self_test":{"rows":2,"passed":2,"detail":[{"in":{"A":0},"out":{"Q":1}},{"in":{"A":1},"out":{"Q":0}}]},"stopped":"done"}
```

**Schritt 6 · R1-Bibliothek** (jede Datei mit Wahrheitstabelle, bestanden in 4 Richtungen per `reference`):
`r1_wire_lamp` (Hebel → Staub → Lampe), `r1_button_door` (Knopf → Eisentür, `timing`: Tür offen 20 gt (Steinknopf) (?)), `r1_plate_door` (Druckplatte → Tür; Eingang wird im Harness durch ein per `summon minecraft:item` auf die Platte gelegtes Item ausgelöst, Modus `entity` (?)), `r1_not_torch`, `r1_repeater_diode` (Rückrichtung bleibt aus), `r1_repeater_delay_4` (`timing` 4 gt), `r1_or_2` (zwei Hebel, ein Staubknoten), `r1_signal_decay_15` (15 Staub erreichen die Lampe, der 16. nicht).

**Schritt 7 · Prompt und Wissen:** Kurzbeschreibung der Bibliothek in `systemPrompt()` nur als Liste von IDs + Titel (Kosten!). Details liefert ein neues sofortiges Tool `circuit_info(id)`, das die JSON-Spezifikation zurückgibt.

## Akzeptanzkriterien
- [ ] AC1 Harness: `python3 scripts/circuit_harness.py reference --level R1 --all-facings` endet mit Exit 0. `state/circuits.jsonl` enthält 8 × 4 Zeilen mit `"ok":true`.
- [ ] AC2 Harness erkennt Fehler: Eine absichtlich kaputte Spezifikation `r1_not_torch_broken` (Fackel falsch ausgerichtet) liefert Exit ≠ 0 und `got ≠ want` in mindestens einer Zeile. Wird die Datei per Umgebungsvariable `CIRCUITS_EXTRA` geladen, bleibt sie aus dem Jar draußen.
- [ ] AC3 Bot baut: Labor `redstone-not-4dir` (der Bot baut `r1_not_torch` in allen 4 Richtungen an 4 vorgegebenen Orten). Danach liefert `circuit_harness.py verify … --drive use` für alle 4 Exit 0 mit leerem `layout_diff`.
- [ ] AC4 Ausrichtung: Für jeden Blocktyp der Tabelle (Verstärker, Komparator, Kolben, Beobachter, Wandfackel, Hebel Wand/Boden) setzt `/aibrain tool place_block {…,"facing":F}` in allen 4 (bzw. 6) Richtungen den Zustand korrekt. Geprüft per `execute if block x y z <block>[facing=F]`, 100 % in einer Testmatrix `scripts/test_placement_matrix.py`.
- [ ] AC5 Lichtschalter per Sprache: Labor `redstone-light-switch`, Aufgabe „bau einen Lichtschalter mit Hebel und Lampe". `verify r1_wire_lamp` an der vom Bot gemeldeten Position (die Position kommt aus dem Gedächtnis-Eintrag `circuit.*` per Datei, nicht aus der Antwort) besteht. Alternativ sucht das Harness im Radius 8 nach `minecraft:lever` + `minecraft:redstone_lamp` und prüft beide Zustände.
- [ ] AC6 Selbsttest stimmt mit Harness überein: Für AC3 ist `self_test.passed == rows` und deckt sich mit dem Harness-Ergebnis (sonst Fehlerbericht als LEARNING).

## Testplan
- **Unit:** `scripts/test_circuit_rotate.py` und `src/test/java/gg/kai/aibrain/bot/redstone/CircuitRotationTest.java` gegen denselben Vektor. `scripts/test_circuit_harness.py` mit einem Fake-RCON (Antworten aus einer Tabelle) für Ablauf, Freeze/Unfreeze in `finally` und Exit-Codes. `PlacementOrientationTest.java` (Tabelle).
- **Live ohne LLM:** `circuit_harness.py reference` (reiner RCON-Test, Bot nicht nötig). Danach `/aibrain tool build_circuit {"id":"r1_not_torch","x":..,"y":..,"z":..,"facing":"west"}` und `verify`.
- **Labor:**
```python
{"id": "redstone-not-4dir", "title": "NOT-Gatter in 4 Richtungen bauen",
 "goal": "Bausteinbibliothek, Ausrichtung, Harness-Abnahme.",
 "task": "Use build_circuit with id=r1_not_torch four times: at {x} {y} {z}+6 facing east, "
         "at {x}+8 {y} {z}+6 facing south, at {x}+16 {y} {z}+6 facing west, at {x}+24 {y} {z}+6 facing north.",
 "setup": ["execute at AIBrain run fill ~-2 ~-1 ~ ~30 ~-1 ~14 minecraft:stone",
           "execute at AIBrain run fill ~-2 ~ ~ ~30 ~4 ~14 minecraft:air"],
 "start_inventory": {"minecraft:lever": 4, "minecraft:redstone": 16, "minecraft:redstone_torch": 4,
                     "minecraft:redstone_lamp": 4, "minecraft:stone": 32},
 "checks": [("harness", check_circuits_verified("r1_not_torch",
            [("east", 0, 6), ("south", 8, 6), ("west", 16, 6), ("north", 24, 6)]))],
 "timeout": 1200}
```
  `fill_placeholders()` muss dafür Ausdrücke wie `{x}+8` auswerten (kleine Erweiterung: Regex `\{([xyz])\}([+-]\d+)?`). `check_circuits_verified` ruft `circuit_harness.verify()` als Python-Funktion mit `_START_POS` als Basis auf.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Bibliothek geprüfter Bausteine + deterministischer `build_circuit` + RCON-Harness | Komplexität entsteht durch Zusammensetzen (CURRICULUM), jede Schaltung ist reproduzierbar belegt | Bibliothekspflege, Rotationstabelle | Standard für R1–R8 |
| B LLM entwirft frei Block für Block | Kreativ | Ausrichtung, Update-Reihenfolge und Übersprechen gehen erfahrungsgemäß schief; nicht prüfbar ohne Harness | Nur mit Harness als Feedback, ab R4 als Entwurfshilfe |
| C Vanilla `/test` und Testblöcke (1.21.5) statt eigenem Harness | Offizielle Infrastruktur, Regression in der Welt | Struktur-Dateien statt JSON, schwerer aus dem Bot heraus zu nutzen, API jung (?) | Später als Regressionsschicht (CURRICULUM S4 Schritt 5) |
| D Harness über Mod-Befehl statt RCON | Schneller | Nicht unabhängig von der Mod-Logik | Nie für Abnahme |

**Was wäre, wenn …**
- … `tick freeze` im Laborserver andere Labor-Läufe stört (Bot steht still) → Das Harness nimmt `state/lab.lock` wie `lab.py` und hebt den Freeze in `finally` auf. Stirbt der Prozess hart, bleibt der Server eingefroren. Deshalb gibt es `circuit_harness.py unfreeze` als Notfallbefehl, und `lab.py` sendet vor jedem Lauf `tick unfreeze`.
- … eine Schaltung in einer Richtung anders reagiert (Update-Reihenfolge, Java) → Das ist ein echter Befund. Die Bibliothek markiert sie mit `"directional": ["east","west"]`, und `build_circuit` verweigert andere Richtungen. Es kommt ein LEARNINGS-Eintrag.
- … die Fläche über eine Chunk-Grenze geht → Das Harness verschiebt den Referenz-Ursprung in einen Chunk (`size` ≤ 16) bzw. lädt alle Chunks per `forceload` (CURRICULUM: Chunk-Grenzen frieren Teile ein).
- … `drive:"block"` am Eingang nicht gleichwertig zum Hebel ist (stark geladener Stützblock versorgt Staub) → `validate()` lehnt die Spezifikation ab. Der Autor nutzt dann `drive:["use"]`.
- … der Bot mitten im Bau keine Lampe mehr hat → `stopped:"missing"` vor dem ersten Block, nie Halbbauten (Materialprüfung zuerst).
- … eine Fackel ausbrennt (> 8 Wechsel in 60 gt) → Das Harness wartet zwischen Tabellenzeilen ≥ 2 gt und begrenzt Wechsel. Ein Burnout ist ein Befund im Ergebnis (`burnout:true`).

## Risiken und offene Fragen
- `setblock … strict`, Polling von `tick step`-Ende (`tick query`) und die Platzierungsregeln je Block in 26.3 (?).
- Druckplatten-Eingänge lassen sich ohne Entity schwer auslösen (?), eventuell Item mit `summon item` als Test-Setup.
- Offene Entscheidung: Bibliothek im Jar (fest) oder zusätzlich `config/aibrain/circuits/` für eigene Bausteine des Bots (Schritt „Merken" aus CURRICULUM S4)? Empfehlung: beides, eigene nur nach bestandenem `verify`.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
