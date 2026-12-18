# Plan: brain, chat, web UI and joining a game (steps 4 and 5)

**Goal:** Kai starts Blockmate with one command on a server, gives it orders in chat or browser, and sees in the
browser what it is doing.

**Design:** [2026-12-15-skilltree-design.md](../specs/2026-12-15-skilltree-design.md), section "Orders: web, chat
and multiple bots". Moved up on 16.12.2026 at Kai's request; step 3 continues alongside afterwards.

```
In-game chat ──┐                                   ┌─ body (mod, HTTP only on 127.0.0.1)
               ├─ brain (brain/, Python w/o packages) ┤
Browser ───────┘  order book, understanding, checks └─ Minecraft server
```

## Fixed decisions

- **Standard library only**, in Java (`com.sun.net.httpserver`) as in Python. The UI is one HTML file without a build.
- **Rules first, model last.** Whatever the rules understand costs 0 tokens. Only otherwise does the brain ask a
  model. The model may only choose from fixed stage types, each checked against the body's catalogue.
- **Only the measurement sets checkmarks**, from `/zustand`, never a report. It measures growth, not stock.
- **Stop always takes priority**, even while a model answers or something waits in the queue.
- **Only released players give orders** (`BLOCKMATE_CHEFS`). In open chat only when the sentence starts with the bot's
  name, otherwise by whisper.
- **Body interface** only on `127.0.0.1` and only with token. Without token it does not start.
- **Text from chat is foreign.** In the UI only as text, in the model only as the player's question.
- Neither player names nor server addresses go to the model.

## Building blocks

| File | Task |
|---|---|
| `body/.../gg/kai/body/api/Api.java` | HTTP: `GET /zustand`, `GET /gegenstaende`, `GET /ereignisse?seit=N`, `POST /auftrag {id, befehl}`, `POST /stopp`, `POST /chat {text, an}` |
| `body/.../gg/kai/body/api/Order.java` | state of the running command without Minecraft: running, done, error, stopped. First report counts |
| `body/.../gg/kai/body/api/Events.java` | ring buffer with increasing number |
| `brain/koerper.py` | talks to the body |
| `brain/verstehen.py` | sentence into stages, question or refusal (`B15`) |
| `brain/planer.py` | model as last resort, with daily budget from `scripts/modelle.py` |
| `brain/auftragsbuch.py` | orders with stages, stored as JSON |
| `brain/arbeiter.py` | works through the book, measures, detects stagnation (`B16.1`, `B17.1`, `B17.3`) |
| `brain/web.py`, `brain/index.html` | UI |
| `scripts/mitspielen.py` | starts client, brain and UI for a server |
| `body/lab/kai.py` | player without client for the lab: logs in, chats, whispers |

## Stages

| Kind | Command to body | Proof |
|---|---|---|
| `holen` | `get <what> <before + count>` | stock grew by `count` |
| `bringen` | `give <player> <what> <rest>` in rounds | stock dropped by `count` |
| `gehen` | `goto x y z` | at most 3 blocks away |
| `kommen` | `goto` to player | at most 5 blocks from player |
| `folgen` | `follow <player>` | none, runs until "stopp" |
| `essen` | `food <points>` | food stock grew |

## Order

1. [x] `Order` and `Events` with test, then `Api`, butler silent while interface is on
2. [x] `verstehen.py` with 20 example sentences (`B15.1`, `B15.2`)
3. [x] order book and worker (`B16.1`, `B17.1`, `B17.3`)
4. [x] UI
5. [x] lab: chat in, wood out, stop while digging (`B16.2`), impossible with reason (`B17.2`)
6. [x] planner with model
7. [x] `scripts/mitspielen.py`, sign-in with account from tag `altes-projekt`
8. [x] `mc.kai.gg`: inspect, backup, 1.21.1, new world

## What to watch when checking

- The body is gone or not in game: the order stays and continues; the UI says so.
- The brain restarts while an order runs: it is measured again, not treated as done.
- An old command reports after a new one: its report does not count.
- An unauthorized player writes "stopp" or HTML in chat: nothing happens.
- The bot dies while collecting: stock drops, checkmark stays off.
