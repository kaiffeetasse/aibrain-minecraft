# Branch-Regeln (verbindlich)

Grund: Der 26.4-Port lag ~10 h neben `main`; beim Merge kollidierten `BotCommands.java`
(Guard-Command aus `main` vs. neue 26.4-Argument-API) und `HANDOVER.md`. Beides wäre bei
täglichem Nachziehen nicht passiert.

## Regeln

1. **Kurz leben.** Arbeitsbranches (`mc-*`, `feat/*`) leben höchstens 48 h. Was länger braucht,
   wird in kleinere mergebare Schritte zerlegt.
2. **Täglich nachziehen.** Vor der ersten Änderung eines Laufs auf einem Branch:
   `python3 scripts/branch_guard.py sync --branch <name>` (merged `origin/main`, pusht).
   Kein `git pull` mit lokalem Merge-Chaos, kein Force-Push.
3. **Grün vor Push.** `bash scripts/check.sh --quick` muss grün sein; volle Läufe zusätzlich
   `./gradlew build`.
4. **Sofort löschen.** Ist ein Branch vollständig in `main` (`ahead = 0`):
   `python3 scripts/branch_guard.py prune --apply`.
5. **Konflikt heißt: stoppen und nachziehen.** Entsteht ein Merge-Konflikt, wird er im Branch
   gelöst und der Branch **sofort** nach `main` gemerged — nicht „später".
6. **main bleibt grün.** Nie direkt auf `main` committen, außer Merge-Commits und Ops-Fixes,
   die `check.sh` bestehen.

## Werkzeug

- `python3 scripts/branch_guard.py report` — Tabelle (ahead/behind/Alter), Exit 1 bei stale
  (> 20 Commits hinter `main` oder > 3 Tage alt).
- `python3 scripts/branch_guard.py sync [--branch X]` — mergt `origin/main` in jeden offenen
  Branch (temporärer Worktree), pusht bei Erfolg, bricht bei Konflikt sauber ab und meldet ihn.
- `python3 scripts/branch_guard.py prune [--apply]` — löscht vollständig gemergte Remote-Branches.

Der Cron-Job **AIBrain Branch-Hygiene** läuft täglich 03:10 und führt `sync` + `prune` aus,
damit die Regel nicht von der Disziplin eines einzelnen Laufs abhängt.
