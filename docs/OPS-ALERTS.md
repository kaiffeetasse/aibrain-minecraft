## 2026-12-10 22:30 — Lock-Leck (3. Mal in einer Stunde), Kern-Track blockiert

- `state/cron.lock`: pid 1503319, `track: product`, gestartet 22:10:54; `ps -p 1503319` → leer.
- `cron_lock.py status` → `{"locked":true,"stale":false,...}` mit Default-TTL 2700 → frei erst 22:55:54.
- Folge: Kern-Track 22:25:55 `last_run_silent: true` (Exit 3, kein Lauf); Produkt-Track 22:30 ebenfalls blockiert.
- Muster seit 21:31 (core), 21:50 (product), 22:10 (product): Run endet, `release` im Fehler-/Abbruchpfad fehlt.
- Abhilfe in diesem Lauf: Lock per `acquire --ttl 600` übernommen (Alter 20 min > TTL) und wieder freigegeben.
- Fix nötig: `release` als finally/Trap in beiden Track-Prompts bzw. `stale()` zusätzlich pid-Liveness prüfen.

## 2026-12-10 23:30 — Lock-Leck (4. + 5. Fall), auch nach erfolgreichem Kern-Lauf

- 4. Fall (22:46, im 23:00-Lauf freigegeben): `track: core`, pid 1570506, Run 22:46:48–22:54:15 `completed`/`ok`, kein `release`.
- 5. Fall (23:14): `state/cron.lock` = `{"pid":1624291,"track":"core","started":1796940893.49}` (=23:14:53); `executions.db` → `cbe2160c3223 completed 23:14:48 → 23:25:27`, `last_status: ok`, `status` → `{"locked":true,"stale":false,"age_s":963}`; `ps -p 1624291` leer, kein Prozess mit Repo-cwd aus dem Kern-Track.
- Wirkung: hätte den Kern-Lauf 23:45 per Exit 3 blockiert (TTL 2700 → frei erst 23:59). Freigegeben (`{"released": true}` → `{"locked": false}`).
- Muster: Leck tritt auch im Erfolgspfad auf, nicht nur bei Abbruch — `release` fehlt am Laufende. Fix weiterhin offen: `release` als Trap/finally im Track-Prompt; `stale()` sollte abgeschlossene Runs (executions.db) statt pid prüfen.
