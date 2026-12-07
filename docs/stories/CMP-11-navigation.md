# CMP-11 · Navigation: Wegpunkte, Rückweg, Nether-Wege 1:8, Portale verknüpfen, Strukturen finden

| Feld | Wert |
|---|---|
| **Epic** | CMP – Spielfähigkeiten (Companion) |
| **Priorität** | P1 (Phase A), P2 (Phase B) |
| **Horizont** | H2 (S5) |
| **Aufwand** | L (Phase A: M, Phase B: M) |
| **Abhängig von** | Phase A: CMP-2 (`CompanionMemory`, Wegpunkte), TOK-2 (Makro-Skill-Rahmen), TOK-3 (Reflexe unterwegs). Phase B: zusätzlich CMP-12 (`build_portal`, sicheres `enter_portal`), CMP-8 Schritt 1 (`use_item` für Enderaugen). **Liefert** `WaypointStore` für CMP-6, CMP-12 |
| **Quelle** | CURRICULUM S5 (Wegpunkte, Nether 1:8, Strukturen, Rückweg; Prüfung „findet Struktur und kehrt zurück", „Portalverknüpfung ≈ ÷8"), S1 (Fackeln links), VISION C1 (merkt sich Basis und Wegpunkte), TODO P2 „Karten/Koordinaten", KNOWN_ISSUES #8 |
| **Status** | offen |

## User Story
Als Spieler möchte ich sagen „merk dir das hier als Basis", „lauf zur Mine", „komm nach Hause" oder „such die Festung". Der Companion soll Orte über Neustarts hinweg kennen, weite Wege selbst in Etappen zurücklegen, im Nether die 1:8-Abkürzung nutzen und Strukturen wie ein Spieler finden, ohne `/locate`.

## Ausgangslage (Ist-Zustand)
- `move_to` (`CoreTools.moveTool()` → `MoveToTask`) plant höchstens `Navigator.MAX_RANGE = 128` Blöcke. Weite Wege muss das LLM selbst in Etappen zerlegen, mit Rechenfehlern (siehe Kommentar in `lab.fill_placeholders`).
- `remember`/`recall` (`memory/MemoryStore.java`) speichern freie Schlüssel/Wert-Strings, maximal 200, ohne Dimension, Typ oder Distanzberechnung.
- `find_entities` meldet entfernte Ziele mit Kompassrichtung (`CoreTools.compass()`), das ist wiederverwendbar.
- `enter_portal` (`bot/tasks/EnterPortalTask.java`) teleportiert nach 80 Ticks selbst und baut im Nether eine Obsidian-Plattform plus Portalblöcke **ohne Rahmen** bei ⌊x/8⌋, ⌊z/8⌋ (`forceTravel`). Es gibt keine Verknüpfung mit vorhandenen Portalen. Die Ablösung erfolgt in CMP-12.
- Es gibt keine Struktursuche und keine Spur für den Rückweg.

## Ziel (Soll-Zustand)
- **Phase A:** persistente Wegpunkte mit Dimension und Typ, Makro-Skill `go_to` für beliebig weite Wege (Etappen, Fallback Spur rückwärts), automatische Spur (Breadcrumbs) und „nach Hause".
- **Phase B:** Nether-Routen (1:8), Portalpaare verknüpfen und prüfen, Festung per Enderaugen-Triangulation, Dorf per Erkundungsspirale.

## Umsetzung
**Schritt 0 · Gemeinsame Infrastruktur:** wie in `CMP-5-stripmining-baumfarm.md`, Schritt 0.

### Phase A

**Schritt A1 · `memory/WaypointStore.java` als dünne Fassade über CMP-2.** Die Wegpunkte selbst speichert `CompanionMemory` aus CMP-2 (`addWaypoint(name, kind, dim, pos, by, note)`). `WaypointStore` ergänzt nur Abfragen (`list`, `nearest`, `remove`), das Feld `linked` und die Typen `bed|portal|mine|farm|structure|death`, falls sie in CMP-2s `WaypointKind` fehlen. Ist CMP-2 noch nicht umgesetzt, gilt übergangsweise die eigene Datei `config/aibrain/waypoints.json` im folgenden Format. CMP-2 übernimmt sie dann per Migration (Abstimmung mit CMP-2 nötig (?)):
```json
{"version":1,"waypoints":[
 {"name":"home","kind":"base","dimension":"minecraft:overworld","x":100,"y":64,"z":-20,
  "created":"2026-12-07T10:00:00Z","note":"Haus mit Truhen","linked":null,"owner":"AIBrain"}]}
```
- `kind` ∈ `base|bed|portal|mine|farm|structure|poi|death`. Namen sind eindeutig, Kleinschreibung, `[a-z0-9_-]{1,32}`.
- API: `put(Waypoint)`, `get(name)`, `list(kind, dimension)`, `remove(name)`, `nearest(kind, dimension, BlockPos)`. Atomar schreiben (Temp-Datei + `Files.move`).
- Migration: Schlüssel `waypoint.<name>` aus `MemoryStore` (CMP-6-Fallback) werden beim ersten Laden übernommen.
- Todesort: `BotManager.onBotDied` schreibt `death` (immer nur der letzte).

**Schritt A2 · Tools** in `agent/tools/NavigationTools.java`:
```json
{"name":"waypoint_set","parameters":{"type":"object","properties":{
  "name":{"type":"string"},"kind":{"type":"string"},
  "x":{"type":"integer"},"y":{"type":"integer"},"z":{"type":"integer"},"note":{"type":"string"}},
 "required":["name"],"additionalProperties":false}}
```
Ohne Koordinaten gilt die aktuelle Position und Dimension. Rückgabe `{"ok":true,"waypoint":{…}}`.
`waypoint_list(kind?, dimension?)` liefert `{"ok":true,"waypoints":[{"name":"home","kind":"base","dimension":"…","pos":[..],"distance":312.4,"direction":"southwest","same_dimension":true}]}`.
`waypoint_remove(name)`.

**Schritt A3 · Spur `bot/nav/TrailRecorder.java`**
- Läuft im `BotManager.tick` alle 20 Ticks. Hat sich der Bot ≥ 8 Blöcke vom letzten Spurpunkt entfernt, kommt ein Punkt `{dim,x,y,z,tick}` dazu (Ringpuffer 4096).
- Persistiert beim Stoppen des Servers nach `config/aibrain/trail.json`.
- `List<BlockPos> backtrack(BlockPos from, BlockPos to, ResourceKey<Level> dim)` liefert die Spurpunkte rückwärts zwischen dem nächsten Punkt zu `from` und dem nächsten zu `to`.

**Schritt A4 · Makro-Skill `go_to`** (`bot/tasks/TravelTask.java`)
```json
{"name":"go_to","parameters":{"type":"object","properties":{
  "waypoint":{"type":"string","description":"Name; alternativ x/y/z"},
  "x":{"type":"integer"},"y":{"type":"integer"},"z":{"type":"integer"},
  "max_blocks":{"type":"integer","description":"Abbruch über dieser Weglänge, Default 3000"},
  "allow_nether":{"type":"boolean","description":"Phase B: Nether-Route erlauben, Default true"}},
 "required":[],"additionalProperties":false}}
```
Ablauf:
1. Ziel auflösen. Liegt es in einer anderen Dimension: Phase B (Portalroute), sonst `stopped:"other_dimension"`.
2. Etappen: Zwischenziel = Punkt auf der Geraden zum Ziel im Abstand ≤ 96. Die y-Koordinate kommt aus `level.getHeight(MOTION_BLOCKING_NO_LEAVES, x, z)`, sofern der Chunk geladen ist (sonst Ziel-y beibehalten, `MoveToTask` sucht). Jede Etappe ist ein `MoveToTask`.
3. Scheitert eine Etappe (`no path`), wird zuerst um ±30° und ±60° versetzt. Liegt das Ziel auf einer früheren Spur, folgt der Task `TrailRecorder.backtrack` (Spurpunkte als Etappen). Nach 5 Fehlschlägen in Folge: `stopped:"no_route"` mit letzter Position.
4. Unterwegs (Übergangsregel bis TOK-3): Feind ≤ 6 → `stopped:"hostile"`. Nacht und kein Licht ändern nichts.
5. Ankunft, wenn ≤ 3 Blöcke horizontal und ≤ 4 vertikal entfernt.

Rückgabe:
```json
{"ok":true,"arrived":true,"target":"home","final_pos":[100,64,-20],"walked":318.0,"segments":5,
 "detours":1,"used_trail":false,"via_nether":false,"seconds":64,"stopped":"done"}
```

**Schritt A5 · Abkürzung und Rückwegregel**
- `return_home` ist ein Alias, kein eigenes Tool: Der Prompt sagt „go_to waypoint=home".
- Bei untertägigen Makro-Skills (CMP-5) setzt der Task am Start einen Wegpunkt `mine-<datum>`. Die Fackeln-links-Regel bleibt in CMP-5.

### Phase B (nach CMP-12)

**Schritt B1 · Koordinaten-Rechner** `bot/nav/NetherMath.java` (reine Logik): `toNether(x,z) = (floorDiv(x,8), floorDiv(z,8))`, `toOverworld(x,z) = (x*8, z*8)`. Suchradien Java: Nether 16 Blöcke horizontal, Overworld 128 (Wiki, vor Umsetzung gegenprüfen (?)). Sofortiges Tool `nether_coords(x,z,from)`.

**Schritt B2 · Portalpaare.** Wegpunkte `kind=portal` mit `linked`. Makro-Skill `link_portal`:
```json
{"name":"link_portal","parameters":{"type":"object","properties":{
  "portal":{"type":"string","description":"Wegpunkt des vorhandenen Overworld-Portals"},
  "mode":{"type":"string","description":"verify (durchgehen und prüfen) oder build (Gegenportal an exakter Koordinate bauen)"}},
 "required":["portal","mode"],"additionalProperties":false}}
```
- `verify`: durchgehen (`enter_portal`, CMP-12), Ankunftsportal im Nether ermitteln (nächster `nether_portal`-Block ≤ 3), Wegpunkt `<name>-nether` anlegen, `linked` beidseitig setzen. Abweichung `link_error = |ankunft − toNether(portal)|` melden.
- `build`: Ist die Abweichung > 16 (Nether-Suchradius) oder fällt der Rückweg auf ein anderes Overworld-Portal (Rücktest!), baut der Task mit CMP-12 `build_portal` ein Gegenportal exakt an `toNether(portal)` (± Plattform) und prüft per Hin- und Rückweg erneut.

**Schritt B3 · Nether-Route in `TravelTask`:** Ist das Ziel in der Overworld > 600 Blöcke entfernt und gibt es Portalpaare P (nahe Start) und Q (nahe Ziel), dann gilt: Kosten Overworld = Distanz; Nether-Kosten = d(Start,P) + d(Pn,Qn) + d(Q,Ziel) + 2×60 (Portalzeit + Sicherheitsaufschlag). Der günstigere Weg gewinnt. Im Nether gelten die Lava-Regeln aus CMP-12. Ein Highway-Bau ist **nicht** Teil dieser Story (Folgestory).

**Schritt B4 · Makro-Skill `locate_stronghold`** (`bot/tasks/EyeTriangulationTask.java`):
- Braucht ≥ 2 Enderaugen (sonst `stopped:"missing"`).
- Wurf 1 am Startpunkt: `ItemUse.useInAir(bot, ender_eye, …)` (CMP-8). Die Flugbahn des `EyeOfEnder`-Entity wird beobachtet (Position bei Tick 0 und Tick 20 → Richtungsvektor). Danach Auge einsammeln, falls es als Item fällt (≈ 80 %), `CollectItemsTask`.
- Seitlich 64–96 Blöcke rechtwinklig zur ersten Richtung laufen (`go_to`), Wurf 2.
- Zwei Strahlen schneiden (Kleinste-Quadrate bei 3 Würfen), plausibel nur bei Schnittwinkel > 15°.
- Rückgabe `{"ok":true,"estimate":[1424,-760],"throws":2,"eyes_lost":0,"angle_deg":38.5,"confidence_radius":48}` und Wegpunkt `stronghold-estimate`.

**Schritt B5 · Makro-Skill `explore`** (Dorf und Sichtbares):
```json
{"name":"explore","parameters":{"type":"object","properties":{
  "until_entity":{"type":"string","description":"z. B. minecraft:villager"},
  "until_block":{"type":"string","description":"nur an der Oberfläche sichtbar, z. B. minecraft:bell"},
  "max_distance":{"type":"integer","description":"Default 800"}},
 "required":[],"additionalProperties":false}}
```
- Quadratische Spirale mit Kantenlänge 96 um den Start, Etappen über `go_to`. Nach jeder Etappe kommt `find_entities(until_entity, 96)`. Blöcke werden nur oberflächennah gesucht: Spalten im Radius 48, nur der oberste nicht-Luft-Block bis 3 darunter (Heightmap). Das ist kein X-Ray.
- Treffer: Wegpunkt `kind=structure` (`village-1`), Rückgabe mit Position und gelaufener Strecke.
- Trial Chambers (Y −40..−20) sind ausdrücklich nicht Teil dieser Story (unterirdisch, braucht Höhlenerkundung).

## Akzeptanzkriterien
- [ ] AC1 Persistenz: `/aibrain tool waypoint_set {"name":"home"}`, dann Server-Neustart. Danach enthält `config/aibrain/waypoints.json` `home` mit den per RCON gelesenen Startkoordinaten (±1), und `waypoint_list` liefert ihn.
- [ ] AC2 `return-home` (Phase A): Der Bot merkt sich „home". Das Harness setzt ihn per `tp` 300 Blöcke weg (Test-Setup, protokolliert). Die Aufgabe „go home" endet mit `position()` ≤ 3 Blöcke horizontal von `_START_POS`, innerhalb des Timeouts. Kein `tp` durch den Bot: Das Server-Log enthält während des Laufs außer dem Setup keinen Teleport-Befehl, und die Spur (`trail.json`) hat ≥ 30 Punkte zwischen den Orten.
- [ ] AC3 Lange Strecke: Aufgabe „go to 600 0 600" aus (0,0). Ankunft ≤ 3 Blöcke, und `segments ≥ 6` laut Task-Ergebnis in `aibrain status`. Unabhängig belegt wird das über die Endposition plus Spurpunkte.
- [ ] AC4 Portalverknüpfung (Phase B): Overworld-Portal bei (800, y, 160). Nach `link_portal verify` liegt der Bot im Nether bei `data get entity AIBrain Pos` mit |x − 100| ≤ 4 und |z − 20| ≤ 4, `Dimension` = `minecraft:the_nether`. Die Harness-Probe `execute in minecraft:the_nether positioned 100 64 20 run locate poi minecraft:nether_portal` (?) findet ein Portal ≤ 8 Blöcke. Rückweg landet ≤ 4 Blöcke vom Ausgangsportal.
- [ ] AC5 Festung (Phase B): Schätzung `stronghold-estimate` liegt ≤ 64 Blöcke horizontal neben der Harness-Wahrheit `locate structure minecraft:stronghold` (nur das Harness darf `/locate` benutzen).
- [ ] AC6 Dorf (Phase B, feste Laborwelt mit bekanntem Dorf ≤ 400 Blöcke, P1-5): `explore until_entity=minecraft:villager` endet mit dem Bot ≤ 48 Blöcke von einem Dorfbewohner (`count_entities("@e[type=villager,distance=..48]")` ausgeführt `at AIBrain` ≥ 1), dann `go_to home` zurück (AC2-Kriterium).

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/memory/WaypointStoreTest.java` (Schreiben/Lesen, Namen, Migration, atomares Schreiben), `bot/nav/SegmentPlannerTest.java` (Etappen ≤ 96, Umwege ±30/60°), `TrailRecorderTest.java` (Abstand 8, Ringpuffer, Backtrack-Reihenfolge), `NetherMathTest.java` (negative Koordinaten mit `floorDiv`, z. B. −1 → −1), `TriangulationTest.java` (zwei Strahlen, Parallel-Ablehnung).
- **Live ohne LLM:** `/aibrain tool waypoint_set {"name":"home"}`, `tp AIBrain ~300 ~ ~`, `/aibrain tool go_to {"waypoint":"home"}`.
- **Labor:**
```python
{"id": "return-home", "title": "Nach Hause finden",
 "goal": "Wegpunkt setzen, 300 Blöcke versetzt, zurückkehren.",
 "task": "Save your current position as waypoint 'home'. Then wait for the next instruction.",
 "followup": {"setup": ["execute at AIBrain run tp AIBrain ~300 ~ ~", "execute at AIBrain run spreadplayers ~ ~ 0 1 false AIBrain"],
              "task": "Go home (waypoint 'home')."},
 "setup": ["time set day", "difficulty peaceful"],
 "checks": [("home_saved", check_waypoint_file("home")), ("at_home", check_near_start(3)),
            ("walked", check_trail_points(30))],
 "timeout": 1500}
```
  Neu in `lab.py`: optionales `followup` (zweites Setup + zweiter Task nach `wait_for_agent`), `check_near_start(radius)` (gegen `_START_POS` vor dem Follow-up), `check_waypoint_file(name)` (liest `SERVER_DIR/config/aibrain/waypoints.json`), `check_trail_points(n)`. `spreadplayers` setzt den Bot sicher auf die Oberfläche.
  Phase B: `portal-link-8` (Setup baut per `fill` einen Obsidianrahmen bei (800,y,160) und zündet ihn mit `setblock … fire`, Test-Setup), `stronghold-eyes` (Start-Inventar 6 `ender_eye`).

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Deterministischer `go_to` mit Etappen, Spur und Wegpunkt-Store; LLM nennt nur Ziele | Wenige Aufrufe, keine Rechenfehler, über Neustarts stabil | Etappen-Heuristik kann in Schluchten scheitern | Standard |
| B Globaler A* über große Distanzen | Optimale Wege | Speicher/CPU, Chunks nicht geladen | Nie über 128 hinaus |
| C LLM zerlegt Wege selbst mit `move_to` | Kein Code | Teuer, verrechnet sich, findet nicht zurück | Nur kurze Wege |
| D `/locate` bzw. Strukturdaten direkt lesen | Exakt | Cheat, auf fremden Servern unmöglich | Nur Harness-Wahrheit |
| E Nether-Highway bauen | Sehr schnelle Reisen | Großes Bauprojekt | Folgestory nach CMP-12 |

**Was wäre, wenn …**
- … eine Etappe an Wasser oder Ozean endet → `MoveToTask` meldet `no path`. Es folgen Umweg ±30/60°, dann die Spur. Ohne Spur (Ziel nie besucht) kommt `stopped:"no_route"` mit Hinweis „Boot oder Brücke nötig" (Folgestory).
- … der Wegpunkt in einem nicht geladenen Chunk liegt → Ziel-y ist unbekannt. Gelaufen wird mit dem gespeicherten y, und erst in Ladereichweite wird neu geplant.
- … das Nether-Gegenportal falsch verknüpft (Rückweg kommt an einem anderen Overworld-Portal heraus) → `link_portal verify` erkennt das am Rücktest und baut im Modus `build` ein exaktes Gegenportal.
- … ein Enderauge zerbricht (≈ 20 % (?)) → `eyes_lost++`. Mit dem letzten Auge wird nicht geworfen, wenn nur noch eines übrig ist (`stopped:"last_eye"`), damit das Ziel nicht verloren geht.
- … der Bot unterwegs stirbt → `death`-Wegpunkt, Auto-Respawn (Bett aus CMP-6). Der Agent bekommt `died:true` (vorhanden) und kann `go_to waypoint=death` rufen, um Items zu holen (5-Minuten-Despawn beachten).
- … die Wegpunktdatei kaputt ist → Lesefehler werden geloggt, die Datei wird als `.bak` gesichert und leer neu begonnen. Kein Absturz.

## Risiken und offene Fragen
- `locate poi minecraft:nether_portal` als Harness-Probe in 26.3 (?).
- Nether-Suchradius 16/128 und Enderaugen-Bruchrate (?).
- Offene Entscheidung: Sollen Wegpunkte pro Spieler getrennt sein (Mehrspieler: „mein Haus" vs. „sein Haus")? Empfehlung: Feld `owner`, Standard der Auftraggeber.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
