# UX-4 · Zweite Aufgabe: Warteschlange statt „belegt"

| Feld | Wert |
|---|---|
| **Epic** | UX – Einstieg und Bedienung |
| **Priorität** | P1 (Tester-Blocker C2/C3 aus `docs/USABILITY-BACKLOG.md`) |
| **Horizont** | H2 |
| **Aufwand** | S–M |
| **Abhängig von** | WEB-8 (Ein-Feld-Einstieg), CON-3 (Client-Agent) |
| **Quelle** | Usability-Test 2026-12-10, Befund C2 („zweite Aufgabe: nur *Der Agent ist belegt*") |
| **Status** | **fertig 2026-12-10** — Warteschlange am Lauf (`client-run.json`, max. 5, FIFO), `POST /api/agent/task` antwortet **202** `{queued:true,position}`, der Web-Prozess startet die nächste Aufgabe selbst (Aufgaben-Ende **und** 2-s-Takt, also auch bei geschlossenem Tab); „Stopp" leert die Warteschlange; Chat zeigt „In der Warteschlange (Platz 1)" und die Zeile „Nächste Aufgabe wartet: …", beim Start „Jetzt dran: …" aus dem Log (`[queue] startet: …`). Belege: 199 Vitest (6 neu `task-queue.test.ts`), `tsc`/ESLint 0, `deploy_web.sh` grün (Smoke 8/8, `/connect` 307); live: zwei Aufgaben per curl → erste `hole 2 sand` 21:59:41 fertig, **in derselben Sekunde** `[queue] startet: hole 1 dirt` (Exit-Handler, kein Poll), zweite Aufgabe `PASS: 3/1 minecraft:dirt` 22:01:48; Playwright frischer Context `:3101`: Einstieg → Chat 0,8 s, zweite Aufgabe → Zeile + Strip, **0 4xx/5xx, 0 Console-Fehler**, 1440/390 ohne Overflow (390 `390/390`), GeistSans 11 px, „Jetzt dran: hole 1 dirt" nach 30 s; Screenshots `docs/web/ux4-queue-{1440,390}.png`, `ux4-queue-started-1440.png`. **2026-12-10 23:20 C3/C5/K5 geschlossen** (Code lag schon auf `main`, hier nachgetragen): `plainResult`/`plainItems`/`plainDisconnect` in `web/src/lib/entry.ts` übersetzen Abschluss, JSON, Item-IDs und Abbrüche in Klartext — Chat zeigt eine Zeile „Geschafft · 2 von 2 Sand gesammelt.“ bzw. „Nicht geschafft · 1 von 3 Sand gesammelt.“; `[agent] final:` + `PASS:` werden zu **einer** Blase; „Angehalten.“ bleibt eigenständig. `/api/roles` sagt bei fehlenden Presets „Die Rollen-Presets fehlen auf diesem Server. Der Betreiber muss die Installation prüfen.“ (503, Pfad nur im Log), `/api/insights` analog „runs_unavailable“. Belege: 204 Vitest (5 neu, u. a. „kein `minecraft:` / kein Raw-JSON“), `tsc`/ESLint 0; isolierte Instanz 1440/390 mit je genau einer Abschlusszeile, 0 4xx, 0 Console-Fehler; Backlog C3/C5/K5 ✅. Offen: 502 unter Last (UX-7). |

## User Story
Als Serverbesitzer möchte ich eine zweite Aufgabe tippen können, während der Agent noch arbeitet,
damit ich nicht warten muss und mein Text nicht verloren geht.

## Ausgangslage (Ist-Zustand)
`POST /api/agent/task` (`web/src/app/api/agent/task/route.ts`) antwortete auf eine Aufgabe während
eines Laufs mit **409** `task_running` („Ich arbeite noch an der letzten Aufgabe."). Die Oberfläche
stellte den Text wieder ins Feld; der Nutzer musste selbst merken, wann er wieder senden darf.
Für den Mod-Pfad gab es die Warteschlange des Mods (`/api/queue`), für den Client-Agenten nicht.

## Ziel (Soll-Zustand)
Eine zweite (bis fünfte) Aufgabe während eines Laufs wird angenommen und startet von selbst, sobald
der Agent frei ist — auch wenn der Browser-Tab längst zu ist. „Stopp" heißt: alles anhalten.

## Umsetzung
1. `web/src/lib/task-queue.ts`: reine Helfer `enqueue` (FIFO, Deckel 5), `shift`, `queueLabel`.
2. `web/src/lib/agent-run.ts`: `ClientRun.queue: QueuedTask[]` (in `data/client-run.json`),
   `queueTask(text)`, `pumpQueue()` — startet die nächste Aufgabe, wenn der Client `PLAY` meldet und
   kein Aufgaben-Prozess lebt; Selbstheilung für „queued"/„running" ohne Prozess; Takt alle 2 s
   (`unref`, abschaltbar über `AIBRAIN_QUEUE_PUMP=off`) und Aufruf im Exit-Handler des Aufgaben-Prozesses.
3. `POST /api/agent/task`: bei laufender Aufgabe oder Client noch nicht im Spiel → **202**
   `{ok:true, queued:true, position}`; voll → **409** `queue_full`; Audit-Ergebnis `queued`.
4. `GET /api/agent/status`: ruft `pumpQueue()`, liefert `queue: string[]` mit.
5. `POST /api/agent/stop` (`target:"task"`): leert die Warteschlange, Antwort `{cleared:n}`.
6. `web/src/lib/entry.ts`: `[queue] startet: <text>` → Chatzeile „Jetzt dran: <text>".
7. `web/src/app/entry-client.tsx`: 202 → Chatzeile „In der Warteschlange (Platz n)", Streifen
   „Nächste Aufgabe wartet: …" über der Eingabe (aus dem Status, also reload-fest).

## Akzeptanzkriterien
- [x] AC1 Zweite Aufgabe während eines Laufs wird mit **202** angenommen (nicht 409) und nennt den Platz.
- [x] AC2 Sie startet nach dem Ende der ersten **ohne** offenen Browser (Exit-Handler bzw. 2-s-Takt).
- [x] AC3 Der Chat zeigt sie als wartend und beim Start als „Jetzt dran: …"; nach Reload bleibt die Anzeige.
- [x] AC4 Höchstens 5 Aufgaben; die sechste wird mit Klartext abgelehnt (409 `queue_full`).
- [x] AC5 „Stopp" beendet die laufende Aufgabe **und** leert die Warteschlange (`cleared` in der Antwort).
- [x] AC6 Keine Regression: 199 Vitest, `tsc`/ESLint 0, `/connect` 307, 0 4xx im Einstieg, 390 px ohne Overflow.

## Testplan
- **Unit:** `web/src/lib/__tests__/task-queue.test.ts` (Reihenfolge, Deckel, Unveränderlichkeit, Labels).
- **Live:** zwei Aufgaben per `curl` auf `:3101` gegen einen echten Client (`127.0.0.1:25567`), Start im
  Aufgaben-Log `[queue] startet: …`; UI-Weg mit Playwright frischem Context (Screenshots 1440/390).
