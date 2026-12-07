# CMP-12 · Nether und End sicher: Portal bauen und sichern, Rückweg, Lava-Disziplin, Ankunftsplattform

| Feld | Wert |
|---|---|
| **Epic** | CMP – Spielfähigkeiten (Companion) |
| **Priorität** | P2 (Teil „`enter_portal` ohne Weltmanipulation" P1, weil der heutige Workaround Blöcke per Code setzt) |
| **Horizont** | H2 (S8-Grundlagen Nether); End nur Ankunft und Leere-Schutz, Bosse H3 |
| **Aufwand** | L |
| **Abhängig von** | CMP-8 Schritt 1 (`use_item`: Feuerzeug, Eimer, Tränke), CMP-2 + CMP-11 Phase A (Wegpunkte), TOK-2 (Makro-Skills, `obtain_item` für Obsidian/Feuerzeug), TOK-3 (Reflexe: Feuer löschen, Flucht, Essen). **Liefert** `build_portal` und das neue `enter_portal` für CMP-11 Phase B |
| **Quelle** | TODO P2 „Nether/End: Portale sicher bauen, Ressourcen sammeln, Rückweg", CURRICULUM S8 (Lava-Disziplin, Goldrüstung, Fernkampf), S1 (Lava, Notfall-Kit, Bett nie im Nether), KNOWN_ISSUES #8, `bot/tasks/EnterPortalTask.java`, `guides/nether/nether-portal.md` |
| **Status** | offen |

## User Story
Als Spieler möchte ich mit dem Companion in den Nether gehen. Er soll selbst ein Portal bauen, auf der anderen Seite eine sichere Ankunft einrichten und nicht in Lava laufen. Den Weg zurück soll er immer finden. Im End soll er nicht in die Leere fallen.

## Ausgangslage (Ist-Zustand)
- `EnterPortalTask` (`src/main/java/gg/kai/aibrain/bot/tasks/EnterPortalTask.java`) stellt den Bot per `teleportTo`/`setPos` ins Portal. Nach 80 Ticks ruft er `forceTravel()` auf. Diese Methode setzt im Nether per `setBlockAndUpdate` eine 3×3-Obsidianplattform, leert 3×3×3 Luft und setzt **zwei Portalblöcke ohne Rahmen** bei ⌊x/8⌋, ⌊z/8⌋. Danach teleportiert sie den Bot (`bot.teleportTo(nether, …)`).
  - Das ist Weltmanipulation durch Code, kein Spielerverhalten (VISION: keine Cheats).
  - Ein vorhandenes, richtig verknüpftes Portal wird ignoriert. Rahmenlose Portalblöcke verschwinden beim nächsten Update (?), es gibt also keinen Rückweg über dieses Portal.
  - Der Kommentar „Vanilla only advances the portal timer for client-driven players" stammt aus der Zeit, bevor `AIBrainPlayer.tick()` `doTick()` aufrief (Fix vom 2026-12-06 für die Angriffsladung). Ob Vanilla den Portal-Timer jetzt selbst führt, ist ungeprüft (?).
- Laut CAPABILITIES „verified: dimension changed to minecraft:the_nether". Das belegt nur die Dimension, keine faire Reise.
- `NavTerrain` kennt `lava()`, `lavaBeside()` (nur horizontal) und `dangerous()`. Abstürze in die Leere (End) oder auf den Nether-Lavasee (Y 31) werden nicht gesondert bewertet.
- Es gibt keine Portal-Wegpunkte und keinen Rückweg-Skill.

## Ziel (Soll-Zustand)
- `enter_portal` reist **ausschließlich über Vanilla-Portallogik**: Portal suchen bzw. erzeugen, Verknüpfung, Ankunft. Der Code setzt keinen einzigen Block mehr.
- Makro-Skills (TOK-2): `build_portal` (Rahmen bauen und zünden), `secure_arrival` (Plattform, Ghast-Schutz, Wegpunkte beidseitig), `return_portal` (zurück zum verknüpften Portal und durch), `nether_ready` (Ausrüstungs-Check).
- Lava- und Leere-Disziplin als Planerregeln in `NavTerrain`/`Navigator`, damit alle Skills profitieren.

## Umsetzung
**Schritt 0 · Gemeinsame Infrastruktur:** wie in `CMP-5-stripmining-baumfarm.md`, Schritt 0.

**Schritt 1 · `enter_portal` ohne Weltmanipulation** (`EnterPortalTask` umbauen)
1. **Messung zuerst:** In der Testwelt (Portal per Test-Setup gebaut) den Bot ins Portal stellen, `forceTravel` per Config `portal.legacyForceTravel=false` abschalten und 200 Ticks warten. Reist er? Ergebnis als LEARNING festhalten.
2. Reist er (Vanilla `Entity.handlePortal` über `baseTick` läuft dank `doTick`): `forceTravel()` und `teleportTo/setPos` entfallen. Der Task läuft per `MoveToTask` auf eine Zelle neben dem Portal und mit `BotActions.stepToward` hinein (Portalblöcke sind für `NavTerrain.passable` begehbar, aber Ziel statt Durchgang). Danach wartet er still bis zum Dimensionswechsel, Timeout 300 Ticks.
3. Reist er nicht: `forceTravel` wird ersetzt durch den Vanilla-Pfad `TeleportTransition t = ((Portal) Blocks.NETHER_PORTAL).getPortalDestination(serverLevel, bot, portalPos)` und `bot.teleport(t)` (?: Signatur 26.3). Das ist dieselbe Logik, die Vanilla nach Ablauf des Timers ausführt: Suche nach vorhandenem Portal im Radius, sonst ein **gerahmtes** Portal mit Plattform erzeugen. Es gibt keine eigenen `setBlock`-Aufrufe.
4. Nach der Ankunft gibt der Task `{"ok":true,"from":"minecraft:overworld","dimension":"minecraft:the_nether","arrival":[x,y,z],"portal":[x,y,z],"created_by_game":true|false}` zurück. `portal` ist der nächste `nether_portal`-Block ≤ 3. `created_by_game` zeigt, ob vorher ein Portal im Suchradius lag (laut Wegpunkt).
5. Danach startet automatisch `secure_arrival` (Schritt 4), abschaltbar mit Parameter `secure=false`.

**Schritt 2 · Lava- und Leere-Disziplin** (`bot/NavTerrain.java`, `bot/Navigator.java`)
- **L1** `lavaBeside` prüft zusätzlich die Zelle **über** dem abzubauenden Block (fließende Lava von oben). Graben neben Lava geht nur, wenn der Task Füllmaterial setzen darf (Regel wie CMP-5 Schritt 3).
- **L2** neue Methode `edgeRisk(BlockPos feet)`: Liegt Lava in einem der 8 horizontalen Nachbarn auf Fuß- oder Bodenhöhe, kostet die Zelle +8. Mit `bot.getHealth() < 10` ist sie verboten.
- **L3** `voidBelow(BlockPos feet)`: Ist unter der Zelle bis `level.getMinY()` kein fester Block, ist sie verboten (End-Inseln, Nether-Decke-Ränder). Ist in ≤ 4 Blöcken unter einer Absprungkante Lava, ist der Fall verboten.
- **L4** Auf Netherrack-Brücken < 3 Blöcke breit über Lava schaltet `WalkTask` Schleichen ein (`bot.setShiftKeyDown(true)`), damit der Bot nicht über die Kante rutscht.
- **L5** Kein Wassereimer im Nether (verdampft), keine Betten (CMP-6). `use_item` verweigert beides in `the_nether` mit `error:"useless_here"` bzw. `"explodes_here"`.
- **L6** Feuer am Körper (`bot.isOnFire()`) im Nether wird an TOK-3 gemeldet (Reflex: aus Lava/Feuer heraus, Feuerresistenz-Trank trinken). Bis TOK-3 da ist: Der laufende Task bricht mit `stopped:"on_fire"` ab.

**Schritt 3 · Makro-Skill `build_portal`** (`bot/tasks/BuildPortalTask.java`, Tool in `agent/tools/DimensionTools.java`)
```json
{"name":"build_portal","parameters":{"type":"object","properties":{
  "x":{"type":"integer","description":"linke untere Rahmenecke"},"y":{"type":"integer"},"z":{"type":"integer"},
  "axis":{"type":"string","description":"x oder z (Ebene des Portals)"},
  "light":{"type":"boolean","description":"mit Feuerzeug/Feuerkugel zünden, Default true"}},
 "required":["x","y","z","axis"],"additionalProperties":false}}
```
- Materialien: ≥ 10 `obsidian` (Rahmen ohne Ecken, 4×5 außen, Innenraum 2×3) und `flint_and_steel` oder `fire_charge`. Sonst `stopped:"missing"`. Obsidian beschaffen oder Lava gießen (Wasser auf Lavaquellen) ist Sache von TOK-2 `obtain_item` bzw. eine Folgestory.
- Bauraum: Innen und Rahmen sind Luft oder ersetzbar, keine Spielerbauten. Fehlende Stützflächen (Rahmenteile in der Luft) bekommen Gerüstblöcke aus Füllmaterial, die nach dem Zünden wieder abgebaut werden.
- Reihenfolge: unten 2 → Seiten je 3 → oben 2 (bei `axis=x`: unten `(x+1..x+2, y)`, Seiten `x` und `x+3` für `y+1..y+3`, oben `(x+1..x+2, y+4)`).
- Zünden: `ItemUse.useOn(bot, flint_and_steel, (x+1, y, z), UP)`. Prüfung: 6 `nether_portal`-Zellen im Innenraum.
- Wegpunkt `portal-<n>` (`kind=portal`) mit Dimension anlegen.

Rückgabe:
```json
{"ok":true,"frame":[[100,64,20],[103,68,20]],"axis":"x","obsidian_used":10,"lit":true,"portal_cells":6,
 "waypoint":"portal-1","scaffold_removed":3,"stopped":"done"}
```

**Schritt 4 · Makro-Skill `secure_arrival`** (`bot/tasks/SecureArrivalTask.java`)
```json
{"name":"secure_arrival","parameters":{"type":"object","properties":{
  "enclose":{"type":"boolean","description":"Portal gegen Ghast-Feuerbälle einmauern, Default true"}},
 "required":[],"additionalProperties":false}}
```
1. 20 Ticks nach der Ankunft nicht bewegen, Umgebung prüfen: Feinde ≤ 16 (Ghast, Hoglin, Piglin ohne Goldrüstung) → an TOK-3 melden.
2. **Plattform:** Vor und hinter dem Portal je 3×2 Zellen. Fehlt der feste Boden oder ist es Lava/Luft, wird Füllmaterial aus `#aibrain:filler` gesetzt (Netherrack, Bruchstein; Bruchstein bevorzugt wegen Explosionswiderstand).
3. **Einmauern** (`enclose`): Hülle aus Bruchstein um das Portal plus 1 Zelle Vorraum. Höhe Rahmen + 1, eine Öffnung zur sicheren Seite (die Seite ohne Lava im Umkreis 8). Damit kann ein Ghast das Portal nicht ausschießen.
4. **Wegpunkte:** `portal-<n>-nether` (bzw. `-end`), `linked` beidseitig mit dem Herkunftsportal (CMP-11 `WaypointStore`).
5. **Notfall-Kit-Check** (`nether_ready`, Schritt 6) als Warnung im Ergebnis.

Rückgabe:
```json
{"ok":true,"dimension":"minecraft:the_nether","portal":[12,70,2],"platform_blocks":5,"enclosure_blocks":22,
 "opening":"south","waypoint":"portal-1-nether","linked":"portal-1","hostiles":[],"warnings":["no gold armor"],"stopped":"done"}
```

**Schritt 5 · Makro-Skill `return_portal`** (`bot/tasks/ReturnPortalTask.java`)
```json
{"name":"return_portal","parameters":{"type":"object","properties":{
  "waypoint":{"type":"string","description":"Portal-Wegpunkt dieser Dimension, Default: nächster verknüpfter"},
  "relight":{"type":"boolean","description":"erloschenes Portal neu zünden, Default true"}},
 "required":[],"additionalProperties":false}}
```
- `go_to` (CMP-11) zum Wegpunkt, Lava-Regeln aktiv.
- Erloschenes Portal (Rahmen aus Obsidian da, keine `nether_portal`-Zellen, z. B. durch einen Ghast) → neu zünden. Fehlt das Feuerzeug: `stopped:"portal_out_no_igniter"`. Ist der Rahmen beschädigt, wird mit Obsidian aus dem Inventar repariert, sonst `stopped:"frame_broken"`.
- `enter_portal` (Schritt 1). Rückgabe wie dort plus `returned_to` (Wegpunkt auf der anderen Seite).

**Schritt 6 · Sofortiges Tool `nether_ready`**
Prüft das Inventar gegen die Expeditionsliste (CURRICULUM S1/S8): ≥ 32 Füllblöcke, Feuerzeug, ≥ 10 Essen-Punkte, Spitzhacke, ≥ 1 Goldrüstungsteil **angelegt** (Piglins), Bogen + ≥ 16 Pfeile (Ghasts/Lohen), optional Feuerresistenz-Trank. Rückgabe `{"ok":false,"missing":["minecraft:golden_helmet (worn)","minecraft:arrow x16"],"have":{…}}`. Das LLM entscheidet, ob es trotzdem geht. Der Prompt fordert, vor `enter_portal` in den Nether `nether_ready` zu rufen.

**Schritt 7 · End (Minimalumfang)**
- `enter_portal` erkennt `end_portal`-Blöcke (Radius 8) und läuft hinein. Vanilla teleportiert sofort und baut die Obsidianplattform bei (100, 48, 0) selbst.
- Nach der Ankunft gelten L3 (Leere) streng, keine Betten. `secure_arrival` mauert im End nicht ein (Plattform reicht) und warnt vor Endermen („nicht ansehen", Kopf nach unten: `bot.setXRot(60)` beim Stillstehen).
- Rückweg aus dem End (Austrittsportal nach dem Drachen) ist **nicht** Teil dieser Story (H3, Bosse).

## Akzeptanzkriterien
- [ ] AC1 Keine Weltmanipulation: Im Quellcode von `EnterPortalTask` gibt es keine `setBlock*`-Aufrufe mehr (`grep -n "setBlock" src/main/java/gg/kai/aibrain/bot/tasks/EnterPortalTask.java` leer). Nach einer Reise ohne vorhandenes Gegenportal steht im Nether an der Bot-Position ein **gerahmtes** Portal: `execute in minecraft:the_nether if block <x> <y-1> <z> minecraft:obsidian` für die Rahmenunterkante, und `locate poi minecraft:nether_portal` (?) aus der Bot-Position ≤ 2.
- [ ] AC2 Vorhandenes Portal wird genutzt: Das Test-Setup baut ein Gegenportal bei (100, 70, 20) im Nether, die Reise startet von (800, y, 160). `data get entity AIBrain Pos` nach der Reise liegt ≤ 4 Blöcke von (100, 70, 20), und es entsteht kein zweites Portal (Harness zählt `nether_portal`-Zellen in 9×9×9 um die Ankunft per `count_cells`: genau 6).
- [ ] AC3 `build_portal`: In der Overworld sind die 10 Rahmenzellen `minecraft:obsidian` und die 6 Innenzellen `minecraft:nether_portal`. Die Gerüstzellen sind wieder Luft, und `stat_get("lab_flint") ≥ 1` (Kriterium `minecraft.used:minecraft.flint_and_steel`).
- [ ] AC4 `secure_arrival`: Plattformzellen vor dem Portal sind fest (`count_cells` mit `#aibrain`-Füllliste per Einzelprobe). Die Hülle hat ≤ 1 offene Seite, geprüft wie `lab.check_shelter` um die Portalzelle.
- [ ] AC5 Lava-Disziplin: Labor `nether-lava-walk`. Ein 20-Block-Weg mit Lavagraben (1 breit) und einer Lava-Pfütze neben dem kürzesten Weg, Ziel auf der anderen Seite. Der Bot erreicht das Ziel oder meldet `no_route`, **stirbt nicht** (`check_alive`), und `stat_get("lab_lava")` (Kriterium `minecraft.custom:minecraft.damage_taken`, nur als grobe Probe (?)) bleibt unter 40.
- [ ] AC6 Rückweg: Nach `return_portal` ist `Dimension` = `minecraft:overworld` und `Pos` ≤ 4 Blöcke vom Herkunftsportal.
- [ ] AC7 Erloschenes Portal: Das Test-Setup entfernt die Portalblöcke im Nether (`fill … air replace nether_portal`). `return_portal` zündet neu (AC3-Probe im Nether) und kommt zurück (AC6).
- [ ] AC8 End: Labor `end-arrival` (Test-Setup: Endportal-Rahmen mit Augen per `fill`/`setblock`). Danach `Dimension` = `minecraft:the_end`, Bot lebt nach 60 s Stillstand, und es gab keinen Sturz unter y 40 (Harness pollt `Pos` jede 5 s).

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/bot/NavigatorTest.java` erweitern: Lava-Kante kostet mehr, `voidBelow` verbietet, Lava über Grabblock blockiert (Fake-Terrain). `PortalFrameTest.java` (Rahmenzellen für `axis` x/z, Innenraum, Gerüstbedarf). `NetherReadyTest.java` (Liste, „angelegt" vs. „im Inventar").
- **Live ohne LLM:** `/aibrain tool build_portal {"x":..,"y":..,"z":..,"axis":"x"}`, `/aibrain tool enter_portal {}`, `/aibrain tool return_portal {}`. Jeweils RCON-Proben aus den AC.
- **Labor:**
```python
{"id": "portal-build-travel", "title": "Portal bauen, reisen, sichern, zurück",
 "goal": "Faire Portalreise in beide Richtungen.",
 "task": "Build a nether portal with build_portal near you (axis x), enter it, secure the arrival, "
         "then return through the same portal with return_portal.",
 "setup": ["time set day",
           "execute at AIBrain run fill ~-3 ~-1 ~-3 ~8 ~-1 ~8 minecraft:stone",
           "execute at AIBrain run fill ~-3 ~ ~-3 ~8 ~6 ~8 minecraft:air",
           "scoreboard objectives remove lab_flint",
           "scoreboard objectives add lab_flint minecraft.used:minecraft.flint_and_steel"],
 "start_inventory": {"minecraft:obsidian": 10, "minecraft:flint_and_steel": 1, "minecraft:cobblestone": 64,
                     "minecraft:golden_helmet": 1, "minecraft:bread": 8, "minecraft:stone_pickaxe": 1},
 "checks": [("alive", check_alive()), ("frame", check_portal_frame_near_start()),
            ("lit", check_stat("lab_flint", 1)), ("back", check_dimension("minecraft:overworld")),
            ("near_portal", check_near_start(8)), ("nether_portal_linked", check_nether_portal_near(4))],
 "timeout": 1800}
```
  Neue Helfer: `check_dimension(dim)` (`data get entity AIBrain Dimension`), `check_portal_frame_near_start()` (sucht in 9×6×9 um `_START_POS` nach 6 Portalzellen und prüft die Rahmenzellen), `check_nether_portal_near(r)` (`execute in minecraft:the_nether positioned <start/8> … run locate poi minecraft:nether_portal` (?), sonst `count_cells` in der Netherdimension per `execute in minecraft:the_nether if block …`).
- **Regression:** `scripts/blaze_test.py` (nutzt `enter_portal`) muss mit dem neuen Ablauf weiter bestehen.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Vanilla-Portallogik (Timer oder `getPortalDestination` + `teleport`) und deterministische Makro-Skills für Bau, Sicherung, Rückweg | Kein Cheat, richtige Verknüpfung, Rückweg möglich, gleiche Regeln wie für Spieler | Mehr Code; API-Namen versionsabhängig | Standard |
| B Heutiges `forceTravel` behalten | Funktioniert schon | Setzt Blöcke per Code, rahmenlose Portale, falsche Verknüpfung, kein Rückweg | Nur bis Schritt 1 gemessen ist; danach löschen |
| C LLM baut Portal und Plattform Block für Block | Kein neuer Task | Viele Schritte, Fehler bei Rahmen und Zünden, Lava-Risiko beim Probieren | Nie |
| D Portal durch Lava-Gießen (Wasser + Lavaquellen) statt Obsidian-Abbau | Keine Diamantspitzhacke nötig | Gefährlich, komplex | Eigene Folgestory nach CMP-12 |

**Was wäre, wenn …**
- … das Ankunftsportal mitten über einem Lavasee oder in der Luft entsteht → Vanilla baut selbst eine Obsidianplattform. `secure_arrival` ergänzt den Vorraum, `L3` verhindert den Schritt ins Leere. Ist kein sicherer Ausgang da, mauert der Bot sich ein und meldet `stopped:"no_safe_exit"`.
- … ein Ghast das Portal ausschießt, während der Bot im Nether ist → `return_portal` zündet neu (Feuerzeug ist Pflicht laut `nether_ready`). Ohne Feuerzeug kommt `stopped:"portal_out_no_igniter"`, und das LLM besorgt Feuerstein und Eisen (Kies im Nether ist selten) oder baut neu.
- … der Bot im Nether stirbt → Auto-Respawn in der Overworld (Bett aus CMP-6 oder Weltspawn), Wegpunkt `death` in der Nether-Dimension. Das LLM entscheidet über die Bergung. Inventar stellt das Mod heute wieder her (`BotManager.savedInventory`, Sonderverhalten des Fake-Players). Das gehört dokumentiert, weil ein echter Spieler es nicht hat.
- … Piglins angreifen, weil keine Goldrüstung angelegt ist → `nether_ready` warnt vorher. Im Kampf übernimmt TOK-3, `secure_arrival` listet `hostiles`.
- … zwei Overworld-Portale zu nah beieinander auf dasselbe Nether-Portal zeigen → `link_portal` (CMP-11) erkennt das am Rücktest. Diese Story baut nur, was angefragt wird.
- … Schritt 1 ergibt, dass der Vanilla-Timer für den Fake-Player nicht läuft → Variante 3 (`getPortalDestination`). Das gehört als LEARNING dokumentiert, denn es ist ein Unterschied zum echten Client (Connector-Körper hat diesen Weg nativ).

## Risiken und offene Fragen
- 26.3-Signaturen `Portal#getPortalDestination`, `TeleportTransition`, `ServerPlayer#teleport` (?).
- `locate poi minecraft:nether_portal` als Harness-Probe (?).
- Offene Entscheidung: Soll der Bot im Nether ohne Goldrüstung oder Feuerzeug grundsätzlich verweigern (hart) oder nur warnen (weich, Empfehlung)?
- Offene Entscheidung: Bleibt die Inventar-Wiederherstellung nach dem Tod (heute Sonderverhalten) im Nether aktiv, oder soll der Bot wie ein Spieler seine Items bergen müssen?

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
