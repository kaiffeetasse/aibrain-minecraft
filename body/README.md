# body: the body of Blockmate

Fabric mod for Minecraft 1.21.1 (client). It walks, digs, builds, fights and eats on its own.
What to do is decided by the brain ([`brain/`](../brain/README.md)) through an interface in `gg.kai.body.api`.

**Origin:** [MiranCZ/altoclef](https://github.com/MiranCZ/altoclef), commit
`1f8e038befeaed44b8a053402c69127866c46a4e` (MIT, see [LICENSE](LICENSE)). The first commit in this folder
contains the unchanged source code; everything after that is ours:

```bash
git log --oneline -- body
```

## Building

Requires Java 21.

```bash
cd body && ./gradlew build
```

The jar is then in `body/build/libs/`. It contains [Baritone](https://github.com/cabaletta/baritone) (LGPL-3.0).

## Testing

| Level | What | Command |
|---|---|---|
| T1 | decisions as pure functions (`gg.kai.body.decide`), without Minecraft | `./gradlew test` |
| T2 | real game in a flat test world, each scenario 8 times | `python3 lab/lab.py U1.2` |
| T3 | real run in a fresh world, order "play through", no commands | `python3 lab/run.py` |

Before T2 and T3 once, and after every change to the mod:

```bash
./gradlew labCommands
```

The lab starts server and client itself, sets up the scenario, judges each run and stops both again.
It opens a Minecraft window, on Linux without a display an invisible one. Green means 8 of 8 in every scenario.
`--write` enters the result into the [skilltree](../docs/skilltree/survival.md). Logs: `run/client/lab.log` and
`run/server/lab.log`.

In CI, the build and logic tests (T1) run on every change to `body/`; the full lab suite runs daily or on demand
through the `body` workflow, not on every push.

**Everyday wishes:** `python3 lab/survey.py` plays what an ordinary player would ask for, once each, and writes
[CAPABILITIES.md](../docs/CAPABILITIES.md). An overview for finding gaps, not proof for the skilltree.

**Agent loop with a real model (costs tokens):**
`BLOCKMATE_AGENT_LAB=1 python3 lab/lab.py A1 --runs 1` runs a real two-tool request (`bring_item` then `come_here`)
and checks server state, the saved orders, and the agent token/cost metrics. Without `BLOCKMATE_AGENT_LAB=1` it
aborts before starting anything, so normal CI and the daily lab suite stay at 0 tokens.
`BLOCKMATE_AGENT_LAB_BUDGET` (default `0.02` USD) caps the spend.

**New test:** A scenario is a function `(lab) -> dict` with `ok`, model [lab/eat.py](lab/eat.py). Add it in
[lab/lab.py](lab/lab.py) under `CHECKS` with the number from the skilltree. Server commands like `/give` are allowed
only here, never in a real run.
