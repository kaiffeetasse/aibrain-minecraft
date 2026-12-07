# OPS-6 · Parallelbetrieb Labor-Cron und Entwicklung ohne Konflikte auf `main`

| Feld | Wert |
|---|---|
| **Epic** | OPS – Labor, Tests und Betrieb |
| **Priorität** | P0 (ein Merge hat das Labor auf `main` bereits funktionsunfähig gemacht, siehe Problem 1) |
| **Horizont** | H1 |
| **Aufwand** | M (1–2 Tage) |
| **Abhängig von** | OPS-2 (`scripts/check.sh`, CI als Schranke für Cron-Code) |
| **Quelle** | BACKLOG #7 (Lab-Lock, doppelter Datensatz), TODO P0-0 (`sync_repo.sh`), LEARNINGS 2026-12-06 „Zwei Laborläufe schrieben denselben Lauf doppelt", „Fortschritts-Kopfzeile zählte …"; Git-Historie (Merges `4a5c066`, `f235b6d`, `b4e4f0f`; Commit `ba78ad6`) |
| **Status** | **in Arbeit — Schritte 1–4 entschieden/fertig (2026-12-07): Datenkonflikte, deterministisches `PROGRESS.md`, `run_id`/`host`/`commit`, `serverlock.py` (flock), `sync_repo.sh --branch main`, `check.sh --quick`, Git-Hooks; Branch-Schutz vom Inhaber abgelehnt → direkter Push mit fetch+merge+Check.** Offen: nur der macOS-Nachweis für AC4 (kein Mac-Zugriff aus dem Linux-Lauf) |

## Teilschritte (eine Story, vier Läufe)

| Schritt | Inhalt | Status |
|---|---|---|
| 1 | `.gitattributes` (Union-Merge), `run_id`/`host`/`commit` in jedem Datensatz, `load_runs()` sortiert + entdoppelt, `write_progress()` deterministisch, `scripts/test_lab.py` | **fertig 2026-12-07** (AC1, AC2, AC3, AC8-Teil) |
| 2 | `scripts/serverlock.py` (`flock` pro Server), `lab.py`/`survival_test.py`/`tame_test.py`/`blaze_test.py`/`live_test.py` darauf umstellen | **fertig 2026-12-07** (AC4 Linux belegt, macOS offen; `scripts/test_serverlock.py`, 7 Tests) |
| 3 | `scripts/sync_repo.sh` härten (`--branch main`, Fehler = Exit 1), `scripts/check.sh --quick`, `.githooks/post-merge` + `post-rewrite` | **fertig 2026-12-07** (AC5, AC6 belegt) |
| 4 | Cron-Arbeitsweise: Daten- und Code-Commits direkt auf `main` (kein Branch-Schutz), `**In Arbeit:**`-Markierung | entschieden 2026-12-07 (AC7) |

**Korrektur an Schritt 2 der Umsetzung (gemessen 2026-12-07):** `docs/PROGRESS.md merge=ours` aus dem
ursprünglichen Text funktioniert **nicht** ohne lokale Konfiguration — `ours` ist kein eingebauter
Merge-Treiber; ein Probe-Merge in einem frischen Repo endete mit `CONFLICT (content)`, solange
`merge.ours.driver` nicht gesetzt war. Deshalb steht in `.gitattributes` jetzt `merge=union` für
`state/runs.jsonl`, `state/leaderboard-runs.jsonl` **und** `docs/PROGRESS.md`: kein Setup nötig, nie ein
Konflikt, und die nächste `lab.py --status`-Regeneration ersetzt den (beim Merge kurz doppelten) Inhalt
vollständig. Details: `docs/LEARNINGS.md`, 2026-12-07 „`merge=ours` ist ohne lokalen Treiber wertlos".

**Korrekturen nach der Umsetzung von Schritt 2 und 3 (gemessen 2026-12-07, 23:00–23:59):**

1. **`tame_test.py` und `blaze_test.py` sperren nicht den Survival-Server.** Beide sprechen RCON **25575**
   in `testserver/` an, `lab.py`/`survival_test.py` dagegen **25576** in `testserver-survival/` (Werte aus
   den jeweiligen `server.properties`). Der Lock gehört deshalb zum *tatsächlich benutzten* Server:
   `server_lock("tame", ROOT/"testserver")` bzw. `"blaze"`, und `live_test.py` (dasselbe `testserver/`,
   stoppt und startet den Server selbst) nimmt `server_lock("live", …)`. Ein Lock auf dem Survival-Server
   hätte die Kollision auf 25575 nicht verhindert.
2. **`check.sh` prüft `ruff check --select F scripts/`, nicht den vollen Regelsatz.** Das Repo hat keine
   ruff-Konfiguration; der nackte Default-Befehl meldet 48 Alt-Stilbefunde und macht das Gate unbrauchbar.
   `F` (F821 undefinierter Name, F401 unbenutzter Import) ist genau die Fehlerklasse des Vorfalls.
3. **Der Hook regeneriert immer**, statt `HEAD@{1}` zu vergleichen: `lab.py --status` ist idempotent
   (gleiche `runs.jsonl` → gleiche Bytes), kostet ~0,1 s und deckt auch Rebase-Fälle ab, in denen der
   Reflog-Vergleich unzuverlässig ist.
4. **`state/lab.lock` entfällt** ersatzlos; die alte PID-Datei wird nicht mehr angelegt (eine vorhandene
   Datei ist harmlos, `flock` liegt jetzt in `testserver*/aibrain-lab.lock`).


## User Story
Als Entwickler, der auf dem Mac an einem Feature-Branch arbeitet, während der stündliche Hermes-Cron auf dem Linux-Rechner Läufe spielt, Ursachen behebt und auf `main` pusht, möchte ich, dass beide Seiten sich weder Dateien zerschießen noch Arbeit doppelt machen noch denselben Testserver gleichzeitig benutzen, damit jeder Merge ohne Handarbeit gelingt und das Labor danach weiterläuft.

## Ausgangslage (Ist-Zustand)
Abgeleitet aus Git-Historie, Code und LEARNINGS (Stand `b4e4f0f`, 2026-12-07 07:43):

1. **Semantischer Merge-Fehler legt das Labor lahm.** `ba78ad6` („fail fast when docker start fails", Branch `mac-docker-setup`, 21:04) entfernte `import os` aus `scripts/lab.py`. Parallel führte `main` mit `33e0b9a` `acquire_run_lock()` ein, das `os.open/os.write/os.close/os.getpid` nutzt. Die Merges `4a5c066` und `f235b6d` (main → Branch) und `b4e4f0f` (Branch → main) liefen textuell konfliktfrei. Ergebnis: `ruff check --select F scripts/` → `scripts/lab.py:413:18: F821 Undefined name 'os'`. `lab.py --next`/`--id` endet seit `b4e4f0f` mit `NameError`, bevor ein Lauf beginnt. Letzter Labor-Datensatz in `state/runs.jsonl`: `2026-12-07T05:19:04 bow-from-spider` (danach nur noch `survival-full` vom Mac).
2. **Dieselbe Ursache doppelt behoben.** Merge-Nachricht `f235b6d`: „Both sides fixed the one-block step-up. Kept resolveStepY (tested) and main's lift as fallback …" – Cron (`1178220`, 02:45) und Entwicklung (`e82cc0e`/`440ed21`, 21:18/21:21) haben unabhängig an `MoveToTask`/`WalkTask`/`BotActions` gearbeitet; der Merge musste beide Lösungen von Hand verschränken.
3. **Textkonflikte in gemeinsam gepflegter Doku.** `4a5c066` meldet `Conflicts: docs/KNOWN_ISSUES.md`. Je Merge ändern beide Seiten `docs/BACKLOG.md` (+142 / +108 Zeilen), `docs/LEARNINGS.md` (+156 / +90), `docs/HANDOVER.md`.
4. **Generierte Datei mit Uhrzeit.** `lab.py::write_progress()` schreibt `Stand: {time.strftime('%Y-%m-%d %H:%M')}` in `docs/PROGRESS.md`. Jede Regeneration ändert die Datei, auch ohne neuen Lauf (`lab.py --status` reicht). Beim Merge `4a5c066` standen sich `20:02` und `23:54` gegenüber, aufgelöst als dritter Wert `23:59`. Jeder `lab.py`-Aufruf auf beiden Rechnern erzeugt so einen Konfliktkandidaten.
5. **`state/runs.jsonl` wird von zwei Rechnern angehängt.** Linux-Cron (`lab.py::append_run`) und Mac (`survival_test.py::record_run`, `lab.py`) hängen an dieselbe Datei an. Zwei Anhänge am Dateiende auf beiden Seiten ergeben einen Git-Konflikt (bisher Glück: zwischen den Merges hat jeweils nur eine Seite angehängt). Datensätze tragen weder Rechner noch eindeutige ID; nur `survival-full` hat `commit`.
6. **Lab-Lock schützt nur halb.** `acquire_run_lock()` erkennt veraltete Locks über `Path(f"/proc/{pid}").exists()`. macOS hat kein `/proc` → jeder vorhandene Lock gilt als veraltet und wird gelöscht; auf dem Mac gibt es faktisch keinen Schutz. `survival_test.py`, `tame_test.py`, `blaze_test.py` nehmen den Lock gar nicht, nutzen aber denselben Server (RCON 25576). `lab.py` setzt pro Lauf `difficulty peaceful` und Szenario-Setup wie `time set night` – das trifft einen gleichzeitig laufenden Survival-Test. (Beleg für das Grundproblem: BACKLOG #7, doppelter `shelter-night`-Datensatz 20:08:28/20:08:29.)
7. **`scripts/sync_repo.sh`:** `git pull --rebase --autostash --quiet origin HEAD` holt den Default-Branch des Remotes, nicht den Upstream des aktuellen Branches. Auf einem Feature-Branch würde er auf `main` rebasen (?). Scheitert `git stash pop`, gibt das Skript nur „WARNUNG" aus und endet mit Exit 0 – der Lauf startet mit halbem Arbeitsstand.
8. **Cron-Commits sind nicht unterscheidbar.** Alle 114 Commits haben den Autor `kaiffeetasse <qyp@web.de>`; ob ein Commit vom Cron oder vom Menschen kommt, sieht man nur am Präfix (`lab:` nicht immer). Der Cron pusht Code-Fixes direkt auf `main`, ohne CI abzuwarten (CI ist nur Rückmeldung, kein Gate).

## Ziel (Soll-Zustand)
- Merges zwischen Cron-Stand und Entwicklungsstand erzeugen in `state/runs.jsonl` und `docs/PROGRESS.md` **nie** Konflikte.
- Ein Merge, der Python-Skripte kaputt macht, fällt vor dem nächsten Cron-Lauf auf (lokal per `scripts/check.sh`, in CI per OPS-2), und der Cron spielt dann keinen Lauf.
- Genau ein Prozess pro Testserver nutzt ihn – plattformunabhängig (Linux und macOS) und für alle Test-Skripte.
- Code-Änderungen des Crons laufen über einen Branch mit CI; Daten-Commits des Crons gehen weiter direkt auf `main`.
- Wer an einem Backlog-Punkt arbeitet, ist sichtbar; der Cron fasst markierte Punkte nicht an.

## Umsetzung
1. **Sofortfix (vorab, eigener Commit):** `import os` in `scripts/lab.py` wieder ergänzen; mit `ruff check --select F scripts/` belegen (OPS-2 Schritt 3 deckt den Rest ab).
2. **`.gitattributes` ergänzen:**
   ```gitattributes
   # Append-only evidence: keep both sides' lines on merge (built-in union driver)
   state/runs.jsonl            merge=union
   state/leaderboard-runs.jsonl merge=union
   # Generated from runs.jsonl by scripts/lab.py --status; regenerate after a merge
   docs/PROGRESS.md            merge=ours
   ```
3. **Datensätze eindeutig und ordnungsunabhängig:** in `lab.py::run_scenario()`, `survival_test.py::record_run()` (und künftigen Schreibern) zusätzlich
   `"run_id": str(uuid.uuid4())`, `"host": socket.gethostname()`, `"commit": <git rev-parse --short HEAD>`. `lab.py::load_runs()` sortiert nach `ts` (stabil) und entfernt Duplikate mit gleicher `run_id` (Union-Merge kann bei Rebase-Wiederholungen Zeilen doppeln (?)). Alte Zeilen ohne `run_id` bleiben unverändert gültig.
4. **`docs/PROGRESS.md` deterministisch:** `write_progress()` schreibt statt der Wanduhr den Zeitstempel des jüngsten berücksichtigten Datensatzes: `Stand: <max(ts)> · N/M Szenarien bestanden`. Zwei Regenerationen aus derselben `runs.jsonl` sind byte-gleich; bei Merges entstehen identische Änderungen auf beiden Seiten.
5. **Merge-Hook:** `.githooks/post-merge` und `.githooks/post-rewrite` (bash): wenn `state/runs.jsonl` sich geändert hat, `python3 scripts/lab.py --status >/dev/null` (regeneriert `PROGRESS.md`) und `ruff check scripts/ || echo "[hook] ruff findet Fehler – vor dem Push beheben"`. Aktivierung einmalig je Clone: `git config core.hooksPath .githooks` (HANDOVER §4 und Cron-Prompt). `lab.py --status` darf dafür weder RCON noch `.env` brauchen (siehe OPS-2 Schritt 4).
6. **Lock pro Server, plattformunabhängig – neues Modul `scripts/serverlock.py`:**
   ```python
   class ServerBusy(RuntimeError): ...
   @contextmanager
   def server_lock(purpose: str, server_dir: Path | None = None, wait: float = 0) -> Iterator[dict]:
       """fcntl.flock(LOCK_EX|LOCK_NB) auf <server_dir>/aibrain-lab.lock; schreibt
       {"pid", "host", "purpose", "started"} hinein; Freigabe automatisch beim Prozessende."""
   def holder(server_dir: Path | None = None) -> dict | None: ...
   ```
   `flock` gilt auf Linux und macOS und wird beim Prozessende (auch `kill -9`) vom Kernel gelöst – keine `/proc`-Prüfung mehr. Lock-Datei im Serververzeichnis (`mcenv.server_dir()`), weil der Server die geteilte Ressource ist (nicht der Git-Checkout).
   - `lab.py::acquire_run_lock()` ersetzen durch `with server_lock("lab:<scenario>")`; bei `ServerBusy` Exit 3 mit Meldung `server busy: <purpose> (pid …, seit …)`.
   - `survival_test.py`, `tame_test.py`, `blaze_test.py`: `main()` in `with server_lock("survival")` usw. einschließen.
   - `live_test.py` nutzt `testserver/` (Port 25575) und braucht den Lock nur, wenn es denselben `SERVER_DIR` verwendet.
   - `state/lab.lock` entfällt (Datei in `.gitignore` aufnehmen, falls sie liegen bleibt).
7. **`scripts/sync_repo.sh` härten:**
   - `--branch main` (Default für den Cron): bricht mit Exit 1 ab, wenn `git rev-parse --abbrev-ref HEAD` ≠ `main`.
   - `git pull --rebase --autostash` ohne `origin HEAD` (zieht den Upstream des aktuellen Branches).
   - `git stash pop`-Fehler → Exit 1 („Lauf abbrechen"), nicht Warnung.
   - Nach erfolgreichem Pull `scripts/check.sh --quick` (ruff + Python-Unittests, < 30 s; Gradle nicht) – rot → Exit 1 mit Hinweis.
8. **Cron-Arbeitsweise (Hermes-Job-Prompt `cbe2160c3223` anpassen):**
   - Schritt 0: `scripts/sync_repo.sh --branch main`; Exit ≠ 0 → Lauf abbrechen, nichts committen.
   - **Daten-Commits** (nur `state/runs.jsonl`, `docs/PROGRESS.md`) direkt auf `main` mit Nachricht `lab(data): <scenario> <PASS|FAIL|INFRA> <ts>` und Trailer `Lab-Run: <run_id>`.
   - **Code- oder Doku-Fixes** gehen ebenfalls direkt auf `main` (Entscheidung des Inhabers am 2026-12-07: **kein Branch-Schutz, kein PR-Zwang**), aber erst nach `git fetch` + `git merge origin/main` und grünem `scripts/check.sh --quick`. Feature-Branches bleiben optional für größere Umbauten.
   - Commits des Crons mit eigener Kennung: `git -c user.name="AIBrain Lab Cron" commit …` (E-Mail unverändert, damit GitHub-Zuordnung bleibt) (?).
   - Vor der Arbeit an einem Backlog-Punkt prüft der Cron in `docs/BACKLOG.md` auf `**In Arbeit:**`; ist der Punkt markiert, nimmt er den nächsten.
9. **Markierung für Menschen:** Wer einen Backlog-/KNOWN_ISSUES-Punkt anfängt, ergänzt unter der Überschrift `- **In Arbeit:** <Name/Branch> seit <Datum>` und pusht diese eine Zeile sofort auf `main` (kleiner Commit `docs(backlog): claim #n`). Entfernt beim Abschluss.
10. **Regel für Entwicklungs-Branches** (HANDOVER §4 E ergänzen): vor jedem Push `git fetch && git merge origin/main`, danach `scripts/check.sh` (voll, inkl. Gradle). Bei Konflikt in `docs/PROGRESS.md` gilt der Hook (Schritt 5) – nie von Hand editieren.

## Akzeptanzkriterien
- [x] AC1 Konfliktprobe Daten: zwei Clones desselben Commits hängen je eine unterschiedliche Zeile an `state/runs.jsonl` an und committen; `git merge` des einen in den anderen endet ohne Konflikt, beide Zeilen sind enthalten (`grep -c run_id`). **Belegt 2026-12-07:** Klone `scratch/ops6-merge/c1|c2`, `git merge c2/side-c2` → Exit 0, `Auto-merging state/runs.jsonl`, keine Konfliktdatei, `grep -c '"run_id"'` = 2, `load_runs()` 92 Datensätze.
- [x] AC2 `python3 scripts/lab.py --status` zweimal hintereinander ohne neuen Lauf → `shasum docs/PROGRESS.md` identisch. **Belegt:** `sha256 aee7e954…` zweimal im Repo; im Klon nach echtem Merge `657ac9de…` zweimal.
- [x] AC3 Konfliktprobe Fortschritt: in beiden Clones `lab.py --status` nach unterschiedlichen neuen Datensätzen → Merge ohne Konflikt; nach dem Hook entspricht `PROGRESS.md` der Regeneration aus der vereinigten `runs.jsonl` (`git diff --quiet` nach erneutem `--status`). **Belegt:** Merge ohne Konflikt (`Auto-merging docs/PROGRESS.md`); nach `lab.py --status` genau eine `Stand:`-Zeile (jüngster Datensatz der vereinigten Datei), zweite Regeneration `diff -q` leer. Die Regeneration geschah hier von Hand.
  **Nachtrag (Lauf 23:11–23:18):** `.githooks/post-merge` ist da und aktiv (`core.hooksPath=.githooks`); ein Aufruf
  `.githooks/post-merge 0` endet Exit 0 und lässt `docs/PROGRESS.md` byte-gleich (kein `git status`-Eintrag).
- [x] AC4a Linux belegt: `survival_test.py` hält den Lock, `lab.py --id wood-to-sword` endet sofort mit
  Exit 3 und `server busy: survival (pid …)`; nach `kill -9` startet `lab.py` ohne Löschen der Lock-Datei.
  **Belegt 2026-12-07 23:14–23:22:** `survival_test.py --port 25576` im Hintergrund → `holder()` meldet
  `survival (pid 3049664, seit 2026-12-07T22:13:27Z, host htpc)`; `python3 scripts/lab.py --id wood-to-sword`
  → **Exit 3**, `server busy: survival (pid 3049664 …); refusing to start a second run`. `kill -9 3049664`
  → Datei `testserver-survival/aibrain-lab.lock` bleibt liegen, `scripts/serverlock.py` meldet `free`,
  `lab.py --id wood-to-sword` läuft los (`=== wood-to-sword …`, Agent `acting: mine_nearest`) ohne
  manuelles Aufräumen. Unit-Beleg: `scripts/test_serverlock.py::test_kill_9_releases_the_lock_without_deleting_anything`.
- [ ] AC4b macOS: derselbe Ablauf auf dem Mac (`python3 scripts/test_serverlock.py`, dann `survival_test.py`
  parallel zu `lab.py`). **Nicht aus dem Linux-Lauf messbar** — kein Zugriff auf den Mac. Der Mechanismus
  ist plattformgleich (`fcntl.flock` ohne `/proc`); der Linux-Lauf belegt ihn, der Mac-Lauf steht aus.
- [x] AC5 `scripts/sync_repo.sh --branch main` auf einem Feature-Branch → Exit 1, keine Änderung an `HEAD`.
  **Belegt 2026-12-07 23:19 (unabhängig reproduziert, Klon `scratch/ops6-verify-Y7rS`):** Zweig
  `scratch/verify-ac5` → `[sync] FEHLER: HEAD steht auf 'scratch/verify-ac5', erwartet 'main' — Lauf
  abbrechen, nichts ändern`, Exit 1, `git rev-parse HEAD` unverändert.
- [x] AC6 Regressionsprobe: eine kaputte Python-Datei nach einem lokalen Commit lässt `sync_repo.sh` mit Exit 1 enden; der Cron spielt keinen Lauf. **Angepasst:** `lab.py` importiert `os` seit Schritt 2 zu Recht nicht mehr; die Probe nutzt dieselbe Fehlerklasse F821. **Belegt 2026-12-07 23:19 (unabhängig reproduziert, Klon `scratch/ops6-verify-Y7rS`):** lokaler Commit `ba69973` mit `_ops6_probe() → undefined_helper_that_does_not_exist()` → `bash scripts/sync_repo.sh --branch main` **Exit 1**, Ausgabe `F821 Undefined name` + `[check] FEHLER — nicht pushen, keinen Lauf starten`; nach `git reset --hard HEAD~1` derselbe Aufruf **Exit 0** (`[sync] HEAD 56f73cd -> 56f73cd`).
- [x] AC7 Nach einem Cron-Lauf mit Code-Fix liegt der Commit direkt auf `origin/main` (kein PR, Entscheidung 2026-12-07), und der Push war nur nach `git fetch` + `merge origin/main` + grünem `check.sh --quick` möglich. **Belegt:** `c32a0aa`, `9c71a3c`, `56f73cd` liegen auf origin/main; `sync_repo.sh --branch main` erzwingt Branch und Check (AC5/AC6 oben).
- [x] AC8 `ruff check --select F scripts/` meldet keine `F821`. **Belegt 2026-12-07 23:19 (nachgeprüft):** `~/.local/bin/ruff` ist installiert (`ruff 0.17.6`), `ruff check --select F scripts/` → `All checks passed!`; `scripts/check.sh --quick` grün in 0,26 s; 26 Unit-Tests grün (19 `test_lab` + 7 `test_serverlock`).

## Testplan
- **Unit:** `scripts/test_serverlock.py` – zweiter `server_lock` im selben Testprozess über `multiprocessing` → `ServerBusy`; nach Prozessende frei; `holder()` liefert `purpose`. `scripts/test_lab.py` – `load_runs()` sortiert und entfernt doppelte `run_id`; `write_progress()` deterministisch (AC2 als Test mit Temp-Dateien).
- **Live:** Zwei Clones unter `/tmp` (bzw. Scratch-Ordner) für AC1/AC3; Docker-Stack auf dem Mac und `testserver-survival` auf Linux für AC4; ein Cron-Durchlauf mit absichtlich fehlschlagendem Szenario für AC7 (PR anschließend schließen).

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A Union-Merge für `runs.jsonl`, deterministisches `PROGRESS.md` + Hook, `flock` pro Server, Cron-Code über PR (empfohlen) | Kleine Änderungen; Belege bleiben auf `main` sichtbar; schließt alle acht Probleme | Hook muss je Clone aktiviert werden; PR-Weg verlangsamt Cron-Fixes | Standard |
| B Labordaten auf eigenen Branch `lab-data` (wie OPS-5), `main` nur Code/Doku | Null Datenkonflikte auf `main` | `PROGRESS.md` und Belege nicht mehr neben dem Code; HANDOVER/Learnings verweisen auf Datensätze | Wenn Union-Merge doch Probleme macht |
| C Datensätze in Dateien je Rechner/Tag (`state/runs/<host>/<datum>.jsonl`) | Konfliktfrei ohne Merge-Treiber | `lab.py`, `survival_test.py`, Web und Auswertungen lesen viele Dateien; Migration der 64 Altzeilen | Wenn mehrere Labor-Rechner dazukommen |
| D `PROGRESS.md` nicht mehr versionieren (nur lokal/Web erzeugen) | Kein generierter Inhalt im Repo | HANDOVER §7 und Leser verlieren die schnelle Übersicht auf GitHub | Wenn OPS-5-Webseite die Übersicht übernimmt |
| E Cron pusht weiter alles direkt auf `main`, nur `check.sh` vorher | Schnell | Doppelte Fixes (Problem 2) und Doku-Konflikte (Problem 3) bleiben | Übergang, bis Branch-Schutz steht |

**Was wäre, wenn …**
- … der Union-Merge zwei halbe Zeilen erzeugt (z. B. Datei ohne abschließenden Zeilenumbruch) → `append_run()` schreibt immer `…\n`; `load_runs()` ignoriert unlesbare Zeilen schon heute (`json.JSONDecodeError → continue`) und zählt sie neu als Warnung `skipped N malformed lines`.
- … jemand `docs/PROGRESS.md` von Hand editiert → `merge=ours` und der Hook überschreiben die Änderung beim nächsten Merge; Hinweis im Kopf der Datei: „generiert von `scripts/lab.py --status`, nicht editieren".
- … der Hook in einem Clone nicht aktiv ist → `PROGRESS.md` bleibt nach dem Merge alt, aber konfliktfrei; der nächste `lab.py`-Lauf regeneriert ihn. `scripts/doctor.py` (OPS-4) warnt, wenn `core.hooksPath` nicht `.githooks` ist.
- … der Server-Ordner auf einem Netzlaufwerk/Bind-Mount liegt, auf dem `flock` nicht greift (Docker Desktop, virtiofs (?)) → Lock-Datei stattdessen in `.local/locks/<sha1(server_dir)>.lock` im Repo-Clone ablegen; der Lock bleibt dann pro Rechner wirksam, was genügt, weil ein Server nur von einem Rechner benutzt wird.
- … Cron und Mensch trotz Markierung denselben Fehler beheben → der Cron-PR zeigt den Konflikt; der Mensch schließt den PR mit Verweis. Kein Auto-Merge bei Konflikt.
- … der Cron auf dem Linux-Rechner ausfällt, während er den Lock hält → `flock` wird mit dem Prozess frei; `holder()` zeigt den letzten Inhaber zur Diagnose.

## Risiken und offene Fragen
- Branch-Schutz für `main` mit Pflicht-Check `ci` – gewollt? Ohne ihn ist Auto-Merge für Cron-PRs nicht möglich, und der Cron müsste wieder direkt pushen (Option E).
- Darf der Cron weiterhin `docs/LEARNINGS.md`/`docs/BACKLOG.md` direkt auf `main` ergänzen (bequem, aber Konflikte wie `4a5c066`) oder nur per PR?
- Eigene Git-Identität für den Cron (Name/E-Mail, evtl. Bot-Konto) – Inhaber entscheidet.
- Verhalten von `git pull origin HEAD` auf Feature-Branches ist hier aus der Git-Semantik abgeleitet, nicht gemessen (?) – beim Umsetzen mit einem Wegwerf-Branch prüfen.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
