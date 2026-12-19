# Blockmate: a companion for Minecraft

A companion you can invite to your server. It plays along and takes over what you do not feel like doing
("farm the field", "get me 1000 wood"). It should also be able to play through Minecraft on its own.
Vanilla first, mods later.

Contributing, also for AI agents: [CONTRIBUTING.md](CONTRIBUTING.md).
What it can and cannot do, and how to add something: [CAPABILITIES.md](docs/CAPABILITIES.md).

## Progress

<!-- skilltree:start -->
```
Dragon Run      ██████████░░░░░░░░░░  50 %
Vanilla total   ████░░░░░░░░░░░░░░░░  21 %
Blockmate       ██████░░░░░░░░░░░░░░  29 %
Mods            later
```

**Next up:** B14 Light up the area, U2 Get to safety at low health

| Area | Tests green | Achieved in real game |
|---|---|---|
| [Vanilla](docs/skilltree/vanilla.md) | 12 of 82 | 10 of 26 |
| [Survival](docs/skilltree/survival.md) | 12 of 37 | counts in every dragon run |
| [Blockmate](docs/skilltree/blockmate.md) | 42 of 65 | 0 of 24 |
| [Mods](docs/skilltree/mods.md) | later | later |
<!-- skilltree:end -->

The progress bars are calculated by [a script](scripts/skilltree.py) from tests and real runs;
[how it is calculated](docs/superpowers/specs/2026-12-15-skilltree-design.md#progress-bars).

## How it works

```
You:    "get me 64 wood"                       in game or typed in the browser
Brain:  splits into stages and checks results   brain/, rules first, DeepSeek Flash otherwise
Body:   walks, digs, builds, fights, eats       body/, 0 tokens
```

## Join in

Blockmate joins any **Minecraft 1.21.1** server. The server needs no mods; your machine needs
Python 3.10 and Java 21. Build once, and again after every change to the mod:

```bash
cd body && ./gradlew labCommands
```

Then invite it. `--owner` is your player name; only these players may give orders:

```bash
python3 scripts/play.py --server 192.0.2.5 --owner YourName
```

Servers with authentication (`online-mode=true`) need their own Minecraft account for the bot: run
`python3 scripts/ms_login.py` once, then add `--account ~/.secrets/blockmate-account.json`.

- **In game:** `/msg Blockmate get me 64 wood`, or in chat `come here`. Players not released with `--owner`
  must address it by name in chat: `Blockmate, come here`
- **In the browser:** <http://127.0.0.1:8421> (hosted: <https://blockmate.kai.gg>), with orders, conversation, inventory and stop. "Leave"
  takes it off the server, "Join" sends it to the next one

To keep it available all the time, also remotely and with authentication: [continuous operation](docs/OPERATIONS.md).

| Understands today | Cannot do yet |
|---|---|
| get me 20 iron · bring me 3 bread · get food · kill 2 cows · milk the cow | fields, sorting chests, animals |
| come here · follow me · wait here · protect me · sleep · go to the cow | attack a named mob on command |
| put on your armor · hold your sword · take off your helmet | |
| place a torch · place a chest · put down the crafting table | |
| get 10 wood, then come here · go to 100 64 -20 | find you without coordinates |
| what are you doing? · stop | put beds inside a house |

128 everyday wishes, each played in the real game: [what works and what does not](docs/CAPABILITIES.md).

All of this also works without a model and therefore for free:

- **Sets and ownership:** "get me full iron armor and tools", "give me all your iron", "bring Kai 5 wood"
- **Places and memory:** "remember this as base", "go to base", "go north 100 blocks", "go to height 11".
  Also "remember this as home", "go home", "what places do you know?", "forget home". Places are kept per server
- **Follow-up:** "again", "continue", "prefer 20"
- **Waiting and coming:** "wait here" holds the spot until a new order or "stop" arrives. If pushed away, it walks
  back. If it cannot see you on "come here", it asks for your coordinates; answering "100 64 -20" is enough
- **Protecting:** "protect me" or "guard me". It stays with you and attacks whatever goes after you.
  It never hits you: if someone stands next to the target, it swings so the sword does not hit everyone around
- **Wood in bulk:** "get me 500 wood". Wherever it felled a tree, it plants a sapling afterwards, even if it first
  has to fetch it from the leaves. If the amount does not fit in the inventory, it delivers in several trips
- **Building:** "build a house for 2 people out of spruce". It first shows the plan with size and materials and only builds
  after "yes". Without "yes" within 5 minutes it builds nothing
- **Searched blueprints:** "build a two-story medieval house" or "build a tower" searches Abfielder and
  MineSchematic, rates the candidates (rules plus at most two small model calls when a model is configured),
  downloads a matching `.litematic`/`.schem` into `~/.local/share/blockmate/plans`, validates it for 1.21.1 and
  then uses the same preview and "yes" flow. Ambiguous wishes get a chat follow-up. MineSchematic currently asks
  for a browser CAPTCHA before download, so Abfielder is tried next; direct `.litematic`/`.schem` URLs also work.
  A few curated plans are built in (small house, medieval house, sugar cane farm) and can be picked from the
  conversation's plan menu, inspected with source, tags, size, materials and any simplifications, or searched
  directly from the UI. Simple farm plans with water, farmland, crops and common redstone blocks are placed in
  late phases, and houses may use beds, signs, trapdoors, fence gates, buttons, levers, rails, chains and hanging
  lanterns. Every plan is checked against the real 1.21.1 block registry before it is shown; newer-version and
  modded blocks are mapped or dropped with a visible conversion note, and forbidden blocks reject the plan
- **Chests:** "get me 3 iron from the chest" takes exactly that many from the chest next to you. If it is not its own,
  it asks first. "put 20 dirt in a chest" or "put everything in a chest" uses a chest it placed itself nearby, otherwise it
  builds one. The same happens when it has your items but cannot see you: it puts them in a chest and says where.
  "what is in the chest?" reads the contents out, "sort the chest" stacks equal items together
- **Food and combat:** before a new order it tops up its provisions (at least 8 in the overworld, 16 in the Nether,
  32 in the End). Asked to eat, it answers how hungry it is. Smelting falls back to spare wood when there is no coal.
  If a mob attacks while it wants to eat, it fights or flees instead of just chewing on
- **Questions:** "what do you have?", "how much wood do you have?", "how are you?", "where is Kai?", "is it day or night?", "who is online?"

It only walks to other players if it can see them. 50 wild orders to read and replay are in
[`brain/test_scenarios.py`](brain/test_scenarios.py).

> **Respect:** It leaves other people's walls alone and walks around them ([B19](docs/skilltree/blockmate.md)). It
> only opens a foreign chest after you say "yes" ([B20](docs/skilltree/blockmate.md)). A world backup is still a good idea.

Free sentences like "make me a decent pickaxe, a stone one will do" are split into stages by DeepSeek Flash,
for at most 0.1 cent per sentence. Set `DEEPSEEK_API_KEY` for that, or it uses the key from opencode. Without a key it
asks back. When a model is available it also answers normal chat and questions briefly; what it cannot do, it declines.

## Testing and trying it out

Requires Python 3.10, [ruff](https://docs.astral.sh/ruff/), Java 21 and about 6 GB of free memory.
On Linux without a display, additionally `xvfb`. No Minecraft account is needed; everything runs locally.

Before pushing, check Ruff, the skilltree and only the tests affected by changed files; this takes seconds:

```bash
scripts/check.sh
```

Run all fast Python and Java unit tests at once: `scripts/check.sh --all`. The full lab suite runs daily in CI
or on demand with `scripts/check.sh --lab all`.

One test in the real game, where the bot eats under fire:

```bash
scripts/check.sh --lab U1.2
```

Watch the bot for five minutes in a fresh world:

```bash
python3 body/lab/run.py --minutes 5
```

Play with it yourself, everything on this machine. A Minecraft 1.21.1 test server without authentication, with
[Minecraft EULA](https://aka.ms/MinecraftEULA) acceptance the first time:

```bash
python3 scripts/server.py --eula
```

Connect with your own Minecraft 1.21.1 client on `localhost`. Then start the brain with your player name:

```bash
BLOCKMATE_OWNERS=YourName python3 brain/blockmate.py
```

In <http://127.0.0.1:8421> click "New Agent", server `127.0.0.1`. It joins as its own Minecraft window and stands
next to you shortly after. Together with your game and the server this needs 6 to 8 GB.

## Where is what?

| | |
|---|---|
| [CONTRIBUTING.md](CONTRIBUTING.md) | contributing in seven steps, for humans and agents |
| [AGENTS.md](AGENTS.md) | the rules for working here |
| [docs/ROADMAP.md](docs/ROADMAP.md) | goal, decisions, next steps |
| [docs/skilltree/](docs/skilltree/vanilla.md) | all abilities with tests and results |
| [docs/LESSONS.md](docs/LESSONS.md) | what we learned from the first attempt |
| [docs/GAME_KNOWLEDGE.md](docs/GAME_KNOWLEDGE.md) | ores, light, building, redstone, potions |
| [docs/MODELS.md](docs/MODELS.md) | which model for what, and how we save tokens |
| [docs/OPERATIONS.md](docs/OPERATIONS.md) | run Blockmate continuously, with sign-in in the browser |
| [docs/HERMES.md](docs/HERMES.md) | operation on the Linux machine |
| [body/](body/README.md) | the mod and the test lab |
| [brain/](brain/README.md) | the brain: understanding, order book, checking, UI |

The first attempt (own server mod, own client, web console) is in the tag `old-project`.

## License

MIT, see [LICENSE](LICENSE) and [NOTICE](NOTICE). Not a product of Mojang or Microsoft.
