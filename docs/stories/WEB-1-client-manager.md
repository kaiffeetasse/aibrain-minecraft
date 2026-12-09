# WEB-1 · Client-Manager: mehrere Connector-Clients starten, stoppen, überwachen

| Feld | Wert |
|---|---|
| **Epic** | WEB – Web-Konsole und Steuerung |
| **Priorität** | P1 |
| **Horizont** | H1 (Grundlage für H2 „Web live") |
| **Aufwand** | L (3–5 Tage, inkl. Architekturentscheidung und Docker-Umbau) |
| **Abhängig von** | CON-7 (`launch_fabric.py --game-dir`, Bot-Verzeichnisse `connector/bots/<name>/`); optional CON-6/CON-8 (`GET /connection` mit Kick-Grund und `GAVE_UP`), OPS-Epic „zweiter Testserver in Compose" (Story fehlt noch) |
| **Quelle** | TODO P1-3, BACKLOG #9 („Server-IP eingeben, Bot joint" – Architekturentscheidung), KNOWN_ISSUES #6, #11, #12, #14, TODO „Offene Entscheidungen" 2 und 4 |
| **Status** | **fertig 2026-12-09** (AC1–AC9 live auf `testserver-survival` :25566 + `testserver-via` :25567 belegt; Manager läuft als eigener Prozess `scripts/client_manager.py --port 18790 --port-range 18800-18809`, noch **nicht** im Docker-Compose-Pool — AC3/AC8 deshalb ohne `docker exec`, s. Belege) |

## User Story
Als Betreiber der Web-Konsole möchte ich über eine kleine HTTP-API mehrere headless
Connector-Clients auf verschiedenen Servern starten, überwachen und sauber beenden, damit
die Web-Konsole (WEB-2) einen Bot auf Knopfdruck auf einen Server schicken kann, ohne dass
jemand per Hand `launch_fabric.py` startet.

## Ausgangslage (Ist-Zustand)
- Ein Client wird heute per Hand gestartet: `scripts/launch_fabric.py --server … --port 18799 --username …`
  oder als **ein** fester Compose-Dienst `connector` (`docker-compose.yml`, Port `127.0.0.1:18799`,
  Entrypoint `connector/docker/entrypoint.sh`). Es gibt keinen Prozess, der mehrere Clients verwaltet.
- `launch_fabric.py` setzt `--gameDir <root>/client` fest. Zwei parallele Clients teilen sich also
  `options.txt`, `logs/`, `mods/` und `saves/`. Ein Parameter `--game-dir` fehlt (**neu anzulegen**).
- Die Connector-API (`connector/mod/src/main/java/gg/kai/connector/ConnectorClient.java`,
  `startServer()`) hat **keine Authentifizierung** und keinen Endpunkt für Kick- oder Disconnect-Gründe.
  `/state` liefert `inGame`, `pos`, `health`, `food`, `dimension`, `onGround`, `path`, `detail`.
  `maybeAutoConnect()` versucht bis zu 3600-mal, neu zu verbinden, also auch nach einem Whitelist-Kick
  weiter. Das kostet RAM und füllt das Server-Log.
- Ressourcen: ~1,8 GB RSS pro Client (KNOWN_ISSUES #6), Port 8799 ist auf der Linux-Maschine belegt
  (#12), die Whitelist unterscheidet Groß- und Kleinschreibung (#11). Der Asset-Ordner wird bereits
  über `--assetsDir <root>/assets` geteilt (#14 ist für Assets gelöst, für `gameDir` nicht).
- Auf macOS läuft der Client nur im linux/amd64-Container (LWJGL-Natives, HANDOVER §4 B2). Ein Manager
  auf dem Mac-Host kann den Client deshalb nicht direkt als Prozess starten.
- BACKLOG #9 ist veraltet. Er schlägt MCProtocolLib vor, gebaut wurde aber der echte Client (CONNECTOR.md,
  Ansätze 3–5 dort verworfen). Offen bleibt die Frage, **wo das Gehirn läuft**, wenn der Zielserver keinen
  Mod hat: `AgentController` ist ein statischer Singleton im Server-Mod. `submit()` verlangt
  `BotManager.isSpawned()`, auch mit `body.mode=remote` (KNOWN_ISSUES #22).

## Ziel (Soll-Zustand)
- Ein Dienst `connector-pool` (Docker, linux/amd64) enthält einen Python-Manager, der Clients als
  Unterprozesse startet. Jeder Client hat ein eigenes `gameDir`, einen eigenen API-Port aus einem
  Pool und eine eigene Logdatei.
- Die Manager-API ist der einzige veröffentlichte Port (`127.0.0.1:18790`) und verlangt ein Token.
  Die Client-Ports bleiben im Container auf `127.0.0.1` und sind nur über den Proxy des Managers
  erreichbar.
- Der Manager erkennt den Zustand jedes Clients (starting → connecting → online → disconnected/failed →
  stopped). Bei eindeutigen Fehlern (Whitelist, Online-Mode, unerreichbar) beendet er den Client und
  nennt einen maschinenlesbaren `errorCode`.
- Die Architekturentscheidung zu BACKLOG #9 ist getroffen und begründet (siehe „Alternativen").

## Umsetzung

### Architekturentscheidung (BACKLOG #9), Empfehlung
1. **Körper:** echter 26.3-Client im Pool-Container, ein JVM-Prozess pro Bot, verwaltet von
   `scripts/client_manager.py` (Entscheidung D1, Option A).
2. **Gehirn:** kurzfristig ein **Brain-Host**, also unser eigener Fabric-Server mit dem AIBrain-Mod
   (lokal der Dienst `mc`). Er steuert den Client über `RemoteBody` und den Manager-Proxy
   (Entscheidung D2, Option A). Langfristig wird der Agent-Loop aus `AgentController` in ein
   eigenständiges Modul ausgelagert (AI-Epic, Story fehlt noch; Voraussetzung CON-4). Die Story legt nur die Schnittstelle fest, die WEB-2
   nutzt. Die Mod-Änderungen für den Brain-Host (`aibrain body …`, `body.token`) gehören zu WEB-2.

### Schritt 1 – `scripts/launch_fabric.py` erweitern (kommt aus CON-7)
CON-7 legt `--game-dir` und die Bot-Verzeichnisse `connector/bots/<name>/` an (`scripts/connector_setup.py --bot <name>`). Ist CON-7 umgesetzt, nutzt der Manager genau das und legt pro Client `--bot <client-id>` an. Sonst baut WEB-1 den folgenden Minimalumfang mit **derselben** Argument- und Verzeichnisbenennung, damit CON-7 ihn ohne Bruch übernimmt:
- Neue Argumente: `--game-dir PATH` (Default `<root>/client`, also das heutige Verhalten) und
  `--display :NN` (Default: `DISPLAY` aus der Umgebung, sonst `:99`).
- `--gameDir` bekommt `args.game_dir`. Die Fabric-Version-JSON wird weiter aus
  `<root>/client/versions/…` gelesen. Libraries, Versions und Assets bleiben geteilt.
- Wenn `--game-dir` vom Standard abweicht und `<game-dir>/mods` fehlt, wird ein Symlink
  `<game-dir>/mods → <root>/client/mods` angelegt. `options.txt` wird aus `<root>/client/options.txt`
  kopiert, falls es fehlt. (?) Prüfen, ob Fabric Loader 0.20.1 Symlink-Mods lädt. Sonst kopieren.
- `--port` behält den Default `8799` für Rückwärtskompatibilität. Der Manager übergibt den Port immer.

### Schritt 2 – `scripts/client_manager.py` anlegen (neu)
Nur Python-Standardbibliothek (`http.server.ThreadingHTTPServer`, `subprocess`, `threading`, `json`,
`socket`, `ipaddress`, `urllib.request`), Python ≥ 3.10.

Konfiguration über Umgebungsvariablen und gleichnamige CLI-Flags:

| Variable | Default | Bedeutung |
|---|---|---|
| `MANAGER_BIND` | `127.0.0.1` (im Container `0.0.0.0`) | Bind-Adresse der Manager-API |
| `MANAGER_PORT` | `18790` | Port der Manager-API |
| `MANAGER_TOKEN` | – (**Pflicht**; ohne Token startet der Manager nicht, Exit 2) | Bearer-Token |
| `MANAGER_MAX_CLIENTS` | `2` | Obergrenze paralleler Clients |
| `MANAGER_PORT_RANGE` | `18800-18809` | Pool für Client-API-Ports |
| `MANAGER_ROOT` | `/connector` | Connector-Root (Client, Libraries, Assets) |
| `MANAGER_INSTANCES` | `<root>/bots` (Layout aus CON-7) | Pro Client ein Ordner `<id>/` (gameDir, `client.log`, `meta.json`) |
| `MANAGER_MEMORY` | `2G` | `-Xmx` je Client |
| `MANAGER_JOIN_TIMEOUT` | `120` | Sekunden bis `failed/join_timeout` |
| `MANAGER_ALLOW_PRIVATE` | `0` | `1` erlaubt private Ziele wie `mc:25565` (nur Dev) |
| `MANAGER_LAUNCHER` | `python3 /app/scripts/launch_fabric.py` | Startkommando, in Tests durch einen Fake ersetzbar |

Klassen und Funktionen (Vorschlag):
```python
@dataclass
class Client:
    id: str                 # "c-" + 8 Hex-Zeichen, secrets.token_hex(4)
    server: str             # "host" oder "host:port", unverändert an -Dconnector.server
    username: str           # ^[A-Za-z0-9_]{3,16}$
    port: int
    memory: str
    label: str | None
    pid: int | None
    status: str             # starting|connecting|online|disconnected|failed|stopping|stopped
    error: str | None       # Klartext für Menschen
    error_code: str | None  # whitelist|online_mode|unreachable|version_mismatch|port_in_use|join_timeout|crashed|kicked
    created_at: str; online_at: str | None; stopped_at: str | None; last_seen: str | None
    last_state: dict | None # letzte Antwort von /state
    kicks: int = 0

class PortPool:  allocate() -> int | None; release(port)   # prüft zusätzlich per socket.bind, ob frei
class Manager:   create(req) -> Client; stop(id); get(id); list(); tail(id, n); proxy(id, path, query)
def health_loop(manager): ...   # alle 2 s GET http://127.0.0.1:<port>/state, Timeout 1 s
def classify_log(line) -> str | None   # Logzeile -> error_code
```

Statusübergänge:
- Prozess gestartet → `starting`. `/state` antwortet mit `inGame:false` → `connecting`.
  `inGame:true` → `online` (setzt `online_at`).
- War `online`, jetzt `inGame:false` länger als 10 s → `disconnected` (der Client verbindet selbst
  neu). Wieder `inGame:true` → `online`.
- `classify_log` erkennt einen harten Fehler → `failed`, Prozess wird gestoppt. Gilt sofort für
  `whitelist`, `online_mode`, `version_mismatch` und `port_in_use`. Bei `kicked` erst nach drei
  Kicks in Folge.
- Kein `online` nach `MANAGER_JOIN_TIMEOUT` → `failed/join_timeout`. Prozess endet unerwartet →
  `failed/crashed`.
- `DELETE` → `stopping` → SIGTERM, nach 15 s SIGKILL → `stopped`. Der Port geht zurück in den Pool.

Log-Muster für `classify_log` (Teilstrings, ohne Groß-/Kleinschreibung):

| Muster | Code | Beleg |
|---|---|---|
| `You are not white-listed` | `whitelist` | HANDOVER §3 (gemessen) |
| `Failed to verify username`, `Invalid session` | `online_mode` | KNOWN_ISSUES #3 (?) genauer Text unter 26.3 prüfen |
| `Connection refused`, `UnknownHostException`, `Connection timed out` | `unreachable` | (?) |
| `Outdated server`, `Outdated client`, `Incompatible client` | `version_mismatch` | KNOWN_ISSUES #19 (?) |
| `BindException` | `port_in_use` | KNOWN_ISSUES #12 |
| `[connector] auto-connect failed` | – (nur zählen) | `ConnectorClient.maybeAutoConnect` |

Vorrang hat die strukturierte Quelle: Bietet der Client `GET /connection` (CON-8, Felder aus CON-6:
`phase`, `lastDisconnect.reason`, `lastDisconnect.kind` = `transient|permanent|auth|duplicate`), liest der
Health-Loop diese Werte. `phase == "GAVE_UP"` → `failed`; `kind` wird auf `errorCode` abgebildet
(`auth` → `online_mode`, `duplicate` → `kicked`, Whitelist-Hinweis → `whitelist`). Das Log-Muster oben ist
nur der Fallback für Clients ohne CON-6/CON-8. (?) Ob der Kick-Grund unter 26.3 überhaupt im Client-Log
steht, ist ungeprüft; ohne CON-6 liefert der Manager im Zweifel `join_timeout`.

Prozessstart (pro Client):
```
python3 launch_fabric.py --root <MANAGER_ROOT> --server <server> --username <username>
  --port <port> --memory <memory> --bind 127.0.0.1 --game-dir <instances>/<id> --display :99
stdout+stderr -> <instances>/<id>/client.log (Rotation bei 5 MB, 1 Vorgänger behalten)
```
`meta.json` (im Ordner `<instances>/<id>/`) enthält das serialisierte `Client`, dazu `registry.json` mit allen IDs und PIDs. Startet
der Manager neu, prüft er jede PID: Läuft sie noch und enthält `/proc/<pid>/cmdline` `KnotClient`
und den Port, übernimmt er den Client. Sonst setzt er ihn auf `stopped` und gibt den Port frei.

Vor dem Start prüft der Manager:
- `username` passt auf `^[A-Za-z0-9_]{3,16}$`, sonst 400 `invalid_username`.
- `server` passt auf `^[A-Za-z0-9.-]{1,253}(:\d{1,5})?$`, sonst 400 `invalid_server`.
- Bei `MANAGER_ALLOW_PRIVATE=0` werden der Name per `socket.getaddrinfo` und, ohne Port, auch
  `_minecraft._tcp.<host>` aufgelöst. (?) SRV-Auflösung ohne Fremdbibliothek ist aufwendig; notfalls
  nur A/AAAA prüfen und SRV in WEB-2 prüfen. Jede Adresse aus loopback, private, link-local,
  shared (100.64/10), unspecified oder ULA → 403 `target_not_allowed`.
- Gleiches `server` und `username` laufen schon → 409 `duplicate_session`. Der Server würde sonst
  den älteren Client mit „logged in from another location" kicken.
- `len(aktiv) >= MANAGER_MAX_CLIENTS` → 409 `pool_full`. `MemAvailable` aus `/proc/meminfo`
  < Speicher + 512 MB → 409 `insufficient_memory`.

### Schritt 3 – Manager-API
Alle Antworten haben `content-type: application/json`. Jeder Endpunkt außer `GET /health` verlangt
`Authorization: Bearer <MANAGER_TOKEN>`; der Vergleich läuft mit `hmac.compare_digest`. Ohne oder
mit falschem Token kommt 401 `{"error":"unauthorized"}`.

| Methode und Pfad | Request | Antwort |
|---|---|---|
| `GET /health` | – | `200 {"ok":true,"version":"0.1.0"}`, mit Token zusätzlich `"clients":1,"max":2,"ports":{"from":18800,"to":18809,"free":9}` |
| `GET /clients` | – | `200 {"clients":[Client…]}` |
| `POST /clients` | `CreateClient` | `201 Client` · `400 {"error":"invalid_server"\|"invalid_username"}` · `403 {"error":"target_not_allowed"}` · `409 {"error":"pool_full"\|"duplicate_session"\|"insufficient_memory"}` |
| `GET /clients/{id}` | – | `200 Client` · `404 {"error":"not_found"}` |
| `DELETE /clients/{id}` | – | `202 {"id":"c-…","status":"stopping"}` |
| `GET /clients/{id}/logs?tail=200` | `tail` 1–2000 | `200 {"id":"c-…","lines":["…"],"truncated":false}` |
| `GET /clients/{id}/api/{endpoint}?…` | Query wird durchgereicht | Antwort des Clients unverändert; `409 {"error":"not_online"}`, wenn der Prozess nicht läuft; `404`, wenn `endpoint` nicht in `state, block, debug, goto, move, mine, place, chat, stop` liegt |

`CreateClient`:
```json
{
  "type": "object",
  "required": ["server", "username"],
  "properties": {
    "server":   {"type": "string", "pattern": "^[A-Za-z0-9.-]{1,253}(:[0-9]{1,5})?$"},
    "username": {"type": "string", "pattern": "^[A-Za-z0-9_]{3,16}$"},
    "memory":   {"type": "string", "pattern": "^[1-4]G$", "default": "2G"},
    "label":    {"type": "string", "maxLength": 80}
  },
  "additionalProperties": false
}
```

`Client` (Antwort):
```json
{
  "id": "c-3f9a1b2c", "server": "mc:25565", "username": "headlessbot", "port": 18800,
  "pid": 4711, "status": "online", "error": null, "errorCode": null,
  "createdAt": "2026-12-07T10:00:00Z", "onlineAt": "2026-12-07T10:00:41Z", "stoppedAt": null,
  "lastSeen": "2026-12-07T10:05:12Z", "kicks": 0, "label": null,
  "lastState": {"inGame": true, "name": "headlessbot", "pos": [100.77, 145.0, -28.5], "health": 20.0,
                "food": 20, "dimension": "minecraft:overworld", "onGround": true, "path": 0, "detail": "arrived"}
}
```

### Schritt 4 – Docker (ändern)
- `connector/docker/entrypoint.sh`: Hinter Xvfb und `connector_setup.py` eine neue Weiche
  `CONNECTOR_MODE` (`single` als Default wie heute, oder `pool`). Bei `pool`:
  `exec python3 /app/scripts/client_manager.py --bind 0.0.0.0`.
- `docker-compose.yml`: neuer Dienst `connector-pool` mit `profiles: ["pool"]`. Er nutzt dasselbe
  Image, `CONNECTOR_MODE=pool`, `MANAGER_TOKEN=${MANAGER_TOKEN:?…}` und
  `MANAGER_ALLOW_PRIVATE=${MANAGER_ALLOW_PRIVATE:-1}` (Dev). Port nur `127.0.0.1:18790:18790`;
  `mem_limit` = `MANAGER_MAX_CLIENTS × 2.2G` (?). Volumes wie bei `connector`. Der bestehende Dienst
  `connector` bleibt für P0-3 und das Labor unverändert.
- `.env.example`: `MANAGER_TOKEN=` und `MANAGER_MAX_CLIENTS=2` ergänzen, ohne echten Wert.
- `docs/CONNECTOR.md` und `docs/HANDOVER.md` §4 bekommen einen Absatz „Pool-Betrieb". Das geschieht
  in der Umsetzung, nicht in dieser Story-Datei.

### Schritt 5 – zweiter Testserver (OPS, Voraussetzung für AC1)
Ein Compose-Dienst `mc2` (Profil `pool-test`, Port `127.0.0.1:25567`, eigenes Datenverzeichnis
`docker/mc2-data`, sonst wie `mc`). Alternativ der vorhandene `testserver-via` auf 25567 der
Linux-Maschine (HANDOVER §5).

## Akzeptanzkriterien
- [x] AC1 Zwei Clients parallel: `POST /clients {"server":"mc:25565","username":"headlessbot"}` und
  `{"server":"mc2:25565","username":"poolbot2"}` erreichen beide `status:"online"` in ≤ 120 s.
  `python3 scripts/rcon.py "list"` (mc) zeigt `headlessbot`, RCON auf mc2 zeigt `poolbot2`.
  **2026-12-09 live:** `poolbot` online nach 26,1 s, `poolbot2` parallel, `AIBrain` nach 10,0 s;
  `rcon.py --port 25576 list` → „There are 2 of a max of 20 players online: poolbot2, AIBrain".
- [x] AC2 Steuerbar: `GET /clients/{id}/api/goto?x=…&y=…&z=…` bewegt den Client. Nach ≤ 60 s liegt
  `data get entity headlessbot Pos` (RCON) höchstens 1,5 Blöcke vom Ziel entfernt.
  **2026-12-09 live:** `goto` von `[600.3, 101.0, 600.7]` nach `[603,101,600]`; nach 6 s
  `data get entity poolbot Pos` = `[602.50, 101.0, 601.10]` → **1,21 Blöcke** Abstand.
- [x] AC3 Sauber beendbar: Nach `DELETE /clients/{id}` meldet `GET /clients/{id}` in ≤ 20 s
  `stopped`. `docker exec aibrain-connector-pool pgrep -f "connector.port=18800"` ist leer,
  RCON `list` enthält den Namen nicht mehr, `/health` zeigt `ports.free` wieder um 1 höher.
  **2026-12-09 live (ohne docker exec):** `DELETE` → 202, Status `stopped/pid=null` nach **0,1 s**,
  `ports.free 8 → 9`, `pgrep -f connector.port=18802` leer nach ~5 s (SIGTERM, Client fährt
  seine Welt noch herunter), `rcon list` ohne `AIBrain`.
- [x] AC4 Grenze: Ein dritter `POST /clients` bei `MANAGER_MAX_CLIENTS=2` liefert 409 `pool_full`.
  `pgrep -c KnotClient` bleibt 2.
  **2026-12-09 live:** dritter `POST` → `409 {"error":"pool_full"}`, `KnotClient`-Prozesse blieben 2.
- [x] AC5 Whitelist-Fehler: Ein nicht gelisteter Name liefert in ≤ 60 s `status:"failed"`,
  `errorCode:"whitelist"`, kein laufender Prozess. Das Server-Log zeigt danach keine weiteren
  Join-Versuche dieses Namens.
  **2026-12-09 live:** `wlbot` auf `testserver-via` (Whitelist = nur `poolbot2`) → `starting` →
  `connecting` (11 s) → **`failed/whitelist` nach 21,1 s**, `error` = echter Servertext
  „You are not white-listed on this server!", `pid=null`; Serverlog zeigt **einen** Versuch
  („Disconnecting wlbot … You are not white-listed") und danach nichts. Ohne CON-8-`/connection`
  wäre das erst nach dem 120-s-`join_timeout` aufgefallen (Commit `aed702c`).
- [x] AC6 Auth: `curl -i :18790/clients` ohne Token → 401, mit falschem Token → 401, `GET /health`
  ohne Token → 200 mit genau den Schlüsseln `ok` und `version`.
  **2026-12-09 live:** 401 / 401 / 200 `{"ok":true,"version":"0.1.0"}` (Zusatzschlüssel nur mit Token).
- [x] AC7 Logs: `GET /clients/{id}/logs?tail=200` enthält die Zeile
  `[connector] control API on 127.0.0.1:18800`.
  **2026-12-09 live:** `GET /clients/c-…/logs?tail=200` → 200, Zeile enthalten.
- [x] AC8 Neustart des Managers (`docker compose restart connector-pool`): danach gibt es keine
  verwaisten `KnotClient`-Prozesse, und `GET /clients` zeigt alle früheren Clients als `stopped`.
  Ein Restart beendet den Container und damit alle Kindprozesse.
  **2026-12-09 live (Prozess-Neustart statt `docker compose restart connector-pool`, s. Status):**
  Manager beendet → 0 `KnotClient`, `GET /clients` zeigt **alle** früheren Clients als
  `stopped`/`failed` (u. a. `AIBrain` → `stopped`), `/health` `clients:0`, `ports.free:10`.
- [x] AC9 Privatziel gesperrt: Mit `MANAGER_ALLOW_PRIVATE=0` liefert
  `POST /clients {"server":"127.0.0.1:25575",…}` 403 `target_not_allowed`.
  **2026-12-09 live:** mit `MANAGER_ALLOW_PRIVATE=0` → 403 `target_not_allowed` für
  `127.0.0.1:25575` **und** `100.119.46.32:25565` (Tailnet); danach Manager wieder mit `1`
  gestartet, weil die Labor-Server lokal laufen.

## Testplan
- **Unit:** `scripts/test_client_manager.py` (neu, `unittest`, Aufruf
  `python3 -m unittest scripts/test_client_manager.py`):
  - `PortPool`: Vergabe, Freigabe, belegter Port per `socket.bind` wird übersprungen.
  - `classify_log`: alle Muster der Tabelle, auch die echte Whitelist-Zeile.
  - Validierung: Username, Server-Muster, private Adressen über `ipaddress` (127.0.0.1, 10.0.0.1,
    192.168.1.5, 100.64.0.1, ::1, fd00::1 → gesperrt; 203.0.113.10 → erlaubt).
  - Statusmaschine mit einem Fake-Launcher `scripts/fake_connector.py` (neu, ~40 Zeilen,
    `http.server`). Er beantwortet `/state` erst nach 1 s mit `inGame:false`, dann mit `inGame:true`;
    bei `--fail whitelist` schreibt er die Whitelist-Zeile ins Log und beendet sich. Erwartet:
    `starting → connecting → online` bzw. `failed/whitelist`.
  - Duplicate und Pool-Grenze mit dem Fake-Launcher.
- **Live:** `docker compose --profile pool --profile pool-test up -d mc mc2 connector-pool`, danach
  die AC1–AC9 mit `curl -H "Authorization: Bearer $MANAGER_TOKEN"` und `scripts/rcon.py` prüfen.
  Den Lauf als `{"id":"client-manager",…}` nach `state/runs.jsonl` schreiben, Messwerte RSS je Client
  (`ps -o rss`) notieren.

## Alternativen und Was-wäre-wenn

**Entscheidung D1 – Wo und wie laufen die Clients?**

| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Pool-Container mit Python-Manager, ein Unterprozess pro Client | Läuft auf Mac (Rosetta) und Linux gleich; ein Port nach außen; kein Docker-Socket; nutzt vorhandenes `launch_fabric.py` | Ein Absturz von Xvfb trifft alle Clients; Speichergrenze gilt für den ganzen Container | Jetzt, bis etwa 5 Clients pro Host |
| B Ein Docker-Container pro Client, Manager steuert Docker über `/var/run/docker.sock` | Saubere Isolation, `mem_limit` je Bot, Neustart-Politik von Docker | Docker-Socket heißt Root auf dem Host (Sicherheitsrisiko); mehr Startzeit; Manager braucht Docker-SDK | Ab Hosting-Betrieb (H3) mit eigenem Orchestrator |
| C Next.js startet Prozesse direkt (`child_process`) | Kein weiterer Dienst | Web-Container bräuchte JDK, Xvfb, 700 MB Client; Produktion auf dem VPS hat das nicht; Web und Bot-Last vermischt | Nicht empfohlen |
| D Kubernetes/Nomad-Jobs | Skaliert über Hosts | Für 1–3 Bots weit überdimensioniert | H3/H4, Server-Vermietung |

**Entscheidung D2 – Wo läuft das Gehirn für fremde Server (BACKLOG #9)?**

| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen, kurzfristig) Brain-Host: eigener Fabric-Server mit AIBrain-Mod, `body.mode=remote` zeigt auf den Manager-Proxy | Entspricht VISION „ein Gehirn, zwei Körper"; Code existiert (`RemoteBody`); keine Duplikation | `AgentController` ist Singleton, also eine aktive Aufgabe je Brain-Host; braucht heute einen lokalen Platzhalter-Bot (KNOWN_ISSUES #22); Inventar, Crafting und Kampf wirken noch lokal | MVP für WEB-2 |
| B (empfohlen, langfristig) Agent-Loop als eigenes Modul `brain/` (Gradle-Subprojekt), nur gegen `BodyBackend` programmiert, ein Agent pro Session | Mehrere Sessions parallel, kein Platzhalter-Bot, sauberer Schnitt | Großer Umbau: Tools hängen heute an `AIBrainPlayer`/`ServerPlayer` | AI-Epic (Story fehlt) nach CON-4, bevor mehr als eine Session gleichzeitig nötig ist |
| C Python `scripts/connector_agent.py` pro Session | Läuft heute schon (2/2 PASS) | Zweites Gehirn, widerspricht VISION; Skills, Memory und Guides fehlen | Nur als Testwerkzeug |
| D Agent-Loop im Client-Mod (Java, im selben JVM) | Kein Netzwerk zwischen Gehirn und Körper | Dritte Tool-Implementierung auf Client-APIs; LLM-Key im Client-Prozess | Nicht empfohlen |

**Was wäre, wenn …**
- … der Host nur Speicher für einen Client hat (z. B. der Produktions-VPS) → `MANAGER_MAX_CLIENTS=1`.
  Die `insufficient_memory`-Prüfung verhindert OOM-Kills. Die Web-Konsole zeigt „Pool voll". Ob Clients
  beim Nutzer oder zentral laufen, ist eine offene Entscheidung (TODO, Offene Entscheidung 2).
- … Xvfb im Pool-Container abstürzt → Alle Clients verlieren das Display und enden mit `crashed`.
  Der Manager prüft alle 5 s den Socket `/tmp/.X11-unix/X99`, startet Xvfb neu und markiert die
  betroffenen Clients als `failed/crashed`, ohne automatischen Neustart. Falls das öfter passiert:
  ein Display pro Client (`--display :100+n`, eigener Xvfb je Client).
- … der Zielserver den Client kickt, weil der Name schon online ist (Mensch und Bot mit gleichem
  Namen) → `duplicate_session` greift nur innerhalb des Pools. Gegen fremde gleichnamige Spieler hilft
  nur ein eindeutiger Name. Der Fall erscheint als `kicked`; nach drei Kicks stoppt der Manager.
- … ein Angreifer mit gültigem Manager-Token Clients auf beliebige Ziele schickt (SSRF, Scan des
  internen Netzes) → Die Prüfung auf private Ziele ist im Manager Pflicht und in WEB-2 zusätzlich
  vorhanden. Ausgehend sollte nur TCP zu öffentlichen Adressen erlaubt sein (OPS: Firewall). DNS-Rebinding
  bleibt ein Restrisiko, weil der Client den Namen selbst auflöst; siehe Risiken.
- … Mojang den Start-Classpath in einer späteren Version ändert → betrifft `launch_fabric.py`, nicht
  den Manager. Der Manager erkennt es als `crashed` mit Log-Auszug.

## Risiken und offene Fragen
- (?) Ob mehrere SDL3/EGL-Clients stabil an einem Xvfb-Display laufen, ist ungemessen. Zuerst mit zwei
  Clients testen; sonst Display pro Client.
- (?) Ob Fabric-Mods per Symlink im `mods`-Ordner geladen werden, ist ungeprüft (Alternative: kopieren).
- DNS-Rebinding: Prüfung und Verbindung lösen getrennt auf. Eine Übergabe der IP statt des Namens würde
  Proxies mit Forced Hosts (BungeeCord/Velocity) brechen. Abhilfe ist eine Egress-Firewall (OPS).
- Die Connector-API bleibt ohne Auth. Das ist nur vertretbar, solange sie an `127.0.0.1` im Container
  gebunden ist. Ein optionales Token (`-Dconnector.token`) fehlt bisher in allen CON-Stories (?) und
  sollte dort ergänzt werden.
- Doppelarbeit vermeiden: CON-7 (geteilte Installation, `--game-dir`) und CON-8 (`/connection`) vor WEB-1
  umsetzen oder ihre Benennungen exakt übernehmen.
- **Entscheidung für den Projektinhaber:** D2-B (eigenständiges Gehirn) früh einplanen? Ohne B ist nur
  eine Web-Session gleichzeitig möglich.
- BACKLOG #9 muss nach der Umsetzung auf den neuen Stand gebracht werden (MCProtocolLib-Text ist überholt).

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
Zusätzlich: `python3 -m unittest scripts/test_client_manager.py` grün; RSS pro Client in LEARNINGS notiert; KNOWN_ISSUES #6/#14 aktualisiert.
