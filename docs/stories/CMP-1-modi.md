# CMP-1 · Companion-Modi: Folgen, Beschützen, Eigenständig arbeiten, Basis hüten

| Feld | Wert |
|---|---|
| **Epic** | CMP – Companion-Kern |
| **Priorität** | P1 |
| **Horizont** | H2 (Stufe C1, siehe `docs/VISION.md` §1) |
| **Aufwand** | L (3–5 Tage) |
| **Abhängig von** | CMP-2 (Rollen, Basis, `session.json`, Auto-Spawn); TOK-3 (Unterbrechungsschicht, siehe Schritt 6) |
| **Quelle** | VISION §1 C1 („Folgen, Beschützen, eigenständig arbeiten, Basis hüten"), VISION §3 (Spiel-Chat, Webinterface, Rechtesystem), KNOWN_ISSUES #2 (untätiger Bot wehrt sich nicht), #22 (Remote-Körper), #23 (Graben durch Spielerbauten), BACKLOG 15 |
| **Status** | offen |

## User Story
Als Spieler möchte ich dem Companion im Chat oder im Webinterface sagen können „folge mir",
„pass auf mich auf", „arbeite deine Liste ab" oder „hüte die Basis". Er soll dann dauerhaft
so handeln, ohne dass für jede Kleinigkeit das LLM nachdenken muss. So ist er wie ein
Mitspieler an meiner Seite oder zu Hause.

## Ausgangslage (Ist-Zustand)
- Der Bot kennt nur **Einzelaufträge**: `/aibrain task "…"` → `AgentController.submit(task)` →
  LLM-Schleife (THINKING/ACTING) → `finish`. Danach steht er untätig (`State.IDLE`).
- `TaskManager` (`bot/TaskManager.java`) ist eine einzige FIFO-Queue ohne Herkunft und ohne
  Priorität. Der `AgentController` liest im ACTING-Zustand **blind**
  `TaskManager.lastFinishedTask()`. Jeder fremde Task, der dazwischen läuft, würde dem Agenten
  als sein Tool-Ergebnis untergeschoben.
- Es gibt keinen Chat-Listener (kein `ServerMessageEvents` im Code), Steuerung nur über
  `/aibrain` (OP) und RCON. Die Web-Konsole (`web/src/lib/agent.ts`, `ALLOWED`) kennt nur
  `spawn|remove|stop|selftest|status|agent`, `task`, `goto|mine`.
- `aibrain status` gibt `Mode %s` aus, das ist aber der **Spielmodus** (`survival`), kein
  Companion-Modus. `parseStatus` im Web hängt an diesem Format.
- Beleg für den Bedarf: KNOWN_ISSUES #2: „Der untätige Bot wehrt sich nicht und kann am Spawn
  in eine Todesschleife geraten". Run 5: 8 Tode des untätigen Bots am Spawn.

## Ziel (Soll-Zustand)
- Ein deterministischer **`ModeController`** (Java, ohne LLM) mit den Modi `idle`, `follow`,
  `protect`, `work`, `guard`. Er läuft im Server-Tick, überlebt Tod und Neustart und lässt sich
  per Chat, `/aibrain mode` und Web umschalten.
- Feste Regeln, wann ein Modus, eine laufende Agenten-Aufgabe oder Selbsterhaltung Vorrang hat.
- Rollen aus CMP-2 entscheiden, wer was befehlen darf. Widersprüche werden nach festen
  Regeln aufgelöst und im Chat erklärt.

## Umsetzung
1. **Paket `gg.kai.aibrain.companion` anlegen:**
   - `CompanionMode.java`: `enum CompanionMode { IDLE, FOLLOW, PROTECT, WORK, GUARD }`, `id()` liefert den
     Kleinbuchstaben-Namen.
   - `ModeState.java`:
     `record ModeState(CompanionMode mode, String target, UUID targetUuid, ResourceKey<Level> guardDim, BlockPos guardCenter, int guardRadius, String setBy, Role setByRole, long setAtMillis)`.
   - `Activity.java`: `enum Activity { ROUTINE, DEFENDING, RECOVERING, YIELD_TO_AGENT, WAITING_RESPAWN, LOST }`.
   - `ModeMachine.java`: **reine Funktion**, ohne Minecraft-Klassen außer Werttypen, voll unit-testbar:
     ```java
     record Decision(ModeState next, List<Effect> effects, String replyTemplate) {}
     enum Effect { CANCEL_AGENT, PAUSE_AGENT_JOB, RESUME_PAUSED_JOB, CLEAR_TASKS, NONE }
     static Decision onCommand(ModeState cur, ModeCommand cmd, Role senderRole, String sender,
                               boolean agentBusy, long nowMillis);
     ```
   - `ModeController.java`: hält den aktuellen `ModeState` und die `Activity` und implementiert
     `public static void tick(MinecraftServer s)`. Registrierung in `AIBrainMod.onInitialize`
     **nach** `AgentController::tick`. Leichte Arbeit jeden Tick, Bedrohungs- und Planungslogik
     nur bei `s.getTickCount() % cfg.threatScanTicks == 0` (Default 10).
   - `WorkQueue.java`: Liste von Jobs
     `{id, text, requestedBy, status: queued|running|paused|done|failed, createdAt, result}`,
     max. 20 Einträge, in `session.json` unter `work` gespeichert (`CompanionSession` aus CMP-2).
2. **Verhalten pro Modus (Routine, wenn keine höhere Priorität greift):**

   | Modus | Routine | Reaktion auf Bedrohung | Ende/Fehlerfall |
   |---|---|---|---|
   | `idle` | Stehen bleiben, alle 40 Ticks den nächsten Spieler ≤ 8 Blöcke ansehen (`BotActions.lookAt`) | nur Selbstverteidigung (TOK-3) | – |
   | `follow <Spieler>` | `FollowTask`: Abstand 2,5–5 Blöcke. Ist er > 5, Zielzelle hinter dem Spieler wählen (`FollowPlanner.pickSpot`) und mit `Navigator.findPath` (nur Laufen) hinlaufen. Graben (`findRoute`) nur bei `followDig=true`, Default `false` wegen KNOWN_ISSUES #23. Neu planen, wenn der Spieler sich > 3 Blöcke vom Planziel entfernt oder der Walk scheitert | nur Selbstverteidigung | Distanz > `followLostDistance` (64) oder andere Dimension → `LOST`: einmal Chat, zur letzten bekannten Spielerposition laufen, alle 100 Ticks neu prüfen. **Nie teleportieren** |
   | `protect <Spieler>` | wie `follow` | Alle 10 Ticks `ThreatScanner.nearest(level, ownerPos, protectRadius=12)`. Treffer und Bot-HP > `fleeHealth` → `DEFENDING`: `AttackTask(<entity-id>, false, 1)` mit Herkunft `MODE`. Leine: Ist der Bot > `protectLeash` (16) vom Spieler entfernt, Angriff abbrechen | Gegner tot oder weg → `ROUTINE` |
   | `work` | Ist der Agent frei und es gibt einen `queued`- oder `paused`-Job, kommt der nächste per `AgentController.submit(job.text, requester)`. Beim Wechsel busy→idle wird `AgentController.lastResult()` in den Job geschrieben (`done` bei Präfix `OK`, sonst `failed`) | nur Selbstverteidigung | Queue leer → einmal Chat-Template `work_empty`. Gibt es eine Basis, läuft er dorthin und verhält sich wie `guard`, sonst wie `idle` |
   | `guard [x y z [r]]` | Zentrum = Argument oder `CompanionMemory.primaryBase()` (CMP-2), Radius `guardRadius` (16). `GuardPatrolTask`: alle 600 Ticks zu einem zufälligen begehbaren Punkt ≤ 0,6·r vom Zentrum laufen (Seed = Tick). Nachts (`dayTime % 24000` in 13 000–23 000) an `base.door` oder im Zentrum stehen | Feind (`Enemy`) ≤ r+4 vom Zentrum → `DEFENDING`. Leine r+8 vom Zentrum | ohne Zentrum lehnt der Befehl ab: `guard_no_base` |

   `ThreatScanner` zählt nur lebende `Enemy`. Ausgenommen sind Enderman und zombifizierte
   Piglins, außer ihr `getTarget()` ist Bot oder Schützling (?). Creeper werden nur mit Schwert
   oder Axt und HP ≥ 10 angegriffen, sonst gilt `RECOVERING` (Abstand halten) und eine Warnung.
3. **Prioritäten (fest, von hoch nach niedrig):**
   1. **Selbsterhaltung** (`RECOVERING`, Ausweichen, Essen), geliefert von TOK-3. Fallback in CMP-1: Bei HP ≤ `fleeHealth` (6) werden Angriffe abgebrochen. Ist Essen im Inventar, wird gegessen (Logik aus `CoreTools.eatTool` nach `BotActions.eatBest(bot)` ziehen). Danach geht es weg von der Bedrohung Richtung Schützling oder Basiszentrum. Zurück zur Routine bei HP ≥ 12.
   2. **Schutzreaktion des Modus** (`protect`/`guard` → `DEFENDING`).
   3. **Agenten-Aufgabe** (Job aus `work` oder direkter Auftrag).
   4. **Modus-Routine** (folgen, patrouillieren, stehen).

   Daraus folgt für eine **laufende Agenten-Aufgabe**:
   - In `follow`/`guard`/`idle` ruht die Routine (`YIELD_TO_AGENT`). Der Bot folgt also nicht,
     solange er für den Spieler Erz holt. Nach dem Ende der Aufgabe kehrt er zur Routine zurück.
   - In `protect`/`guard` unterbricht eine Bedrohung die Aufgabe (Priorität 2 vor 3): Die
     laufende Tool-Aktion wird über die Unterbrechungsschicht abgebrochen, der Agent pausiert.
     Nach der Abwehr bekommt er als Ergebnis seines letzten Tools
     `{"ok":false,"interrupted":true,"reason":"defended Kai against minecraft:zombie"}` und plant neu.
4. **Moduswechsel während einer Aufgabe** (Effekte aus `ModeMachine`):
   - → `follow`/`protect`/`guard`/`idle`: `CANCEL_AGENT` + `PAUSE_AGENT_JOB`. Der Auftragstext kommt
     als `paused` an den Anfang der `WorkQueue`. Antwort-Template `job_paused`, zum Beispiel
     „Ok, ich lass das Eisen liegen und komm."
   - → `work`: Eine laufende Aufgabe bleibt und wird zum `running`-Job. Pausierte Jobs laufen
     vor neuen weiter (`RESUME_PAUSED_JOB`).
   - `stop`: `AgentController.cancel()`, `TaskManager.clear()`, Modus `idle`. Jobs bleiben erhalten.
5. **Rechte und Widersprüche** (`CommandArbiter.java`, rein):
   - `guest` darf nur `status`. `friend` darf `follow/protect me`, `work`, `stop`, `idle` und
     Jobs anlegen. Nur `owner` darf `guard`, `follow <andere Person>` und Jobs anderer löschen.
     Konsole/RCON/Web zählt als `owner`.
   - Ein Befehl gilt als **Lease** für 120 s. Ein Spieler mit niedrigerer Rolle als `setByRole`
     kann ihn in dieser Zeit nicht überschreiben (Antwort `overruled_by`: „Kai hat gesagt, ich
     soll ihm folgen. Frag Kai."). Bei gleicher Rolle gewinnt der neuere Befehl.
   - Kommen zwei **widersprüchliche** Befehle gleicher Rolle innerhalb von 10 s, gilt der zweite.
     Der Bot sagt beiden einmal, wem er jetzt folgt (`conflict_ack`), damit kein Pingpong entsteht.
     Ein dritter Wechsel innerhalb von 30 s wird abgelehnt (`too_many_changes`).
6. **Unterbrechung und Herkunft von Tasks.** Die Schicht gehört inhaltlich zu **TOK-3**
   (Reflex-/Unterbrechungsschicht für Kampf und Flucht während einer Aufgabe).
   - **Abgrenzung:** TOK-3 entscheidet, *dass* und *wie* der Bot eine laufende Aufgabe für
     Kampf oder Flucht unterbricht und fortsetzt. CMP-1 entscheidet nur, *wen oder was* er im
     Modus schützt (Schützling, Basis-Radius, Leine) und reicht dafür eine Bedrohung an TOK-3.
   - Ist TOK-3 noch nicht umgesetzt, baut CMP-1 genau diese Minimal-API (Signaturen mit TOK-3
     abstimmen (?)):
     ```java
     // TaskManager
     enum Origin { AGENT, MODE, HABIT, COMMAND }
     static void submit(BotTask task, Origin origin);          // submit(task) == submit(task, COMMAND)
     static BotTask lastFinishedTask(Origin origin);
     static void interrupt(String reason);                      // bricht current+Queue ab; letzter AGENT-Task gilt als interrupted
     static String takeInterruptedResult();                     // einmalig, sonst null
     // AgentController
     static void suspend(String reason); static void resume(); static boolean isSuspended();
     static boolean isActing();
     ```
   - `AgentController.tick` kehrt bei `isSuspended()` sofort zurück und verschiebt
     `actionDeadline`/`requestDeadline` um die Pausendauer.
   - Im ACTING-Zweig wird zuerst `takeInterruptedResult()` gelesen und erst dann
     `lastFinishedTask(Origin.AGENT)`, statt wie heute `lastFinishedTask()`.
   - `processCalls` reicht Tool-Tasks mit `Origin.AGENT` ein.
7. **Chat-Eingang (`companion/CompanionChat.java`):**
   - Registrierung: `ServerMessageEvents.CHAT_MESSAGE.register((msg, sender, params) -> CompanionChat.onChat(sender, msg.signedContent()))` (?).
     Flüstern (`/msg Max …`) wird über ein Override in `AIBrainPlayer` abgefangen:
     `sendChatMessage(OutgoingChatMessage, boolean, ChatType.Bound)` (?).
   - Adressierung: Die Nachricht beginnt mit dem Bot-Namen (`Max,`, `Max:`, `Max ` ohne
     Beachtung der Großschreibung) oder mit `@Max`, oder sie ist ein Flüstern. Alles andere wird
     ignoriert. Absender-Yaw und -Position werden mitgegeben (für CMP-2 „links/rechts").
   - `ChatCommandParser.parse(String body)` → `Optional<ModeCommand>`. Die Normalisierung macht
     Kleinbuchstaben, `ä→ae`, entfernt Satzzeichen am Ende:

     | Befehl | Muster (Regex, DE/EN) |
     |---|---|
     | `follow(sender)` | `^(folg(e)?( mir)?\|komm( mit)?\|follow( me)?\|come( with me)?)$` |
     | `follow(name)` | `^(folge\|follow) ([a-z0-9_]{3,16})$` |
     | `protect(sender)` | `^(beschuetz(e)? mich\|pass auf mich auf\|protect me\|cover me\|guard me)$` |
     | `guard` | `^(huete\|bewach(e)?) (die )?basis$\|^guard (the )?base$` |
     | `work [text]` | `^(arbeite\|mach weiter\|work\|keep working)(:\s*(.+))?$` (mit Text → Job anlegen) |
     | `idle` | `^(bleib( hier\| stehen)?\|warte\|stay( here)?\|wait)$` |
     | `stop` | `^(stopp?\|halt\|hoer auf\|stop\|cancel)$` |
     | `status` | `^(was machst du\|status\|modus\|what are you doing)\??$` |

   - Freier Text ohne Treffer gehört zur **Chat-Steuerung** (freier Text → Agent-Aufgabe), siehe
     das Steuerungs-Epic (?). Minimal-Fallback hier für Rolle ≥ `friend`: Ist der Agent frei,
     ruft der Bot `AgentController.submit(body, sender)` auf, sonst landet der Text als Job in
     der `WorkQueue` (Antwort `job_queued`).
   - Antworten gehen über `CompanionSay.say(templateId, vars)`. In CMP-1 reicht ein einfaches
     Template-Mapping mit deutschem Standardtext. Ab CMP-3 läuft es über `ChatGate` und Persona.
8. **Befehle (`BotCommands`)**, alle mit `owner`-Rechten (OP/RCON):
   - `/aibrain mode` → genau eine Zeile:
     `MODE <mode> target=<name|-> activity=<activity> dist=<x.x|-> jobs=<queued>q/<paused>p setBy=<name>(<role>)`
   - `/aibrain mode idle|work`, `/aibrain mode follow <player>`, `/aibrain mode protect <player>`,
     `/aibrain mode guard [x y z [radius]]`
   - `/aibrain job add <text>`, `/aibrain job list`, `/aibrain job clear`
9. **Web:** In `web/src/lib/agent.ts` die `ALLOWED`-Liste ergänzen:
   `/^aibrain mode( (idle|work)| (follow|protect) [A-Za-z0-9_]{1,16}| guard( -?\d{1,7} -?\d{1,7} -?\d{1,7}( \d{1,2})?)?)?$/`
   und `/^aibrain job (add [^;\n]{1,500}|list|clear)$/`. Das Status-Format von `aibrain status`
   bleibt **unverändert**, der Modus kommt aus der separaten Zeile `aibrain mode`. Anzeige und
   Schalter im Dashboard gehören zur Live-Ansicht im WEB-Epic.
10. **Persistenz und Tod:**
    - `ModeState` und `WorkQueue` werden bei jeder Änderung in `CompanionSession` geschrieben
      (`session.json` → Schlüssel `mode`, `work`, Format wie die Records, Zeit als ISO-8601).
    - Bei `CompanionEvents.SESSION_RESTORED` (Auto-Spawn, CMP-2) wird der Modus wiederhergestellt.
      Ein Job mit `running` wird dabei zu `paused`, denn die LLM-Historie ist nach dem Neustart weg.
    - Tod: `BotManager.onBotDied` → `Activity.WAITING_RESPAWN`, Modus bleibt. Nach dem
      Auto-Respawn (`BotManager.tick`) kommt `ROUTINE`. In `follow`/`protect` gilt: ist der
      Schützling > 64 Blöcke entfernt, wird `LOST` gesetzt (siehe Was-wäre-wenn).
11. **Config** (`config/aibrain.json`, Defaults werden von `AIBrainConfig.load` geschrieben):
    ```json
    "companion": { "modes": {
      "followMin": 2.5, "followMax": 5.0, "followLostDistance": 64, "followDig": false,
      "protectRadius": 12, "protectLeash": 16, "guardRadius": 16, "guardLeashExtra": 8,
      "fleeHealth": 6, "resumeHealth": 12, "threatScanTicks": 10, "leaseSeconds": 120 } }
    ```
12. **Remote-Körper:** Bei `body.mode=remote` sind in v1 nur `idle` und `work` erlaubt. Andere
    Modi antworten mit `ok:false, "mode needs local body (KNOWN_ISSUES #22)"`, denn Kampf und
    Zustand laufen dort noch lokal.

## Akzeptanzkriterien
Testaufbau: Docker-Stack. Bot `Max`, Owner `headlessbot` (Connector-Client, gesteuert über
`curl 127.0.0.1:18799/goto|move|chat`), Rolle `owner` per `/aibrain player role headlessbot owner`.
Nähe-Probe:
`execute at headlessbot if entity @a[name=Max,distance=..5] run time query gametime`. Ein
`The game time is …` gilt als wahr (Muster aus `scripts/lab.py condition()`).
- [ ] **AC1 Folgen:**
  - Ablauf: Chat `Max, folge mir`, dann läuft `headlessbot` drei Strecken von je 20 Blöcken
    über offenes Gelände (`/goto`).
  - Prüfung: 10 s nach jeder Strecke ist die Nähe-Probe wahr (3/3). Die Scoreboard-Statistiken
    `minecraft.custom:minecraft.walk_one_cm` plus `sprint_one_cm` von Max steigen um ≥ 5 000.
    Im Log steht während des Tests kein `teleport` bzw. `snapTo` des ModeControllers.
- [ ] **AC2 Beschützen:**
  - Ablauf: `difficulty normal`, Chat `Max, pass auf mich auf`. Testharness:
    `execute at headlessbot run summon minecraft:zombie ~5 ~ ~`.
  - Prüfung: Innerhalb von 30 s gilt
    `execute at headlessbot if entity @e[type=minecraft:zombie,distance=..16]` → `Test failed`.
    Der Scoreboard-Wert `minecraft.killed:minecraft.zombie` von Max ist ≥ 1, und
    `data get entity headlessbot Health` ist ≥ 14.
- [ ] **AC3 Basis hüten:**
  - Ablauf: `/aibrain base set Haus 16` und `/aibrain mode guard`, dann
    `summon minecraft:zombie` 14 Blöcke vom Zentrum.
  - Prüfung: Der Zombie ist innerhalb von 45 s tot (Entity-Query wie AC2, Zentrum als Bezug).
    Bei allen 2-s-Stichproben von `data get entity Max Pos` ist die Distanz zum Zentrum
    ≤ 24 (r+8). 60 s nach dem Kill ist die Distanz ≤ 16.
- [ ] **AC4 Eigenständig arbeiten:**
  - Ablauf: Chat `Max, arbeite: hol 8 Eichenstämme` und
    `Max, arbeite: leg die Stämme in die Truhe bei 8 64 -6`.
  - Prüfung: Innerhalb von 15 min liefert `data get block 8 64 -6 Items` ≥ 8 `oak_log`, und
    `aibrain job list` zeigt beide Jobs mit `done`.
- [ ] **AC5 Rechte:** Gast `Tim` (zweiter Connector-Client oder Spieler) schreibt
  `Max, folge mir`, während `follow headlessbot` aktiv ist und `headlessbot` steht. Nach 20 s
  ist Max ≤ 5 von `headlessbot` und > 10 von `Tim`. `aibrain mode` zeigt weiter
  `target=headlessbot`.
- [ ] **AC6 Moduswechsel bei laufender Aufgabe:**
  - Ablauf: `/aibrain task "Hol 20 Bruchstein"`, nach 20 s Chat `Max, folge mir`.
  - Prüfung: Innerhalb von 5 s zeigt `aibrain agent` `idle`, und `aibrain job list` enthält
    „Hol 20 Bruchstein" als `paused`. Nach 30 s ist die Nähe-Probe wahr.
- [ ] **AC7 Neustart:** Mit `follow headlessbot` aktiv folgt `docker compose restart mc`.
  60 s nach dem Start zeigt `aibrain mode` `MODE follow target=headlessbot`. Läuft
  `headlessbot` danach 15 Blöcke, ist die Nähe-Probe nach 15 s wahr.
- [ ] **AC8 Tod im Folgen-Modus:**
  - Ablauf: Mit `follow headlessbot` aktiv folgt `kill Max` (Testharness).
  - Prüfung: Nach dem Auto-Respawn zeigt `aibrain mode` weiter `follow`. Liegt der
    Respawn-Punkt ≤ 64 Blöcke vom Owner entfernt, ist die Nähe-Probe nach 60 s wahr.
- [ ] **AC9 Tick-Last:** Im Modus `protect` mit 10 Zombies im Umkreis steigt die mittlere
  Tick-Dauer (`/tick query`, Mittel über 30 s) um höchstens 1 ms gegenüber `idle`.

## Testplan
- **Unit (`src/test/java/gg/kai/aibrain/companion/`):**
  - `ModeMachineTest`: alle Übergänge × Rollen × agentBusy, Effekte.
  - `CommandArbiterTest`: Lease, gleicher Rang, 10-s-Konflikt, dritter Wechsel.
  - `ChatCommandParserTest`: je Zeile der Tabelle ≥ 3 Positiv- und 3 Negativbeispiele, Umlaute.
  - `FollowPlannerTest`: Zielzelle hinter dem Spieler mit Fake-`NavTerrain` wie in `NavigatorTest`.
  - `ThreatPolicyTest`: Creeper ohne Waffe → kein Angriff.
  - `ModeStateCodecTest`: JSON-Roundtrip.
- **Unit (`src/test/java/gg/kai/aibrain/agent/`):** `InterruptResultTest`. Ein `MODE`-Task nach
  einem `AGENT`-Task wird dem Agenten nie als Ergebnis gemeldet. `interrupt` liefert das
  interrupted-JSON genau einmal.
- **Live:** neues Skript `scripts/companion_modes_test.py`:
  - Ablauf: AC1–AC8 nacheinander. Setup-Befehle (`summon`, `difficulty`, `kill`) stehen im
    Abschnitt `setup` und werden im Lauf protokolliert.
  - Ergebnis: Eintrag `companion-modes` mit Einzelchecks in `state/runs.jsonl`.
  - Abnahme C1 (VISION): eine Stunde manuelles Spiel mit dem Bot in wechselnden Modi, Protokoll
    in `docs/PROGRESS.md`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| **A (empfohlen):** Deterministischer `ModeController` in Java, LLM nur für Jobs | Keine Token-Kosten im Dauerbetrieb, Reaktion in ≤ 0,5 s, prüfbar | Verhalten nur so klug wie die Regeln | Jetzt, für alle vier Modi |
| B: Modus als lang laufende Agenten-Aufgabe („folge Kai" an das LLM) | Kein neuer Code, flexibel | Kosten pro Sekunde, Latenz 2–10 s je Schritt, Step-Limit (`maxSteps`) | Nie für Folgen/Schützen, höchstens für „arbeite" |
| C: LLM entscheidet alle N Sekunden über Modus-Parameter (Hybrid) | Kontextsensibel („bleib weiter weg, ich baue") | Zusätzliche Kosten, nicht deterministisch prüfbar | Später als Ergänzung über `set_mode`-Tool (H2-Ende) |
| D: Fremd-Mod für Pfad und Verhalten (Baritone-artig) | Ausgereiftes Pathing | Client-seitig, passt nicht zum ServerPlayer, Lizenz und Wartung | Nicht, solange `Navigator` reicht |

**Was wäre, wenn …**
- … **mehrere Spieler widersprüchliche Befehle geben** (Kai: „folge mir", Tim: „hüte die
  Basis")? → `CommandArbiter`: höhere Rolle gewinnt, gleiche Rolle → der neuere Befehl. Der
  Verlierer bekommt `overruled_by` mit Namen, beide werden einmal informiert, ein dritter
  Wechsel innerhalb von 30 s wird abgelehnt. Gäste können nichts umschalten.
- … **der Bot im Folgen-Modus stirbt**? → Der Modus bleibt, `WAITING_RESPAWN`, danach Respawn
  am `lastSafePos` aus `BotManager`. Ist der Schützling ≤ 64 Blöcke entfernt, läuft er hin.
  Sonst gilt `LOST`, einmal Chat („Ich bin gestorben und finde dich nicht, bin bei X Y Z").
  Nach dem dritten Tod in 5 min wechselt er auf `idle`, damit keine Todesschleife wie in
  Run 5 entsteht, und meldet das per Chat.
- … **der Schützling offline geht oder die Dimension wechselt**? → Bei Logout gilt `idle` an
  Ort und Stelle. Der Modus wird als `paused_follow` gemerkt und bei Rejoin desselben UUID
  fortgesetzt. Bei einem Dimensionswechsel läuft der Bot zum letzten Punkt vor dem Wechsel.
  Ist dort ein Portal ≤ 3 Blöcke, darf er `EnterPortalTask` nutzen (?). Sonst `LOST`.
- … **der Schützling schneller ist als der Bot** (Elytra, Boot, Pferd)? → `LOST` nach 64
  Blöcken, kein Teleport (VISION: „Keine Teleports"). Der Bot läuft der letzten Position nach
  und meldet einmal „Zu schnell für mich".
- … **im `guard`-Modus der Feind außerhalb der Leine steht** (Skelett schießt von 30 Blöcken)?
  → Kein Nachlaufen über r+8 hinaus. Hinter einen Block an der Basis zurückziehen (TOK-3
  Flucht). Ist ein Bogen da und das Ziel ≤ 24 Blöcke, ist `ShootTask` erlaubt.
- … **eine Bedrohung kommt, während der Agent mitten in `build_box` steckt**? → In `follow` und
  `idle` gibt es keine Unterbrechung, außer Selbsterhaltung über TOK-3. In `protect` und
  `guard` wird unterbrochen, der Agent bekommt `interrupted` und muss `build_box` neu aufrufen.
  Halbe Bauten bleiben stehen (`BuildBoxTask` ist idempotent für schon gesetzte Zellen (?)).

## Risiken und offene Fragen
- (?) Exakte Fabric-API-Signatur von `ServerMessageEvents.CHAT_MESSAGE` und die Methode für
  Flüstern an `ServerPlayer` in 26.3. Mit dem dekompilierten Jar prüfen.
- Folgen in Höhlen mit `followDig=false` kann an engen Stellen hängen bleiben. Erst nach dem Fix
  von KNOWN_ISSUES #23 (Schutzliste, BOT-Epic) `followDig` standardmäßig aktivieren.
- Entscheidung für den Projektinhaber: Darf ein `friend` `guard` setzen? Vorschlag: nein, nur `owner`.
- Doppelte Unterbrechungs-API mit TOK-3 vermeiden. Wer zuerst umsetzt, legt die Signaturen
  fest, der andere übernimmt sie.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
Zusätzlich: KNOWN_ISSUES #2 („untätiger Bot wehrt sich nicht") mit Verweis auf `guard`/`protect`
aktualisieren.
