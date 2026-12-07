# CON-8 · Start/Join-Härtung: Whitelist-Namen, Portkonflikte, Auto-Connect statt quickPlay

| Feld | Wert |
|---|---|
| **Epic** | Connector (CON) |
| **Priorität** | P2 |
| **Horizont** | H1 (Grundlage für den Multi-Client-Manager TODO P1-3 und das Web-Session-Formular P1-4) |
| **Aufwand** | M (1–2 Tage) |
| **Abhängig von** | – (CON-6 baut auf dem hier eingeführten `ConnectionSupervisor` auf) |
| **Quelle** | KNOWN_ISSUES #11, #12, #13; HANDOVER §6 „Fallen"; LEARNINGS Zeilen 35–38 und 495–505 (Whitelist/Offline-UUID) |
| **Status** | offen |

## User Story
Als Betreiber (bzw. später der Multi-Client-Manager) möchte ich, dass ein Connector-Start entweder sicher im Spiel
endet oder **vor** dem 30-Sekunden-Kaltstart mit einer klaren Ursache abbricht (falscher Name, belegter Port, falsche
Serverversion), damit niemand mehr Minuten auf einen Client wartet, der nie joinen kann.

## Ausgangslage (Ist-Zustand)
- **Namen (KNOWN_ISSUES #11):** Offline-UUIDs entstehen aus `"OfflinePlayer:" + name` (`scripts/offline_users.py`, `offline_uuid`), daher sind
  `HeadlessBot` und `headlessbot` verschiedene Spieler. `scripts/launch_fabric.py` hat den Default `--username HeadlessBot`, `docker-compose.yml`
  dagegen `CONNECTOR_USERNAME: headlessbot` und `offline_users.py` die Default-Whitelist `AIBrain,headlessbot` – der Script-Default trifft die eigene Whitelist also nicht.
  Der Fehler zeigt sich erst nach dem Kaltstart als Kick „You are not white-listed".
- **Port (KNOWN_ISSUES #12):** `launch_fabric.py` hat den Default `--port 8799` (auf dem Linux-Rechner von `sqlite_web` belegt), der Standard ist 18799.
  `ConnectorClient.startServer()` fängt eine `IOException` beim Binden nur mit `System.err.println(...)` ab: Der Client läuft dann ohne API weiter und ist nutzlos.
- **Auto-Connect (KNOWN_ISSUES #13):** 26.3 ignoriert `--server/--port` und verwirft `--quickPlayMultiplayer` still (HANDOVER §6). Der Workaround
  `ConnectorClient.maybeAutoConnect()` (Zeilen 115–159) ist ein Daemon-Thread mit `Thread.sleep(500)`: erster Versuch fest nach ≥ 8 s
  (`attempt < 16`), danach alle ~20 s, Ende nach 3600 Versuchen ohne Meldung; er ruft `ConnectScreen.startConnecting(null, client, address, data, false, null)`.
  Es gibt keinen Endpunkt, der die Verbindungsphase zeigt, und keinen, der zur Laufzeit zu einem anderen Server wechselt.
- **Version:** Der Client ist 26.3 / Protokoll **777** (`version.json` im Client-Jar). Ein Server mit anderer Version kickt mit „Outdated …" – ebenfalls erst nach dem Kaltstart.
- Verfügbar (geprüft mit `javap`): `Minecraft.isGameLoadFinished()`, `Minecraft.disconnect(Screen, boolean)`, `client.gui.screen()` (wird in `tick()` schon genutzt),
  `ConnectScreen.startConnecting(Screen, Minecraft, ServerAddress, ServerData, boolean, TransferState)`.

## Ziel (Soll-Zustand)
- `launch_fabric.py` prüft vor dem JVM-Start: Name (gegen eine bekannte Whitelist, wenn angegeben), API-Port frei, Server erreichbar und Protokoll 777.
  Jeder Fehler endet in < 5 s mit Exit-Code ≠ 0 und einer JSON-Zeile `{"event":"preflight_failed","check":"…","detail":"…","hint":"…"}`.
- Das Mod beendet sich mit Exit-Code 78, wenn der API-Port nicht gebunden werden kann (statt stumm ohne API zu laufen); `--port 0`/`auto` vergibt einen freien Port und meldet ihn.
- Der Auto-Connect ist eine tick-gesteuerte Zustandsmaschine (`ConnectionSupervisor`): verbindet, sobald das Spiel geladen ist (kein fester 8-s-Schlaf),
  zeigt seine Phase über `GET /connection` und lässt sich per `GET /connect?server=` / `GET /disconnect` steuern.

## Umsetzung
1. **`scripts/connector_preflight.py`** (neu, nur Standardbibliothek; von `launch_fabric.py` importiert und einzeln aufrufbar):
   ```python
   def check_name(name: str, whitelist: Path | None) -> Check
       # Regex ^[A-Za-z0-9_]{3,16}$; mit Whitelist: exakter Treffer ok, nur case-insensitiv → Fehler mit
       # hint="use --username <exakter Name>"; kein Treffer → Fehler. Liefert auch offline_uuid(name) (aus offline_users importiert).
   def check_port(bind: str, port: int) -> Check          # socket.bind-Probe; belegt → Prozess-Hinweis (lsof/ss, falls verfügbar)
   def pick_port(bind: str, start=18799, end=18899) -> int
   def ping_server(host: str, port: int, timeout=5.0) -> dict
       # Server List Ping: Handshake (Protokoll 777, next_state=1) + Status-Request; liefert version.name, version.protocol,
       # players.online/max, enforcesSecureChat. SRV-Auflösung (_minecraft._tcp) nur, wenn kein Port angegeben (?, ohne dnspython: weglassen und dokumentieren).
   def check_server(host, port, expected_protocol=777) -> Check
   @dataclass class Check: name: str; ok: bool; detail: str; hint: str | None
   ```
   CLI: `python3 scripts/connector_preflight.py --server host:port --username headlessbot --port 18799 [--whitelist docker/mc-data/whitelist.json]`
   → eine JSON-Zeile je Prüfung, Exit 0 nur wenn alle ok.
2. **`scripts/launch_fabric.py`** anpassen:
   - Default `--port 18799` (statt 8799); `--port auto` → `pick_port`.
   - `--username` ohne Default (Pflicht, außer mit `--account` aus CON-1); `entrypoint.sh` übergibt ihn schon.
   - Neue Argumente `--whitelist PATH` (optional) und `--skip-preflight`.
   - Vor dem Start alle Prüfungen aus Schritt 1; bei Fehler Ausgabe `{"event":"preflight_failed",…}` auf stderr und Exit 2.
   - Nach dem Start: `{"event":"launched","pid":…,"api":"http://<bind>:<port>","server":"…","username":"…"}` auf stdout (für P1-3-Manager).
3. **Mod: Port-Fehler laut machen** – `ConnectorClient.startServer()`: Bei `BindException` Log `[connector] FATAL: API port <port> in use` und
   `System.exit(78)`. Bei `-Dconnector.port=0` den tatsächlich gebundenen Port aus `server.getAddress().getPort()` in
   `<gameDir>/connector-api.json` schreiben: `{"port":…,"bind":"…","pid":…}`.
4. **Mod: `ConnectionSupervisor`** – `connector/mod/src/main/java/gg/kai/connector/ConnectionSupervisor.java` (neu), ersetzt `maybeAutoConnect()`:
   ```java
   enum Phase { IDLE, WAIT_LOAD, CONNECTING, IN_GAME, DISCONNECTED, BACKOFF, GAVE_UP }
   ConnectionSupervisor(String initialServer /* -Dconnector.server, leer = IDLE */)
   void tick(Minecraft client)                 // aus ClientTickEvents.END_CLIENT_TICK, vor ConnectorClient.tick
   void requestConnect(String hostPort)        // /connect
   void requestDisconnect()                    // /disconnect → Minecraft.disconnect(new TitleScreen(), false) (?, Signatur-Parameter live prüfen), Phase IDLE
   void onDisconnected(String reason)          // Einstieg für CON-6
   JsonObject describe()                       // für /connection
   ```
   - `WAIT_LOAD`: bis `client.isGameLoadFinished()` und kein Overlay mehr aktiv (Ressourcen geladen), dann sofort `CONNECTING`.
   - `CONNECTING`: einmal `ConnectScreen.startConnecting(new TitleScreen(), client, ServerAddress.parseString(server), new ServerData(name, server, ServerData.Type.OTHER), false, null)`;
     Timeout 30 s ohne Spieler → `DISCONNECTED` mit Grund `connect timeout`.
   - `IN_GAME`: `client.player != null`. `DISCONNECTED` → `BACKOFF` mit fester Wartezeit 20 s (wie heute; exponentiell und mit Gründen in CON-6).
   - Kein eigener Thread, kein `Thread.sleep`: Zeit wird in Ticks gezählt.
5. **Neue Endpunkte** in `startServer()`:
   - `GET /connection` → `{"phase":"IN_GAME","server":"mc:25565","name":"headlessbot","since":"2026-12-07T10:00:00Z","attempt":1,"api":{"port":18799}}`
   - `GET /connect?server=host:port` → `{"ok":true}`; ungültige Adresse → `{"ok":false,"detail":"invalid address"}`. Laufende Verbindung wird vorher getrennt.
   - `GET /disconnect` → `{"ok":true}`; Phase `IDLE` (kein Auto-Reconnect, bis `/connect`).
6. **Docker:** `connector/docker/entrypoint.sh` ruft vor `exec` `python3 /app/scripts/connector_preflight.py --server "$CONNECTOR_SERVER" --username "$CONNECTOR_USERNAME"`
   **ohne** Abbruch bei Serverfehler (der `mc`-Container startet evtl. später; `depends_on` wartet nicht auf Bereitschaft) – nur Name/Port brechen ab;
   der Server-Check wird als Warnung geloggt, der Supervisor wartet.
7. **Doku:** KNOWN_ISSUES #11–#13 als behoben (bzw. #11 als „vorab erkannt") markieren; `docs/CONNECTOR.md` „Starten" und API-Tabelle; HANDOVER §4 B-Beispiel auf `--port 18799` prüfen.

## Akzeptanzkriterien
- [ ] AC1 `python3 -m unittest scripts/test_connector_preflight.py` grün; `connector/mod`-Build grün.
- [ ] AC2 `launch_fabric.py --username HeadlessBot --whitelist docker/mc-data/whitelist.json …` (Whitelist enthält `headlessbot`) endet in < 5 s mit Exit 2 und
      `{"event":"preflight_failed","check":"name",…,"hint":"use --username headlessbot"}`; kein Java-Prozess wurde gestartet (`pgrep -f KnotClient` leer).
- [ ] AC3 Port belegt (`python3 -m http.server 18799 --bind 127.0.0.1 &`): `launch_fabric.py --port 18799` → Exit 2, `check:"port"`; mit `--port auto` → startet auf 18800, stdout `{"event":"launched",…,"api":"http://127.0.0.1:18800"}`, `curl :18800/state` antwortet.
- [ ] AC4 Mod-Schutz: Client mit `--skip-preflight` auf belegtem Port gestartet → Prozess endet mit Exit-Code 78, Log enthält `FATAL: API port 18799 in use`.
- [ ] AC5 Server mit anderer Version (z. B. Test-Stub, der im Status-Ping Protokoll 776 meldet) → `check:"server"`, Detail nennt `protocol 776 != 777`.
- [ ] AC6 Normaler Docker-Start: `/connection.phase` wechselt `WAIT_LOAD → CONNECTING → IN_GAME`; der erste Verbindungsversuch erfolgt ≤ 2 s nach `isGameLoadFinished` (Client-Log-Zeitstempel), nicht mehr fest nach 8 s.
- [ ] AC7 `curl :18799/disconnect` → RCON `list` ohne den Bot, und nach 60 s ist er immer noch weg (kein Auto-Reconnect); `curl ":18799/connect?server=mc:25565"` → Bot nach ≤ 15 s wieder in `list`.

## Testplan
- **Unit:**
  - `scripts/test_connector_preflight.py` (neu): `check_name` (exakt, nur Groß-/Kleinschreibung anders, fehlt, ungültige Zeichen/Länge); `check_port` gegen einen selbst
    gebundenen Socket; `ping_server` gegen einen kleinen Python-Fake-Server im Test (antwortet auf Handshake/Status mit fester JSON, Protokoll 777 bzw. 776), inkl. VarInt-Kodierung.
  - `connector/mod/src/test/java/gg/kai/connector/ConnectionSupervisorTest.java`: Zustandsübergänge mit einer injizierten Fassade (`isLoaded()`, `hasPlayer()`, `connect(String)`) statt echtem `Minecraft`; Timeout-Zählung in Ticks; `requestDisconnect` verhindert Reconnect.
- **Live:** `scripts/connector_start_test.py` (neu): AC2–AC4 lokal ohne Server (nur Preflight/Port), AC6–AC7 mit Docker-Stack; Lauf `connector-start` in `state/runs.jsonl`.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| **A (empfohlen):** Preflight in Python + tick-gesteuerter Supervisor im Mod | Fehler vor dem teuren Kaltstart; Supervisor ist Basis für CON-6 und den Manager (P1-3) | Zwei Stellen (Python/Java) | Standard |
| B: Mixin, das `--quickPlayMultiplayer` wieder nutzbar macht | Standardweg wie im Launcher | Fehlerursache für das Verwerfen unbekannt (?); löst Port/Name nicht; kein Wechsel zur Laufzeit | Nicht wählen |
| C: Nur Doku (exakter Name, `--port 18799`) | Kein Code | Fehler bleiben teuer und still; Manager/Web können nicht reagieren | Nicht wählen |

**Was wäre, wenn …**
- … die Whitelist des Zielservers unbekannt ist (fremder Server) → `check_name` prüft nur das Format; der Whitelist-Kick wird dann von CON-6 als PERMANENT mit Hinweis gemeldet.
- … der Server den Status-Ping abschaltet (`enable-status=false`) oder hinter einem Proxy (Velocity/Bungee) eine andere Version meldet → `check_server` liefert Warnung `status unavailable`/`proxy version`, kein Abbruch; Schalter `--require-protocol` macht es streng.
- … der Port zwischen Preflight und JVM-Start belegt wird (Race) → Mod-Schutz aus Schritt 3 (Exit 78) fängt es; Manager startet mit `--port auto` neu.
- … `isGameLoadFinished()` nie `true` wird (Ressourcenfehler unter Xvfb) → `WAIT_LOAD` hat ein Limit von 180 s, dann Log `FATAL: game did not finish loading` und Exit 79, damit Docker/Manager neu starten.
- … der Betreiber auf einem Online-Mode-Server einen Offline-Namen nutzt → Preflight kann online-mode nicht erkennen (Status-Ping verrät es nicht (?)); Kick „Failed to verify username" → CON-6 Klasse AUTH, Hinweis auf CON-1.

## Risiken und offene Fragen
- (?) Ob `ConnectScreen.startConnecting` mit `new TitleScreen()` statt `null` als Eltern-Screen nach einem Disconnect sauber zurückfällt (heute `null`).
- (?) Exakte Signatur-Semantik von `Minecraft.disconnect(Screen, boolean)` in 26.3 (zweiter Parameter) live prüfen.
- Exit-Codes 75/78/79 im Manager (OPS-Epic, TODO P1-3) auswerten; Liste in `docs/CONNECTOR.md` festhalten.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
Zusätzlich: KNOWN_ISSUES #11, #12, #13 aktualisiert; `launch_fabric.py --help` beschreibt Preflight und Exit-Codes.
