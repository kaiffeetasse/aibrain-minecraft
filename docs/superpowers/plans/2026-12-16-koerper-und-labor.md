# Koerper und Labor: Umsetzungsplan (Schritt 2 von 7)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** AltoClef liegt mit Ess-Fix in `body/`, und jede Aenderung daran wird in der CI mit Logik-Tests und einem echten Spiel geprueft.

**Architecture:** `body/` ist ein eigener Gradle-Build (Java 21, Minecraft 1.21.1). Entscheidungen liegen als reine
Funktionen in `gg.kai.body.decide`. Das Labor startet Testserver und Client direkt aus dem Build, stellt die Lage
per RCON her und wertet die Protokollzeilen des Clients aus.

**Tech Stack:** Fabric Loom, Yarn 1.21.1+build.3, JUnit 5, Python-Standardbibliothek, in der CI `xvfb`.

**Spec:** [2026-12-15-skilltree-design.md](../specs/2026-12-15-skilltree-design.md)

## Global Constraints

- Herkunft: `MiranCZ/altoclef`, Commit `1f8e038befeaed44b8a053402c69127866c46a4e`, MIT. `LICENSE` bleibt, Herkunft steht in `body/README.md` und `NOTICE`.
- Erster Commit ist der unveraenderte Quellcode, unsere Aenderungen kommen danach. So bleibt sichtbar, was von uns ist.
- `gg.kai.body.decide` importiert nichts aus `net.minecraft`, `baritone` oder `adris`.
- Lab-Schalter nur mit `-Dbody.lab=true`. Ohne den Schalter liest der Mod keine Befehlsdatei und schreibt keine Messzeilen.
- Serverbefehle gibt es nur im Labor. Testserver und RCON lauschen nur auf 127.0.0.1, das RCON-Passwort ist je Start zufaellig.
- T2 ist gruen bei 8 von 8. `tests.json` schreibt nur `lab.py --write`.

## Review Focus

- Client oder Server starten nicht: Labor endet mit Fehler und den letzten Protokollzeilen, es haengt nicht (Task 3).
- Durchgang ohne einen einzigen Bissen: zaehlt als nicht geschafft, nicht als „kein Abbruch" (Task 3).
- Der Bot stirbt beim Test: nicht geschafft (Task 3).
- Labor wird abgebrochen: Server und Client laufen nicht weiter (Task 3).
- Client springt beim Start direkt auf den Server: AltoClef ist trotzdem bereit (Task 1).

### Task 1: `body/` bauen

**Files:** Create `body/` (Quellcode, `build.gradle`, `settings.gradle`, `gradle.properties`, Wrapper, `LICENSE`, `README.md`). Modify `NOTICE`, `.gitignore`.

- [x] Quellcode unveraendert uebernehmen, `cd body && ./gradlew build` erzeugt `build/libs/altoclef-*.jar`, Commit
- [x] `fabric.mod.json`: `environment` auf `client`. `AltoClef` startet auch ohne Titelbildschirm, sobald kein Ladebildschirm mehr da ist, und nur einmal. Commit

### Task 2: Schild-Entscheidung als T1

**Files:** Create `body/src/main/java/gg/kai/body/decide/Shield.java`, `body/src/test/java/gg/kai/body/decide/{ShieldTest,PureTest}.java`. Modify `chains/MobDefenseChain.java`, `chains/FoodChain.java`.

**Produces:** `Shield.raise(Shield.Situation s) -> boolean` mit `record Situation(boolean allowed, boolean hasShield, boolean coolingDown, boolean canStop, boolean potionFlying, boolean projectileClose, boolean biting)`

- [x] `ShieldTest`: hebt bei nahem Pfeil; nie mitten im Bissen; nicht ohne Schild, in der Abklingzeit, bei fliegendem Trank, waehrend der Weg nicht unterbrochen werden darf, ohne Pfeil
- [x] `PureTest`: keine Datei in `decide` importiert `net.minecraft`, `baritone` oder `adris`
- [x] umsetzen, `MobDefenseChain` benutzt die Funktion, `./gradlew test` gruen, Commit

### Task 3: Labor als T2

**Files:** Create `body/src/main/java/gg/kai/body/lab/Lab.java`, `body/lab/{lab.py,world.py,eat.py,test_eat.py}`. Modify `body/build.gradle` (Laeufe `labServer`, `labClient`, Aufgabe `labCommands`), `scripts/check.sh`.

**Produces:**
- `world.Lab` als Kontextmanager: startet beide, `rc(*befehle) -> list[str]`, `mark() -> int`, `lines(mark) -> list[str]`, beendet beide immer
- `eat.judge(lines: list[str], died: bool) -> dict` mit `ok`, `bites`, `by_shield`, `other`, `died`
- `python3 body/lab/lab.py U1.2 --runs 8 [--write]`, Exit 0 nur bei 8 von 8 in jeder Lage

- [x] `test_eat.py`: Abbruch durch Schild ist rot; fertige Bissen sind gruen; kein Bissen ist rot; Tod ist rot; ein anderer Abbruch wird genannt, zaehlt aber nicht gegen U1.2
- [x] umsetzen, lokal 8 von 8 mit 1 und 2 Schuetzen, Gegenprobe mit abgeschaltetem Fix muss rot sein, Commit

### Task 4: CI

**Files:** Create `.github/workflows/body.yml` (eigener Workflow, weil der Pfadfilter nur je Workflow gilt).

- [ ] Job `build`: `./gradlew build` mit Java 21, Jar als Artefakt
- [ ] Job `lab`: U1.2 mit `xvfb-run`, Protokolle als Artefakt bei Fehler
- [ ] Beide nur, wenn sich `body/` oder der Workflow geaendert hat: stuendliche Cron-Pushes sollen kein Spiel starten
- [ ] Push, beide Jobs gruen, `tests.json` und Skilltree aktualisieren
