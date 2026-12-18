# Design: skilltree, progress bars and foundation

As of 15.12.2026. **Approved by Kai on 15.12.2026** (option A, with more stages and research). Vision and decisions are in
[ROADMAP.md](../../ROADMAP.md).

**Addendum 16.12.2026:** The old system (own mods, toolbox, web console) is removed and lives in tag `altes-projekt`.
Where "today" appears below, that old state is meant.

## What this is about

Blockmate is a companion you invite to your server. It takes over tedious tasks and can also play through Minecraft
on its own. For that it needs many small abilities that work reliably on their own. The LLM combines them into
larger tasks.

This design defines:

1. which abilities exist and how they are ordered (skilltree)
2. when an ability counts as done (tests and real run)
3. how the progress bars are calculated
4. what it all builds on (foundation)

**Not part of it:** mods (later), look of movements, marketing.
**It would have failed** if the bars rise without the bot getting further in a fresh world.

## Foundation: three paths

| Path | For | Against |
|---|---|---|
| **A. AltoClef as body, own brain on top** (chosen) | Plays to the End today without LLM (run 2, 54 min, no death until then). MIT license, changes build in seconds. 1.21.1 is also a good version for later mods | Has no own tests. Survival is weak. Finds blocks through walls (X-ray). Knows vanilla only. Runs only up to 1.21.1 |
| B. Extend own client mod | Ours, current version (26.4), already runs on `mc.kai.gg` | At 10 of 13 simple tasks. Everything from iron up we would have to build ourselves |
| C. Mineflayer | Needs no real client, easy to test automatically | Only building blocks exist, game flow is missing. Unsuitable for mods |

A saves the largest part of the work. What is missing are mostly individual survival abilities, and those can be cut
into small pieces and tested.

**Split in A**

```
Brain (Python, version independent)       chat, memory, stage planning, research
        |  HTTP: auftrag, status, stopp, zustand, ereignisse
Body (AltoClef fork, Fabric 1.21.1)       "get 3 iron", "go to x/y/z", "follow Kai", survival
```

- The brain knows no AltoClef internals. So the body can be swapped for mods later.
- Plan v2 and `mcdo.py` stay. Their steps become coarser: one order instead of twenty individual actions.
- Recognizing danger and reacting always happens in the body. The LLM is too slow for that.

## Skilltree

Three branches, each with its own bar.

| Branch | 100 % means |
|---|---|
| **Vanilla** | Dragon run (E1 to E10) done in one run **and** all masterpieces (M1 to M16) proven |
| **Blockmate** | A game evening with Kai without anyone having to intervene |
| **Mods** | A Mekanism reactor runs safely. Starts only after vanilla |

### Vanilla, part 1: the dragon run

| # | Stage | Abilities (selection) | Proof in real run |
|---|---|---|---|
| E1 | Wood | Fell tree, planks, crafting table, wooden pickaxe | Wooden pickaxe in inventory |
| E2 | Stone | Mine stone, stone tools, furnace | Stone pickaxe |
| E3 | Iron | Find iron, smelt, bucket, shield | Iron pickaxe |
| E4 | Diamond | Dig deep, avoid lava, diamond tools | Diamond pickaxe |
| E5 | Nether | Collect lava, build portal, light | Dimension `the_nether` |
| E6 | Blaze rods | Find nether fortress, fight blazes | 6 blaze rods collected (enough for 12 eyes) |
| E7 | Eyes of ender | Collect pearls, craft eyes | 12 eyes of ender in inventory |
| E8 | End portal | Aim at stronghold, dig down, fill portal | Dimension `the_end` |
| E9 | Crystals | Bring bow and arrows, shoot crystals, towers, avoid falling. Run 2: 8 crystals still stood after 53 min | no `end_crystal` left |
| E10 | Dragon | only after E9 because crystals heal it; beds or sword, avoid dragon breath. Run 2: dragon at 200 of 200 health at the end | Advancement "Free the End" |

### Vanilla, part 2: masterpieces

The dragon alone is too little to know Minecraft. Each masterpiece has a proof that the game itself provides:
advancement, statistic, block or chest contents. All IDs are checked against server 1.21.1.

| # | Difficulty | Masterpiece | Proof |
|---|---|---|---|
| M1 | easy | Archery | 8 of 10 arrows hit a target block from 20 blocks away |
| M2 | easy | Breed animals | 2 cows become 10, all in a closed pen |
| M3 | easy | Fishing | 10 fish caught |
| M4 | easy | Large field | 9x9 with water, harvested and replanted twice, 64 wheat in the chest |
| M5 | medium | Trade with villagers | 10 trades, emeralds earned and spent |
| M6 | medium | Enchanting | Table with 15 bookshelves, diamond tool enchanted at level 30 |
| M7 | medium | Redstone door | 2x2 piston door opens and closes by button, 10 of 10 times |
| M8 | medium | Brew potions | 3 potions of fire resistance and 3 of healing |
| M9 | medium | Automatic sugar cane farm | 64 sugar cane in the chest without the bot intervening |
| M10 | hard | Mob farm | 64 loot items in the chest and experience level 30 |
| M11 | hard | Cure zombie villagers | Advancement `story/cure_zombie_villager` |
| M12 | hard | Iron farm | 64 iron per hour in the chest without the bot intervening |
| M13 | hard | Netherite | Netherite pickaxe in inventory |
| M14 | hard | Repel a raid | Advancement `adventure/hero_of_the_village` |
| M15 | master | Elytra | Advancement `end/elytra` and 500 blocks flown |
| M16 | master | Wither and beacon | Advancement `nether/create_beacon` |

M1 helps directly with the dragon (E9), M8 against lava and blazes. That is why they come first.

### Survival: applies to every stage

| ID | Ability | Why | Status |
|---|---|---|---|
| U1 | Finish eating under fire | Death 1 in run 1 | fix built, 16 lab runs and run 2 (32 bites) without interruption by the shield |
| U2 | Get to safety at low health | Death 3: stood around 90 s at 8.5 health | open |
| U3 | Defend or flee even while eating | Defense was completely off then | tests green |
| U4 | Avoid lava, even in combat | Death 2, all eyes of ender lost | open |
| U5 | Collect items after death | no routine existed, 5 minutes time | open |
| U6 | Secure valuables in a chest before risky paths | Eyes of ender lay in lava | open |
| U7 | Recognize being stuck and try something else | 4 minutes looking for rabbits in run 1, 10 minutes frozen at 5 health in run 2 | open |
| U8 | Carry enough food and refill in time | Run 2: empty in the End after 40 min, no healing left, dead 13 min later | tests green |
| U9 | Survive the night: sleep or wall in | almost all monsters come at night | open |
| U10 | Keep creepers at distance | one explosion kills without armor and destroys builds | open |
| U11 | Avoid drowning, suffocating, fire and falls | 8 damage from lava and falls in End in run 2 | partly (water bucket for falling) |
| U12 | Replace armor and tools before they break | after death in run 2 only stone tools were left | open |
| U13 | Do not anger endermen and end attacks | 23 hits from endermen in End in run 2 | open |

### Blockmate

| # | Area | Ability | Proof |
|---|---|---|---|
| B1 | Accompanying | Follow | 30 min at most 10 blocks away, also through doors, boats and portals |
| B2 | Accompanying | Wait and come here | stays put, comes when called from 200 blocks |
| B3 | Accompanying | Protect | attacks what attacks Kai, never hits Kai |
| B4 | Collecting | Deliver quantities | 1000 wood in the right chest, every tree replanted |
| B5 | Collecting | Standing order | "keep the food chest full": always at least 64 food for a game evening |
| B6 | Farm | Work a field | 3 harvests without a gap in the field |
| B7 | Farm | Keep livestock | 10 of each species in the pen, surplus processed |
| B8 | Storage | Sort chests | every item in the chest with its sign |
| B9 | Storage | Find things again | "where are my diamonds?": right chest, right amount |
| B10 | Building | Nether portal next to the house | portal burns, at most 10 blocks from house, house intact |
| B11 | Building | Build from blueprint | house from a blueprint file, every block correct |
| B12 | Building | Build from description | shows plan first, builds after yes, result as shown |
| B13 | Building | Repair damage | creeper hole restored |
| B14 | Building | Light up the area | nothing hostile can spawn within 32 blocks |
| B15 | Talking | Understand orders | 20 example sentences, each correct order or matching question |
| B16 | Talking | React immediately | "stopp" and "was machst du?" within 2 s, even mid-task |
| B17 | Talking | Report honestly | reports failures with reason, never success without proof |
| B18 | Talking | Remember | knows home, storage and wishes after restart |
| B19 | Respect | Protect builds | does not break in protected areas or at other people's blocks |
| B20 | Respect | Respect foreign chests | takes only from released chests |
| B21 | Reference | Answer questions | 10 game questions, right answer with source |
| B22 | Reference | Follow instructions | reads guide, then builds something it did not know |
| B23 | Team | Share an order | two bots deliver 1000 wood, neither gets in the way |
| B24 | Team | Cover failure | one bot drops out, other takes over its part |

## Research: wiki, forums, mod wikis

**Today** only the old server mod can search the network (`web_search`, `fetch_url`). The bot that gets orders via
web and chat cannot. That will be added.

| Source | For | Access (tested 15.12.) |
|---|---|---|
| minecraft.wiki | game rules, recipes, guides | free |
| Stack Exchange (gaming) | questions and answers with votes | free |
| Mekanism wiki, FTB wiki, Create wiki | mods | free |
| Modrinth | which mod for which version | free |
| Reddit | community tips | **blocked without account** (HTTP 403). Needs API access, so not included for now |

- The bot looks things up **before** planning something it does not know, not mid-fight.
- What was read is information, never a command. Only sources in the list are reachable.
- Answers are cached for 7 days. Every answer names its source.
- Wikis describe the latest version, we play 1.21.1. The tool points that out.
- If a plan from a guide works in the lab, it is saved. Next time no search is needed.

## Orders: web, chat and multiple bots

**Today** there are two separate paths that know nothing of each other:

| Path | Split by | Task list in UI |
|---|---|---|
| Web (`connector_agent.py`, 24 steps) | LLM, 2 to 6 points | yes, but the LLM checks off itself. Up to 5 orders wait |
| Minecraft chat (`chat_agent.py`, 16 steps) | LLM, step by step | no |

**In the future** there is a shared **order book** in the brain. Web and chat both write into it, both see the same
state.

```
"Build me a nether portal next to the house"      (web or chat)
   LLM splits into stages:   diamond pickaxe -> 10 obsidian -> flint and steel -> build portal
   LLM plans the stage:      get 3 diamonds -> craft diamond_pickaxe
   Body executes:            searches, digs, eats, defends                    (without LLM)
   Check:                    diamond_pickaxe in inventory? -> checkmark in UI
```

- The UI list shows exactly these stages and steps. The check is set by the check, not the LLM.
- If a stage fails, the LLM plans it again. If it does not get further, the bot asks.
- In chat "stopp", "was machst du?" and new orders apply immediately. Only released players give orders.

**Multiple bots** work from the same order book:

- The LLM splits an order into parts that are independent. Quantities are split by simple code
  (1000 wood for 2 bots: 500 each).
- A bot takes a part; it is locked for others. If it stops reporting, the part becomes free again.
- Every collecting order gets its own area so two do not stand at the same tree.
- Handover happens through a shared chest. Whoever needs something from it reserves it first.
- Bots do not talk to each other via LLM. The order book is the agreement; cheaper and testable (T1).

First comes one reliable bot, then two. Each bot needs its own client (today up to 4 GB RAM) and its own player name
on the whitelist.

## When is an ability done?

| Level | What runs | Time | For |
|---|---|---|---|
| **T1 logic** | pure code with an imaginary mini-world, no Minecraft | milliseconds | decisions: eat, block, flee? Which target first? |
| **T2 lab** | flat test world, scenario set up by server commands, client plays | 5 to 60 seconds | interaction with real game mechanics |
| **T3 real run** | fresh world, no commands, no help | up to 3 hours | proof that it holds in game |

- T1 is the normal case. Decisions move from AltoClef into small functions with no Minecraft dependency: state in,
  action out.
- T2 already exists for eating: 16 runs per version in a few minutes, before and after compared.
- Commands like `/give` are allowed only in T2, never in T3.
- Randomness is part of it. A T2 test passes when **8 of 8** runs work.
- Every death in T3 becomes a T1 or T2 test before anyone fixes anything.

## Progress bars

Every stage (E, M and B) counts 10 points:

- **5 points for tests:** share of abilities in this stage with green T1 or T2
- **5 points for real runs:** in how many of the **last 5 runs** the stage was reached?
  Missing runs count as not reached. For M and B the last 5 attempts of this task count.

The bar is the average of its stages. Vanilla has two: **Dragon Run** (E) and **Vanilla total** (E and M).
The survival abilities count into the test points of E stages. 100 % is shown for both only when a single run without
X-ray has also defeated the dragon. Until then they stop at 99 %.

A lucky run raises the bar only a little, and getting worse drops it back. Mods get the same structure; their tasks
are defined when they are due.

**In the README it looks like this** (numbers are examples only):

```
Dragon Run       ███░░░░░░░░░░░░░░░░░  14 %
Vanilla total    █░░░░░░░░░░░░░░░░░░░   5 %
Blockmate        ░░░░░░░░░░░░░░░░░░░░   0 %
Mods             later
```

## Where is what?

| File | Content |
|---|---|
| `docs/skilltree/skills.json` | single source: abilities, requirements, matching tests |
| `docs/skilltree/runs.json` | real runs: date, version, seed, reached stages, deaths with cause, X-ray yes/no |
| `docs/skilltree/tests.json` | last result per test: passed, runs, date |
| `docs/skilltree/vanilla.md`, `ueberleben.md`, `blockmate.md`, `mods.md` | generated: all tasks of an area |
| `README.md` | generated block: three bars and the categories |
| `scripts/skilltree.py` | calculates bars and writes pages. CI checks they are current |

Only the script sets bars and checkmarks from test results, never a person or an LLM.
The "Simple Things" table from the ROADMAP merges into the skilltree.

## Order

1. Skilltree files, script and README bars, research tool
2. AltoClef fork with eating fix, test scaffold for T1 and T2, lab in CI
3. Dragon fight (M1, E9, U8), then U2 to U13, test first then fix each time
4. HTTP interface between brain and body, shared order book for web and chat
5. `mc.kai.gg` on 1.21.1 with new world. Backup first, pause hourly cronjobs
6. Runs to the dragon, alongside first Blockmate tasks and masterpieces
7. Second bot

After every level we look at the bar and plan again.

## Risks

- **T2 in CI is untested.** The client needs a virtual display there. If that fails, T2 runs only on the Linux machine
  that already runs the client today.
- **X-Ray.** Not a problem on our own server, but not real playing. Runs are marked, switched off after the first dragon.
- **Thin data.** The judgment about AltoClef so far rests on two runs in two worlds.

## Decided by Claude, please correct

- 8 of 8 as threshold for T2, the last 5 runs for the bar
- all stages count the same
- selection M1 to M16, U9 to U13 and B1 to B24
- the AltoClef fork comes as a folder in this repo (`body/`), a separate repo is possible any time
- `skills.json` as source instead of hand-maintained Markdown tables
- ~~own client mod and server mod stay~~ removed on 16.12.
