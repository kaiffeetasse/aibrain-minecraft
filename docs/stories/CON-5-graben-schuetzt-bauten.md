# CON-5 · Graben schützt Spielerbauten und Block-Entities (beide Körper)

| Feld | Wert |
|---|---|
| **Epic** | Connector (CON), betrifft auch den Server-Mod (BOT) |
| **Priorität** | P1 |
| **Horizont** | H1 (Pflicht, bevor der Companion auf einem geteilten Server läuft; VISION §3 „zerstört nichts, was einem anderen Spieler gehört") |
| **Aufwand** | M (1–2 Tage) |
| **Abhängig von** | – |
| **Quelle** | KNOWN_ISSUES #23, KNOWN_ISSUES #1 (Grab-Kanten im Connector), VISION §3 Rechtesystem |
| **Status** | offen |

## User Story
Als Spieler, der mit dem Companion auf einem Server baut, möchte ich, dass der Bot auf dem Weg zu einem Ziel nie
durch mein Haus, meine Truhen, Türen, Betten oder Felder gräbt, damit ich ihm vertrauen kann und keine Inhalte verliere.

## Ausgangslage (Ist-Zustand)
- **Connector:** `connector/mod/src/main/java/gg/kai/connector/Terrain.java`, `LevelTerrain.breakCost(BlockPos)`
  gibt `DIG_COST = 5.0` für jeden Block zurück, der nicht unzerstörbar, kein Fluid, keine Gefahr (`hazard`: Feuer,
  Seelenfeuer, Lava, Magma) und mit `getDestroyProgress > 0` abbaubar ist. `Pathfinder.neighbours()` plant damit
  Durchgrab-, Kopfraum- und Drop-Kanten; `ConnectorClient.digStep()` baut sie ab.
- **Server-Mod:** `src/main/java/gg/kai/aibrain/bot/NavTerrain.java`, `LevelTerrain.breakCost` (Zeilen 121–136)
  hat dieselbe Regel plus `lavaBeside`. Grabende Wege nutzen `Navigator.findRoute(...)` in `MoveToTask` (Zeile 49),
  `MineBlockTask` (Zeile 85) und `PlaceBlockTask` (Zeile 72). `Navigator.findPath` (nur laufen) ruft `NavTerrain.of(level, null)` und gräbt nie.
- Folge (KNOWN_ISSUES #23): Eine Wand aus einem Block durch ein Haus kostet 1 + 5 = 6, ein Umweg von 10 Blöcken
  kostet 10 → der Planer wählt die Hauswand. Truhen verlieren beim Abbau ihren Inhalt in die Welt.
- Abbau-Werkzeuge: `mine_block` (explizit), `mine_nearest` (`MineNearestTask`, sucht per Filter z. B. `#minecraft:logs`
  – findet auch Stämme in Hauswänden).
- Wer einen Block gesetzt hat, weiß weder Server noch Client (Vanilla speichert das nicht).

## Ziel (Soll-Zustand)
- Beide Planer graben **nie** durch geschützte Blöcke; gibt es keinen anderen Weg, melden sie `no path` mit
  dem Hinweis `blocked by protected blocks (n)`.
- Geschützt sind standardmäßig: Block-Entities, typische Baublöcke (Liste unten), Felder/Feldfrüchte und
  frei konfigurierbare Schutzzonen (z. B. die Basis).
- `mine_nearest` überspringt geschützte Treffer; `mine_block` auf eine nicht leere Truhe verlangt `force:true`.
- Die Regel ist in beiden Körpern gleich und an denselben Testfällen geprüft.

## Umsetzung
1. **Reine Entscheidungsklasse, je Modul eine identische Kopie** (zwei Gradle-Projekte, kein gemeinsames Modul):
   - `src/main/java/gg/kai/aibrain/bot/DigPolicy.java` (neu)
   - `connector/mod/src/main/java/gg/kai/connector/DigPolicy.java` (neu)
   ```java
   /** Was über einen Block bekannt ist; ohne Minecraft-Typen, damit unit-testbar. */
   record BlockFacts(String id, Set<String> tags, boolean blockEntity, String axis /* "x"|"y"|"z"|null */,
                     boolean inProtectedZone) {}
   enum Verdict { ALLOW, PROTECTED }
   final class DigPolicy {
       DigPolicy(Set<String> protectedIds, Set<String> protectedTags, boolean protectBlockEntities,
                 boolean protectPlacedLogs);
       Verdict decide(BlockFacts facts);
       static DigPolicy defaults();
   }
   ```
   Standardliste (`defaults()`):
   - `blockEntity == true` → geschützt (Truhen, Fässer, Öfen, Schilder, Betten, Banner, Bienenstöcke, Spawner, Shulker-Kisten …).
   - Vanilla-Tags (in 26.3 vorhanden, geprüft mit `javap net.minecraft.tags.BlockTags`): `minecraft:beds`, `doors`,
     `trapdoors`, `fence_gates`, `fences`, `walls`, `stairs`, `slabs`, `planks`, `wool`, `wool_carpets`, `all_signs`,
     `rails`, `candles`, `banners`, `crops`, `shulker_boxes`, `anvil`, `campfires`, `beehives`.
   - IDs (weil `c:`-Konventions-Tags auf fremden Vanilla-Servern nicht synchronisiert werden): `minecraft:glass`,
     `minecraft:glass_pane`, alle `*_stained_glass`/`*_stained_glass_pane`, `minecraft:farmland`, `minecraft:bricks`,
     `minecraft:stone_bricks`, `minecraft:bookshelf`, `minecraft:ladder`, `minecraft:hay_block`, `minecraft:lantern`,
     `minecraft:torch` (der Vollständigkeit halber; Fackeln haben keine Kollision und werden ohnehin nicht gegraben),
     alle `*_concrete`, `*_terracotta` (glasiert), `minecraft:iron_bars`.
   - `protectPlacedLogs`: Stämme mit `axis != y` und alle `stripped_*`-Stämme gelten als verbaut (?, Heuristik: natürliche
     Bäume stehen senkrecht; liegende Baumstämme aus der Weltgenerierung werden dadurch auch umgangen – akzeptiert).
2. **Konfiguration**
   - Server-Mod: `config/aibrain.json` neuer Block (Default von `AIBrainConfig.load` geschrieben wie `body`):
     ```json
     "dig": {"protectBlockEntities": true, "protectPlacedLogs": true,
             "protectedTags": ["minecraft:planks", "…Standardliste…"],
             "protectedBlocks": ["minecraft:glass", "…"],
             "protectedZones": [{"name": "base", "min": [90,60,-40], "max": [120,90,-10]}]}
     ```
     Zugriff: `AIBrainConfig.digPolicy()` und `AIBrainConfig.protectedZones()`.
   - Connector: dieselbe Struktur in `connector/client/config/aibrain-connector.json` (neu; Pfad = `--gameDir` + `/config`),
     gelesen beim Start; Endpunkt `GET /protect` zeigt die aktive Liste, `GET /protect?zone=name&min=x,y,z&max=x,y,z` fügt
     zur Laufzeit eine Zone hinzu (für CON-4/CMP-Gedächtnis „Basis").
3. **Einbau Connector:** `Terrain.LevelTerrain.breakCost(p)`: nach den bestehenden Prüfungen
   `if (policy.decide(facts(level, p)) == PROTECTED) { protectedSeen++; return -1.0; }`. `facts(...)` liest
   `BuiltInRegistries.BLOCK.getKey`, `state.getTags()` (nur die oben gelisteten prüfen, nicht alle), `state.hasBlockEntity()`,
   `state.getOptionalValue(BlockStateProperties.AXIS)`. `Pathfinder.find` gibt bei `null` die Zahl `protectedSeen` weiter;
   `ConnectorClient.tick()` setzt dann `detail = "no path to x,y,z (blocked by protected blocks: n)"` (Präfix `no path` bleibt, `RemoteActionTask` erkennt es).
4. **Einbau Server-Mod:** `NavTerrain.LevelTerrain.breakCost(p)` genauso; `Navigator.findRoute` meldet den Zähler an
   `MoveToTask`, das ihn in seine `no path`-Meldung schreibt.
5. **`mine_nearest`** (`src/main/java/gg/kai/aibrain/bot/tasks/MineNearestTask.java`): Kandidaten mit `PROTECTED` überspringen –
   außer der Filter ist eine **exakte Block-ID**, die selbst auf der Schutzliste steht (Nutzer will ausdrücklich z. B. Bretter abbauen).
   Ergebnis nennt `skipped_protected: n`.
6. **`mine_block`** (beide Körper): Block-Entity mit Inhalt (Server: `Container` nicht leer; Connector: jede Truhe/Fass/Shulker, weil
   der Inhalt unbekannt ist) → `ok:false`, `error:"container at x,y,z may hold items; pass force:true to break it"`. Neues optionales
   Tool-Argument `force` (bool) in `CoreTools.mineTool()`; Connector-Parameter `/mine?…&force=true`.
7. **Doku:** KNOWN_ISSUES #23 schließen, `docs/CONNECTOR.md` Abschnitt „Was der Bot nicht abbaut", `docs/CAPABILITIES.md` Zeile ergänzen.

## Akzeptanzkriterien
- [ ] AC1 `./gradlew build` und `connector/mod`-Build grün; neue Tests grün (beide `DigPolicyTest` laufen mit **derselben** Fall-Tabelle).
- [ ] AC2 Live Connector: Per RCON eine 5×5×4-Hütte aus `oak_planks` mit Tür, Bett und gefüllter Truhe (`setblock … chest{Items:[…]}`) zwischen
      Bot und Ziel bauen; Umweg ≤ 20 Blöcke frei. Vorher die Hütte mit `clone` an einen Referenzort kopieren.
      `/goto` zum Ziel → `detail` beginnt mit `arrived`; danach `execute if blocks <hütte> <referenz> all` → Erfolg (Hütte unverändert).
- [ ] AC3 Gleicher Aufbau, aber Hütte umschlossen von Bedrock (kein Umweg): `/goto` → `no path … (blocked by protected blocks: n)` mit n ≥ 1; Hütte unverändert (wie AC2).
- [ ] AC4 Live Server-Mod: derselbe Aufbau für `move_to` des lokalen Bots (`/aibrain goto x y z`) → AC2/AC3 analog; Log `MoveToTask: no path … protected`.
- [ ] AC5 Waldtest aus KNOWN_ISSUES #1 bleibt grün: Ring aus Stamm (senkrecht), Blättern, Erde → `/goto` gräbt weiterhin durch und meldet `arrived`.
- [ ] AC6 `mine_nearest` mit `#minecraft:logs` neben einer Hütte aus liegenden Stämmen und einem Baum → nur Baumstämme abgebaut (RCON-Blockprüfung der Hütte), Ergebnis `skipped_protected ≥ 1`.
- [ ] AC7 `mine_block` auf eine gefüllte Truhe ohne `force` → `ok:false` und Truhe steht (`execute if block … minecraft:chest`); mit `force:true` → abgebaut.

## Testplan
- **Unit:**
  - `src/test/java/gg/kai/aibrain/bot/DigPolicyTest.java` und `connector/mod/src/test/java/gg/kai/connector/DigPolicyTest.java`:
    Fall-Tabelle (Truhe, Bett, Tür, Bretter, Glas, Feldfrucht, senkrechter/liegender/geschälter Stamm, Stein, Erde, Blätter,
    Block in Schutzzone). Damit die Kopien nicht auseinanderlaufen, liegt die Tabelle als Textdatei in beiden
    `src/test/resources/dig-policy-cases.csv` und ein Test vergleicht den SHA-256 mit einer im Test fest verdrahteten Prüfsumme.
  - `PathfinderTest`: neue Fälle mit `FakeTerrain.block(x,y,z,-1.0)` als „geschützte Wand": Umweg wird gewählt; ohne Umweg `null`.
  - `src/test/java/gg/kai/aibrain/bot/NavigatorTest.java`: dieselben zwei Fälle für `Navigator.plan`.
- **Live:** `scripts/dig_protection_test.py` (neu): baut AC2/AC3/AC6/AC7-Szenen per RCON (`fill`, `setblock`, `clone`), führt sie für
  `body=local` und `body=remote` aus, prüft mit `execute if blocks … all`, schreibt `dig-protection` nach `state/runs.jsonl`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| **A (empfohlen):** Heuristik-Liste + Block-Entities + Schutzzonen, gleiche Regel in beiden Körpern | Funktioniert auch auf fremden Servern ohne Server-Zugriff, sofort wirksam | Heuristik: übersieht exotische Baublöcke, schützt manches Natürliche (Dorfhäuser, liegende Stämme) | Standard |
| B: Server-Mod protokolliert, welcher Spieler welchen Block gesetzt hat (Mixin auf `BlockItem.place`, Speicherung je Chunk) | Exakt für den lokalen Körper | Nicht für den Connector; Speicher, Migration, nur ab Installation | Später für eigene Server (H2), ergänzend |
| C: Claim-Plugins/Grief-Schutz des Servers respektieren (Abbau scheitert → `DigGuard`) | Kein Code | Nur wo installiert; Truhe ist bei Erfolg trotzdem weg | Nie als einziger Schutz |
| D: Graben ganz abschalten (`dig:false`) | Null Risiko | Wald/Hügel wieder unpassierbar (KNOWN_ISSUES #1) | Als Konfig-Schalter für sehr vorsichtige Server |

**Was wäre, wenn …**
- … ein fremder Server Bauten aus Stein/Erde hat (Erdhütte) → Heuristik greift nicht; Abhilfe sind Schutzzonen (Spieler sagt „das ist meine Basis" → CMP-Gedächtnis legt Zone an). Restrisiko in der Doku nennen.
- … der Bot in einer Höhle hinter einer Holzstütze (Mineshaft-`oak_planks`/`oak_fence`) festsitzt → `no path (protected …)`; der Agent kann gezielt `mine_block` auf diesen einen Block anwenden (explizit, protokolliert) oder einen anderen Weg suchen.
- … ein Dorf im Weg steht → Dorfhäuser bestehen aus geschützten Blöcken und werden umgangen; das ist gewollt (kein Dorfschaden).
- … Tags nicht synchronisiert sind (modded Server mit eigenen Blöcken) → Block-Entity-Regel und ID-Liste greifen trotzdem; Mod-Baublöcke ohne Block-Entity sind ungeschützt → Konfig `protectedBlocks` erweitern.
- … die Schutzprüfung den Planer verlangsamt → nur abfragen, wenn `breakCost` sonst ≥ 0 wäre (selten), Tag-Prüfung über ein vorab berechnetes `Set<Block>` statt Tag-Lookups je Knoten.

## Risiken und offene Fragen
- (?) Ob `state.getTags()`/`state.is(TagKey)` im Client für alle oben genannten Vanilla-Tags nach dem Join befüllt ist (Tag-Sync); Fallback: ID-Liste.
- Zwei Kopien von `DigPolicy` können auseinanderlaufen; der Prüfsummen-Test in beiden Modulen fängt das ab.
- Explizites `mine_block` auf fremde Bauten bleibt möglich – das Rechtesystem (wer darf so etwas befehlen) gehört ins CMP-Epic.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
Zusätzlich: KNOWN_ISSUES #23 geschlossen, Live-Beleg für beide Körper in `state/runs.jsonl`.
