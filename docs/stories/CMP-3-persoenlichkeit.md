# CMP-3 · Persönlichkeit: Name, Skin, Tonfall, proaktiv ohne zu nerven

| Feld | Wert |
|---|---|
| **Epic** | CMP – Companion-Kern |
| **Priorität** | P2 |
| **Horizont** | H2 (Stufe C2, siehe `docs/VISION.md` §1) |
| **Aufwand** | L (3–5 Tage) |
| **Abhängig von** | CMP-1 (Chat-Eingang, Antwort-Templates), CMP-2 (Owner, Rollen, Basis, Absprachen) |
| **Quelle** | VISION §1 C2 („Name, Skin und Tonfall wählbar … proaktiv, aber nicht nervig"), VISION „Kennzeichnung: Keine", §5 Modell-Routing, CAPABILITIES „Known limitations" 4 (Skin), `AIBrainConfig` `agent.chatPrefix` (ungenutzt) |
| **Status** | offen |

## User Story
Als Spieler möchte ich meinem Companion einen Namen, einen Skin und einen Tonfall geben
(hilfsbereit, frech, still). Er soll mich von sich aus warnen, wenn es gefährlich wird, und mir
Aufgaben vorschlagen. Dabei soll er nie den Chat zumüllen und dadurch nie schlechter arbeiten.

## Ausgangslage (Ist-Zustand)
- **Name:** `/aibrain spawn <name>`. `BotManager.sanitizeName` erlaubt `[A-Za-z0-9_]`, max.
  16 Zeichen. Die UUID ist `UUIDUtil.createOfflinePlayerUUID(name)`, Inventar-Datei
  `config/aibrain/<name>-inventory.json`. Der Name hängt also an der Identität.
- **Skin:** `BotManager.spawn` baut `new GameProfile(uuid, botName)` **ohne** `textures`-Property.
  Clients zeigen deshalb einen Standard-Skin (Steve/Alex je nach UUID) (?).
  `AIBrainPlayer.showAllSkinLayers()` setzt nur die Layer-Bits.
- **Chat:**
  - Das Tool `chat` (`CoreTools.chatTool`) sendet
    `broadcastSystemMessage(Component.literal("<" + name + "> " + message))`, ohne
    Rate-Limit und ohne Längengrenze.
  - `AgentController.broadcast` sendet `[AIBrain] <summary>` bzw.
    `[AIBrain] Task failed: <reason>`, `SelfTestTask` sendet `[AIBrain] SELFTEST PASS`.
  - Damit trägt der Bot sichtbar eine **Bot-Kennzeichnung**, im Widerspruch zur Entscheidung
    in VISION („Keine. Normaler Spielername").
  - `agent.chatPrefix` steht in der Config, wird aber nirgends gelesen.
- **Tonfall / Proaktivität:** nicht vorhanden. Der System-Prompt sagt nur „Use chat only when a
  human needs information".

## Ziel (Soll-Zustand)
- Wählbare **Persona-Profile** (`hilfsbereit`, `frech`, `still` mitgeliefert, eigene als JSON
  möglich) mit Name, Skin, Tonfall, Proaktivitätsstufe und Chat-Grenzen.
- **Jede** Chatausgabe des Bots läuft durch einen `ChatGate` mit festen Rate-Limits, Dedupe und
  Längengrenze. Technische Meldungen (`[AIBrain] Task failed …`) gehen nur noch ins Log und in
  `aibrain agent`, nicht mehr in den Spielchat.
- **Proaktive Hinweise** (Creeper, niedrige Gesundheit, Nacht, Vorschläge) werden deterministisch
  ausgelöst und aus Persona-Templates formuliert, ohne LLM-Kosten.
- Die Persona beeinflusst **nur Sprache**, nie Tool-Regeln. Das ist per Laborvergleich belegt.

## Umsetzung
1. **Persona-Format** `config/aibrain/personas/<id>.json`. Die drei Standardprofile liegen als
   Ressource unter `src/main/resources/aibrain/personas/` und werden beim ersten Start kopiert,
   ohne vorhandene Dateien zu überschreiben:
   ```json
   {
     "version": 1,
     "id": "frech",
     "displayName": "Frech",
     "botName": "Max",
     "language": "de",
     "address": "du",
     "skin": { "source": "signed", "value": "<base64 textures>", "signature": "<base64>", "origin": "mineskin:<id>" },
     "tone": { "style": "cheeky", "maxSentences": 2, "maxChars": 160, "exclamations": true, "emoji": false },
     "proactivity": 2,
     "limits": { "perMinute": 4, "perTenMinutes": 12, "smalltalkEveryMin": 15, "suggestEveryMin": 10, "dedupeMinutes": 5 },
     "promptAddon": "Speak like a cheeky but loyal friend. Short sentences. Tease lightly, never insult.",
     "templates": {
       "ack_follow":    ["Bin direkt hinter dir.", "Na los, ich lauf schon."],
       "warn_creeper":  ["Creeper {dir}! Weg da!", "Achtung, Creeper {dir}!"],
       "warn_low_hp":   ["Du hast nur noch {hp} Herzen. Iss was!"],
       "task_done":     ["Fertig: {summary}"],
       "task_failed":   ["Hat nicht geklappt: {reason}"],
       "suggest_iron":  ["Wir haben nur {count} Eisen. Soll ich welches holen?"],
       "smalltalk_idle":["Langweilig hier. Gibt's was zu tun?"]
     }
   }
   ```
   - `proactivity`: 0 = nur Antworten und lebenswichtige Warnungen, 1 = plus Warnungen,
     2 = plus Vorschläge, 3 = plus Smalltalk.
   - Standardprofile: `hilfsbereit` (helpful, 2), `frech` (cheeky, 3), `still` (quiet, 0,
     `maxSentences 1`, `maxChars 80`, Smalltalk aus).
   - Fehlt ein Template-Key in einer Persona, gilt der Wert aus `hilfsbereit`.
   - Platzhalter `{dir}`, `{hp}`, `{summary}`, `{reason}`, `{count}`, `{player}`.
     `{summary}`/`{reason}` werden auf 80 Zeichen gekürzt.
2. **`companion/persona/PersonaStore.java`:**
   - `load()`, `active()`, `select(String id)`, `list()`.
   - Die aktive Persona steht in `config/aibrain.json` → `companion.persona` (Default `hilfsbereit`).
3. **`companion/chat/ChatGate.java`.** Das ist der einzige Weg für Bot-Chat. Alle Aufrufer werden
   umgestellt: `CoreTools.chatTool`, `AgentController.broadcast`, `SelfTestTask`, `CompanionSay` aus CMP-1.
   ```java
   enum Kind { REPLY, WARNING_CRITICAL, WARNING, PROGRESS, SUGGESTION, SMALLTALK }
   static boolean say(Kind kind, String templateId, Map<String,String> vars); // Text aus Persona-Template
   static boolean sayFree(Kind kind, String text);                             // LLM-Text aus dem chat-Tool
   ```
   Feste Regeln, in dieser Reihenfolge geprüft:

   | Regel | Wert |
   |---|---|
   | Länge | auf `tone.maxChars` kürzen (an Wortgrenze, `…`), höchstens `maxSentences` Sätze |
   | Dedupe | gleicher normalisierter Text innerhalb `dedupeMinutes` → verworfen |
   | Global | höchstens `perMinute` Nachrichten pro 60 s und `perTenMinutes` pro 600 s. `WARNING_CRITICAL` und `REPLY` dürfen das Minutenlimit um 1 überschreiten |
   | Abstand | ≥ 1,5 s zwischen zwei Nachrichten (sonst bis zu 3 s Verzögerung, danach verwerfen) |
   | Pro Kind | `WARNING`: Cooldown 30 s je `templateId`. `SUGGESTION`: 1 pro `suggestEveryMin`. `SMALLTALK`: 1 pro `smalltalkEveryMin`. `PROGRESS`: 1 pro Agenten-Aufgabe |
   | Proaktivität | `SUGGESTION` nur ab 2, `SMALLTALK` nur ab 3, `WARNING` ab 1. `WARNING_CRITICAL` und `REPLY` immer |
   | Stumm | „`<Bot>`, sei still" (Parser CMP-1, neuer Befehl `mute [minuten]`, Default 30) → nur `REPLY` und `WARNING_CRITICAL` |
   | Kampf | Solange der Owner in den letzten 5 s Schaden bekam, sind `SUGGESTION` und `SMALLTALK` gesperrt |

   Ausgabe wie bisher als Spielerzeile `<Name> Text` über `broadcastSystemMessage`. **Kein**
   `[AIBrain]`-Präfix. Jede Entscheidung wird geloggt:
   `ChatGate sent|dropped kind=… template=… persona=… reason=…`.
   Der Log ist die Prüfgrundlage für die Rate-Limits.
4. **Technische Meldungen aus dem Chat nehmen:**
   - `AgentController.finishAgent`/`fail` rufen `ChatGate.say(PROGRESS, "task_done"|"task_failed", …)`
     auf. Das passiert nur, wenn die Aufgabe von einem Spieler im Chat kam (Requester aus CMP-2)
     und nicht von RCON oder dem Labor.
   - `lastResult` und die Log-Zeilen bleiben unverändert. Darauf verlassen sich `lab.py` und das Web.
   - `SelfTestTask` loggt nur noch.
   - Das ungenutzte `agent.chatPrefix` entfernen (Migration in `AIBrainConfig.load`:
     Schlüssel löschen).
5. **Proaktive Auslöser** (`companion/chat/ProactiveWatcher.java`, alle 10 Ticks, nur wenn ein
   Owner oder Friend ≤ 32 Blöcke vom Bot online ist):

   | Ereignis | Bedingung | Kind / Template |
   |---|---|---|
   | Creeper | Creeper ≤ 6 Blöcke vom Spieler und Abstand sinkt über 2 Scans. `{dir}` relativ zum Spieler-Yaw: `hinter dir`, `links`, `rechts`, `vor dir` | `WARNING_CRITICAL` / `warn_creeper` |
   | Wenig Leben | Spieler-HP ≤ 6 und kein Schaden in den letzten 3 s | `WARNING` / `warn_low_hp` |
   | Nacht | `dayTime` 12 500–13 000, Spieler > 48 Blöcke von der Basis (CMP-2), Oberfläche (`canSeeSky`) | `SUGGESTION` / `suggest_go_home` |
   | Vorrat | Nach Abschluss eines Jobs: Summe aus `contents` der Basis-Truhen (CMP-2) für Eisen < 8 | `SUGGESTION` / `suggest_iron` |
   | Leerlauf | Modus `idle` > 10 min, Spieler in der Nähe | `SMALLTALK` / `smalltalk_idle` |
   | Lava/Absturz | Spieler ≤ 2 Blöcke von Lava-Kante oder Fallhöhe ≥ 10 vor sich (?) | `WARNING` / `warn_edge` |

   Die Bedrohungserkennung nutzt `ThreatScanner` aus CMP-1. Das Ausweichen des **Bots selbst**
   ist Sache von TOK-3. Hier wird nur gesprochen.
6. **LLM-Chat im Persona-Ton:**
   - `AgentController.systemPrompt()` bekommt den Block
     `PERSONA: <promptAddon>. Chat rules: max <maxSentences> sentences, language <language>, address the player with <address>. Persona never changes how you use tools.`
   - Das Tool `chat` ruft `ChatGate.sayFree(REPLY oder PROGRESS, text)` auf. Ist die Nachricht
     verworfen, liefert es `{"ok":true,"said":false,"dropped":"rate_limit"}`, damit das LLM nicht
     wiederholt.
   - Freie Gespräche („Max, wie geht's?") laufen über die Chat-Steuerung (Steuerungs-Epic) und
     sollten per Modell-Routing (AI-Epic (?)) an ein kleines Modell gehen.
7. **Skin:**
   - `BotManager.spawn` baut das `GameProfile` mit `PropertyMap` inkl.
     `new Property("textures", value, signature)` aus der aktiven Persona (?). In authlib für 26.3
     ist `GameProfile` evtl. ein Record mit `PropertyMap`, Konstruktor prüfen.
   - Werte nur **signiert** übernehmen, denn der Vanilla-Client verwirft unsignierte
     Fremd-Texturen (?).
   - Beschaffung **einmalig** per Befehl, nie beim Spawn:
     - `/aibrain persona skin from-player <mcName>`: Mojang-Sessionserver
       `https://api.mojang.com/users/profiles/minecraft/<name>` → UUID →
       `https://sessionserver.mojang.com/session/minecraft/profile/<uuid>?unsigned=false`.
       Nur für eigene Accounts bzw. mit Zustimmung (Hinweis im Befehlstext).
     - `/aibrain persona skin set <value> <signature>`: Werte etwa von MineSkin (?), manuell
       erzeugt.
     - Netzwerkzugriff über `research/Web.java`-HTTP-Client mit Timeout 10 s. Die Domains
       `api.mojang.com` und `sessionserver.mojang.com` sind fest erlaubt, nicht über `research.allowDomains`.
   - Der Skin wird beim nächsten (Re-)Spawn sichtbar. `/aibrain persona apply` macht Remove und
     Spawn an gleicher Stelle, das Inventar bleibt über die bestehende Persistenz erhalten.
8. **Name:**
   - Die Persona trägt `botName`. `/aibrain persona select <id>` mit anderem `botName` fragt
     nicht nach, sondern verlangt `/aibrain persona rename <neu>`.
   - `rename` kopiert `config/aibrain/<alt>-inventory.json` und `config/aibrain/companion/<alt>/`
     auf den neuen Namen und spawnt neu.
   - Die vanilla-`playerdata` hängt an der Offline-UUID. Das Inventar kommt dann aus der
     JSON-Kopie, Erfolge und Statistiken starten neu (im Befehl ausgeben).
   - Namensregel: `^[A-Za-z0-9_]{3,16}$`. Keine Wörter `bot`, `ai`, `npc` als Teilstring
     (Warnung, nicht verboten), passend zur Entscheidung „keine Kennzeichnung".
9. **Befehle und Web:**
   - `/aibrain persona` (aktive Persona, eine Zeile `PERSONA <id> name=<botName> skin=<yes|no> proactivity=<n>`)
   - `/aibrain persona list`, `select <id>`, `apply`, `rename <name>`,
     `skin from-player <name>`, `skin set <v> <s>`
   - Web-Allowlist: `^aibrain persona( list| select [a-z0-9_-]{1,32})?$`. Die Auswahl-UI gehört
     zum WEB-Epic.

## Akzeptanzkriterien
Prüfquelle ist der Server-Log (`docker compose logs mc` bzw. `logs/latest.log`) mit den
`ChatGate`-Zeilen und den Chatzeilen `<Max> …`. Dazu kommen Weltzustand und `state/runs.jsonl`,
nie die Agentenantwort.
- [ ] **AC1 Keine Kennzeichnung:** Nach einem kompletten `lab.py --next`-Lauf enthält der Log
  keine Chatzeile mit `[AIBrain]`. `list` zeigt den `botName` der Persona.
- [ ] **AC2 Rate-Limit:**
  - Ablauf: In 60 s werden 20 Warnanlässe erzeugt (Testharness: 10 ×
    `effect give headlessbot minecraft:instant_damage 1 0` plus `effect … regeneration`).
  - Prüfung: Im Log stehen höchstens 5 `<Max>`-Zeilen in diesem Fenster und keine identische
    Zeile doppelt innerhalb von 5 min. Ein Unit-Test belegt dasselbe für alle Kinds.
- [ ] **AC3 Creeper-Warnung:**
  - Ablauf: `execute at headlessbot rotated as headlessbot run summon minecraft:creeper ^ ^ ^-5 {NoAI:0b}`
    (hinter dem Spieler).
  - Prüfung: Innerhalb von 2 s steht eine Zeile `ChatGate sent kind=WARNING_CRITICAL template=warn_creeper`
    mit Text, der `hinter dir` enthält. Das gilt bei allen drei Personas, auch `still`.
- [ ] **AC4 Stumm:** Nach `Max, sei still` gibt es 30 min lang keine `SMALLTALK`/`SUGGESTION`-Zeile
  (`ChatGate dropped … reason=muted` erlaubt). AC3 löst weiter aus.
- [ ] **AC5 Unterscheidbarkeit:**
  - Ablauf: Dasselbe Skript (`scripts/persona_test.py`) läuft mit jeder Persona.
  - Prüfung: Die Persona-Zeilen (`template=` gleich) unterscheiden sich im Text (Template-Sets
    disjunkt). Die mittlere Zeichenlänge der `REPLY`-Zeilen von `still` ist ≤ 60 % von `frech`.
    `still` sendet 0 `SMALLTALK`.
  - Manuell: 3 Personen ordnen 15 anonymisierte Zeilen den Personas zu, ≥ 80 % richtig
    (Protokoll in `docs/PROGRESS.md`).
- [ ] **AC6 Keine Verschlechterung:** Die Labor-Szenarien `wood-to-sword`, `wooden-pickaxe-stone`,
  `torch-light` laufen je 2× pro Persona (`state/runs.jsonl` mit Feld `persona`). Die Zahl der
  PASS je Persona weicht um höchstens 1 von `hilfsbereit` ab, die mittlere Schrittzahl um
  höchstens 15 %.
- [ ] **AC7 Skin:**
  - Ablauf: `aibrain persona skin from-player <Testaccount>`, `aibrain persona apply`.
  - Prüfung: `aibrain persona` zeigt `skin=yes`. Ein Skript dekodiert den base64-`value` aus
    der Persona-Datei: `textures.SKIN.url` beginnt mit `https://textures.minecraft.net/`, und
    die Signatur ist nicht leer.
  - Manuell: Screenshot im eigenen Client zeigt den Skin (Datei in `docs/examples/`).

## Testplan
- **Unit (`src/test/java/gg/kai/aibrain/companion/chat/`):**
  - `ChatGateTest` mit Fake-Uhr: alle Regeln der Tabelle, Kürzen an Wortgrenze, Dedupe,
    Kind-Cooldowns, Stumm.
  - `TemplateRenderTest`: Platzhalter, Fallback auf `hilfsbereit`.
  - `RelativeDirTest`: `{dir}` aus Yaw.
  - `PersonaStoreTest`: Kopieren der Defaults ohne Überschreiben, ungültige Datei → Default.
  - `NameRuleTest`.
- **Live:** `scripts/persona_test.py`:
  - Ablauf: für jede Persona `aibrain persona select` + `apply`, dann AC2–AC4 mit
    `headlessbot` als Owner, Log auswerten.
  - Ergebnis: Eintrag `companion-persona` in `state/runs.jsonl`.
  - AC6 über `lab.py` mit Umgebungsvariable `AIBRAIN_PERSONA=<id>`. Neu: `lab.py` schreibt das
    Feld `persona` in den Lauf.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| **A (empfohlen):** Templates für alle Ereignisse + Persona-Addon im Prompt für LLM-Chat + `ChatGate` | Billig, vorhersagbar, prüfbar, Warnungen ohne Latenz | Templates wirken nach einiger Zeit repetitiv | Jetzt |
| B: Jede Chatzeile vom LLM formulieren lassen | Natürlich, abwechslungsreich | Kosten, 1–5 s Latenz (zu spät für Creeper), Rate schwer zu halten | Nur für direkte Antworten, mit kleinem Modell |
| C: Templates mit LLM-Varianten, die offline vorab generiert werden (20 pro Key) | Abwechslung ohne Laufzeitkosten | Pflegeaufwand, Qualität prüfen | Als Ausbau nach A |
| D: Echte Spieler-Chat-Pakete (`broadcastChatMessage` mit `PlayerChatMessage.system`) statt System-Zeile | Erscheint als Spielerchat inkl. Chat-Einstellungen | Unsignierte Nachrichten können im Client als „nicht sicher" markiert werden (?) – wäre eine Kennzeichnung | Nur wenn der Client-Test keine Markierung zeigt |

**Was wäre, wenn …**
- … **mehrere Spieler gleichzeitig mit dem Bot reden**? → `REPLY` geht an alle sichtbar, aber
  das Minutenlimit gilt global. Bei Überlauf bekommen Owner und Friends Vorrang vor Gästen.
  Verworfene Antworten an Gäste werden nicht nachgeholt, Owner-Antworten bis zu 3 s verzögert.
- … **eine Warnung genau dann nötig ist, wenn das Limit erschöpft ist**? → `WARNING_CRITICAL`
  darf das Minutenlimit um 1 überschreiten. Ist auch das verbraucht, wird verworfen und geloggt.
  Lieber eine verpasste Warnung als Spam, das Handeln (Schützen) läuft in CMP-1/TOK-3
  unabhängig vom Chat.
- … **die Persona den Agenten verschlechtert** (z. B. „still" führt zu weniger Rückfragen und
  mehr Fehlern)? → AC6 misst das. Weicht eine Persona ab, wird ihr `promptAddon` gekürzt. Die
  Tool-Regeln im System-Prompt stehen **vor** dem Persona-Block und werden nie verändert.
- … **der gewählte Skin keine gültige Signatur hat oder Mojang nicht erreichbar ist**? → Der
  Spawn läuft ohne `textures` (Standard-Skin) und loggt ein WARN. `persona` zeigt `skin=no`, es
  gibt keinen Absturz und keinen Netzaufruf beim Spawn.
- … **ein Spieler den Bot beleidigt oder provoziert**? → Kein Gegenangriff, keine Beleidigung
  (Regel im Persona-Block für alle Personas). Die Antwort ist höchstens eine kurze `REPLY` und
  läuft durch denselben `ChatGate`.
- … **der Server einen Chatfilter oder Anti-Spam-Plugins hat** (später Paper)? → Die Limits
  liegen absichtlich unter üblichen Anti-Spam-Schwellen (?). Kicks wegen Spam landen im Log.

## Risiken und offene Fragen
- (?) authlib-API für `GameProfile`/`PropertyMap` in 26.3 und ob Clients auf Offline-Servern
  signierte Texturen eines Offline-UUID-Profils anzeigen. Vor der Umsetzung als 1-h-Spike prüfen.
- Rechtliches: Skins anderer Spieler nur mit Erlaubnis. MineSkin-Nutzungsbedingungen vor dem
  Hosting (H3) prüfen.
- Entscheidung für den Projektinhaber: Standard-Persona und Standardsprache (DE oder EN nach
  Client-Sprache des Owners, `ClientInformation.language` (?)).
- Mit Modell-Routing (AI-Epic) klären, welches Modell freie Antworten im Persona-Ton schreibt.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
Zusätzlich: CAPABILITIES-Limitation 4 (Skin) aktualisieren.
