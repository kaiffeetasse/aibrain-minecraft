# CON-2 · Connector-API: Kampf (`/entities`, `/attack`, `/use`)

| Feld | Wert |
|---|---|
| **Epic** | Connector (CON) |
| **Priorität** | P1 |
| **Horizont** | H1 (Grundkampf ist Teil von S8-Grundlagen in H2; ohne ihn stirbt der Remote-Körper nachts) |
| **Aufwand** | L (3–5 Tage) |
| **Abhängig von** | – (CON-3 nutzt das hier eingeführte Aktionsprotokoll; Waffenwahl per `weapon=` funktioniert schon mit der Hotbar-Auswahl von `/place`) |
| **Quelle** | TODO P1-2, KNOWN_ISSUES #5, KNOWN_ISSUES #22 (`attack` bleibt lokal), BACKLOG #12/#15 (Tod durch Mobs auf dem Weg) |
| **Status** | offen |

## User Story
Als Agent, der über den Connector auf einem fremden Server spielt, möchte ich Entities in der Nähe sehen,
gezielt angreifen und mit ihnen bzw. mit Blöcken interagieren, damit der Companion sich und seinen
Spieler verteidigen, Tiere nutzen und Türen/Truhen/Knöpfe bedienen kann.

## Ausgangslage (Ist-Zustand)
- `connector/mod/src/main/java/gg/kai/connector/ConnectorClient.java` registriert in `startServer()` nur
  `/state`, `/chat`, `/move`, `/goto`, `/stop`, `/mine`, `/place`, `/block`, `/debug`. Es gibt keinen
  Entity-Zugriff und keinen Angriff.
- `/state` (Methode `state()`) liefert `inGame,name,pos,yaw,pitch,health,food,dimension,onGround,path,detail`,
  gebaut mit `String.format`; Entities fehlen.
- Der Server-Mod hat einen ausgereiften Nahkampf (`src/main/java/gg/kai/aibrain/bot/tasks/AttackTask.java`:
  `ATTACK_RANGE 3.0`, `CHASE_RADIUS 24.0`, `NO_HIT_LIMIT 200`, Navigator-Annäherung, Cooldown über
  `getAttackStrengthScale`), aber nur für den lokalen `ServerPlayer`.
- Der Remote-Körper (`src/main/java/gg/kai/aibrain/body/RemoteActionTask.java`) erkennt Ende/Fehler an
  `detail`-Präfixen: Erfolg = `successPrefix`, Fehler = `no path`, `stuck`, `dig timeout`, `failed`.
- Verfügbare Client-API in 26.3 (geprüft mit `javap` auf `connector/versions/26.3/26.3.jar`):
  `MultiPlayerGameMode.attack(Player, Entity)`,
  `MultiPlayerGameMode.interact(Player, Entity, EntityHitResult, InteractionHand)`,
  `MultiPlayerGameMode.useItemOn(LocalPlayer, InteractionHand, BlockHitResult)`,
  `MultiPlayerGameMode.useItem(Player, InteractionHand)`, `releaseUsingItem(Player)`,
  `Player.getAttackStrengthScale(float)`, `Player.entityInteractionRange()`,
  `Player.isWithinEntityInteractionRange(Entity, double)`.
- Die Toten-Erkennung ist bereits da: `tick()` respawnt bei `player.isDeadOrDying()` und setzt `detail="respawned"`.

## Ziel (Soll-Zustand)
- `GET /entities` listet Entities um den Spieler (Typ, Netzwerk-ID, Position, Abstand, Leben, feindlich).
- `GET /attack` greift ein Ziel (ID oder Typ/„hostile") an: hinlaufen per A*, im Cooldown-Takt schlagen,
  bis `count` Ziele tot sind; ehrliche Fehlermeldung bei Ziel verloren/unerreichbar.
- `GET /use` macht einen Rechtsklick auf eine Entity, einen Block oder mit dem gehaltenen Item (optional halten, z. B. Bogen).
- Jede neue Aktion meldet sich über ein eindeutiges Aktionsprotokoll (`seq`, `status`), damit der
  Remote-Körper (CON-4) nie ein altes Ergebnis für ein neues hält.
- Kein Teleport, keine Reichweiten-Tricks: nur das, was ein Spieler mit Maus und Tastatur kann (Anti-Cheat-neutral, VISION „spielt wie ein Mensch").

## Umsetzung
1. **Aktionsprotokoll v2 (neu, rückwärtskompatibel)** in `ConnectorClient`:
   - Feld `private static final AtomicInteger actionSeq` und `volatile ActionStatus current`
     (`record ActionStatus(int seq, String name, String status, JsonObject result)`; `status` ∈ `running|ok|failed|stopped`).
   - Jede Aktions-Antwort (auch bestehende `/goto`, `/mine`, `/place`) bekommt `"seq":<n>`; `/state` bekommt
     `"action":{"seq":n,"name":"attack","status":"running","result":{…}}`. `detail` bleibt wie heute (RemoteActionTask liest es weiter).
   - Neue Aktionen setzen `detail` mit Erfolgspräfix (siehe unten) bzw. `failed: …`, damit der heutige
     `RemoteActionTask` ohne Änderung funktioniert.
   - Neue Endpunkte bauen JSON mit `com.google.gson.JsonObject` (liegt im Client-Classpath) statt `String.format`, damit Namen/Texte korrekt escaped werden.
2. **Neue Klasse `connector/mod/src/main/java/gg/kai/connector/EntityQuery.java`** (neu anzulegen):
   ```java
   record EntityInfo(int id, String type, double x, double y, double z, double distance,
                     float health, float maxHealth, boolean hostile, boolean alive, String name) {}
   static List<EntityInfo> around(ClientLevel level, LocalPlayer player, double radius,
                                  Predicate<Entity> filter, int limit)   // nächste zuerst
   static Predicate<Entity> filter(String type, boolean hostileOnly)     // "minecraft:zombie" | "hostile" | ""
   ```
   - Quelle: `level.getEntities(player, player.getBoundingBox().inflate(radius), filter)`; der Spieler selbst ist ausgeschlossen.
   - `hostile = entity instanceof net.minecraft.world.entity.monster.Enemy`; `health` nur bei `LivingEntity`, sonst `-1`.
   - Andere Spieler erscheinen mit `type:"minecraft:player"` und `name`; sie sind **nie** Ziel von `type=hostile`.
3. **`GET /entities?radius=16&type=minecraft:zombie&limit=20`** (Defaults: radius 16, max 64; limit 20, max 100; type leer = alle). Antwort:
   ```json
   {"ok":true,"radius":16,"count":2,
    "entities":[{"id":412,"type":"minecraft:zombie","pos":[101.3,64.0,-20.7],"distance":4.2,
                 "health":20.0,"maxHealth":20.0,"hostile":true,"alive":true},
                {"id":77,"type":"minecraft:player","name":"Kai","pos":[…],"distance":9.8,
                 "health":-1,"hostile":false,"alive":true}]}
   ```
   Ausführung über `onClientThread(...)` (wie `/block`).
4. **Neue Klasse `connector/mod/src/main/java/gg/kai/connector/AttackAction.java`** (neu), getickt aus `ConnectorClient.tick()` vor dem Pfadfolgen:
   ```java
   AttackAction(int targetId /* -1 = per Filter */, Predicate<Entity> filter, int wantedKills,
                double chaseRadius /* 24 */, String weaponItem /* nullable */)
   /** true, solange die Aktion läuft; schreibt lastDetail. */
   boolean tick(Minecraft client, LocalPlayer player)
   ```
   Ablauf je Tick:
   - Ziel wählen (ID oder nächstes passendes Ziel im `chaseRadius`, nur `alive`, nie Spieler außer bei expliziter `id`).
   - Abstand > `player.entityInteractionRange()` (3.0) → `goal = target.blockPosition()` setzen und den bestehenden
     A*-Pfad laufen lassen; alle 20 Ticks neu planen, wenn sich das Ziel > 2 Blöcke bewegt hat.
   - In Reichweite: `lookAt(player, target.getBoundingBox().getCenter())`, Pfad stoppen, und wenn
     `player.getAttackStrengthScale(0.5f) >= 0.95f` → `client.gameMode.attack(player, target)` und
     `player.swing(InteractionHand.MAIN_HAND)`. Treffer zählen.
   - Tod erkannt, wenn das Ziel `isDeadOrDying()` gemeldet hat **und** danach aus dem Level entfernt wurde → `kills++`.
     Entfernt ohne vorherigen Tod (Despawn, außer Sichtweite) → `failed: target lost (<type> #id)`.
   - Abbruch: kein Treffer in 200 Ticks → `failed: no hit in 200 ticks`; Ziel > `chaseRadius` → `failed: target beyond 24 blocks`;
     Pfad `no path`/`stuck` aus dem Pfadfolger → `failed: cannot reach target: <grund>`; Gesamtlimit 6000 Ticks.
   - Optional `weapon`: vor dem ersten Schlag über `selectHotbar(client, weapon)`; `missing` → sofort `failed: weapon not in hotbar`.
   - Erfolg: `detail = "defeated N <type>"`, `action.result = {"kills":N,"hits":H,"target":"minecraft:zombie"}`.
5. **`GET /attack`** Parameter: `id` **oder** `type` (`minecraft:zombie`, `hostile`); `count` (1–32, Default 1); `radius` (Default 24, max 32); `weapon` (optional).
   Antwort sofort: `{"ok":true,"seq":18}` oder `{"ok":false,"detail":"no target: minecraft:zombie within 24"}` (Ziel wird auf dem Client-Thread vorab geprüft).
   Eine laufende Aktion (goto/mine/place/attack) wird wie bei `/goto` heute ersetzt (`abortDig`, Tasks leeren).
6. **`GET /use`** (neu), drei Formen, je ein Rechtsklick:
   - `?entity=<id>` → in Reichweite laufen wie bei `/attack`, dann
     `client.gameMode.interact(player, e, new EntityHitResult(e, e.getBoundingBox().getCenter()), InteractionHand.MAIN_HAND)`.
     Ergebnis: `detail="used entity <type> #id: <InteractionResult>"` bzw. `failed: …`.
   - `?x=&y=&z=&face=up|down|north|…` → in Reichweite laufen wie `/place`, **ohne** Sneak (im Gegensatz zu `/place`), dann
     `useItemOn(player, MAIN_HAND, new BlockHitResult(Vec3.atCenterOf(pos), face, pos, false))`.
     Ergebnis enthält die Block-ID davor/danach (`"before":"minecraft:oak_door[open=false]"`, `"after":"…[open=true]"`), 5 Ticks nach dem Klick gelesen (wie `CONFIRM_TICKS`).
   - `?item=minecraft:bow&hold=20` → Item per `selectHotbar` wählen, `useItem(player, MAIN_HAND)`, `hold` Ticks halten, dann `releaseUsingItem(player)` (Bogen, Schild). Ohne `hold`: einfacher Klick.
   - Erfolgspräfix für alle drei: `used`. Fehler: `failed: …`.
7. **`/state` erweitern** um `"hostilesNear":n` (Enemy im 16er-Radius) und `"lastDamage":{"ticksAgo":t,"source":"…"}` (?, Quelle aus `player.getLastDamageSource()` clientseitig evtl. leer).
8. **`docs/CONNECTOR.md`**, Tabelle „API": drei neue Zeilen und das Aktionsprotokoll beschreiben.
9. **Server-Mod-Anbindung** ist **nicht** Teil dieser Story (siehe CON-4), nur: `RemoteBody`-Testserver-Stub in
   `src/test/java/gg/kai/aibrain/body/RemoteBodyTest.java` bekommt `/attack`, damit CON-4 sofort testen kann.

## Akzeptanzkriterien
- [ ] AC1 `./gradlew -p connector/mod build` grün, neue Unit-Tests grün.
- [ ] AC2 RCON `summon minecraft:zombie <x+5> <y> <z> {PersistenceRequired:1b}` neben dem Connector-Spieler (Tag,
      `difficulty normal`); `curl ":18799/entities?type=minecraft:zombie"` listet genau diese ID.
- [ ] AC3 `curl ":18799/attack?type=minecraft:zombie&count=1"` → `/state.detail` beginnt nach ≤ 30 s mit `defeated 1`;
      RCON `execute if entity @e[type=minecraft:zombie,distance=..16]` an der Position liefert „Test failed"
      **und** ein vorher angelegtes Scoreboard `minecraft.killed:minecraft.zombie` zeigt für den Connector-Namen `1`
      (Methode wie `scripts/survival_test.py`, Zeilen 68–69 und 149).
- [ ] AC4 Ein vom Bot nicht erreichbares Ziel (Zombie in einer 3×3-Bedrock-Box) → `failed: …` in ≤ 15 s, `action.status="failed"`, Bot lebt.
- [ ] AC5 `/attack?type=hostile` greift nie einen Spieler an (Test mit zweitem Spieler im Radius: Health des Spielers per `data get entity <name> Health` unverändert).
- [ ] AC6 `/use?x=&y=&z=` auf eine geschlossene Eichentür → RCON `execute if block x y z minecraft:oak_door[open=true]` erfolgreich.
- [ ] AC7 `/use?entity=<id>` mit Weizen in der Hand auf eine Kuh → RCON `data get entity @e[type=cow,limit=1,sort=nearest] InLove` > 0.
- [ ] AC8 Jede Aktionsantwort enthält `seq`; zwei schnell nacheinander gestartete Aktionen haben verschiedene `seq`, und `/state.action.seq` zeigt die neuere.

## Testplan
- **Unit:** `connector/mod/src/test/java/gg/kai/connector/`
  - `EntityFilterTest`: `filter("hostile")` lehnt Spieler/Tiere ab, `filter("minecraft:zombie")` matcht nur Zombies, leerer Typ matcht alles außer dem eigenen Spieler (Entity-Fakes über ein kleines Interface `EntityView` statt echter `Entity`, analog zu `Terrain` in `PathfinderTest`).
  - `AttackDecisionTest`: reine Logik `AttackAction.decide(distance, range, cooldown, ticksSinceHit, …)` → `APPROACH|SWING|WAIT|FAIL(reason)`; deckt Cooldown < 0.95, Reichweite, 200-Tick-Grenze, Ziel verloren ohne Tod ab.
  - `ActionSeqTest`: neue Aktion erhöht `seq`, `stop` setzt `status=stopped`.
- **Live:** neues Skript `scripts/connector_combat_test.py` (neu anzulegen):
  1. RCON: `time set day`, `difficulty normal`, Scoreboard anlegen, Zombie 5 Blöcke neben `/state.pos` beschwören.
  2. `/entities` → ID; `/attack?id=<ID>`; `/state` pollen bis `defeated` oder `failed`, max 60 s.
  3. Prüfen per RCON (AC3), Ergebnis als `connector-combat` in `state/runs.jsonl`.
  4. Tür- und Kuh-Fall (AC6, AC7) mit `setblock`/`summon` vorbereitet.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| **A (empfohlen):** Kampflogik im Client-Mod (`AttackAction`), Agent ruft nur `/attack` | Reagiert jeden Tick (Cooldown, Ziel bewegt sich), keine HTTP-Latenz im Kampf, gleiches Modell wie `/goto` | Zweite Kampfimplementierung neben `AttackTask` | Standard |
| B: Nur primitive Endpunkte (`/look`, `/swing`), Kampf-Schleife im Server-Mod über HTTP | Eine Kampflogik für beide Körper | 10-Tick-Polling (`RemoteActionTask.POLL_INTERVAL_TICKS`) ist zu träge für Cooldown und bewegte Ziele | Nicht wählen |
| C: Baritone/fertige Client-Bot-Mods für Kampf | Weniger eigener Code | Kein offizielles 26.3-Release belegt (?), große Abhängigkeit, eigenes Verhalten | Nur wenn A scheitert |

**Was wäre, wenn …**
- … der Server Anti-Cheat (KillAura-Erkennung) nutzt → nur in Sichtlinie schlagen (`player.hasLineOfSight(target)`), Blick vor dem Schlag setzen, nie schneller als der Vanilla-Cooldown; bei Kick-Text mit „cheat"/„kill aura" Aktion global sperren und melden (CON-6 liefert den Kick-Grund).
- … ein Creeper das Ziel ist → nach jedem Schlag 1 Tick zurückweichen (`keyDown`-Rückwärts) ist nicht Teil von A; stattdessen `hostile`-Auswahl überspringt Creeper, wenn `swelling` (?) gesetzt ist; Rest in einer BOT-Story „Kampftaktik".
- … das Ziel ein Skelett hinter Deckung ist → Pfad endet `no path` → `failed: cannot reach target`; der Agent soll fliehen oder `/use?item=minecraft:bow&hold=20` mit vorherigem Zielen nutzen (Zielen auf bewegte Ziele ist nicht Teil dieser Story).
- … der Bot während des Angriffs stirbt → bestehende Respawn-Logik greift, Aktion endet `failed: died (<Todesnachricht>)` statt `respawned` ohne Bezug; `action.status="failed"`.
- … ein anderer Spieler das Ziel zuerst tötet → Ziel war tot und entfernt, aber kein eigener Treffer zum Schluss: zählt als Kill im Client, das Scoreboard (AC3) widerspricht. Ergebnis enthält `"lastHitByUs":false`, AC prüft nur Server-Zähler.

## Risiken und offene Fragen
- (?) Ob `LivingEntity.getHealth()` clientseitig für alle Mobs aktuell ist (Entity-Daten-Sync), sonst `health:-1` melden.
- (?) Ob `getLastDamageSource()` am Client gefüllt ist; sonst Schadenserkennung über Health-Differenz.
- Spieler angreifen ist nur mit expliziter `id` möglich; Rechtesystem (wer darf „greif X an" befehlen) gehört ins CMP-Epic.
- `ConnectorClient` wächst weiter: Aktionen als eigene Klassen anlegen, kein weiterer statischer Zustand in `ConnectorClient`.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
Zusätzlich: KNOWN_ISSUES #5 Teil „Kampf" als behoben markiert, `docs/CONNECTOR.md` API-Tabelle aktualisiert.
