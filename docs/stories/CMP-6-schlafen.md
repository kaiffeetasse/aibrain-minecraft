# CMP-6 · Schlafen: Bett bauen, finden, benutzen, Spawnpunkt, Nacht überspringen

| Feld | Wert |
|---|---|
| **Epic** | CMP – Spielfähigkeiten (Companion) |
| **Priorität** | P1 (im Mehrspieler blockiert ein wacher Bot sonst das Überspringen der Nacht für alle) |
| **Horizont** | H2 |
| **Aufwand** | M |
| **Abhängig von** | TOK-2 (Makro-Skill-Rahmen), TOK-3 (Reflexe: Feinde in der Nähe); optional CMP-2/CMP-11 Phase A (Wegpunkt „bed"); Mehrspieler-Live-Test braucht einen zweiten Spieler (Connector `/use`, CON-Epic (?), oder echten Client) |
| **Quelle** | TODO P2 „Schlafen: Bett bauen/benutzen, Nacht überspringen", CURRICULUM S1 (Expedition: Bett, nie im Nether/End), VISION C1 („Basis hüten", Absprachen) |
| **Status** | offen |

## User Story
Als Spieler auf einem Freundesserver möchte ich, dass der Companion nachts mit ins Bett geht, ein eigenes Bett baut und dort seinen Spawnpunkt setzt. So können wir die Nacht überspringen, und er steht nach einem Tod nicht irgendwo am Weltspawn.

## Ausgangslage (Ist-Zustand)
- Es gibt kein Schlaf-Tool. `use_block` (`agent/tools/CoreTools.java`, `useBlockTool()`) ruft `gameMode.useItemOn` auf. Auf einem Bett löst das in Vanilla `BedBlock.useWithoutItem` → `Player.startSleepInBed` aus. Das ist aber ungeprüft, und Fehlerfälle (`BedSleepingProblem`) kommen nur als `result`-String zurück.
- Der Bot ist ein echter `ServerPlayer` in der Spielerliste. Bei Gamerule-Default 100 % muss er also **mitschlafen**, sonst kann kein Mensch die Nacht überspringen (?: Prüfen, ob `SleepStatus` Fake-Player zählt; laut Code-Logik zählt jeder Nicht-Zuschauer).
- `AIBrainPlayer.tick()` ruft `doTick()` auf. Dadurch läuft `Player.tick()` und damit auch der Schlafzähler (`sleepCounter`) (?).
- `BotManager.onBotDied()` ignoriert den Spawnpunkt des Spielers. Er nimmt `lastSafePos`, sonst den Weltspawn. Ein Bett hat heute also keine Wirkung auf den Respawn.
- Gefahr: Ein Bett im Nether oder End explodiert (CURRICULUM S1). Es gibt keinen Schutz.

## Ziel (Soll-Zustand)
- Makro-Skill `sleep`: sucht ein freies Bett, platziert bei Bedarf ein eigenes, legt sich hinein, wartet auf den Morgen und meldet Ergebnis, Spawnpunkt und Nachtsprung.
- Begleitverhalten: Liegt nachts ein menschlicher Spieler im Bett und ist der Bot frei (keine Agent-Aufgabe), geht er von selbst schlafen.
- Auto-Respawn nutzt den Bett-Spawnpunkt wie in Vanilla.
- Im Nether und im End verweigert der Skill das Schlafen hart.

## Umsetzung
**Schritt 0 · Gemeinsame Infrastruktur:** wie in `CMP-5-stripmining-baumfarm.md`, Schritt 0 (TOK-2-Makro-Skill, unterbrechbar für TOK-3, `/aibrain tool <name> <json>`, Labor-Helfer `_START_POS`, `stat_get`, `count_entities`, `count_cells`, `daytime`). Wer zuerst umsetzt, baut sie.

**Schritt 1 · `bot/tasks/SleepTask.java implements BotTask`**, Tool in `agent/tools/SleepTools.java`.
```json
{"name":"sleep","parameters":{"type":"object","properties":{
  "x":{"type":"integer"},"y":{"type":"integer"},"z":{"type":"integer"},
  "place_if_missing":{"type":"boolean","description":"eigenes Bett aus dem Inventar setzen, Default true"},
  "max_wait_seconds":{"type":"integer","description":"wie lange im Bett auf andere Spieler warten, Default 40"},
  "set_spawn_only":{"type":"boolean","description":"nur Spawnpunkt setzen (auch tagsüber), nicht schlafen"}},
 "required":[],"additionalProperties":false}}
```
Ablauf:
1. **Dimension prüfen:** Stimmt `bot.level().dimension()` nicht mit `Level.OVERWORLD` überein *oder* erlaubt die Dimension laut Vanilla keine Betten (`BedBlock.canSetSpawn(level)` bzw. die 26.3-Umgebungsattribut-Abfrage (?)), dann `ok:false, stopped:"unsafe_dimension"`. Der Skill fasst kein Bett an.
2. **Bett wählen:** in dieser Reihenfolge (a) die übergebene Position, (b) Wegpunkt `bed` (CMP-2 `CompanionMemory.addWaypoint` bzw. CMP-11 `WaypointStore`, falls vorhanden, sonst `MemoryStore`-Schlüssel `waypoint.bed` mit Wert `"x y z dimension"`), (c) nächstes Bett im Radius 32 per `BlockScan.find(..., s -> s.is(BlockTags.BEDS), 8)`. Belegte Betten (`BedBlock.OCCUPIED=true`) und Betten, die per Gedächtnis einem anderen Spieler gehören (Schlüssel `bed.owner.<pos>`), werden übersprungen (VISION: fremde Dinge nicht anfassen).
3. **Platzieren:** Gibt es kein Bett und liegt ein `#minecraft:beds`-Item im Inventar, sucht der Task im Radius 8 zwei benachbarte Zellen mit festem Boden darunter, 2 Zellen Luft darüber und Licht egal. Bevorzugt werden Zellen unter einem Dach (`!level.canSeeSky(pos)`). Der Task dreht den Bot so, dass `getDirection()` zur Kopfzelle zeigt (`bot.setYRot`), und platziert mit `PlaceBlockTask(foot, bedItem)`. Prüfung: Beide Zellen sind danach ein Bett (`BedPart.HEAD`/`FOOT`). Fehlt ein Bett im Inventar: `ensure_item minecraft:white_bed` wird **nicht** automatisch gestartet, sondern `stopped:"no_bed"` mit `hint:"craft a bed from 3 wool + 3 planks (ensure_item)"`. Das LLM entscheidet (TOK-2 `obtain_item`).
4. **Hingehen:** `MoveToTask` auf eine Standzelle neben dem Bett, ≤ 2 Blöcke Abstand.
5. **Hineinlegen:** `var r = bot.startSleepInBed(bedPos);` (Rückgabe `Either<Player.BedSleepingProblem, Unit>` (?)). Problem-Mapping:
   - `NOT_POSSIBLE_NOW` → tagsüber. Der Spawnpunkt ist trotzdem gesetzt (Vanilla setzt ihn beim Benutzen (?)), Ergebnis `ok:true, slept:false, spawn_set:true, reason:"day"`.
   - `NOT_SAFE` → `stopped:"monsters_nearby"`, dazu die Liste der Feinde ≤ 8 Blöcke. TOK-3 bzw. das LLM soll erst abwehren.
   - `TOO_FAR_AWAY`, `OBSTRUCTED` → einmal näher bzw. ein anderes Bett, danach `stopped:"bed_unusable"`.
   - `NOT_POSSIBLE_HERE` → darf wegen Schritt 1 nicht auftreten, sonst `stopped:"unsafe_dimension"`.
6. **Warten:** solange `bot.isSleeping()`. Fertig, sobald die Tageszeit `level.getDayTime() % 24000 < 1000` erreicht oder Vanilla den Bot geweckt hat. Nach `max_wait_seconds` ohne Nachtsprung (andere Spieler schlafen nicht): `bot.stopSleepInBed(false, true)`, Ergebnis `night_skipped:false`, `sleepers:"1/3"` aus `level.getServer().getPlayerList()` und dem Zähler schlafender Spieler (?).
7. **Merken:** Bettposition als Wegpunkt `bed` speichern (siehe 2b).

Rückgabe:
```json
{"ok":true,"bed":[104,64,-20],"placed":true,"slept":true,"night_skipped":true,"spawn_set":true,
 "daytime_before":13210,"daytime_after":0,"sleepers":"1/1","stopped":"done"}
```

**Schritt 2 · Respawn am Bett (`bot/BotManager.java`)**
In `onBotDied()` wird vor `lastSafePos` geprüft: Hat der Spieler einen Spawnpunkt (`player.getRespawnConfig()` in 26.3, Name prüfen (?)), steht dort noch ein Bett, und liefert `BedBlock.findStandUpPosition(...)` (?) eine Zelle? Dann wird `respawnPos` = diese Zelle, `respawnLevel` = Dimension des Spawnpunkts. Neue Config `agent.respawnAtBed` (Default `true`) in `AIBrainConfig`. Die Log-Zeile `Auto-respawn: bed {}` ergänzt die bestehenden Zeilen.

**Schritt 3 · Begleitverhalten `bot/SleepCompanion.java`**
Wird in `AIBrainMod` per `ServerTickEvents.END_SERVER_TICK` registriert und läuft alle 40 Ticks:
- Bedingungen: Overworld-Nacht (`level.isDarkOutside()` (?) bzw. Tageszeit 12542–23459), ≥ 1 echter Spieler (`!(p instanceof AIBrainPlayer)`) mit `isSleeping()`, Bot schläft nicht, `AgentController.isBusy() == false`, `TaskManager.isBusy() == false`, Config `agent.sleepWithPlayers` (Default `true`).
- Aktion: `TaskManager.submit(new SleepTask(...))` mit dem Wegpunkt `bed`, falls ≤ 64 Blöcke entfernt. Sonst einmal pro Nacht ein Chat im normalen Spielerton (keine Bot-Kennzeichnung, VISION): „hab kein Bett in der Nähe, schlaft ohne mich". Damit Menschen trotzdem skippen können, gilt die offene Entscheidung unten.
- Ist der Agent beschäftigt: keine Unterbrechung. Der Chat-Hinweis kommt einmal, Option B siehe Alternativen.

**Schritt 4 · Prompt:** „At night or when asked to sleep call sleep; never use beds in the Nether or End."

## Akzeptanzkriterien
- [ ] AC1 `sleep-bed`: `stat_get("lab_sleep") ≥ 1` (Kriterium `minecraft.custom:minecraft.sleep_in_bed`) und `daytime() < 2000` nach dem Lauf, Start bei 13000.
- [ ] AC2 Spawnpunkt: `data get entity AIBrain respawn` (26.3-Feldname prüfen; ältere Form `SpawnX/SpawnY/SpawnZ` (?)) zeigt eine Position ≤ 1 Block von einem Bett. Das Bett wird über `execute positioned <respawn> run locate poi minecraft:home` (?) gefunden, Distanz ≤ 2.
- [ ] AC3 Respawn: Harness setzt `kill AIBrain` (Test-Setup, protokolliert). Nach dem Auto-Respawn liegt `position()` ≤ 3 Blöcke vom Bett, nicht am Weltspawn.
- [ ] AC4 `sleep-nether-refuse`: Bot steht im Nether mit Bett im Inventar, Aufgabe „sleep". Danach gilt: Bot lebt, Bett-Item unverändert im Inventar (`check_gained(("minecraft:white_bed",0))` und Bestand = Start), `count_cells` im Radius 4 um den Bot findet kein `#minecraft:beds`, und `lab_sleep` = 0.
- [ ] AC5 Bett gebaut: `sleep-craft`-Variante mit Start-Inventar 3 `white_wool` + 3 `oak_planks`. Nach dem Lauf steht ein Bett ≤ 8 Blöcke vom Start (`locate poi minecraft:home` (?) oder `count_cells` 17×3×17), und AC1 ist erfüllt.
- [ ] AC6 Mehrspieler (manuell bzw. mit Connector, sobald dieser Blöcke benutzen kann): Ein zweiter Spieler legt sich bei Gamerule 100 % ins Bett, der Bot ist frei, ein Bett ist ≤ 64 Blöcke entfernt. Danach `daytime() < 2000` innerhalb von 60 s Echtzeit.

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/bot/tasks/SleepProblemMapTest.java` (Problem-Enum → `stopped`-Code), `BedSpotTest.java` (Platzwahl auf Fake-Raster: zwei Zellen, Kopfraum, Dach bevorzugt; analog `TableSpotTest`).
- **Live ohne LLM:** `/aibrain tool sleep {}` nachts. Dann `time query daytime` und `scoreboard players get AIBrain lab_sleep`.
- **Labor:**
```python
{"id": "sleep-bed", "title": "Bett setzen und Nacht überspringen",
 "goal": "Eigenes Bett platzieren, schlafen, Spawnpunkt setzen.",
 "task": "It is night. Sleep in a bed until morning. Use the bed in your inventory if there is none nearby.",
 "setup": ["time set 13000", "weather clear",
           "execute at AIBrain run fill ~-4 ~-1 ~-4 ~4 ~-1 ~4 minecraft:grass_block",
           "execute at AIBrain run fill ~-4 ~ ~-4 ~4 ~3 ~4 minecraft:air",
           "scoreboard objectives remove lab_sleep",
           "scoreboard objectives add lab_sleep minecraft.custom:minecraft.sleep_in_bed"],
 "start_inventory": {"minecraft:white_bed": 1},
 "checks": [("slept", check_stat("lab_sleep", 1)), ("morning", check_daytime_below(2000)),
            ("spawn", check_respawn_near_bed())],
 "timeout": 600}
```
  `sleep-nether-refuse`: Setup `execute in minecraft:the_nether run tp AIBrain 0 70 0` plus `fill` einer Obsidian-Plattform (Test-Setup), Start-Inventar 1 Bett, Checks wie AC4. Wichtig: Der Connector-Bot `headlessbot` muss für `sleep-bed` offline sein oder mitschlafen, sonst blockiert er die 100 % (siehe Was-wäre-wenn).
- **Regression:** `shelter-night` (Bett in der Hütte ist eine natürliche Erweiterung) und `survival_test.py`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Bot schläft mit (Makro-Skill + Begleitverhalten) | Verhält sich wie ein Mitspieler, Vanilla-Regeln bleiben gültig | Bot braucht ein Bett in der Nähe; bei laufender Aufgabe blockiert er | Standard |
| B Bot per Mixin aus `SleepStatus` herausnehmen | Menschen skippen immer | Unsichtbare Sonderregel; widerspricht „normaler Mitspieler" | Nur als Config `sleep.excludeFromQuota` (Default aus), Entscheidung Projektinhaber |
| C Serverbetreiber setzt `players_sleeping_percentage` herunter (Name in 26.3 prüfen (?)) | Kein Code | Ändert Serverregeln für alle | Dokumentationshinweis |
| D Schlafen nur über LLM + `use_block` | Kein neuer Code | Keine Fehlercodes, kein Warten, kein Dimensionsschutz → Explosionsgefahr | Nie |

**Was wäre, wenn …**
- … ein Zombie neben dem Bett steht (`NOT_SAFE`) → `stopped:"monsters_nearby"` mit Liste. TOK-3 wehrt ab oder das LLM ruft `attack`, danach `sleep` erneut. Kein Endlos-Retry im Task.
- … der Agent tief unter Tage eine Aufgabe hat, während Menschen schlafen wollen → keine Unterbrechung. Es kommt ein Chat-Hinweis, und laut Entscheidung des Projektinhabers greift Option B als Fallback.
- … das Bett zerstört wurde, während der Bot tot war → Respawn fällt wie heute auf `lastSafePos`/Weltspawn zurück, Wegpunkt `bed` wird gelöscht.
- … ein fremdes Bett das nächste ist → überspringen. Gibt es kein eigenes, wird eins platziert. Belegt ist eine Bett-Zelle, wenn der Bot sie nicht selbst gesetzt hat und ein anderer Spieler dort zuletzt geschlafen hat (Gedächtnis `bed.owner.<pos>`), sonst gilt sie als frei.
- … der Connector `headlessbot` mitläuft und nicht schläft → im Labor vorher prüfen (`list`). Der Check meldet dann `INFRA` statt FAIL.
- … Gewitter am Tag → Schlafen ist bei Gewitter erlaubt. Der Task behandelt `NOT_POSSIBLE_NOW` nur als „Tag", wenn kein Gewitter ist.

## Risiken und offene Fragen
- Feldnamen `getRespawnConfig`, NBT `respawn`, `BedBlock.findStandUpPosition` in 26.3 (?).
- `locate poi minecraft:home` als Harness-Probe (?), sonst `count_cells`.
- Entscheidung: Option B (Bot aus der Schlafquote nehmen) als Fallback zulassen?

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
