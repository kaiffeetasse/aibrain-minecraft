# Skilltree und Recherche: Umsetzungsplan (Schritt 1 von 7)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Der Fortschritt steht als berechneter Balken in der README, und der Bot kann im Wiki nachschlagen.

**Architecture:** `docs/skilltree/*.json` sind die einzige Quelle. `scripts/skilltree.py` prueft sie, rechnet und
schreibt die Seiten. `scripts/recherche.py` ist ein eigenstaendiges Modul mit fester Quellenliste; Chat- und
Web-Agent binden es als zwei Tools ein.

**Tech Stack:** Python 3.12, nur Standardbibliothek, `unittest`.

**Spec:** [2026-12-15-skilltree-design.md](../specs/2026-12-15-skilltree-design.md)

## Global Constraints

- Keine neuen Abhaengigkeiten. Tests laufen offline mit `bash scripts/check.sh --quick`.
- Balken und Haken setzt nur das Skript.
- Je Etappe 10 Punkte: 5 fuer gruene Tests, 5 fuer die letzten 5 Laeufe (M und B: die letzten 5 Versuche). Fehlende Laeufe zaehlen als nicht geschafft.
- U-Tests zaehlen nur bei den E-Etappen mit. Ein T2-Test ist gruen ab 8 von 8, ein T1-Test ab 1 von 1.
- „Drachen-Run" und „Vanilla gesamt" enden bei 99 %, bis ein Run ohne X-Ray E10 geschafft hat.
- Recherche: nur Quellen aus der Liste, 7 Tage Zwischenspeicher, jede Antwort mit Quelle, keine persoenlichen Daten im User-Agent.

## Review Focus

- Vertippte ID in `runs.json` oder `tests.json`: Abbruch mit Nennung der ID, nicht still 0 Punkte (Task 1).
- Test mit 16 von 17: nicht gruen (Task 1).
- README ohne Markierungen: Fehler statt ueberschriebener Datei (Task 2).
- Wiki-Seite gibt es nicht oder Netz ist weg: `ok: false` mit Grund, der Agent laeuft weiter (Task 3).
- Wiki-Text enthaelt Anweisungen: wird als Information gekennzeichnet ausgeliefert (Task 3).

### Task 1: Daten und Rechnung

**Files:** Create `docs/skilltree/skills.json`, `runs.json`, `tests.json`, `scripts/skilltree.py`. Test `scripts/test_skilltree.py`.

**Produces:**
- `load(folder: Path) -> dict` mit `skills`, `runs`, `tests`
- `validate(data: dict) -> list[str]` (leer = in Ordnung)
- `is_green(check_id: str, data: dict) -> bool`
- `stage_points(stage_id: str, data: dict) -> float` (0 bis 10)
- `bars(data: dict) -> dict[str, int]` mit `drache`, `vanilla`, `blockmate`

`skills.json`: `{"next": [ids], "stages": [{"id","branch","group","title","proof","checks": {"E1.1": "T1 Text"}}]}`,
`branch` ist `drache`, `meister`, `ueberleben` oder `blockmate`. `runs.json`: `[{"id","date","kind": "drache"|"versuch",
"tried": [ids], "reached": [ids], "xray": bool, ...}]`. `tests.json`: `{"U1.2": {"passed","of","date","note"}}`.

- [ ] Tests schreiben: `test_empty_tree_is_zero`, `test_one_of_five_runs_gives_one_point`, `test_only_last_five_runs_count`,
  `test_t2_needs_eight_of_eight`, `test_sixteen_of_seventeen_is_red`, `test_survival_checks_count_for_dragon_stages_only`,
  `test_capped_at_99_until_run_without_xray`, `test_attempts_count_only_for_tried_stage`, `test_unknown_id_is_reported`
- [ ] `python3 -m unittest discover -s scripts -p 'test_skilltree.py'` schlaegt fehl
- [ ] `skilltree.py` umsetzen, Tests gruen, JSON fuellen (E1-E10, M1-M16, U1-U13, B1-B24, Lauf 1 und 2)
- [ ] Commit

### Task 2: Seiten und README-Balken

**Files:** Modify `scripts/skilltree.py`, `README.md`, `docs/ROADMAP.md`. Create (erzeugt) `docs/skilltree/{vanilla,ueberleben,blockmate,mods}.md`.

**Produces:** `python3 scripts/skilltree.py` schreibt; `--check` endet mit 1, wenn etwas veraltet ist.
README-Block zwischen `<!-- skilltree:start -->` und `<!-- skilltree:end -->`.

- [ ] Tests: `test_bar_has_twenty_cells`, `test_readme_without_markers_is_an_error`, `test_repo_pages_are_current` (laeuft gegen das echte Repo, damit prueft es auch die CI)
- [ ] umsetzen, erzeugen, „Simple Things" in der ROADMAP auf den Skilltree verweisen, Commit

### Task 3: Recherche

**Files:** Create `scripts/recherche.py`, `scripts/test_recherche.py`. Modify `scripts/toolbox.py`, `scripts/mc_agent.py`, `scripts/connector_agent.py`.

**Produces:**
- `search(query: str, source: str = "minecraft", limit: int = 5) -> dict`
- `read(title: str, source: str = "minecraft", section: str = "", max_chars: int = 3500) -> dict`
- beide: `{"ok", "value", "evidence", "detail"}`; Tools heissen `wiki_search` und `wiki_read`
- `_get(url: str) -> dict` ist die einzige Netzstelle, Tests ersetzen sie

- [ ] Tests: `test_search_returns_titles_and_urls`, `test_read_keeps_table_rows`, `test_read_one_section_by_name`,
  `test_missing_page_is_an_error_with_reason`, `test_network_down_is_retryable`, `test_unknown_source_is_refused`,
  `test_result_is_marked_as_information`, `test_second_read_uses_cache`
- [ ] umsetzen, beide Agenten anbinden, je eine echte Abfrage von Hand
- [ ] `bash scripts/check.sh --quick`, Commit, Push, CI ansehen

## Danach (eigene Plaene)

Schritt 2 Koerper (`body/`, AltoClef-Fork mit Testgeruest), Schritt 3 Drachenkampf und Ueberleben, Schritt 4 Auftragsbuch.
