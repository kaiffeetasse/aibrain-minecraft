# Übergabe — AIBrain (Minecraft 26.3)

> **Stand:** 2026-12-15, 14:30 · letzter Commit siehe `git log -1`
> **BOT-12 (P0) in Arbeit:** `Navigator.ladder` + `MoveToTask` eskalieren direkter Plan → Budget-Retry
> → Etappen → **Befreiungsstufe `digout`** → Umweg und enden mit `blocked:true` + Beleg statt „no path".
> Die Walk-Stufen dürfen nur 120 000 der 240 000 Leiter-Knoten verbrauchen (`Navigator.walkLimit`),
> damit das Graben immer ein volles Retry-Budget behält. Live auf `t264` (26.4, RCON 25577) belegt:
> 118×118-Becken mit 6 Blöcken Rand, Bot bei 557,89,500 → `2 to dig`, `arrived:true` bei 620,90,500,
> beide Randblöcke per RCON als `air` geprüft. **AC3 Unit-Beleg 2026-12-15:**
> `RouteLadderTest.detourStepsAsideWhenAWallSealsEveryOtherStage` grün (versiegelte 1-Block-Mauer →
> `detour`-Bein `0,1,12`, `rest=[goal]`, 0 Grabungen; `./gradlew build` + `check.sh --quick` grün).
> **AC3-Live-Beleg 2026-12-15 12:11** (`t264`, RCON 25577): versiegelte Bedrock-Mauer x=1010 bis an die
> Perimeterwaende, Start 1000,90,1000 → Ziel 1200,90,1000: `leg 1 to 1000, 90, 1012 (13 waypoints, 0 to dig,
> strategies [direct, budget_retry, waypoints, digout, detour])`, Bot-Pos z≈1024 per RCON, Mauer intakt.
"> **Update 2026-12-15 16:16 (Kern-Track):** F-184 erledigt (`legGoal`-Säulen-Suche + `LegGoalColumnTest` 3/3; Arena→Taiga-Etappen 1+2 + Waypoints bis 952,90,889 gelaufen), Ladder-Deckel 240k→360k + Retry-Cap (Waypoints liefen vorher nie), F-185 erledigt (t264 als eigene User-Unit, `-Xmx1200M`, `MemoryMax=3200M`); AC4-`gained:10` live belegt: `gained:32/10 ok:true`, RCON-Inventar 32x `spruce_log` ohne Fremdstamm. Offen: Klippenabstieg Arena→Taiga (**F-186**), dann LLM-Auftrag auf `mc.kai.gg`.
> **AC4 (Wissensstufe) umgesetzt 2026-12-15:** `GatherWoodTask` filtert jetzt den benannten Holztyp an Scan,
> Baum-Sammlung und Queue (vorher nur der Inventarzähler), fragt vor der Reise einmalig die Guide-Bibliothek
> (`knowledge.guide_hits` im Ergebnis-JSON; live `[]` für Fichte — die Bibliothek kennt keinen Fichten-Fundort),
> zielt per Biom (`IS_TAIGA` für Fichte) und reist per Leiter (`findPersistentWalkRoute`); Ende ehrlich `blocked`
> mit Beleg (Radien, Strategien) statt `no_path`. Live auf `t264`: Arena→Taiga-Etappe 1 gelaufen, dann BLOCKED
> (`legGoal`-Y-Fenster, **F-184**); in der Taiga 8/10 bzw. 2→7/12 Fichten gefällt, Exaktfilter per Playerdata belegt
> (nur `spruce_log`, kein anderer Stamm) — zwei OOM-Kills des Labors (**F-185**) kosteten das Inventar, der
> `gained:10`-Durchlauf in einem Rutsch steht noch aus. Ebenfalls: Sync-Gate-Fix F841 in `scripts/toolbox.py`
> (`283b5ef`), `check.sh --quick` grün.
> Offen: AC4-Endlauf (10 Fichten am Stück), und die schwebende Spawn-Plattform (Bot kann dort gar nicht
> loslaufen). Details in
> `docs/stories/BOT-12-beharrlichkeit.md`.
> **Laborwelt:** Weltspawn seit 2026-12-07 auf `600,101,600` (alter Spawn war eine schwebende
> Obsidian-Plattform, s. BACKLOG 22) — `aibrain spawn` landet auf `602,101,603`.
> **Serverstart mit LLM:** `bash -c 'set -a; . ~/.hermes/.env; set +a; exec ~/.local/jdk-25/bin/java …'`
> — ohne dieses Env startet der Agent mit „no API key" (BACKLOG 14/`scripts/mcenv.py`).
> **Zweck:** Dieses Dokument ist der Einstiegspunkt. Wer das Projekt, den Autor oder die
> bisherigen Sitzungen nicht kennt, soll hiermit den Stand verstehen, alles starten und
> weiterbauen können. Details stehen in den verlinkten Dokumenten.

---

## 1. Was das Projekt ist

Ein LLM steuert einen **echten Minecraft-Spieler**: es liest die Welt programmatisch
(Blockpositionen, Inventar, Entities — **kein Vision-Modell**, keine simulierten
Tastatureingaben) und handelt über deterministische Werkzeuge. Jedes Werkzeug liefert
JSON; der Agent muss Ergebnisse prüfen, bevor er Erfolg meldet.

Es gibt **zwei Körper** für denselben Denkansatz:

| Körper | Wo | Einsatz | Status |
|---|---|---|---|
| **A. Server-Mod** `AIBrain` | `src/main/java` | eigene Server (Fabric wird installiert) | weit entwickelt, viele Fähigkeiten live verifiziert |
| **B. Connector** | `connector/mod` + `scripts/launch_fabric.py` | **fremde, unmodifizierte Server** | lauffähig: Join, A*-Laufen, Abbauen, LLM-Steuerung |

Körper A spawnt einen `ServerPlayer` direkt im Server (schnell, volle API).
Körper B startet einen **echten 26.3-Client headless** (Xvfb + Mesa) und gibt ihm eine
lokale HTTP-API — damit ist kein Server-Zugriff nötig.

---

## 2. Repo-Karte

| Pfad | Inhalt |
|---|---|
| `src/main/java/gg/kai/aibrain/` | Server-Mod: Entrypoint, `AgentController` (LLM-Loop), `ToolRegistry`, Tools, Tasks (A*, Mining, Bauen, Kampf), Memory/Research |
| `src/main/resources/` | `fabric.mod.json`, Mixins |
| `src/test/java/` | Unit-Tests (A*-Grid, 5 Tests) |
| `connector/mod/` | Fabric-**Client**-Mod `aibrain-connector`: HTTP-API, Auto-Connect, A*-Pathfinder |
| `connector/` | heruntergeladener 26.3-Client, Libraries, Assets, Natives (~700 MB, **nicht im Repo**) |
| `connector/client/` | Fabric-Client-Installation (Loader 0.20.1, Fabric API, Mod-Jar in `mods/`) |
| `scripts/` | Test- und Betriebsskripte (siehe unten) |
| `guides/` bzw. `testserver-survival/config/aibrain/guides/` | 51 kategorisierte Wiki-Guides (CC BY-NC-SA) |
| `web/` | Next.js-16-Konsole (Landing, `/connect`-Session, RCON) + BIZ-1-Quoten (`lib/tiers|accounts|quota|ledger`, Store unter `web/data`, Ledger `state/usage.jsonl` mit `taskId` aus der Mod-Telemetrie) |
| `testserver*/`, `survivalserver/` | lokale Testserver (Welten, Mods, Configs; **Welten nicht versioniert**) |
| `docs/` | Diese Übergabe + Backlog, Learnings, Fortschritt, Fähigkeiten, Connector-Doku |
| `state/runs.jsonl` | Labor-Historie (jeder Lauf, Ergebnis, Prüfungen) |

### Skripte

| Skript | Zweck |
|---|---|
| `scripts/live_test.py` | Baut Mod, startet Server, führt Szenarien aus, prüft per RCON (`selftest`, `actions`, `task`) |
| `scripts/lab.py` | Stundenlabor: spielt ein Szenario aus dem Backlog, prüft unabhängig, schreibt `state/runs.jsonl` + `docs/PROGRESS.md` |
| `scripts/serverlock.py` | Genau ein Prozess pro Testserver (`flock` auf `<server_dir>/aibrain-lab.lock`); `--hold N`/ohne Argument zeigt den Halter |
| `scripts/sync_repo.sh` | Schritt 0 jedes Laufs: stash → `git pull --rebase` → stash pop → `check.sh --quick`; `--branch main` bricht auf fremdem Zweig ab |
| `scripts/check.sh` | Lokales Gate: `--quick` = ruff (`--select F`) + Python-Unit-Tests; ohne Flag zusätzlich `./gradlew build` |
| `scripts/usage_reconcile.py` | BIZ-1 AC5: verbindet `state/usage.jsonl` (Konto) über `taskId` mit `telemetry/usage.jsonl` (echte Dauer/Kosten), meldet offene Zeilen und Abweichungen; `--json`, `--runs` |
| `scripts/usage_crosscheck.py` | WEB-6 6b: rechnet die Kosten-Buckets der Web-Karte nach (`--days`, `--json`, `--provider-prompt/-completion` für die Gegenprobe gegen die Anbieter-Übersicht) |
| `scripts/survival_test.py` | Kompletter Survival-Lauf ohne Cheats |
| `scripts/test_lab.py` | Unit-Tests für das Belegformat (`load_runs`, `write_progress`, `run_meta`) — ohne Server/.env |
| `scripts/test_serverlock.py` | Unit-Tests für den Server-Lock (zweiter Prozess, `kill -9`, Fallback) — ohne Server |
| `scripts/tame_test.py`, `scripts/blaze_test.py` | Spezialtests (Taming, Portal + Fernkampf) |
| `scripts/rcon.py` | Minimaler RCON-Client (`AIBRAIN_RCON_PORT=… python3 scripts/rcon.py "list"`) |
| `scripts/connector_spike.py` | Lädt Client-Jar, Libraries, Assets nach `connector/` |
| `scripts/launch_fabric.py` | Startet den Fabric-Client headless mit Mod, Auto-Connect, API-Port |
| `scripts/connector_agent.py` | LLM-Agent, der den Connector-Client über HTTP steuert (mit `--verify`) |
| `scripts/connector_cli.py`, `scripts/connector_up.sh` | Ältere, einfache Connector-Helfer (funktionieren, aber ohne A*) |
| `scripts/fetch_guides.py` | Baut die Guide-Bibliothek aus minecraft.wiki |

---

## 3. Aktueller Stand (verifiziert, nicht behauptet)

### Zuletzt live geprüft — 2026-12-10 23:45–23:56 (CMP-7 `farm_plot` · farm-wheat PASS auf 26.4)

- Makro-Skill **`farm_plot`** (CMP-7 Schritt 2) gebaut und live auf 26.4 belegt: Server `testserver-264`
  (RCON 25577) neu gestartet mit frischem Jar; direkter RCON-Aufruf `aibrain tool farm_plot {…}` →
  `{"ok":true,"tilled":3,"planted":3,…}` je Spalte, danach per RCON **6/6** Zellen `farmland` mit `wheat`
  darüber zurückgelesen.
- **`farm-wheat` PASS** (`state/runs.jsonl`, 23:55, **23 Schritte** statt vorher 80/FAIL): Setup **baut** das
  2×3-Feld jetzt deterministisch (Graß 601/603, Wasser 602, Luft, Short-Graß-Patch westlich), das LLM sät
  per `farm_plot` (2 Aufrufe), wartet auf `age=7`, erntet → `wheat +6`; `planted`-Check akzeptiert
  farm_plot-Belege (`2 farm_plot, wheat[age=0] seen`). Der Agent legte dabei selbst ein Skill
  `farm_wheat_plot` ab (Bonus).
- Build grün (`./gradlew build`, 231 Tests), `scripts/check.sh --quick` grün. `ToolRegistry.props` um
  5/6-Paar-Overloads erweitert; `FieldPlanTest.standCells…` auf den korrekten Wert 14 (Ring um 3×2) korrigiert.
- **Beobachtung (offen):** Wasser an 602,100 verschwindet trotz Steinboden + Randabdeckung binnen ~40 s
  (random_tick_speed 120) — die Kultur reifte trotzdem, der Lauf bestand. Kein Port-Effekt vermutet; als
  Known-Issue-Kandidat notiert, nicht behoben.

### Zuletzt live geprüft — 2026-12-10 23:10–23:30 (WEB-8: Konto-Zeile ehrlich, Lint-Gate wieder grün)

- Startseite `/` (Produktion `:3101`, frischer Playwright-Context, kein Storage) zeigt weiter **genau zwei
  Eingaben** (`entry-address`, `entry-task`), GeistSans 13,5 px, Ladezeit **0,12 s**, 1440 `1440/1440` und
  390 `390/390` (kein horizontaler Overflow), **0 4xx, 0 Console-Fehler** — Screenshots
  `docs/web/web8-konto-{1440,390}.png`.
- Ehrlichkeitsfehler behoben: die Zeile sagte jedem Besucher „Angemeldet als SuperAnii“ — es ist aber das
  Konto des **Agenten**, nicht des Nutzers. Jetzt: „Der Agent spielt als SuperAnii — sein eigenes Konto,
  nicht deins. Du musst dich nicht anmelden.“ (`web/src/app/entry-client.tsx`), live in beiden Breiten geprüft.
- `main` war für den Produkt-Track blockiert: `scripts/connector_agent.py` hatte nach dem Job-Engine-Umbau
  eine unbenutzte Inventory-Zeile (ruff F841) → `scripts/sync_repo.sh` brach ab. Zeile entfernt (nur ein
  Lesezugriff, kein Verhalten), `scripts/check.sh --quick` grün (88 Python-Tests, Ledger-Check ok).
- Gate: `pnpm test` **204/204**, `tsc` 0, ESLint 0, `deploy_web.sh` grün (Smoke 8/8, `/` 200 + CSS 200,
  `/connect` 307).

### Zuletzt live geprüft — 2026-12-10 22:03 (UX-4: zweite Aufgabe wartet statt „belegt")

- `POST /api/agent/task` antwortet auf eine Aufgabe während eines Laufs (oder während der Client noch
  verbindet) mit **202** `{ok:true,queued:true,position}` statt 409. Die Warteschlange liegt am Lauf
  (`web/data/client-run.json`, `queue[]`, max. 5, FIFO, reine Helfer in `web/src/lib/task-queue.ts`) —
  sie überlebt Reload, Tab-Schließen und Web-Neustart. Gestartet wird von `pumpQueue()`: im
  Exit-Handler des Aufgaben-Prozesses (sofort) und im 2-s-Takt des Web-Prozesses (auch wenn niemand
  eine Seite offen hat); Voraussetzung ist `phase == PLAY` und kein lebender Aufgaben-Prozess.
  „Stopp" (`target:"task"`) leert die Warteschlange und meldet `{cleared:n}`. Chat: „In der
  Warteschlange (Platz 1)", Streifen „Nächste Aufgabe wartet: …", beim Start „Jetzt dran: …" (aus
  `[queue] startet: …` im Aufgaben-Log). Belege: **199 Vitest** (6 neu in `task-queue.test.ts`),
  `tsc`/ESLint 0 (2 alte Warnungen unverändert), `deploy_web.sh` grün (Smoke 8/8, `/connect` 307);
  live per curl auf `:3101` gegen einen echten Client auf `127.0.0.1:25567` (26.4): Start 21:59:07,
  Aufgabe 1 `hole 2 sand` PASS **21:59:41**, in derselben Sekunde `[queue] startet: hole 1 dirt`
  (Exit-Handler, ohne Poll), Aufgabe 2 `PASS: 3/1 minecraft:dirt` 22:01:48; Playwright mit frischem
  Context (kein Storage): `/` → Chat **0,8 s**, zweite Aufgabe sofort angenommen, Streifen sichtbar,
  **0 4xx/5xx, 0 Console-Fehler**, 1440 `1440/1440`, 390 `390/390`, GeistSans 11 px/13 px;
  „Jetzt dran: hole 1 dirt" nach 30 s im Chat. Screenshots `docs/web/ux4-queue-{1440,390}.png`,
  `ux4-queue-started-1440.png`; Story `docs/stories/UX-4-zweite-aufgabe.md`.
- Nebenbei: `docker compose up -d mc` ist **26.3** und läuft mit dem 26.4-Mod nicht (Loader bricht mit
  „requires 26.4, only 26.3 present"); das Container-Restart-Loop hielt 25566/25576 belegt. Container
  entfernt (`docker compose rm -f mc`), E2E lief auf dem 26.4-Laborserver `testserver-264` (25567/25577).
- Offen: deutsches Abschluss-Ergebnis (C3) und rohe Pfadfehler (C5) aus dem Usability-Backlog,
  502 unter Last (UX-7); Produktion läuft weiter mit `AIBRAIN_QUOTA_DISABLED=1` (Dev-Schalter in
  `~/.secrets/aibrain-web.env` — auf dieser Einzelbetreiber-Instanz bewusst an, sonst wäre der
  Betreiber nach 20 Aufgaben im Monat gesperrt).

### Zuletzt live geprüft — 2026-12-10 18:13–18:14 (BOT-12: Befreiungsstufe graben, Etappen-Budget reserviert)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Unit | `./gradlew build` | **223 Tests, 0 Fehler**; neu: `aWideBasinCannotEatTheEscapeBudget` (mit `DIG_RESERVE = 0` schlägt er fehl → der Test beweist die Reservierung), `aBodyInAHoleDigsItselfOut`, `digOutIsRefusedWhenTheTunnelWouldBeTooLong` |
| Aufbau | `t264` (26.4, Jar `f639c81`, RCON 25577), `forceload add 420 420 580 580`, `/fill`-Becken 440–559 × 440–559, Boden y=88, Rand y=89–94 | 118×118 offene Fläche, 6 Blöcke hoher Rand, Bot per `tp` auf 557,89,500, Ziel 620,90,500 (63 Blöcke, alle Wegpunkte hinter dem Rand) |
| Lauf | `aibrain goto 620 90 500` (18:13:32) | `MoveToTask: leg 1 to 620, 90, 500 (64 waypoints, 2 to dig, strategies [direct, budget_retry, waypoints, digout])`; **`arrived:true` 18:14:01**, `legs:1` |
| Gegenprobe | `execute if block 559 90 500 minecraft:air` / `y=91` | beide `air` (Rand an genau einer Stelle durchgraben), `559,89,500` und `559,92,500` weiter `solid` |
| Nebenfund | `aibrain spawn` → `goto 440 101 620` (18:11:31) | `blocked` nach 0 Etappen: Bot steht auf der schwebenden 1-Block-Plattform 600,101,600, jede Kante ist ein >3-Block-Fall → A* „no legal move reaches it (explored 95 nodes)". `digout` hilft dort nicht (eigener Punkt: kontrollierter Abstieg oder Treppe) |

### Zuletzt live geprüft — 2026-12-10 15:35–16:10 (WEB-3 3c: Dashboard-UI auf dem Strom)

- Das Dashboard ist in Komponenten zerlegt (`web/src/app/dashboard/_components/`: `useLive`,
  `StatusTiles`, `InventoryList`, `QueuePanel`, `HistoryPanel`, `EventFeed`, `MiniMap`) und liest den
  SSE-Strom; fällt der Strom aus, pollt es `/api/snapshot` alle 3 s und versucht nach einem Login
  `retry()`. Neue Routen: `GET /api/snapshot`, `GET /api/history`, `GET|POST /api/queue`,
  `DELETE /api/queue/[id]`. `web/src/lib/live-target.ts` (`envTarget()`) lässt das Dashboard ohne
  Cookie den Default-Server lesen — ohne diese Regel blieb die Seite in einem frischen Browser leer.
- Beleg: **165 Vitest** grün, `tsc`/ESLint 0, `deploy_web.sh` grün (Smoke 8/8, `/connect` 200 + CSS 200);
  Playwright gegen `lanserver` (RCON `127.0.0.1:25574`): SSE-Badge „live“ nach **0,8 s**, Kacheln,
  Position und Leben gefüllt, 2 Inventarzeilen, Aufgabe per UI → Live-Schritt „1/200“ nach **2,0 s**,
  **8 neue Events** ohne Replay alter Arbeit, 7 Verlaufszeilen; 1440 `1440/1440`, 390 `390/390`
  (`docs/web/web3c-dashboard-{1440,390}.png`).
- **AC7 (offline ehrlich) gefahren, 2026-12-10 16:35**: eine zweite Instanz (`:3104`) hing an einem
  RCON-Sprecher mit bewegter Position; nach dem Abschuss mitten im Live-Betrieb zeigte das Dashboard
  **„getrennt" nach 2,93 s**, Leben/Position `—`, Inventar leer, Karte „offline, Spur von zuletzt"
  (Spur abgeblendet — diesen Hinweis gab es vorher nicht, sie wirkte weiter aktuell), 390 px `390/390`,
  0 Console-Fehler; Kaltstart gegen toten Port: „getrennt" nach 95 ms. Zwei 401 im Console-Log entstehen
  nur, wenn man `/dashboard` **ohne** Login-Cookie aufruft (EventSource kann keine Header senden).
- Ehrliche Grenzen: Die **Queue** ist im Web fertig, aber der Mod kennt noch kein `aibrain queue …`
  (CMP-1) — die Route antwortet `queue_unavailable` und die UI zeigt das im Klartext, statt Einträge zu
  erfinden. **AC3** (Positionswechsel im DOM während eines echten `goto`) bleibt am Kern-Track-Blocker:
  `aibrain goto` wird quittiert, der Bot bewegt sich nicht; die UI-Mechanik selbst ist belegt
  (`tile-pos` `101 65 -20` → `104 65 -20`, `map-trail` 1 → 4 Punkte bei bewegtem Bot, ohne Reload).

### Zuletzt live geprüft — 2026-12-10 19:55–20:05 (WEB-8: Startseite wieder Einstieg, Erstauftrag ohne Tab)

- **Fehler:** `/` zeigte jedem neuen Browser den **beendeten** Lauf des letzten Besuchers als Chat, und der
  Replay stempelte alte Zeilen mit der aktuellen Uhrzeit (19:30-Lauf erschien als 19:57). Ursache: der
  Mount-Effekt übernahm **jeden** lebenden Client, `push()` nahm immer `Date.now()`.
- **Jetzt:** Übernahme nur, wenn der Auftrag gerade arbeitet (queued/aktiv) oder der Lauf aus diesem Tab
  stammt (`bm_run_started` in sessionStorage); sonst Einstieg mit vorausgefüllter Adresse und einer Zeile
  „Der Client läuft noch auf … · Weiter im Chat". Chatzeilen tragen den echten Log-Zeitstempel (`line.at`).
- **Beleg:** 188 Vitest (6 neu: `shouldResumeRun`, `clockTime`), `tsc`/ESLint 0, `deploy_web.sh` grün
  (Smoke 8/8, `/connect` 307); frischer Context gegen `:3101`: zwei Eingaben, 0 4xx/5xx, 0 Console-Fehler,
  1440 `1440/1440`, 390 `390/390`, GeistSans 13,5 px; echter Lauf „hole 1 sand": 0,6 s abgeschickt,
  **Tab sofort zu**, Client nach 24 s im Spiel, **27,1 s** bis `PASS: 1/1 minecraft:sand gesammelt`;
  Chat zeigt 19:59 (echt) statt 20:00. Screenshots `docs/web/web8-entry-fresh-{1440,390}.png`,
  `docs/web/web8-prod-chat-{1440,390}.png`.
- **Known Issue 31 geschlossen (2026-12-10 20:15):** ein Start für einen anderen Server bekam früher Port
  18799, den der Dienst hält. Jetzt nimmt jeder Spawn den ersten freien Port ab 18799+1
  (`web/src/lib/client-port.ts`), der Lauf merkt sich `mode: "service" | "spawn"` und die Route killt den
  Dienst-MainPID nicht mehr; `launch_fabric.py` bricht bei belegtem Port lesbar ab. Live: `127.0.0.1:25567`
  → 18800, zweiter Start bei belegtem 18800 → 18801, Dienst durchgehend auf 18799 mit unveränderter PID,
  danach `mc.kai.gg` → wieder Dienst-Zweig; 193 Vitest, `deploy_web.sh` grün.

### Zuletzt live geprüft — 2026-12-10 17:15–17:30 (WEB-8: erster Aufruf ohne 401)

- Der Einstieg fragt beim Laden drei Dinge ab: „wer bin ich?", Rollen-Presets und den Tarif. Mit gesetztem
  `AIBRAIN_WEB_TOKEN` waren das **drei 401** im Console-Log (direkt auf `:3101`, ohne Proxy), Quoten-/Rollen-
  Anzeige fehlte bis zum Login. Jetzt ist anonym ein normaler Zustand: `GET /api/session` → **200**
  `{ok:true,signedIn:false,configured:true,session:null}` (`identityProbe()`), `GET /api/roles` → **200** mit
  Presets (Produktkonfiguration, nicht geheim; Start mit Rolle bleibt Operator + Entitlement),
  `GET /api/quota` → **200** `{signedIn:false,quota:null}`. Steuernde Aufrufe bleiben fail-closed:
  `POST /api/session {action:"connect"}` ohne Token → **401**. Quoten- und Rollendaten werden nach dem
  Login nachgeladen (`loadAccount()`), das Badge erscheint dann.
- Beleg: **168 Vitest** (3 neu für `identityProbe`: anonym ≠ „kein Token konfiguriert", Header/Cookie → Rolle,
  Müll-Cookie bleibt ausgeloggt), `tsc`/ESLint 0, `deploy_web.sh` grün (Smoke 8/8, `/connect` 200 + CSS 200);
  Playwright mit **frischem** Context (kein Storage) gegen `:3101`: `/` **0 4xx/5xx, 0 Console-Fehler**, genau
  zwei Eingaben (`entry-address`, `entry-task`), 1440 `1440/1440`, 390 `390/390`, GeistSans, 0,72 s;
  `/connect` anonym **0 4xx** (vorher 3×401); mit Login-Cookie Badge „Ohne Limit · unbegrenzt"
  (`AIBRAIN_QUOTA_DISABLED=1` auf dieser Instanz). Screenshots `docs/web/web8-anon-{1440,390}.png`,
  `web8-anon-connect-1440.png`, `web8-anon-signedin-1440.png`.
- Grenze: `/dashboard` im **rohen** Browser ohne Cookie bleibt bei 401/EventSource (SSE kann keine Header senden) —
  designgemäß, im angemeldeten Browser oder hinter dem Proxy nicht sichtbar.
- **Gleiche Fehlerklasse auf `/preise`**: die Seite zeigte anonym **gar keine** Pakete, nur ein ewiges
  „Preise werden geladen…" (401 auf `/api/billing/status`). Route liefert jetzt anonym **200** mit dem
  öffentlichen Katalog (`productCatalog()`, `tier:null`), Kauf bleibt Operator-pflichtig. Gemessen: 4 Preise
  (4,99 € · 3,99 / 9,99 / 24,99 €/Monat), 0 4xx, kein Spinner, 390 `390/390`; angemeldet „Aktuell: Free".
  **169 Vitest**, Screenshots `docs/web/web8-preise-anon-{1440,390}.png`, `web8-preise-signedin-1440.png`.

### Zuletzt live geprüft — 2026-12-10 15:30–16:00 (WEB-3 3b: SSE-Hub, ein Poll für alle Tabs)

- `GET /api/live` (Next-Route) streamt jetzt `event: snapshot` + einzelne `event`-Frames aus
  `lib/live-hub.ts`: **eine** RCON-Abfrage pro Sekunde im Web-Prozess, egal wie viele Tabs offen sind;
  Trail 600 Punkte, 0,5-Block-Ausdünnung, Ping alle 15 s; nach drei Fehlschlägen Klartext-`offline`
  und Backoff 1/2/5 s. Der Ein-Feld-Chat liest den Strom (`liveView()`), Polling nur noch als 10-s-Fallback.
- Beleg: **162 Vitest** (`live-hub.test.ts` neu), `tsc`/ESLint 0, `deploy_web.sh` grün (Smoke 8/8,
  `/connect` 200 + CSS 200); live `:3101`: erste `snapshot` < 1 s, 22 Frames in 22 s (0,98–1,35 s),
  5 parallele Tabs je 22 Frames, Log `[live] … rcon/min=22` (vorher 5 × 20/min).
- Ehrliche Grenzen: ein Cache-Frame wurde beim ersten Abonnenten noch als „live“ wiederholt (jetzt nur
  < 3 s alt); Positionswechsel im Strom nicht belegt, weil `aibrain goto` auf lanserver quittiert wird,
  der Bot aber stehen bleibt und kein Event schreibt (Kern-Track). 3c (Queue/Verlauf/Karte) offen.
- Der Chat hing am Strom: dabei fiel auf, dass der **erste** Snapshot das `lastResult` einer früheren
  Sitzung trug und als Antwort auf die neue Aufgabe gepostet wurde („FAIL agent is looping“ ohne Lauf).
  Ergebnis zählt jetzt nur nach einem Task-Ereignis oder gemeldeter Tätigkeit. E2E frischer Context:
  Aufgabe in 2,1 s abgeschickt, Chat + `OK agent: … 1278 sand`, 0 4xx, 390 `390/390`, 1440 `1440/1440`
  (`docs/web/web3b-chat-{1440,390}.png`).

### Zuletzt live geprüft — 2026-12-09 11:30–12:05 (WEB-3 3a: Mod-Daten als JSON)

- Drei neue RCON-Befehle liefern strukturierte Daten statt Freitext (alles eine Zeile JSON, ≤ 3500 B
  gekappt): `aibrain live` (v/ts, `agent` mit `state|detail|lastResult|task{id,text,source,step,maxSteps,startedAt}`,
  `bot{pos,dimension,health,food,held,gamemode,inventory}`, `mode`, `queue`, `eventSeq`),
  `aibrain events <since> [limit]` (Ringpuffer: `task_started/tool_call/tool_result/task_finished/bot_died`,
  `next` = letzte Sequenznummer) und `aibrain history [limit]` (letzte Zeilen aus `telemetry/usage.jsonl`
  mit `task_id/source/outcome/duration_ms`, auch nach Serverneustart).
- Java: `EventLog` (Ringpuffer + `clip`/`clipJson`), `LiveJson` (`build`/`fit`, Kappung erst Inventar von
  kleinen Stacks, dann ganz, dann `truncated:true`), `HistoryTail` (`@TempDir`-Test, kaputte Zeilen werden
  übersprungen); `taskSource`/`taskStartedAt` im `AgentController`, `bot_died` mit Position in `BotManager`.
- Beleg: **216 JUnit grün** (`./gradlew test --rerun-tasks`, 35 Klassen), `./gradlew build` grün; live auf
  Fabric 26.4: `testserver-264` (Spiel 25567/RCON 25577) `aibrain live` 285 B, `bot.pos` ==
  `data get entity AIBrain Pos` (Δ 0,000), Inventar == `data get entity AIBrain Inventory`, `events` mit
  den vier Task-Ereignissen, `history` 388 B — 21/21 Checks. Nachprüfung 12:05 auf `lanserver`
  (25565/RCON 25574, dort ist gerade kein Bot gespawnt): `aibrain live` → `{"v":1,…,"bot":null,"queue":[]}`,
  `aibrain events 0 5` → `{"events":[],"next":0}`, `aibrain history 2` → zwei Zeilen mit
  `outcome:"OK"`/`source:"command"`.
- Einschränkung: `aibrain queue list` gibt es noch nicht (CMP-1/3c), das Web pollt weiter `/api/session`
  (SSE-Hub ist 3b). RCON im pause-Modus („Server empty … pausing") antwortet nur über `::1`,
  `127.0.0.1` wird abgelehnt — beim Prüfen `--host ::1` verwenden.

### Zuletzt live geprüft — 2026-12-09 11:18–11:21 (WEB-8: Live-Zeile, Stopp, Kauf-Hinweis im Chat)

- Die Chat-Seite zeigt jetzt, was der Agent **gerade tut**: `parseStatusLine`/`parseAgentLine`/
  `liveActivity` in `web/src/lib/entry.ts` lesen `aibrain status` (Skill-Fortschritt, z. B.
  `gather_wood[7/20 logs]`) und `aibrain agent` (LLM-Loop, `thinking (step 3/200)` →
  „denkt nach · Schritt 3/200“). Interne Platzhalter (`task idle`) werden nie angezeigt.
- `POST /api/session {action:"stop"}` → `aibrain stop` (Klasse `command`, Audit `session.stop`,
  kein Quotenverbrauch); „Stopp“ sitzt in der Live-Zeile über der Eingabe.
- `/api/session` liefert zusätzlich `state.agent` (weiter sequenzielles RCON wie bisher).
- Lehnt Quota/Rolle ab (`quota_exhausted`, `role_not_entitled`, `role_not_allowed`, HTTP 429),
  erscheint ein Link „Tarife ansehen“ auf `/preise` — kein Modal, kein zweiter Screen.
- Beleg: 146 Vitest, `tsc`/ESLint 0, `deploy_web.sh` grün (Smoke 8/8, `/connect` 200 + CSS 200);
  Chromium über Token-Proxy (Produktionspfad) auf `127.0.0.1:3102` → `:3101`, echter Bot auf
  `testserver-survival` :25566/RCON 25576: Adresse → Aufgabe → Inline-Passwort → Chat in **2,1 s**
  (Eingaben bleiben), Live-Zeile nach 7,3 s „denkt nach · Schritt 2/200“, nach 7 s „7/200“ und
  Uhr 00:07, **Stopp** → „Angehalten.“, Zeile verschwindet; 390 px **390/390**; `getComputedStyle`
  GeistMono 11,5 px, Fläche `lab(96,3 …)`, Höhe 41 px; **0 4xx/5xx, 0 Console-Fehler**.
  Screenshots `docs/web/web8-live-{1440,390}.png`, `-stopped-390.png`.
- Einschränkung: die Live-Zeile ist Polling (2 s pro Tab; ein Hub/SSE bleibt WEB-3). „Session
  beenden“ stoppt eine laufende Aufgabe bewusst nicht — dafür ist der Stopp-Button da.

### Zuletzt live geprüft — 2026-12-09 08:10–08:25 (BIZ-5: Rechtstexte als Entwurf + Footer-Disclaimer)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Build/Lint/Tests | `deploy_web.sh`, `pnpm lint`, `tsc --noEmit`, `pnpm test` | **Exit 0**; **111 Vitest** (16 Dateien, +6 `legal.test.ts`), Smoke 8/8, `/connect` 200 + CSS 200; Build listet `/recht/{impressum,datenschutz,agb,widerruf}` als **vier eigene statische Routen** (kein dynamisches Segment — mit `cacheComponents` streamte `[slug]` beim ersten Request nach einem Restart HTTP 200 für `/recht/gibtsnicht`; jetzt **404**, zweimal geprüft) |
| Rechtsseiten | Playwright, Cookie-Login, 1440/390 | `/recht/impressum` 1124 px, `datenschutz` 1690 px, `agb` 1794 px, `widerruf` 1103 px hoch (1440); **genau ein `h1`** je Seite (Impressum/Datenschutzerklärung/AGB/Widerrufsbelehrung), Entwurfs-Banner auf allen vier, **0 4xx/5xx** |
| Disclaimer | `data-testid="legal-footer"` auf `/`, `/connect`, allen Rechtsseiten | sichtbar (deutscher Hinweis + vier Links); Startseite kompakt unter der Karte, Shell unten mit Trennlinie |
| Mobile/Dark | 390 px, `color_scheme=dark` | `scrollWidth == innerWidth` (390/390, 1440/1440); Hintergrund `lab(3.3…)`/Text `lab(93.0…)` in Dark, Themen-Tokens greifen, keine Überläufe |
| Inhalt | `web/src/lib/legal.ts` | Datenschutz nennt Spielername, Zielserver-IP, RCON-Passwort (nur RAM, 2 h), Inventar, Cookie 12 h, Audit 90-Tage-Ziel, KI-Anbieter + EU-Hosting; AGB mit Preisen 4,99 €/50 Aufgaben und 3,99 €/Monat; Widerruf mit § 356 Abs. 5 BGB |
| Screenshots | `docs/web/biz5-legal-{start,recht-impressum,recht-datenschutz,recht-agb,recht-widerruf,connect}-{1440,390}.png` | 12 Dateien, erzeugt aus dem laufenden Dienst auf `127.0.0.1:3101` |

**Ehrliche Grenzen:** Die Texte sind **Entwurf** (Banner auf jeder Seite, „«…»" für fehlende Angaben);
Impressum-Angaben, Widerrufs-Checkbox (BIZ-3) und Anwaltstermin fehlen bewusst — `docs/LEGAL.md`
führt sie als offene Punkte. „Stream-Overlay" aus AC2 gibt es noch nicht (BIZ-4 baut den Stream).

### Zuletzt live geprüft — 2026-12-09 07:50–08:05 (WEB-5 AC3/AC4/AC6/AC9: Cookie-Login, Origin, viewer)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Build/Lint/Tests | `deploy_web.sh`, `pnpm lint`, `tsc --noEmit`, `pnpm test` | **Exit 0**; **105 Vitest** (15 Dateien, +6: Cookie signieren/abgelaufen/manipuliert, Rollen, `forbidden`, Origin), Smoke 8/8, `/connect` 200 + CSS 200 |
| AC3 Login | `POST /api/session {"action":"login","token":…}` | **204**, `aibrain_session=v1.operator.…`; Flags `HttpOnly`, `SameSite=Strict`, `Path=/`, `Max-Age=43200` (`Secure` nur über TLS, per `x-forwarded-proto`); `GET /api/status` mit Cookie **200** |
| AC4 CSRF | `POST /api/command` mit Cookie + `Origin: https://evil.example` | **403** `bad_origin`, Audit-Zeile (`actor: operator`, `status: 403`) **vor** dem Handler; derselbe Aufruf mit eigenem Origin passiert den Guard (503 RCON lokal aus). Header-Auth bleibt immun (Browser kann den Header cross-site nicht setzen) |
| AC6 Viewer | Login mit `AIBRAIN_WEB_VIEW_TOKEN` | `GET /api/status` **200** mit `rcon.host: null, port: null`; `POST /api/command` **403** „Nur Betrachter-Zugang“; `connect` **403** |
| AC9 Browser | frischer Chromium-Context, Code im Drawer, „Geh 2 Blöcke nach vorne“ (lanserver 25565/RCON 25574) | `localStorage`/`sessionStorage.getItem("aibrain_token")` = **null**, `document.cookie` leer (HttpOnly); Reload → „Session von vorher ist noch offen“ ohne neue Eingabe; Ergebnis `Moved 2 blocks forward (east, +x) … to (2.5, 68, 0.5) … arrived=true` |
| Logout | `POST /api/session {"action":"logout"}` | setzt `aibrain_session` auf `Max-Age=0`; danach `GET /api/status` **401** |
| Deploy/UI | Playwright 1440/390 **nur mit Cookie** (kein Token im Browser) | 0 4xx/5xx, GeistSans + Theme-Fläche, `scrollWidth == innerWidth` (1440/1440, 390/390), Drawer ok; `docs/web/web5-cookie-{start,drawer}-{1440,390}.png`, `web5-cookie-chat-1920.png` |
| Aufgeräumt | `aibrain remove` (RCON 25574), `POST /api/admin/account used=15` | Serverliste leer, Free-Zähler 15/20 |
| Konfiguration | `~/.secrets/aibrain-web.env` (nicht im Repo) | neu: `AIBRAIN_SESSION_SECRET` (48 B), `AIBRAIN_WEB_VIEW_TOKEN` (32 B hex), `AIBRAIN_WEB_ORIGIN=https://aibrain.kai.gg,https://play.kai.gg`; öffentlicher Pfad injiziert weiter den Header (Proxy), Cookie gilt für selbst eingetippte Codes |

**Ehrliche Grenzen:** Der Origin-Vergleich fällt ohne Origin-Header auf „erlaubt“ zurück (curl/Proxy);
öffentliche Nutzer sind ohnehin per injiziertem Header unterwegs, Cookie-Writes kommen nur von Seiten mit Origin.
`Secure` hängt am TLS-Header — lokal (http) fehlt es bewusst. Rate-Limit/Fail-Zähler bleiben Prozessspeicher.

### Zuletzt live geprüft — 2026-12-09 04:17–04:32 (BIZ-2 AC2 + AC4)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Sauberer Holzlauf | `testserver-survival` (25566/RCON 25576), `tp AIBrain 344 110 600`, `aibrain role lumberjack`, `aibrain tool gather_wood {"count":20,"radius":48}` | `{"ok":true,"wanted":20,"have_before":82,"have_after":102,"gained":20,"floating_logs_left":0,"failed_breaks":0,"trees_felled":3,"llm_calls":0}`, 2738 Ticks ≈ **137 s**; vorher auf altem Spawn: `gained 35`, `floating_logs_left 79` (Altlasten) |
| Rollen-Kosten | dieselbe Aufgabe „Geh 3 Blöcke nach vorne und bleib stehen“ unter allen acht Presets + Alleskönner, je 1 Lauf | 3–6 Calls, **0,001739–0,002462 $**, 4,1–14,0 s, alle OK; Median **0,002151 $** (5 Calls), min farmer, max guard; Tabelle E-002 |
| Zuordnung | `telemetry/usage.jsonl` | jede Zeile trägt das `role`-Feld des aktiven Presets; `task_id` 20261209-0430…/0431…/0432… |

### Zuletzt live geprüft — 2026-12-09 04:50–05:05 (BIZ-1 × BIZ-2: Rollen-Besitz im Tarif)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Gate | `web/src/lib/quota.ts` `roleGate()`, `startTask(..., { role })`; `web/src/app/api/session/route.ts` prüft vor RCON | Spezialist-Tarif ist an **eine** Rolle gebunden; fremde Rolle → `role_not_entitled` (403), kein Verbrauch, kein Rollenwechsel; Ledger-Zeile trägt die **ausgeführte** Rolle |
| Unit | `pnpm test` | **78** Vitest (12 Dateien), 2 neue Fälle: fremde Rolle abgelehnt + nichts verbraucht; freie Tiers dürfen jedes Preset, Ledger bucht es |
| Live (API) | Account `specialist`/`lumberjack`, Connect mit `role=guard` | 403, Detail „Der Spezialist-Tarif enthält nur „Holzfäller“. „Wächter“ gibt es im Allrounder-Tarif (9,99 €/Monat).“; Server blieb `ROLE lumberjack (Holzfäller) || tools 15/40` |
| Live (Task) | Connect ohne Rollenwahl → Aufgabe „Geh 2 Blöcke nach vorne und bleib stehen“ | Session-Rolle `lumberjack` (gebundene Rolle ersetzt den Alleskönner), Task-ID `20261209-045629-685f`, Ergebnis `Moved 2 blocks forward … arrived=true`; `used` 13→14, Usage-Zeile `role: "lumberjack"` |
| Live (Drawer) | Playwright 1440/390, Spezialist-Tarif | Rollen-Select = „Holzfäller“, Hinweis „Dein Tarif umfasst nur „Holzfäller“.“, Optionen Wächter/Alleskönner `disabled`; Wechselversuch per API 403, Session-Rolle bleibt; 390: `scrollWidth == innerWidth == 390` |
| Live (Free) | Account zurück auf `free` | Hinweis weg, alle Presets wählbar: Wechsel auf „Wächter“ → `ROLE guard (Wächter, specialist) || tools 14/40`, zurück auf Alleskönner `40/40`; 0 Console-Fehler, 0 4xx/5xx |
| Deploy | `bash scripts/deploy_web.sh` | Build grün, Smoke **8/8**, `/connect` 200, CSS 200; Screenshots `~/.hermes/cache/scratch/web8/biz1-{specialist,free}-drawer-{1440,390}.png` |
| Hinweis | Testserver | `lanserver` (RCON 25574) läuft mit altem Jar ohne `aibrain role`; Live-Tests brauchen `testserver-survival` (25576) **mit** `DEEPSEEK_API_KEY` aus `~/.hermes/.env` (BACKLOG 14) |

### Zuletzt live geprüft — 2026-12-09 08:50–09:00 (WEB-1 AC1–AC9 + CON-8)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Unit | `bash scripts/check.sh --quick` | ruff 0, **75** Python-Tests grün (13 in `test_client_manager.py`) |
| Mod-Jar | `./gradlew -p connector/mod build` | grün; `aibrain-connector-0.1.0.jar` nach `connector/client/mods` kopiert, `/connection` im Bytecode |
| AC1 | 3 Clients `poolbot`/`poolbot2`/`AIBrain` auf `:25566` | online nach 26,1 s / parallel / 10,0 s; `rcon 25576 list` → 2 Spieler |
| AC2 | `GET /clients/{id}/api/goto?x=603&y=101&z=600` | nach 6 s bei `[602.50, 101.0, 601.10]` = **1,21** Blöcke (RCON `Pos` identisch) |
| AC3 | `DELETE /clients/{id}` | 202 → `stopped` in **0,1 s**, `ports.free 8→9`, Prozess weg nach ~5 s, RCON-Liste ohne den Namen |
| AC4 | dritter `POST` bei `max=2` | 409 `pool_full`, `KnotClient` bleibt 2 |
| AC5 | `wlbot` auf `testserver-via` (Whitelist nur `poolbot2`) | **failed/whitelist nach 21,1 s** mit echtem Servertext; Serverlog: genau ein Join-Versuch. Vorher lief das in den 120-s-`join_timeout` — jetzt `GET /connection` im Client-Mod (Commit `aed702c`) |
| AC6 | `curl` mit/ohne Token | 401 / 401 / `GET /health` → 200 `{"ok":true,"version":"0.1.0"}` |
| AC7 | `GET /clients/{id}/logs?tail=200` | 200, Zeile `control API` enthalten |
| AC8 | Manager-Neustart (Prozess, nicht docker) | 0 `KnotClient`, alle früheren Clients `stopped`/`failed`, `/health` `clients:0`, `ports.free:10` |
| AC9 | `MANAGER_ALLOW_PRIVATE=0` | 403 `target_not_allowed` für `127.0.0.1:25575` und `100.119.46.32:25565`; danach wieder `1` für die Labor-Server |
| Grenze | Manager läuft als Prozess (`state/manager.log`), **nicht** als Compose-Dienst `connector-pool` | AC3/AC8 ohne `docker exec` geprüft; Compose-Wiring bleibt offen |

### Zuletzt live geprüft — 2026-12-09 04:10–04:30 (WEB-7 Charts + Palette, Commit)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Build/Deploy | `bash scripts/deploy_web.sh` | Build grün, Smoke **8/8**, `/connect` 200, CSS 200 |
| Tests | `pnpm test`, `npx tsc --noEmit`, `pnpm lint` | **76** Vitest (12 Dateien), 0 Typfehler, 0 Lint-Fehler |
| Matrix | Playwright 1440×900 und 390×844, hell **und** dunkel, `/`, `/connect`, `/dashboard`, `/sessions`, `/runs` | **20/20** `scrollWidth == innerWidth`, 0 Console-Fehler, 0 4xx/5xx (Token im Context); Körperfläche hell `lab(97,9 …)`, dunkel `lab(3,35 …)` |
| `/runs` | DOM-Zählung + API | 2 `svg.recharts-surface`, 8 Tabellenzeilen, Kopf „8 Läufe · 40 · 90 % · $0,0034“ |
| Palette | `/dashboard` → `Ctrl+K` → „läufe“ → `↵` | genau ein Treffer „Zu Läufen“, URL `/runs`, `Esc` schließt (0 Optionen) |
| Commit | `git` | WEB-7 AC1/2/4/5/6 jetzt eingecheckt und gepusht (vorher nur live gebaut) |

### Zuletzt live geprüft — 2026-12-09 02:50–03:05 (WEB-7 Dark Mode)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Build/Deploy | `bash scripts/deploy_web.sh` | Build grün, Smoke **8/8**, `/connect` 200, CSS 200 |
| Themes | Playwright 1440×900 und 390×844, `/`, `/connect`, `/dashboard`, `/sessions` | `documentElement.classList` folgt System (`prefers-color-scheme: dark`) ohne Speicher, Toggle setzt `blockmate-theme`, Reload behält Wahl; `scrollWidth == innerWidth` überall, **0** 4xx/5xx (Kontext mit gespeichertem Code; ein frischer Einstieg erhält designgemäß 401, bis der Code inline steht), keine Console-Fehler |
| Kontrast | eigenes OKLCH→sRGB→WCAG-Skript | hell ≥ 4,79:1, dunkel ≥ 6,10:1 für alle Text/Fläche-Paare; Primär-Button hell 4,79:1, dunkel 7,26:1 |
| Token-Audit | `getComputedStyle` | Karten `lab(6.67 …)` auf `lab(3.35 …)` (dunkel), Primär-Button-Text = `--bg` statt `white`; keine hartkodierten Hell-Werte mehr in `ui/*` |
| Regression | `pnpm test`, `pnpm lint` | 61 Tests grün, ESLint 0 Fehler (vorher 1 Fehler in `/connect`) |
| Screenshots | `docs/web/web7-dark-entry-1440.png`, `-390.png`, `web7-dark-connect-1440.png` | dunkler Einstieg + Konsole |

Hinweis: Die lokale Konsole antwortet ohne Proxy mit **401**, bis der Code in der Inline-Zeile steht
(fail-closed). In Produktion (`https://play.kai.gg`) injiziert der Proxy den Token-Header, dort
entfällt die Zeile. Seit 2026-12-09 nutzen auch `/dashboard` und `/sessions` den gespeicherten
Code schon beim ersten Abruf, sodass ein bereits angemeldeter Browser keine 401 mehr sieht.
**Seit 2026-12-10** sind die drei Erst-Abfragen des Einstiegs (`/api/session`, `/api/roles`,
`/api/quota`) davon ausgenommen: sie antworten anonym mit 200 und `signedIn:false` (s. 17:15-Block).

### Zuletzt live geprüft — 2026-12-09 01:10–01:25 (QA-2 Guard + WEB-8 AC7)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Unit | `./gradlew test --rerun-tasks` | **193 Tests, 0 Failures** (9 davon `GuardTest`: Modi × Listen, Whitelist-Ausnahme, Region, per-Bot, Panic) |
| Build | `./gradlew build` | BUILD SUCCESSFUL |
| Guard `block` | `aibrain tool mine_block` auf Truhe `601,101,601` | `{"ok":false,"error":"denied by guard: minecraft:chest is protected … (block)","denied_by":"guard","rule":"protected:minecraft:chest"}`; Audit-Zeile `01:17:24 … verdict:"deny"` |
| Guard `warn` | gleicher Chest-Abbau | **erlaubt**: `Last OK … {"ok":true,"block":"601, 101, 601"}`; Audit `01:17:07 … verdict:"warn"` |
| Guard `panic` | Agent-Task „Fälle 2 Bäume“ + `aibrain guard panic` | nach **0,6 s** `Last FAIL guard: panic — task stopped`, Position unverändert; `clear` hebt auf |
| Web | `bash scripts/deploy_web.sh` | Smoke 8/8, `/connect` 200, CSS 200 |
| WEB-8 AC7 | frischer Chromium-Context (kein Storage), 40 ms/Zeichen, `127.0.0.1:3101` | Start 2 Felder; Inline `RCON-Passwort` bei 2,25 s, Inline `Zugangscode` bei 3,1 s (Aufgabe blieb), Bot online 6,8 s, **Aufgabe 15,7 s**; 390 px `scrollWidth==innerWidth`; Screenshots `/tmp/qa2-web8-{start,password,chat}-1440.png`, `chat-390.png` |

### Zuletzt live geprüft — 2026-12-09 05:30–05:50 (OPS-8: fairer AC5-Lauf auf 26.3-Kopie)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Welt-Ursache | `level.dat` NBT 26.3 vs. `t264/world` | 26.4 lief auf **anderer** Welt (Spawn `739,102,39`, DV 5136) als 26.3-Lab (`world-survival`, Spawn `600,101,600`, DV 5023) → Szenarien mit 26.3-Koordinaten trafen ins Leere (`goal … is solid`, `search budget exhausted`) |
| Fairer Lauf | `cp world-survival t264/world` (Backup `t264/world-264fresh-bak-20261209`), `agent.maxSteps` 24→40 | Server hebt DV 5023→5136; Bot-Java `main`==`mc-26.4` (byte-identisch), `main` auf dieser Welt 15/15 |
| `wooden-pickaxe-stone` | `lab.py --id wooden-pickaxe-stone` | **PASS** — `wooden_pickaxe +1`, `cobblestone +5` |
| `torch-light` | `lab.py --id torch-light` (40 Steps) | **PASS** — `torch +14`, 43 Steps |
| `furnace-smelt` | `lab.py --id furnace-smelt` (40 Steps) | **PASS** — `iron_ingot +4`, 32 Steps |
| Noch FAIL | charcoal-torch / farm-wheat / bow-from-spider | Weltvorrat (Kohle/Erz/Samen/Spinnen) + LLM-Budget, **kein** Port-Effekt |
| Offen | AC5 volles 11/11, AC6 Zeitmessung | Story `docs/stories/OPS-8-port-26-4.md` |

### Zuletzt live geprüft — 2026-12-09 04:38 (OPS-8: AC2 778→PLAY, AC5-Teilbeleg)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Serverstart (AC1) | `t264` 26.4, Java 25, 04:38 | `Done (0.381s)`, RCON 25578, 0 Exception |
| 26.4-Login (AC2) | `protocol_probe.py --port 25568 --matrix 778,774,769` | `778 -> PLAY: Login Finished received`; `774/769 -> disconnect.incompatible ["26.4"]` |
| Befehle (AC4) | RCON `aibrain status`, `aibrain role list` | „Kein AIBrain aktiv.“; 4 Rollen (lumberjack/miner/builder/allrounder) |
| gather_wood-Delta (AC5) | `wood-to-sword` 03:13 (Commit `0504c66`) | **PASS**: `oak_planks +10`, `stick +15`, `wooden_sword +1` |
| mine_resource-Delta (AC5) | `wooden-pickaxe-stone` 04:39 | `cobblestone +5` (mine ok); FAIL nur „pickaxe gained“ (geerbte Hacke) → Harness-Fix `start_inventory:{}` |
| DataVersion (AC6) | `level.dat` NBT | 26.4 = **5136**, 26.3 = **5023** → Rollback braucht Welt-Snapshot |
| Offen | AC5 volles 11/11 (Driver `scratch/run_lab_264.sh` → `state/lab264_runner.log`), AC6 Zeitmessung | Story `docs/stories/OPS-8-port-26-4.md` |

### Zuletzt live geprüft — 2026-12-09 00:30–00:31 (OPS-8: nativer 26.4-Port, Befehle live)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Build 26.4 | `./gradlew build` (Branch `mc-26.4`, nach Merge von `origin/main`) | **Exit 0** |
| Serverstart (AC1) | `~/.local/jdk-25/bin/java -jar fabric-server-launch.jar nogui` in `aibrain-264/t264` | `Done (0.342s)`, **0** Exception; vorher `UnsupportedOperationException: Invalid argument type: string()` |
| Ursache/Fix | `javap` auf `minecraft-merged-deobf-26.4.jar` | 26.4 nutzt `SerializableArgument`; `BotCommands` von `StringArgumentType`/`IntegerArgumentType` auf `net.minecraft.commands.arguments.StringArgument`/`IntegerArgument` umgestellt (Tabelle: `docs/research/mc-26.4-command-api.md`) |
| Befehle (AC4) | RCON 25578: `status`, `spawn`, `status`, `role list`, `role lumberjack`, `usage`, `goto 5 68 5`, `mine 5 67 5`, `buildbox …`, `craft stick 4`, `tool nonexistent {}`, `task chop one log`, `stop`, `remove` | alle beantwortet; `task` startete den LLM-Loop (15 Calls, `gather_wood`/`scan_blocks`/`move_to`), `stop` brach ab, `remove` entfernte den Bot |
| Offen | AC2/AC3 (26.4- und Via-Clients joinen), AC5 (Lab 11/11 auf 26.4), AC6 (Rollback-Zeit) | Story `docs/stories/OPS-8-port-26-4.md` |

### Zuletzt live geprüft — 2026-12-09 00:15–00:19 (WEB-8: Ein-Feld-Einstieg)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| AC1 | Playwright, frischer Context, <https://play.kai.gg/> | genau zwei Felder (`entry-address`, `entry-task`), **0** `input[type=password]`, kein Port/Token sichtbar; `getComputedStyle`: `bg lab(97.9 …)`, `GeistSans`, Submit `lab(45.9 …)` 40 px |
| AC2 | Adresse `127.0.0.1:25566`, Aufgabe `chop 2 logs` (Survival-Testserver, RCON 25576) | Chat nach 0,4 s, `AIBrain ist online` nach 2,3 s, `AIBrain-Agent gestartet: "chop 2 logs"`, Ergebnis `OK agent: Already carrying 6 minecraft:spruce_log …` |
| AC3 | gleicher Lauf ohne Passwort | **eine** Inline-Zeile `RCON-Passwort` + „Wo finde ich das?“, Aufgabe blieb `chop 2 logs` |
| AC4 | Adresse `falsche-adresse.invalid` | Fehler nach **0,21 s**: „Der Server ist nicht erreichbar. Stimmt die Adresse?“; Adresse + Aufgabe blieben stehen |
| AC5 | Viewport 390×844, Formular und Chat | `scrollWidth == innerWidth == 390`, Senden-Button `bottom 832` von `844` |
| AC6 | Drawer „Details“ | Session (RCON, Bot, Spieler `There are 1 of a max of 20 … AIBrain`, Position), Rollen-Auswahl (seit 2026-12-09 neun Chips: Alleskönner + acht Berufe), Link `/connect`; `/connect` 200 mit 5 Feldern und Styles |
| AC7 | Zeitmessung Seitenaufruf → Ergebnis | **18,4 s** (gemessen von mir, nicht von einer unbeteiligten Person) |
| Ping | `/api/ping` + Adressfeld | `online · 26.3 · 0/20 Spieler` (Vanilla-Status-Handshake, 3 s Timeout) |
| Fix | `web/src/app/api/session/route.ts` | Zielprüfung (DNS/SSRF) läuft **vor** der Free-Host-Whitelist → Tippfehler heißt jetzt „nicht erreichbar“ statt „nicht freigeschaltet“ |

### Zuletzt live geprüft — 2026-12-08 21:20–2026-12-09 00:00 (TOK-3: AC2-Serie, AC3, AC4, AC5)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| AC2 (10/10) | `bench.py --task B7-wood-under-attack --reps 10 --variant skill` | **10/10 PASS** (22:48–23:00, reps 25–34): `+12` Logs, `bench_zk 1`, lebt, `interrupts 1`, `llm_calls 0`, 69 s/Lauf |
| Unterbrechung im Log | `zcat testserver-survival/logs/2026-12-08-6.log.gz \| grep "Reflex "` | 12× im Fenster 22:45–22:59 `Reflex start type=FIGHT … reason=threat minecraft:zombie@6.0` → `Reflex done: attack[… 1/1 defeated]` → `Resume gather_wood[1/10 logs, tree 640, 120, 556]` |
| AC3 | `state/runs.jsonl` | `trees_felled 3` in allen 10 Läufen, B1-Median 2 → 3 ≤ 3 |
| AC4 | `lab.py --id flee-low-hp` ×21 | **10/10** der letzten zehn PASS: `pillar=yes`, `+8 über Boden`, kein Tod, HP 15.3 |
| AC5 | `lab.py --id eat-while-working` ×15 | **10/10** (21:20–21:30): `food 14` → Brot 4→3 nach 0,2–0,4 s, `min food 14`, Holz +20 |
| Fix | `scripts/bench.py`, `scripts/bench_tasks.json` | B7 summonte den Zombie im Setup (**vor** dem Task) → `interrupts 0`; jetzt `time set midnight` + `delayed_setup {after_s:6}` in eigenem Thread |
| AC6 offen | `bench.py --task B1-wood-10 --reps 20 --variant skill --resume` | rep 10–12 PASS (291/174/233 s), rep 13 **FAIL** `no_source` (kein Baum ≤ 96 Blöcke) — Welt um die Startpunkte leergeholzt, **KNOWN_ISSUES #30** |
| AC7 offen | `lab.py --id kill-zombie-drops` (00:00) | Agent blieb in `wait`-Schleifen, kein Kampf, **kein** `Reflex` im Log → Aussage nicht belegt |

### Zuletzt live geprüft — 2026-12-08, 19:28–19:31 (TOK-3: Reflexe unterbrechen, kämpfen, weiterarbeiten)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Build/Tests | `./gradlew build`, `./gradlew test` | **Exit 0**, 172 Unit-Tests grün (neu: `ReflexPolicyTest` 31 Fälle, `TaskManagerPreemptTest` 4 Fälle) |
| Live-Szenario | `python3 scripts/lab.py --id wood-under-attack` ×3 (19:28/19:29/19:30) | alle **PASS**: `gained 8/6`, `floating 0`, `interrupts 2/1/1`, `llm_calls 0`; Mob-Tag per `execute if entity @e[tag=…]` weg, Bot HP 20 |
| Unterbrechung im Log | `grep "Reflex" testserver-survival/logs/latest.log` | `Reflex start type=FIGHT … reason=threat minecraft:zombie@7.8`, danach `Reflex done`, `Resume gather_wood[…]` — TaskManager-Stack, kein LLM |
| Setup-Fund | `gamerule doMobSpawning` | in 26.3 abgelehnt; der Monster-Schalter heißt **`spawn_monsters`** (snake_case), im Szenario korrigiert |

**Was das nicht belegt:** AC2 verlangt 8/10 Läufe über `bench.py`/B7 mit Scoreboard; hier liefen 3/3 über
das Lab-Szenario mit Mob-Tag. FLEE, EAT und ESCAPE_HAZARD sind gebaut, aber noch nicht live geprüft
(AC4–AC6 offen), ebenso AC3 (kein Neustart des Baums) und AC7 (Agent-Loop mit Kampf).

### Zuletzt live geprüft — 2026-12-08, 18:22–18:49 (TOK-2 AC8: Säule trägt, keine schwebenden Stämme)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Build/Tests | `./gradlew build` | **Exit 0**, 141 Unit-Tests grün |
| Gate | `scripts/check.sh --quick` | `[check] OK`, Python-Tests inkl. neuer `LastSkillResultTest` |
| Megastamm fällen | `python3 scripts/lab.py --id tall-tree`, 3× (18:35/18:42/18:49) | je **PASS**: `gained 80/10`, `floating_logs_left 0`, `failed_breaks 0`, `columns_built 13–15`, `column_left 0`, `llm_calls 0` |
| Unabhängige Weltprobe | `fill 640 120 560 641 139 561 minecraft:air replace minecraft:spruce_log` | **0 Stämme** in allen drei Läufen (kein Selbstbericht) |
| Regressionslauf B1 | `python3 scripts/bench.py --task B1-wood-10 --reps 2 --variant skill` | 2/2 PASS, `gained` = NBT-Zuwachs (15/13); im Laubdach bleiben kleine Bäume stehen (`floating 8`) — KNOWN_ISSUES 27 |

**Was das nicht belegt:** `floating_logs_left == 0` im offenen Wald ohne Füllmaterial (2×2-Dschungel­stämme
haben keinen standfähigen Nachbar), Cancellation mitten im Klettern, die 10er-Serien und AC9.

### Zuletzt live geprüft — 2026-12-08, 19:15–19:22 (BIZ-1: harte Quoten im Ausführungspfad)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Build/Tests | `pnpm build`, `pnpm lint`, `pnpm test` in `web/` | **Exit 0**; 25 Vitest (8 neue Quota-Fälle: 20er-Grenze, Race, Monatsreset, Guthaben-Verfall, Whitelist, Rolle, Ledger, Audit) |
| AC1 live | 21× `POST /api/session` (Skill) gegen RCON-Stub, Free-Tier | 20× **200**, 21. **429** `quota_exhausted` „20/20 Aufgaben verbraucht — Paket kaufen …“ |
| AC2 live | `used=19`, zwei gleichzeitige POSTs (Threads) | **genau 1×200 + 1×429**, `used=20`; atomic in `consumeTask()` (synchron + Lock-Datei) |
| Laufzeitdeckel | Task mit 6-s-Stub-Antwort, Free-Deckel per Test-Hook auf 1,5 s | nach **1 s** ging `aibrain stop` an den Server; Verbrauch genau 1, `durationMs 6061` im Ledger |
| AC4 live | `connect` auf nicht gelisteten Host (`192.168.178.107`, Whitelist nur `127.0.0.1`) | **403** `server_not_whitelisted` |
| AC6 live | `POST /api/admin/account` (used=19, tier/credits) | 200; `data/audit.jsonl` mit `actor` + before/after |
| Ledger | `state/usage.jsonl` | je Start eine `start`-Zeile, `finish` mit Dauer/Ergebnis; abgelehnter Start schreibt **0** Zeilen; `quota.used` = Starts seit Reset |
| Deploy live | `systemctl restart aibrain-web`, `GET :3101/api/quota`, `connect` auf `192.168.178.107:25574` | **200**, Free 0/20, Spielerliste „1 of a max of 10 … AIBrain“; an der 19/20-Grenze: 1×200 + 1×429, danach zurückgesetzt |
| UI | Browser `/connect` | Badge „Free · 18/20 Aufgaben“ + Free-Hinweis (5 min/Aufgabe) sichtbar |

**Was das nicht belegt:** Monatswechsel live (nur mit injizierter Uhr im Unit-Test), Abgleich mit
`runs.jsonl` (Web-Starts landen dort nicht), Bot-Anzahl je Tarif (WEB-1), Kauf/Guthaben aufladen (BIZ-3).

### Zuletzt live geprüft — 2026-12-09, 06:10–06:30 (WEB-5: Rate-Limits, Audit für alle Routen, Header)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Build/Lint/Tests | `deploy_web.sh` (Build + Smoke), `pnpm lint`, `tsc --noEmit`, `pnpm test` | **Exit 0**; **99 Vitest** (15 Dateien, +13: 6 Rate-Limit-, 4 Audit-Fälle u. a.), Smoke 8/8, `/connect` 200 + CSS 200 |
| AC1 ohne Token | `curl` auf `/api/status`, `/api/command`, `/api/health` | **401 / 401 / 200** (`health` zusätzlich `tokenConfigured/rconConfigured`) |
| AC2 Brute Force | 12× `POST /api/session` falsch, XFF `203.0.113.90` | 1–10 **401**, 11./12. **429** `rate_limited` + `retry-after`; Audit `denied`×10 + `rate_limited`×1, IP `203.0.113.0/24` |
| AC8 Befehlslimit | 31× `POST /api/command {"command":"list"}`, XFF `198.51.100.60` | 30× 503 (RCON lokal aus, zählt), **31. 429**; Audit `limit:"command"` |
| AC7 keine Geheimnisse | `grep -cF "$AIBRAIN_WEB_TOKEN"`, `grep falsch`, JSON-Parse | **0 / 0**, 55 Zeilen parsen; `redact()` maskiert Env-Secrets + 32+-Hex |
| AC10 Header | `curl -sI :3101/` und `/api/status` | CSP, `nosniff`, `referrer-policy`, `permissions-policy`, `x-frame-options: DENY` |
| Ein-Feld-Einstieg unter CSP | frischer Chromium-Context, `127.0.0.1:25565` (lanserver, RCON 25574) | Inline-Passwort (Aufgabe bleibt) → Zugangscode → RCON-Portzeile (Klartextmeldung) → verbunden, Bot online, Aufgabe dispatcht nach **4,3 s**; 1440/390 `scrollWidth == innerWidth`, Drawer ok, 0 CSP-Verstöße; Only-expected 401 vor Token + 1× 502 (bewusst falscher Port) |
| Regression `/connect`, `/dashboard` | Chromium 1440/390 mit Token | 200, kein 4xx/5xx, 0 Console-Fehler, kein Overflow |
| Aufgeräumt | `aibrain remove` (RCON 25574), `POST /api/admin/account used=15` | Serverliste leer, Free-Zähler 15/20 (Testverbrauch zurückgebucht) |

**Bewusste Abweichungen:** `auth`-Klasse 10/min statt 5 (Nutzer tippt mehrfach; AC2 im Story-Text angepasst);
Rate-Limits und Audit-State liegen im Prozessspeicher (eine Instanz, wie heute). Die damals offenen AC3/AC4/AC6
sind am 2026-12-09 07:50 nachgeholt (Abschnitt oben); offen bleibt nur WEB-1 (ein Konto bindet die Session).

### Zuletzt live geprüft — 2026-12-09, 05:14–05:22 (WEB-5: eine Sitzung pro Browser)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Build/Lint/Tests | `pnpm build` via `deploy_web.sh`, `pnpm test` in `web/` | **Exit 0**; 86 Vitest (13 Dateien), Smoke 8/8, `/connect` 200 + CSS 200 |
| Isolation (vorher: prozessglobal) | Chromium B ohne Cookie, A verbunden | `GET /api/session` → `session: null` (vorher kam A's Session); B-Connect `bot: Bob` setzt eigenes `bm_sid` (`httpOnly`, `SameSite=Lax`), A-Reload zeigt weiter `AIBrain`, nie „Bob“ |
| Abmelden trifft nur einen | `DELETE /api/session` in B | B `session: null`, A bleibt verbunden (`bot: AIBrain`); Cookie-Ablauf `Max-Age=0` |
| Kein-Browser-Client | `http.cookiejar` + `POST connect`/`GET`/`DELETE` | 200/`CookieProbe`/200, danach `session: null` — `scripts/roles_check.py` nutzt jetzt denselben Jar |
| Chat-Pfad unverändert | Ein-Feld-Einstieg `127.0.0.1:25564` (RCON 25574, lanserver) | Inline-Passwortzeile, Chat nach 2,9 s, Bot online, Aufgabe dispatcht und als „OK agent: …“ im Chat; Drawer vollständig; 1440/390 `scrollWidth == innerWidth`, 0 Console-/HTTP-Fehler |
| Ledger | `state/usage.jsonl` | Start + Finish je Aufgabe, `used` 17→18, `role: null` (Alleskönner) |

**Ehrliche Lücke:** der lanserver läuft mit einem älteren Jar — `aibrain task` antwortet dort ohne ` || id …`,
deshalb schließt die Web-Seite die Ledger-Zeile über den Fallback (69 ms, `ok`) statt über die Telemetrie;
der Chat-Status kommt in diesem Fall aus `Last OK …`. Mit dem frischen Jar (testserver-survival) ist der
ID-Pfad belegt (Zeile oben, `20261209-045629-685f`).

### Zuletzt live geprüft — 2026-12-08, 17:15–17:21 (WEB-2: Token-Pflicht + SSRF-Gate)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Build/Lint/Tests | `pnpm build`, `pnpm lint`, `pnpm test` in `web/` | alle **Exit 0**; Build-Routen `/api/health` ƒ (dynamisch), 17 Vitest-Fälle (Auth-Gate, SSRF, Session-TTL) |
| Kein Token → gesperrt | `curl /api/status` (ohne Header) | **401** `unauthorized`; ohne konfigurierten Token **503** `web_token_not_configured` (Port 3102) |
| Falscher Token | `-H 'authorization: Bearer wrong'` | **401**; nach 20 Fehlversuchen/min **429** `too_many_auth_failures` |
| Richtiger Token | `-H "x-aibrain-token: $TOKEN" /api/status` | **200**, `rcon.configured:true`, Bot-Position aus RCON |
| SSRF (Privatnetz) | `POST /api/session` `host:"127.0.0.1"` bzw. `"localhost"` auf Port 3103 (`AIBRAIN_ALLOW_PRIVATE_TARGETS=0`) | beide **403** `target_not_allowed` (`private address: 127.0.0.1` / `localhost -> 127.0.0.1`) |
| Fehlermuster | `host:"http://evil/x"`, `bot:"a b"` | **400** `invalid_server` / Bot-Name-Meldung |
| Funktion unverändert | `connect` auf `127.0.0.1:25576` (Dev, private erlaubt), `GET`, `DELETE` | **200** (`There are 1 of a max of 20 players online: AIBrain`), danach `session:null` |
| Gate | `scripts/check.sh --quick` | `[check] OK`, 47 Python-Tests |

**Was das nicht belegt:** Prozessmanager für Connector-Sessions (WEB-1) und ein Deploy auf `aibrain.kai.gg`;
der Live-Test lief gegen den lokalen Next-Server (`PORT=3101` mit `web/.env.local`), nicht im Container.

### Zuletzt live geprüft — 2026-12-08, 02:00–05:19 (TOK-1: Token-/Erfolgsmessung + Baseline E-000)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Zähler + Schema | `./gradlew build` | **BUILD SUCCESSFUL**, 93 Java-Tests (u. a. `UsageMeterTest`, `UsageParseTest`); `scripts/check.sh --quick` grün, 47 Python-Tests |
| AC3 Log-Gegenprobe | `python3 scripts/usage_from_log.py --last 5` | 5 Aufgaben, **0 Abweichungen** Log↔Datei (`scratch/ac3_usage_from_log.txt`) |
| AC4 Datensätze | `state/runs.jsonl` Feldprüfung | **40 gültige** `kind:"bench"`-Läufe (Feldprüfung 40/40) + 3 als `infra` markiert (2× Connection reset, 1× HTTP 503, per `--resume` nachgespielt) |
| AC5 Negativkontrolle | `bench.py --stop-after 3` | `passed:false`, **+0** Logs, als `control:true` aus dem Bericht gefiltert |
| AC6 Baseline | `scratch/e000_report.md` | **36/40 = 90 % [77–96]**, gesamt **1,1773 USD**, **0,0327 USD je Erfolg** |

Aufgaben-Mediane (aus E-000): B8-stone-pickaxe 57 Calls / 622.927 Tokens / 0,0437 USD /
210 s; B2-Negativausreißer 200 Calls / 3,9 Mio Tokens / 0,6919 USD ohne einen Stein
(→ KNOWN_ISSUES #24, zwei verschiedene Kostenprobleme in `docs/LEARNINGS.md`).

**Was das nicht belegt:** Erfolgsquote ist ein Stichproben-Mittel über 8 Aufgaben × 5
Wiederholungen (Wilson-Intervalle stehen in `e000_report.md`); die Verbesserung durch
TOK-2/3/4 ist noch nicht gemessen (kommt in TOK-8).

### Zuletzt live geprüft — 2026-12-07, 23:36–23:58 (BOT-1: `shelter-night` dreimal grün)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Szenario dreimal (AC1/AC2/AC3) | `python3 scripts/lab.py --id shelter-night` ×3 | 23:42:23 / 23:42:47 / 23:43:22 alle **PASS**, `roof=closed · above roof=open · walls 3/4 (W,E,N)`, `HP 20`; `position == start` (`distance 0.000`), `start_inventory_reset {"minecraft:dirt": 64}` |
| Hülle ohne Lücken (AC4) | `grep "BuildBoxTask" testserver-survival/logs/latest.log` | 3 × `BuildBoxTask ok: queue empty, placed 21 blocks`; `gap(s) left` = **0** |
| Unabhängige Blockprobe (AC5) | `execute if block 600 103 600|601 minecraft:dirt run time query gametime` | beide „The game time is 2003747 tick(s)“; `data get entity AIBrain Pos` → `[600.5d, 101.0d, 600.5d]` |
| Regressionen (AC6) | `lab.py --id kill-zombie-drops`, `--id wood-to-sword` | beide **PASS** (23:47:56 `rotten_flesh +2`; 23:51:24 `wood family +10`) |
| Unit + Build (AC6/AC8) | `./gradlew build` | **BUILD SUCCESSFUL**, 83 Tests / 16 Klassen / 0 Fehler; `check.sh --quick` grün (26 Python-Tests) |
| Beleg-Nachrechnung | `python3 scratch/verify_bot1.py` | `RESULT: PASS` (liest nur `state/runs.jsonl` + Log) |

**Was das nicht belegt:** das Step-Budget ≥ 250 aus TODO P0-4 (die Läufe brauchten je 7 von 200
Schritten (erster Lauf nach Fix B: 11); die Forderung ist damit hinfällig und gehört zu BOT-7); macOS-Seite von OPS-6 AC4.

### Zuletzt live geprüft — 2026-12-07, 23:10–23:59 (OPS-6, Schritte 2–3: Server-Lock, Pull-Gate, Hooks)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Server-Lock blockt (AC4a) | `survival_test.py --port 25576` im Hintergrund, dann `python3 scripts/lab.py --id wood-to-sword` | **Exit 3**, `server busy: survival (pid 3049664, seit 2026-12-07T22:13:27Z, host htpc)`; `holder()` (CLI `scripts/serverlock.py`) zeigt denselben Halter |
| Kernel gibt den Lock frei (AC4a) | `kill -9 3049664`, Lock-Datei **nicht** gelöscht | `scripts/serverlock.py` → `free`; `lab.py --id wood-to-sword` läuft los (`=== wood-to-sword`, Agent `acting: mine_nearest`), Datei `testserver-survival/aibrain-lab.lock` bleibt liegen |
| Lock-Unit-Tests | `python3 -m unittest scripts.test_serverlock -v` | **7/7 OK** (zweiter Prozess, Halter-Info, `kill -9`, Fallback auf `.local/locks`) |
| Falscher Branch bricht ab (AC5) | Zweig `scratch/ops6-ac5`, dann `bash scripts/sync_repo.sh --branch main` | **Exit 1**, `FEHLER: HEAD steht auf 'scratch/ops6-ac5', erwartet 'main'`, `HEAD` unverändert `e99032b` |
| Pull-Gate (AC8) | `~/.local/bin/ruff --version`, `ruff check --select F scripts/`, `scripts/check.sh --quick` | `ruff 0.17.6`; `All checks passed!`; `[check] OK` in **0,26 s**, 26 Unit-Tests grün |
| Merge-Hook (AC3) | `git config core.hooksPath` → `.githooks`; `.githooks/post-merge 0` | Exit 0, `docs/PROGRESS.md` byte-gleich (kein `git status`-Eintrag) |

**Was das nicht belegt:** macOS-Seite von AC4 (kein Mac-Zugriff aus dem Linux-Lauf; `fcntl.flock` ist
plattformgleich, der Mac-Lauf von `scripts/test_serverlock.py` steht aus); Cron-PR-Weg (Schritt 4) hängt an
der Branch-Schutz-Entscheidung des Inhabers.

### Zuletzt live geprüft — 2026-12-07, 23:00–23:45 (OPS-6, Schritt 1: mergebare Belege)

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Unit-Tests Datenformat | `python3 -m unittest discover -s scripts -p 'test_*.py'` | **19/19 OK** (9 neue in `scripts/test_lab.py`) |
| `PROGRESS.md` deterministisch (AC2) | zweimal `python3 scripts/lab.py --status` | `sha256 aee7e954…` beide Male identisch; Kopf zeigt den jüngsten Datensatz (`2026-12-07 21:13:11`), nicht die Wanduhr |
| Merge ohne Konflikt (AC1) | zwei Klone `scratch/ops6-merge/c1|c2`, je ein Datensatz über `lab.append_run()`, `git merge c2/side-c2` | **Exit 0**, `Auto-merging state/runs.jsonl` + `docs/PROGRESS.md`, keine Konfliktdatei, `grep -c '"run_id"'` = **2**, `load_runs()` = 92 Datensätze |
| Fortschritt nach Merge (AC3) | `python3 scripts/lab.py --status` im Klon | eine `Stand:`-Zeile (`23:20:00`, jüngster Datensatz), zweite Regeneration `diff -q` leer (`657ac9de…` zweimal) |
| Datensatz-Felder | derselbe Lauf | `run_id` (uuid4), `host: htpc`, `commit` in jeder neuen Zeile |
| `merge=ours` widerlegt | Probe-Repo mit `.gitattributes merge=ours` | `CONFLICT (content)` ohne `merge.ours.driver` → Story auf `merge=union` korrigiert |

**Was das nicht belegt:** kein neuer Spiel-Szenariolauf in jener Stunde (Server war aus, LLM-Guthaben
geschont). **Überholt durch den Block 23:10–23:59:** Server-Lock, `sync_repo.sh --branch main`,
`scripts/check.sh` und die Hooks sind inzwischen umgesetzt und belegt; `ruff` liegt unter `~/.local/bin/ruff`.
Offen bleiben nur der Cron-PR-Weg (Schritt 4) und der macOS-Lauf von AC4.

### Zuletzt live geprüft — 2026-12-07, 22:18–22:35

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Angel-Wurf pro Tick gemessen | `FishingTask`-Diag, Cast bei `619.5 59 590.5` | `look=0.00/-0.49/-0.87` = Zielrichtung, `delta` t=1 = 1,0 × `look`, Bobber ab t=3 `block=water`/`inWater=true` — der Wurf war nie falsch (BACKLOG 29) |
| Fehlurteil gefunden | dasselbe Log | Ab t=15 schwimmt der Bobber auf (y=60,59), `inWater=false` → alte Prüfung verwarf **6** gültige Casts in 21 s |
| Fix belegt | `aibrain fish` bei `623.5 48 590.5` (Build 22:33) | **1 Cast**, `bite after 560 ticks`, `fish_caught:1`, Meldung `caught 1 fish (inventory now holds 1 fish)` |
| Blank-Hinweis belegt | `aibrain fish` am Ufer 22:26 | nach genau 2 × 701 Ticks: „2 casts in a row without a bite … move to water at least two blocks deep, or stand in the water"; der Agent lief danach per `move_to` ins Wasser |
| Offen | Positionskorrektur unter die Oberfläche | half **nicht** (22:31 wieder 2 × 701 Ticks) — wieder ausgebaut; warum der Biss-Timer an der Oberfläche nicht läuft, ist BACKLOG 29 |

### Zuletzt live geprüft — 2026-12-07, 21:03–21:14

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Angel-Fix belegt (`fish_caught`) | Szenariolauf `fish-with-rod` | Log 21:05:44 `Task finished: fish[…] -> OK {"ok":true,"fish_caught":1,…}`; Lauf 21:06:06 **PASS**, `minecraft:salmon +1` (BACKLOG 23 geschlossen) |
| Neuer Harness-Check `fish_tool` | Lauf 21:13:11 | `[PASS] fish — minecraft:cod +2 (had 0)` **und** `[PASS] fish_tool — fish_caught=1 in 2 call(s), 1 failed`; `scripts/lab.py` liest dafür das Task-JSON aus dem Logfenster (`task_results_since`) |
| Negativkontrolle des Checks | `task_results_since(<log-end>, "fish[")` | `[]` → `no finished fish task in this run's log window` (kein stiller PASS ohne Werkzeugbeleg) |
| Neuer Befund (BACKLOG 29) | Lauf 21:04 | 6 Casts in 21 s landen auf `minecraft:air` über dem Wasser (`bobber 619,60,590`), Erfolg erst 11 Blöcke tiefer; HP 20 → 13,17 beim Ausweichen |

### Zuletzt live geprüft — 2026-12-07, 19:47–19:59

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| `immediate`-Tools loggen ihr JSON | Agent-Lauf `use_block` | Log `Tool use_block … -> immediate {"ok":…}` statt nur `immediate` (BACKLOG 28) |
| `use_block` außer Reichweite | Block 13 Blöcke entfernt | `{"ok":false,"stand_at":"600, 101, 589","hint":"move_to 600 101 589, then … again"}`; der Agent lief hin und öffnete beim zweiten Versuch (`ok:true`) |
| `use_block` ohne Wirkung | Grasblock | `hint: minecraft:grass_block … has no interaction — do not retry it` |
| Regression | `python3 scripts/lab.py --id charcoal-torch` | **PASS**, 38 Schritte, `minecraft:torch +2`, Ofen 19:57:57 geöffnet |

### Zuletzt live geprüft — 2026-12-07, 16:55–17:15

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Build grün | `./gradlew build -q` | Exit 0 (mit neuem `wait`-Tool) |
| Neues Tool `wait(seconds)` | Agent-Lauf `bread-from-wheat` | drei Aufrufe `wait 100/100/80`, `Task finished: wait[2000/2000 ticks] -> OK {"waited_ticks":2000,"waited_seconds":100}` |
| Labor-Fortschritt | `python3 scripts/lab.py --status` | **10/10 bestanden**; `bread-from-wheat` 17:10:49 `passed:true`, `minecraft:bread +1 (had 0)`, 48 Schritte |
| Startzelle per `setup` | `tp AIBrain 570.5 110 602.5` + `gamerule random_tick_speed 120` | Bot pflanzte 3 Weizen auf der Wiese bei 569/570/601–603, wartete auf `age=7`, erntete, craftete Brot |

### Zuletzt live geprüft — 2026-12-06, 20:15–20:30

| Prüfung | Kommando | Ergebnis |
|---|---|---|
| Build grün | `./gradlew build` | Exit 0 |
| Beide Körper gleichzeitig online | `rcon.py "list"` (Port 25576) | `2 of a max of 20 players online: AIBrain, headlessbot` |
| Connector-Status | `curl :18799/state` | `inGame:true`, `pos:[100.77,145.0,-28.5]`, `health:20`, `onGround:true` |
| Connector bewegt sich auf Befehl | `curl ":18799/move?x=110&y=145&z=-28.5"` | `pos` danach `[106.70,142.17,-28.5]`, Detail `walking 3.3 blocks to (110.0, 145.0, -28.5)` |
| Labor-Fortschritt | `python3 scripts/lab.py --status` | **6/9 bestanden**; offen: `bow-from-spider` (23:43 FAIL: 14 × `find_entities` leer bei 86 Blöcken Abstand; 23:53 nach Radius-Fix erneut FAIL, weil ein Zombie den Bot auf dem Weg tötete — Backlog 15), `fish-with-rod`, `farm-wheat`. Der `wood-to-sword`-Datensatz 22:33 ist **ungültig** (PASS ohne Craft, Startinventar erfüllte alle Prüfungen — Backlog 13) |
| `find_entities` nennt Ziele jenseits des Radius | Agent-Aufruf 23:50 (Build 23:47) | `{"ok":true,"radius":16,"count":0,…,"nearest_beyond_radius":{"distance":87.8,"direction":"northeast","block_pos":"163, 143, -97"},"hint":"… 87.8 blocks northeast …"}`; danach startete `move_to` ohne Verweigerung (Log 23:50:47) |
| Whitelist-Falle bestätigt | Client mit `HeadlessBot` | Kick „You are not white-listed", obwohl `headlessbot` eingetragen ist → namenssensitiv |

**Was das *nicht* belegt:** Der Connector ist nur auf unserem eigenen, unmodifizierten
Testserver (`online-mode=false`) geprüft. Ein Online-Mode-Server, Kampf im Connector
und Graben durch Wälder sind weiterhin offen (siehe `docs/KNOWN_ISSUES.md`).

### Server-Mod (Körper A)

| Fähigkeit | Beleg |
|---|---|
| Virtueller Spieler erscheint in `/list`, Survival, Inventar | Selftest 7/7 |
| Laufen (A*), Block setzen, mit richtigem Werkzeug abbauen, Drop einsammeln | Selftest 7/7 |
| Bauen aus natürlicher Sprache (Wand, Hütte) | 5/5 Weltprüfungen |
| Crafting (2×2/3×3, Rezeptmanager) | 3/3 |
| Crafting verliert nichts bei vollem Rucksack | 36/36 → `ok:false … nothing was crafted`, Zutaten unverändert; nach `drop` 4 Crafts → +16 Sticks (2026-12-07 01:08, `/aibrain craft stick 4`) |
| Truhe befüllen/leeren (NBT-geprüft) | 4/4 |
| Nahkampf (Zombie, Skelette) | 3/3 |
| Fernkampf (Bogen, Blaze nach 6 Pfeilen tot) | `target_health 0.0` |
| Portal-Reise in den Nether | Dimension + Position geprüft |
| Wolf zähmen | NBT `Owner` + `Sitting:1b` |
| Wiki-Recherche → Craft → Place | 4/4 |
| Skill-Memory (JSON, in Prompt injiziert) | Dateien unter `config/aibrain/skills` |
| Fackeln aus Kohle craften und setzen | Labor `torch-light` PASS (20:02) |
| Ofen craften, Erz schmelzen | Labor `furnace-smelt` PASS (22:31, `raw_iron` → `iron_ingot x3`) |
| Lab-Prüfungen unterscheiden Bot-weg von Item-weg | Backlog 10: `bot offline (…)`, Lauf als `INFRA` (Beleg: `farm-wheat` 22:33 mit `aibrain remove`) |
| Fischen mit echter Angelrute (Server-Spieler) | Labor `fish-with-rod` PASS 12:33: Rute gecraftet, Bobber im Wasser, `minecraft:cod +1`; `fish`-Tool zielt selbst (`src/main/java/.../tasks/FishingTask.java`) |
| Ackerbau: tillen, pflanzen, ernten | Labor `farm-wheat` PASS 15:28:15: Gras/Schnee über der Zelle abgebaut, mit der Hacke `farmland` erzeugt, Samen gepflanzt, Weizen bei `age=7` geerntet (`minecraft:wheat +1`) |
| Labor-Szenarien | **11/11 bestanden** (neu 2026-12-07 18:42:59: `charcoal-torch` — Ofen, Holzkohle, Fackeln, `torch +2`, 101 Schritte) |
| Unit-Tests | 5/5 (`./gradlew test`) |

**Survival-Komplettlauf:** Lauf 9 (2026-12-07) bestand 7/7 ohne Cheats, per RCON/NBT und
Server-Kill-Zähler belegt. Verlauf der Läufe 2–9 in `docs/KNOWN_ISSUES.md` (#2);
`scripts/survival_test.py` schreibt jeden Lauf als `survival-full` nach `state/runs.jsonl`.

### Connector (Körper B)

| Fähigkeit | Beleg |
|---|---|
| Echter 26.3-Client joint headless | Serverliste: `headlessbot, AIBrain` |
| Status/Position/Health über API | `{"inGame":true,"pos":[203.6,101.0,203.9],…}` |
| A*-Laufen mit Step-Up | 14 Blöcke diagonal in ~4 s (`path 20`) |
| Block abbauen | Stein → `minecraft:air`, RCON-Gegenprobe bestanden |
| LLM steuert Client | 2 Aufgaben (nah/fern) mit `--verify` → beide `PASS` |

**Offen:** kein Graben durch Wände (Wald = `no path`), kein Kampf, kein Microsoft-Login
für Online-Mode-Server.

### Web

Next.js-Konsole gebaut und live getestet (Task über Browser → RCON → Agent → Welt).
Produktion: <https://aibrain.kai.gg>. Lokal: `pnpm dev --port 3100`.
Seit WEB-8 (2026-12-09) ist `/` der Ein-Feld-Einstieg (Adresse + Aufgabe → Chat); die alte
Konsole bleibt unter `/connect`, die Manager-Sessions unter `/sessions`.
Seit WEB-6 6b (2026-12-09) zeigt `/runs` unter dem Labor die **echten Kosten aller Aufgaben** aus
`telemetry/usage.jsonl` (Kacheln heute/7 Tage/Ø je Aufgabe/Ø je Spielstunde, Tabelle je Aufgabe,
„Preis fehlt“ statt 0, „≈“ für Schätzungen). API: `GET /api/costs?days=1..30`; Gegenprobe
`python3 scripts/usage_crosscheck.py --json` rechnet dieselben Summen nach (zuletzt identisch).
Seit BIZ-3 (2026-12-09) verkauft `/preise` die vier Tarife (4,99 € / 3,99 € / 9,99 € / 24,99 €);
`POST /api/billing/checkout` kennt nur Produkt-IDs, `POST /api/billing/webhook` prüft die
Stripe-Signatur und ist über die Event-ID idempotent, Kündigungen laufen bis `cancelAt` und fallen
erst dann auf `free`. **Echte Zahlungen sind aus** (`STRIPE_SECRET_KEY` fehlt); belegt ist der
vollständige Pfad im `AIBRAIN_BILLING_MODE=test` (Testkauf 0,18 s, Replay = `duplicate`),
Details und offene Punkte in `docs/BILLING.md`.

### Automatisierung

Hermes-Cronjob **„AIBrain Stundenlabor"** (`cbe2160c3223`, jede Stunde, Status `ok`):
spielt ein Szenario, behebt bei Fehlschlag eine Ursache, ergänzt ein neues Szenario.

---

## 4. Schnellstart auf einem frischen Rechner

Voraussetzungen: Linux, JDK **25**, Python 3.10+, Node/pnpm (nur Web), Internet.

```bash
git clone https://github.com/kaiffeetasse/aibrain-minecraft.git
cd aibrain-minecraft
export JAVA_HOME="$HOME/.local/jdk-25"     # oder beliebiges JDK 25
./gradlew build                            # -> build/libs/aibrain-0.1.0.jar
```

### A. Server-Mod lokal testen

```bash
cd testserver-survival
set -a && . ~/.hermes/.env && set +a       # AIBRAIN_API_KEY / DEEPSEEK_API_KEY
cp ../build/libs/aibrain-0.1.0.jar mods/aibrain.jar
java -Xms1G -Xmx2G -jar fabric-server-launch.jar nogui
```

Der Server hört auf **25566**, RCON auf **25576** (Passwort in `server.properties`).
Im Spiel oder per RCON:

```
/aibrain spawn
/aibrain task "Baue eine 3x3-Hütte und überlebe die Nacht"
/aibrain agent          # Status + letztes Ergebnis
/aibrain selftest       # deterministisch, ohne LLM
```

Ohne `AIBRAIN_API_KEY` meldet der Agent ehrlich `no API key` — das ist kein Bug.

### B. Connector (fremder Server)

```bash
Xvfb :99 -screen 0 1280x720x24 &
python3 scripts/connector_spike.py                 # einmalig: Client + Assets (~700 MB)
# Fabric-Client installieren (Loader 0.20.1) und Fabric API 0.169.0+26.3 nach connector/client/mods
cd connector/mod && ../../gradlew build && cp build/libs/aibrain-connector-0.1.0.jar ../client/mods/
cd ../..
python3 scripts/launch_fabric.py --server <host:port> --port 18799 --username <Name>
curl -s http://127.0.0.1:18799/state
python3 scripts/connector_agent.py --task "Break the stone at 202 100 202" --verify "air:202,100,202"
```

Wichtig: Der Name muss exakt zur Whitelist passen (Groß-/Kleinschreibung!).
Für Online-Mode-Server fehlt noch der Microsoft-Login (siehe Known Issues).

### B2. macOS + Docker (Server und Connector im Container)

Getestet am 2026-12-06 auf einem Apple-Silicon-Mac hinter einem TLS-Proxy der Firma.
Der Server läuft in `itzg/minecraft-server:java25`. Der Connector läuft als
linux/amd64-Container mit Xvfb und Mesa unter Rosetta, weil Mojang LWJGL-Natives nur für
linux-x86_64 liefert.

```bash
# 1. JDK 25 + Gradle über arm64 (die Shell läuft unter Rosetta, Loom 1.19.7 braucht JVM 25)
brew install openjdk@25
source scripts/mac/env.sh            # JAVA_HOME, Truststore, Funktion gw
# 2. Nur hinter einem TLS-Proxy: Firmen-CA in Truststore und Compose-Override
scripts/mac/make_truststore.sh "<CN der Root-CA>"   # schreibt .local/certs + docker-compose.override.yml
# 3. Bauen
gw . build && gw connector/mod build # die Connector-Jar liegt in connector/mod/build/libs/
# 4. Geheimnisse (gitignored, chmod 600)
cp .env.example .env                 # AIBRAIN_RCON_PASSWORD setzen, optional DEEPSEEK_API_KEY
python3 scripts/offline_users.py     # whitelist.json/ops.json mit Offline-UUIDs
# 5. Client-Dateien einmalig auf dem Host holen (Python ≤3.12, s. LEARNINGS)
SSL_CERT_FILE=.local/certs/ca-bundle.pem python3 scripts/connector_spike.py --version 26.3 --out connector
SSL_CERT_FILE=.local/certs/ca-bundle.pem python3 scripts/connector_setup.py --root connector
# 6. Start
docker compose up -d mc              # Port 25566, RCON 25576 (nur 127.0.0.1)
docker compose up -d connector       # API 127.0.0.1:18799
python3 scripts/rcon.py "list"       # liest .env
curl -s 127.0.0.1:18799/state        # "inGame":true
```

- **Zuschauen:** Mit dem eigenen Launcher (26.3, Fabric optional) `localhost:25566`
  verbinden. Der Name muss in `AIBRAIN_WHITELIST` stehen.
- **Op werden:** den Namen in `AIBRAIN_OPS` eintragen, dann `offline_users.py` ausführen
  und `docker compose restart mc`.
- **Körper umschalten:** `"body": {"mode": "remote", "url": "http://connector:18799"}` in
  `docker/mc-data/config/aibrain.json` eintragen, dann `docker compose restart mc`. Ab da
  laufen `move_to`, `mine_block`, `place_block` und `get_state` über den Connector.
  Inventar, Crafting und Kampf bleiben beim lokalen Bot (siehe KNOWN_ISSUES #22).
- **Jar-Wechsel:** Die Server-Jar ist eingebunden. Nach `gw . build` folgt
  `docker compose restart mc`. Nie bauen, während der Server von der Jar liest: Das
  liefert eine `ZipException`.

### C. Web-Konsole

```bash
cd web && pnpm install && pnpm dev --port 3100
# Env: AIBRAIN_RCON_HOST, AIBRAIN_RCON_PORT, AIBRAIN_RCON_PASSWORD, optional AIBRAIN_WEB_TOKEN
```

### D. Tests

```bash
./gradlew test                                     # Unit (Java)
scripts/check.sh --quick                           # ruff --select F + Python-Unit-Tests (< 1 s)
scripts/check.sh                                   # zusätzlich ./gradlew build
python3 scripts/live_test.py --scenario selftest   # baut + startet Server + prüft
python3 scripts/lab.py --status                    # Labor-Fortschritt
python3 scripts/lab.py --next                      # nächstes Szenario spielen
python3 scripts/serverlock.py                      # wer hält den Testserver (oder "free")
```

Ein Testserver kann nur von **einem** Prozess benutzt werden. `lab.py`, `survival_test.py`,
`live_test.py`, `tame_test.py` und `blaze_test.py` nehmen dafür automatisch `serverlock.server_lock()`
(`flock`, plattformgleich Linux/macOS); ein zweiter Prozess endet mit Exit 3 und
`server busy: <purpose> (pid …, seit …)`. Nach einem Absturz ist nichts zu löschen — der Kernel gibt
den Lock frei.

### E. Vor jedem automatisierten Lauf: pullen und prüfen

```bash
scripts/sync_repo.sh --branch main   # stash → `git pull --rebase` → stash pop → `check.sh --quick`
```

Der Stundenlabor-Cronjob führt das als Schritt 0 aus. Grund: Läufe auf einem veralteten
Stand „beweisen" Verhalten, das im Repo längst gefixt ist (z. B. der Step-Up-Fix).
Exit 1 bedeutet: falscher Branch, Pull-Konflikt, Stash-Konflikt **oder** `check.sh --quick` rot
(z. B. F821 durch einen textuell sauberen Merge) → Lauf abbrechen, nicht weiterarbeiten.
`--no-check` überspringt nur das Gate, nicht den Pull.

**Hooks einmalig je Clone aktivieren** (regeneriert `docs/PROGRESS.md` nach Merge/Rebase und warnt bei
ruff-Funden):

```bash
git config core.hooksPath .githooks
```

**Entwicklungs-Branches:** vor jedem Push `git fetch && git merge origin/main`, danach `scripts/check.sh`
(voll, inkl. Gradle). `docs/PROGRESS.md` nie von Hand editieren — der Hook bzw. `lab.py --status`
erzeugt sie.

---

## 5. Betriebsfakten dieser Maschine

| Sache | Wert |
|---|---|
| JDK | `/home/kai/.local/jdk-25` (25.0.5.1) |
| Aktiver Testserver | `testserver-survival/` — Port **25566**, RCON **25576**, offline-mode, Whitelist an |
| Weiterer Server | `testserver-via/` — Port **25567** (ViaVersion-Experiment, läuft) |
| Flache Welt | `testserver/` — Port 25565 (derzeit nicht gestartet) |
| Connector-Client | Prozess `KnotClient`, API **127.0.0.1:18799**, ~1,8 GB RSS, `DISPLAY=:99` |
| Xvfb | `:99`, 1280×720×24 |
| Mod-Jar | `build/libs/aibrain-0.1.0.jar` → `testserver-survival/mods/aibrain.jar` |
| Welt/Konfig | `testserver-survival/config/aibrain.json`, `config/aibrain/` (Skills, Memory, Guides, Inventar) |
| API-Keys | `~/.hermes/.env` (`DEEPSEEK_API_KEY` oder `AIBRAIN_API_KEY`) — **nie committen** |
| Web-Admin-Token | `~/.secrets/aibrain-web-admin.txt` — **nie committen** |
| Web-Env (Deploy) | `~/.secrets/aibrain-web.env` — `AIBRAIN_WEB_TOKEN` (operator), `AIBRAIN_WEB_VIEW_TOKEN` (viewer, nur lesen), `AIBRAIN_SESSION_SECRET` (HMAC des Login-Cookies, Tausch = alle abmelden), `AIBRAIN_WEB_ORIGIN` (erlaubte Origins für Cookie-Writes). Rechte `600`; nach Änderung `systemctl restart aibrain-web` |
| RCON-Passwort | in `testserver-survival/server.properties` — **nie committen** |
| Produktion Web | `152.53.237.118:/home/server/aibrain`, Container `aibrain-web`, <https://aibrain.kai.gg> |
| Cron | Hermes-Job `cbe2160c3223` „AIBrain Stundenlabor", stündlich; **Schritt 0 ist `scripts/sync_repo.sh --branch main`** (pull + `check.sh --quick` vor jedem Lauf) |

**Stolperfalle:** Serverstarts ohne `set -a && . ~/.hermes/.env` laufen, aber der Agent
hat keinen API-Key. Immer zuerst die Env laden.

**Repo-Größe:** Ein Clone ist ~138 MB, weil **ältere Commits** die Server-Jars
(`server.jar`, 26 MB, `server-26.3.jar`) enthalten. Seit Commit `fdf1dce` sind
`testserver*/` und `survivalserver/` nicht mehr getrackt (nur noch lokal). Wer die
Historie verkleinern will: `git filter-repo --path testserver-survival --path survivalserver --invert-paths`
und force-pushen — nur mit Zustimmung aller Beteiligten.

---

## 6. Wie man Behauptungen prüft (Projektregel)

Grundsatz: **Eine Agenten-Antwort ist kein Beweis.** Jede Fähigkeit wird unabhängig
gegengeprüft — per RCON, NBT oder Weltzustand.

Bewährte Proben:

```bash
# Blockzustand: nur so ist "air" wirklich air
python3 scripts/rcon.py "fill 216 100 215 216 100 215 minecraft:glass replace minecraft:air"
# -> "Successfully filled 1 block(s)" heißt: war Luft

# Inventar
python3 scripts/rcon.py "data get entity AIBrain Inventory"

# Entities
python3 scripts/rcon.py "execute if entity @e[type=minecraft:zombie,distance=..16] run say found"
```

**Fallen, die schon zu Fehlschlüssen geführt haben** (Details in `docs/LEARNINGS.md`):

- `say` liefert über RCON keine Antwort → taugt nicht als Existenzbeweis.
- `fill … air replace air` ist immer „No blocks were filled" → unbrauchbar als Probe.
- `data get block` funktioniert nur bei Block-Entities.
- Mehrfaches `aibrain spawn` erzeugte Doppelgänger; Inventarabfragen trafen den falschen.
- `--server`/`--port` werden vom 26.3-Client **ignoriert**; `--quickPlayMultiplayer`
  wird stillschweigend verworfen. Auto-Connect macht das Mod.
- Ein einzelner PASS in `state/runs.jsonl` kann veraltet sein — `lab.py --next`
  überspringt bestandene Szenarien.

---

## 7. Wo man weiterliest

| Dokument | Inhalt |
|---|---|
| **[docs/VISION.md](VISION.md)** | Langfristziele und Produktrichtung (Horizont 1–3 Jahre) |
| **[docs/CURRICULUM.md](CURRICULUM.md)** | Lehrplan Spielverständnis S1–S9: Regeln, Zahlen, Prüfungen, Quellen |
| **[docs/TODO.md](TODO.md)** | Priorisierte nächste Aufgaben mit Abnahmekriterien |
| **[docs/MONETIZATION.md](MONETIZATION.md)** | Produktleiter, Preise, Unit Economics, Stream, Rechtsrahmen |
| **[docs/stories/](stories/README.md)** | Umsetzbare Stories je Epic (TOK, BOT, CON, CMP, WEB, AI, OPS) mit Schritten, ACs, Alternativen |
| **[docs/KNOWN_ISSUES.md](KNOWN_ISSUES.md)** | Bekannte Fehler, Ursachen, Workarounds |
| `docs/CAPABILITIES.md` | Fähigkeitsmatrix des Server-Mods |
| `docs/CONNECTOR.md` | Connector-Architektur, API, Prototypen-Bewertung |
| `docs/BACKLOG.md` | Offene und erledigte Probleme (deutsch, chronologisch) |
| `docs/LEARNINGS.md` | Jede Fehlannahme mit Ursache und Fix |
| `docs/PROGRESS.md` | Labor-Szenarien und letzte Läufe — **wird von `lab.py` erzeugt**, nicht manuell editieren |
| `PLAN.md` | Ursprünglicher Plan, Phasen, Abnahmekriterien |
| `web/README.md` | Web-Konsole |

---

## LAN-Server auf dem HTPC (seit 2026-12-08)

Der Projektinhaber spielt direkt mit seinem echten Account (`karottenbunker`); der Server läuft
lokal auf dem HTPC, nicht auf einem Hoster.

| Ding | Wert |
|---|---|
| **Öffentlich** | `mc.kai.gg:25565` — Container `aibrain-mc` auf pils, **Minecraft 26.4** (Protokoll 778) seit 2026-12-09; Via-Stack liegt deaktiviert in `mods-disabled/` (ViaFabric kann noch kein 26.4) → derzeit nur 26.4-Clients (Route per API registriert, `aibrain-mc-route` erneuert sie alle 5 min) |
| Adresse im LAN | `192.168.178.107:25565` (Backup-Instanz auf dem HTPC, `aibrain-lan`) |
| RCON öffentlich | `100.72.111.97:25575` (nur über Tailscale gebunden, nicht im Internet) |
| Web-Konsole (nur Heimnetz) | `http://192.168.178.107:3101/connect` (RCON-Port `25574`) — von außen NICHT erreichbar, dafür die öffentliche URL nutzen |
| Web-Konsole (öffentlich) | `https://aibrain.kai.gg/connect` (Alias `https://play.kai.gg/connect`) — Container `play-proxy` auf pils (Traefik) → HTPC `100.68.37.7:3101`; Token-Header serverseitig, **keine** Basic-Auth (Entscheidung 2026-12-08). Alter Prod-Container `aibrain-web` gestoppt. |
| UI-Stand | ARTEX-Stil (Sidebar, Haarlinien, Geist, Blau-Akzent): `web/src/components/app-shell.tsx`, Tokens in `web/src/app/globals.css` |
| Deploy | `bash scripts/deploy_web.sh` baut nach `web/live/` (Release-Dir, atomarer Swap) und startet `aibrain-web` neu; `bash scripts/smoke_web.sh` prüft API + Stylesheet. Rollen-Presets: `config/aibrain/roles/*.json` (`AIBRAIN_ROLES_DIR`). |
| Modus | `online-mode=true` (Mojang-Login), Whitelist: `karottenbunker` |
| Welt | `lanserver/world`, Seed `blockmate` (gitignored, wie `testserver-survival/`) |
| Dienst (Server) | `aibrain-lan.service` (Java 25, `-Xmx3G`, Restart=on-failure) |
| Dienst (Konsole) | `aibrain-web.service` (Next.js, `PORT=3101`, `HOSTNAME=0.0.0.0`) |
| RCON-Passwort | steht in `lanserver/server.properties` (nicht im Repo) |

```bash
sudo systemctl status aibrain-lan aibrain-web
sudo systemctl restart aibrain-lan     # Welt wird beim Stoppen gespeichert (SIGINT)
tail -f lanserver/logs/latest.log
```

Der Mod wird mit `aibrain spawn AIBrain` gestartet; der Bot ist ein echter `ServerPlayer` und
erscheint in der Spielerliste. Ein Join-Test mit einem echten Mojang-Account ist nur durch den
Inhaber möglich; der TCP-Port antwortet als Minecraft 26.3 (Handshake-Probe).

### 7.1.1 Branch-Disziplin (seit 2026-12-09, verbindlich)

- Ein Arbeitsbranch lebt **maximal 48 h**; vor der ersten Änderung eines Laufs
  `python3 scripts/branch_guard.py sync --branch <name>` (merged `origin/main` und pusht).
- `python3 scripts/branch_guard.py report` zeigt ahead/behind/Alter; `prune --apply` löscht
  vollständig gemergte Branches. Details: `docs/BRANCHING.md`.
- Cron **AIBrain Branch-Hygiene** (täglich 03:10) zieht offene Branches automatisch nach und
  löscht gemergte — die Regel hängt damit nicht an der Disziplin eines einzelnen Laufs.
- Grund: der 26.4-Port lag ~10 h neben `main`; `BotCommands.java` und `HANDOVER.md`
  kollidierten erst beim Merge.

## 7.1 Arbeitsweise seit 2026-12-07: Stories + Stundenlabor

Die Stories in `docs/stories/` sind die **verbindliche Arbeitsliste**. Reihenfolge und
Abhängigkeiten stehen in `docs/stories/README.md`:

1. **Fundament:** OPS-6 (Labor auf `main` stabil), BOT-1 (`shelter-night`), TOK-1
   (Token-/Erfolgsmessung + Benchmark), OPS-1 (reproduzierbare Läufe), OPS-2 (CI).
2. **Token-Diät:** TOK-2 → TOK-3 → TOK-4 → TOK-5 → TOK-7, TOK-6 nur als Experiment,
   TOK-8 wertet laufend in `docs/EXPERIMENTS.md` aus.
3. Danach zwei Körper (CON-2…CON-4), Companion (CMP), Steuerung (WEB), Lernen (AI).

**Leitlinie:** Einfache Dinge (Holz, Erz, Craften, Zurückschlagen) laufen deterministisch
**ohne LLM**; das LLM übersetzt nur den Wunsch und prüft das Ergebnis. Neue Fähigkeiten
werden Makro-Skills, keine neuen LLM-Tools. Ziel: 0 LLM-Calls in der Ausführung einfacher
Aufgaben, ≥ 80 % weniger Tokens bei gleicher Erfolgsquote.

**Der stündliche Cron** (`cbe2160c3223`, „AIBrain Story-Labor") arbeitet genau eine Story
pro Lauf:

1. `bash scripts/sync_repo.sh` — Pflicht als Schritt 0; Exit 1 = Konflikt → Lauf abbrechen.
2. Docs lesen (HANDOVER, stories/README, TODO, KNOWN_ISSUES, LEARNINGS).
3. Nächste Story umsetzen, live prüfen (RCON/NBT/Weltzustand), **eine Ursache pro Fix**.
4. Story-Status in der Story-Datei **und** im Index setzen; LEARNINGS/CAPABILITIES/
   KNOWN_ISSUES/HANDOVER aktualisieren.
5. Commit/Push als `kaiffeetasse <qyp@web.de>`, vorher `git fetch` + `origin/main` mergen;
   kein Force-Push.

Ein zweiter Rechner (Mac) kann stündlich auf `main` pushen — deshalb der Pull vor jedem
Lauf und der Merge vor jedem Push. Offene Entscheidungen aus `docs/stories/README.md`
trifft der Cron nicht selbst; er nimmt die Empfehlung der Story oder überspringt sie.

### Autonomie-Regeln (seit 2026-12-07, abends)

Der Cron ist **Entwickler, nicht Berichterstatter**. Diese Sätze stehen bewusst hier,
weil ein Lauf sonst mit „ruff fehlt / Server war aus / Schritte offen" endet:

- **Fehlende Werkzeuge selbst installieren** (`uv tool install ruff`, apt, …) und
  Version prüfen. „Fehlt mir X" ist eine Aufgabe, kein Ergebnis.
- **Server selbst starten**: `docker compose up -d mc`, warten bis RCON 25576 antwortet,
  Spiel-Prüfung fahren, danach die Story weiterführen.
- **Blocker unter 10 Minuten selbst lösen** (Tool, Port, Container, Log, Config, Test).
- **Story vollständig abarbeiten** (alle Schritte + ACs). Zu groß? So weit wie möglich,
  präziser Fortsetzungspunkt in der Story-Datei; der nächste Lauf macht dort weiter.
- **Nicht aus Token-Sparsamkeit stoppen.** Nur HTTP 402, nicht beschaffbare Zugangsdaten
  oder ausdrücklich dem Inhaber vorbehaltene Entscheidungen beenden den Lauf — dann
  dokumentieren und die nächste Story beginnen.
- **Zwei Cron-Tracks, ein Lock:** Kern (`cbe2160c3223`, alle 30 min) und Produkt
  (`5d49ffcd3718`, :15/:45) teilen sich `state/cron.lock` ueber `scripts/cron_lock.py`
  (`acquire --track core|product`; Exit 3 => sofort `[SILENT]`). TTL 45 min, Release am Ende.
- **Checkpoint ist Pflicht, auch ohne AC-Beweis.** „Kein halbfertiger Mischstand" heißt:
  kompilierend, getestet, dokumentiert — **nicht**: uncommittet liegen lassen. Ein Lauf,
  der ohne Push endet, gilt als nicht abgeliefert (Vorfall 16:16 am 2026-12-08).
- `ruff` ist installiert (`~/.local/bin/ruff`, 0.17.6); `ruff check --select F scripts/`
  ist sauber und gehört vor jeden Commit.
- **Branch-Schutz: entschieden am 2026-12-07 — keiner.** `main` bleibt ungeschützt,
  Cron und Entwickler pushen direkt, aber nur nach `git fetch` + `git merge origin/main`
  und grünem `scripts/check.sh --quick`. Feature-Branches sind optional für größere
  Umbauten, kein PR-Zwang.

---

## 8. Drei konkrete erste Aufgaben

1. **Labor aktuell halten:** alle 11 Szenarien grün (`python3 scripts/lab.py --status`); bei einem
   Rückfall zuerst `state/runs.jsonl` und den Logabschnitt des Laufs lesen. Der oberste offene
   Backlog-Punkt ist derzeit BACKLOG 29 (Angel-Biss an der Oberfläche; die Wurfvektor-Hypothese ist
   widerlegt, die Instrumentierung läuft — nächster Schritt ist der Trennversuch Wassertiefe gegen
   Bot-im-Wasser, siehe Backlog).
2. **Survival-Lauf als Regressionstest** nach größeren Änderungen:
   `scripts/survival_test.py` (Lauf 9 bestand 7/7) — Ergebnis in `state/runs.jsonl` (`survival-full`).
3. **Connector als Körper für den Agenten**: Die Tools des Server-Mods (`move_to`,
   `mine_block`, …) sollen optional an die Connector-HTTP-API proxyen — dann kann
   derselbe Agent auf fremden Servern spielen (TODO P0-3).
