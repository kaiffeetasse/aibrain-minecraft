# Roadmap

As of 18.12.2026. The only task list. What the bot can and cannot do is in the [skilltree](skilltree/vanilla.md).

## Goal

**Blockmate: a companion you invite to your server.** It takes over what you do not feel like doing.
Being able to play through on its own is an ability, not the purpose.

| Topic | Decided |
|---|---|
| Play style | like a real player, no cheats. Reading wikis and guides is allowed |
| Order | vanilla first, then mods (e.g. "build a nuclear reactor" with mod wiki research) |
| Body | AltoClef fork in [`body/`](../body/README.md), Minecraft 1.21.1 |
| Planning | The LLM plans each stage anew. Within a stage everything runs without an LLM |
| Progress | An ability counts through a test **and** a real run in a fresh world |
| 100 % vanilla | Dragon run in one continuous run without X-ray, plus 16 masterpieces |
| World | `mc.kai.gg` runs on 1.21.1, world from 16.12.2026. The old one is deleted, there is no backup of the new one yet |

Reasons are in the [design](superpowers/specs/2026-12-15-skilltree-design.md).

## Steps

- [x] **1. Skilltree and research** ([plan](superpowers/plans/2026-12-15-skilltree-and-research.md))
- [x] **2. Body and test lab** ([plan](superpowers/plans/2026-12-16-body-and-lab.md)). Eating under fire:
  16 of 16, without the fix 0 of 6
- [x] **Cleanup.** Old system removed, [lessons](LESSONS.md) carried over, real run with one command
- [ ] **Switch Hermes over** with the [assignment](HERMES.md)
- [x] **4. Brain:** HTTP interface to the body, an order book for web and chat, new lean web UI
  ([plan](superpowers/plans/2026-12-16-brain-and-joining.md)). Joining: [README](../README.md#join-in)
- [ ] **Agent layer:** deterministic tools with a cheap LLM planner, so Blockmate can handle open-ended requests
  reliably and at low token cost ([plan](superpowers/plans/2026-12-18-agent-layer.md))
- [x] **5. `mc.kai.gg` on 1.21.1**, new world. The bot was on it on 16.12. and collected wood
- [x] **Continuous operation:** UI with sign-in, "Join" and "Leave" ([guide](OPERATIONS.md)). Running since 16.12. on the
  Linux machine, the old console is switched off
- [x] **UI, step 1:** like a chat, agents on the left, one per server. Orders as a list that it checks off, plus an
  overview with map and inventory, memory and settings. Only one plays at a time
- [ ] **UI, step 2:** multiple agents at the same time. One Minecraft per agent with its own port, as many as
  memory allows (about 3 GB per agent). The list and `manager.py` are already built for this
- [ ] **Ready for an inhabited server:** [protecting builds](#b19-protect-builds) and [remembering](#b18-remember) are
  done in tests; still worth reviewing in real play
- [ ] **3. Dragon fight and survival:** M1 bow, E9 crystals, U8 food, U3 defense while eating are done; then U2 to U13.
  Running alongside over time
- [ ] **6. Runs to the dragon**, alongside first Blockmate tasks
- [ ] **7. Second bot**

## Next up

Also see the generated **Next up** line in the [README](../README.md#progress) from `docs/skilltree/skills.json`.

### B14 Light up the area (in progress, Hermes)

`B14.1` (T1) is green: as few torches as possible for an area. `B14.2` (T2) is still open: find dark spots and
light them.

### U2 Get to safety at low health (done in tests)

**Problem:** Run 1 stood around for 90 seconds with 8.5 health and then died. Run 3 died after 90 seconds with 8.5
health. `U2.3` is green: continue while hurt as long as no enemy is in sight.

**Done:** `U2.1` (T1) is green: `decide/Retreat.java` decides when to retreat by health, enemies and food.
`U2.2` (T2) is green: `RetreatTask` runs away, walls itself in with cobblestone, eats and heals, then breaks out and
continues (lab scene "Rueckzug und heilen", 8 of 8). Real-game proof still open.

## Longer-term proposals

### B19 Protect builds

Done in tests. `B19.1` and `B19.2` are green: paths go around the house, foreign builds and protected areas are left alone.

### B18 Remember

Done in tests. `B18.1` and `B18.2` are green: memory survives a restart, "go home" works.

### B22 External schematics and blueprint library

Plan: [2026-12-18-schematics-and-blueprints.md](superpowers/plans/2026-12-18-schematics-and-blueprints.md)

Imported `.schem`/`.litematic` plans for multi-storey houses, farms, redstone and decorations become internal plans,
are validated for 1.21.1 and shown before building. Licences do not matter for this personal project. `B11`/`B12`
stay the fallback; `B22` covers the imported path.

Working now: NBT/Litematica/Sponge importer, palette/cells plans in the body plus shared plan folder, search and
download adapters for Abfielder and MineSchematic, scoring with optional small model calls, chat follow-ups,
preview/yes flow, and tests. Late placement now covers water buckets, farmland tilled with a wooden hoe, common
crops and common redstone blocks, so simple farm blueprints import and build. MineSchematic downloads currently
return a CAPTCHA wall, so Abfielder is the download fallback. The body also serves `GET /plaene` with built-in, curated and imported plans; `plans/index.json` indexes the
built-in catalogue, the UI lists plans with source/tags/size/materials/simplifications and can search/download
plans directly. Curated plans come from Abfielder (`web_tiny_starter_home`, `web_medieval_house`,
`web_sugar_cane_farm`). Newer/modded block IDs are mapped or dropped with a recorded conversion note, and plans
are checked against the real 1.21.1 registry before preview or build.
`B22.2` is green in the real lab: an imported two-storey house (200 of 200 blocks) and farm (34 of 34 blocks)
built 8 of 8 times, 16 of 16 total. `B22.3` is green too: the curated Abfielder tiny starter home built through
the real chat, preview and yes flow 8 of 8 times (144 of 144 blocks each).

## Open

- **Most chat tests in the lab still wait for German answers** ("Mache ich", "Fertig", "Gestoppt"), the bot has answered
  in English since 18.12.2026. They go red although the bot does the job: `B15.3` was red while Kai got the dirt every time.
  The same holds for `B19.2`, `B20.2` and `B12.2`: red as written, all green on 19.12.2026 when only the expected chat texts
  were translated (2 of 2, 4 of 4, 3 of 3). The expected texts in `body/lab/` need to be changed to English.
- **What an ordinary player asks for** was played through once in the real game, 128 wishes. What works, what does not and
  where to start is in [CAPABILITIES.md](CAPABILITIES.md). Good place to pick the next small task.
- **Delivery to someone out of sight** (B20.3): the items go into a chest, a known one within 48 blocks or a new one, and the
  bot says where. Only if that fails he waits on the spot. Open: he does not bring them later by himself when the player
  comes back; "get me 5 wood from the chest" does it.
- **Waiting and coming** (B2) works: "wait here" holds the spot within 2 blocks, "come here" from far away asks for
  coordinates. Open: it only sees players up to about 100 blocks away. Farther away it cannot find anyone who gives
  no coordinates.
- **Foreign chests** (B20) works: it only opens a chest it placed or an owner said "yes" to. Open: releases are per place,
  not per server. Releasing and revoking works in the memory tab; revoking in chat does not yet.
- **No backup of the new world** on `mc.kai.gg`. Damage there cannot be undone yet.
- **Map from above:** The UI shows the trail, players and remembered places as waypoints (click to walk there, create
  on the map). For terrain the body would need a new query, e.g. `GET /karte` with the top block per cell, i.e. a
  change in `body/` with a lab test.
- **Specialization is only a label.** What an agent can do does not depend on it yet.
- **Command palette** (⌘K: switch agent, stop) like in the old UI would be nice, not necessary.
- **The UI only shows its own bot.** If it runs through `scripts/play.py` on another machine, the service
  reports "Not on the server."
- **Minecraft account of the bot expired:** servers with authentication require `python3 scripts/ms_login.py` again.
  Only a human can do that.
- **Night run is skipped if the bot plays at 01:30.** It could pause briefly by itself.
- **House from chat** (B12) works: "build a house for 2 people" first shows the plan, builds after "yes". Still
  missing: **beds**: the body does not place them, it would need to do that by hand like doors. Without a number of
  people it asks. External blueprint search ("build a medieval house") imports `.litematic`/`.schem` plans from
  Abfielder/MineSchematic, including simple farms with water, crops and common redstone; beds, signs, rails, levers
  and forbidden blocks still reject a plan
  ([external blueprint plan](superpowers/plans/2026-12-18-schematics-and-blueprints.md)).
- **Not planned again:** If a stage fails, the order ends with a reason. The model gets no second chance with the new
  state.
- **Wild orders that still fail at the body:** taming animals (B7), attacking a specific animal on command. Also
  equipping armor and sleeping: AltoClef can do both, the interface does not pass them through yet and does not report
  what it wears. The full list with starting points: [CAPABILITIES.md](CAPABILITIES.md#good-next-tasks).
- **From the End back to the overworld** does not work, the body has no way for it. It reports after 9 minutes.
- **"Bring" is only half proven:** The brain sees that items are gone, not that they arrived. In the lab the server
  checks (B15.3, 8 of 8).
- **Search without end:** In a desert the bot ran around for 8 minutes and found only 3 logs. After 15 minutes without
  growth it gives up. It could say so before.
- **Stuck after death in the End** (runs 2 and 6): With 10 health or less the bot constantly dodged arrows or fled,
  even when nothing was there. Fixed (U2.3). For run 2 that is the likely cause; for run 6 it is proven.
- **Dragon fight** (run 6): The bot waits on a self-built tower up to height 105 for the dragon and falls off, once
  fatally. It did not use any of the 10 beds. Belongs to E10 and U11.3. It now destroys the crystals beforehand (E9),
  test with `python3 body/lab/end.py`.
- **Get a bow** (E9.1): With a bow all 10 crystals in the End fall in 2 to 3 minutes; without a bow it takes a good
  9 minutes. The bot now keeps bow and arrows, but does not acquire one yet. The kit check (E9.1) is green.
- **Path onto the island:** In one of 13 trials the bot fell into the void on the way from the start platform to the
  island.
- **Hits through walls:** While climbing, the bot hits crystals through obsidian and iron bars. A human cannot do that.
- **Eating under fire, rare death** (U1.2, "2 archers"): died once on 16.12., then 30 of 30; with the state before
  also 30 of 30. Cause unknown.
- **X-Ray:** The bot finds ores through walls. Runs are marked; it will be switched off after the first dragon.
- **Little data:** The bar is based on a handful of runs. Every night run makes it more reliable.
