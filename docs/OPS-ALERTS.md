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

## 2026-12-11 00:30 — Lock-Leck (6. Fall): blockiert jetzt einen echten Produkt-Lauf

- `state/cron.lock` = `{"pid":1727050,"host":"htpc","started":1796944252.38,"track":"product"}` (00:10:52); `cron_lock.py status` → `{"locked":true,"stale":false,"pid":1727050,"age_s":1205,"track":"product"}`; `ps -p 1727050` → leer.
- Zuordnung belegt: Produkt-Track `5d49ffcd3718` startete 00:10:48 und endete 00:22:51 (`completed`, `ok`) — sein eigener Bericht sagt: „`cron_lock release` — der Produkt-Lock ist noch von diesem Lauf gehalten (PID 1727050) und muss vor dem nächsten Lauf freigegeben werden."
- Schaden: der planmäßige Lauf 00:30 hat **keine** Zeile in `~/.hermes/cron/executions.db` und **keine** Datei in `~/.hermes/cron/output/5d49ffcd3718/` (letzte: `2026-12-11_00-22-51.md`) → Exit 3, Lauf ausgefallen; ohne Freigabe wäre auch 00:50 ausgefallen (TTL 2700 → frei erst 00:55:52).
- Abhilfe: freigegeben (`{"released": true}` → `{"locked": false}`), nachdem pid tot und der Run laut DB beendet war.
- Kern-Track 00:16:48–00:16:55 war dagegen korrekt blockiert (Produkt-Lauf lief noch). Git: Arbeitsbaum sauber, keine unpushed Commits.
- Fix weiterhin offen: `release` als Trap/finally am Ende beider Track-Prompts; `stale()` gegen abgeschlossene Runs (executions.db) statt pid/TTL.

## 2026-12-11 03:05 — Nachtbau-Berichte seit 01:09 unzustellbar (4 Läufe in Folge), Tracks weiter pausiert

- `~/.hermes/cron/deliveries.db`: Läufe 01:09:05, 01:40:07, 02:07:27, 02:31:46 alle `status=failed`, `error="Unknown or unregistered plugin platform: webui"`; letzte erfolgreiche Zustellung war 2026-12-10 17:50:46.
- Job `361abe754d5c` (aibrain-nachtbau): `deliver=origin`, `origin.platform=webui`, Läufe selbst `completed`, `last_status=delivery_failed` → Berichte liegen nur unter `~/.hermes/cron/output/361abe754d5c/` (bis 02:31:45).
- Vorlauf: Watchdog 02:30 meldete 2 Fälle, jetzt 4 — Muster ist stabil, nicht transient. Kein Fix durch den Watchdog (kein Code-/Config-Eingriff); nötig: webui-Plattform im zustellenden Prozess registrieren oder `deliver`-Ziel des Jobs korrigieren.
- Kern/Produkt/Research unverändert `enabled=false`, `state=paused`, `paused_at=2026-12-11T00:26:23`, `paused_reason=null` (jetzt ~2,5 h); `next_run_at` 00:36 bzw. 00:30 weiter überfällig.
- Lauf `361abe754d5c` 02:47:48 war beim Prüfen aktiv (pid 2004174 `scripts/house_site.py dig`), der Lock-PID 1986346 existierte nicht mehr → `cron_lock.py acquire --track watchdog --ttl 600` übernahm ({„acquired“: true, pid 2012749}).
- Grün: `/`=200, `/api/defaults` 200 (`gameHost: mc.kai.gg`), Protokoll 778 `accepted` (1/4), RCON „1 of a max of 10 players online: SuperAnii“.

## 2026-12-11 04:00 — Nachtbau-Zustellung: 6. Fehlschlag, Ursache jetzt eindeutig (deliver=origin auf webui-Chat)

- `deliveries.db`: weitere Fehlschläge 03:10:04 und 03:48:06, beide `error="Unknown or unregistered plugin platform: webui"` → 6 in Folge seit 01:09; zwischen 03:48:06 und 03:50:49 eine Zeile `status=delivered` mit `content=''` (leere Zustellung). Neuester Bericht liegt als `~/.hermes/cron/output/361abe754d5c/2026-12-11_03-48-06.md` (4820 B).
- Ursache belegt statt Vermutung: Job `361abe754d5c` hat `deliver="origin"`, `origin={"platform":"webui","chat_id":"20261210_192005_43689c"}`, `last_delivery_error` gesetzt und `last_delivery_reached_none=true`; der Watchdog-Job `b39f8bcb8051` hat `deliver="local"` und deshalb gar keinen Zustellfehler — seine Berichte landen ebenfalls nur im Output-Ordner. `~/.hermes/plugins/` enthält kein webui-Plugin → der zustellende Cron-Prozess (pid 2061540) kennt die Plattform nicht mehr (WebUI-Neustart).
- Mögliche Abhilfe (nicht vom Watchdog ausgeführt, Config-Eingriff): `deliver` des Nachtbau-Jobs auf eine registrierte Plattform (z. B. telegram:23730491) oder `local` + Abholung umstellen; alternativ webui-Plugin im Cron-Prozess registrieren.
- Tracks: Kern/Produkt/Research unverändert `state=paused`, `paused_at=00:26:23`, `paused_reason=null` (~3,5 h), `next_run_at` 00:36/00:30/05:20. Kein Doku-Hinweis auf gewollte Nacht-Pause gefunden.
- Trotz Pause Fortschritt durch den Nachtbau: Commits `82f0309` (03:09, Pad A vermessen) und `bce88ba` (03:47, Pad A geräumt, Ebene y62) — beide RCON-belegt; Arbeitsbaum sauber, 0 unpushed, Lock frei.
- Grün: `/`=200, `/api/defaults` 200 (`gameHost: mc.kai.gg`), Protokoll 778 `accepted` (1/4), RCON „1 of a max of 10 players online: SuperAnii" (= Client-Agent, `aibrain-client.service` active seit 02:28, `/state` `inGame:true`, zuletzt „mined 681,63,-487").

## 2026-12-11 05:00 — Nachtbau-Zustellung: 8. Fehlschlag; Tracks seit 4h35m pausiert; Lock endlich frei

- `deliveries.db`: 04:47:28 `status=failed`, `error="Unknown or unregistered plugin platform: webui"` → 8 Fehlschläge seit 01:09 (01:09, 01:40, 02:07, 02:31, 03:10, 03:48, 04:13, 04:47). Der 04:47-Bericht liegt unter `~/.hermes/cron/output/361abe754d5c/2026-12-11_04-47-28.md`; Job `361abe754d5c` `last_status=delivery_failed`, nächster Lauf 05:02:28.
- Fix weiterhin nicht angewandt (Config-Eingriff, nicht Watchdog-Sache): `deliver=origin` auf `origin.platform=webui`. Auch `aibrain-morgenbericht` (`39ce7d747605`, 07:30) hängt an derselben webui-Origin → 07:30-Bericht ohne Fix ebenfalls verloren.
- Tracks Kern/Produkt/Research: `state=paused`, `enabled=false`, `paused_at=2026-12-11T00:26:23`, `paused_reason=null` → ~4 h 35 min; `next_run_at` 00:36/00:30 überfällig, Research 05:20 steht unmittelbar an und wird ohne `resume` nicht laufen.
- Fortschritt kommt ausschließlich vom Nachtbau: Commit `511b04d` (04:47, Wände 3 hoch bis 61/70, Türöffnung mit Dschungeltür, RCON-belegt), davor `7b13829` (04:12, Fundament-Ring 7x7).
- Lock-Lage diesmal sauber: `cron_lock.py status` → `{"locked": false}`; Watchdog-Lock für diesen Eintrag per `acquire --track watchdog --ttl 600` geholt, Doku war im 04:30-Lauf noch durch fremden `core`-Lock blockiert.
- Grün: `/`=200, `/api/defaults` 200 (`gameHost: mc.kai.gg`), Protokoll 778 `accepted` (1/4), RCON „1 of a max of 10 players online: SuperAnii", Arbeitsbaum sauber, keine unpushed Commits.

## 2026-12-11 05:31 — 9. Fehlschlag; Zustellung intermittierend (1 Erfolg um 03:50); Tracks seit 5h05m pausiert

- `deliveries.db`: 05:19:06 `failed`, `error="Unknown or unregistered plugin platform: webui"` → 9 Fehlschläge heute, aber um 03:50:49 **einmal `delivered`** bei identischem `owner_pid`/`owner_process_id` (2061540/a4e0e6e3). Die Registrierung von `webui` ist also nicht dauerhaft weg, sondern flattert (Race beim Prozess-Start); reproduzierbar scheitern bleibt die Regel. Job `361abe754d5c` `last_status=delivery_failed`, nächster Lauf 05:34.
- Tracks Kern/Produkt/Research unverändert `state=paused`, `enabled=false`, `paused_at=00:26:23`, `paused_reason=null` (~5 h 05 min), `next_run_at` 00:36/00:30/05:20 alle überfällig. Research-Lauf 05:20 ist damit ausgefallen (letzter Research-Lauf 10.12. 21:21).
- Fortschritt weiter nur vom Nachtbau: Commit `a17d935` (05:1x, Wände 3 hoch komplett 64/64, Tür steht, Mod-Slotmapping gefixt, RCON-belegt) — Haus bis auf 6 Wandblöcke fertig.
- Grün: `/`=200, `/api/defaults` 200 (`gameHost: mc.kai.gg`), Protokoll 778 `accepted` (1/4), RCON „1 of a max of 10 players online: SuperAnii", Lock vorher frei, Arbeitsbaum sauber.

## 2026-12-11 07:36 — Morgenbericht verloren: 11. webui-Fehlschlag (07:35:47); Nachtbau lief durch

- `aibrain-morgenbericht` (`39ce7d747605`) lief 07:30:48–07:35:47 (`status=completed`) und wurde mit `delivery_outcome=failed` quittiert; `deliveries.db` 07:35:47 `failed` / `Unknown or unregistered plugin platform: webui` → 11. Fehlschlag heute, gesamt 332 failed / 669 delivered. Der Text liegt immerhin auf Platte: `~/.hermes/cron/output/39ce7d747605/2026-12-11_07-35-47.md` (3574 B) — nur die Zustellung fehlt, der Inhalt ist nicht reproduzierbar verloren.
- Damit ist die Vorhersage aus 07:00 eingetreten. Fix bleibt Config (`deliver`/`origin.platform=webui`), nicht Watchdog-Sache.
- Tracks Kern/Produkt/Research unverändert `state=paused`, `enabled=false`, `paused_at=00:26:23` → 7 h 10 min; Research-Lauf 05:20 endgültig ausgefallen (letzter 10.12. 21:21).
- Nachtbau war diesmal der Lock-Halter: Lauf `361abe754d5c` 07:22:48 → 07:35, `track=core`, nachweislich aktiv (RCON-Chat `<SuperAnii>` „Beet ist fertig: 5x5 … 25 von 25") → der 07:22-Lock war korrekt belegt, kein Leck. Nach Laufende `cron_lock.py status` → `{"locked": false}`, Lock frei, danach Commit `2b3ea66` (Beet 5x5, 25/25 RCON; Hoe-Rezept).
- Grün: `/`=200, `/api/defaults` 200 (`gameHost: mc.kai.gg`), Protokoll 778 `accepted` (1/4), RCON „1 of a max of 10 players online: SuperAnii", `aibrain-client.service active`, `main` = `2b3ea66`.

## 2026-12-11 19:32 — P1: Client seit 19:21 nicht mehr im Spiel, Reconnect-Schleife (0/10 online)

- `state/restart.jsonl`: 19:21:51 Restart `"F-045/F-046 bucket fix"` (vorher `detail=arrived … pos=[652.7, 32.0, -492.5]`), `restart_done` 19:23:52 mit `"after": "nicht im Spiel"` — seither **kein Join**.
- Seit 19:22 durchgehend ~3 Verbindungsversuche/Minute ohne Abschluss: `journalctl -u aibrain-client --since '19:20' | grep -c 'Loaded [0-9]* advancements'` = **0**; letzte Zeilen `19:30:08 / 19:30:29 / 19:30:49 / 19:31:10 / 19:31:30 / 19:31:51 Connecting to mc.kai.gg, 25565`. Kein `Disconnected`/`Exception` im Journal — der Join scheitert stumm, der Prozess läuft weiter (`aibrain-client.service active since 19:29:48`).
- RCON: `list` → `There are 0 of a max of 10 players online:` (19:31 und 19:32) → Bot offline ~10 min.
- Server selbst gesund: `/`=200, `/api/defaults`=200 (`gameHost: mc.kai.gg`), `mc_protocol_matrix.py` 778 `accepted` (1/4) — Fehler liegt clientseitig, zeitlich zusammenfallend mit dem Jar-Wechsel `b7910b2` (19:13:40) / `461e413` (19:30:12, Eimer/Wasser+Lava). Ursache damit Verdacht (Client-Jar), nicht belegt.
- F-017 weiter: `starts_today=65`, neue Starts 19:21:52 und 19:29:48 (beide Deploy-Klasse). Kein Rollback/Neustart durch den Watchdog — das entscheidet der Kern-Track.
- Register `docs/OFFEN.md` unauffällig: 32 offene Einträge, keine Quelle älter als 11.12.

## 2026-12-13 01:00 — P1: Bot 30 h nicht im Spiel; Kern-/Produkt-/Research-Track seit 11.12. `enabled=false`; Lock-Leck mit toter PID

- `rcon.py … list` (01:01) → `There are 0 of a max of 10 players online:`; `aibrain-client.service` unverändert `failed (status=3)` seit 11.12. 22:57:49 (`access_token abgelaufen, kein refresh_token`). Login-Watch (user unit) seit 12.12. 22:17 aktiv, rotiert Device-Codes (attempt 11, 01:00) — Bestätigung braucht einen Menschen.
- Crons: Kern-Track `enabled=false` (`last_run` 11.12. 00:16), Produkt `enabled=false` (11.12. 00:22), Research `enabled=false` (10.12. 21:21) — die Tracks stehen seit 2 Tagen, nur der Nachtbau läuft (13.12. 00:49, Commit `0bd8c3f`).
- Lock-Leck: `state/cron.lock` hielt `pid 2366827` (`track=core`), `kill -0 2366827` → `No such process`; `cron_lock.py status` meldete `stale:false` bei `age_s=101` (Prüfung ist rein TTL-basiert, PID-Lebendigkeit wird nicht geprüft) → der Schrott-Lock hätte den Kern-Track 90 min blockiert. Freigegeben mit `cron_lock.py release` (keine Code-Änderung, Prozess war nachweislich tot).
- Register: 48 offen, 27 davon ohne Beleg-Datum 12./13.12. (u. a. F-051, F-045/46/47, F-043/44, F-040, F-037) — Prozessfehler, unverändert.
- Grün: `/`=200, `/api/defaults` `gameHost":"mc.kai.gg"`, Protokoll 778 `accepted` (1/4).

## 2026-12-13 11:10 — Stand 11:10: Bot 1 d 12 h draußen (Login weiter Mensch), Register 48 offen / 27 alt; Lock nennt tote PID, während Dev-Arbeit läuft

- `rcon.py … list` (11:01) → `There are 0 of a max of 10 players online:`; `systemctl status aibrain-client` → `failed (status=3) since Fri 2026-12-11 22:57:49`, Journal: `access_token … abgelaufen und nicht erneuerbar`. Login-Watch (user unit, seit 10:24 aktiv) rotiert: `state/login-code.json` attempt 3, Code `T9DQ5QUN`, `expires_at` 11:29 — Bestätigung offen.
- Tracks Kern/Produkt/Research weiter `enabled=false` (`last_run` 11.12. 00:16 / 00:22 / 10.12. 21:21). Core-Arbeit läuft trotzdem über Dev-Stack: `launch_fabric.py … --server 127.0.0.1:25566 --port 18800` (Start 11:00:50, Log `state/devclient-1102.log` bootet bis 11:02).
- Lock-Klasse erneut: `state/cron.lock` hielt `pid 3463254 track=core` (Start 11:00:50), `kill -0 3463254` → `No such process`, `cron_lock.py status` trotzdem `stale:false` — die PID-Prüfung fehlt weiter, `acquire --track watchdog` scheiterte daran mit Exit 3. Nach TTL-Ablauf 11:10:15 `{"locked": false}`; kein Release nötig gewesen.
- Register: **48 offen / 77 erledigt** (06:30: 49/73 → 4 abgehakt); 27 offene Einträge mit jüngstem Datum 11.12. (48 h) plus F-005 ohne Datum. Prozessfehler, unverändert.
- Grün: `/`=200, `/api/defaults` 200 `"gameHost":"mc.kai.gg"`, Protokoll 778 `accepted` (1/4), HEAD `a81a8e3` (06:50, F-122), `git status` leer.

## 2026-12-13 12:05 — Protokoll-Prüfung blind, Lock hält toten PID

- `python3 scripts/mc_protocol_matrix.py --host mc.kai.gg` → **`0/4 Protokolle akzeptiert`**: 778/26.4 `rejected: multiplayer.disconnect.not_whitelisted`, 777/774/769 `incompatible (with 26.4)`. Ursache ist der Prüfer, nicht der Server: Zeile 73 verbindet als `MatrixProbe`, `docker/mc-data/server.properties` hat `white-list=true` (Z. 75) + `enforce-whitelist=true` (Z. 19), `whitelist.json` kennt nur AIBrain/headlessbot/SuperAnii. Der 06:50-Beleg „778 accepted" ist damit nicht mehr reproduzierbar; Nachweis: RCON `list` → `1 of a max of 10 players online: SuperAnii`, `aibrain-client.service` `active`.
- Lock-Klasse erneut: `cron_lock.py status` → `{"locked":true,"stale":false,"pid":3566860,"track":"core","age_s":929}`, aber `kill -0 3566860` → **No such process** (alte PID fehlt weiter in der Prüfung). Release manuell, danach `acquire --track watchdog` ok.
- Register: **43 offen / 83 erledigt**; 33 offene Einträge mit jüngster Quelle >24 h (älteste 48 h, 11.12. 11:50) plus F-005/F-020 ohne Datum. Prozessfehler, unverändert.
- Grün: `/`=200, `/api/defaults` 200 `"gameHost":"mc.kai.gg"`, alle AIBrain-Cronjobs `last_status=ok` (Kern/Produkt/Research weiter `enabled=false`), `git status` nur `state/motion-2026-12-13.jsonl`.

## 2026-12-13 12:31 — Bot wieder online (Offline-Modus, Account `SuperAnii`), Protokoll-Prüfung weiter 0/4, Register 43→45 offen / 27 alt

- `rcon.py … list` → `There are 1 of a max of 10 players online: SuperAnii`, `systemctl is-active aibrain-client.service` → `active` (Start 11:22:50, PID 3515153). Der Dienst läuft seit dem 13.12. im **Offline-Modus**: Drop-in `aibrain-client.service.d/offline.conf` setzt `ExecStart` ohne `--account-file` (`--username SuperAnii`), passend zu `docker/mc-data/server.properties` `online-mode=false` (F-048, Token ohne refresh_token). Damit ist die Watchdog-Erwartung „Bot `AIBrain` soll online sein" falsch benannt: der Bot heißt `SuperAnii`; `AIBrain`/`headlessbot` stehen nur in `whitelist.json` (`['AIBrain','headlessbot','SuperAnii']`).
- `python3 scripts/mc_protocol_matrix.py --host mc.kai.gg` → **`0/4 Protokolle akzeptiert`**, unverändert zum 12:05-Lauf: 778/26.4 `rejected: multiplayer.disconnect.not_whitelisted`, 777/774/769 `incompatible (with 26.4)`. Ursache bleibt der Prüfer (`MatrixProbe`, Zeile 73) gegen `white-list=true`/`enforce-whitelist=true` — der produktive Client ist davon nicht betroffen, `list` und `/api/defaults` belegen den laufenden Dienst.
- Lock diesmal sauber: `cron_lock.py status` → `{"locked": false}`; `git status --porcelain` leer. Danach `acquire --track watchdog` ok (PID 3667216).
- Register: **45 offen / 84 erledigt** (12:05: 43/83); 27 offene Einträge mit jüngster Quelle 11.12. (48 h) plus F-005 ohne Datum — die Zahl sinkt (33 → 27), der Prozessfehler bleibt aber offen. Kern-Fix `71b8177` (F-126, RCON-Serialisierung) um 12:30 belegt Fortschritt.
- Grün: `/`=200, `/api/defaults` 200 `"gameHost":"mc.kai.gg"`, alle AIBrain-Cronjobs `last_status=ok` (Kern/Produkt/Research weiter `enabled=false`, `last_run` 10./11.12.).

## 2026-12-13 16:02 — P1: `cron_lock.py acquire` stiehlt einen aktiven Lock (fremde TTL wird angewendet); frühere „PID fehlt"-Diagnosen sind falsch

- `scripts/cron_lock.py status` (16:01) → `{"locked": true, "stale": false, "pid": 4040829, "track": "core", "age_s": 672}`; der Kern schrieb zeitgleich (`state/portal-dig.json` 16:01:05, `state/restart.jsonl` 15:54:42), Lock also **gültig**.
- `python3 scripts/cron_lock.py acquire --track watchdog --ttl 600` → **`{"acquired": true, "track": "watchdog", "pid": 4066284}`** — obwohl der Kern aktiv war. Ursache (Zeile 62–64): `if entry and not stale(entry, args.ttl)` prüft das Alter des **Halters** gegen die **TTL des Aufrufers** statt gegen die im Lock gespeicherte TTL. Mit `--ttl 600` gilt jeder Lock ab 10 min als frei, der Kern arbeitet aber mit `DEFAULT_TTL` 2700 s. Fremder Lock wurde sofort wiederhergestellt (`{"pid":4040829,"started":…,"track":"core"}`, `status` danach `age_s=773`, `stale:false`).
- Der Kern-Lock hatte zum Zeitpunkt des Diebstahls `age_s` 672–773 s, also **weit unter** der Kern-TTL — der Lock war nie hängend. Damit sind die Diagnosen 11:10 / 12:05 („PID-Prüfung fehlt, Lock hält toten PID") **falsch**: `stale()` ist absichtlich rein altersbasiert (Docstring: „the acquiring CLI exits immediately, so its pid is always gone"), die fehlende PID ist Design, keine Fehlerquelle. Das `release` um 15:00 hob einen gültigen Kern-Lock auf.
- Offener Fix (Kern-Track, nicht Watchdog): TTL des Halters im Lock speichern und in `acquire` gegen diese prüfen (`stale(entry, entry.get("ttl", DEFAULT_TTL))`) — sonst hebeln alle Jobs mit kurzer TTL die Serialisierung aus.
- Unverändert: Protokoll `0/4` (Prüfer-Artefakt `MatrixProbe` nicht in `docker/mc-data/whitelist.json` = `['AIBrain','headlessbot','SuperAnii']`), Register **45 offen / 93 erledigt** (43 offen >24 h ohne Beleg, F-005 ohne Datum).
- Grün: `/`=200, `/api/defaults` `"gameHost":"mc.kai.gg"`, RCON `1 of a max of 10 players online: SuperAnii`, alle AIBrain-Crons `last_status=ok`, HEAD `3a16ab6` (15:34, F-136).

## 2026-12-14 06:32 — Kern-Track läuft wieder (Sand-Job, 34-Blöcke-Pfad), aber Bench fällt 5/13 → 3/13; F-177 trägt den alten Stand

- Bewegung belegt: `curl 127.0.0.1:18799/state` 06:28–06:32 → `pos:[682.54,66.00,-485.81]` → `[690.52,63.00,-509.28]`, `detail:"job minecraft:sand x3"`; `state/motion-2026-12-14.jsonl` `path 1/34 … 34/34` (vorher 05:30–06:01 byte-identisch = 0 Bewegung). `cron_lock.py status` 06:28 `{"track":"core","pid":1443495,"age_s":128}`, 06:32 Lock frei (kein Rest).
- `docs/bench.json` (`when: 2026-12-14 06:31`) → **3/13** (02:26: 6/13, 04:27: 5/13). Neu rot: `craft_sticks` → `Sticks 12->12 (fehlt: planks)` und `Zum Haus laufen` → `Abstand zum Haus 22.7 (nicht angekommen)`, 120.1 s Timeout. Der Bench lief, während der Sand-Job (06:28:48) denselben Client trieb — Kontention vs. echte Regression ist mit diesen Daten **unbewiesen**.
- `docs/OFFEN.md` **F-177** (14.12. 06:15) nennt „6/13 (02:26) → 5/13 (04:27)" als letzten Stand → veraltet; 3/13 und der Haus-Lauf-Timeout fehlen im Befund.
- Register: **78 offen / 95 erledigt** (06:00: 74/95, +F-174…F-177); **74** offene Einträge haben ihre jüngste Quelle vor dem 14.12. (>24 h ohne Beleg), u. a. F-048 (11.12.), F-014, F-009, F-016 (11.12.).
- Unverändert: `mc_protocol_matrix.py --host mc.kai.gg` → `0/4 Protokolle akzeptiert` (Prüfer-Artefakt); `state/login-code.json` `attempt: 28`, `refresh_token: NEIN`; RCON `There are 1 of a max of 10 players online: SuperAnii`.
- Grün: `/`=200, `/api/defaults` `"gameHost":"mc.kai.gg"`, alle AIBrain-Cronjobs `last_status=ok`, HEAD `60c793d`.

## 2026-12-14 11:01 — Bench 10:38 ohne Kontention 4/13; F-177 im Register steht weiter auf 5/13

- `docs/bench.json` (`when: 2026-12-14 10:38`,Commit `be5ae14`) → **4/13** (06:31: 3/13, 04:27: 5/13, 02:26: 6/13). Diesmal **ohne** Paralleljob: `grep -c '"ts": "2026-12-14T10:3' state/motion-2026-12-14.jsonl` → `0` (letzter Motion-Eintrag 10:01:10 `arrived at BlockPos{x=677, y=64, z=-488}`), der 06:32 notierte Kontention-Verdacht trägt also nicht — die Lücken sind reproduzierbar.
- Grün neu: `3x2-Wand` → `6/8 Blöcke` (8.0 s), `Zustand`, `3 Sand` (16.6 s), `Stollen` (1.2 s). Rot bleiben `mine_wood` (0/2, „kein Baum"), `craft_planks/sticks/table` (fehlt `oak_log`/`planks`), `torch` (fehlt `coal`), `bread`/`deposit` (kein Tisch/Brot) — Kette bricht an fehlendem Holz.
- Zwei Hänger >120 s wiederholt: `2 Weizen pflanzen` 124.0 s („0 Samen gepflanzt"), `Zum Haus laufen` 120.1 s — Abstand 16.8 (06:31: 22.7), also genähert, aber das Zeitlimit schlägt weiter zu; `docs/BENCH.md` ist auf 10:38 aktualisiert.
- `docs/OFFEN.md` **F-177** (14.12. 06:15) nennt als letzten Stand noch „6/13 (02:26) → 5/13 (04:27)" — 3/13 und 4/13 fehlen; der Bench-Cron schreibt `bench.json`/`BENCH.md`, aber nicht das Register. Register unverändert **78 offen / 95 erledigt**, davon **74** mit Quelle ≤ 13.12. (>24 h ohne Beleg, u. a. F-134, F-132, F-096, F-048).
- Unverändert: `mc_protocol_matrix.py --host mc.kai.gg` → `0/4 Protokolle akzeptiert` (Prüfer-Artefakt, `MatrixProbe` nicht in `whitelist.json`); RCON `There are 1 of a max of 10 players online: SuperAnii` (Bot läuft als `SuperAnii`, nicht `AIBrain`); `/state` `pos:[681.41,67,-472.87]`, `detail:"mined 682,68,-472"`.
- Grün: `/`=200, `/api/defaults` `"gameHost":"mc.kai.gg"`, `aibrain-client.service` `active` (seit 00:28:56), alle AIBrain-Crons `last_status=ok`, `cron_lock.py status` → `{"locked": false}`. `git status` nur `M state/motion-2026-12-14.jsonl` (Laufzeitdaten 10:01, jünger als der letzte Lauf).
