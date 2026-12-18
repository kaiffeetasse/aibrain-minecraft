# Working rules for agents

Applies to everyone working here: Hermes, Claude Code, humans. Goal: **Blockmate**, a Minecraft companion.
What to do next is in [README](README.md#progress) and [ROADMAP](docs/ROADMAP.md).
The seven-step workflow is in [CONTRIBUTING.md](CONTRIBUTING.md); the rules about it are here.

## Checking

Each agent works in its own clone. Once after cloning:

```bash
scripts/check.sh
```

This also sets the author and the Git hooks (`.githooks`, [scripts/wache.py](scripts/wache.py)).

| Command | What | Time |
|---|---|---|
| `scripts/check.sh` | Ruff, skilltree current, and only unit tests for changed files | seconds |
| `scripts/check.sh --alles` | all fast Python and Java unit tests | 1 minute |
| `scripts/check.sh --java` | also build the mod and run logic tests (T1) | 1 minute, 10 the first time |
| `scripts/check.sh --labor U1.2` | also one test in the real game (T2) | 5 minutes |
| `scripts/check.sh --labor gruen` | explicitly all lab tests that were already green (not on every push) | 1 hour |
| `python3 body/lab/lauf.py --minutes 5` | short trial run in a fresh world, does not count | 8 minutes |
| `python3 scripts/nachtlauf.py` | full run (T3), entered and pushed, report in `docs/laeufe/` | up to 3 hours |

The full lab suite no longer runs on every push. For changes to `body/`, CI builds the mod and runs logic tests
(T1); the big lab suite (`gruen`) runs daily at 02:15 UTC or manually via `workflow_dispatch` (also a single test
like `U1.2`). Locally, the targeted fast tests are enough after small changes.

None of this needs an LLM. It needs Python 3.10 or newer, `ruff`, Java 21 and about 6 GB of free memory.
On Linux without a display, additionally `xvfb`; the lab uses it automatically.

What is checked without asking:

| When | What |
|---|---|
| Commit | Author `kaiffeetasse`, no tokens, keys, `.env`, IP or email addresses, no company name |
| Push | only `main`, `scripts/check.sh` green (targeted fast tests) |
| CI | fast tests, T1 for `body/`, the big lab suite daily or on demand, commit rules for every pushed commit (even without hooks), and every entry in `tests.json` names a test that exists |

If a hook refuses, fix the reason. `--no-verify` only when a human explicitly allows it.

## How an ability is created

1. Pick one open ability that is first under "Next up" and not assigned in
   [IN_ARBEIT.md](docs/IN_ARBEIT.md). **Only one.** Enter it there and push immediately, only then start.
   If this push is rejected, someone was faster: `git reset --keep HEAD~1`, `git pull --rebase`, check again.
2. Write the test first. It must be **red**, and for the right reason.
   - T1: decision as a pure function in `body/src/main/java/gg/kai/body/decide/`, model `Shield.java`
   - T2: scenario in the lab, model [body/lab/eat.py](body/lab/eat.py), add to `CHECKS` in [body/lab/lab.py](body/lab/lab.py)
   - Game rules come from [SPIELWISSEN.md](docs/SPIELWISSEN.md) (Minecraft 1.21.1), never from memory. If one is
     missing, look it up first and add it there. B14.1 calculated with a pre-1.18 rule and was still green.
   Existing tests and scenarios stay as they are. If one is wrong, do not change it; report it.
3. Change as little as possible until it is green. T2 means 8 of 8.
4. Enter the result: T2 with `python3 body/lab/lab.py <number> --write`, T1 by hand in `docs/skilltree/tests.json`.
5. Delete the line in `IN_ARBEIT.md`, run `git pull --rebase --autostash`, `scripts/check.sh` (for changed `body/`
   additionally the matching `--labor` test), then commit and push. The full lab suite is handled by the daily CI.

After three failed attempts, stop: revert the code, delete the line in `IN_ARBEIT.md`, note under "Open" in the
ROADMAP what was observed, and finish.

## Fixed rules

- **Only `scripts/skilltree.py` sets bars and checkmarks** from measured results. Never weaken a test to make it green.
- **Commands like `/give` only in the lab.** Never in real runs or on real servers.
- **Proof is the state on the server**, not the report of the bot or an agent.
- **Code first, model second.** Which model for what: [MODELLE.md](docs/MODELLE.md). Danger is always decided by the body.
- **Do not build while a run is active:** `python3 scripts/nachtlauf.py --frei` must exit 0.
- **Only stop programs you started yourself.** Lab and run clean up after themselves.
- **The brain only checks off what is measured** (`brain/arbeiter.py`), and costs 0 tokens without a model. Understanding
  first with rules (`brain/verstehen.py`); every new sentence gets a test there.
- **Never print or commit secrets.** The repo is public. No addresses, tokens, credentials.
- Read the known traps first: [ERKENNTNISSE.md](docs/ERKENNTNISSE.md).

## Git

- Author is `kaiffeetasse <qyp@web.de>`; `scripts/check.sh` sets it in the clone.
- Everyone works directly on `main`, without branches and pull requests.
- **Before every push, `scripts/check.sh` runs with the targeted tests for changed files.** The full lab
  test runs in CI daily (and on demand via `workflow_dispatch`), not on every push.
  If `WACKLIG` appears in the output, it belongs in the report even if everything is green in the end.
- Before: `git pull --rebase`, after: `scripts/check.sh`. A merge without conflicts can still break code.
- Only stage named files, **never `git add -A`**. No force push to `main`.
- After the push, look at the CI result. Red on `main` takes priority over everything else. If it was caused by your
  commit and cannot be fixed quickly: `git revert` and push.
