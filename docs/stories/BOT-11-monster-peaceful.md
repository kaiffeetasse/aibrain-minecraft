# BOT-11 · Gespeicherte Monster gehen nicht mehr durch „Skipping Entity“ verloren

| Feld | Wert |
|---|---|
| **Epic** | BOT – Robustheit des Server-Bots |
| **Priorität** | P2 |
| **Horizont** | H1 |
| **Aufwand** | S (≤ ½ Tag) |
| **Abhängig von** | OPS-Epic (Server-Konfiguration, Welt-Reset im Labor) |
| **Quelle** | KNOWN_ISSUES #15, BACKLOG #9 |
| **Status** | offen |

## User Story
Als Labor-Betreiber möchte ich verstehen und steuern, wann gespeicherte Monster beim Laden
verschwinden, damit Mob-Szenarien reproduzierbar starten und das Serverlog keine falschen
Fehlerspuren zeigt.

## Ausgangslage (Ist-Zustand)
- **Beleg** (KNOWN_ISSUES #15, BACKLOG #9): Ab 2026-12-06 13:55 zeigt das Log des Linux-Servers
  „Skipping Entity with id minecraft:zombie“ (auch skeleton, creeper, spider, enderman, witch,
  zombie_villager). Nur feindliche Mobs sind betroffen. Die ersten Mob-Läufe mit
  `difficulty normal` liefen ab ~11:09.
- **Ursache in Vanilla, per Bytecode bestätigt** (`javap -c` auf `minecraft-merged.jar` 26.3):
  - `EntityType.canSpawn(Level)` gibt `false` zurück, wenn der Typ `!isAllowedInPeaceful()` ist
    und die Schwierigkeit PEACEFUL ist.
  - `EntityType.create(Level, EntitySpawnRequest)` liefert dann `null`.
  - Der Lader loggt „Skipping Entity with id {}“ und verwirft das Mob.
- Lab-Ablauf:
  - `scripts/lab.py` Z. 573 setzt vor **jedem** Lauf `difficulty peaceful`.
  - Mob-Szenarien heben die Schwierigkeit erst im `setup` an (Z. 309, 336: `difficulty normal`).
  - Monster, die in normalen Läufen gespeichert wurden, werden beim nächsten Chunk-Laden unter
    peaceful übersprungen.
- Docker auf dem Mac:
  - `docker/mc-data/server.properties` steht auf `difficulty=normal`.
  - Die Logs vom 2026-12-06/07 enthalten **0** Zeilen „Skipping Entity“. Das passt zur Hypothese.
- Es ist **kein Bug des Mods**. Störend ist nur die Wechselwirkung mit dem Lab-Reset.

## Ziel (Soll-Zustand)
Die Ursache ist in KNOWN_ISSUES korrekt beschrieben. Das Labor setzt die Schwierigkeit so, dass
Mob-Szenarien ihre Mobs nicht durch einen Peaceful-Zwischenschritt verlieren und Bau-Szenarien
trotzdem ungestört bleiben.

## Umsetzung
Ursachenhypothesen, nach Wahrscheinlichkeit geordnet:
1. **Peaceful beim Chunk-Laden** (Bytecode oben, Zeitlinie passt). *Bestätigung:* Reproduktion aus
   AC1/AC2.
2. **Mob-Cap oder Despawn** statt Verwerfen beim Laden. *Bestätigung:* Despawn erzeugt keine
   „Skipping“-Zeile. Widerlegt, sobald AC2 die Zeile allein durch den Peaceful-Wechsel erzeugt.
3. **Datenformat-Fehler bei der Mod-Version** (Entity-NBT unlesbar). *Bestätigung:* Dann wären auch
   friedliche Mobs betroffen. Das ist nicht der Fall, die Hypothese ist schwach.

Schritte:
1. **Reproduktion** (Docker, ohne LLM, RCON):
   `difficulty normal` → `summon minecraft:zombie ~5 ~ ~` in einem Chunk fern vom Spawn →
   `forceload remove`, Chunk entladen lassen → `difficulty peaceful` → Chunk laden
   (`forceload add`) → Log auf „Skipping Entity“ prüfen. Gegenprobe mit `difficulty easy`.
2. **`lab.py` umstellen (empfohlen, Option A):**
   - Neuer Szenario-Schlüssel `difficulty` (Default `"easy"` mit `gamerule doMobSpawning false`
     für Bau-Szenarien, `"normal"` für Mob-Szenarien). Er ersetzt `cmd("difficulty peaceful")` in
     Z. 573 und das `difficulty normal` im `setup`.
   - Der Schutz für Bau-Szenarien kommt dann aus `doMobSpawning false` plus `kill @e[type=!player,
     type=!item,distance=..64]` am Start statt aus peaceful. Bestehende Mobs bleiben gespeichert.
   - Nach dem Lauf `gamerule doMobSpawning true` zurücksetzen.
3. **Dokumentation:** KNOWN_ISSUES #15 auf „Ursache: Vanilla `EntityType.canSpawn` unter peaceful;
   Lab-Reset löste es aus“ ändern. BACKLOG #9 schließen.
4. **Optional:** `lab.py` liest nach jedem Lauf die Zahl der „Skipping Entity“-Zeilen seit Laufbeginn
   aus dem Log und schreibt sie als `skipped_entities` in `runs.jsonl`.

## Akzeptanzkriterien
- [ ] AC1 (Gegenprobe): Schritt 1 mit `difficulty easy` beim erneuten Laden. Der Zombie existiert
  (`execute if entity @e[type=minecraft:zombie]` → 1), keine „Skipping Entity“-Zeile im Log.
- [ ] AC2 (Reproduktion): Schritt 1 mit `difficulty peaceful`. Mindestens eine Zeile
  „Skipping Entity with id minecraft:zombie“, `execute if entity @e[type=minecraft:zombie]` → 0.
  Ergebnis in LEARNINGS.
- [ ] AC3: Nach Umstellung (Schritt 2): fünf Lab-Läufe gemischt (Bau und Mob) erzeugen 0 Zeilen
  „Skipping Entity“ (`skipped_entities: 0` oder `grep -c` auf `logs/latest.log`).
- [ ] AC4: `shelter-night` (Bau-Szenario) zeigt mit `difficulty easy` + `doMobSpawning false` beim
  Start `execute if entity @e[type=#minecraft:undead,distance=..64]` → 0 (der Aufbau ist mobfrei).

## Testplan
- **Unit:** `scripts/test_lab_metrics.py`: Szenario ohne `difficulty` → Default `easy`. Mob-Szenario →
  `normal`. Zählung der „Skipping Entity“-Zeilen aus einem Beispiel-Log.
- **Live:** AC1/AC2 per `python3 scripts/rcon.py` im Docker-Server, danach AC3/AC4 mit `lab.py`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen): Schwierigkeit pro Szenario, nie peaceful; Bau-Schutz über `doMobSpawning false` + Start-`kill` | Mobs bleiben erhalten, kein Log-Rauschen | Zwischen den Läufen können Mobs aus der Welt den Bot treffen | Standard |
| B: Hinnehmen und dokumentieren | Kein Code | Mob-Szenarien starten mit weniger Mobs, Log bleibt verrauscht | wenn das Labor bald Welt-Templates nutzt (OPS) |
| C: Welt pro Lauf aus Vorlage zurücksetzen | Voll reproduzierbar | Langsam, braucht OPS-Unterstützung | mittelfristig (OPS-Epic) |

**Was wäre, wenn …**
- … AC2 **keine** „Skipping“-Zeile erzeugt → Hypothese 1 ist für 26.3 so nicht richtig. Dann Log der
  Linux-Maschine um 13:55 auf den vorherigen Befehl prüfen und Hypothese 2 testen. Keine Änderung
  an `lab.py`, bis die Ursache feststeht.
- … ein Bau-Szenario trotz `doMobSpawning false` von einem gespeicherten Mob gestört wird → der
  Start-`kill` im Radius 64 erfasst ihn. Reicht das nicht, Radius auf 96 (Sichtweite) erhöhen.
- … der Projektinhaber peaceful für Bau-Szenarien behalten will → Option B. Mob-Szenarien
  rufen dann in `setup` zuerst `difficulty normal` und warten 10 s auf natürliches Spawnen. In der
  Doku steht dann, dass gespeicherte Mobs verloren gehen.
- … ein Mensch auf demselben Server spielt → Start-`kill` mit Radius statt global, damit Mobs in
  seiner Nähe bleiben.

## Risiken und offene Fragen
- (?) Der Linux-Server (`testserver-survival`) hat womöglich `difficulty=peaceful` in
  `server.properties`. Vor der Umstellung prüfen.
- Offene Entscheidung: Labor-Standard `easy` + `doMobSpawning false` (A) oder weiter peaceful (B).

## Definition of Done
Siehe `docs/TODO.md`. KNOWN_ISSUES #15 mit der bestätigten Ursache korrigieren, BACKLOG #9 schließen.
