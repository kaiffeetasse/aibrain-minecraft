# WEB-4 · Chat-Steuerung im Spiel: Bot per Namen ansprechen, Rückfragen, Rechte

| Feld | Wert |
|---|---|
| **Epic** | WEB – Web-Konsole und Steuerung (Kanal „Spiel-Chat") |
| **Priorität** | P1 |
| **Horizont** | H2 |
| **Aufwand** | L (3–5 Tage) |
| **Abhängig von** | CMP-1 (`CompanionChat`, `ChatCommandParser`, `WorkQueue`), CMP-2 (Rollen `owner/friend/guest`, `submit(task, requester)`), CMP-3 (`ChatGate`). Nutzt: TOK-1 (`source=chat`), WEB-3 (`EventLog`), AI-1 (Budget). Für Fremdserver: WEB-1 D2 und eine noch fehlende CON-Story „Chat-Eingang im Connector" (?) |
| **Quelle** | VISION §3 (Spiel-Chat „als Nächstes", Rechtesystem Owner/Freunde/alle), VISION „Kennzeichnung: keine", VISION §1 C1 |
| **Status** | offen |

## User Story
Als Spieler auf einem privaten Server möchte ich dem Companion im normalen Spiel-Chat Aufgaben geben
(„AIBrain, hol 16 Eichenholz"), Rückfragen von ihm beantworten und festlegen, wer ihm was befehlen darf,
damit ich ohne Konsole und ohne Op-Rechte mit ihm spielen kann und fremde Spieler ihn nicht missbrauchen.

## Ausgangslage (Ist-Zustand)
- Der Mod hört **nicht** auf den Chat. Es gibt keinen Listener auf `ServerMessageEvents`
  (`grep` in `src/main/java`: keine Treffer). Steuerung geht nur über `/aibrain …`
  (`command/BotCommands.java`), und der ganze Baum verlangt
  `Permissions.COMMANDS_ADMIN` (Op).
- Ausgaben des Bots:
  - Tool `chat` (`CoreTools.chatTool`) sendet `broadcastSystemMessage("<Name> text")`, also eine
    Systemnachricht im Format eines Spielerchats.
  - `AgentController.finishAgent/fail/cancel` senden `broadcast("[AIBrain] …")`. Das Präfix ist eine
    sichtbare Bot-Kennzeichnung und widerspricht VISION („Keine Kennzeichnung"). Der Config-Schlüssel
    `agent.chatPrefix` existiert, wird aber im Code nicht gelesen.
- Rückfragen gibt es nicht. Der Agent kann nur `finish(success=false)` melden.
- `AgentController.processCalls` setzt für jede Aktion `actionDeadline = now + 120_000`. Ein Warten auf
  eine Antwort, das länger dauert, würde abgebrochen.
- `BotTask` (`bot/BotTask.java`) hat `tick`, `isDone`, `isFailed`, `status`, `cancel`, `resultJson`,
  aber keine eigene Zeitgrenze.

## Ziel (Soll-Zustand)
- Spieler sprechen den Bot im Chat mit seinem Namen an: `AIBrain, …`, `AIBrain: …`, `@AIBrain …`;
  Groß- und Kleinschreibung ist egal, weitere Namen sind per Config möglich. Die Nachricht wird je nach
  Recht zur Aufgabe, zum Status, zum Stopp oder abgelehnt.
- Rechte: **Owner** (alles), **Freunde** (Aufgaben, eigene stoppen, Status), **alle anderen**
  (einstellbar: nichts / nur Status / Aufgaben). Der Owner pflegt sie per Befehl, Op nicht nötig.
- Der Bot stellt Rückfragen über ein neues Tool `ask_player` und wartet auf die Antwort im Chat.
- Antworten erscheinen als normaler Chat unter dem Botnamen, ohne `[AIBrain]`-Präfix.

## Umsetzung
**Abgrenzung zu CMP:** CMP-1 baut den Chat-Eingang (`companion/CompanionChat.java`, Registrierung über
`ServerMessageEvents.CHAT_MESSAGE`, Anrede `Name,`/`Name:`/`@Name`/Flüstern, `ChatCommandParser` für die
Modus-Befehle `follow/protect/guard/work/idle/stop/status`, `WorkQueue`). CMP-2 baut die Rollen
`owner|friend|guest` (`CompanionMemory.roleOf(UUID)`, `/aibrain player role <name> <role>`). CMP-3 baut
`companion/chat/ChatGate.java` als **einzigen** Weg für Bot-Chat (Rate-Limit, Dedupe, kein `[AIBrain]`-Präfix).
WEB-4 baut **keinen** zweiten Listener, keine zweite Rollenablage und keinen zweiten Ausgabeweg. WEB-4
liefert: (a) den Pfad „freier Text → Agent-Aufgabe" mit Rechten, Spam-Schutz und Queue (in CMP-1 nur als
Minimal-Fallback beschrieben), (b) die Rechte-Matrix pro Aktion inklusive Gäste, (c) Rückfragen über
`ask_player`, (d) die Schnittstelle für Chat auf Fremdservern. Ist CMP-1/2/3 noch nicht umgesetzt, legt
WEB-4 die genannten Klassen mit **deren** Namen und Signaturen minimal an.

1. **Config** (`AIBrainConfig`, ändern): neuer Block `chat` mit Defaults in `load()`.
   ```json
   "chat": {
     "taskLevel":   {"owner": "admin", "friend": "task", "guest": "none"},
     "denyReply": true,
     "taskCooldownSeconds": 10,
     "maxQueuedPerPlayer": 5,
     "maxTaskChars": 300,
     "askTimeoutSeconds": 120
   }
   ```
   Level: `none` < `status` < `task` < `admin`. Die Rolle selbst kommt aus CMP-2, hier steht nur, was
   jede Rolle darf. `guest` per Default `none`.
2. **Rechte-Matrix** `src/main/java/gg/kai/aibrain/chat/ChatRights.java` (neu, reine Logik; nicht
   `Permissions` nennen, Konflikt mit `net.minecraft.server.permissions.Permissions`):
   ```java
   public enum Level { NONE, STATUS, TASK, ADMIN }
   public enum Action { STATUS, TASK, STOP_OWN, STOP_ANY, ANSWER }
   public static Level levelFor(Role role, JsonObject chatConfig);   // Role aus CMP-2
   public static boolean may(Level level, Action action);
   ```
   `STATUS` ≥ status; `TASK`/`STOP_OWN` ≥ task; `STOP_ANY` = admin; `ANSWER` immer erlaubt für den
   gefragten Spieler. Konsole und RCON (`requester == null`) gelten wie in CMP-2 als Owner.
3. **Freier Text → Aufgabe** `src/main/java/gg/kai/aibrain/chat/ChatTaskRouter.java` (neu). CMP-1 ruft
   für Text ohne Modus-Treffer `ChatTaskRouter.route(ServerPlayer sender, String body)` auf (ersetzt den
   Minimal-Fallback aus CMP-1, Schritt 7). Vorher prüft `CompanionChat` eine offene Rückfrage (Schritt 7).
   Ablauf:
   1. Absender ist der Bot selbst (`instanceof AIBrainPlayer`) oder ein anderer Companion → ignorieren
      (Schleifenschutz, falls CMP-1 das nicht schon filtert).
   2. `level = ChatRights.levelFor(CompanionMemory.roleOf(sender.getUUID()), cfg)`.
   3. Ohne `TASK`-Recht: bei `denyReply` höchstens eine Antwort pro Spieler und Minute über `ChatGate`
      („Das mache ich nur für {owner}.").
   4. Cooldown pro UUID (`taskCooldownSeconds`) → bei Verstoß still verwerfen.
   5. Text auf `maxTaskChars` kürzen. Ist der Agent frei: `AgentController.submit(body, sender)` (Überladung
      aus CMP-2) mit `source=chat` (TOK-1). Ist er belegt: Job in die `WorkQueue` (CMP-1), sofern der
      Spieler weniger als `maxQueuedPerPlayer` offene Jobs hat. Antwort-Template `job_queued` bzw.
      `queue_full`.
   6. Event `chat_in` in `EventLog` (WEB-3), wenn vorhanden.
   `stop` und `status` bleiben bei CMP-1 (`ChatCommandParser`). WEB-4 ergänzt dort nur die Rechteprüfung:
   `stop` braucht `STOP_ANY` oder `STOP_OWN` (Job/Aufgabe stammt vom Absender), `status` braucht `STATUS`.
4. **Ausgabe**: Alle Antworten laufen über `ChatGate` (CMP-3) bzw. bis dahin über `CompanionSay` (CMP-1).
   Bei Aufgaben aus dem Chat nennt die Abschlussmeldung den Auftraggeber: „{name}: fertig – {summary}" bzw.
   „{name}: hat nicht geklappt – {reason}". Das `[AIBrain]`-Präfix entfernt CMP-3. WEB-4 prüft es nur in AC1.
5. **Systemprompt** (`AgentController.systemPrompt`, ändern): „Kommt die Aufgabe aus dem Chat, antworte dem
   Spieler in seiner Sprache über chat. Nutze ask_player höchstens zweimal pro Aufgabe."
6. **Chat auf Fremdservern (Connector)**: Dort kommt der Chat beim Client an, nicht im Mod. Hier wird nur die
   Schnittstelle festgelegt; eine CON-Story fehlt bisher (?) und muss sie umsetzen:
   `GET /chat/inbox?since=<seq>` → `{"messages":[{"seq":1,"ts":…,"sender":"kai","text":"Max, …"}],"next":2}`.
   Ein Poller auf dem Brain-Host (WEB-1 D2-A) speist `CompanionChat` mit Name statt `ServerPlayer`. Die Rolle
   wird dann per Name aufgelöst (schwächer, siehe Risiken).
7. **Rückfragen**: neues Tool `ask_player` in `src/main/java/gg/kai/aibrain/agent/tools/ChatTools.java`
   (neu, registriert im `static`-Block von `AgentController`):
   ```json
   {"name": "ask_player",
    "description": "Ask a player a short question in chat and wait for the answer. Use only when the task is ambiguous and a wrong guess would waste work or destroy something.",
    "parameters": {"type": "object", "required": ["question"],
      "properties": {
        "question": {"type": "string", "maxLength": 200},
        "player": {"type": "string", "description": "player name; default: whoever gave the task"},
        "timeout_seconds": {"type": "integer", "minimum": 10, "maximum": 300}}}}
   ```
   Rückgabe ist ein `BotTask` `AwaitReplyTask` (neu, `gg.kai.aibrain.chat`): Es stellt die Frage über
   `ChatGate` (CMP-3) an den Spieler, registriert sich in `CompanionChat.pendingQuestion` (neues Feld) (höchstens eine gleichzeitig) und
   ist `done`, sobald eine Antwort kommt oder die Frist abläuft. `resultJson()`:
   `{"ok":true,"answer":"stone","from":"kai","waited_seconds":14}` bzw.
   `{"ok":false,"error":"no answer from kai within 120 s"}`.
   Fristen: `BotTask` bekommt `default long timeoutMillis() { return 120_000L; }` (neu).
   `AgentController.processCalls` setzt `actionDeadline = now + max(120_000, task.timeoutMillis() + 5_000)`.
   `AwaitReplyTask` überschreibt mit `timeout_seconds * 1000`.
   Systemprompt (`AgentController.systemPrompt`) ergänzen: „Wenn die Aufgabe aus dem Chat kommt,
   antworte dem Spieler in seiner Sprache. Nutze ask_player höchstens zweimal pro Aufgabe."
8. **Verwaltung**: Rollen setzt `/aibrain player role <name> owner|friend|guest` aus CMP-2. WEB-4 ergänzt
   `/aibrain chat level <owner|friend|guest> <none|status|task|admin>` und `/aibrain chat show` (JSON
   `{"roles":{"kai":"owner","anna":"friend"},"taskLevel":{…}}`, auch für die Web-Konsole). Beide brauchen
   Op oder RCON. (?) Ob der Owner ohne Op Befehle bekommt, entscheidet der Projektinhaber (siehe Risiken).

## Akzeptanzkriterien
Live-Aufbau: Server `mc` mit AIBrain-Mod und gespawntem `AIBrain`. Der Connector-Client `headlessbot`
spielt den Menschen und schreibt per `curl "127.0.0.1:18799/chat?text=…"` echte Spielerchats.
- [ ] AC1 Owner-Aufgabe: `aibrain player role headlessbot owner` (CMP-2), dann
  `/chat?text=AIBrain, geh zu {x} {y} {z}`. In ≤ 90 s liegt `data get entity AIBrain Pos` ≤ 2 Blöcke vom
  Ziel. Das Server-Log zeigt eine Antwort `<AIBrain> …` an headlessbot und **keine** Zeile mit `[AIBrain]`.
- [ ] AC2 Keine Rechte: `aibrain player role headlessbot guest`, `aibrain chat level guest none`. Nach `AIBrain, geh zu …` bleibt `aibrain agent` 10 s lang `AGENT idle`. Es kommt
  genau eine Ablehnung im Log, auch wenn die Nachricht zweimal gesendet wird.
- [ ] AC3 Rückfrage: Aufgabe „Frag headlessbot, welchen Block du bei {x} {y} {z} setzen sollst, und setze
  ihn" (Bot hat Stein und Erde im Inventar). Das Log zeigt die Frage des Bots. headlessbot antwortet
  `/chat?text=stone`. Danach liefert RCON `execute if block {x} {y} {z} minecraft:stone` `Test passed`.
- [ ] AC4 Keine Antwort: dieselbe Aufgabe ohne Antwort und `timeout_seconds=20`. Das Log zeigt
  `no answer from headlessbot within 20 s`. `aibrain agent` ist in ≤ 60 s wieder `idle`; der Agent darf
  danach mit `success=false` enden oder eine sichere Wahl treffen, aber ohne Absturz und ohne 120-s-Abbruch.
- [ ] AC5 Stopp: Während einer laufenden Aufgabe (Owner) `AIBrain, stopp` → in ≤ 2 s `aibrain agent` →
  `AGENT idle || FAIL agent: cancelled`.
- [ ] AC6 Ohne Anrede: `geh zu 0 64 0` (ohne Namen) → kein Aufgabenstart (`aibrain agent` bleibt `idle`).
- [ ] AC7 Spam: 10 Nachrichten `AIBrain, …` in 5 s → höchstens 1 gestartete Aufgabe. Mit WEB-3 zeigt
  `aibrain queue list` ≤ `maxQueuedPerPlayer` Einträge von headlessbot.
- [ ] AC8 Persistenz: Nach `docker compose restart mc` liefert `aibrain chat show` dieselben Rollen (CMP-2)
  und dieselben Level (`config/aibrain.json`, Block `chat`).
- [ ] AC9 Schleifenfrei: Der Bot sagt per `chat`-Tool „AIBrain, hallo". Daraus entsteht keine neue Aufgabe
  (Log, `aibrain agent`).

## Testplan
- **Unit** (`src/test/java/gg/kai/aibrain/chat/`):
  - Anrede und Modus-Befehle testet CMP-1 (`ChatCommandParser`). Hier zusätzlich `ChatTaskRouterTest`
    (reine Entscheidungsfunktion `decide(level, agentBusy, queuedForPlayer, cooldownOk)` → `SUBMIT|QUEUE|DENY|DROP`).
  - `ChatRightsTest`: Matrix aus Rolle × Level × Aktion, Default `guest = none`, RCON = Owner.
  - `AwaitReplyTaskTest`: Antwort vor der Frist, Frist abgelaufen (mit injizierter Uhr `LongSupplier`),
    Antwort von falschem Spieler wird ignoriert.
  - `ChatRateLimitTest`: Cooldown pro UUID.
  - `AgentController` ist statisch und schwer testbar. Die neue Fristregel als statische Methode
    `actionDeadline(long now, BotTask task)` auslagern und testen (Muster wie `onMissingBot` in `BotDeathTest`).
- **Live:** Skript `scripts/chat_test.py` (neu): nutzt `scripts/rcon.py` und die Connector-API, setzt
  Owner/Trust, führt AC1–AC9 nacheinander aus und prüft per RCON (Pos, `execute if block`,
  `aibrain agent`). Jeder Lauf kommt als `{"id":"chat-control",…}` nach `state/runs.jsonl`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Namensanrede über `CompanionChat` (CMP-1) + deterministische Modus-Befehle + LLM nur für freien Text | Natürlich („wie ein Mitspieler"), billig, kein Op nötig, keine falschen Treffer bei normalem Chat | Name muss genannt werden | Jetzt |
| B Eigener Befehl `/bm <text>` für alle (ohne Op) | Eindeutig, Tab-Completion | Fühlt sich nicht wie ein Mitspieler an; sichtbar als Bot-Steuerung | Zusätzlich als Fallback für Server mit Chat-Filtern |
| C Jede Chatnachricht vom LLM klassifizieren lassen („ist das an mich?") | Versteht auch „kannst du mal Holz holen?" ohne Namen | Kosten bei jeder Nachricht, Fehlstarts, Datenschutz (aller Chat geht ans LLM) | Nicht empfohlen; höchstens für Nachrichten in den 30 s nach einer Bot-Antwort |
| D Flüstern (`/msg AIBrain …`) | Privat, kein Spam im Chat | Bei einem Fake-ServerPlayer kommt `/msg` als Paket an die `FakeConnection` (?); nicht über `CHAT_MESSAGE` | Später, wenn Spieler es wünschen |

**Was wäre, wenn …**
- … der Server im Offline-Mode läuft (unsere Testserver, viele LAN-Server) → Jeder kann sich als „kai"
  einloggen, und die UUID ist aus dem Namen abgeleitet. Die Rollen aus CMP-2 schützen dann nur zusammen mit
  der Whitelist. Beim Start mit `online-mode=false` und gesetztem Owner schreibt der Mod eine Warnung ins
  Log. In der Web-Konsole (WEB-3) erscheint ein Hinweis.
- … zwei Spieler gleichzeitig Rückfragen auslösen oder ein Dritter dazwischenredet → Es gibt nur
  eine offene Frage. Antworten zählen nur vom gefragten Spieler. Fragt der Agent erneut, während eine
  Frage offen ist, liefert das Tool sofort `{"ok":false,"error":"another question is pending"}`.
- … ein Spieler über den Chat zerstörerische Aufgaben gibt („reiß Annas Haus ab") → Rechte begrenzen,
  **wer** Aufgaben gibt, nicht **was**. Der Schutz fremder Bauten ist KNOWN_ISSUES #23 und VISION §3
  („zerstört nichts, was einem anderen Spieler gehört") und gehört zu CON-5 (Graben schützt Bauten) und CMP-2 (`do_not_touch`). Bis dahin ist
  `taskLevel.guest` per Default `none`.
- … der Bot auf seinen eigenen Namen in einer fremden Nachricht reagiert („AIBrain ist cool") → Der Rest
  „ist cool" wird zur Aufgabe, und das LLM beendet sie wahrscheinlich ohne Aktion. Das kostet Token.
  Abhilfe: Ein kurzer Text ohne Verb gilt als Status (nicht als Aufgabe), wenn ≤ 3 Wörter (?); den Effekt
  in der Live-Probe messen.
- … Chat-Signierung (Secure Chat) bei `enforce-secure-profile=true` Systemnachrichten oder unsignierte
  Bot-Nachrichten markiert → Clients zeigen unsignierte Nachrichten ggf. mit Hinweis. Das betrifft das
  Ziel „keine Kennzeichnung". (?) Live prüfen, ob unsignierte Nachrichten eines Fake-Players markiert
  werden; sonst bleibt das Format als Systemnachricht.

## Risiken und offene Fragen
- (?) Fabric-API-Signaturen (`ServerMessageEvents`, `PlayerChatMessage`) für 26.3 vor der Umsetzung im
  Quelltext der Fabric API prüfen (Skill `minecraft-modding`).
- Auf Fremdservern (Connector) gibt es keine UUID zum Absender eines Chats aus Clientsicht ohne
  Zusatzaufwand. Rechte nur per Name sind leichter zu fälschen. Das in der CON-Story bewerten.
- Reihenfolge: CMP-2 → CMP-1 → CMP-3 → WEB-4. Wird WEB-4 vorgezogen, entstehen Minimalversionen fremder
  Klassen; deren Signaturen exakt aus den CMP-Stories übernehmen.
- Der Ersatz des `[AIBrain]`-Präfixes (CMP-3) ändert `scripts/lab.py`/`survival_test.py` nicht (die lesen
  `aibrain agent`), aber ggf. Log-Auswertungen. Vorher `grep -rn "\[AIBrain\]" scripts/` ausführen.
- **Entscheidung für den Projektinhaber:** Default für `taskLevel.guest` (`none` empfohlen); ob der Owner ohne
  Op Befehle per eigenem Kommando bekommt (Name, z. B. `/blockmate`); ob Rückfragen auch per Web-Konsole
  beantwortet werden dürfen.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
Zusätzlich: `scripts/chat_test.py` 9/9 grün; VISION §3 Status „Spiel-Chat" auf „gebaut" setzen; `ask_player` in `web/src/lib/tools.ts` (Tool-Katalog der Landing) ergänzt.
