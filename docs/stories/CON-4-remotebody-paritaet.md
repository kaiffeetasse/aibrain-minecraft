# CON-4 · RemoteBody-Parität: Inventar, Crafting, Kampf und Zustand über den Connector

| Feld | Wert |
|---|---|
| **Epic** | Connector (CON) |
| **Priorität** | P1 |
| **Horizont** | H1 (Abschluss von TODO P0-3 „ein Gehirn, zwei Körper"; Grundlage für H2-Companion auf fremden Servern) |
| **Aufwand** | L (3–5 Tage) |
| **Abhängig von** | CON-2 (`/entities`, `/attack`, `/use`, Aktionsprotokoll), CON-3 (`/inventory`, `/equip`, `/drop`, `/craft`) |
| **Quelle** | KNOWN_ISSUES #22, TODO P0-3, VISION „Getroffene Entscheidungen: ein Gehirn (Java-Agent im Server-Mod), zwei Körper" |
| **Status** | offen |

## User Story
Als Betreiber möchte ich den AIBrain-Agenten mit `body.mode=remote` laufen lassen, ohne dass irgendein Werkzeug
heimlich auf den lokalen Fake-Player wirkt, damit der Companion auf dem Connector-Körper vollständig und
nachweisbar spielt – auch wenn lokal gar kein Bot gespawnt ist.

## Ausgangslage (Ist-Zustand)
- `src/main/java/gg/kai/aibrain/body/BodyBackend.java` hat nur `name()`, `moveTo`, `mine`, `place`, `state`.
  `LocalBody` delegiert an `MoveToTask`/`MineBlockTask`/`PlaceBlockTask`, `RemoteBody` erzeugt
  `RemoteActionTask`s (`/goto`→`arrived`, `/mine`→`mined`, `/place`→`placed`), `stateTask()` für `get_state`.
- `AIBrainConfig.body()` (Zeilen 195–205) wählt per `config/aibrain.json` → `"body":{"mode":"remote","url":…}`.
- In `src/main/java/gg/kai/aibrain/agent/tools/CoreTools.java` gehen nur `get_state` (Zeile 118 ff.), `move_to`,
  `mine_block`, `place_block` über `AIBrainConfig.body()`. Alle anderen Tools – `scan_blocks`, `inventory`,
  `craft` (`CraftingHelper.craft(bot, …)`), `attack` (`new AttackTask(...)`), `use_block`, `eat`, `equip`, `drop`,
  `find_entities`, `interact_entity`, `collect_items`, `mine_nearest`, `container`, `build_box`, `ensure_item`,
  `enter_portal`, `shoot`, `chat` – greifen direkt auf `AIBrainPlayer bot` zu.
- `AgentController.tick()` (Zeilen 157–173) bricht mit `virtual player disappeared` ab, wenn `BotManager.getBot()` null ist –
  auch im Remote-Modus. `withState(bot, payload)` (Zeile 414) hängt **Position/Held/Health/Food des lokalen Bots**
  an jedes Ergebnis. `broadcast()` nutzt den Server des lokalen Bots.
- Beleg KNOWN_ISSUES #22: Im Remote-Lauf craftete der Agent Bretter aus dem **lokalen** Inventar.
- Tod: Lokal liefert `BotManager.lastDeathMessage()`/`respawnPending()` den Todesgrund; der Connector respawnt selbst
  (`detail="respawned"`) und meldet keinen Grund.
- Tests: `src/test/java/gg/kai/aibrain/body/RemoteBodyTest.java` mit `HttpServer`-Stub für `/state`, `/goto`, `/mine`, `/place`, `/stop`.

## Ziel (Soll-Zustand)
- Jedes Tool ist **entweder** über `BodyBackend` an den aktiven Körper gebunden **oder** für den Remote-Körper
  ausdrücklich nicht verfügbar – dann sieht das LLM es im Remote-Modus nicht (Schema gefiltert) und ein Aufruf
  liefert `{"ok":false,"error":"not available on the remote body"}`.
- Der Agent läuft im Remote-Modus ohne lokalen Fake-Player (`/aibrain remove` vorher, `/aibrain task …` funktioniert).
- `state:`-Anhang und Todesmeldungen kommen vom aktiven Körper.
- Der Server-Tick-Thread wartet nie auf HTTP.

## Umsetzung
1. **`BodyBackend` erweitern** (`src/main/java/gg/kai/aibrain/body/BodyBackend.java`):
   ```java
   boolean requiresLocalBot();                                   // local: true, remote: false
   boolean supports(String toolName);                            // Tool-Freigabe je Körper
   ToolCallResult inventory(AIBrainPlayer bot);
   ToolCallResult craft(AIBrainPlayer bot, Item item, int count);
   ToolCallResult attack(AIBrainPlayer bot, String typeId, boolean hostileOnly, int count);
   ToolCallResult equip(AIBrainPlayer bot, Item item);
   ToolCallResult drop(AIBrainPlayer bot, Item item, int count);
   ToolCallResult useBlock(AIBrainPlayer bot, BlockPos pos);
   ToolCallResult interactEntity(AIBrainPlayer bot, JsonObject args);   // gleiche Argumente wie das Tool heute
   ToolCallResult findEntities(AIBrainPlayer bot, String type, int radius, int limit);
   ToolCallResult scanBlocks(AIBrainPlayer bot, String spec, int radius, int limit);
   ToolCallResult eat(AIBrainPlayer bot);
   ToolCallResult chat(AIBrainPlayer bot, String message);
   /** pos/held/health/food für den state:-Anhang; darf nicht blockieren. */
   JsonObject compactState(AIBrainPlayer bot);
   /** Todesgrund seit dem letzten Aufruf, sonst null (für AgentController.deathResult). */
   String takeDeathNotice();
   ```
   `bot` ist bei `RemoteBody` immer nullable.
2. **`LocalBody`**: Logik unverändert aus `CoreTools` herausziehen (die Lambdas der Tools `inventory`, `craft`,
   `attack`, `equip`, `drop`, `use_block`, `interact_entity`, `find_entities`, `scan_blocks`, `eat`, `chat` werden zu
   Methoden). `compactState` = heutiger Inhalt von `AgentController.withState`. `supports(...)` = immer `true`.
   **Verhaltensneutral** – bestehende Unit-Tests und `live_test.py --scenario selftest` bleiben grün.
3. **`RemoteBody`**:
   - Neue Task-Klasse `src/main/java/gg/kai/aibrain/body/RemoteQueryTask.java` (neu): ein einzelner asynchroner GET,
     dessen Antwort (plus `"body":"remote"`) das Tool-Ergebnis ist. Für `/inventory`, `/entities`, `/scan`.
   - Aktionen über `RemoteActionTask` mit Erfolgspräfix (aus CON-2/CON-3): `attack`→`defeated`, `craft`→`crafted`,
     `equip`→`equipped`, `drop`→`dropped`, `use_block`/`interact_entity`/`eat`→`used`.
   - `RemoteActionTask` liest zusätzlich `action.seq`/`action.status` aus `/state` (CON-2): Ende nur, wenn `seq` zur
     eigenen Ack-`seq` passt; Fallback auf `detail`-Präfixe, wenn `action` fehlt (älterer Connector).
   - Ergebnisfelder aus `action.result` werden ins Tool-Ergebnis übernommen (z. B. `crafted`, `kills`).
   - `eat` = `/use?item=<beste Nahrung aus /inventory>&hold=32` (Nahrungsauswahl im Server-Mod: erste Item-ID mit Food-Komponente laut Server-Registry, Kandidaten aus dem letzten `/inventory`).
   - `chat` = `/chat?text=…` (Nachricht kommt als echter Spielerchat).
   - `compactState`: aus einem Cache `volatile JsonObject lastState`, den jeder `/state`-Poll von `RemoteActionTask`/
     `RemoteQueryTask` aktualisiert; ist der Cache älter als 5 s, wird `"stale":true` mitgegeben. Kein HTTP im Aufruf.
   - `takeDeathNotice`: Connector-`/state` bekommt in dieser Story `"deaths":n,"lastDeath":"<Todesnachricht>"`
     (Client: Text aus `DeathScreen`, den `tick()` heute nur schließt); steigt `deaths`, liefert `RemoteBody` die Nachricht einmal.
   - `supports(name)`: Freigabeliste `get_state, inventory, move_to, mine_block, place_block, chat, craft, attack,
     use_block, equip, drop, eat, find_entities, scan_blocks, interact_entity, finish` plus alle Body-unabhängigen Tools
     (`GuideTools`, `ResearchTools`, `MemoryTools`). Nicht freigegeben (Folge-Stories): `mine_nearest`, `container`,
     `collect_items`, `build_box`, `ensure_item`, `enter_portal`, `shoot`.
4. **Connector: `GET /scan?block=minecraft:oak_log&radius=8&limit=10`** (neu in `connector/mod`, Klasse `BlockScanView`):
   gleiche Semantik und Antwortform wie das Server-Tool `scan_blocks` (`mode:"histogram"` ohne `block`, sonst
   `blocks:[{pos,block,distance}]`), Radius max. 24, nur geladene Chunks (`level.hasChunkAt`), Tags `#minecraft:logs`
   über `BuiltInRegistries.BLOCK`/`TagKey` auflösen.
5. **`CoreTools`**: Die genannten Tools rufen `AIBrainConfig.body().<methode>(bot, …)`; vorher
   `if (!body.supports(name)) return ToolCallResult.error("not available on the remote body");`.
6. **`ToolRegistry.schemas()`** → neue Überladung `schemas(BodyBackend body)`, filtert per `supports`. `AgentController.sendRequest()`
   nutzt sie, damit das LLM im Remote-Modus nur verfügbare Tools sieht.
7. **`AgentController`**:
   - `tick()`: Fehlender lokaler Bot ist nur ein Fehler, wenn `body.requiresLocalBot()`.
   - `withState(bot, payload)` → `payload + "\nstate:" + body.compactState(bot)`.
   - Todesmeldung: zusätzlich `body.takeDeathNotice()` prüfen und wie heute als `[event]` in die History schreiben.
   - `broadcast()`: ohne lokalen Bot über `MinecraftServer` aus dem Tick-Parameter (heute schon `tick(MinecraftServer server)`) statt über `bot.level()`.
8. **`/aibrain`-Kommandos** (`src/main/java/gg/kai/aibrain/command/BotCommands.java`): `task` darf im Remote-Modus ohne lokalen Bot starten; `status` zeigt `body: remote (<url>)` und das letzte `compactState`.
9. **Doku:** KNOWN_ISSUES #22 schließen, HANDOVER §4 B2 „Körper umschalten" um die Tool-Liste ergänzen.

## Akzeptanzkriterien
- [ ] AC1 `./gradlew build` grün; `RemoteBodyTest` um neue Fälle erweitert und grün; bestehende Tests unverändert grün.
- [ ] AC2 Remote-Modus, lokaler Bot entfernt (RCON `aibrain remove`; Prüfung: `data get entity AIBrain Pos` → „No entity was found"),
      `aibrain task "Craft 4 oak planks from the log in your inventory"` mit 1 `oak_log` beim Connector-Spieler
      (`give headlessbot minecraft:oak_log 1`) → NBT des Connector-Spielers: 4 `oak_planks`, 0 `oak_log`; der Task endet nicht mit `virtual player disappeared`.
- [ ] AC3 Remote-Modus mit zusätzlich gespawntem lokalem Bot, der 10 `oak_log` hat: derselbe Task ändert das **lokale** Inventar nicht
      (NBT `AIBrain` vorher = nachher) – Gegenprobe zum Beleg aus KNOWN_ISSUES #22.
- [ ] AC4 Remote-Modus: `aibrain task "Kill the zombie near you"` mit per RCON beschworenem Zombie neben dem Connector → Scoreboard `minecraft.killed:minecraft.zombie` für `headlessbot` = 1.
- [ ] AC5 Jeder `state:`-Anhang im Agent-Log (`logs/latest.log`, Zeilen mit `state:`) enthält im Remote-Modus die Position des Connector-Spielers (±1 Block zu RCON `data get entity headlessbot Pos`).
- [ ] AC6 Das an das LLM gesendete Tool-Schema enthält im Remote-Modus keine nicht freigegebenen Tools (Unit-Test auf `schemas(remoteBody)`).
- [ ] AC7 Stirbt der Connector-Spieler (RCON `kill headlessbot`), erscheint im nächsten Request ein `[event]` mit der Todesnachricht; der Agent läuft weiter.

## Testplan
- **Unit:**
  - `src/test/java/gg/kai/aibrain/body/RemoteBodyTest.java`: Stub um `/inventory`, `/entities`, `/scan`, `/attack`, `/craft`, `/equip`, `/drop`, `/use` erweitern;
    Fälle: Query-Task liefert Stub-JSON mit `body:remote`; `craft` endet erst bei passender `seq` (alte `seq` mit `crafted` wird ignoriert);
    `action.result` wird übernommen; `compactState` blockiert nicht (Stub mit 3 s Verzögerung, Aufruf < 50 ms) und meldet `stale`.
  - `src/test/java/gg/kai/aibrain/agent/ToolSchemaFilterTest.java` (neu): `schemas(remote)` ohne `container`/`build_box`, `schemas(local)` vollständig.
  - `BotDeathTest` (bestehend) erweitern: Remote-Todesnotiz erzeugt genau ein `[event]`.
- **Live:** `scripts/remote_parity_test.py` (neu): Docker-Stack (`mc` + `connector`), `body.mode=remote` in `docker/mc-data/config/aibrain.json`,
  `docker compose restart mc`, dann AC2–AC5, AC7 per RCON/NBT; Lauf als `remote-parity` in `state/runs.jsonl`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| **A (empfohlen):** `BodyBackend` breit machen, nicht unterstützte Tools je Körper ausblenden | Ein Gehirn, ein Tool-Satz, ehrlich gegenüber dem LLM | Viele Methoden im Interface | Standard (VISION-Entscheidung) |
| B: Zweites Tool-Set „remote_*" | Kein Umbau von `CoreTools` | Doppelte Tools, Prompt wird größer, LLM verwechselt sie | Nicht wählen |
| C: Python-Agent (`scripts/connector_agent.py`) als Remote-Gehirn ausbauen | Schon vorhanden | Widerspricht „ein Java-Agent"; doppelte Skills/Memory | Nur Prototypen |

**Was wäre, wenn …**
- … der Connector während eines Tools nicht erreichbar ist → `RemoteActionTask` meldet `connector unreachable at …` (vorhanden); der Agent bekommt das als Tool-Fehler, nicht als Tod; nach 3 aufeinanderfolgenden Unerreichbar-Fehlern beendet `AgentController` mit `FAIL agent: remote body unreachable`.
- … lokaler und Remote-Spieler auf **demselben** Server stehen (Docker-Testaufbau) → `scan_blocks` liefert dieselbe Welt, aber Positionen kommen ausschließlich vom Remote-Körper; AC3 prüft, dass nichts lokal wirkt.
- … ein Connector älterer Version ohne `action`/`seq` antwortet → Fallback auf `detail`-Präfixe; `RemoteBody` loggt einmal `connector without action protocol`.
- … das LLM ein ausgeblendetes Tool aus alter History aufruft → Fehlertext nennt die Alternative (z. B. `mine_nearest` → „use scan_blocks + mine_block").
- … Inventar-Ergebnisse veraltet sind (KNOWN_ISSUES #17) → Remote-Ergebnisse kommen erst nach Server-Bestätigung (CON-3), `inventory` fragt immer frisch.

## Risiken und offene Fragen
- `CoreTools.java` (899 Zeilen) wird stark umgebaut; erst `LocalBody` verhaltensneutral extrahieren und Selftest laufen lassen, dann Remote ergänzen (zwei Commits).
- (?) Ob der Todestext des `DeathScreen` im Client zuverlässig lesbar ist (sonst nur „died").
- Folge-Stories für `mine_nearest`, `collect_items`, `container`, `shoot`, `build_box` remote (BOT-/CON-Epic, IDs offen).

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
Zusätzlich: KNOWN_ISSUES #22 geschlossen, TODO P0-3 AC um Inventar/Kampf ergänzt und belegt.
