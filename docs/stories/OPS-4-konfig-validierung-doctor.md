# OPS-4 · Konfig-Validierung beim Start und `doctor`-Befehl

| Feld | Wert |
|---|---|
| **Epic** | OPS – Labor, Tests und Betrieb |
| **Priorität** | P1 |
| **Horizont** | H1 |
| **Aufwand** | M (1–2 Tage) |
| **Abhängig von** | – (OPS-3 verlinkt `doctor` in der Installationsanleitung) |
| **Quelle** | KNOWN_ISSUES #18 (auch #11 Whitelist, #12 Port belegt); LEARNINGS 2026-12-06 „Serverstart ohne .env kostet den API-Key", „Manuell gestarteter Survivalserver hat keinen API-Key", „Headless-Connector: vier Stolpersteine bis zum Join" |
| **Status** | offen |

## User Story
Als Betreiber (Mensch oder Labor-Cron) möchte ich beim Serverstart und auf Befehl eine klare Liste sehen, welche Konfiguration fehlt oder falsch ist, damit ein fehlender API-Key, ein belegter Port oder ein falsch geschriebener Bot-Name nicht erst nach Minuten als rätselhafter Fehlschlag auftaucht.

## Ausgangslage (Ist-Zustand)
- **API-Key nur aus der Umgebung:** `AIBrainConfig.apiKey()` liest `AIBRAIN_API_KEY`, dann `DEEPSEEK_API_KEY`, dann die in `llm.apiKeyEnv` genannte Variable. Fehlt er, merkt man es erst bei `/aibrain task`: `AgentController.submit()` setzt `lastResult = "FAIL agent: no API key (set AIBRAIN_API_KEY or DEEPSEEK_API_KEY)"`.
- **Beim Start keine Warnung:** `AIBrainMod.onInitialize()` loggt nur `AIBrain Companion initialized (Minecraft 26.3, server-side)`.
- **Belege, was das kostet:**
  - KNOWN_ISSUES #18, LEARNINGS 2026-12-06: per Hand gestarteter Server ohne `set -a && . ~/.hermes/.env` → jeder Lauf bricht mit „no API key" ab.
  - BACKLOG #7 (20:09): ein Lauf ohne Key pollte weiter und schrieb einen doppelten Datensatz; seitdem wertet `lab.py::run_scenario()` „no API key" als Infrastruktur.
  - LEARNINGS „Headless-Connector: vier Stolpersteine": fehlendes `fabric.gameJarPath`, fehlende Fabric API, Whitelist-Name mit anderer Groß-/Kleinschreibung (`HeadlessBot` vs. `headlessbot`, KNOWN_ISSUES #11), belegter Port 8799 (KNOWN_ISSUES #12) – „Jeder dieser Punkte sieht wie ein anderer Fehler aus."
- **Docker:** `docker-compose.yml` verlangt `AIBRAIN_RCON_PASSWORD` (`${…:?…}`), reicht `AIBRAIN_API_KEY: ${AIBRAIN_API_KEY:-}` aber stillschweigend leer durch. `.env.example` setzt `AIBRAIN_RCON_PASSWORD=change-me`.
- **Host-Skripte:** `mcenv.rcon_settings()` bricht ohne Passwort mit `SystemExit("AIBRAIN_RCON_PASSWORD missing (.env)")` ab – gut, aber es gibt keine Gesamtprüfung. `mcenv.start_server()` (lokal) liest `~/.hermes/.env`, der Docker-Pfad liest `.env`.
- **Falscher Key / falsches Modell** fällt erst im ersten LLM-Aufruf als `LLM HTTP 401` bzw. `model call failed` auf (`LlmClient.chat`, `AgentController`).

## Ziel (Soll-Zustand)
- Beim Serverstart loggt der Mod einen kompakten Konfigurationsbericht; fehlt der Key, steht eine **WARN**-Zeile mit Abhilfe im Log und in `aibrain status`.
- `/aibrain doctor` (Spiel/RCON) prüft die Mod-Seite: Key, LLM-Endpunkt, Modell, Körper-Modus und Connector, Guides, Config-Datei. Ausgabe menschenlesbar oder als JSON.
- `python3 scripts/doctor.py` prüft die Host-Seite: `.env`, Ports, Java, Docker, Jars, Whitelist, Connector-Dateien, und ruft `aibrain doctor json` per RCON auf.
- `lab.py` und `survival_test.py` brechen vor dem Lauf mit klarer Meldung ab, wenn `doctor` einen **FAIL** meldet; es entsteht kein Szenario-Datensatz.
- Kein Prüfschritt gibt den Key oder das RCON-Passwort aus.

## Umsetzung
1. **Neue Klasse `src/main/java/gg/kai/aibrain/config/ConfigDoctor.java`:**
   ```java
   public record Finding(String id, Level level, String message, String fix) {}
   public enum Level { OK, WARN, FAIL }
   public static List<Finding> quickChecks();                    // ohne Netzwerk, für den Start
   public static CompletableFuture<List<Finding>> fullChecks();  // inkl. HTTP, für /aibrain doctor
   ```
   Prüfungen (ID → Bedingung → Level):
   | ID | Prüfung | Level bei Fehler | Fix-Text |
   |---|---|---|---|
   | `config.file` | `AIBrainConfig.getPath()` existiert und ist gültiges JSON (beim Laden schon geparst; Fehler aus `load()` merken) | FAIL | „config/aibrain.json ist kein gültiges JSON – Datei prüfen oder löschen (Defaults werden neu geschrieben)" |
   | `llm.key` | `AIBrainConfig.apiKey()` nicht leer; Quelle merken (`AIBRAIN_API_KEY`/`DEEPSEEK_API_KEY`/`apiKeyEnv:<NAME>`) | FAIL | „Setze AIBRAIN_API_KEY oder DEEPSEEK_API_KEY in der Umgebung des Serverprozesses (Docker: .env; lokal: set -a && . ~/.hermes/.env)" |
   | `llm.baseUrl` | URI parsebar, Schema `https` (oder `http` für `localhost`) | FAIL | – |
   | `llm.reachable` (nur full) | `GET {baseUrl}/models` mit `Authorization: Bearer`, Timeout 5 s; 200 → OK; 401/403 → FAIL „Key abgelehnt"; andere/Timeout → WARN | FAIL/WARN | – |
   | `llm.model` (nur full) | Modell-ID in der `/models`-Antwort enthalten; Endpunkt liefert keine Liste → WARN „nicht prüfbar" (?) | WARN | – |
   | `agent.maxSteps` | ≥ 60, sonst WARN mit Verweis auf KNOWN_ISSUES #7 | WARN | – |
   | `body.mode` | `local` oder `remote`, sonst FAIL | FAIL | – |
   | `body.connector` (nur full, nur `remote`) | `GET {body.url}/state` < 2 s, `inGame:true` | FAIL/WARN | „docker compose up -d connector; Name in AIBRAIN_WHITELIST exakt gleich schreiben" |
   | `guides.count` | `GuideStore` hat > 0 Guides geladen | WARN | „guides/ nach config/aibrain/guides kopieren bzw. mounten" |
   | `research.searxng` | leer → OK (deaktiviert), sonst URI parsebar | WARN | – |
   Schlüsselausgabe nur als `set (Quelle AIBRAIN_API_KEY, 35 Zeichen)`; nie Präfix oder Suffix.
2. **Start-Bericht:** in `AIBrainMod.onInitialize()` nach `AIBrainConfig.load()` `ConfigDoctor.quickChecks()` ausführen; jede Nicht-OK-Zeile als `LOGGER.warn("[doctor] {} {}: {} → {}", level, id, message, fix)`; eine Sammelzeile `[doctor] 0 FAIL, 1 WARN – /aibrain doctor für Details`. Der Server startet trotzdem (Selftest ohne Key bleibt möglich, HANDOVER §4 A).
3. **Befehl** in `command/BotCommands.java`: `.then(Commands.literal("doctor") … )` mit optionalem Argument `json`. Ohne Argument: eine Zeile pro Befund `[OK|WARN|FAIL] <id> – <message>`; mit `json`: `{"ok":false,"fail":1,"warn":1,"findings":[{"id":"llm.key","level":"FAIL","message":"…","fix":"…"}]}`. Ausführung asynchron (`fullChecks()`), Antwort über `source.sendSuccess` auf dem Server-Thread (`server.execute`). Berechtigung: wie die übrigen `aibrain`-Befehle (Operator) (?).
4. **`aibrain status`** um `key: set|missing` ergänzen (kurz, für `lab.py::bot_status()` unschädlich, Regex `HP ([\d.]+)` bleibt gültig).
5. **Host-Skript `scripts/doctor.py`** (Standardbibliothek, Exit 0 = kein FAIL, 1 = FAIL, 2 = nur WARN mit `--strict`):
   - `.env` vorhanden (Docker-Modus, `mcenv.is_docker()`); `AIBRAIN_RCON_PASSWORD` gesetzt und ≠ `change-me`.
   - API-Key: in `.env` (Docker) bzw. `~/.hermes/.env` oder Prozessumgebung (lokal); Docker zusätzlich `docker inspect aibrain-mc --format '{{range .Config.Env}}{{println .}}{{end}}'` → Variable vorhanden und nicht leer (nur Name/Länge ausgeben).
   - Java: `java -version` meldet 25 (lokal: `~/.local/jdk-25/bin/java`, Mac: `$JAVA_HOME`).
   - Docker: `docker compose version`, Container `aibrain-mc` läuft.
   - Ports: 25566, 25576 (RCON), 18799 (Connector) – frei vor dem Start bzw. vom erwarteten Prozess belegt (`socket.connect_ex`); Warnung bei 8799 (KNOWN_ISSUES #12).
   - Jars: `build/libs/aibrain-*.jar` (bzw. stabiler Pfad aus OPS-3) existiert und ist nicht leer; Connector-Jar analog.
   - Whitelist: `SERVER_DIR/whitelist.json` enthält `CONNECTOR_USERNAME` **exakt** (case-sensitiv); Treffer nur bei anderer Schreibweise → FAIL mit beiden Schreibweisen (KNOWN_ISSUES #11).
   - Connector-Laufzeit: `connector/versions/26.3/`, `connector/libraries/`, `connector/assets/` vorhanden (sonst WARN mit `connector_spike.py`-Befehl).
   - Mod-Seite: RCON `aibrain doctor json` → Befunde übernehmen.
   Ausgabe wie oben; `--json` für Maschinen.
6. **Einbindung in Läufe:** `lab.py::run_scenario()` ruft nach `ensure_server()` `doctor.mod_findings()` (RCON `aibrain doctor json`); bei `llm.key`/`llm.reachable` FAIL → Ausgabe `INFRA: doctor <id>` und **kein** Datensatz (wie heute bei „no API key"). `survival_test.py` ebenso vor `aibrain spawn`.
7. **Docker-Hinweis:** `.env.example` Kommentar „Ohne Key startet der Server, aber der Agent bleibt aus – prüfen mit `python3 scripts/doctor.py`". `docker-compose.yml` unverändert lassen (leerer Key ist für Selftest legitim).
8. **Doku:** HANDOVER §4 (Schritt nach dem Start: `python3 scripts/doctor.py`), KNOWN_ISSUES #18 schließen, LEARNINGS-Eintrag.

## Akzeptanzkriterien
- [ ] AC1 Server ohne `AIBRAIN_API_KEY`/`DEEPSEEK_API_KEY` starten: `logs/latest.log` enthält `[doctor] FAIL llm.key` und die Sammelzeile; Server erreicht trotzdem `Done (`.
- [ ] AC2 `python3 scripts/rcon.py "aibrain doctor json"` liefert gültiges JSON mit `"ok":false` und einem Befund `id == "llm.key"`, `level == "FAIL"`.
- [ ] AC3 Mit gültigem Key: `aibrain doctor json` → `llm.key` OK, `llm.reachable` OK (HTTP 200); mit absichtlich falschem Key (`AIBRAIN_API_KEY=invalid`) → `llm.reachable` FAIL „Key abgelehnt".
- [ ] AC4 `grep -c "<tatsächlicher Key>" logs/latest.log` = 0 und die Ausgabe von `scripts/doctor.py --json` enthält den Key nicht (Prüfung mit dem echten Key als Suchstring, ohne ihn anzuzeigen).
- [ ] AC5 `body.mode=remote` bei gestopptem Connector → `body.connector` FAIL mit Fix-Text; nach `docker compose up -d connector` → OK mit `inGame:true`.
- [ ] AC6 `CONNECTOR_USERNAME=HeadlessBot` bei Whitelist-Eintrag `headlessbot` → `scripts/doctor.py` FAIL `whitelist.case` mit beiden Schreibweisen.
- [ ] AC7 `python3 scripts/lab.py --id wood-to-sword` ohne Key: Ausgabe `INFRA: doctor llm.key`, Exit 0, `wc -l state/runs.jsonl` unverändert.

## Testplan
- **Unit:** `src/test/java/gg/kai/aibrain/config/ConfigDoctorTest.java` – Prüflogik mit injizierbaren Quellen (Umgebungs-Lookup als `Function<String,String>`, HTTP-Client als Interface wie in `RemoteBodyTest`): leerer Key → FAIL, 401 → FAIL, 200 ohne Modell → WARN, Key taucht in keinem `Finding.message` auf. `scripts/test_doctor.py` – Whitelist-Case-Prüfung, `change-me`-Erkennung, Port-Prüfung mit einem lokal gebundenen Test-Socket.
- **Live:** Docker-Stack: (1) ohne Key starten → AC1/AC2; (2) `.env` mit Key, `docker compose up -d --force-recreate mc` → AC3; (3) Connector stoppen/starten → AC5; (4) AC7 mit `lab.py`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A Mod-Prüfung (Start + `/aibrain doctor`) plus Host-Skript `doctor.py` (empfohlen) | Deckt beide Fehlerorte ab; Mod-Seite sieht die echte Prozessumgebung; Host-Seite sieht Ports, Dateien, Whitelist | Zwei Implementierungen | Standard |
| B Server-Start abbrechen, wenn der Key fehlt | Fehler unübersehbar | Selftest und Connector-Tests ohne LLM unmöglich; Spieler wollen den Server trotzdem | Nie als Default; höchstens per `agent.requireKey=true` |
| C Nur Host-Skript | Einfach | Sieht nicht, ob der laufende JVM-Prozess den Key hat (genau KNOWN_ISSUES #18) | Wenn keine Mod-Änderung möglich ist |
| D Key in `config/aibrain.json` erlauben | Kein Umgebungsproblem mehr | Secret in einer Datei, die versehentlich geteilt/committet wird (`testserver-survival/config/aibrain.json` war ein Kandidat) | Nicht empfohlen |

**Was wäre, wenn …**
- … der Anbieter `/models` nicht anbietet (manche OpenAI-kompatiblen Gateways) → `llm.reachable` WARN „nicht prüfbar (HTTP 404)"; optional Minimalaufruf `POST /chat/completions` mit `max_tokens: 1` nur bei `/aibrain doctor deep` (kostet Tokens, deshalb nicht Default).
- … der Anbieter vorübergehend nicht erreichbar ist (Timeout) → WARN, nicht FAIL; `lab.py` bricht nur bei FAIL ab, damit ein kurzer Ausfall keinen Cron-Lauf verhindert, der danach funktioniert hätte (?).
- … der Key über `llm.apiKeyEnv` aus einer exotischen Variable kommt → Quelle wird als `apiKeyEnv:<NAME>` angezeigt; fehlt die Variable, nennt der Fix-Text genau diesen Namen.
- … `doctor` per RCON auf einem älteren Mod ohne den Befehl läuft → Antwort „Unknown or incomplete command"; `doctor.py` meldet WARN „Mod zu alt für doctor – Jar neu bauen" statt abzustürzen.
- … RCON nicht erreichbar ist → `doctor.py` meldet FAIL `rcon.reachable` mit Port und Hinweis `docker compose up -d mc` bzw. `lab.py` startet den Server; die Mod-Prüfungen werden übersprungen (nicht als OK gezählt).

## Risiken und offene Fragen
- Darf `aibrain doctor` von jedem Spieler aufgerufen werden oder nur von Operatoren (?) – Ausgaben enthalten Endpunkt und Modellname, keine Secrets.
- Gibt es weitere Pflichtkonfiguration aus CON-/WEB-Epics (z. B. `AIBRAIN_WEB_TOKEN`, Microsoft-Token-Cache), die `doctor.py` prüfen soll? Erweiterbar über eine Liste `CHECKS` in `doctor.py`.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
