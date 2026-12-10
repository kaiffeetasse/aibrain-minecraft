## 2026-12-10 22:30 — Lock-Leck (3. Mal in einer Stunde), Kern-Track blockiert

- `state/cron.lock`: pid 1503319, `track: product`, gestartet 22:10:54; `ps -p 1503319` → leer.
- `cron_lock.py status` → `{"locked":true,"stale":false,...}` mit Default-TTL 2700 → frei erst 22:55:54.
- Folge: Kern-Track 22:25:55 `last_run_silent: true` (Exit 3, kein Lauf); Produkt-Track 22:30 ebenfalls blockiert.
- Muster seit 21:31 (core), 21:50 (product), 22:10 (product): Run endet, `release` im Fehler-/Abbruchpfad fehlt.
- Abhilfe in diesem Lauf: Lock per `acquire --ttl 600` übernommen (Alter 20 min > TTL) und wieder freigegeben.
- Fix nötig: `release` als finally/Trap in beiden Track-Prompts bzw. `stale()` zusätzlich pid-Liveness prüfen.
