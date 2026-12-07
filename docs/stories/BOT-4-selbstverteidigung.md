# BOT-4 · Selbstverteidigung: Reflex gegen Nahkämpfer, Deckung vor Fernkämpfern, sicherer Respawn

| Feld | Wert |
|---|---|
| **Epic** | BOT – Robustheit des Server-Bots |
| **Priorität** | P1 |
| **Horizont** | H1 |
| **Aufwand** | L (3–5 Tage), in drei Teil-PRs (4a, 4b, 4c) |
| **Abhängig von** | BOT-5 Teil (b) für Pfade aus Kratern hilft 4b, ist aber nicht zwingend |
| **Quelle** | BACKLOG #12, BACKLOG #15, KNOWN_ISSUES #2 („Offen: Der untätige Bot wehrt sich nicht“) |
| **Status** | offen |

## User Story
Als Spieler möchte ich, dass der Bot auf Angriffe reagiert wie ein Mensch: zurückschlagen, wenn
ein Zombie oder eine Spinne ihn trifft, Abstand oder Deckung suchen, wenn ein Skelett schießt,
und nach dem Tod nicht mitten in derselben Mob-Gruppe wieder erscheinen. So überlebt er lange
Aufgaben bei `difficulty normal`.

## Ausgangslage (Ist-Zustand)
Belege:
- **BACKLOG #12** (Lauf 2026-12-06 18:46): Skelett auf `96,134,-47`, Bot auf `92,132,-45`.
  `AttackTask failed: no hit in 200 ticks`, dann „AIBrain was shot by Skeleton“ und
  `virtual player disappeared`. Der Navigator meldete in der Grube `no path from 92,132,-45 to 95,133,-45`.
- **BACKLOG #15** (Lauf 2026-12-06 23:53): Auf dem Weg zur Spinne nach 34 Schritten
  „AIBrain was slain by Zombie“ (23:54:09). Danach **12 Tode** in Folge (23:54:21–23:56:03), weil
  der Auto-Respawn am „last safe spot“ (85.8, 118.7, -25.1) mitten in der Zombie-Gruppe landete.
- Lauf 2026-12-07 05:18:48: Tod an einem Zombie während `move_to` (LEARNINGS „Divergenz-Prüfung“).
- Survival-Lauf 9 (06:42): PASS, aber „died twice to spiders“.

Betroffener Code:
- Es gibt **keinen Reflex**. `TaskManager.tick()` tickt nur `current`. `WalkTask`/`MoveToTask`
  laufen weiter, während der Bot Schaden nimmt. Der Agent erfährt Schaden nur über `health`
  im `state:`-Anhang (`AgentController.withState`), und das erst nach Ende des Tools (bis 120 s).
- `BotManager.tick()` setzt `lastSafePos`, wenn alle 20 Ticks kein `Enemy` im Radius
  `SAFE_RESPAWN_RADIUS = 12` ist. `onBotDied()` nimmt `lastSafePos` **ohne erneute Prüfung**.
  Ein Ort, der vor Minuten sicher war, ist es nachts nicht mehr. Außerdem sind Spinnen und Zombies
  bei Nacht über 12 Blöcke hinaus aggressiv (Verfolgungsreichweite bis 35 Blöcke für Zombies, (?)).
- `AttackTask` nähert sich per `Navigator.findPath` (walk-only, ohne Graben). Gegen Fernkämpfer
  hinter Kanten gibt es keine andere Taktik. `ShootTask` existiert (Bogen + Pfeile nötig).

## Ziel (Soll-Zustand)
- **4a Reflex:** Trifft ein Nahkampf-Hostile den Bot, pausiert der laufende Task, der Bot schlägt
  zurück (`AttackTask` auf genau diesen Angreifer, Zielwahl ohne LLM) und nimmt danach den
  pausierten Task wieder auf.
- **4b Fernkämpfer:** Trifft ein Projektil den Bot und ist der Schütze nicht in 2 Versuchen
  erreichbar, weicht der Bot hinter Deckung aus (Sichtlinie unterbrechen) oder schießt mit
  `ShootTask` zurück, falls Bogen und Pfeile da sind.
- **4c Respawn:** Respawn nur an einem Ort, der **zum Zeitpunkt des Respawns** keinen Hostile im
  Radius 24 hat. Sonst gilt der nächste Kandidat aus einem Ringpuffer früherer sicherer Orte bzw.
  der Weltspawn.

## Umsetzung
Ursachenhypothesen, nach Wahrscheinlichkeit geordnet:
1. **Kein Reflex**, das LLM reagiert zu spät. Ein Tool läuft bis 120 s, ein Zombie tötet einen
   ungeschützten Spieler in ca. 7 s (20 HP / 3 Schaden pro Treffer bei `normal`, (?)).
   *Bestätigung:* Im Log zwischen `Virtual player … died` und dem letzten `Tool …` stehen keine
   `AttackTask`-Zeilen.
2. **Respawn-Ort veraltet** (`lastSafePos` ohne Neuprüfung). *Bestätigung:* Log
   `Auto-respawn: last safe spot …`, gefolgt von Tod < 30 s an derselben Position.
3. **Fernkämpfer unerreichbar** (Kante, Grube). *Bestätigung:* `AttackTask failed: no hit in 200 ticks`
   bzw. `no path … (3 attempts)` mit Ziel `skeleton`, danach `was shot by`.

### 4a – Reflex (behebt Hypothese 1)
1. `bot/TaskManager.java`: zweiter Slot `private static BotTask reflex;`. In `tick()` vor
   `current`: `if (reflex == null) reflex = DefenseReflex.check(bot, current);`. Läuft `reflex`,
   wird **nur** er getickt. Ist er fertig, loggen (`Reflex finished: …`), dann `reflex = null`.
   `current` bleibt unangetastet und wird im nächsten Tick fortgesetzt. Ein `WalkTask` plant
   ohnehin neu (MoveToTask, 3 Re-Plans).
2. Neue Klasse `bot/DefenseReflex.java`:
   - `static BotTask check(AIBrainPlayer bot, BotTask current)`: liefert eine Aufgabe, wenn
     (a) `bot.getLastHurtByMob()` ein lebender `Enemy` ist, (b) `bot.getLastHurtByMobTimestamp()`
     höchstens 20 Ticks alt ist, (c) der Angreifer ≤ 6 Blöcke entfernt ist und (d) `current` keine
     `AttackTask`/`ShootTask` ist.
   - Ergebnis: `new AttackTask(entity)`. `AttackTask` bekommt dafür einen Konstruktor
     `AttackTask(Entity fixedTarget)`, der `findTarget` überspringt und genau einen Kill verlangt.
     Grenzen: `NO_HIT_LIMIT` bleibt 200 Ticks, `CHASE_RADIUS` für Reflexe 12.
   - Cooldown: nach einem gescheiterten Reflex 100 Ticks kein neuer gegen denselben Angreifer
     (`Map<UUID, Integer> refusedUntil`).
3. `agent/AgentController.java`: Das nächste Tool-Ergebnis bekommt den Anhang
   `"reflex":"fought minecraft:zombie: defeated|failed (…)"` (statisches Feld
   `TaskManager.lastReflexSummary()`, nach dem Lesen leeren).
4. Config-Schlüssel `agent.selfDefense` (bool, Default `true`) in `AIBrainConfig`.

### 4b – Fernkämpfer (behebt Hypothese 3; erst nach 4a)
1. In `DefenseReflex.check`: Ist die Schadensquelle ein Projektil
   (`bot.getLastDamageSource().getDirectEntity() instanceof AbstractArrow`) und der Schütze
   (`getEntity()`) > 6 Blöcke entfernt:
   - Bogen + Pfeil im Inventar → `new ShootTask(typeId(shooter), 4, 24)`.
   - sonst `new TakeCoverTask(shooter)` (neu): Unter den Zellen im Radius 6, die per
     `Navigator.findPath` erreichbar sind, wird die mit dem kürzesten Pfad gewählt, für die
     `level.clip(ClipContext(eyeOfShooter, eyeOfBotAtCell, COLLIDER, NONE))` einen Block trifft
     (Sichtlinie blockiert). Dorthin laufen, 60 Ticks warten, dann fertig. Ohne Kandidat:
     8 Blöcke direkt vom Schützen weg (`ok:false`, „no cover found“).
2. Ergebnisanhang wie in 4a: `"reflex":"took cover at x,y,z from minecraft:skeleton"`.

### 4c – Respawn (behebt Hypothese 2; unabhängig, kann zuerst kommen)
1. `bot/BotManager.java`: `lastSafePos` durch `Deque<SafeSpot> safeSpots` (max. 10, nur Einträge
   ≥ 8 Blöcke voneinander entfernt) ersetzen. Record `SafeSpot(Vec3 pos, ResourceKey<Level> dim, long gameTime)`.
2. Neue Methode `static Vec3 chooseRespawn(ServerLevel level, Deque<SafeSpot> spots, Vec3 deathPos)`
   (pure Logik in eine testbare Hilfsmethode mit `Predicate<Vec3> hostileFree` auslagern):
   neuester Ort, an dem **jetzt** kein `Enemy` im Radius 24 ist und der ≥ 16 Blöcke vom Todesort
   entfernt liegt. Sonst Weltspawn, falls dieser hostile-frei ist. Sonst der Ort mit den wenigsten
   Hostiles, mit Log-Warnung.
3. Respawn-Schleifenbremse: Bei ≥ 3 Toden innerhalb von 60 s schaltet `onBotDied` den Agenten
   auf `fail("death loop: 3 deaths in 60 s at …")` (`AgentController.failExternally(String)`, neu),
   statt endlos zu respawnen. Das Labor wertet den Lauf dann wie bisher als FAIL.

## Akzeptanzkriterien
- [ ] AC1 (4a): Testaufbau `difficulty normal`, `time set night`, ein natürlich gespawnter Zombie
  ≤ 10 Blöcke (kein `/summon` im Szenario; für den Komponententest ist `/summon` erlaubt und wird
  im Lauf dokumentiert). `aibrain goto` auf ein Ziel 30 Blöcke weiter. Erwartet: Log
  `Reflex … AttackTask ok: defeated 1 target(s)`, danach `WalkTask arrived`. RCON:
  `execute if entity @e[type=minecraft:zombie,distance=..6]` am Bot ist leer, `data get entity AIBrain Health` > 0.
- [ ] AC2 (4a, BACKLOG #15): Ein `bow-from-spider`-Lauf bei `normal` endet ohne
  `virtual player disappeared` und ohne `died` im Log, oder jeder Tod hat davor eine `Reflex`-Zeile
  gegen den Mörder.
- [ ] AC3 (4b): Skelett per `/summon` (Komponententest) 12 Blöcke entfernt auf einem 3 Blöcke
  hohen Podest. Bot ohne Bogen. Erwartet: Log `TakeCoverTask … line of sight blocked`. Danach sinkt
  `Health` 10 s lang nicht weiter (zwei RCON-Abfragen im Abstand von 10 s).
- [ ] AC4 (4c): Unit-Test `chooseRespawn` grün. Live: Todesort mit ≥ 3 Zombies (Nacht), Log
  `Auto-respawn: … ` nennt einen Ort ≥ 16 Blöcke entfernt. In den folgenden 60 s kein weiterer Tod.
- [ ] AC5 (4c): Bei 3 Toden in 60 s steht im Log `death loop` und `aibrain agent` meldet `FAIL agent: death loop`.

## Testplan
- **Unit:** `DefenseReflexTest` (Entscheidungslogik als reine Funktion
  `decide(boolean hostile, int ageTicks, double distance, boolean projectile, boolean hasBow)` →
  `NONE|MELEE|SHOOT|COVER`). `RespawnChoiceTest` mit Fake-Prädikat. `AttackTask`-Konstruktor mit
  festem Ziel: `kills` zählt nur dieses Ziel.
- **Live:** neues Lab-Szenario `survive-night-walk`: „walk to X+40 Y Z and back“ bei `normal`/Nacht,
  Prüfungen `alive` + `check_position_moved(…, 30)`. Dazu dreimal
  `python3 scripts/survival_test.py` als Regression (Lauf 9 = Referenz 7/7).

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen): Reflex-Slot im `TaskManager`, deterministisch, LLM wird informiert | Reagiert im selben Tick, nachvollziehbar im Log | Pausierte Tasks müssen das Fortsetzen vertragen | Standard |
| B: LLM-Event (`[event] you are under attack`) und Abbruch des laufenden Tools | Agent entscheidet | Mindestens ein Modell-Roundtrip (Sekunden bis 135 s), zu langsam | als Ergänzung zur Info, nicht als Reaktion |
| C: Rüstung/Schild craften lassen | Weniger Schaden | Löst das Reaktionsproblem nicht | später (Fähigkeiten-Epic) |
| D: Nachts automatisch `build_box` als Bunker | Sehr sicher | Kollidiert mit Mob-Szenarien | als Skill, nicht als Reflex |

**Was wäre, wenn …**
- … der Reflex mitten in `BuildBoxTask` greift und der Bot die Box verlässt → `BuildBoxTask` plant
  beim nächsten Tick den Stand neu (vorhandene Logik `standsInBox`/`findStandSpot`). Bricht der Bau
  ab, steht der Grund im Ergebnis.
- … ein Creeper angreift (Nahkampf löst die Explosion aus) → `decide` gibt für `Creeper` `COVER`
  bzw. Flucht 8 Blöcke zurück, nie `MELEE`.
- … der Angreifer ein neutraler Mob ist (Wolf, Eisengolem nach Angriff) → nur `Enemy`-Instanzen
  lösen den Reflex aus. Ein Golem wird nicht bekämpft, der Bot flieht (`COVER`).
- … der Reflex in eine Endlosschleife gerät (Mob unerreichbar, trifft immer wieder) → der Cooldown
  pro UUID, dann `COVER`. Nach 3 gescheiterten Reflexen in 60 s steht `reflex:"gave up"` im
  Ergebnis und der Agent entscheidet.
- … ein Spieler (PvP) den Bot schlägt → kein `Enemy`, also kein Reflex. Absicht: Der Bot greift
  keine Menschen an.

## Risiken und offene Fragen
- (?) `getLastHurtByMob`/`getLastDamageSource` werden bei einem Fake-Player gesetzt, weil Schaden
  serverseitig entsteht. Das zuerst mit einer Logzeile in `AIBrainPlayer.hurtServer` belegen.
- Remote-Körper (KNOWN_ISSUES #22): Der Reflex wirkt nur lokal. Für den Connector braucht es
  `/attack` (TODO P1-2, CON-Epic).
- Offene Entscheidung: Soll der Bot fliehen dürfen, wenn der Task „kill“ lautet? Vorschlag: Reflex
  nur außerhalb von `AttackTask`/`ShootTask` (siehe 4a, Bedingung d).

## Definition of Done
Siehe `docs/TODO.md`. BACKLOG #12 (b) und #15 (a, b) schließen. KNOWN_ISSUES #2 „Offen“ aktualisieren.
