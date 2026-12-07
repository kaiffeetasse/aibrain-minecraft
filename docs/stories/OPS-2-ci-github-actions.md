# OPS-2 · CI: GitHub Actions für Server-Mod, Connector-Mod, Python-Tests und Lint

| Feld | Wert |
|---|---|
| **Epic** | OPS – Labor, Tests und Betrieb |
| **Priorität** | P1 (TODO führt es unter P2; hochgestuft, weil ein Merge-Fehler in `scripts/lab.py` heute unbemerkt auf `main` liegt, siehe Ausgangslage) |
| **Horizont** | H1 |
| **Aufwand** | M (1–2 Tage) |
| **Abhängig von** | – |
| **Quelle** | TODO P2 „Betrieb und Qualität → CI"; LEARNINGS 2026-12-06 „Runner übersprang gefailte Szenarien (Doku stimmte, Code nicht)" |
| **Status** | offen |

## User Story
Als Entwickler, der parallel zum stündlichen Labor-Cron auf `main` arbeitet, möchte ich, dass jeder Push beide Mods baut und testet und die Python-Skripte prüft, damit kaputte Merges (z. B. ein fehlender Import im Labor) auffallen, bevor der nächste Cron-Lauf daran scheitert.

## Ausgangslage (Ist-Zustand)
- `.github/workflows/build.yml` (Fabric-Template): `on: [pull_request, push]`, ein Job auf `ubuntu-24.04`, `actions/setup-java@v5` (JDK 25, `microsoft`), `./gradlew build`, Upload `build/libs/`. Läufe sind grün (`gh run list`: z. B. 47766147152, 1m16s).
- **Nicht abgedeckt:**
  - `connector/mod` ist ein eigenständiges Gradle-Projekt (`connector/mod/settings.gradle`, `rootProject.name = 'aibrain-connector'`) mit eigenen Tests (`DigGuardTest`, `PathfinderTest`). Der Root-Build baut es nicht.
  - Python: `scripts/test_mcenv.py`, `scripts/test_nbt_inventory.py` (unittest) laufen nirgends automatisch; es gibt keinen Lint.
  - `web/` (Next.js 16, `pnpm lint`) wird nicht geprüft.
- **Konkreter, unentdeckter Fehler:** `ruff check --select F scripts/` meldet 13 Befunde, darunter
  `scripts/lab.py:413:18: F821 Undefined name 'os'` (auch 416, 417). Ursache: Commit `ba78ad6` (Branch `mac-docker-setup`) entfernte `import os`, `main` führte parallel `acquire_run_lock()` mit `os.open(...)` ein (`33e0b9a`); die Merges `4a5c066`/`f235b6d`/`b4e4f0f` liefen textuell konfliktfrei. Seit `b4e4f0f` (2026-12-07 07:43) bricht `python3 scripts/lab.py --next` bzw. `--id …` in `acquire_run_lock()` mit `NameError` ab, bevor ein Lauf beginnt. Der grüne CI-Lauf auf `b4e4f0f` hat das nicht gesehen.
- Weitere Befunde: ungenutzte Importe (`connector_agent.py: sys`, `connector_spike.py: hashlib, platform`, `live_test.py: json, socket`), `lab.py:429 F402` (Schleifenvariable `run` verdeckt `from rcon import run`).
- `scripts/lab.py` ruft beim Import `mcenv.rcon_settings()` auf (Modulebene `_, PORT, PASSWORD = …`), das ohne `.env` mit `SystemExit` endet. Damit ist `lab.py` ohne Server-Konfiguration nicht importierbar und nicht testbar.

## Ziel (Soll-Zustand)
- Jeder Push und jeder Pull Request startet einen Workflow `ci` mit vier Jobs: `mod` (Root-Gradle `build test`), `connector` (`connector/mod` `build test`), `python` (ruff + unittest), `web` (pnpm lint + build, nur bei Änderungen unter `web/`).
- Reine Doku-/Labor-Commits (nur `docs/**`, `state/runs.jsonl`) starten keine Gradle-Jobs.
- Der `F821`-Fehler in `lab.py` ist behoben, und ein Test schützt davor, dass `lab.py` nicht mehr importierbar ist.
- Die Jars beider Mods liegen als Artefakte am Lauf.

## Umsetzung
1. **`.github/workflows/build.yml` ersetzen** durch `.github/workflows/ci.yml` (alte Datei löschen):
   ```yaml
   name: ci
   on:
     push:
       branches: [main, '**']
     pull_request:
   concurrency:
     group: ci-${{ github.ref }}
     cancel-in-progress: true
   jobs:
     changes:
       runs-on: ubuntu-24.04
       outputs:
         mod: ${{ steps.f.outputs.mod }}
         connector: ${{ steps.f.outputs.connector }}
         python: ${{ steps.f.outputs.python }}
         web: ${{ steps.f.outputs.web }}
       steps:
         - uses: actions/checkout@v6
         - id: f
           uses: dorny/paths-filter@v3   # (?) Version beim Umsetzen prüfen
           with:
             filters: |
               mod: ['src/**', 'build.gradle', 'gradle.properties', 'settings.gradle', 'gradle/**']
               connector: ['connector/mod/**', 'gradle/**']
               python: ['scripts/**', 'ruff.toml']
               web: ['web/**']
     mod:
       needs: changes
       if: needs.changes.outputs.mod == 'true'
       runs-on: ubuntu-24.04
       steps:
         - uses: actions/checkout@v6
         - uses: gradle/actions/wrapper-validation@v6
         - uses: actions/setup-java@v5
           with: {java-version: '25', distribution: 'microsoft'}
         - uses: gradle/actions/setup-gradle@v6   # Cache für Loom/Minecraft-Artefakte (?) Version prüfen
         - run: chmod +x ./gradlew && ./gradlew build test --stacktrace
         - uses: actions/upload-artifact@v7
           with: {name: aibrain-mod, path: build/libs/}
     connector:
       needs: changes
       if: needs.changes.outputs.connector == 'true'
       runs-on: ubuntu-24.04
       steps:
         - uses: actions/checkout@v6
         - uses: actions/setup-java@v5
           with: {java-version: '25', distribution: 'microsoft'}
         - uses: gradle/actions/setup-gradle@v6
         - run: chmod +x ./gradlew && ./gradlew -p connector/mod build test --stacktrace
         - uses: actions/upload-artifact@v7
           with: {name: aibrain-connector, path: connector/mod/build/libs/}
     python:
       needs: changes
       if: needs.changes.outputs.python == 'true'
       runs-on: ubuntu-24.04
       steps:
         - uses: actions/checkout@v6
         - uses: actions/setup-python@v6
           with: {python-version: '3.12'}
         - run: pip install ruff==0.8.*   # (?) Version an lokale ruff-Version angleichen
         - run: ruff check scripts/
         - run: python -m unittest discover -s scripts -p 'test_*.py' -v
     web:
       needs: changes
       if: needs.changes.outputs.web == 'true'
       runs-on: ubuntu-24.04
       defaults: {run: {working-directory: web}}
       steps:
         - uses: actions/checkout@v6
         - uses: pnpm/action-setup@v4
         - uses: actions/setup-node@v5
           with: {node-version: '22', cache: pnpm, cache-dependency-path: web/pnpm-lock.yaml}
         - run: pnpm install --frozen-lockfile
         - run: pnpm lint
         - run: pnpm build
   ```
   Python 3.12 bewusst: LEARNINGS „Python 3.13+ lehnt die Proxy-CA ab" – die Skripte werden auf dem Host mit ≤ 3.12 genutzt.
   Ob `./gradlew -p connector/mod` mit dem Root-Wrapper und dem Configuration-Cache aus `gradle.properties` (`org.gradle.configuration-cache=true`, gilt nur im Root) sauber läuft, beim ersten Lauf prüfen (?); HANDOVER nutzt `cd connector/mod && ../../gradlew build`, das ist gleichwertig.
2. **`ruff.toml`** im Repo-Root anlegen:
   ```toml
   target-version = "py310"
   line-length = 120
   [lint]
   select = ["F", "E9", "B006", "B008"]
   ```
   Start bewusst schmal (Pyflakes + Syntaxfehler); Stilregeln später.
3. **Befunde beheben:**
   - `scripts/lab.py`: `import os` wieder ergänzen; Schleifenvariable in `scenario_status()` von `run` in `record` umbenennen (F402).
   - Ungenutzte Importe in `connector_agent.py`, `connector_spike.py`, `live_test.py` entfernen (`ruff check --fix --select F401 scripts/`).
4. **`lab.py` import-sicher machen:** Modulebene `_, PORT, PASSWORD = mcenv.rcon_settings()` ersetzen durch eine gecachte Funktion:
   ```python
   _RCON: tuple[int, str] | None = None
   def rcon_port_password() -> tuple[int, str]:
       global _RCON
       if _RCON is None:
           _, port, password = mcenv.rcon_settings()
           _RCON = (port, password)
       return _RCON
   ```
   `cmd()` nutzt sie. Gleiches Muster in `survival_test.py` prüfen (dort wird `rcon_settings()` schon in `argparse`-Defaults aufgerufen → ebenfalls lazy machen).
5. **Neuer Test `scripts/test_lab.py`** (unittest):
   - `test_import_without_env`: Import von `lab` in einem `tempfile`-ROOT ohne `.env` darf nicht `SystemExit` werfen.
   - `test_lock_roundtrip`: `acquire_run_lock()` mit `STATE` auf ein Temp-Verzeichnis gepatcht → Datei mit eigener PID; zweiter Aufruf → `None`; nach `unlink` wieder erfolgreich. (Hätte den `NameError` gefangen.)
   - `test_scenario_status_ignores_infra_and_invalid` und `test_next_scenario_uses_last_run` mit synthetischen Datensätzen (sichert LEARNINGS „Runner übersprang gefailte Szenarien").
   - `test_progress_header_counts_last_run`: `write_progress()` mit `PROGRESS` auf Temp-Datei, Kopfzeile = Anzahl `| bestanden |`-Zeilen (LEARNINGS „Fortschritts-Kopfzeile").
6. **Badge** in `README.md`: `![ci](https://github.com/kaiffeetasse/aibrain-minecraft/actions/workflows/ci.yml/badge.svg)`.
7. **Lokaler Spiegel:** `scripts/check.sh` (bash, `set -euo pipefail`): `./gradlew build test`, `./gradlew -p connector/mod build test`, `ruff check scripts/`, `python3 -m unittest discover -s scripts -p 'test_*.py'`. Der Cron ruft es nach `sync_repo.sh` und vor `lab.py` auf (siehe OPS-6); HANDOVER §4 D ergänzen.

## Akzeptanzkriterien
- [ ] AC1 Ein Push, der nur `src/**` ändert, startet die Jobs `changes` und `mod`; `connector`, `python`, `web` erscheinen als „skipped" (`gh run view <id> --json jobs`).
- [ ] AC2 Ein Push mit nur `docs/PROGRESS.md` und `state/runs.jsonl` startet keinen Gradle-Job.
- [ ] AC3 Job `connector` führt `DigGuardTest` und `PathfinderTest` aus (Testbericht im Log, `BUILD SUCCESSFUL`); Artefakt `aibrain-connector` enthält `aibrain-connector-0.1.0.jar`.
- [ ] AC4 Job `python` ist grün; `ruff check scripts/` meldet lokal `All checks passed!`.
- [ ] AC5 Regressionsprobe: ein Test-Branch, der `import os` aus `lab.py` entfernt, macht den Job `python` rot (ruff F821 **und** `test_lock_roundtrip`). Branch danach löschen.
- [ ] AC6 `python3 -c "import sys; sys.path.insert(0,'scripts'); import lab"` in einem Checkout ohne `.env` endet mit Exit 0.
- [ ] AC7 `python3 scripts/lab.py --id wooden-pickaxe-stone` startet wieder einen Lauf (kein `NameError`); Beleg: Datensatz in `state/runs.jsonl`.

## Testplan
- **Unit:** `scripts/test_lab.py` (neu), `scripts/test_mcenv.py`, `scripts/test_nbt_inventory.py`; Java unverändert (`src/test/java/gg/kai/aibrain/**`, `connector/mod/src/test/java/gg/kai/connector/**`).
- **Live:** Workflow auf einem Feature-Branch pushen, drei Läufe auslösen (nur Java, nur Doku, nur Python) und Job-Status per `gh run view --json jobs` vergleichen; AC5-Probe auf Wegwerf-Branch; danach ein echter Labor-Lauf (AC7).

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A Ein Workflow, Jobs mit Pfadfilter (empfohlen) | Schnell bei Doku-Commits des Crons; eine Datei; klare Job-Namen | Pfadfilter-Action als Fremdabhängigkeit | Standard |
| B Mehrere Workflows mit `on.push.paths` | Kein Fremd-Action | Erforderliche Status-Checks werden bei übersprungenen Workflows nie gemeldet → Branch-Schutz blockiert PRs | Nur ohne Branch-Schutz |
| C Connector als Gradle-Subprojekt im Root (`include 'connector:mod'`) | Ein `./gradlew build` baut alles | Umbau beider Builds, zwei Loom-Konfigurationen im selben Build (?) | Wenn OPS-3 ein gemeinsames Release-Versioning braucht |
| D Nur lokal (`scripts/check.sh`, Pre-Push-Hook) | Kein CI-Minutenverbrauch | Cron-Rechner und Mac müssten Hooks pflegen; nichts erzwingt es | Ergänzend, nicht statt CI |

**Was wäre, wenn …**
- … die Minecraft-/Loom-Downloads in CI flackern (Mojang/Fabric-Maven nicht erreichbar) → `setup-gradle`-Cache fängt Wiederholungen ab; ein Retry-Schritt (`./gradlew … || ./gradlew …`) nur für Netzwerkfehler; bleibt es rot, nicht ignorieren, sondern Run erneut starten und Ursache im Log suchen.
- … der Cron stündlich pusht und CI-Minuten knapp werden → Repo ist öffentlich (`gh repo view`: PUBLIC), Standard-Runner sind dafür kostenlos; Pfadfilter halten Doku-Commits bei ~10 s.
- … ein Labor-Fix des Crons CI rot macht → der Cron pusht direkt auf `main` und wartet nicht auf CI. OPS-6 ergänzt: Cron führt `scripts/check.sh` vor dem Push aus und pusht bei rot nicht.
- … `pnpm build` Umgebungsvariablen (`AIBRAIN_RCON_*`) zur Build-Zeit braucht → im Job Dummy-Werte setzen; scheitert der Build trotzdem, Job `web` auf `lint` beschränken (?) und WEB-Epic informieren.
- … ruff in CI eine andere Version als lokal hat und neue Regeln meldet → Version in `ci.yml` pinnen und in HANDOVER nennen.

## Risiken und offene Fragen
- Soll `main` per Branch-Schutz „CI grün" erzwingen? Dann muss der Cron über Pull Requests arbeiten (OPS-6, Option B) – Entscheidung des Projektinhabers.
- Live-Tests (`live_test.py`, `lab.py`) brauchen Server und LLM-Key und gehören nicht in CI. Ein optionaler, manuell ausgelöster Job mit `itzg/minecraft-server` und `aibrain selftest` (ohne LLM) wäre möglich (?), ist aber nicht Teil dieser Story.
- `docs/PROGRESS.md` wird nicht geprüft; Konsistenz mit `runs.jsonl` regelt OPS-6.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
