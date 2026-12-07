# CMP-2 · Companion-Gedächtnis: Spieler, Basis, Truhen, Wegpunkte, Absprachen

| Feld | Wert |
|---|---|
| **Epic** | CMP – Companion-Kern |
| **Priorität** | P1 |
| **Horizont** | H2 (Stufe C1, siehe `docs/VISION.md` §1) |
| **Aufwand** | L (3–5 Tage) |
| **Abhängig von** | – (Grundlage für CMP-1, CMP-3, CMP-4) |
| **Quelle** | VISION §1 C1 („merkt sich Spieler, Basis, Kisteninhalte, Wegpunkte und Absprachen"), VISION §3 Rechtesystem, CURRICULUM S1 „Lager" und S5 „Koordinaten & Wegpunkte", KNOWN_ISSUES #4 (Grenze: kein Speichern bei Absturz), TODO P2 „Persistenz", „Karten/Koordinaten" |
| **Status** | offen |

## User Story
Als Spieler, der mit dem Companion zusammen spielt, möchte ich, dass er sich Mitspieler, unsere
Basis, den Inhalt unserer Truhen, Wegpunkte und unsere Absprachen merkt („Diamanten in die
linke Truhe"). Das soll auch über einen Serverneustart hinweg gelten, damit ich ihm nichts
zweimal sagen muss.

## Ausgangslage (Ist-Zustand)
- **`memory/MemoryStore.java`** ist ein flacher Key/Value-Speicher (`config/aibrain/memory.json`,
  max. 200 Einträge, FIFO-Verdrängung). Er wird nur über die Tools `remember`/`recall`
  (`agent/tools/MemoryTools.java`) benutzt. Er wird **nicht** in den Prompt injiziert und
  kennt keine Typen, Koordinaten, Dimensionen oder Rollen. Der Inhalt im Docker-Stand ist
  ein einziger Eintrag:
  `{"crafting_table_location": "Crafting table placed at 19, 25, 15 (spruce planks base area)"}`.
- **`memory/SkillStore.java`** liefert mit `promptBlock(task)` den einzigen Gedächtnisblock im
  System-Prompt (`AgentController.submit`, Zeile mit `systemPrompt() + SkillStore.promptBlock(task)`).
- **Truhen:** Das Tool `container` (`CoreTools.containerTool`) verschiebt Items, merkt sich aber
  nichts. Es liest `level.getBlockEntity(pos) instanceof Container` und sieht deshalb bei einer
  Doppeltruhe nur **eine Hälfte**.
- **Spieler/Rechte:** Es gibt keine. Jeder mit `COMMANDS_ADMIN` steuert über `/aibrain`, Chat wird
  nicht ausgewertet (kein `ServerMessageEvents`-Listener im Code).
- **Neustart:** `AIBrainMod` registriert `SERVER_STOPPING → BotManager.onServerStopping → remove()`.
  Das sichert das Inventar in `config/aibrain/<name>-inventory.json`. Nach dem Start erscheint der
  Bot aber **nicht** von selbst. Jemand muss `/aibrain spawn <name>` geben, und Position und
  Auftrag sind verloren. Damit ist das C1-Kriterium „hält Absprachen über einen Serverneustart"
  heute nicht erfüllbar.

## Ziel (Soll-Zustand)
- Ein typisiertes, versioniertes Gedächtnis pro Bot unter
  `config/aibrain/companion/<botName>/memory.json` (JSON-Schema unten), atomar geschrieben.
- Eine Sitzungsdatei `config/aibrain/companion/<botName>/session.json` (letzte Position,
  Dimension, Blickrichtung, Modus aus CMP-1, Job-Queue). Damit **spawnt der Bot nach dem
  Serverstart selbst** an der letzten Stelle.
- Ein kompakter Gedächtnisblock (≤ 1 500 Zeichen) in jedem Agenten-Prompt: wer fragt, Basis,
  nahe Wegpunkte, relevante Truhen und alle aktiven Absprachen.
- Absprachen vom Typ `route_item` werden **deterministisch** eingehalten: Das neue Tool
  `store_inventory` legt Items nach Regeln ab, nicht nach Laune des LLM.
- Rollen `owner | friend | guest` als Grundlage für das Rechtesystem (VISION §3), genutzt von
  CMP-1 und CMP-3.

## Umsetzung
1. **Paket `gg.kai.aibrain.companion.memory` anlegen:**
   - `CompanionMemory.java`: statische Fassade, nur auf dem Server-Thread benutzen.
     ```java
     public static void load(String botName);            // beim Spawn
     public static void flush();                          // sofort schreiben
     public static void tick(MinecraftServer s);          // Debounce: schreibt 5 s nach letzter Änderung
     public static Role roleOf(UUID player);              // unbekannt -> GUEST
     public static void setRole(UUID id, String name, Role role);
     public static void seePlayer(ServerPlayer p);        // lastSeen/lastPos, alle 200 Ticks
     public static Optional<Base> primaryBase();
     public static Base setBase(String name, ResourceKey<Level> dim, BlockPos center, int radius, String by);
     public static Waypoint addWaypoint(String name, WaypointKind kind, ResourceKey<Level> dim, BlockPos pos, String by, String note);
     public static ContainerRecord observeContainer(ServerLevel level, BlockPos pos, String source); // Snapshot
     public static Agreement addAgreement(String text, Rule rule, String by);
     public static boolean forget(String id);
     public static String promptBlock(String task, ServerPlayer requester, BlockPos botPos, ResourceKey<Level> dim);
     ```
   - Records: `PlayerRecord`, `Base`, `Waypoint`, `ContainerRecord`, `Agreement`, `Rule`
     (sealed interface mit `RouteItem`, `DoNotTouch`, `KeepStock`, `Custom`), Enums `Role`, `WaypointKind`.
   - `MemoryCodec.java`: Gson-(De)Serialisierung plus Validierung gegen die Grenzen unten. Ist die
     Datei unlesbar, wird sie nach `memory.json.broken-<epochMillis>` umbenannt. Danach geht es
     mit einem leeren Gedächtnis weiter (Log-WARN). Ein Absturz ist keine Option.
   - `CompanionSession.java`: liest und schreibt `session.json`, dazu generisch
     `put(String key, JsonElement)` / `get(String key)` für CMP-1 (`mode`, `work`).
   - Schreiben immer atomar: `memory.json.tmp` schreiben, dann
     `Files.move(tmp, file, ATOMIC_MOVE, REPLACE_EXISTING)`.
2. **Datenmodell `memory.json` (JSON-Schema, draft 2020-12):**
   ```json
   {
     "$schema": "https://json-schema.org/draft/2020-12/schema",
     "$id": "aibrain/companion-memory/v1",
     "type": "object",
     "required": ["version", "bot", "updatedAt", "players", "bases", "containers", "waypoints", "agreements"],
     "additionalProperties": false,
     "$defs": {
       "dim":  { "type": "string", "pattern": "^[a-z0-9_.-]+:[a-z0-9_/.-]+$" },
       "pos":  { "type": "object", "required": ["x","y","z"], "additionalProperties": false,
                 "properties": { "x": {"type":"integer"}, "y": {"type":"integer"}, "z": {"type":"integer"} } },
       "time": { "type": "string", "format": "date-time" },
       "id":   { "type": "string", "pattern": "^(p|b|c|w|a)-[0-9a-z]{6,12}$" },
       "itemId": { "type": "string", "pattern": "^#?[a-z0-9_.-]+:[a-z0-9_/.-]+$" }
     },
     "properties": {
       "version": { "const": 1 },
       "bot": { "type": "string", "pattern": "^[A-Za-z0-9_]{3,16}$" },
       "updatedAt": { "$ref": "#/$defs/time" },
       "players": { "type": "array", "maxItems": 64, "items": {
         "type": "object", "required": ["uuid","name","role","firstSeen"], "additionalProperties": false,
         "properties": {
           "uuid": { "type": "string", "format": "uuid" },
           "name": { "type": "string", "pattern": "^[A-Za-z0-9_]{3,16}$" },
           "role": { "enum": ["owner","friend","guest"] },
           "firstSeen": { "$ref": "#/$defs/time" },
           "lastSeen":  { "$ref": "#/$defs/time" },
           "lastPos": { "type": "object", "properties": { "dim": {"$ref":"#/$defs/dim"}, "pos": {"$ref":"#/$defs/pos"} } },
           "preferences": { "type": "array", "maxItems": 10, "items": { "type": "string", "maxLength": 160 } }
         } } },
       "bases": { "type": "array", "maxItems": 8, "items": {
         "type": "object", "required": ["id","name","dim","center","radius","primary","createdBy","createdAt"], "additionalProperties": false,
         "properties": {
           "id": {"$ref":"#/$defs/id"}, "name": {"type":"string","maxLength":40},
           "dim": {"$ref":"#/$defs/dim"}, "center": {"$ref":"#/$defs/pos"},
           "radius": {"type":"integer","minimum":4,"maximum":64},
           "bed": {"$ref":"#/$defs/pos"}, "door": {"$ref":"#/$defs/pos"},
           "primary": {"type":"boolean"},
           "createdBy": {"type":"string"}, "createdAt": {"$ref":"#/$defs/time"}
         } } },
       "containers": { "type": "array", "maxItems": 256, "items": {
         "type": "object", "required": ["id","dim","pos","block","contents","observedAt","source"], "additionalProperties": false,
         "properties": {
           "id": {"$ref":"#/$defs/id"}, "dim": {"$ref":"#/$defs/dim"}, "pos": {"$ref":"#/$defs/pos"},
           "pairPos": {"$ref":"#/$defs/pos"},
           "block": {"$ref":"#/$defs/itemId"},
           "label": {"type":"string","maxLength":60},
           "category": {"enum": ["ores","wood","stone","food","mob_drops","tools","unsorted","other"]},
           "baseId": {"$ref":"#/$defs/id"},
           "contents": { "type":"object", "propertyNames": {"$ref":"#/$defs/itemId"},
                         "additionalProperties": {"type":"integer","minimum":1} },
           "slotsUsed": {"type":"integer","minimum":0}, "slotsTotal": {"type":"integer","minimum":1},
           "observedAt": {"$ref":"#/$defs/time"},
           "source": {"enum": ["deposit","withdraw","inspect","store_inventory"]},
           "missing": {"type":"boolean"}
         } } },
       "waypoints": { "type": "array", "maxItems": 128, "items": {
         "type": "object", "required": ["id","name","kind","dim","pos","createdBy","createdAt"], "additionalProperties": false,
         "properties": {
           "id": {"$ref":"#/$defs/id"}, "name": {"type":"string","maxLength":40},
           "kind": {"enum": ["base","portal","mine","farm","poi","death","custom"]},
           "dim": {"$ref":"#/$defs/dim"}, "pos": {"$ref":"#/$defs/pos"},
           "note": {"type":"string","maxLength":160},
           "createdBy": {"type":"string"}, "createdAt": {"$ref":"#/$defs/time"},
           "lastVisited": {"$ref":"#/$defs/time"}
         } } },
       "agreements": { "type": "array", "maxItems": 64, "items": {
         "type": "object", "required": ["id","text","rule","createdBy","createdAt","active"], "additionalProperties": false,
         "properties": {
           "id": {"$ref":"#/$defs/id"},
           "text": {"type":"string","maxLength":200},
           "rule": { "oneOf": [
             { "type":"object","required":["type","item","containerId"],"additionalProperties":false,
               "properties": {"type":{"const":"route_item"},"item":{"$ref":"#/$defs/itemId"},"containerId":{"$ref":"#/$defs/id"}} },
             { "type":"object","required":["type"],"additionalProperties":false,
               "properties": {"type":{"const":"do_not_touch"},"containerId":{"$ref":"#/$defs/id"},
                              "dim":{"$ref":"#/$defs/dim"},"min":{"$ref":"#/$defs/pos"},"max":{"$ref":"#/$defs/pos"}} },
             { "type":"object","required":["type","item","min"],"additionalProperties":false,
               "properties": {"type":{"const":"keep_stock"},"item":{"$ref":"#/$defs/itemId"},"min":{"type":"integer","minimum":1,"maximum":2304}} },
             { "type":"object","required":["type"],"additionalProperties":false,
               "properties": {"type":{"const":"custom"}} } ] },
           "createdBy": {"type":"string"}, "createdAt": {"$ref":"#/$defs/time"},
           "active": {"type":"boolean"}, "expiresAt": {"$ref":"#/$defs/time"},
           "lastAppliedAt": {"$ref":"#/$defs/time"},
           "applied": {"type":"integer","minimum":0}
         } } }
     }
   }
   ```
   Die Schemadatei liegt zusätzlich als `src/main/resources/aibrain/companion-memory.schema.json`
   im Jar (Doku und Test-Fixture, keine Laufzeit-Validierung per Bibliothek). Werden Grenzen
   überschritten, fliegen zuerst `custom`-Absprachen ohne `lastAppliedAt` und dann die ältesten
   Container mit `missing=true` heraus. Spieler mit Rolle `owner` oder `friend` werden nie verdrängt.
3. **`session.json`** (eigene Datei, weil sie sich oft ändert):
   ```json
   {"version":1,"bot":"Max","dim":"minecraft:overworld","pos":[10.5,64.0,-3.5],"yaw":90.0,"pitch":0.0,
    "savedAt":"2026-12-07T10:00:00Z","mode":{…CMP-1…},"work":[…CMP-1…]}
   ```
   Wird alle 600 Ticks und in `SERVER_STOPPING` geschrieben. Diese Methode ruft
   `CompanionSession.saveFromBot(bot)` **vor** `BotManager.remove()` auf.
4. **Auto-Spawn nach Serverstart:** In `AIBrainMod.onInitialize` den Hook
   `ServerLifecycleEvents.SERVER_STARTED` um `CompanionBoot::onStarted` ergänzen. Bei
   `companion.autoSpawn=true` (Default `true`) und vorhandener `session.json` des Bots
   `companion.botName` (Default: zuletzt gespawnter Name, in `config/aibrain/companion/last.json`)
   folgt **nach 100 Ticks** (Chunks geladen) ein `BotManager.spawn(server, level(dim), pos, yaw, pitch, name)`.
   Danach `CompanionMemory.load(name)` und das Event `CompanionEvents.SESSION_RESTORED`, auf das
   CMP-1 den Modus zurücksetzt. Ein manuelles `/aibrain spawn <name>` lädt ebenfalls
   `CompanionMemory.load(name)`.
5. **Inventar-Schutz bei Absturz:** `BotManager.saveInventoryToDisk` zusätzlich alle 1 200 Ticks
   aus `CompanionMemory.tick` aufrufen (nur wenn sich `lastKnownInventory` geändert hat). Damit
   schließt sich die Grenze aus KNOWN_ISSUES #4. Hinweis: Die vanilla `playerdata` bleibt die
   führende Quelle. Die JSON-Kopie ist eine Rückfallebene.
6. **Truhen beobachten:**
   - In `CoreTools.containerTool` nach `deposit`/`withdraw` die Methode
     `CompanionMemory.observeContainer(level, pos, action)` aufrufen.
   - Doppeltruhen über `ChestBlock.getContainer(...)` (kombinierter Container) (?) behandeln. Gespeichert wird `pos`
     = Hälfte mit kleinerem (x, z) und `pairPos` = andere Hälfte. Dabei denselben Bug im
     `container`-Tool mitbeheben (bisher wird nur eine Hälfte gefüllt).
   - **Label** aus einem Schild direkt an der Truhe oder darüber
     (`SignBlockEntity`, Vorderseite, Zeilen verbunden).
   - **Kategorie** aus dem Label per Stichwort (`erz|ore → ores`, `holz|wood → wood`, …),
     sonst `null`.
   - Neues Tool `inspect_container(x,y,z)`: Der Bot läuft per `MoveToTask` in Reichweite
     (≤ 4,5 Blöcke), liest dann den Inhalt und schreibt einen Snapshot mit `source=inspect`.
     Ohne Reichweite wird **nicht** gelesen, damit der Bot nicht hellsieht.
   - Steht an der Position kein Container mehr: `missing=true` setzen und `ok:false` zurückgeben.
7. **Tools (in `agent/tools/CompanionTools.java`, registriert in `AgentController` static-Block):**

   | Tool | Parameter | Wirkung |
   |---|---|---|
   | `memory_query` | `kind` (`players`,`bases`,`containers`,`waypoints`,`agreements`,`all`), `query?`, `near_player?`, `limit?` (≤ 20) | Liest Einträge, sortiert nach Distanz zum Bot. Mit `near_player` bekommt jeder Container `relative`: `left`/`right`/`front`/`behind`, berechnet aus der Blickrichtung (Yaw) dieses Spielers. Das löst „linke Truhe" auf |
   | `mark_waypoint` | `name`, `kind`, `x?,y?,z?` | Ohne Koordinaten gilt die Bot-Position |
   | `set_base` | `name`, `radius` (4–64), `x?,y?,z?` | Setzt die Basis, die erste wird `primary` |
   | `add_agreement` | `text`, `rule` (Objekt wie im Schema) | Prüft, ob `containerId` existiert. `route_item` mit unbekanntem Container → `ok:false` mit Hinweis auf `memory_query` |
   | `forget` | `id` | Löscht einen Eintrag (nur für den Auftraggeber mit Rolle ≥ friend, siehe 9.) |
   | `inspect_container` | `x,y,z` | siehe 6. |
   | `store_inventory` | `base?`, `keep?` (Liste Item-IDs) | Deterministischer `StoreInventoryTask`, siehe 8. |
8. **`bot/tasks/StoreInventoryTask.java`** (deterministisch, ohne LLM): Für jeden Stack, der nicht
   in `keep`, nicht ausgerüstet und nicht durch eine `keep_stock`-Regel reserviert ist, gilt
   diese Reihenfolge:
   (1) aktive `route_item`-Regel → dieser Container,
   (2) Container der Basis mit passender `category`,
   (3) Container mit Label „Unsortiert"/„unsorted",
   (4) sonst bleibt der Stack im Inventar und kommt in `unplaced`.
   Je Container: hinlaufen (`MoveToTask`), einlagern (`CoreTools.deposit`), Snapshot.
   Ergebnis-JSON:
   `{"ok":true,"moved":{"minecraft:diamond":3},"by_rule":["a-…"],"unplaced":{"minecraft:dirt":12}}`.
   Bei `route_item` werden `lastAppliedAt` und `applied` aktualisiert.
   `do_not_touch` wird hier (keine Entnahme) **und** in `CoreTools.containerTool` (withdraw →
   `ok:false, error:"agreement a-… forbids touching this container"`) durchgesetzt.
   Bereichs-`do_not_touch` gibt `NavTerrain.breakCost` für Blöcke im Bereich den Wert `-1`
   (gleiche Stelle wie die Schutzliste aus KNOWN_ISSUES #23).
9. **Rollen und Spieler:**
   - `ServerPlayConnectionEvents.JOIN` → `CompanionMemory.seePlayer`.
   - Die Rolle `owner` setzt `/aibrain player role <name> owner|friend|guest` (nur OP, auch per
     RCON). Alternativ gilt der Config-Wert `companion.owner` beim ersten Laden.
   - Es gibt genau einen `owner`. Ein neuer Owner stuft den alten zu `friend` herab.
   - Agenten-Aufgaben bekommen den Auftraggeber mit: neue Überladung
     `AgentController.submit(String task, ServerPlayer requester)`, das bisherige `submit(task)`
     bedeutet `requester=null` = Konsole/RCON = Owner-Rechte.
10. **Prompt-Abruf:** In `AgentController.submit` steht der Block direkt nach dem Skill-Block:
    `systemPrompt() + SkillStore.promptBlock(task) + CompanionMemory.promptBlock(task, requester, bot.blockPosition(), bot.level().dimension())`.
    Format (Beispiel, hart begrenzt auf 1 500 Zeichen, sonst werden Zeilen von unten gekürzt):
    ```text
    COMPANION MEMORY (facts you observed earlier; verify before relying on counts)
    requester: Kai (owner). others: Tim (friend)
    base "Haus" overworld 10 64 -3 r16 (door 10 64 4)
    agreements (MUST follow):
    - a-7f3k2q: route_item minecraft:diamond -> c-9x1m0a "Erze" 8 64 -6  ("Diamanten in die linke Truhe")
    containers relevant to task:
    - c-9x1m0a 8 64 -6 "Erze": diamond 2, iron_ingot 14 (seen 2 h ago)
    waypoints near you: m-… "Mine 1" 40 -54 12 (32 blocks)
    use memory_query for more; use store_inventory to put items away by these rules.
    ```
    Container gelten als relevant, wenn ein Item-Wort aus der Aufgabe (Token ≥ 3 Zeichen gegen
    Item-Pfad, z. B. `diamant`→`diamond` über eine kleine DE→EN-Liste in `ItemAliases.java`)
    vorkommt, sonst zählen die 3 nächsten. Altersangabe `seen N min/h ago`.
11. **Befehle (`BotCommands`):**
    - `/aibrain memory` → Zusammenfassung mit Anzahlen.
    - `/aibrain memory dump` → Pfad der Datei und Byte-Größe.
    - `/aibrain memory forget <id>`
    - `/aibrain player role <name> <role>`
    - `/aibrain base set <name> <radius>` (an Position des Aufrufers)
    - `/aibrain waypoint add <name> <kind>` (an Position des Aufrufers)

    Die Web-Allowlist (`web/src/lib/agent.ts`) bekommt nur `^aibrain memory$`. Ein
    Gedächtnis-Panel im Web gehört ins WEB-Epic.
12. **Chat-Kurzbefehle** (Parser aus CMP-1, deterministisch):
    - „`<Bot>`, das ist die Basis" → `set_base` an Spielerposition, Radius 16
    - „`<Bot>`, merk dir hier `<Name>`" → Wegpunkt `custom`

    Absprachen in freier Sprache („Diamanten immer in die linke Truhe") gehen über den Agenten.
    Er löst sie mit `memory_query(near_player)` auf und speichert per `add_agreement`. Ist die
    Zuordnung nicht eindeutig (zwei Container `left`), muss er per `chat` nachfragen (Prompt-Regel
    in `systemPrompt()` ergänzen).

## Akzeptanzkriterien
Geprüft per RCON, Dateiinhalt und Weltzustand, nie über die Agentenantwort. Testaufbau im Docker-Stack: zwei Truhen
nebeneinander bei `8 64 -6` (links aus Sicht eines Spielers, der nach Norden schaut) und
`12 64 -6` (rechts), Owner `headlessbot` (Connector-Client).
- [ ] **AC1 Schema:** Nach `/aibrain base set Haus 16`, einem Wegpunkt, einem `container`-Deposit
  und einer Absprache validiert `docker/mc-data/config/aibrain/companion/Max/memory.json` gegen
  `companion-memory.schema.json` (`python3 -m jsonschema`, Exit 0).
- [ ] **AC2 Truhen-Snapshot:** Nach `container deposit` von 5 `cobblestone` in eine Doppeltruhe
  ist `contents["minecraft:cobblestone"]` in der JSON gleich der Summe aus
  `data get block <pos> Items` und `data get block <pairPos> Items`.
- [ ] **AC3 Auto-Spawn:** `docker compose restart mc`. Spätestens 30 s nach „Done" im Log liefert
  `list` den Namen `Max`. `data get entity Max Pos` liegt ≤ 1,5 Blöcke von `session.json.pos`.
  Die Inventar-NBT ist gleich der vor dem Neustart (Item-IDs und Anzahlen).
- [ ] **AC4 Absprache über Neustart:**
  - Ablauf: Owner sagt im Chat (`curl 127.0.0.1:18799/chat?text=Max,%20Diamanten%20immer%20in%20die%20linke%20Truhe`),
    dann folgt `docker compose restart mc`. Testharness: `give Max minecraft:diamond 3` und
    `give Max minecraft:cobblestone 10`. Dann `/aibrain task "Räum dein Inventar in die Basis"`.
  - Prüfung: `execute if items block 8 64 -6 container.* minecraft:diamond` → `Test passed`,
    Anzahl 3 per `data get block 8 64 -6 Items`. `execute if items block 12 64 -6 container.* minecraft:diamond` → `Test failed`.
- [ ] **AC5 Nicht anfassen:**
  - Ablauf: Absprache `do_not_touch` auf die rechte Truhe, darin 4 `iron_ingot`, dann
    `/aibrain task "Hol dir 4 Eisenbarren"`.
  - Prüfung: Die Truhe enthält danach weiter 4 `iron_ingot` (`data get block 12 64 -6 Items`).
- [ ] **AC6 Prompt-Block:** Unit-Test: `promptBlock` mit 300 Containern, 64 Absprachen und
  128 Wegpunkten ist ≤ 1 500 Zeichen und enthält **alle** aktiven `route_item`- und
  `do_not_touch`-Absprachen.
- [ ] **AC7 Kaputte Datei:** Ist `memory.json` mit `{` überschrieben, startet der Server
  trotzdem. Die Datei `memory.json.broken-*` existiert, `/aibrain memory` meldet 0 Einträge.

## Testplan
- **Unit (`src/test/java/gg/kai/aibrain/companion/memory/`):**
  - `MemoryCodecTest`: Roundtrip, Grenzen, Verdrängungsreihenfolge, kaputte Datei.
  - `PromptBlockTest`: Längenlimit, Pflichtzeilen, Alter.
  - `RelativeDirectionTest`: Yaw 180° (Nord) mit Containern bei x−2/x+2 ergibt left/right. Yaw-Konvention von MC: 0 = Süd, 90 = West.
  - `StoreInventoryPlanTest`: reine Planungsfunktion
    `plan(Map<Item,Integer>, List<Agreement>, List<ContainerRecord>)` → Zuordnung.
  - `ItemAliasesTest`.
- **Live:** neues Skript `scripts/companion_memory_test.py`:
  - Ablauf: setzt die Truhen per `setblock` (nur Setup), steuert den Owner über die
    Connector-API, führt AC2–AC5 aus, ruft `docker compose restart mc` auf, prüft per
    `scripts/rcon.py` und validiert die JSON.
  - Ergebnis: Eintrag `companion-memory` in `state/runs.jsonl`.
  - Erwartet: alle Checks `PASS`, keine `/give` außer dem dokumentierten Diamant-Setup.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| **A (empfohlen):** Typisiertes JSON pro Bot + Sitzungsdatei, deterministisches `store_inventory` | Lesbar, diffbar, ohne Abhängigkeit, Absprachen werden sicher eingehalten | Eigene Grenzen- und Migrationslogik nötig | Jetzt, ein Bot pro Server, ≤ einige hundert Einträge |
| B: Bestehenden `MemoryStore` (Key/Value) mit Konventionen erweitern | Kaum Code | Keine Typen, keine Koordinaten-Abfragen, Absprachen nur als Text, LLM muss alles parsen | Nur als Notlösung |
| C: SQLite (`config/aibrain/companion.db`) | Abfragen, viele Einträge, mehrere Bots (C4) | Treiber-Jar im Mod, schlechter lesbar, Migrationen | Ab C4 oder > 5 000 Einträgen |
| D: Gedächtnis in Welt-NBT (PersistentState/SavedData) | Wandert mit Welt-Backups | Schwer von außen zu prüfen und zu editieren, an die Welt gebunden | Wenn Hosting (H3) Welt-Backups als einzige Sicherung hat (?) |

**Was wäre, wenn …**
- … **das Gedächtnis dem Weltzustand widerspricht** (Truhe laut JSON mit 2 Diamanten, real leer,
  weil ein Spieler sie geleert hat)? → Das Gedächtnis gilt nur als Hinweis mit Alter. Jede
  Aktion auf dem Container (`container`, `store_inventory`, `inspect_container`) überschreibt
  den Snapshot mit dem echten Inhalt. Weichen die Zahlen ab, bekommt das Tool-Ergebnis
  `"memory_corrected":{"minecraft:diamond":{"was":2,"now":0}}`. Der Prompt sagt ausdrücklich
  „verify before relying on counts".
- … **die Truhe aus einer Absprache nicht mehr existiert** (abgebaut, explodiert)? →
  Der Container bekommt `missing=true`, die Absprache bleibt `active`, wird aber nicht
  angewendet. `store_inventory` legt die Items in „Unsortiert" und meldet
  `"agreement_broken":"a-…"`. CMP-3 schickt dem Ersteller **einmal** eine Chat-Warnung.
- … **zwei Spieler widersprüchliche Absprachen treffen** (Kai: Diamanten links, Tim: rechts)?
  → Pro `item` gibt es höchstens eine aktive `route_item`-Regel. Die höhere Rolle gewinnt
  (owner > friend), bei gleicher Rolle die neuere. Die ältere wird `active=false`, und der
  Bot sagt es dem Verlierer im Chat. Gäste (`guest`) dürfen keine Absprachen anlegen.
- … **der Server abstürzt** (kein `SERVER_STOPPING`)? → Höchstens 30 s Gedächtnis
  (Debounce 5 s) und 60 s Inventar-Kopie gehen verloren. `session.json` ist höchstens 30 s alt.
  Die vanilla-`playerdata` des Bots ist ohnehin aktuell.
- … **der Bot umbenannt wird** (CMP-3 Persona mit anderem Namen)? → Ein neuer Name ist eine
  neue Identität (Offline-UUID hängt am Namen). `/aibrain persona rename` (CMP-3) kopiert
  `companion/<alt>/` nach `companion/<neu>/`, ohne automatisches Löschen.
- … **eine Dimension entladen ist** (Truhe im Nether, Bot in der Overworld)? → Es wird nur
  gelesen, was der Bot in Reichweite hat. Der Snapshot bleibt mit Alter stehen, und
  Chunk-Forceload gibt es nicht.

## Risiken und offene Fragen
- (?) API-Namen in 26.3 (Mojang-Mappings): `ChestBlock.getContainer`, `SignBlockEntity#getFrontText`, `ServerPlayConnectionEvents.JOIN` in Fabric API 0.169. Vor dem Start im dekompilierten Jar prüfen (`minecraft-modding`-Skill).
- (?) Ein Gedächtnis pro Bot oder eins pro Server, das alle Bots teilen (C4)? Empfehlung: pro
  Bot jetzt, Basen/Wegpunkte später in `companion/_shared/` auslagern.
- Datenschutz: Spielernamen und Positionen liegen im Klartext im Config-Ordner. Für Hosting (H3)
  braucht es eine Löschfunktion pro Spieler (`/aibrain memory forget-player <name>`).
- Die Abbildung „links/rechts" hängt an der Blickrichtung des Sprechers **zum Zeitpunkt der
  Nachricht**. Sie wird deshalb beim Chat-Eingang mitgeschrieben (Parser aus CMP-1 legt `yaw`
  in den Auftragskontext).

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
Zusätzlich: KNOWN_ISSUES #4 um „Auto-Spawn + periodische Sicherung" ergänzen, CAPABILITIES-Zeile
„Companion memory" mit Beleg aus `companion-memory`.
