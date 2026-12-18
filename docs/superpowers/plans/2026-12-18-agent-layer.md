# Agent layer: deterministic tools, LLM only when needed

As of 18.12.2026. Goal: Blockmate should be able to do everything a player can ask for — cheaply, reliably and
with an agentic character: it understands a goal, chooses tools, observes results, adjusts and remembers.

The short version:

> **The LLM plans and decides what to do next. Deterministic tools do all the work.**
> Every sentence or task that has been solved once becomes cheaper; common things cost 0 tokens.

## Fixed decisions

- **Rules first, always.** `understand.py` handles all common orders and questions in code (0 tokens). The LLM only
  runs when the rules do not understand a sentence, or when a conversation needs a free answer.
- **The body stays the safety layer.** AltoClef + `gg.kai.body.decide` decide food, danger, fighting, fleeing,
  protecting and building checks. The LLM never gets raw Minecraft or server commands.
- **Tools are the hands of the agent.** Every tool is a small, validated deterministic function over the existing
  `Auftragsbuch`, `worker`, `body_client` and body HTTP API. The LLM chooses a tool and its arguments, nothing more.
- **Tokens are spent on planning, not on doing.** Never ask the model for every block, step or item. A tool executes
  a whole stage deterministically and returns a compact result.
- **A successful plan is an asset.** If the model solves a new wish, the pattern is distilled into a deterministic
  rule, a cached plan or a new tool with tests. The same request must not cost tokens twice.
- **One request, bounded loop.** At most 8–12 LLM/tool steps per message, a hard daily budget from
  `scripts/models.py`, a timeout per tool, and `stop` cancels immediately.
- **Everything means everything within the tools we have.** “Can do anything” is reached by growing a tested toolbox
  and skilltree, not by giving the model an unbounded prompt. If a capability is missing, the agent says what it
  needs; adding that capability makes it available to every future planning call.
- **Old project as reference, not as a fallback.** `old-project` contains `AgentController` and `ToolRegistry`
  (`src/main/java/gg/kai/aibrain/agent/`) and `scripts/mc_agent.py`. We reuse the loop and tool-calling protocol, but
  keep the deterministic body/worker layer that replaced the old all-LLM executor.

## Why tokens stay low in the end

Four independent mechanisms reduce the token cost of every request over time:

1. **Rule router (`understand.py`).** Fast, free, offline. Every new common sentence becomes a rule + test.
2. **Deterministic tool layer (`brain/tools.py`).** A tool performs a complete action and returns compact JSON, not a
   long transcript. The worker's existing measurement decides completion; the LLM does not poll or narrate steps.
3. **Plan cache (`brain/plans.json` or similar).** Verified agent plans for a normalised sentence go into a cache
   with a schema/version key. Repeats reuse the plan at 0 tokens. Preconditions are still checked by deterministic
   tools; stale or unsafe entries are rejected and replanned.
4. **Plan distillation.** Unknown/failed requests are logged as a small report. A human or coding agent turns the
   frequent ones into rules, skills or new tools with tests (T1/T2). Token spend on a task is a one-off development
   cost, not a permanent per-click cost.

Token call budget per request:

```
rules answer ──> 0 tokens
cached plan  ──> 0 tokens
simple chat/unknown ──> 1 LLM call + final answer
new multi-step task ──> 1 plan call + up to 8 tool observations (compact)
repeated task later ──> 0 tokens (rule or cached plan)
```

Only the sentence, a short list of available tools/skills and a small state summary go to the model
(inventory summary, position, health/food, nearby places/chests, active order). Never raw logs, full world dumps,
player names or server addresses.

## Architecture

```
Chat / browser
      |
      v
  rule router (0 tokens)
      | found ──────────────────────────────> existing worker/orderbook/body
      | not found
      v
  plan cache
      | hit ────────────────────────────────> deterministic tool plan
      | miss
      v
  agent loop (LLM with tool schemas)
      | tool_call -> brain/tools.py -> worker/orderbook/body_client -> compact result
      | repeat: observe -> next tool or final answer
      | success -> save/distil plan, update tests
      v
  final answer / finished order
```

The agentic character remains: the LLM is not replaced by a fixed script. It can
- decompose an open-ended wish into a sequence of tools,
- inspect state and choose the next action,
- react to a failed tool (e.g. missing item, unreachable target) and try another route,
- use memory, places, chests and optionally wiki/research tools,
- ask one short question when a detail is missing,
- talk naturally when no action is needed.

## New files and small changes

| File | Task |
|---|---|
| `brain/tools.py` | JSON schemas + implementations of all deterministic tools. Validates arguments, plans orders, awaits completion, returns compact results |
| `brain/agent.py` | OpenAI-compatible tool-calling client + bounded think/act/observe loop. Uses DeepSeek Flash first, OpenRouter free models as fallback, budget from `scripts/models.py` |
| `brain/plans.py` / `brain/plans.json` | Normalised-sentence plan cache and versioning. Only successful, validated plans are stored |
| `brain/planner.py` | Stays as single-shot JSON planner for simple unknown sentences; the agent is the new path for multi-step/ambiguous requests |
| `brain/worker.py` | Integrates rules -> cache -> single-shot planner -> agent fallback; handles answer-only replies as chat, cancellation and compact traces |
| `brain/index.html` | Collapsible “Agent steps” showing tool name, short arguments and result; no duplicate “Failed” bubble for answer-only replies |
| `scripts/models.py` | Shared hard budget, token accounting and per-request counters |
| `docs/skilltree/skills.json` | New capabilities, proofs and tests stay the source of truth for what the bot can do |

### Tools (v1)

All tools are deterministic, schema-validated and callable without Minecraft in unit tests:

| Tool | What it does |
|---|---|
| `get_state` | Compact state: position, health, food, inventory summary, dimension, active order, nearby players/places/chests |
| `get_item` / `bring_item` | Existing collect/deliver stages, including sets and tool/armor sets |
| `go_to` | Coordinates, remembered place, height, direction or dimension |
| `come_here` / `follow_player` / `wait_here` / `protect_player` | Existing movement and protection stages |
| `build_house` | Plan preview and build workflow with the existing yes/no confirmation |
| `take_from_chest` | Existing chest workflow, including the foreign-chest confirmation |
| `eat` / `replant` | Existing food and replant stages |
| `stop` | Immediately stops worker, body and any running agent session |
| `list_places` / `remember_place` / `forget_place` | Per-server/per-player place memory |
| `wiki_search` / `wiki_read` | Optional read-only research via `scripts/research.py`, 7-day cache, marked as information |

Tools never expose `get`/`goto`/server commands as arbitrary strings. The agent may only call named tools with
validated arguments. The body still enforces food minimums, protection rules, danger handling and build checks.

## Integration flow

1. A chat/browser message enters `worker._hoere`.
2. `understand.py` tries existing rules. If it understands, nothing changes: free and deterministic.
3. If not, check the plan cache for the normalised sentence.
4. If no cache hit and a model is configured, start an agent session in a background thread. Keep a temporary
   trace entry; do not create a visible failed order for conversation.
5. The agent gets a short system prompt, the user sentence, compact state and only the schemas of relevant tools
   (for example grouped by category, not all tools at once if the context grows).
6. Each tool call is executed by the deterministic layer, measured by the worker, and returned as a tiny JSON
   result: `{ok, done, delta, reason}` with at most a few lines.
7. On success, the agent ends with a short confirmation; the order/trace is saved, and the plan is cached or
   distilled into a rule/tool. On refusal/unclear, it ends with a chat answer, like #2 already does.
8. `stop`, disconnect, leave or a new order cancels the session; no leftover loop keeps spending tokens.

## Safety and limits

- Tool whitelist + strict JSON schemas; reject unknown fields, item names and quantities outside bounds.
- No shell, no server commands, no raw Minecraft chat commands, no self-destruction, no attacking players.
- Build and foreign chest flows keep their explicit `yes` confirmation.
- Maximum steps per message, tool timeout, total wall-clock timeout, daily USD budget, per-request token cap.
- `BLOCKMATE_AGENT=off` / `BLOCKMATE_MODEL=off` disables the agent fallback; rules and deterministic tools still work.
- Full audit protocol: tool name, arguments, duration, result, token usage; visible in the UI, persisted only as a
  compact trace.
- Sensitive data stays out of prompts: no server address, no account file, no tokens; player names only when a tool
  action truly needs a target, otherwise pseudonymised/omitted.

## Implementation phases

### Phase 0: contracts and baseline (½ day)

- Write `test_tools.py` with a fake body/worker and `test_agent.py` with scripted LLM responses (no network,
  no real tokens).
- Define compact JSON schemas and result formats.
- Measure current baseline: rules/planner share, tokens per model request, latency.

Acceptance: tests cover schema validation, malformed tool calls, loop limit, budget exhaustion and `stop`.

### Phase 1: agent loop with read-only tools (1–2 days)

- `brain/agent.py` with OpenAI-compatible tool calling (DeepSeek first, OpenRouter fallback, hard budget).
- Tools: `get_state`, `list_places`, `remember_place`, `forget_place`, `stop`.
- Compact prompt + state summary + trace in protocol/UI.
- Answer-only replies go through normal chat path (no failed order, no duplicate bubble).

Acceptance: a free-text question gets a useful answer; an impossible action is declined honestly; no order is
created for pure chat; loop stops at the configured limit and on `stop`.

### Phase 2: deterministic action tools (1–2 days)

- Wrap all existing worker/orderbook/body actions as tools: get/bring/go/come/follow/wait/protect/eat/replant/
  build/chest/sets.
- Tool execution goes through the existing order pipeline so progress, T2 behaviour and safety logic are unchanged.
- Add tests that every tool result is compact and every action is measured by the body, not by LLM claims.

Acceptance: existing 207 brain tests and lab unit tests stay green; agent can complete multi-step orders through
tools; no tool can issue arbitrary commands.

### Phase 3: cheap by default (1 day)

- Plan cache with schema version and precondition checks; cache hit rate and token cost in metrics/logs.
- Unknown-request report (`~/.cache/blockmate/unknown.jsonl` or similar) with sentence, answer, cost.
- Workflow to distil frequent unknowns into rules/tools + tests.
- UI shows agent steps collapsibly; answer-only messages stay clean.

Acceptance: repeated solved requests cost 0 tokens; common requests still hit rules; budget limit is enforced;
stop cancels an agent turn promptly.

### Phase 4: “can do everything” expansion (ongoing)

- Every new Minecraft ability enters the skilltree as a deterministic tool/skill with a proof and test.
- Research/wiki tools become available to the agent as optional read-only tools for unknown recipes/guides/mods.
- Add compact conversation context (last few relevant messages, remembered places/chests) without sending logs.
- Rollout on `mc.kai.gg` behind `BLOCKMATE_AGENT=1` for one owner; compare cost and success against rules/planner.

Acceptance metrics:
- ≥ 70–90 % of frequent requests handled by rules/cache at 0 tokens;
- token cost per new complex request below the daily budget and visible in the log;
- success rate measured by server state (T2/lab and real runs), never by model self-report;
- `stop` under 1–2 seconds; zero unsafe actions in tests; existing skilltree proofs unchanged.

## Testing

- Unit (no Minecraft): `brain/test_tools.py`, `brain/test_agent.py` with fake body and scripted LLM tool calls/
  errors/timeouts; budget and loop-limit tests; prompt injection and unvalidated argument tests.
- Scenarios: existing `brain/test_scenarios.py` plus agent-path versions of the 50 orders; verify world state, not
  model text.
- Lab (T2): existing lab suite plus at least one real in-game agent flow (e.g. free-form request requiring two
  tools) after the deterministic path is covered.
- Security/safety: tool cannot leave allowed commands, cannot bypass chest confirmation or build checks, cannot
  leak secrets; malicious chat input cannot become a tool name.

## Open questions to decide before Phase 2

- Which model/keys are allowed for the agent (DeepSeek Flash direct vs opencode key vs OpenRouter free fallback)?
- Should the agent talk in the player's language, and how much conversation memory per player?
- Where should plan cache live: beside `book.json` or in `~/.cache/blockmate/plans.json`?
- Should the agent plan be visible live step by step or only collapsed after completion?
- How much of `brain/planner.py` remains separate vs merged into `brain/agent.py`?

## Explicitly not part of this plan

- Reintroducing the old all-LLM controller that picks every block, path step and craft click.
- Runtime use of the old Java `AgentController`/`ToolRegistry` as-is. They are reference material in
  `old-project`; the deterministic body/worker/order pipeline remains the executor.
- Unbounded autonomous loops without budget, stop or human owners.
