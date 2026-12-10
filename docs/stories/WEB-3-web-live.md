# WEB-3 · Web live: Status, Aufgaben-Queue, Verlauf und Karte

| Feld | Wert |
|---|---|
| **Epic** | WEB – Web-Konsole und Steuerung |
| **Priorität** | P1 |
| **Horizont** | H2 |
| **Aufwand** | XL. In drei Teile schneiden: **3a** Mod-Daten (`aibrain live/events/queue/history`, M), **3b** Live-Hub + SSE + Status/Inventar (M), **3c** Queue-, Verlauf- und Karten-UI (M) |
| **Abhängig von** | WEB-5 (Cookie-Login, weil `EventSource` keine Header senden kann); TOK-1 (`usage.jsonl` als Verlauf, `task_id`, `source`); CMP-1 (`WorkQueue`, Modus im Status). Optional: WEB-6 (Kostenspalte), WEB-2 (Connector-Sessions als zweite Quelle), CON-3 (`/inventory` im Connector) |
| **Quelle** | VISION §3 (Webinterface live: Status, Queue, Verlauf, Karte), VISION H2, TODO P1-4 („Status aktualisiert sich ohne Reload") |
| **Status** | **3a fertig (2026-12-09)** — Mod-Daten als JSON: `aibrain live` (ein Dokument, ≤ 3500 B, Position/Dimension/HP/Food/Inventar/Agent-Aufgabe/events-Seq), `aibrain events <since> [limit]` (Ringpuffer) und `aibrain history [limit]` (letzte `usage.jsonl`-Zeilen mit `outcome`/`source`/`task_id`); `bot_died` im Ereignisfeed. Belege: 3 neue Testklassen (`EventLogTest`, `HistoryTailTest`, `LiveJsonTest`, Größenkappung), `./gradlew build` grün, `./gradlew test --rerun-tasks` grün (216 Tests); live auf Fabric 26.4 (`testserver-264`, Spiel 25567 / RCON 25577): `aibrain live` 285 B gültiges JSON, `bot.pos` == `data get entity AIBrain Pos` (Δ 0,000), Inventar == `data get entity AIBrain Inventory`; `aibrain events` liefert `task_started/tool_call/tool_result/task_finished`, `aibrain history` 388 B mit `task_id/outcome/source` — 21/21 Checks. **3b fertig (2026-12-10)** — SSE-Hub `GET /api/live` (`event: snapshot` + `event <seq>`, 15-s-Ping): eine RCON-Abfrage/Sekunde im Web-Prozess für **alle** Tabs, Positions-Trail 600 Punkte mit 0,5-Block-Ausdünnung, Offline-Backoff 1/2/5 s nach drei Fehlschlägen, Klartext-`offline` statt alter Werte; der Chat (WEB-8) hängt jetzt am Strom statt am 2-s-Polling (`liveView()`), Polling bleibt nur als 10-s-Fallback. Belege: 162 Vitest (neu: `live-hub.test.ts` inkl. Cache-Frische), `tsc`/ESLint 0, `deploy_web.sh` grün (Smoke 8/8, `/connect` 200 + CSS 200); live auf `:3101` gegen lanserver/mc: erste `snapshot` < 1 s, 22 Frames in 22 s (Abstände 0,98–1,35 s; das anfängliche 5,94-s-Loch war ein Replay eines alten Cache-Frames — behoben, Cache wird nur < 3 s alt ausgeliefert), 5 parallele Tabs → je 22 Frames, Hub-Log `rcon/min=22` (vorher 5 × 20 = 100 Verbindungen/min); Snapshot trägt `trail`/`queue`/`eventSeq`. **3c fertig (2026-12-10)** — Dashboard hängt am Strom statt am 2-s-Polling: `web/src/app/dashboard/_components/` mit `useLive` (`EventSource`, nach Ausfall Polling auf `/api/snapshot` und `retry()` nach Login), `StatusTiles`, `InventoryList`, `QueuePanel`, `HistoryPanel`, `EventFeed`, `MiniMap` (SVG-Spur, Bot-Quadrat, Gitter alle 16 Blöcke); neue Routen `GET /api/snapshot`, `GET /api/history`, `GET|POST /api/queue`, `DELETE /api/queue/[id]`; `lib/live-target.ts` (`envTarget()`) liest ohne Cookie den Default-Server. Belege: **165 Vitest** grün, `tsc`/ESLint 0, `deploy_web.sh` grün (Smoke 8/8, `/connect` 200 + CSS 200); Playwright gegen lanserver: SSE-Badge „live“ nach **0,8 s**, Kacheln/Position/Leben gefüllt, 2 Inventarzeilen, Aufgabe per UI → Live-Schritt „1/200“ nach **2,0 s**, **8 neue Events** (kein Replay alter Arbeit), 7 Verlaufszeilen aus `aibrain history`, 1440 `1440/1440`, 390 `390/390`, Screenshots `docs/web/web3c-dashboard-{1440,390}.png`. **AC7 fertig (2026-12-10)**: Offline ehrlich echt gemessen — bei einem abgeschossenen RCON mitten
im Live-Betrieb zeigt das Dashboard nach 2,93 s „getrennt", die Kacheln fallen auf „offline"/„—" zurück und
die Karte sagt „offline, Spur von zuletzt" statt eine alte Position als live zu verkaufen (vorher fehlte
genau dieser Hinweis, die Spur wirkte weiter aktuell). **Offen: AC3** — `aibrain goto 545 72 25` auf lanserver wird quittiert, der Bot bewegt sich nicht und schreibt kein Event (Kern-Track); **AC4** — die Queue meldet ehrlich `queue_unavailable`, solange es `aibrain queue …` im Mod nicht gibt (CMP-1); **AC7** — Offline-Test mit totem RCON-Port noch nicht gefahren. |

## User Story
Als Spieler, der neben Minecraft die Web-Konsole offen hat, möchte ich live sehen, wo der Bot ist,
wie es ihm geht, was er trägt und woran er gerade arbeitet. Ich möchte weitere Aufgaben in eine Warteschlange
legen und frühere Aufgaben samt Ergebnis nachlesen, damit ich ihn wie einen Mitspieler begleiten kann,
ohne in die Server-Konsole zu schauen.

## Ausgangslage (Ist-Zustand)
- `web/src/app/dashboard/page.tsx` pollt alle 3 s `GET /api/status`. `web/src/app/api/status/route.ts`
  ruft `getBotState()` (`web/src/lib/agent.ts`) auf. Das sind **zwei** RCON-Verbindungen pro Abfrage
  und pro Browser-Tab (`aibrain agent`, `aibrain status`), jede mit eigenem TCP-Aufbau und Auth
  (`web/src/lib/rcon.ts`).
- Die Daten werden aus Freitext geparst (Regex in `parseStatus`, `parseAgent`). Inventar fehlt ganz.
  Die Aufgabe ist nur `TaskManager.currentStatus()`, nicht der Text der Agenten-Aufgabe.
- Der Verlauf liegt nur im `localStorage` des Browsers (`aibrain_history`, 40 Einträge) und enthält
  gesendete Befehle, nicht die Ergebnisse der Aufgaben.
- Es gibt keine Queue: `AgentController.submit()` liefert `false`, wenn der Agent nicht `IDLE` ist.
- Kein Event-Strom: Tool-Aufrufe stehen nur im Server-Log (`LOGGER.info("Tool {} {} -> {}")`).
- Daten, die im Mod schon existieren: `CoreTools.snapshot(bot)` (pos, block_pos, dimension, health,
  food, gamemode, held, on_ground, block_below, inventory über `InventoryTools.summary`, entities
  im Umkreis von 10 Blöcken), `AgentController.status()/lastResult()/isBusy()`.
- `rcon.ts` beendet eine Antwort 60 ms nach dem ersten Antwortpaket. Längere Antworten, die der
  Server in mehrere Pakete teilt (?), können abgeschnitten werden.

## Ziel (Soll-Zustand)
- Der Mod liefert strukturierte JSON-Daten über neue RCON-Befehle. Die Datenquelle bleibt RCON
  (Entscheidung unten).
- Der Next-Server fragt den Mod **einmal** pro Sekunde ab, egal wie viele Browser offen sind. Die
  Browser erhalten Änderungen per **Server-Sent Events** (`GET /api/live`).
- Das Dashboard zeigt live: Position, Dimension, Leben, Hunger, gehaltenes Item, Inventar, aktuelle
  Aufgabe mit Schritt x/y, den letzten Tool-Aufruf, die Queue (hinzufügen, löschen), den Verlauf
  (persistiert im Mod) und eine Karte mit Spur.

## Umsetzung

### Teil 3a – Mod: Datenmodell und RCON-Befehle (alles neu anzulegen)
1. `src/main/java/gg/kai/aibrain/agent/EventLog.java`: Ringpuffer mit 500 Einträgen, threadsicher
   (`synchronized`).
   ```java
   public static long record(String type, JsonObject data);           // gibt seq zurück
   public static List<JsonObject> since(long seq, int limit);          // limit 1..100
   public static long lastSeq();
   ```
   Typen: `task_started`, `tool_call` (name, args gekürzt auf 300 Zeichen), `tool_result` (ok, gekürzt
   auf 300 Zeichen), `task_finished` (ok, summary, steps), `bot_died` (message, pos), `queue_changed`;
   aus WEB-4 kommen `chat_in` und `chat_out` dazu.
   Hooks: `AgentController.submit`, `processCalls` (vor `tool.call`), `appendToolResult`,
   `finishAgent`, `fail` und `BotManager.onBotDied`.
2. **Queue = `WorkQueue` aus CMP-1** (`gg.kai.aibrain.companion.WorkQueue`; Jobs
   `{id, text, requestedBy, status: queued|running|paused|done|failed, createdAt, result}`, max. 20,
   gespeichert in `session.json` unter `work`, CMP-2). WEB-3 baut **keine** zweite Queue.
   - Ist CMP-1 umgesetzt, lesen und schreiben die RCON-Befehle unten die `WorkQueue`. Damit Web-Aufträge
     ohne Moduswechsel laufen, gilt zusätzlich: Ist der Agent `IDLE`, der Bot da (`BotManager.isSpawned()`,
     `respawnPending()==false`) und der nächste Job hat `requestedBy` mit Präfix `web:`, startet er
     unabhängig vom Modus. (?) Mit CMP-1 abstimmen, ob das eine Regel in `ModeController` oder in
     `AgentController.tick()` wird.
   - Ist CMP-1 noch nicht umgesetzt, legt WEB-3 `companion/WorkQueue.java` mit **genau** diesem Schema und
     Speicherort an (`config/aibrain/session.json`, Schlüssel `work`). CMP-1 übernimmt die Klasse später.
   - Scheitert `submit` (kein API-Key), bleibt der Job `queued`, `lastResult` wird gesetzt, ein neuer
     Versuch folgt frühestens nach 5 s.
3. **Verlauf = `usage.jsonl` aus TOK-1** (`config/aibrain/telemetry/usage.jsonl`, Schema
   `aibrain.usage/1`, eine Zeile pro Aufgabe mit `task_id`, `task`, `source`, `started`, `ended`,
   `duration_ms`, `outcome`, `detail`, `llm{…}`, `tool_calls{…}`). WEB-3 legt **keine** eigene
   Verlaufsdatei an. Task-IDs folgen dem TOK-1-Format `yyyyMMdd-HHmmss-<4 hex>`, die Herkunft steht in
   `source` (`command|chat|web|bench|lab`, über `AgentController.submit(String task, String source)` aus
   TOK-1). Ist TOK-1 noch nicht umgesetzt, schreibt WEB-3 bei `finishAgent`/`fail`/`cancel` eine Zeile mit
   den Pflichtfeldern des Schemas (`schema`, `task_id`, `outcome`, `duration_ms`, `llm` mit Nullen) in
   dieselbe Datei. TOK-1 ersetzt das später durch `UsageMeter.finish`.
4. `BotCommands` (ändern), neue Unterbefehle, alle **einzeilig** als JSON ausgegeben:
   - `aibrain live` gibt den `LiveSnapshot` aus (Schema unten). Er baut auf `CoreTools.snapshot(bot)`
     auf, aber **ohne** `entities`, damit die Antwort klein bleibt.
   - `aibrain events <since> [limit]` (`LongArgumentType`, `IntegerArgumentType` 1–100, Default 50)
     liefert `{"events":[…],"next":<seq>}`.
   - `aibrain queue list` · `aibrain queue add <text>` (greedy, `requestedBy` = `web:<rolle>`) ·
     `aibrain queue remove <id>` · `aibrain queue clear`. Antwort JSON `{"ok":true,"queue":[Job…]}`.
     (?) Legt CMP-1 eigene Job-Befehle an, nur deren JSON-Ausgabe ergänzen statt neuer Namen.
   - `aibrain history [limit]` (1–50, Default 20) liefert `{"tasks":[…]}`: die letzten Zeilen aus
     `usage.jsonl` (TOK-1), gekürzt auf `task_id, task, source, started, ended, duration_ms, outcome,
     detail, llm.calls, llm.prompt, llm.completion, llm.usd, llm.estimated, tool_calls.total`.
   Größenlimit: Jede Antwort wird vor dem Senden auf ≤ 3500 Byte geprüft. Bei Überschreitung werden
   `events` bzw. `tasks` gekürzt und `"truncated":true` gesetzt. (?) Prüfen, ob der 26.3-Server lange
   RCON-Antworten in mehrere Pakete teilt.

`LiveSnapshot` (`aibrain live`):
```json
{
  "v": 1, "ts": 1765101600000,
  "agent": {"state": "idle|thinking|acting", "detail": "thinking (step 3/200)",
            "task": {"id": "20261207-101500-3f2a", "text": "…", "source": "command|chat|web|bench|lab", "step": 3, "maxSteps": 200, "startedAt": "…"},
            "lastResult": "OK agent: …"},
  "bot": {"name": "AIBrain", "pos": [100.8, 145.0, -28.5], "dimension": "minecraft:overworld",
          "health": 20.0, "food": 20, "held": "minecraft:wooden_sword", "gamemode": "survival",
          "inventory": {"minecraft:stick": 4, "minecraft:oak_planks": 12}},
  "body": {"mode": "local|remote", "url": "…"},
  "mode": {"mode": "work", "activity": "ROUTINE", "target": null},
  "queue": [{"id": "…", "text": "…", "requestedBy": "web:operator", "status": "queued", "createdAt": "…"}],
  "eventSeq": 123
}
```
`bot` ist `null`, wenn kein Bot gespawnt ist. `agent.task` ist `null` bei `idle`. `mode` ist `null`, solange
CMP-1 fehlt. `queue` hat die Job-Form aus CMP-1.

### Teil 3b – Web: Live-Hub, SSE, robuster RCON
5. `web/src/lib/rcon.ts` (ändern): Antwortende über einen Marker statt 60-ms-Timer erkennen. Nach dem
   Befehl (id 2) ein leeres Paket mit Typ `TYPE_COMMAND` und id 3 senden. Die Antwort endet, sobald
   ein Paket mit id 3 eintrifft. Das ist das übliche Verfahren für mehrteilige Source-RCON-Antworten.
   (?) Prüfen, ob der Minecraft-Server auf das leere Paket antwortet. Sonst bleibt der Timer als
   Fallback mit 150 ms Ruhe.
   Zusätzlich eine persistente Verbindung (`RconConnection` mit Warteschlange, Reconnect bei Fehler),
   damit der Hub nicht jede Sekunde neu authentifiziert.
6. `web/src/lib/live.ts` (neu): Singleton `LiveHub` auf Modulebene (`globalThis.__aibrainLiveHub`,
   damit Hot-Reload keine zweite Instanz erzeugt).
   - `subscribe(listener): () => void`. Den Poll-Takt startet erst der erste Abonnent, der letzte
     beendet ihn.
   - Takt 1000 ms: `aibrain live`. Ist `eventSeq` größer als der letzte bekannte Wert, folgt
     `aibrain events <last> 100`.
   - Spur: Ringpuffer mit 600 Positionen (`[x, z, ts]`). Neue Punkte nur bei ≥ 0,5 Block Abstand.
     Beim Dimensionswechsel wird die Spur geleert.
   - Fehler: Nach 3 Fehlschlägen in Folge geht der Hub auf `offline` und sendet `status` mit Fehler,
     dann Backoff 1 s → 2 s → 5 s.
   - Metrik `rconCallsPerMinute` für AC6.
7. `web/src/app/api/live/route.ts` (neu): `GET` gibt `new Response(stream, {headers: {"content-type":
   "text/event-stream", "cache-control": "no-store", "x-accel-buffering": "no"}})` zurück.
   `await connection()` am Anfang. Auth mit `requireAuth(request, "viewer")` (WEB-5, Cookie). Events:
   ```
   event: snapshot   data: {"snapshot": LiveSnapshot, "trail": [[x,z,ts],…], "source": "rcon"}
   event: event      data: EventLog-Eintrag {"seq":124,"ts":…,"type":"tool_call","data":{…}}
   event: status     data: {"online": false, "error": "RCON timeout"}
   : ping            (Kommentarzeile alle 15 s)
   ```
   Bei einer neuen Verbindung gehen sofort der letzte Snapshot und die ganze Spur raus. Bei
   `request.signal` `abort` wird abgemeldet. (?) Traefik puffert SSE normalerweise nicht; prüfen.
8. Weitere Route Handler (neu):
   - `GET /api/queue` → `{"queue":[…]}`. `POST /api/queue` mit `{"text":"1–2000 Zeichen, ohne ; und \\n"}`
     → `201 {"ok":true,"job":{…}}`.
   - `DELETE /api/queue/[id]` → `{"ok":true}` oder `404`.
   - `GET /api/history?limit=20` → `{"tasks":[…]}` (Form aus `aibrain history`).
   - Neue Muster in `ALLOWED` (`web/src/lib/agent.ts`): `^aibrain live$`, `^aibrain events \d{1,12}( \d{1,3})?$`,
     `^aibrain queue (list|clear)$`, `^aibrain queue add [^;\n]{1,2000}$`, `^aibrain queue remove [A-Za-z0-9_-]{1,40}$`,
     `^aibrain history( \d{1,2})?$`.
   - `GET /api/status` bleibt für Rückwärtskompatibilität. Die Umsetzung nutzt intern den Cache des
     Hubs, wenn er läuft.

### Teil 3c – Dashboard-UI
9. `web/src/app/dashboard/_components/` (neu), dazu Umbau von `dashboard/page.tsx` auf diese Komponenten:
   - `useLive.ts`: `EventSource("/api/live")`, Reconnect nach dem Browser-Default. Fällt SSE 3-mal
     aus, wird auf Polling `GET /api/status` alle 3 s umgeschaltet (heutiges Verhalten).
   - `StatusTiles.tsx`: die vier vorhandenen Kacheln, gespeist aus `snapshot`. Die Aufgabe zeigt
     `agent.task.text` und `step/maxSteps`.
   - `InventoryList.tsx`: dichte Liste `id → Anzahl`, Tabellenziffern, `minecraft:` weggelassen,
     sortiert nach Anzahl.
   - `QueuePanel.tsx`: Liste mit Löschen-Button, Eingabe „In Warteschlange" neben dem vorhandenen
     „Aufgabe starten". Bei laufendem Agenten wird automatisch in die Queue gelegt.
   - `HistoryPanel.tsx`: Tabelle Zeit · Aufgabe · Ergebnis (Punkt + Wort: bestätigt/fehlgeschlagen) ·
     Schritte (`tool_calls.total`) · Dauer · (WEB-6) Tokens/Kosten. Ersetzt den `localStorage`-Verlauf; Befehle bleiben als
     „Konsole" darunter.
   - `EventFeed.tsx`: die letzten 30 Events in Mono, `tool_call` mit Namen und gekürzten Argumenten.
     Die laufende Zeile bekommt den roten Zustandsmarker (PLAN-FRONTEND „ein lautes Element").
   - `MiniMap.tsx`: SVG Draufsicht (x nach rechts, z nach unten = Süden, wie im Spiel). Polyline der
     Spur, Bot als Quadrat, Gitter alle 16 Blöcke (Chunkgrenzen) als Haarlinie, Maßstab automatisch
     (Bounding-Box der Spur + 8 Blöcke Rand, mindestens 32 × 32). Ziel-Koordinaten aus
     `tool_call move_to` erscheinen als Kreuz. Terrain gibt es im MVP **nicht** (siehe Alternativen).
   - Alle Komponenten bekommen `data-testid`s: `tile-pos`, `tile-health`, `inventory-row`,
     `queue-item`, `history-row`, `map-trail`.

## Akzeptanzkriterien
- [x] AC1 RCON-Daten: `python3 scripts/rcon.py "aibrain live"` liefert gültiges JSON (`json.loads`),
  `bot.pos` weicht höchstens 0,1 von `data get entity AIBrain Pos` ab. `bot.inventory` stimmt mit den
  Zählungen aus `scripts/nbt_inventory.py` (`data get entity AIBrain Inventory`) überein.
- [x] AC2 SSE: `curl -N -b cookies.txt http://127.0.0.1:3100/api/live` liefert in ≤ 2 s
  `event: snapshot`, danach im Abstand ≤ 1,5 s weitere Snapshots, solange sich etwas ändert. Während
  `aibrain goto x y z` ändert sich `snapshot.bot.pos` im Strom. *(10.12.: Kadenz und Felder belegt, Positionswechsel
  nicht — der Bot blieb auf `goto` stehen, s. Status; Kern-Track.)*
- [ ] AC3 Browser-Check: Während eines `goto` über 20 Blöcke zeigen zwei DOM-Lesungen von
  `[data-testid=tile-pos]` im Abstand von 3 s verschiedene Werte, ohne Reload.
  `[data-testid=map-trail]` hat danach ≥ 10 Punkte (`points`-Attribut).
  *(10.12.: UI-Seite belegt — bei einem **bewegten** Bot (Fake-RCON, 1 Block/s) zeigte
  `tile-pos` ohne Reload `101 65 -20` → `104 65 -20`, `map-trail` 1 → 4 Punkte. Der echte `goto`
  über 20 Blöcke bleibt offen, weil der Mod-Befehl quittiert wird, ohne den Bot zu bewegen (Kern-Track).)*
- [ ] AC4 Queue: Zwei Aufgaben per `POST /api/queue`, während der Agent arbeitet →
  `aibrain queue list` zeigt 2 Einträge. Nach dem Ende der ersten startet die zweite ohne Eingriff
  (`aibrain agent` → `busy`, `aibrain live` → `agent.task.text` = Text der zweiten). Nach
  `docker compose restart mc` ist ein noch offener Job weiter in `session.json` (`work`) und in `aibrain queue list`.
- [ ] AC5 Verlauf: Nach einer Aufgabe enthält die letzte Zeile von `docker/mc-data/config/aibrain/telemetry/usage.jsonl`
  `outcome`, passend zum Präfix von `lastResult` (`OK`/`FAIL`), und `source:"web"` bei einer Web-Aufgabe. `GET /api/history?limit=1` liefert denselben
  Eintrag, auch nach einem Server-Neustart.
- [x] AC6 Last: Mit 5 offenen Dashboard-Tabs bleiben es ≤ 130 RCON-Befehle pro Minute (Metrik des
  Hubs, im Web-Log ausgegeben). Heute wären es 5 × 2 × 20 = 200 neue Verbindungen pro Minute.
- [x] AC7 Offline ehrlich: Bei gestopptem `mc` zeigt das Dashboard in ≤ 5 s „offline", ohne alte Werte
  als live darzustellen (Kacheln „—" oder mit „zuletzt vor …").
  *(10.12. echt gemessen: Instanz `:3104` gegen einen RCON-Sprecher, der nach 4 s mitten im Live-Betrieb
  abgeschossen wurde — Badge „live" (119 ms), Position `101 65 -20` → `104 65 -20`, danach **„getrennt"
  nach 2,93 s**, Kacheln `Agent offline` / Leben `—` / Position `—`, Inventar 0 Zeilen, Karte
  „4 Punkte · offline, Spur von zuletzt" (Spur abgeblendet), 390 px `390/390`, 0 Console-Fehler beim
  Live-Betrieb; zusätzlich Kaltstart gegen toten Port `:25599`: „getrennt" nach 95 ms, alle Kacheln „—".
  Screenshots `docs/web/web3c-offline-after-kill-1440.png`, `docs/web/web3c-offline-{1440,390}.png`.)*
- [x] AC8 Layout: kein horizontaler Overflow bei 390 px und 1500 px (DOM-Messung), Screenshot als Beleg.
  *(10.12.: `scrollWidth == innerWidth` bei 390 px (390/390) und 1440 px (1440/1440), Belege
  `docs/web/web3c-dashboard-390.png`/`-1440.png`.)*

## Testplan
- **Unit:**
  - Java (`src/test/java/gg/kai/aibrain/agent/`): `EventLogTest` (Ringpuffer-Überlauf, `since`, Limit),
    `WorkQueueStartRuleTest` (Web-Job startet nur bei `IDLE` und vorhandenem Bot; reine Funktion),
    `HistoryTailTest` (letzte N Zeilen aus einer `usage.jsonl` im `@TempDir`, kaputte Zeilen überspringen), `LiveSnapshotTest` für eine reine Funktion `LiveJson.build(...)` (neu) mit Fake-Werten,
    inklusive Größenkürzung auf ≤ 3500 Byte. Dafür die Pfade über einen Parameter injizierbar machen,
    nicht über `FabricLoader`.
  - Web (vitest, siehe WEB-2): `live.test.ts` (Hub mit gemocktem `rcon`: ein Poll pro Takt bei mehreren
    Abonnenten, Spur-Ausdünnung, Dimensionswechsel, Backoff), `rcon.test.ts` (Paket-Parser mit zwei
    Antwortpaketen + Marker), `agent.test.ts` (neue `ALLOWED`-Muster).
- **Live:** `docker compose up -d mc`, `aibrain spawn`, Web lokal. AC1–AC8 per RCON, `curl -N` und
  Browser-Pane (Screenshot + `javascript_tool` für DOM-Werte). Den Lauf als `{"id":"web-live",…}`
  nach `state/runs.jsonl` schreiben.

## Alternativen und Was-wäre-wenn

**Transport Browser ↔ Web-Server**

| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) SSE (`text/event-stream`) aus einem Route Handler | Nur Server→Client nötig; läuft über HTTP/1.1 und Traefik; automatischer Reconnect im Browser; kein extra Paket | Keine Header bei `EventSource` (daher Cookie-Auth aus WEB-5); hält pro Tab eine Verbindung offen | Jetzt |
| B Polling wie heute (3 s) | Trivial, funktioniert überall | Latenz bis 3 s; Last skaliert mit Tabs, solange kein Server-Cache existiert | Fallback bei SSE-Ausfall |
| C WebSocket | Bidirektional | Next Route Handler unterstützen keinen WebSocket-Upgrade ohne eigenen Server (?); mehr Code | Erst bei echtem Rückkanal (z. B. Live-Steuerung der Kamera) |

**Datenquelle Web-Server ↔ Mod**

| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Neue JSON-RCON-Befehle | RCON ist schon konfiguriert und an 127.0.0.1 gebunden; kein neuer Port; Befehle sind auch für Skripte nützlich | Antwortgröße begrenzt; Polling statt Push; RCON-Passwort gibt Vollzugriff | Jetzt |
| B HTTP-API im Mod (`com.sun.net.httpserver` wie im Connector, z. B. Port 18800) mit eigenem SSE | Push ohne Polling, große Antworten, eigenes Token statt RCON-Passwort | Neuer Port, neue Auth, neue Angriffsfläche im Server-Prozess; der Server-Thread darf nicht blockieren | Wenn ein Takt von 1 s nicht reicht oder Karten-Kacheln gebraucht werden |
| C Logdatei-Tailing (`latest.log`) | Kein Mod-Umbau | Fragil, kein Inventar, Zugriff aufs Dateisystem nötig | Nicht empfohlen |

**Karte**

| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen, MVP) Spur + Bot + Ziele als SVG, kein Terrain | Sofort machbar, keine Weltdaten | Keine Landschaft | Jetzt |
| B RCON `aibrain map <x> <z> <r>` liefert Höhen-/Farbraster (z. B. 32 × 32 Palette-Indizes, Base64) | Terrain ohne Fremdmod | RCON-Größe, Chunk-Laden kostet Tick-Zeit | Teil 3d, falls gewünscht |
| C BlueMap/squaremap/Dynmap als Server-Mod einbinden (iframe/Tiles) | Hübsche, fertige Karte | (?) 26.3-Unterstützung unklar; zusätzlicher Mod und Webserver; auf Fremdservern nicht verfügbar | Für eigene/gemietete Server (H3) |

**Was wäre, wenn …**
- … mehrere Web-Instanzen laufen (horizontal skaliert) → Jeder Prozess hat seinen eigenen `LiveHub`
  und pollt selbst. Bei 2–3 Instanzen ist das unkritisch. Erst bei mehr Instanzen braucht es einen
  geteilten Bus (Redis) oder Option B.
- … der Bot stirbt oder der Server neu startet, während die Queue voll ist → Der Job-Start wartet
  auf `isSpawned()` und `respawnPending()==false`. Die Queue liegt in `session.json` (CMP-2) und überlebt den Neustart.
  Ein Event `bot_died` erscheint im Feed.
- … ein Spieler eine Aufgabe in die Queue legt, die gefährlich oder teuer ist (z. B. „grab bis Bedrock")
  → Queue-Einträge haben `source` und `requestedBy`. Das Rechtesystem (WEB-4, Rollen aus CMP-2) und das Budget (AI-1)
  greifen beim Start, nicht beim Einreihen. Die UI zeigt den Urheber.
- … RCON-Antworten trotz Kürzung abgeschnitten ankommen → Der Hub erkennt ungültiges JSON, zählt
  einen Fehler und fordert `events` mit kleinerem `limit` an (50 → 10).
- … die Positionen anderer Spieler auf der Karte gewünscht sind → Bewusst nicht im MVP
  (Datenschutz, auch auf privaten Servern). Wird es freigeschaltet, nur für Spieler, die zugestimmt
  haben. Offene Entscheidung.

## Risiken und offene Fragen
- (?) Verhalten des 26.3-RCON bei langen Antworten und bei leeren Marker-Paketen; vor 3b messen.
- (?) Next 16 `cacheComponents: true` und Streaming-Route-Handler: In der lokalen Doku prüfen, dass
  `connection()` das Caching abschaltet und die Antwort nicht gepuffert wird.
- TOK-1, CMP-1 und WEB-3 ändern `AgentController.submit`/`tick`. Empfohlene Reihenfolge: TOK-1 → CMP-1 →
  WEB-3, sonst gibt es Konflikte in derselben Methode.
- Die Hooks in `AgentController` vermehren den statischen Zustand. Sauberer wäre ein Agenten-Objekt
  pro Session (WEB-1 D2-B).
- **Entscheidung für den Projektinhaber:** Andere Spieler auf der Karte zeigen ja/nein; Terrain-Karte
  (B oder C) einplanen ja/nein.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
Zusätzlich: `./gradlew test` und `pnpm test`/`pnpm lint` grün; neue RCON-Befehle in `docs/CAPABILITIES.md` und HANDOVER §4 dokumentiert.
