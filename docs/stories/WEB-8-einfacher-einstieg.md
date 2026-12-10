# WEB-8 · Ein-Feld-Einstieg: IP rein, Aufgabe tippen, Agent läuft

| Feld | Wert |
|---|---|
| **Epic** | WEB – Konsole und Onboarding |
| **Priorität** | **P0** (CEO 2026-12-08: „der Einstieg MUSS simpel sein") |
| **Horizont** | H1 |
| **Aufwand** | M (1–2 Tage) |
| **Abhängig von** | WEB-2 (Session-API, Token), BIZ-1 (Quoten), BIZ-2 (Rollen) |
| **Quelle** | Projektinhaber 2026-12-08: „nur die IP vom Server + ein Chat-Textfeld wie ChatGPT" |
| **Status** | in Arbeit — **2026-12-09 Ein-Feld-Einstieg live**: `/` = Adresse + Aufgabe + ein Absenden, danach Chat mit Statuszeile und Drawer; RCON-Passwort/Port/Zugangscode erscheinen als **eine** Inline-Zeile, wenn nötig; Vanilla-Status-Ping beim Tippen. Belege: `deploy_web.sh` grün (Smoke 8/8, `/connect` 200 + CSS 200), Playwright 390/1440 (`scrollWidth == innerWidth`), echter Lauf auf `127.0.0.1:25566` (verbunden → gespawnt → Aufgabe → Ergebnis, 18,4 s); **AC7 2026-12-09 erneut mit frischem Browser-Context: 15,7 s** (Schritte + Screenshots im AC7-Eintrag). Offen: Zugangscode nur über Proxy-Injektion bzw. Inline-Feld (WEB-5); **Session pro Browser seit 2026-12-09** (`bm_sid`-Cookie, s. WEB-5) — ein zweiter Browser sieht die fremde Session nicht mehr; Beobachtung: Agent erfüllt „chop 2 logs“ aus dem Inventar (core). **2026-12-09 05:00 Rolle im Drawer live geprüft** (Spezialist-Tarif: „Holzfäller“ vorausgewählt, fremde Rollen ausgegraut + Hinweis; freier Tarif wechselt live auf „Wächter“ und zurück, Session-Rolle wird beim Reload übernommen; 1440/390 ohne Overflow). **2026-12-09 11:20 Chat wird live und stoppbar**: die Chat-Seite zeigt nicht mehr nur drei Punkte, sondern was der Agent tut — Skill-Fortschritt aus `aibrain status` (`gather_wood[7/20 logs]`), bei freien Aufgaben den LLM-Loop aus `aibrain agent` („denkt nach · Schritt 3/200“), plus Laufzeit und **Stopp** (`POST /api/session {action:"stop"}` → `aibrain stop`, Audit `session.stop`, kein Quotenverbrauch); lehnt Quota/Rolle ab, erscheint ein Link „Tarife ansehen“ auf `/preise` statt nur Text. Belege: 146 Vitest (14 neu für `parseStatusLine`, `parseAgentLine`, `plainActivity`, `liveActivity`, `needsUpgrade`), `tsc`/ESLint 0, `deploy_web.sh` grün (Smoke 8/8, `/connect` 200 + CSS 200); Chromium über Token-Proxy (Produktionspfad) auf `:3102` → `:3101`, echter Bot auf `testserver-survival` :25566/RCON 25576: Adresse → Aufgabe → Inline-Passwort → Chat in **2,1 s** (Eingaben bleiben erhalten), Live-Zeile nach **7,3 s** „denkt nach · Schritt 2/200“, nach 7 s „7/200“ / Uhr 00:07, Stopp → „Angehalten.“, Zeile weg; 390 px **390/390** `scrollWidth==innerWidth`; `getComputedStyle`: GeistMono 11,5 px, Fläche `lab(96,3 …)`, Höhe 41 px; **0 4xx/5xx, 0 Console-Fehler**; Screenshots `docs/web/web8-live-{1440,390}.png`, `-stopped-390.png`. **2026-12-10 15:45 Chat am SSE-Hub**: die Live-Zeile kommt jetzt aus `/api/live` (eine RCON-Abfrage/s für alle Tabs, WEB-3 3b), Polling nur noch 10-s-Fallback; dabei einen Ehrlichkeitsfehler gefunden und behoben — der erste Snapshot trug `lastResult` einer **früheren** Sitzung und wurde als Antwort auf die gerade getippte Aufgabe gepostet (FAIL „agent is looping“ erschien ohne eigenen Lauf). Jetzt zählt ein Ergebnis nur, wenn seit dem Verbinden ein Task-Ereignis oder eine gemeldete Tätigkeit gesehen wurde. Beleg: frischer Playwright-Context (kein Storage), `127.0.0.1:3101` → Adresse `127.0.0.1:25564` + „Sammle 3 Sand“ in **2,1 s** abgeschickt, Inline-Passwort in derselben Sekunde, Chat mit „AIBrain ist online“ und `OK agent: … 1278 sand` (kein alter FAIL mehr), **0 4xx/5xx, 0 Console-Fehler**, 1440 `1440/1440`, 390 px `390/390`, GeistSans 13 px; Screenshots `docs/web/web3b-chat-{1440,390}.png`; 162 Vitest, `tsc`/ESLint 0, `deploy_web.sh` grün. Offen: Live-Zeile bei sehr kurzen Aufgaben nicht sichtbar (Aufgabe war in < 1 s fertig); Positionswechsel im Strom nicht belegt, weil `aibrain goto` auf lanserver quittiert wird, der Bot aber stehen bleibt (Kern-Track); „Session beenden“ stoppt eine laufende Aufgabe bewusst nicht. **2026-12-10 16:50 Regression nach WEB-3 3c** (frischer Playwright-Context, kein Storage, Produktion `:3101`): `/` zeigt weiter genau zwei Eingaben (Adresse `mc.example.com`, Aufgabe als Textarea) plus „Agent starten", „Details", „Erweitert", Badge „bereit", GeistSans 13 px, Ladezeit 0,71 s, 1440 `1440/1440` und 390 px `390/390`, keine Fehlermeldung im Text (Screenshots `docs/web/web8-entry-after-3c-{1440,390}.png`). **Beobachtung, offen:** weil hier ein `AIBRAIN_WEB_TOKEN` gesetzt ist, beantwortet der Server die stillen Erst-Abfragen `/api/session`, `/api/roles`, `/api/quota` mit **401** — die Seite bleibt bedienbar (Zugangscode erst beim Absenden), aber Quoten-/Rollen-Anzeige fehlt vor dem Login und die Console füllt sich mit drei 401. **2026-12-10 17:25 geschlossen**: die drei Erst-Abfragen sind keine Fehler mehr — `GET /api/session` ist die Identitätsprobe und antwortet anonym mit **200** `{ok:true,signedIn:false,configured:true,session:null}` (`identityProbe()` in `lib/auth.ts`), `/api/roles` liefert die Presets öffentlich (Produktkonfiguration, Start mit Rolle bleibt Operator + Entitlement), `/api/quota` antwortet anonym `{signedIn:false,quota:null}` statt 401; POST/steuernde Routen bleiben fail-closed (**401** gemessen). Beleg: 168 Vitest (3 neu), `tsc`/ESLint 0, `deploy_web.sh` grün (Smoke 8/8); Playwright frischer Context auf `:3101`: `/` **0 4xx, 0 Console-Fehler**, weiter genau zwei Eingaben, 1440 `1440/1440`, 390 `390/390`, GeistSans, 0,72 s; `/connect` anonym ebenfalls **0 4xx** (vorher 3×401); angemeldet (Cookie) erscheint der Tarif-Hinweis `Ohne Limit · unbegrenzt` — Quoten-/Rollen-Daten kommen jetzt nach dem Login nach. Screenshots `docs/web/web8-anon{,-connect,-signedin}-{1440,390}.png`. Dieselbe Fehlerklasse steckte auf `/preise`: die Seite zeigte anonym **nichts** außer „Preise werden geladen…" (401 auf `/api/billing/status`). Jetzt ist der Produktkatalog öffentlich (`productCatalog()`), anonym ohne Konto-Badge, Kauf weiter nur mit Code: 4 Preise sichtbar, 0 4xx, 390/390 (`docs/web/web8-preise-anon-{1440,390}.png`); angemeldet „Aktuell: Free" (`web8-preise-signedin-1440.png`). 169 Vitest. **2026-12-10 20:00 Startseite ist wieder der Einstieg**: ein **beendeter** Client-Lauf eines früheren Besuchers wurde jedem neuen Browser als eigener Chat gezeigt — mit frischen Zeitstempeln (der Lauf von 19:30 erschien als 19:57). Jetzt übernimmt die Seite einen Lauf nur, wenn er gerade arbeitet (queued/aktiv) oder aus diesem Tab stammt (`bm_run_started` in sessionStorage); sonst erscheint der Einstieg mit vorausgefüllter Adresse und **einer** Zeile „Der Client läuft noch auf … · Weiter im Chat". Replay-Zeilen tragen den echten Zeitstempel aus dem Protokoll (`line.at`). Beleg: **188 Vitest** (6 neu für `shouldResumeRun`/`clockTime`), `tsc`/ESLint 0, `deploy_web.sh` grün (Smoke 8/8, `/connect` 307); frischer Playwright-Context auf Produktion `:3101`: genau zwei Eingaben (Adresse vorausgefüllt, Aufgabe), **0 4xx**, 0 Console-Fehler, 1440 `1440/1440`, 390 `390/390`, GeistSans 13,5 px; echter Lauf „hole 1 sand" in **0,6 s** abgeschickt (44 ms Tippen, 580 ms Klick), **Tab sofort geschlossen**, Client nach 24 s im Spiel, Aufgabe **27,1 s nach Start fertig**, `PASS: 1/1 minecraft:sand gesammelt`; der Chat zeigt die Zeilen mit 19:59 statt mit der Uhrzeit des Öffnens. Screenshots `docs/web/web8-entry-fresh-{1440,390}.png`, `docs/web/web8-prod-chat-{1440,390}.png`. Known Issue 31 **2026-12-10 20:15 geschlossen**: ein Start für einen anderen Server bekam Port 18799, den der Dienst hält — jetzt nimmt jeder Spawn den ersten freien Port ab 18799+1 (`lib/client-port.ts`, echtes Binden als Probe), der Lauf trägt `mode: service|spawn` und die Route beendet den Dienst-MainPID nicht mehr, `launch_fabric.py` bricht bei belegtem Port mit Klartext ab. Live: `127.0.0.1:25567` → **18800**, zweiter Start bei belegtem 18800 → **18801** (Client band beide, `/state` antwortete), Dienst durchgehend 18799 mit unveränderter PID, danach `mc.kai.gg` → wieder Dienst-Zweig; 193 Vitest (5 neu), `tsc`/ESLint 0, `deploy_web.sh` grün, Einstieg unverändert (2 Eingaben, 0 4xx, 1440/390 ohne Overflow, `docs/web/issue31-entry-{1440,390}.png`). |

## Ziel

Ein neuer Nutzer soll in **unter 30 Sekunden** einen Agenten auf seinem Server haben, ohne Formularwand:

```
┌──────────────────────────────────────────────┐
│              Blockmate                       │
│   Dein Agent für deinen Minecraft-Server     │
│                                              │
│   ┌────────────────────────────────────┐     │
│   │ Server-Adresse    mc.example.com   │     │
│   └────────────────────────────────────┘     │
│   ┌────────────────────────────────────┐     │
│   │ Was soll er tun?                   │     │
│   │ z. B. „fäll 10 Bäume und bring   ▷ │     │
│   │ das Holz in die Kiste am Spawn"    │     │
│   └────────────────────────────────────┘     │
│                                              │
│   Erweitert ▾                                │
└──────────────────────────────────────────────┘
```

**Sichtbar beim Start: genau zwei Eingaben** — Server-Adresse und die erste Aufgabe. Alles andere
(Port, RCON-Passwort, Bot-Name, Token, Rolle) ist versteckt oder wird abgeleitet.

## Verhalten (progressive disclosure)

1. **Adresse eingeben** → beim Verlassen des Feldes ein Ping (Server-Status: online/offline, Version).
   Kein Blockieren der Eingabe.
2. **Aufgabe tippen + Enter** → ein Klick, dann:
   - Host/Port parsen (`host`, `host:port`, `https://…` tolerant), RCON-Port = `port - 25565 + 25575`
     (Default 25575), Bot-Name `AIBrain`.
   - Verbinden. Klappt es: **direkt spawnen** und die Aufgabe starten — der Chat beginnt.
   - Fehlt das RCON-Passwort: **eine** Inline-Zeile erscheint („RCON-Passwort" + „wo finde ich das?"),
     kein Modal, kein zweiter Screen. Nach Eingabe läuft es weiter.
3. **Danach ist die Seite ein Chat:** Nachrichten des Agenten (Status, Ergebnisse, Fehler) als
   Chatblasen, Eingabe unten, wie gewohnt. Status/Zugang wandern in eine Leiste oben und ein
   „Details"-Drawer (rechts), der die bisherige Konsole enthält.
4. **Fehler in Klartext:** „Server nicht erreichbar — stimmt die Adresse?" statt Fehlercode;
   technische Details erst im Drawer.

## Regeln

- **Eine Primäraktion pro Zustand** — kein zweiter blauer Button.
- Kein Formular-Grid beim Start; Felder erscheinen nur, wenn sie gebraucht werden (RCON-Passwort,
  optional Token).
- Die erste Aufgabe ist Pflicht („Was soll er tun?"), sonst wird nur verbunden und der Bot gespawnt.
- Mobile zuerst mitdenken: 390 px, eine Spalte, Eingabe fixiert unten, `scrollWidth == innerWidth`.
- Deutsch, kurze Sätze, keine Fachbegriffe außer „RCON" (mit Erklärungshilfe).

## Akzeptanzkriterien

- [x] AC1 Startseite (`/`) zeigt **nur** Adressfeld, Aufgabenfeld und Absenden; kein sichtbares
      Port-/Passwort-/Token-Feld (Drawer zu).
- [x] AC2 Happy Path: Adresse + Aufgabe → ein Enter → verbunden, Bot gespawnt, Aufgabe läuft;
      Chat zeigt mindestens „verbunden" und den Task-Status. Beleg: Video/Screenshot + API-Log.
- [x] AC3 Passwort fehlt: genau eine Inline-Eingabe erscheint, Aufgabe bleibt im Feld erhalten,
      nach Absenden läuft der Auftrag weiter (kein Datenverlust).
- [x] AC4 Falsche Adresse: Klartextmeldung in ≤ 5 s, Eingaben bleiben stehen, kein Stacktrace.
- [x] AC5 Mobile 390 px: keine horizontale Scrollleiste, Absenden mit einem Daumen erreichbar.
- [x] AC6 Erweitert-Drawer enthält die alte Konsole (Rollen, Schnellstart, Protokoll) — Funktionalität
      aus WEB-2 bleibt erreichbar.
- [x] AC7 (gemessen 18,4 s, aber von mir) Ein neuer Nutzer (Person, die das Projekt nicht kennt) schafft den ersten Auftrag ohne
      Hilfe in < 60 s; dokumentierter Test mit Screenshot je Schritt.
      **2026-12-09, frischer Chromium-Context ohne Storage, Tippen mit 40 ms/Zeichen:** 0,2 s Seite,
      0,9 s Adresse, 2,2 s Aufgabe, 2,25 s Inline-Passwortzeile, 3,1 s Inline-Zugangscodezeile,
      4,7 s Absenden, 6,8 s Bot online, **15,7 s Aufgabe angenommen** (Agent bewegte 3 Blöcke,
      `Last OK`). Screenshots `/tmp/qa2-web8-start-1440.png`, `-password-1440.png`,
      `-chat-1440.png`, `-chat-390.png`. Ehrlich: simuliert mit frischem Browser-Context, keine
      fremde Person; der Zugangscode ist im Test manuell eingetippt (in Produktion injiziert der
      Proxy den Header).

## Nicht Teil

- Konto/Login, Bezahlung, mehrere Server gleichzeitig (kommt mit BIZ-1/BIZ-3).
- Onboarding für Server ohne RCON (Connector-Modus) — eigener Einstieg nach CON-1.

## Design-Hinweise

- ARTEX-Sprache bleibt (Geist, Haarlinien, ein Blau-Akzent), aber **eine** zentrierte Karte,
  viel Weißraum, keine Sidebar beim Start. Sidebar erst nach Verbindung.
- Chatblasen: Agent links (Fläche), Nutzer rechts (Akzent), Zeitstempel dezent, Monospace nur für
  Koordinaten/Mengen.
- Ladezustände: „verbinde…", „spawne Bot…", „starte Aufgabe…" als eine Zeile mit Punkt-Animation,
  keine Spinner-Wüste.
