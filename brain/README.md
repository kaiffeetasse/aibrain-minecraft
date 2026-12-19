# brain: the brain of Blockmate

Takes orders from chat and browser, splits them into stages, gives them to the body and checks afterwards. Python only,
no packages. Started by [`scripts/play.py`](../scripts/play.py) or as a [service](../docs/OPERATIONS.md).

| File | Task |
|---|---|
| `understand.py` | sentence into stages, with fixed rules. An unknown word means ask back, never guess |
| `planner.py` | only when rules are not enough: DeepSeek Flash, then free models via OpenRouter; plans stages or answers chat directly |
| `plans.py` | versioned cache for successful planner results; repeats cost 0 tokens and invalid entries are replanned |
| `todos.py` | visible task checklist labels from the LLM; statuses are derived strictly from measured stages |
| `verlauf.py` | bounded per-player conversation memory (last 4 turns, sanitized, no logs/secrets); cleared on leave |
| `agent.py` | bounded OpenAI-compatible tool-calling loop; LLM plans and chooses tools, deterministic layer acts |
| `tools.py` | schema-validated tools for state, items, movement/protection, building/chests, food/replanting, places, plan labels and read-only wiki research (20 tools; agent prompts receive only relevant categories) |
| `plan_search.py` | searches schematic sites, rates candidates (small model calls allowed), imports the best plan and asks follow-up questions in chat if needed |
| `orderbook.py` | one book for all orders, survives a restart |
| `worker.py` | works through orders, measures growth, aborts after 3 rounds without change with a reason |
| `body_client.py` | talks to the mod |
| `game.py` | starts and stops Minecraft, reconnects after an interruption |
| `agents.py` | the agents: one each with name, server, role and owners, each with its own order book |
| `manager.py` | connects agents, workers and Minecraft. Only one plays at a time, the others rest |
| `web.py`, `index.html` | the UI, with sign-in as soon as a password is set |

## UI

Like a chat: agents on the left, the selected one on the right with tabs Conversation, Overview, Memory and Settings.
From 1200 px on, the overview (map, inventory) always stands next to the conversation instead of being a tab.
"New Agent" asks for server, name, role and owners, prefilled with the last used values, and joins right away.
If another one is already playing, the page asks whether it should stop. In the conversation every order becomes a card:
the steps named by the model (`todos`), otherwise the stages, checked off as measured. Under model-named steps stands
what is really being done. The images in the inventory come from Minecraft on this machine; they do not belong
in the repo. If missing, there is an abbreviation. The routes are at the top of `web.py`.

In the lab there is no list: someone else starts Minecraft there, and the brain works like before with one bot.

## Settings

| Variable | Meaning |
|---|---|
| `BLOCKMATE_OWNERS` | players allowed to give orders, comma separated. Others are ignored. Without lab only the suggestion for the first agent; afterwards they are stored per agent in the UI |
| `BLOCKMATE_WEB` | address of the UI, default `127.0.0.1:8421` |
| `BLOCKMATE_WEB_TOKEN` | the password, at least 16 characters. Required as soon as the UI is reachable from more than this machine |
| `BLOCKMATE_NAME` | name of the first agent on servers without authentication, default `Blockmate` |
| `BLOCKMATE_ACCOUNT` | account file for servers with authentication, from `scripts/ms_login.py`. The name then comes from the account |
| `BLOCKMATE_SERVER` | suggestion in the address field |
| `BLOCKMATE_FOLDER` | game folder, default `~/.local/share/blockmate/game` |
| `DEEPSEEK_API_KEY` | key for DeepSeek. If missing, the one from opencode is used (`~/.local/share/opencode/auth.json`) |
| `OPENROUTER_API_KEY` | key for the free models, and for DeepSeek Flash if its own key is missing |
| `BLOCKMATE_BUDGET_USD` | optional daily cap in USD, default unlimited. Spend is always shown as information. With a cap, only free models are used once it is reached |
| `BLOCKMATE_MODEL=off` | never ask a model |
| `BLOCKMATE_AGENT` | `off` (default), `on` (unknown sentences go to the agent before the planner) or `force` (test switch: all non-stop messages) |
| `BLOCKMATE_AGENT_TIMEOUT` | seconds per agent request, default 120 |
| `BLOCKMATE_CACHE` | folder for `metrics.jsonl`, `unknown.jsonl` and `plans.json`, default `~/.cache/blockmate` |
| `BLOCKMATE_RESEARCH_CACHE` | folder for the 7-day wiki/forum cache, default `~/.cache/blockmate/research` |
| `BLOCKMATE_PLANS` | shared folder for downloaded plans, default `~/.local/share/blockmate/plans` (body and brain use the same folder) |
| `BLOCKMATE_BLUEPRINT_CACHE` | cache for schematic-site requests, default `~/.cache/blockmate/blueprints` |

`python3 scripts/distill.py` ranks sentences the rules did not understand; `--json` includes tokens and cost per route.

Only the sentence, a compact state/inventory summary and the tool schemas go to a model, no server addresses and no
player names in the state. Whoever writes a name into the sentence sends it along.

## Body interface

The mod opens it only when `BODY_API_PORT` and `BODY_API_TOKEN` are set, and only on `127.0.0.1`.
Every request needs the header `X-Blockmate-Token`.

| Request | What |
|---|---|
| `GET /zustand` | position, health, hunger, time of day, online players, inventory, players in sight, current order. `ablage` and `abgelegt`: in which chest he last stored something, and how many |
| `GET /gegenstaende` | everything it can fetch |
| `GET /plan?name=for_2&holz=` | blueprint with size, materials and blocks, chooses wood when none is named |
| `GET /plaene` | built-in, generated and imported plan catalogue with title, size and materials |
| `GET /truhe?x=&y=&z=` | chest near the spot: `{"pos": [x, y, z], "frei": true}`, 404 without a chest |
| `POST /truhe` | `{"x": …, "y": …, "z": …, "frei": true}` releases a chest or locks it again |
| `GET /ereignisse?seit=N` | chat and messages from number N |
| `POST /auftrag` | `{"id": …, "befehl": "get oak_log 10"}`, allowed are get, give, goto, follow, food, build, take, store, protect, replant (list in `gg.kai.body.api.Commands`) |
| `POST /stopp` | stop immediately |
| `POST /chat` | `{"text": …, "an": player}` |

Before the body executes a new order it ensures a food minimum (8 in the overworld, 16 in the Nether, 32 in the End).

## Testing

```bash
python3 -m unittest discover -s brain -p 'test_*.py'
python3 brain/test_scenarios.py --model
```

`test_scenarios.py` plays 50 wild orders in an imaginary world to the end and checks what is really where afterwards.
In the check, the model's answers come from `scenario_model.json`. With `--model` it asks the real model, for
about 1 cent, and records again. Needed when the prompt in `planner.py` changes.

What an ordinary player can ask for, played in the real game: [CAPABILITIES.md](../docs/CAPABILITIES.md),
`python3 body/lab/survey.py --model`.

In the real game: `python3 body/lab/lab.py B15.3` (likewise `B15.4`, `B16.2`, `B17.2` and `B18.2`).
