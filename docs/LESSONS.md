# What we learned from the old project

From 6 to 15 December 2026 our own bot ran here: own server mod, own client, Python tools, hourly agents.
It was replaced by [AltoClef in the `body/` folder](../body/README.md). This is what remains.
The old state is saved as a tag, see [below](#where-the-old-code-lives).

## Why we started over

- After nine days the own bot managed 9 to 10 of 13 basic tasks. AltoClef reached the End on the second attempt.
- An LLM that controls every single step is too expensive and too slow. It should plan, not run.
- A lot of work went into a single world: coordinates, tunnels, portal plans. None of it helped in the next one.

## Checking

| Rule | What happened |
|---|---|
| **Only the server counts as proof** | The agent reported "shelter built and verified". None stood; its samples had hit natural rock |
| **Measure growth, not stock** | A test passed without any action because wood and sword were already in the inventory |
| **Every measurement needs a counter-check** | "783 of 783 solid" for an area with a known cave: the measuring device was blind |
| **No answer is not a no** | Unloaded areas and empty answers were read as "there is nothing" |
| **Check families** | Oak wood was required, the world was a spruce forest. Check endings like `_log` |
| **Check the result, not the shape** | A dirt hole passed as a "hut": roof closed, walls closed. Nothing was built |
| **Can the test ever pass?** | Fight tests ran on `peaceful`. No monster appears there |
| **On `peaceful` nothing hurts** | A bot blew itself up next to a crystal and had full 20 health afterwards. On `easy` it had 15 |
| **Always fresh test world** | The old test world was felled empty and hollowed out. The bot's cached map must go too |
| **Measure the delivery at the receiver too** | "Brought 5 dirt", but the player had 0: thrown too far and in the wrong direction |
| **Count setup failures separately** | "Server was gone" is not a failure of the bot |
| **Never let an agent phrase times and evidence** | An agent invented times and a commit. Both come from command output |

## Playing

On the right is the test from the [skilltree](skilltree/survival.md) that guards the rule.

| Rule | Test |
|---|---|
| Lava and water flow into every freshly dug cell, including your own. Seal open sides immediately. This cost several full inventories | `U4.3` |
| A place to stand needs solid ground. "Air" above lava is not | `U4.1` |
| The bot cannot get out of water with a steep bank on its own. Break or pile up bank blocks | `U11.4` |
| Calculate how many pickaxes digging needs before starting. A stone one lasts 131 blocks | `U12.3` |
| Obsidian only forms from lava **sources**. A basin with 25 lava blocks had exactly one | `E5.1` |
| Keep at least 3 blocks distance when pouring, behind a corner. Check line of sight first, not just distance | `E5.2` |
| The next search hit is often the unreachable one, e.g. under stone or water | `E1.1` |
| Pillars in mines and shipwrecks are also logs. With more than 3 blocks of dirt or water above, it is not a tree. Not in the Nether | `E1.1` |
| Turning around and throwing in the same moment throws in the old direction. Look first, wait a few ticks, then throw | `B15.3` |
| The server kicks players who chat too fast: 20 points per message, 1 point back per tick, stop at 200 | `B16.2` |
| After a kick Minecraft stays in the menu, and it does not write the reason for a refusal to the log. The brain restarts it and asks the server itself | `test_game.py` |
| If items disappear on delivery, the bot may also have died. If its position jumps far away at the same moment, it does not count as delivered | `test_worker.py` |
| "STOOOPPP" and "no, leave it" are also stop. What should stop must never ask a model first | `B16.1` |
| Always fell whole trees and collect loot immediately | `E1.2` |
| Dirt can only be dug when there is air above it. Remove grass and snow first | `M4.2` |
| Since 1.18 monsters spawn in the overworld only at block light 0, no longer up to 7. A torch therefore protects 13 steps, not 6. The first torch plan placed three times as many as needed | `B14.1` |
| Reuse the crafting table. Tools are used, not consumed, so plan for one | `E1.3` |
| A house is finished when floor, walls, roof, door and light are right and nothing floats | `B11.3` |
| Baritone does not place doors or wall torches ("Missing materials"). The body places them itself: view direction decides where door and stairs face, the clicked face the half, and log axis the axis | `B11.1` |
| When placing, the server only checks reach, not sight. If the bot stands in the target cell itself, it fails | `B11.2` |
| From its own roof Baritone finds no way down mid-build, cause open. The body walks to the next edge and jumps | `B11.4` |
| Never put scaffolding in plan cells or in the interior: Baritone places it on the next path or locks itself out. At the end the bot removes it itself from the ground | `B11.4` |
| Protection rules for Baritone belong in the default behaviour state. Set only in settings, they are gone after the first `pop()` | `B19.2` |
| Never break other people's builds. What the bot built itself it must still know after a restart | `B19.1` |
| The server ignores a recipe-book click for a recipe the player has not unlocked yet. No error, it just waits forever ("make me 8 torches" without ever having had a stone pickaxe). Then craft by hand | `survey.py --only craft-torch` |
| A chest window opens empty, its contents arrive later. Until then every slot looks free and a click swaps items instead of adding them. Wait until the server has sent the contents | `B20.3` |
| When counting what went into a chest, count only chest slots. Wood laid into the crafting grid counted too, and the order was "done" before anything was in the chest | `B20.3` |
| For Minecraft a chest is not a full block. Code that remembers "what I placed" via `isSolidBlock` forgets chests, and the bot then treats its own chest as someone else's | `B20.3` |
| If he crafts something on the way, the stock changes for other reasons. Measure the result itself (what is in the chest), not what is missing from the inventory | `test_worker.py` |
| An open question must not swallow the next sentence. After a blueprint search without a match every further order was added to the search, and the bot did nothing else | `test_worker.py` |
| Danger comes before work, in the same moment. Code in the body decides that, never a model on the network | `U3.1` |

Knowledge about ores, light, building style, redstone, potions and farms: [GAME_KNOWLEDGE.md](GAME_KNOWLEDGE.md).

## Cost

Measured on 8 December with `deepseek-chat`:

| Task | Tokens |
|---|---|
| Collect 10 wood, LLM controls every step | 28,000 |
| 8 torches | 305,000 |
| Stone pickaxe | 623,000 |
| **Mine 10 stone, bot gets stuck, nobody notices** | **3,900,000** (0.69 USD, not a single stone) |
| Collect 20 wood, finished program | **0** |

It follows:

1. **Without LLM first.** Everything that can be written as a rule is code.
2. **Measure progress.** If inventory, position and goal do not change three times, abort and report (`B17.3`).
3. **At most 15 tools** for small models, otherwise they choose wrong.
4. **Waiting needs its own tool.** Otherwise the model asks every two seconds whether the wheat is ripe.
5. **Track spend; cap only if wanted.** Budget is information by default, `BLOCKMATE_BUDGET_USD` sets a hard limit. Which model for what is in [MODELS.md](MODELS.md).

## Agents working alone

- **Only one at a time.** Two runs on the same machine interfere with world, client and git.
- **Stage deliberately**, never `git add -A`. That once included 174 lines of someone else's unfinished work.
- **Check after every pull.** A merge without conflicts removed `import os`, after which nothing ran anymore.
- **Logs do not belong in the repo.** Otherwise the folder is never clean and `git pull` aborts.
- **Read the cause before a restart.** With an expired login a watchdog restarted the client every 13 minutes.
- **Memory limit at least 2 GB above the Java heap**, otherwise the system kills the client without a message.
- **Hourly is too often.** Seven schedules ran against a shared lock. Better once a day thoroughly.

## Where the old code lives

Everything is in tag `old-project`. List and view a file:

```bash
git ls-tree --name-only old-project
git show old-project:README.md
```

| Needed for | Look there |
|---|---|
| Order book, web UI (step 4) | `web/src/components/` (map, inventory, log), `web/src/lib/live-hub.ts` |
| Chat in game (B15 to B17) | `scripts/chat_agent.py`, `scripts/connector_agent.py` |
| Check house (B11) | old house acceptance script with tests |
| Sign-in with Microsoft account (step 5) | `scripts/mc_token.py`, `scripts/launch_fabric.py` |
| Services on Linux | `ops/`, `deploy/systemd/` |

The earlier, detailed docs (2,500 lines of individual findings) were removed earlier:
`git show 1c5f745^:docs/LEARNINGS.md`.
