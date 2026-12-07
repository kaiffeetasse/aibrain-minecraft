# CON-6 · Reconnect-Härte: Kick-Gründe, Backoff, keine Rückkehr an den Weltspawn

| Feld | Wert |
|---|---|
| **Epic** | Connector (CON) |
| **Priorität** | P2 |
| **Horizont** | H2 (Companion läuft stundenlang; Server-Neustarts und Kicks dürfen ihn nicht verlieren) |
| **Aufwand** | M (1–2 Tage) |
| **Abhängig von** | CON-8 (`ConnectionSupervisor` und `/connection` ersetzen den Thread in `maybeAutoConnect`) |
| **Quelle** | KNOWN_ISSUES #21, TODO P2 „Connector: Reconnect-Härte", KNOWN_ISSUES #11 (Whitelist-Kick), CON-1 (abgelaufene Session) |
| **Status** | offen |

## User Story
Als Betreiber möchte ich, dass der Connector nach einem Kick oder Server-Neustart mit sinnvoller Wartezeit
zurückkommt, bei endgültigen Gründen (Whitelist, Bann, falsche Version) aufhört und den Grund nennt, und nach
dem Wiedereintritt dort weitermacht, wo er war, damit der Companion ohne Aufsicht stabil läuft.

## Ausgangslage (Ist-Zustand)
- `ConnectorClient.maybeAutoConnect()` (Zeilen 115–159): Daemon-Thread, 3600 Versuche à 500 ms (≈ 30 min, danach
  stilles Ende), erster Versuch frühestens nach 16 × 500 ms, danach fester Abstand `cooldown = 40` (≈ 20 s). Der Grund
  eines Kicks wird nirgends gelesen; `/state` zeigt nur `{"inGame":false,"detail":"no player (menu or connecting)"}`.
- Ein Whitelist-Kick (KNOWN_ISSUES #11) führt zu endlosen Versuchen alle ~20 s.
- `tick()` setzt bei `player == null` alle Aufgaben zurück (`clearTasks()`); eine laufende `/goto` geht beim
  Reconnect kommentarlos verloren (`RemoteActionTask` meldet dann `connector is not in game`).
- KNOWN_ISSUES #21: Nach einem Reconnect sprang `pos` von `[100.77,145.0,-28.5]` auf `[203.58,101.0,203.94]`.
  Die dort genannte Ursache („tritt als neuer Spieler ein") ist **nicht belegt**: Vanilla speichert die Position je
  UUID in `world/players/data/<uuid>.dat` (KNOWN_ISSUES #4 bestätigt das für Docker). Mögliche Ursachen (?):
  (a) der Bot war vor dem Reconnect gestorben und respawnte am Spawn, (b) anderer Name → andere Offline-UUID
  (`HeadlessBot` vs. `headlessbot`), (c) Server wurde hart beendet, bevor die Spielerdaten geschrieben waren, (d) andere Welt/anderer Server.
- Verfügbare API (geprüft mit `javap`): `DisconnectedScreen` hat das private Feld `details` vom Typ
  `DisconnectionDetails(Component reason, Optional<Path> report, Optional<URI> bugReportLink)` und die öffentliche
  Methode `getNarrationMessage()`. Fabric API enthält `fabric-screen-api-v1` (`ScreenEvents.AFTER_INIT`) und
  `fabric-networking-api-v1` (`ClientPlayConnectionEvents.JOIN/DISCONNECT`, ohne Grund).
- Das Connector-Mod hat bisher **keine** Mixins (`fabric.mod.json` ohne `mixins`).

## Ziel (Soll-Zustand)
- Jeder Verbindungsverlust wird mit Grund, Zeit und Klasse (`transient|permanent|auth|duplicate`) erfasst und über `/connection` gemeldet.
- Wiederverbinden mit exponentiellem Backoff (5 s → 10 → 20 → … max 300 s, ±20 % Zufall), Rücksetzen nach 60 s stabilem Spiel.
- Endgültige Gründe → kein weiterer Versuch, Phase `GAVE_UP`, klarer Hinweis (z. B. exakte Groß-/Kleinschreibung des Namens).
- Nach dem Wiedereintritt: Ist der Bot ohne eigenen Tod mehr als 16 Blöcke von der letzten Position entfernt, wird das
  protokolliert und er läuft (A*, kein Teleport) zurück, sofern `returnAfterReconnect` an ist.
- Eine laufende Aktion endet beim Disconnect mit `failed: disconnected (<Grund>)` statt still zu verschwinden.

## Umsetzung
1. **Grund erfassen** – `connector/mod/src/main/java/gg/kai/connector/mixin/DisconnectedScreenAccessor.java` (neu):
   ```java
   @Mixin(DisconnectedScreen.class)
   public interface DisconnectedScreenAccessor {
       @Accessor("details") DisconnectionDetails connector$details();
   }
   ```
   plus `connector/mod/src/main/resources/aibrain-connector.mixins.json` (neu, `"client": ["DisconnectedScreenAccessor"]`)
   und Eintrag `"mixins": ["aibrain-connector.mixins.json"]` in `fabric.mod.json`.
   In `ConnectorClient.onInitializeClient()`: `ScreenEvents.AFTER_INIT.register((client, screen, w, h) -> { if (screen instanceof DisconnectedScreen d) supervisor.onDisconnected(reasonOf(d)); })`.
   `reasonOf` = `accessor.connector$details().reason().getString()`, Fallback `d.getNarrationMessage().getString()`.
2. **Klassifikation** – `connector/mod/src/main/java/gg/kai/connector/DisconnectReason.java` (neu, rein, unit-testbar):
   ```java
   enum Kind { TRANSIENT, PERMANENT, AUTH, DUPLICATE }
   static Kind classify(String reasonText)
   ```
   Regeln (Teilstring, klein geschrieben; Texte der englischen Vanilla-Sprachdatei, Client-Sprache ist `en_us` (?)):
   | Text enthält | Kind | Hinweis in `/connection.hint` |
   |---|---|---|
   | `not white-listed` | PERMANENT | „Name muss exakt zur Whitelist passen (Groß-/Kleinschreibung), siehe KNOWN_ISSUES #11" |
   | `banned` | PERMANENT | – |
   | `outdated client`, `outdated server`, `incompatible` | PERMANENT | „Server-Version ≠ 26.3" |
   | `failed to verify username`, `invalid session` | AUTH | „Token erneuern (CON-1)" |
   | `logged in from another location`, `name is already` | DUPLICATE | „Konto läuft schon woanders" |
   | `server is full`, `server closed`, `timed out`, `connection refused`, `kicked by an operator`, alles andere | TRANSIENT | – |
3. **Backoff im `ConnectionSupervisor`** (Klasse aus CON-8):
   - `nextDelayMs(attempt) = min(300_000, 5_000 * 2^(attempt-1)) * (0.8 + 0.4*random)`; `attempt` wird nach 60 s ununterbrochen `IN_GAME` auf 0 gesetzt.
   - `DUPLICATE`: fester Abstand 300 s (der andere Client soll nicht dauernd gekickt werden).
   - `PERMANENT`: Phase `GAVE_UP`, keine Versuche; neuer Versuch nur über `GET /connect` (CON-8) oder Neustart.
   - `AUTH`: Phase `GAVE_UP` und, wenn `-Dconnector.exitOnAuth=true` (von `launch_fabric.py --account` gesetzt), Prozessende mit Exit-Code **75**;
     `launch_fabric.py --restart-on-exit` (CON-1) holt dann ein frisches Token.
4. **`GET /connection`** (Antwortform aus CON-8) wird um diese Felder ergänzt:
   ```json
   {"phase":"BACKOFF","server":"mc:25565","name":"headlessbot","attempt":3,"nextAttemptInMs":18400,
    "lastDisconnect":{"at":"2026-12-07T10:15:02Z","reason":"Server closed","kind":"TRANSIENT","hint":null},
    "history":[{"at":"…","reason":"…","kind":"…"}]}
   ```
   `history` hält die letzten 20 Einträge. `/state` bekommt bei `inGame:false` zusätzlich `"connection":"<phase>"` und `"lastDisconnect":"<reason>"`.
5. **Laufende Aktion beenden** – im Supervisor beim Übergang `IN_GAME → DISCONNECTED`: `lastDetail = "failed: disconnected (" + reason + ")"`
   und `action.status = "failed"` (Aktionsprotokoll aus CON-2), danach `clearTasks()`. `RemoteActionTask` erkennt `failed` ohne Änderung.
6. **Position merken und Verdrängung erkennen** – `connector/mod/src/main/java/gg/kai/connector/SessionMemory.java` (neu):
   - Alle 100 Ticks und beim Disconnect: `{"server","name","pos":[x,y,z],"dimension","health","deaths","at"}` in
     `<gameDir>/config/aibrain-connector-session.json` (atomar schreiben), Schlüssel `server|name`.
   - Beim Join (`ClientPlayConnectionEvents.JOIN`, erster Tick mit Spieler): Abstand zur gespeicherten Position berechnen.
     `> 16` Blöcke oder andere Dimension → Log-Zeile `[connector] reconnect displacement <d> blocks, died=<bool>` und
     `/connection.lastJoin = {"displacement":d,"died":bool,"from":[…],"to":[…]}`.
   - `died` = `deaths` stieg vor dem Disconnect oder Health war 0 → kein Rückweg (Respawn am Bett/Spawn ist Vanilla-Verhalten; Items holen ist eine eigene BOT-Story).
   - Sonst, wenn `-Dconnector.returnAfterReconnect=true` (Default **true**), `goal = gespeicherte Position` setzen (bestehender A*-Pfad).
     Ziele > 200 Blöcke Manhattan überschreiten `Pathfinder.find(..., 256)` → in Etappen von 64 Blöcken in Zielrichtung, max. 10 Etappen;
     `detail` beginnt mit `returning to last position`, Ende `arrived at …` oder `failed: return …`.
7. **Ursache von KNOWN_ISSUES #21 klären (erster Schritt der Umsetzung, vor Schritt 6):** Reproduktion mit RCON `kick headlessbot` nach einem
   `/goto` 30 Blöcke weg; dabei `data get entity headlessbot Pos` vor dem Kick, Datei `world/players/data/<offline-uuid>.dat`
   Änderungszeit, und `/connection.lastJoin`. Ergebnis in `docs/LEARNINGS.md`. Bleibt der Bot an Ort und Stelle, ist #21 durch
   Hypothese (a)–(d) erklärt und Schritt 6 nur Absicherung.
8. **Doku:** KNOWN_ISSUES #21 aktualisieren (Ursache belegt), `docs/CONNECTOR.md` Abschnitt „Verbindung" mit Phasen und Gründen.

## Akzeptanzkriterien
- [ ] AC1 Build grün, `DisconnectReasonTest` und `BackoffTest` grün.
- [ ] AC2 RCON `kick headlessbot Wartung` → `/connection.lastDisconnect.reason` enthält „Wartung", `kind:"TRANSIENT"`; RCON `list` zeigt den Bot nach ≤ 15 s wieder.
- [ ] AC3 `whitelist remove headlessbot` + `kick headlessbot` → `/connection.phase == "GAVE_UP"`, `hint` nennt die Whitelist; im Serverlog erscheinen in den nächsten 5 min **keine** weiteren Join-Versuche des Namens (`grep -c "headlessbot.*lost connection\|logged in"` unverändert).
- [ ] AC4 `docker compose stop mc`, 90 s warten, `docker compose start mc` → `/connection.history` zeigt wachsende Abstände (z. B. 5, 10, 20, 40 s ±20 %), Bot ist ≤ 60 s nach Serverstart wieder in `list`.
- [ ] AC5 Bot läuft per `/goto` 30 Blöcke vom Spawn weg, `kick` → nach dem Rejoin ist `/state.pos` ≤ 2 Blöcke von der Position vor dem Kick (RCON `data get entity headlessbot Pos` vor/nach).
- [ ] AC6 Laufende `/goto` beim Kick → `/state.detail` beginnt mit `failed: disconnected`; im Server-Mod endet der `RemoteActionTask` mit `ok:false` statt Timeout nach 1200 Ticks.
- [ ] AC7 Verdrängung simuliert: Connector stoppen, in `<gameDir>/config/aibrain-connector-session.json` die gespeicherte Position auf einen
      40 Blöcke entfernten, begehbaren Punkt setzen (Health > 0, `deaths` unverändert), Connector starten → Client-Log
      `reconnect displacement 40` (±1), danach `/state.detail` = `arrived at …` und RCON `data get entity headlessbot Pos` ≤ 2 Blöcke vom gesetzten Punkt.
      Mit `deaths` um 1 erhöht → kein Rückweg (`lastJoin.died:true`).

## Testplan
- **Unit:** `connector/mod/src/test/java/gg/kai/connector/`
  - `DisconnectReasonTest`: jede Tabellenzeile + unbekannter Text → TRANSIENT; Groß-/Kleinschreibung egal.
  - `BackoffTest`: Folge der Verzögerungen ohne Zufall (Zufall injizierbar), Obergrenze 300 s, Reset nach 60 s Spielzeit, DUPLICATE fest 300 s.
  - `SessionMemoryTest`: `decideReturn(saved, now, died)` → `NONE | WALK(stages)`; Etappenbildung für 500 Blöcke; andere Dimension → NONE mit Log.
- **Live:** `scripts/connector_reconnect_test.py` (neu) mit Docker-Stack: AC2–AC6 nacheinander, Prüfungen per RCON und `/connection`, Lauf `connector-reconnect` in `state/runs.jsonl`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| **A (empfohlen):** Grund aus `DisconnectedScreen` per Accessor-Mixin, Supervisor im Client-Mod | Exakter Text, keine Abhängigkeit vom Log-Format, reagiert im selben Prozess | Erstes Mixin im Connector | Standard |
| B: Grund aus `connector/client/logs/latest.log` parsen (Python-Supervisor) | Kein Mixin | Logformat ändert sich je Version, Verzögerung, zweiter Prozess muss den Client neu starten | Wenn Mixins im Connector unerwünscht sind |
| C: Prozess bei jedem Disconnect beenden und von außen (Docker `restart: unless-stopped`) neu starten | Einfach | 30–60 s Kaltstart je Kick, kein Grund, Endlosschleife bei Whitelist | Nicht wählen |

**Was wäre, wenn …**
- … der Server mit `/stop` neu startet und die Spielerdaten erst beim Stop schreibt → Rejoin-Position stimmt (Vanilla); bei hartem Absturz kann der Server bis zu 5 min alte Daten laden (?, Autosave-Intervall) → Displacement-Erkennung greift, Rückweg aktiv.
- … der Client-Sprachcode nicht Englisch ist → Klassifikation scheitert; deshalb `lang:en_us` in `options.txt` erzwingen (Entrypoint) und zusätzlich, wo vorhanden, den Übersetzungsschlüssel der `Component` prüfen (`TranslatableContents.getKey()`, z. B. `multiplayer.disconnect.not_whitelisted`).
- … ein Plugin-Kicktext frei formuliert ist („Bitte zuerst registrieren") → TRANSIENT mit Backoff bis 300 s; `history` zeigt den Text, Betreiber entscheidet.
- … der Rückweg nach dem Reconnect durch Lava/Abgrund führt → bestehende Pfad-Grenzen (`stuck`, `no path`) beenden den Rückweg mit `failed: return …`; kein erneuter Versuch bis zum nächsten Agentenbefehl.
- … zwei Container denselben Namen nutzen → DUPLICATE, 300-s-Takt verhindert gegenseitiges Kicken im Sekundentakt; Lockdatei aus CON-1 verhindert den Fall für MSA-Konten.

## Risiken und offene Fragen
- (?) Name des privaten Felds `details` bleibt in 26.3.x stabil; der Fallback über `getNarrationMessage()` fängt ein Umbenennen ab.
- (?) Ob `ScreenEvents.AFTER_INIT` beim `DisconnectedScreen` auch nach einem Verbindungsabbruch während des Logins feuert (Join-Phase); Live-Test mit `whitelist` klärt das.
- Der Rückweg verändert das Verhalten auf fremden Servern (Bot läuft los, ohne Befehl) → per Default nur auf eigenen Servern? Entscheidung Projektinhaber (siehe Bericht).

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
Zusätzlich: KNOWN_ISSUES #21 mit belegter Ursache geschlossen, TODO P2 „Reconnect-Härte" abgehakt.
