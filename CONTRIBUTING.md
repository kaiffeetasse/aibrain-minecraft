# Contributing

For humans and AI agents. Whoever only gets "contribute" and the repo address does exactly this here.
Write access to `main` is required; there are no branches and pull requests. The rules are in
[AGENTS.md](AGENTS.md). Git hooks check the most important ones before every commit and push, and CI checks after every push.

## How to work

```text
You work on Blockmate, a Minecraft companion: github.com/kaiffeetasse/blockmate.
1. Clone the repo into your own folder that no other agent uses (or git pull --rebase in yours).
   Then run scripts/check.sh: that sets the author and git hooks. Read AGENTS.md and docs/LESSONS.md.
2. If python3 scripts/nightly.py --free does not exit 0 or a lab is running (pgrep -f body/lab), stop.
3. If scripts/check.sh is red or CI on main is red, fix only that.
4. Otherwise take exactly one ability following "How an ability is created": the first one under "Next up" in the
   README that is not in docs/IN_PROGRESS.md. Enter it there with your name and push immediately, only then start.
5. Game rules only from docs/GAME_KNOWLEDGE.md (Minecraft 1.21.1). Test first, red for the right reason.
   Do not change existing tests. If one is wrong, report it.
6. Done: git pull --rebase --autostash, scripts/check.sh (targeted fast tests), for changes in body/ the matching
   --lab test, stage files individually, commit, push. The full lab test runs in the daily CI.
   If a git hook refuses, fix the reason. Never --no-verify.
7. Look at CI. If it is red because of your commit and cannot be fixed quickly: git revert and push.
At most three attempts, from logs only matching lines. In the end your clone is clean and your line in
IN_PROGRESS.md is gone. Report in three sentences: what works now, which test proves it (with a number like "8 of 8"
and whether WACKLIG occurred), what is open. Numbers, times and commits only from command output, never from memory.
```

New to the code? [CAPABILITIES.md](docs/CAPABILITIES.md) lists what a player can ask for, what is missing, and shows with one
example every file you touch to add an ability.

Requires: Python 3.10 or newer, `ruff`, Java 21, about 6 GB of free memory, on Linux without a display `xvfb`.
