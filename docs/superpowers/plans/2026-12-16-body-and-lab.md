# Body and lab: implementation plan (step 2 of 7)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** AltoClef with the eating fix lies in `body/`, and every change to it is checked in CI with logic tests and a
real game.

**Architecture:** `body/` is its own Gradle build (Java 21, Minecraft 1.21.1). Decisions lie as pure functions in
`gg.kai.body.decide`. The lab starts test server and client directly from the build, sets up the scenario via RCON
and evaluates the client's log lines.

**Tech Stack:** Fabric Loom, Yarn 1.21.1+build.3, JUnit 5, Python standard library, `xvfb` in CI.

**Spec:** [2026-12-15-skilltree-design.md](../specs/2026-12-15-skilltree-design.md)

## Global Constraints

- Origin: `MiranCZ/altoclef`, commit `1f8e038befeaed44b8a053402c69127866c46a4e`, MIT. `LICENSE` stays, origin is in `body/README.md` and `NOTICE`.
- First commit is the unchanged source code, our changes come after. So what is ours stays visible.
- `gg.kai.body.decide` imports nothing from `net.minecraft`, `baritone` or `adris`.
- Lab switch only with `-Dbody.lab=true`. Without the switch the mod reads no command file and writes no measurement lines.
- Server commands exist only in the lab. Test server and RCON listen only on 127.0.0.1, RCON password random per start.
- T2 is green at 8 of 8. Only `lab.py --write` writes `tests.json`.

## Review Focus

- Client or server do not start: lab ends with error and last log lines, does not hang (Task 3).
- Run without a single bite: counts as not done, not as "no interruption" (Task 3).
- Bot dies during test: not done (Task 3).
- Lab aborted: server and client do not keep running (Task 3).
- Client jumps straight to server at start: AltoClef is ready anyway (Task 1).

### Task 1: build `body/`

**Files:** Create `body/` (source, `build.gradle`, `settings.gradle`, `gradle.properties`, wrapper, `LICENSE`, `README.md`). Modify `NOTICE`, `.gitignore`.

- [x] take over unchanged source, `cd body && ./gradlew build` produces `build/libs/altoclef-*.jar`, commit
- [x] `fabric.mod.json`: set `environment` to `client`. `AltoClef` starts without title screen as soon as no loading screen is left, and only once. Commit

### Task 2: shield decision as T1

**Files:** Create `body/src/main/java/gg/kai/body/decide/Shield.java`, `body/src/test/java/gg/kai/body/decide/{ShieldTest,PureTest}.java`. Modify `chains/MobDefenseChain.java`, `chains/FoodChain.java`.

**Produces:** `Shield.raise(Shield.Situation s) -> boolean` with `record Situation(boolean allowed, boolean hasShield, boolean coolingDown, boolean canStop, boolean potionFlying, boolean projectileClose, boolean biting)`

- [x] `ShieldTest`: raises at nearby arrow; never mid-bite; not without shield, in cooldown, with flying potion, while path must not be interrupted, without arrow
- [x] `PureTest`: no file in `decide` imports `net.minecraft`, `baritone` or `adris`
- [x] implement, `MobDefenseChain` uses the function, `./gradlew test` green, commit

### Task 3: lab as T2

**Files:** Create `body/src/main/java/gg/kai/body/lab/Lab.java`, `body/lab/{lab.py,world.py,eat.py,test_eat.py}`. Modify `body/build.gradle` (runs `labServer`, `labClient`, task `labCommands`), `scripts/check.sh`.

**Produces:**
- `world.Lab` as context manager: starts both, `rc(*commands) -> list[str]`, `mark() -> int`, `lines(mark) -> list[str]`, always stops both
- `eat.judge(lines: list[str], died: bool) -> dict` with `ok`, `bites`, `by_shield`, `other`, `died`
- `python3 body/lab/lab.py U1.2 --runs 8 [--write]`, exit 0 only at 8 of 8 in every scenario

- [x] `test_eat.py`: abort by shield is red; completed bites are green; no bite is red; death is red; another abort is named but does not count against U1.2
- [x] implement, locally 8 of 8 with 1 and 2 archers, counter-check with fix off must be red, commit

### Task 4: CI

**Files:** Create `.github/workflows/body.yml` (own workflow because path filter only works per workflow).

- [x] job `build`: `./gradlew build` with Java 21, jar as artifact
- [x] job `lab`: U1.2 with `xvfb-run`, logs as artifact on failure
- [x] Both only when `body/` or the workflow changed: hourly cron pushes must not start a game
- [x] push, both jobs green, update `tests.json` and skilltree
