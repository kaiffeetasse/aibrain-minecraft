# AIBrain — an LLM-driven virtual player for Minecraft

**Vision:** a companion ("Blockmate") you invite to your own server. It plays alongside you,
takes over chores ("farm the field", "get me 1000 wood") and can beat the game on its own.
Vanilla first, modded servers later. Details and decisions: [docs/ROADMAP.md](docs/ROADMAP.md).

## Fortschritt

<!-- skilltree:start -->
```
Drachen-Run     ███░░░░░░░░░░░░░░░░░  16 %
Vanilla gesamt  █░░░░░░░░░░░░░░░░░░░   6 %
Blockmate       █░░░░░░░░░░░░░░░░░░░   2 %
Mods            später
```

**Als Nächstes:** M1 Bogenschießen, E9 Kristalle, U8 Genug Essen dabeihaben, U2 Bei wenig Leben in Sicherheit gehen, U3 Sich wehren, auch wenn er essen will

| Bereich | Tests grün | Im echten Spiel geschafft |
|---|---|---|
| [Vanilla](docs/skilltree/vanilla.md) | 0 von 78 | 8 von 26 |
| [Überleben](docs/skilltree/ueberleben.md) | 1 von 28 | zählt bei jedem Drachen-Run mit |
| [Blockmate](docs/skilltree/blockmate.md) | 2 von 49 | 0 von 24 |
| [Mods](docs/skilltree/mods.md) | später | später |
<!-- skilltree:end -->

So wird gerechnet: [Skilltree-Entwurf](docs/superpowers/specs/2026-12-15-skilltree-design.md#fortschrittsbalken). Neue Läufe und Tests eintragen, dann `python3 scripts/skilltree.py`.

Server-side Fabric mod that spawns a **real `ServerPlayer`** and lets a language model control it
through deterministic tools. No screen, no keystrokes, no vision model: the agent reads the world
through the server API and acts through game methods, one tick at a time.

> **New to this repo?** Read exactly two files:
> **[docs/ROADMAP.md](docs/ROADMAP.md)** — vision, decisions, goal (stages → plan per stage → deterministic execution),
> prioritized tasks (P0/P1/P2), Simple-Things checklist, open findings, next step.
> **[docs/HANDBUCH.md](docs/HANDBUCH.md)** — architecture, API/ports, tools contract,
> commands, benchmarks, cron jobs, world coordinates, hard rules.
> Everything else was removed 2026-12-15 (history in `git log -- docs/`).

**Status 2026-12-15:** headless Fabric client (MC 26.4, `SuperAnii`) on `mc.kai.gg`,
controlled by HTTP API `127.0.0.1:18799`; Python toolbox (41 tools), plan runner,
13-task deterministic bench (9/13), hourly self-improving cron (bench → 1 fix → test → commit).

*(The sections below describing the earlier server-side 26.3 mod are kept as history.)*

```
player/console ──/aibrain task "..."──▶ AgentController
                                          │  think  (OpenAI-compatible LLM, async)
                                          ▼
                                     ToolRegistry
                                          │  act    (deterministic Java, server thread)
                                          ▼
                                     AIBrainPlayer  (real entity, real inventory, real world)
```

## Why this design is fast

| Typical approach | AIBrain |
|---|---|
| Screenshot → vision model → mouse/keyboard | Block positions and inventories read directly from the server |
| Client-side input simulation (Mineflayer/Baritone) | Server-side `ServerPlayer`, no network round-trip |
| Guessing what happened | Every tool returns structured JSON that the model must verify |

A* pathfinding, break-progress maths and inventory operations run as plain Java on the server
thread, so one action costs ticks, not seconds of model latency.

## Status (verified live, not aspirational)

Live evidence is produced by `scripts/live_test.py`, which builds the mod, starts a real
Minecraft 26.3 Fabric server, drives it over RCON and asserts world state.

| Capability | Evidence |
|---|---|
| Spawn a virtual player that appears in `/list` with health, inventory, survival mode | selftest 7/7 |
| Place a block, mine it with the **auto-selected correct tool**, pick up the drop, walk | selftest 7/7 |
| A* pathfinding over terrain, arrival position checked by RCON | actions 5/5 |
| Mine a specific coordinate, walk to the drop, collect it | actions 5/5 |
| LLM agent loop: observe → plan → act → verify → finish | task 5/5 |
| Build a 3-block wall from natural language, verified block-by-block in the world | task 5/5 |
| Craft planks and a crafting table from logs, place it, verify | task 3/3 |
| Chest deposit/withdraw, contents verified via NBT | task 4/4 |
| Fight a summoned zombie until dead, verified via entity query | task 3/3 |
| Research the chest recipe on minecraft.wiki, then craft a table, use it, craft and place a chest | task 4/4 |
| Defeat skeletons, collect bones, tame a wolf | tame 3/3 |
| Die and come back: auto-respawn keeps the inventory | respawn verified |
| Write a reusable skill to disk, injected into later prompts | skill JSON on disk |

Example of a real run (DeepSeek):

```
Tool get_state {}
Tool inventory {}
Tool scan_blocks {"radius":8,"limit":40}
Tool move_to {"x":6,"y":-60,"z":6}
Tool place_block {"x":6,"y":-60,"z":6,"item":"minecraft:oak_planks"}
Tool place_block {"x":6,"y":-59,"z":6,"item":"minecraft:oak_planks"}
Tool place_block {"x":6,"y":-58,"z":6,"item":"minecraft:oak_planks"}
Tool scan_blocks {"block":"minecraft:oak_planks","radius":8}
Tool finish {...}
```

## Playing on servers we do not own (headless connector)

The server mod above needs install rights. For everything else there is a real
Minecraft 26.3 client, started headless under Xvfb with a Fabric control mod that
exposes a local HTTP API.

Verified live: the client joins (`list` → `headlessbot, AIBrain`), walks 14 blocks over
an A* path in ~4 s, breaks a block (independently confirmed over RCON), and an LLM agent
(`scripts/connector_agent.py`) completes tasks through it with a hard `--verify` step.

```bash
Xvfb :99 -screen 0 1280x720x24 &
python3 scripts/connector_spike.py                # once: client, libraries, assets (~700 MB)
python3 scripts/launch_fabric.py --server <host:port> --port 18799 --username <name>
curl -s http://127.0.0.1:18799/state

python3 scripts/connector_agent.py \
  --task "Break the stone block at 202 100 202" --verify "air:202,100,202"
```

API: `/state`, `/block`, `/debug`, `/goto` (A*), `/move`, `/mine`, `/place`, `/chat`, `/stop`.
Setup details, measurements and limits are in [docs/HANDBUCH.md](docs/HANDBUCH.md).

Rejected alternatives are documented there with measurements: mineflayer/minecraft-protocol
has no 26.3 protocol (777), MCProtocolLib stops at 1.21.x, and ViaVersion on a Fabric 26.3
server still rejects a 1.21.6 client.

## Tools

Observation: `get_state`, `scan_blocks` (id or tag, histogram without filter), `inventory`, `list_mods`,
`find_entities` (positions, distance, tamed state).

Movement: `move_to` (A*, 128-block limit, stuck detection).

World: `mine_block`, `mine_nearest` (N blocks, nearest first, collects drops), `place_block`,
`build_box` (floor/walls/roof in one deterministic pass), `use_block` (doors, buttons, levers, tables,
mod machines), `attack` (melee with vanilla cooldown), `shoot` (bow, arrows spawned like BowItem,
one arrow consumed per shot), `container` (deposit/withdraw with item filter),
`collect_items` (walk to drops and pick them up), `interact_entity` (tame/feed/shear, reports tamed).

Guides: `guide_search`, `guide_read` — 51 categorized wiki guides (survival, combat, mobs, nether,
progression, farming, redstone, building, animals) under `config/aibrain/guides`, also reachable
in-game with `/aibrain guide <query>`. Built by `scripts/fetch_guides.py` from minecraft.wiki
(CC BY-NC-SA); the agent is told to consult them instead of inventing mechanics.

Items: `craft` (real recipe manager, shape-checked, 3x3 needs a nearby crafting table), `ensure_item`
(inventory → block source → mob drop), `eat`, `equip`, `drop`.

Research: `web_search`, `fetch_url`, `github_file` (allowlist, size limit, cache, off-thread).

Learning: `save_skill`, `list_skills`, `recall_skills`, `remember`, `recall` — stored as JSON under
`config/aibrain/`.

Control: `chat`, `finish` (requires a success flag, so an incomplete task cannot be reported as done).

## Web console

`web/` is a Next.js 16 app with two surfaces: a landing page and a console that talks to the
Minecraft server over RCON (no extra mod port, no client install).

```bash
cd web
pnpm install
pnpm dev --port 3100            # http://127.0.0.1:3100
```

Environment for the service:

```bash
AIBRAIN_RCON_HOST=127.0.0.1
AIBRAIN_RCON_PORT=25575
AIBRAIN_RCON_PASSWORD=...       # from server.properties
AIBRAIN_WEB_TOKEN=...           # optional: required for /api/command
```

Routes: `/` landing, `/dashboard` console, `/api/status` parsed RCON state, `/api/command`
allowlisted RCON commands with an optional `x-aibrain-token` header.

The console was verified against a live server: a task submitted from the browser ran through
RCON into the agent and mined two dirt blocks, and the result was read back from the game.

### Deploy (Docker + Traefik)

```bash
cd web
docker build -t aibrain-web .
docker compose up -d
```

`compose.yaml` expects the external `web` network and a Traefik setup with the `myresolver`
certificate resolver. A running deployment lives at https://aibrain.kai.gg.

## Requirements

- Minecraft Java **26.3** (unobfuscated, Java 25)
- Fabric Loader **0.20.1**, Fabric API **0.169.0+26.3**
- Java **25** to build and run

## Build

```bash
export JAVA_HOME="$HOME/.local/jdk-25"    # or any JDK 25
./gradlew build                            # -> build/libs/aibrain-0.1.0.jar
```

## Install

1. Put `aibrain-0.1.0.jar` and Fabric API into the server's `mods/` directory.
2. Provide an API key through the environment (never in the config file):

```bash
export AIBRAIN_API_KEY=...        # or DEEPSEEK_API_KEY
```

3. Start the server. A config file is created at `config/aibrain.json`.

## Commands

```
/aibrain spawn [name]            spawn the virtual player at your position
/aibrain remove                  remove it
/aibrain status                  position, health, task and agent state
/aibrain selftest                deterministic in-game test (no LLM)
/aibrain goto <x> <y> <z>        A* pathfinding to a block position
/aibrain mine <x> <y> <z>        break that block and collect the drop
/aibrain task <natural language> run the LLM agent
/aibrain stop                    cancel the running task
```

## Configuration (`config/aibrain.json`)

```json
{
  "profile": "strict_survival",
  "llm": { "baseUrl": "https://api.deepseek.com", "model": "deepseek-chat",
           "maxTokens": 4096, "temperature": 0.2, "timeoutSeconds": 120 },
  "agent": { "maxSteps": 24, "maxHistoryMessages": 40, "autoRespawn": true }
}
```

Any OpenAI-compatible endpoint works (OpenAI, DeepSeek, Groq, vLLM, Ollama, OpenRouter) by changing
`baseUrl` and `model`. `profile: "operator"` is reserved for the future `run_command` tool; the
default keeps the bot inside normal survival rules.

## Tests

Neben den Einzeltests (`scripts/survival_test.py`, `scripts/blaze_test.py`, `scripts/tame_test.py`)
gibt es das Labor `scripts/lab.py`: es spielt ein Szenario, prüft das Ergebnis unabhängig über RCON
und schreibt `state/runs.jsonl` (`--status` gibt die Übersicht aus; die frühere `docs/PROGRESS.md`
wurde im Zuge der Doku-Konsolidierung am 15.12.2026 gelöscht). Aktuelle Aufgaben und Regeln stehen
in `docs/ROADMAP.md` und `docs/HANDBUCH.md`; alte Doku liegt in `git log -- docs/`.

```bash
python3 scripts/lab.py --list      # Szenarien
python3 scripts/lab.py --status    # Fortschritt
python3 scripts/lab.py --next      # nächstes offenes Szenario spielen
```


```bash
./gradlew test                                          # A* unit tests
python3 scripts/live_test.py                            # spawn/place/mine/pickup/move
python3 scripts/live_test.py --scenario actions          # pathfinding + targeted mining
python3 scripts/live_test.py --scenario task \
  --give "minecraft:oak_planks 8" \
  --task "Build a wall of 3 oak planks at x=6, z=6 ..." \
  --expect "6,-60,6,minecraft:oak_planks"                # full LLM run + RCON assertions
```

The harness refuses to report success without reading the result back from the running game.

## Attribution

- Fake-player technique studied from [Carpet](https://github.com/gnembon/fabric-carpet) (MIT).
- Architecture inspired by Voyager (skill library) and Mindcraft (LLM + tool loop); no code copied.
- Not affiliated with Mojang or Microsoft. "Minecraft" is a trademark of Mojang Synergies AB.

## License

MIT — see `LICENSE`.
