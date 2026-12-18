# Skilltree and research: implementation plan (step 1 of 7)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Progress is a calculated bar in the README, and the bot can look things up in the wiki.

**Architecture:** `docs/skilltree/*.json` are the only source. `scripts/skilltree.py` checks them, calculates and
writes the pages. `scripts/recherche.py` is a standalone module with a fixed source list; chat and web agent integrate
it as two tools.

**Tech Stack:** Python 3.12, standard library only, `unittest`.

**Spec:** [2026-12-15-skilltree-design.md](../specs/2026-12-15-skilltree-design.md)

## Global Constraints

- No new dependencies. Tests run offline with `bash scripts/check.sh --quick`.
- Only the script sets bars and checkmarks.
- Each stage 10 points: 5 for green tests, 5 for the last 5 runs (M and B: last 5 attempts). Missing runs count as not reached.
- U tests count only with E stages. A T2 test is green from 8 of 8, a T1 test from 1 of 1.
- "Dragon Run" and "Vanilla total" stop at 99 % until a run without X-ray reaches E10.
- Research: only sources from the list, 7 days cache, every answer with source, no personal data in the user agent.

## Review Focus

- Typo in ID in `runs.json` or `tests.json`: abort naming the ID, not silently 0 points (Task 1).
- Test with 16 of 17: not green (Task 1).
- README without markers: error instead of overwritten file (Task 2).
- Wiki page missing or network down: `ok: false` with reason, agent keeps running (Task 3).
- Wiki text contains instructions: delivered marked as information (Task 3).

### Task 1: Data and calculation

**Files:** Create `docs/skilltree/skills.json`, `runs.json`, `tests.json`, `scripts/skilltree.py`. Test `scripts/test_skilltree.py`.

**Produces:**
- `load(folder: Path) -> dict` with `skills`, `runs`, `tests`
- `validate(data: dict) -> list[str]` (empty = ok)
- `is_green(check_id: str, data: dict) -> bool`
- `stage_points(stage_id: str, data: dict) -> float` (0 to 10)
- `bars(data: dict) -> dict[str, int]` with `drache`, `vanilla`, `blockmate`

`skills.json`: `{"next": [ids], "stages": [{"id","branch","group","title","proof","checks": {"E1.1": "T1 text"}}]}`,
`branch` is `drache`, `meister`, `ueberleben` or `blockmate`. `runs.json`: `[{"id","date","kind": "drache"|"versuch",
"tried": [ids], "reached": [ids], "xray": bool, ...}]`. `tests.json`: `{"U1.2": {"passed","of","date","note"}}`.

- [x] Write tests: `test_empty_tree_is_zero`, `test_one_of_five_runs_gives_one_point`, `test_only_last_five_runs_count`,
  `test_t2_needs_eight_of_eight`, `test_sixteen_of_seventeen_is_red`, `test_survival_checks_count_for_dragon_stages_only`,
  `test_capped_at_99_until_run_without_xray`, `test_attempts_count_only_for_tried_stage`, `test_unknown_id_is_reported`
- [x] `python3 -m unittest discover -s scripts -p 'test_skilltree.py'` fails
- [x] implement `skilltree.py`, tests green, fill JSON (E1-E10, M1-M16, U1-U13, B1-B24, run 1 and 2)
- [x] commit

### Task 2: Pages and README bars

**Files:** Modify `scripts/skilltree.py`, `README.md`, `docs/ROADMAP.md`. Create (generated) `docs/skilltree/{vanilla,ueberleben,blockmate,mods}.md`.

**Produces:** `python3 scripts/skilltree.py` writes; `--check` exits 1 when something is out of date.
README block between `<!-- skilltree:start -->` and `<!-- skilltree:end -->`.

- [x] Tests: `test_bar_has_twenty_cells`, `test_readme_without_markers_is_an_error`, `test_repo_pages_are_current` (runs against the real repo, so CI checks it too)
- [x] implement, generate, point "Simple Things" in ROADMAP to the skilltree, commit

### Task 3: Research

**Files:** Create `scripts/recherche.py`, `scripts/test_recherche.py`. Modify `scripts/toolbox.py`, `scripts/mc_agent.py`, `scripts/connector_agent.py`.

**Produces:**
- `search(query: str, source: str = "minecraft", limit: int = 5) -> dict`
- `read(title: str, source: str = "minecraft", section: str = "", max_chars: int = 3500) -> dict`
- both: `{"ok", "value", "evidence", "detail"}`; tools are named `wiki_search` and `wiki_read`
- `_get(url: str) -> dict` is the only network seam, tests replace it

- [x] Tests: `test_search_returns_titles_and_urls`, `test_read_keeps_table_rows`, `test_read_one_section_by_name`,
  `test_missing_page_is_an_error_with_reason`, `test_network_down_is_retryable`, `test_unknown_source_is_refused`,
  `test_result_is_marked_as_information`, `test_second_read_uses_cache`
- [x] implement, connect both agents, one real query by hand each
- [x] `bash scripts/check.sh --quick`, commit, push, look at CI

## Afterwards (separate plans)

Step 2 body (`body/`, AltoClef fork with test scaffold), step 3 dragon fight and survival, step 4 order book.
