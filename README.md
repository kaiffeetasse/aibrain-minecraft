# Blockmate: a companion for Minecraft

A companion you can invite to your server. It plays along and takes over what you do not feel like doing
("farm the field", "get me 1000 wood"). It should also be able to play through Minecraft on its own.
Vanilla first, mods later.

*English documentation. German phrases in examples are the commands the bot currently understands. Contributing,
also for AI agents: [CONTRIBUTING.md](CONTRIBUTING.md).*

## Progress

<!-- skilltree:start -->
```
Dragon Run      █████████░░░░░░░░░░░  46 %
Vanilla total   ████░░░░░░░░░░░░░░░░  19 %
Blockmate       █████░░░░░░░░░░░░░░░  26 %
Mods            later
```

**Next up:** B14 Light up the area, U2 Get to safety at low health

| Area | Tests green | Achieved in real game |
|---|---|---|
| [Vanilla](docs/skilltree/vanilla.md) | 9 of 79 | 10 of 26 |
| [Survival](docs/skilltree/ueberleben.md) | 8 of 33 | counts in every dragon run |
| [Blockmate](docs/skilltree/blockmate.md) | 31 of 55 | 0 of 24 |
| [Mods](docs/skilltree/mods.md) | later | later |
<!-- skilltree:end -->

The progress bars are calculated by [a script](scripts/skilltree.py) from tests and real runs;
[how it is calculated](docs/superpowers/specs/2026-12-15-skilltree-design.md#progress-bars).

## How it works

```
You:    "hol mir 64 Holz"                       whispered in game or typed in the browser
Brain:  splits into stages and checks results   brain/, rules first, DeepSeek Flash otherwise
Body:   walks, digs, builds, fights, eats       body/, 0 tokens
```

## Join in

Blockmate joins any **Minecraft 1.21.1** server. The server needs no mods; your machine needs
Python 3.10 and Java 21. Build once, and again after every change to the mod:

```bash
cd body && ./gradlew labCommands
```

Then invite it. `--chef` is your player name; only these players may give orders:

```bash
python3 scripts/mitspielen.py --server 192.0.2.5 --chef YourName
```

Servers with authentication (`online-mode=true`) need their own Minecraft account for the bot: run
`python3 scripts/ms_login.py` once, then add `--konto ~/.secrets/aibrain-account.json`.

- **In game:** `/msg Blockmate hol mir 64 Holz`, or in chat `komm her`. Players not released with `--chef`
  must address it by name in chat: `Blockmate, komm her`
- **In the browser:** <http://127.0.0.1:8421>, with orders, conversation, inventory and stop. "Verlassen"
  takes it off the server, "Beitreten" sends it to the next one

To keep it available all the time, also remotely and with authentication: [continuous operation](docs/BETRIEB.md).

| Understands today | Cannot do yet |
|---|---|
| hol mir 20 Eisen · bring mir 3 Brot · besorg dir Essen | fields, sorting chests, animals |
| komm her · folge mir · warte hier · beschütz mich | attack a named mob on command, sleep, equip armor on command |
| hol 10 Holz, dann komm her · geh nach 100 64 -20 | find you without coordinates |
| was machst du? · stopp | put beds inside a house |

All of this also works without a model and therefore for free:

- **Sets and ownership:** "hol mir full Eisenrüstung und Werkzeuge", "gib mir dein ganzes Eisen", "bring Kai 5 Holz"
- **Places and memory:** "merk dir das als Basis", "geh zur Basis", "geh 100 Blöcke nach Norden", "geh auf Höhe 11".
  Also "merk dir das hier als Zuhause", "geh nach Hause", "was weißt du?", "vergiss Zuhause". Places are kept per server
- **Follow-up:** "nochmal", "mach weiter", "lieber 20"
- **Waiting and coming:** "warte hier" holds the spot until a new order or "stopp" arrives. If pushed away, it walks
  back. If it cannot see you on "komm her", it asks for your coordinates; answering "100 64 -20" is enough
- **Protecting:** "beschütz mich" or "pass auf mich auf". It stays with you and attacks whatever goes after you.
  It never hits you: if someone stands next to the target, it swings so the sword does not hit everyone around
- **Wood in bulk:** "hol mir 500 Holz". Wherever it felled a tree, it plants a sapling afterwards, even if it first
  has to fetch it from the leaves. If the amount does not fit in the inventory, it delivers in several trips
- **Building:** "bau ein Haus für 2 Personen aus Fichte". It first shows the plan with size and materials and only builds
  after "ja". Without "ja" within 5 minutes it builds nothing
- **Chests:** "hol mir 3 Eisen aus der Truhe" takes exactly that many from the chest next to you. If it is not its own,
  it asks first
- **Food and combat:** before a new order it tops up its provisions (at least 8 in the overworld, 16 in the Nether,
  32 in the End). If a mob attacks while it wants to eat, it fights or flees instead of just chewing on
- **Questions:** "was hast du dabei?", "wie viel Holz hast du?", "wie geht’s dir?", "wo ist Kai?"

It only walks to other players if it can see them. 50 wild orders to read and replay are in
[`brain/test_szenarien.py`](brain/test_szenarien.py).

> **Respect:** It leaves other people's walls alone and walks around them ([B19](docs/skilltree/blockmate.md)). It
> only opens a foreign chest after you say "ja" ([B20](docs/skilltree/blockmate.md)). A world backup is still a good idea.

Free sentences like "mach mir ne ordentliche Spitzhacke, eine aus Stein reicht" are split into stages by DeepSeek Flash,
for at most 0.1 cent per sentence. Set `DEEPSEEK_API_KEY` for that, or it uses the key from opencode. Without a key it
asks back. What it cannot do yet, it declines.

## Testing and trying it out

Requires Python 3.10, [ruff](https://docs.astral.sh/ruff/), Java 21 and about 6 GB of free memory.
On Linux without a display, additionally `xvfb`. No Minecraft account is needed; everything runs locally.

Before pushing, check Ruff, the skilltree and only the tests affected by changed files; this takes seconds:

```bash
scripts/check.sh
```

Run all fast Python and Java unit tests at once: `scripts/check.sh --alles`. The full lab suite runs daily in CI
or on demand with `scripts/check.sh --labor gruen`.

One test in the real game, where the bot eats under fire:

```bash
scripts/check.sh --labor U1.2
```

Watch the bot for five minutes in a fresh world:

```bash
python3 body/lab/lauf.py --minutes 5
```

Play with it yourself, everything on this machine. A Minecraft 1.21.1 test server without authentication, with
[Minecraft EULA](https://aka.ms/MinecraftEULA) acceptance the first time:

```bash
python3 scripts/server.py --eula
```

Connect with your own Minecraft 1.21.1 client on `localhost`. Then start the brain with your player name:

```bash
BLOCKMATE_CHEFS=YourName python3 brain/blockmate.py
```

In <http://127.0.0.1:8421> click "Neuer Agent", server `127.0.0.1`. It joins as its own Minecraft window and stands
next to you shortly after. Together with your game and the server this needs 6 to 8 GB.

## Where is what?

| | |
|---|---|
| [CONTRIBUTING.md](CONTRIBUTING.md) | contributing in seven steps, for humans and agents |
| [AGENTS.md](AGENTS.md) | the rules for working here |
| [docs/ROADMAP.md](docs/ROADMAP.md) | goal, decisions, next steps |
| [docs/skilltree/](docs/skilltree/vanilla.md) | all abilities with tests and results |
| [docs/ERKENNTNISSE.md](docs/ERKENNTNISSE.md) | what we learned from the first attempt |
| [docs/SPIELWISSEN.md](docs/SPIELWISSEN.md) | ores, light, building, redstone, potions |
| [docs/MODELLE.md](docs/MODELLE.md) | which model for what, and how we save tokens |
| [docs/BETRIEB.md](docs/BETRIEB.md) | run Blockmate continuously, with sign-in in the browser |
| [docs/HERMES.md](docs/HERMES.md) | operation on the Linux machine |
| [body/](body/README.md) | the mod and the test lab |
| [brain/](brain/README.md) | the brain: understanding, order book, checking, UI |

The first attempt (own server mod, own client, web console) is in the tag `altes-projekt`.

## License

MIT, see [LICENSE](LICENSE) and [NOTICE](NOTICE). Not a product of Mojang or Microsoft.
