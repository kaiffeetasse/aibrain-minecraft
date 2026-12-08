# TOK-3 · Reflex- und Unterbrechungsschicht: kämpfen, fliehen, essen, dann weitermachen

| Feld | Wert |
|---|---|
| **Epic** | TOK – Token-Diät und deterministische Skills |
| **Priorität** | P0 |
| **Horizont** | H2 (VISION §2 „Gewohnheiten: feste Regeln, die bei jeder Aktion mitlaufen, ohne LLM") |
| **Aufwand** | L (3–5 Tage) |
| **Abhängig von** | TOK-2 (unterbrechbare, zielbasierte Makro-Tasks; `onPause`/`onResume`), TOK-1 (Messung B7). Nutzt BOT-4 (Kampf- und Selbstverteidigungs-Fähigkeit) als Aktion |
| **Quelle** | Auftrag des Projektinhabers („wird er beim Holzfällen angegriffen, tötet er erst den Zombie und macht dann weiter"); Backlog 12, 15 (Tod auf dem Weg, 12 Tode in Folge); LEARNINGS 2026-12-07 „Agent gab beim Tod 1 s vor dem Auto-Respawn auf" |
| **Status** | in Arbeit 2026-12-09 00:05 — AC1, AC2, AC3, AC4, AC5 grün (Belege unten). AC6 angebrochen, aber **nicht messbar**: B1 rep 10–12 PASS, rep 13 `no_source` (Wald um die Startpunkte abgeholzt, KNOWN_ISSUES #30) → Serien brauchen OPS-1/template reset. AC7 (Agent-Loop `kill-zombie-drops`) lief 00:00–00:10 nur in `wait`-Schleifen, kein Kampf, kein `Reflex` im Log — Aussage offen. ESCAPE_HAZARD weiterhin nur gebaut, nicht live geprüft. |

## User Story
Als Spieler möchte ich, dass mein Companion bei einem Angriff von selbst zurückschlägt, bei wenig
Leben flieht und bei Hunger isst. Danach soll er die unterbrochene Aufgabe fortsetzen, ohne dass
ein Sprachmodell gefragt wird. So bleibt er klug und kostet trotzdem keine Tokens.

## Ausgangslage (Ist-Zustand)
- Es gibt keine Instanz, die laufende Tasks unterbricht. `bot/TaskManager.java` kennt eine Queue und
  `clear()` (Abbruch), aber kein Pausieren. Server-Tick-Reihenfolge (`AIBrainMod`):
  `TaskManager::tick` → `BotManager::tick` → `AgentController::tick`.
- Reaktion auf Gefahr ist heute Sache des LLM. Es merkt den Angriff erst am nächsten Tool-Ergebnis
  (`withState` hängt `health`/`food` an) oder gar nicht. Belege: Backlog 15 (Bot läuft weiter und
  stirbt durch einen Zombie, 23:54:09), Backlog 12 (Skelett schießt den Bot tot, AttackTask
  „no hit in 200 ticks"), Lauf 9 Survival: „died twice to spiders".
- `BotManager.tick` erkennt Feinde bereits: Alle 20 Ticks prüft es `Enemy` im Radius
  `SAFE_RESPAWN_RADIUS` für den sicheren Respawn-Punkt. Das ist ein Baustein für den
  Bedrohungs-Scanner.
- `bot/tasks/AttackTask.java` (`new AttackTask(typeId, hostileOnly, wantedKills)`) und das Tool `eat`
  (`CoreTools.eatTool`) existieren und sind live belegt (Nahkampf 3/3).
- **BOT-4 (Selbstverteidigung)** wird parallel geschrieben und verbessert die Kampffähigkeit selbst
  (Annähern, Fernkämpfer, Schild, Respawn-Ziel; Backlog 12/15). Diese Story baut den
  **Scheduler**: wann unterbrochen wird, mit welcher Priorität, und wie es danach weitergeht.

## Ziel (Soll-Zustand)
- Eine Reflexschicht läuft jeden Tick **vor** dem TaskManager. Sie bewertet die Lage, wählt bei
  Bedarf einen Reflex (FIGHT, FLEE, EAT, ESCAPE_HAZARD), pausiert den laufenden Task und setzt ihn
  danach fort.
- Das LLM erfährt davon nur als kurze Zeile im nächsten Tool-Ergebnis
  (`"interrupts":[{"reflex":"fight","target":"minecraft:zombie","ok":true,"ms":5200}]`), muss aber
  nicht entscheiden.
- Gesteuert wird regelbasiert über Utility-Werte mit Hysterese, konfigurierbar und unit-getestet.

## Umsetzung
1. **TaskManager um Pausieren erweitern** (`bot/TaskManager.java`):
   - Neues Feld `Deque<BotTask> suspended`, neue Methoden
     `void preempt(BotTask reflexTask, String reason)` und `boolean inReflex()`.
   - `preempt` ruft `current.onPause(bot)` (Default leer, siehe TOK-2), legt `current` auf
     `suspended`, setzt `current = reflexTask`. Ist der Reflex fertig (`isDone`), wird der oberste
     `suspended`-Task mit `onResume(bot)` wieder `current`. Verschachtelung ist auf 2 Ebenen
     begrenzt (FIGHT während EAT erlaubt, ein dritter Reflex ersetzt den zweiten).
   - `clear()` leert auch `suspended`.
   - Für Tasks ohne sinnvolles `onResume` (z. B. `MineBlockTask` mit verschwundenem Ziel) gilt: Der
     Task prüft in `tick()` seine Vorbedingung erneut. Für `WalkTask`/`MoveToTask` heißt
     `onResume` „Pfad neu planen" (sie haben schon `re-planning`). Für `CraftingHelper` gibt es
     nichts zu tun, Craften ist sofort fertig.
2. **`reflex/ThreatScanner.java`** (neu, alle 5 Ticks, also 4×/s):
   ```java
   public record Threat(String type, int entityId, double distance, boolean ranged, boolean exploding,
                        boolean lineOfSight, float health) {}
   public record Situation(float health, int food, float saturation, int air, boolean onFire, boolean inLava,
                           boolean tookDamageRecently, Optional<String> lastAttackerType,
                           List<Threat> threats, boolean hasMeleeWeapon, boolean hasBow, int arrows,
                           boolean hasFood, boolean hasFillerBlocks, long tick) {}
   public static Situation scan(AIBrainPlayer bot, ReflexConfig cfg);
   ```
   - Feinde: `entity instanceof Enemy` im Radius `cfg.scanRadius` (Default 16). Gefährlich
     (`threat`) sind nur Mobs, die sichtbar sind (`bot.hasLineOfSight`) **oder** ≤ 4 Blöcke entfernt
     **oder** den Bot gerade angegriffen haben (`bot.getLastHurtByMob()`, `hurtTime > 0`).
     Ausgeschlossen: neutrale Mobs (Enderman ohne Blickkontakt, Piglin mit Goldrüstung) über eine
     Ausnahmeliste `reflex.neutral`.
   - Schaden: Ein `health`-Delta < 0 seit dem letzten Scan setzt `tookDamageRecently` für 60 Ticks.
   - Creeper mit `getSwellDir() > 0` → `exploding=true`.
   - Ertrinken (`air < 60`), Lava, Feuer.
3. **`reflex/ReflexPolicy.java`** (rein, keine Minecraft-Klassen → unit-testbar). Utility-Werte
   0…1. Gewählt wird das Maximum über `cfg.threshold` (Default 0,5). Ein laufender Reflex wird nur
   gewechselt, wenn der neue Wert um `cfg.hysteresis` (0,15) höher liegt:
   | Reflex | Utility (Startwerte, konfigurierbar) |
   |---|---|
   | `ESCAPE_HAZARD` | Lava/Feuer/Ertrinken → 1,0 |
   | `FLEE` | `health ≤ fleeHealth` (6) **und** Bedrohung ≤ 8 Blöcke → 0,95; explodierender Creeper ≤ 5 → 0,9; mehr als `maxMelee` (3) Nahkämpfer ≤ 6 → 0,8 |
   | `FIGHT` | Angreifer bekannt oder Bedrohung ≤ `engageRadius` (8) mit Sichtlinie, `health > fleeHealth` und Nahkampfwaffe oder Bogen → `0,6 + 0,3·(1 − dist/8)`; ohne Waffe → 0,55 (Faustkampf nur gegen Zombie/Spinne) |
   | `EAT` | keine Bedrohung ≤ 12, `food ≤ eatFood` (14) oder (`health < 14` und `food < 18`), Essen vorhanden → 0,6 |
   | `NONE` | sonst |
   Rückgabe `Decision(Reflex reflex, String targetSelector, double utility, String reason)`.
   Der `reason` landet im Log, z. B. `reflex FIGHT zombie@5.2 utility=0.79 (attacked)`.
4. **`reflex/ReflexLayer.java`** (neu, registriert in `AIBrainMod` **vor** `TaskManager::tick`):
   - Ruft `ThreatScanner.scan` und `ReflexPolicy.decide` auf. Bei Wechsel auf einen Reflex gilt:
     - `FIGHT` → `TaskManager.preempt(new AttackTask(type, true, 1), "fight")`, Ziel ist die
       konkrete Entity-ID (neuer Konstruktor `AttackTask.ofEntity(int id)`, kommt von BOT-4 oder
       hier). Ist eine Waffe im Inventar, wird sie zuerst ausgerüstet (`InventoryTools.select`).
       Bei Fernkämpfern (`ranged`) mit Bogen + Pfeilen → `ShootTask`. Ohne Bogen → Deckung suchen
       (BOT-4) oder FLEE.
     - `FLEE` → `reflex/FleeTask.java` (neu): Ziel ist ein Punkt ≥ 16 Blöcke entgegen dem
       Schwerpunkt der Bedrohungen, bevorzugt `BotManager.lastSafePos`. Der Bot sprintet per A*.
       Ist kein Pfad da (eingekesselt) und Füllmaterial vorhanden: Er baut eine Säule 3 Blöcke hoch
       (Mobs kommen nicht hinterher), isst dort und wartet, bis `health ≥ 14`.
       Ende: Keine Bedrohung ≤ 12 für 100 Ticks.
     - `EAT` → vorhandene `eat`-Logik als Task (`reflex/EatTask.java`). Das beste Essen ist das mit
       der höchsten Sättigung, ausgenommen verrottetes Fleisch, solange anderes da ist.
     - `ESCAPE_HAZARD` → raus aus Lava/Wasser auf den nächsten festen, trockenen Block (kurze
       A*-Suche im Radius 6).
   - Nach dem Reflex folgt ein **Abkühlen** von 40 Ticks, in dem nur Reflexe mit Utility ≥ 0,9
     neu starten (gegen Pendeln).
   - Läuft gar kein Task (Bot idle) und ist kein Agent aktiv: Reflexe laufen trotzdem (Companion
     wehrt sich auch im Leerlauf). `reflex.enabled` (Default `true`) schaltet alles ab.
   - Jede Unterbrechung geht an `UsageMeter.addInterrupt` (TOK-1) und als Logzeile
     `Reflex start|end type=… target=… ok=… ms=… hp=…` hinaus.
5. **AgentController**: Während `TaskManager.inReflex()` wird die `actionDeadline` angehalten
   (beim Reflex-Ende um die Reflex-Dauer verlängern), damit ein Kampf keine „action cancelled after
   timeout" auslöst. Das nächste Tool-Ergebnis bekommt das Feld `interrupts` (Liste seit dem
   letzten Ergebnis). Ein Tod während eines Reflexes läuft wie heute über `deathResult`.
6. **Config** `reflex` in `config/aibrain.json`:
   ```json
   {"reflex":{"enabled":true,"scanRadius":16,"engageRadius":8,"fleeHealth":6,"recoverHealth":14,
     "eatFood":14,"maxMelee":3,"threshold":0.5,"hysteresis":0.15,"cooldownTicks":40,
     "neutral":["minecraft:enderman","minecraft:zombified_piglin","minecraft:piglin"],
     "neverFight":["minecraft:warden","minecraft:ender_dragon","minecraft:wither"]}}
   ```
   `neverFight` heißt immer FLEE.
7. **Abgrenzung BOT-4**: BOT-4 liefert die Fähigkeiten (bessere `AttackTask`-Annäherung,
   Fernkämpfer-Antwort, Schild, sicherer Respawn-Punkt). TOK-3 liefert Auslöser, Prioritäten,
   Pause/Fortsetzen und Messung. Enthält BOT-4 schon einen eigenen Auslöser („bei Schaden
   zurückschlagen"), wird dieser in `ReflexLayer` überführt. Es gibt nur **eine** Stelle, die
   Tasks unterbricht.

## Akzeptanzkriterien
- [x] AC1 `./gradlew test`: `ReflexPolicyTest` mit ≥ 20 Tabellenfällen (Angriff mit/ohne Waffe,
  wenig Leben, Creeper zündet, Warden, Hunger ohne/mit Bedrohung, Hysterese, Abkühlen).
  `TaskManagerPreemptTest` prüft, dass `onPause`/`onResume` je genau einmal aufgerufen werden und
  `suspended` nach `clear()` leer ist.
- [x] AC2 B7 `wood-under-attack` mit `/aibrain tool gather_wood {"count":10}` (ohne LLM): **≥ 8 von
  10** Läufen erfüllen alle drei Prüfungen (Holz +10, Scoreboard `bench_zk ≥ 1`, Bot lebt) mit
  **0 LLM-Calls**. *Beleg 2026-12-08 22:48–23:00:* `python3 scripts/bench.py --task
  B7-wood-under-attack --reps 10 --variant skill` → **10/10 PASS** (reps 25–34), je `+12` Logs
  (`gained == nbt delta`), `bench_zk 1`, `alive`, `interrupts 1`, `llm_calls 0`, 69 s je Lauf.
  Im Log je Lauf `Reflex start type=FIGHT … reason=threat minecraft:zombie@6.0`, `Reflex done:
  attack[minecraft:zombie 1/1: defeated 1 target(s)]`, `Resume gather_wood[1/10 logs, …]`.
  *Vorher:* reps 11–23 waren ebenfalls PASS, aber `interrupts 0` — der Zombie stand schon vor dem
  Task (Setup) und war beim Start wieder weg; deshalb summon erst 6 s nach Taskstart
  (`delayed_setup`, eigener Thread in `bench.py`) und `time set midnight`, damit er nicht verbrennt.
- [x] AC3 Fortsetzung statt Neustart: `trees_felled` in allen 10 AC2-Läufen **3**, B1-Median
  (skill) **2** → 3 ≤ 2 + 1. Der Bot setzt am selben Stamm fort (`Resume gather_wood[1/10 logs,
  tree 640, 120, 556]`), statt den Wald neu abzusuchen.
- [x] AC4 Flucht: Setup `effect clear`, `damage {bot} 14` (Bot auf 6 HP), drei Zombies im Abstand
  5 summonen, Task `gather_wood 10`. *Beleg 2026-12-08 20:30–20:44:* `lab.py --id flee-low-hp`
  **10/10 PASS** (zuletzt 21 Läufe grün): Säule (`pillar=yes`), `+8 über Boden`, `no death in this
  run`, HP 15.3 (ein Lauf HP 3.3 mit `+3 über Boden`), `llm_calls 0`.
- [x] AC5 Essen: Setup `effect give {bot} minecraft:hunger 30 100`, Startinventar 4 Brot, Task
  `gather_wood 20`. *Beleg 2026-12-08 21:20–21:30:* `lab.py --id eat-while-working` **10/10 PASS**
  (Läufe 6–15): `food 14 at first low, bread 4->3 after 0.2–0.4 s, min food 14 in 283–286 samples`,
  Holz +20. Kein Lauf unter `food 6`.
- [ ] AC6 Keine Fehlalarme: B1 (Peaceful) mit Reflexschicht hat in 10 Läufen 0 Reflexe außer EAT
  und eine Dauer ≤ B1-Median × 1,1.
- [ ] AC7 Agent-Loop: `kill-zombie-drops` und `torch-light` (Labor) laufen mit Reflexschicht ohne
  `action cancelled after timeout` durch einen Kampf. Prüfung im Serverlog.

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/reflex/ReflexPolicyTest.java`,
  `bot/TaskManagerPreemptTest.java` (Fake-Tasks zählen Aufrufe), `reflex/FleeTargetTest.java`
  (Fluchtpunkt entgegen Schwerpunkt, Ausweichen auf `lastSafePos`).
- **Live:** `scripts/bench.py --task B7-wood-under-attack --variant skill --reps 10`. Neue
  Bench-Aufgaben `B9-flee-low-hp` und `B10-eat-while-working` (Setup wie AC4/AC5) in
  `bench_tasks.json`. Nach jedem Lauf `grep "Reflex " logs/latest.log`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Utility-Werte mit Hysterese + Pause/Resume im TaskManager | wenige Zeilen, testbar, Gründe im Log, Gewichte einstellbar | Gewichte brauchen Tuning; komplexe Taktik schwer | jetzt |
| B Feste Prioritätenliste (Subsumption: Gefahr > Kampf > Essen > Aufgabe) | am einfachsten | kein Abwägen (fliehen oder kämpfen bei 7 HP?), Pendeln an Schwellen | wenn A zu viel Tuning braucht |
| C Behavior Tree (Selector/Sequence-Knoten) | etabliert in Spielen, gut erweiterbar, visualisierbar | mehr Infrastruktur; Utility-Abwägung braucht trotzdem Zahlen | wenn viele Reflexe dazukommen (Schild, Tränke, Elytra) |
| D LLM entscheidet bei jedem Angriff | flexibel | langsam (Sekunden), teuer, genau das Problem aus Backlog 15 | nie für Reflexe |
| E Decision Model wählt den Reflex (TOK-6) | lernfähig, günstig | Latenz 10–300 ms, Fehlwahlen möglich, extra Dienst | nur als Experiment gegen A in TOK-6/TOK-8 |

**Was wäre, wenn …**
- … ein Zombie während des Holzfällens angreift → FIGHT pausiert `GatherWoodTask`, tötet den Zombie,
  sammelt Drops im Radius 4 (BOT-4), `onResume` wählt den nächsten Stamm neu. Das Ergebnis-JSON
  zeigt `interrupts:1`.
- … der Bot im Stripmining (CMP-5) von einem Creeper überrascht wird → `exploding` → FLEE zurück in
  den Gang, Abstand ≥ 6; danach Resume. CMP-5 übernimmt die Kraterreparatur über seine eigene
  Logik.
- … Skelette aus der Ferne schießen und kein Bogen da ist → FIGHT mit Annäherung nur bei Sichtlinie
  und Pfad ≤ 12; sonst FLEE hinter Deckung (BOT-4). Wenn nach 3 Anläufen kein Treffer: FLEE.
- … ständig neue Mobs kommen (Nacht, offenes Feld) → nach 5 Reflexen in 2 Minuten meldet die Schicht
  `reflex_storm`. Der Task wird mit `stopped:"unsafe_area"` beendet. Das LLM (oder TOK-4) entscheidet
  dann, ob ein Unterschlupf gebaut wird. Das ist die einzige Stelle, an der ein LLM ins Spiel kommt.
- … der Bot im Reflex stirbt → wie heute Auto-Respawn. `BotManager` meidet unsichere Punkte
  (BOT-4/Backlog 15b). Der unterbrochene Task wird nicht automatisch fortgesetzt: Ergebnis
  `stopped:"died"`, damit keine Todesschleife entsteht.
- … ein Spieler (kein Mob) den Bot schlägt → kein FIGHT gegen Spieler (`Enemy` umfasst keine
  Spieler). Der Bot meldet das im Chat einmal pro Minute.

## Risiken und offene Fragen
- `AttackTask` auf eine konkrete Entity-ID und Drop-Einsammeln nach dem Kampf müssen in BOT-4 oder
  hier gebaut werden. Vor Beginn mit BOT-4 abstimmen (?).
- Säulenbau zur Flucht kann auf fremden Servern als „unnatürlich" auffallen (VISION: spielt wie ein
  Mensch). Viele Spieler machen es genauso, daher vertretbar (?).
- Ob Reflexe im Connector-Körper (Körper B) gleich funktionieren, hängt von CON-2 (Kampf-API) ab.
  Diese Story zielt auf Körper A.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
