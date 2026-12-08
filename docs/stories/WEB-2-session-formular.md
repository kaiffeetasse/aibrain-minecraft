# WEB-2 · Web: Session-Formular „Server-IP eingeben → Bot joint → Aufgabe"

| Feld | Wert |
|---|---|
| **Epic** | WEB – Web-Konsole und Steuerung |
| **Priorität** | P1 |
| **Horizont** | H1 |
| **Aufwand** | L (3–5 Tage) |
| **Abhängig von** | WEB-1 (Manager + Entscheidung D2), WEB-5 (Auth, Rate-Limit, Audit; Pflicht vor Produktivbetrieb). Fachlich: CON-1 (Microsoft-Login) für Online-Mode-Server; CON-4 (RemoteBody-Parität, KNOWN_ISSUES #22) für Inventar, Crafting und Kampf im Fremdserver-Modus |
| **Quelle** | TODO P1-4, BACKLOG #9, VISION §3 (Webinterface), TODO „Offene Entscheidungen" 3 (Zustimmung des Serverbetreibers) |
| **Status** | in Arbeit — **M1-Prototyp 2026-12-08**: `/connect` (Host, RCON-Port, Passwort, Bot-Name), `/api/session` (connect/spawn/task/skill/remove, RCON-Passwort nur im Speicher, 2 h TTL), Skill-Button „Holzfäller: 10 Holz" ohne LLM. Live belegt: connect → spawn → `gather_wood` `[40/49 logs]`, RCON-Antworten sequenziert (Interleaving-Fix). **2026-12-08 17:20 Token-Pflicht + SSRF-Gate**: jedes `/api/*` verlangt `AIBRAIN_WEB_TOKEN` (fail closed: ohne Token 503, falsch 401, 20 Fehlversuche/min 429, timing-safe Vergleich), Session-Formular blockt private/Loopback-Ziele mit 403 `target_not_allowed` (außer `AIBRAIN_ALLOW_PRIVATE_TARGETS=1`), `/api/health` für Compose-Healthcheck (dynamisch, nicht vorgerendert), 17 Vitest-Fälle; offen: Prozessmanager für Connector-Sessions (WEB-1), echtes Deploy, Audit-Datei (WEB-5).

## User Story
Als Spieler mit einem eigenen oder befreundeten Server möchte ich in der Web-Konsole Server-Adresse
und Botnamen eingeben, den Bot joinen sehen und ihm danach eine Aufgabe geben, damit ich ohne
Kommandozeile und ohne Mod-Installation mit dem Companion spielen kann.

## Ausgangslage (Ist-Zustand)
- Die Web-Konsole (`web/src/app/dashboard/page.tsx`) kennt nur einen Server: den aus
  `AIBRAIN_RCON_HOST/PORT/PASSWORD` (`web/src/lib/rcon.ts`). Sie schickt RCON-Befehle über
  `POST /api/command` (`web/src/app/api/command/route.ts`), gefiltert durch `isAllowedCommand`
  (`web/src/lib/agent.ts`), und fragt alle 3 s `GET /api/status` ab.
- Es gibt weder ein Session-Formular noch einen Zugang zum Client-Manager (WEB-1) noch
  `web/src/lib/manager.ts`.
- Der Server-Mod hat keinen RCON-Befehl, der den Körper umschaltet. `body.mode` und `body.url` stehen
  nur in `config/aibrain.json` und werden in `AIBrainConfig.body()` beim nächsten Tool-Aufruf gelesen.
  `RemoteBody.get()` sendet keinen Auth-Header.
- `AgentController.submit()` verlangt einen lokalen Bot (`BotManager.isSpawned()`), auch im
  Remote-Modus. Inventar, Crafting und Kampf wirken weiter auf den lokalen Bot (KNOWN_ISSUES #22).
- Der Connector kann nur auf `online-mode=false`-Servern joinen (`--accessToken 0`, KNOWN_ISSUES #3).

## Ziel (Soll-Zustand)
- Neue Seite `/sessions`: Formular (Server, Name, Zustimmung, optional erste Aufgabe). Nach „Starten"
  zeigt eine Statusleiste `startet → verbindet → online` ohne Reload, danach Position, Leben und Hunger.
- Ist die Session online, nimmt ein Aufgabenfeld Text an. Die Aufgabe läuft über den Brain-Host
  (Entscheidung WEB-1 D2-A) auf dem Connector-Client. Ergebnis und Fehler stehen in der Session.
- Fehler erscheinen auf Deutsch und mit Handlungshinweis: Whitelist, Online-Mode, unerreichbar,
  Pool voll, Gehirn belegt.
- „Beenden" stoppt den Client. Der Name verschwindet aus der Spielerliste.

## Umsetzung

### Mod (Brain-Host) – minimale Ergänzungen
1. `src/main/java/gg/kai/aibrain/config/AIBrainConfig.java` (ändern): neue Methode
   `public static synchronized void setBody(String mode, String url)` schreibt `body.mode` und
   `body.url`, ruft `save()` auf und setzt `body = null`, damit `body()` neu baut. Neuer Lesezugriff
   `bodyToken()`: zuerst Umgebungsvariable `AIBRAIN_BODY_TOKEN`, sonst leer. Das Token gehört
   **nicht** in die JSON-Datei.
2. `src/main/java/gg/kai/aibrain/body/RemoteBody.java` (ändern): Konstruktor
   `RemoteBody(String baseUrl, HttpClient http, String token)`. `get()` setzt
   `Authorization: Bearer <token>`, wenn das Token nicht leer ist. `AIBrainConfig.body()` übergibt
   `bodyToken()`. `src/test/java/gg/kai/aibrain/body/RemoteBodyTest.java` anpassen.
3. `src/main/java/gg/kai/aibrain/command/BotCommands.java` (ändern), neue Unterbefehle:
   - `aibrain body` gibt `BODY <mode> <url>` aus.
   - `aibrain body local` stellt auf den lokalen Körper zurück.
   - `aibrain body remote <url>` (`StringArgumentType.greedyString`) ist nur erlaubt, wenn `url` mit
     `http://` oder `https://` beginnt. Ist der Agent beschäftigt, kommt `sendFailure("agent busy")`.
4. Platzhalter-Bot: Bis KNOWN_ISSUES #22 gelöst ist, startet die Web-Konsole vor der ersten Aufgabe
   `aibrain spawn Brain` auf dem Brain-Host, falls `aibrain status` „Kein AIBrain aktiv." meldet.
   Die UI zeigt den Hinweis: „Im Fremdserver-Modus funktionieren Laufen, Abbauen und Setzen.
   Inventar, Crafting und Kampf folgen (CON-4)."

### Web
5. `web/src/lib/manager.ts` (neu): `managerFetch(path, init)` mit `AIBRAIN_MANAGER_URL`
   (Default `http://127.0.0.1:18790`) und `AIBRAIN_MANAGER_TOKEN`, Timeout 5 s über `AbortSignal.timeout`.
   Typen `ManagerClient` (Schema aus WEB-1) und `ManagerError`. Fehlt die Konfiguration, kommt 503
   `manager_not_configured`.
6. `web/src/lib/targets.ts` (neu): `validateTarget(server: string): Promise<{host, port?}>`.
   - Muster wie in WEB-1. `host:port` mit Port 1–65535; ohne Port bleibt der Port leer (SRV-Auflösung
     macht der Client).
   - `dns.promises.lookup(host, {all:true})` und, ohne Port,
     `dns.promises.resolveSrv("_minecraft._tcp."+host)` (Fehler `ENOTFOUND`/`ENODATA` ignorieren).
     Jede Zieladresse aus privaten, Loopback-, Link-Local-, CGNAT- oder ULA-Bereichen → Fehler
     `target_not_allowed`, außer `AIBRAIN_ALLOW_PRIVATE_TARGETS=1` (Dev, damit `mc:25565` geht).
7. `web/src/lib/sessions.ts` (neu): kleine Ablage `AIBRAIN_DATA_DIR/sessions.json` (Default
   `./data`; in `web/compose.yaml` als Volume `./data:/app/data`) mit
   `{id, server, username, consentAt, createdBy, tasks:[{at, text, result}]}`. Die Wahrheit über den
   Client-Zustand liefert der Manager. Hier stehen nur Zustimmung und Aufgaben (für Audit und Verlauf).
8. Route Handler (neu, alle mit `requireAuth(…, "operator")` aus WEB-5; bis dahin vorläufig die
   bestehende `x-aibrain-token`-Prüfung):
   - `web/src/app/api/sessions/route.ts`: `GET` gibt die Liste zurück (Manager `GET /clients`
     zusammengeführt mit `sessions.json`). `POST` legt eine Session an.
   - `web/src/app/api/sessions/[id]/route.ts`: `GET` liefert die Details, `DELETE` stoppt die Session.
   - `web/src/app/api/sessions/[id]/task/route.ts`: `POST` startet eine Aufgabe.
   - Wie `web/src/app/api/status/route.ts` beginnen GET-Handler mit `await connection()`, damit
     `cacheComponents` sie nicht cacht. (?) In Next 16.5 die Doku unter
     `web/node_modules/next/dist/docs/` zu Route Handlers und dynamischen Params lesen (`web/AGENTS.md`).
     `params` ist dort vermutlich ein Promise.
9. Aufgabenstart (`POST /api/sessions/[id]/task`), serverseitig in dieser Reihenfolge:
   1. Manager `GET /clients/{id}` → `status` muss `online` sein, sonst 409 `session_not_online`.
   2. RCON `aibrain agent` → bei `AGENT busy` kommt 409 `brain_busy` mit der laufenden Aufgabe
      im Text.
   3. RCON `aibrain status`. Lautet die Antwort „Kein AIBrain aktiv.", folgt RCON `aibrain spawn Brain`.
   4. RCON `aibrain body remote <AIBRAIN_BRAIN_BODY_URL>/clients/{id}/api`. `AIBRAIN_BRAIN_BODY_URL`
      ist die Manager-Adresse **aus Sicht des Brain-Hosts** (in Compose `http://connector-pool:18790`).
   5. RCON `aibrain task <text>`. Antwortet RCON mit „konnte die Aufgabe nicht starten", kommt 502
      mit dem Text.
   Die neuen Befehle kommen in `ALLOWED` in `web/src/lib/agent.ts`:
   `/^aibrain body( local| remote https?:\/\/[A-Za-z0-9.:\/_-]{1,200})?$/`.
10. UI `web/src/app/sessions/page.tsx` (neu, `"use client"`) im Stil von `PLAN-FRONTEND.md`
    („Ops Console": Haarlinien, Mono für Koordinaten, Akzent nur für „läuft"):
    - Formular: `server` (Platzhalter `play.example.org:25565`), `username`, Checkbox „Ich betreibe
      diesen Server oder habe die Erlaubnis des Betreibers, hier einen Bot einzusetzen" (Pflicht),
      `task` (optional, max. 2000 Zeichen).
    - Liste der Sessions; je Session eine Statuszeile mit `data-testid="session-status"` (Punkt + Wort,
      kein eingefärbter Fließtext), Position, Leben/Hunger, `errorCode`-Text, Buttons „Aufgabe senden"
      und „Beenden".
    - Aktualisierung alle 2 s per `GET /api/sessions/[id]`, solange die Seite sichtbar ist
      (`document.visibilityState`). Sobald WEB-3 steht, über dessen SSE-Kanal.
    - Navigation: Link „Sessions" in der Kopfzeile von `dashboard/page.tsx`.
11. Fehlertexte (`web/src/lib/session-errors.ts`, neu):

| Code | Text in der UI |
|---|---|
| `whitelist` | „Der Server hat {name} nicht auf der Whitelist. Groß- und Kleinschreibung zählen." |
| `online_mode` | „Der Server verlangt ein Microsoft-Konto. Das unterstützt der Bot noch nicht (Microsoft-Login, CON-1)." |
| `unreachable` | „Der Server ist nicht erreichbar. Adresse und Port prüfen." |
| `version_mismatch` | „Der Server läuft nicht auf Minecraft 26.3." |
| `pool_full` | „Gerade sind alle Bot-Plätze belegt." |
| `brain_busy` | „Der Bot arbeitet noch an: {aufgabe}. Erst beenden oder warten." |
| `target_not_allowed` | „Diese Adresse ist nicht erlaubt (internes Netz)." |
| `join_timeout` | „Der Bot konnte in 2 Minuten nicht beitreten. Server-Log prüfen." |

### Schnittstellen (JSON)
`POST /api/sessions`, Request:
```json
{
  "type": "object",
  "required": ["server", "username", "consent"],
  "properties": {
    "server":   {"type": "string", "pattern": "^[A-Za-z0-9.-]{1,253}(:[0-9]{1,5})?$"},
    "username": {"type": "string", "pattern": "^[A-Za-z0-9_]{3,16}$"},
    "consent":  {"const": true},
    "task":     {"type": "string", "maxLength": 2000}
  },
  "additionalProperties": false
}
```
Antworten: `201 {"id":"c-3f9a1b2c","status":"starting","server":"…","username":"…"}` ·
`400 {"ok":false,"error":"invalid_server"|"invalid_username"|"consent_required"}` ·
`403 {"ok":false,"error":"target_not_allowed"}` · `409 {"ok":false,"error":"pool_full"|"duplicate_session"}` ·
`502 {"ok":false,"error":"manager_unreachable"}`. Eine optionale `task` merkt sich die Web-Konsole und
startet sie automatisch, sobald die Session `online` meldet.

`GET /api/sessions/{id}`:
```json
{
  "id": "c-3f9a1b2c", "server": "mc:25565", "username": "headlessbot",
  "status": "online", "errorCode": null, "error": null,
  "state": {"inGame": true, "pos": [100.8, 145.0, -28.5], "health": 20.0, "food": 20,
            "dimension": "minecraft:overworld", "detail": "arrived"},
  "brain": {"busy": false, "detail": "…", "lastResult": "OK agent: …", "bodyUrl": "http://connector-pool:18790/clients/c-3f9a1b2c/api"},
  "pendingTask": null,
  "tasks": [{"at": "2026-12-07T10:03:00Z", "text": "…", "result": "OK agent: …"}]
}
```
`brain` wird nur gefüllt, wenn `aibrain body` auf genau diese Session zeigt. Sonst ist es `null`.

`POST /api/sessions/{id}/task`: Request `{"task":"string, 1–2000 Zeichen, ohne ; und Zeilenumbruch"}`.
Antworten: `202 {"ok":true,"started":true}` · `409 {"ok":false,"error":"session_not_online"|"brain_busy","detail":"…"}`.

`DELETE /api/sessions/{id}` → `202 {"ok":true,"status":"stopping"}`. Zeigt `aibrain body` auf diese
Session, folgen vorher `aibrain stop` und `aibrain body local`.

## Akzeptanzkriterien
- [ ] AC1 Browser-Check (Browser-Pane, 1500 px): `/sessions` öffnen, `mc:25565` und einen gelisteten
  Namen eintragen, Zustimmung setzen, „Starten" klicken. Ohne Reload wechselt `[data-testid=session-status]`
  in ≤ 120 s auf „online" (zwei DOM-Lesungen belegen den Wechsel). RCON `list` enthält den Namen.
- [ ] AC2 Aufgabe: „Gehe zu {x} {y} {z}" (freie Stelle ≤ 30 Blöcke entfernt) im Session-Feld senden.
  In ≤ 120 s liegt RCON `data get entity <name> Pos` höchstens 2 Blöcke vom Ziel entfernt, und
  `GET /api/sessions/{id}` zeigt `brain.lastResult` mit Präfix `OK`. Bewegt sich nur der Connector-Spieler
  und nicht der Platzhalter `Brain`, ist der Fremdkörper-Pfad belegt (Pos von `Brain` per RCON unverändert).
- [ ] AC3 Validierung: `POST /api/sessions` mit `username:"ab"` → 400 `invalid_username`; ohne `consent`
  → 400 `consent_required`. Der Manager zeigt danach unverändert viele Clients (`GET /clients`).
- [ ] AC4 SSRF: Mit `AIBRAIN_ALLOW_PRIVATE_TARGETS=0` liefert `server:"127.0.0.1:25575"` 403
  `target_not_allowed`, ebenso ein Name, der auf `10.x` auflöst.
- [ ] AC5 Fehleranzeige: Ein nicht gelisteter Name zeigt in ≤ 60 s den Whitelist-Text, ohne Reload.
- [ ] AC6 Gehirn belegt: Eine zweite Aufgabe während der ersten liefert 409 `brain_busy`. Die UI nennt
  die laufende Aufgabe.
- [ ] AC7 Beenden: „Beenden" → Status „beendet" in ≤ 20 s. RCON `list` ohne den Namen, RCON `aibrain body`
  → `BODY local …`.
- [ ] AC8 Layout: kein horizontaler Overflow bei 390 px und 1500 px
  (`document.documentElement.scrollWidth <= innerWidth` per `javascript_tool`), Screenshot als Beleg
  (PLAN-FRONTEND, Abnahmekriterien).

## Testplan
- **Unit:**
  - Web: `vitest` als devDependency (neu). Alternative: `node --test --experimental-strip-types`.
    Tests in `web/src/lib/__tests__/`:
    - `targets.test.ts`: Muster, private und öffentliche Adressen; DNS über ein injiziertes `lookup` gemockt.
    - `sessions.test.ts`: Zusammenführen von Manager und Ablage.
    - `agent.test.ts`: neue `ALLOWED`-Muster (erlaubt `aibrain body remote http://connector-pool:18790/clients/c-1/api`,
      verbietet `aibrain body remote file:///etc/passwd` und `…; op x`).
    - Skript `"test": "vitest run"` in `web/package.json`.
  - Java: `RemoteBodyTest` um den Auth-Header erweitern, mit lokalem `com.sun.net.httpserver.HttpServer`
    als Gegenstelle. `BodyCommandTest` für die URL-Prüfung als statische Methode
    `BotCommands.validBodyUrl(String)` (neu).
- **Live:** `docker compose --profile pool up -d mc connector-pool`, Web lokal mit `pnpm dev --port 3100`
  und Env `AIBRAIN_MANAGER_URL=http://127.0.0.1:18790`, `AIBRAIN_BRAIN_BODY_URL=http://connector-pool:18790`,
  `AIBRAIN_ALLOW_PRIVATE_TARGETS=1`. AC1–AC8 im Browser-Pane und per RCON prüfen. Den Lauf als
  `{"id":"web-session",…}` in `state/runs.jsonl` eintragen.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Aufgabe über Brain-Host per RCON (`aibrain body remote` + `aibrain task`) | Ein Gehirn (VISION); vorhandene Tools, Skills, Memory; Web spricht weiter nur RCON + Manager | Eine Session gleichzeitig; Platzhalter-Bot nötig; Fähigkeiten auf Laufen/Abbauen/Setzen begrenzt, bis CON-4 fertig ist (#22) | MVP, bis das eigenständige Gehirn (WEB-1 D2-B, AI-Story fehlt noch) fertig ist |
| B Web ruft `connector_agent.py` über den Manager auf | Mehrere Sessions sofort | Zweites Gehirn (widerspricht VISION und TODO-Entscheidung 4) | Nur für Demos |
| C Web steuert den Client direkt per Button (goto/mine) ohne LLM | Einfach, kein LLM-Kostenrisiko | Kein Companion, nur Fernbedienung | Als Zusatz im Debug-Bereich |
| D Session-Status per SSE statt Polling | Weniger Requests | Hängt an WEB-3 | Nach WEB-3 umstellen |

**Was wäre, wenn …**
- … der Zielserver `online-mode=true` hat (die meisten echten Server) → Der Join scheitert mit
  `online_mode`. Die UI zeigt den Hinweis, und der Manager stoppt den Client. Erst mit dem
  Microsoft-Login (CON-1) wird das unterstützt. CON-1 meldet dann `{"event":"login_required"}` mit einem
  Device-Code; die Anzeige dieses Codes in der Session-Zeile ist eine Folgestory im WEB-Epic. Bis dahin steht unter dem Formular:
  „Nur Server mit online-mode=false".
- … zwei Nutzer gleichzeitig Sessions starten → Der Manager erlaubt beide (bis `MANAGER_MAX_CLIENTS`).
  Das Gehirn ist aber ein Singleton, also bekommt die zweite Aufgabe 409 `brain_busy`. Die UI erklärt
  das. Abhilfe bringt erst WEB-1 D2-B.
- … der Brain-Host den Manager unter `AIBRAIN_BRAIN_BODY_URL` nicht erreicht (falsches Docker-Netz)
  → Der erste `move_to` liefert `connector unreachable at …` (`RemoteBody.unreachable`). Die Aufgabe
  endet mit `FAIL`, und die UI zeigt `brain.lastResult`. Vorbeugend prüft die Web-Konsole vor dem Start
  per RCON-Befehl `aibrain body` nur die URL. Ein echter Health-Check vom Brain-Host aus wäre ein
  späterer Befehl `aibrain body check` (?).
- … der Nutzer eine Adresse ohne Port und mit SRV-Record eingibt → Der Client löst SRV selbst auf.
  `validateTarget` prüft die SRV-Ziele mit. Ohne SRV-Record gilt Port 25565.
- … jemand die Konsole nutzt, um einen fremden Server ohne Erlaubnis zu fluten → Pflicht-Zustimmung,
  Audit-Log (WEB-5) mit Zeit, Server, Name und Akteur, Rate-Limit `sessions-create` (WEB-5: 3/h).
  Die Zustimmung wird gespeichert (`consentAt`).

## Risiken und offene Fragen
- (?) Next 16.5 kann bei Route Handlern abweichen (`params` als Promise, `connection()`); vor dem Code die
  lokale Doku lesen (`web/AGENTS.md`).
- Der Platzhalter-Bot `Brain` steht auf dem Brain-Host in der Welt und kann sterben. Mit `autoRespawn`
  ist das unkritisch, wirkt aber im Dev-Server (`mc`) wie ein zweiter Spieler.
- `aibrain body remote` ändert eine globale Einstellung. Zwei Konsolen-Tabs könnten sich gegenseitig
  den Körper umstellen; `brain_busy` schützt nur, solange eine Aufgabe läuft.
- **Entscheidung für den Projektinhaber:** Wo laufen Clients in Produktion (VPS `aibrain.kai.gg` mit
  begrenztem RAM oder separater Host)? Und: Bleibt „Nur Offline-Mode" bis zum Microsoft-Login sichtbar
  im Formular?

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
Zusätzlich: `pnpm lint` und `pnpm test` in `web/` grün; Screenshot 390/1500 px abgelegt; BACKLOG #9 auf „MVP gebaut" gesetzt.
