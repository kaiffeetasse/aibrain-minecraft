# Agent layer: deterministic tools, LLM only when needed

As of 18.12.2026. Goal: Blockmate should be able to do everything a player can ask for — cheaply, reliably and
with an agentic character: it understands a goal, chooses tools, observes results, adjusts and remembers.

The short version:

> **The LLM plans and decides what to do next. Deterministic tools do all the work.**
> Every sentence or task that has been solved once becomes cheaper; common things cost 0 tokens.

## Fixed decisions

- **Rules first, always.** `understand.py` handles all common orders and questions in code (0 tokens). The LLM only
  runs when the rules do not understand a sentence, when a conversation needs a free answer, or for one short cached
  call that labels the visible subtask checklist of an already planned order.
- **The plan card shows the real breakdown.** Every order shows its task title and the concrete subtasks (`todos`,
  2–6) the LLM broke it down into — never one coarse rule stage duplicated as both title and only todo. Rules and
  deterministic tools still execute and measure the work; the LLM only names the visible steps.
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
visible todo breakdown ──> 1 small cached call (labels only; skipped when model/budget is off)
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
| `brain/planner.py` | Stays as single-shot JSON planner for simple unknown sentences; returns `todos` (visible subtask checklist) for plans and labels rule-planned orders; the agent is the new path for multi-step/ambiguous requests |
| `brain/orderbook.py` | Stores `todos` beside deterministic `etappen` and keeps old saved orders readable without `todos` |
| `brain/worker.py` | Integrates rules -> cache -> single-shot planner -> agent fallback; syncs todo status from measured etappe/tool results (never accepts model claims as ticks); handles answer-only replies as chat, cancellation and compact traces |
| `brain/index.html` | Plan card renders the task title and the `todos` checklist (fallback `etappen`), with progress and current line; collapsible “Agent steps” showing tool name, short arguments and result; no duplicate “Failed” bubble for answer-only replies |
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

## Visible task breakdown (`todos`)

The old console (`old-project`: `web/src/lib/agent-run.ts` `TaskPlan`/`PlanTodo`, `scripts/connector_agent.py`
`update_plan`) showed every task as a title plus a 2–6 item checklist. The current new UI renders `a.etappen` in the
plan card. Rule-planned orders such as `"baue ein haus für 2 personen"` are one `bauen` etappe, so the card repeats
the generated title as its only todo and says `0 of 1` (screenshot: “House for 2 people bei 22 87 26 bauen”). That is
not a task breakdown and does not match what the player asked for.

Design:

- **Data model.** An order keeps `etappen` (deterministic, validated, measured execution units) and gets an additional
  `todos` list: `[{text, status, etappe?}]`, 2–6 concrete imperative short steps in the player's language. `status`
  is one of `offen` / `laeuft` / `fertig` / `gescheitert` (UI maps it to the existing symbols). `etappe` optionally
  links a todo to its execution stage. Old books without `todos` stay readable and fall back to `etappen`.
- **Where the breakdown comes from.** The LLM is the only source of `todos`, never a hardcoded 1-line copy of the task.
  For planner/agent orders the same JSON response (or agent `update_plan` tool, as in the old project) returns the
  `todos` together with `etappen`/tool calls. For rule-handled orders (including `bauen`, chest, movement) one short
  background LLM call labels the already-fixed plan as 2–6 subtasks; it may not invent actions or change the plan.
  Its input is only the task sentence and the deterministic stages/tool names, and its result goes through the slice 2
  plan cache so repeats cost 0 tokens.
- **Truthful status.** Model output only supplies the todo texts; checkmarks are derived by `worker`/`orderbook` from
  the measured `etappen` and tool results: pending until its stage/tool starts, `laeuft` for the current one, `fertig`
  only when the worker's measurement proves the stage/tool done, `gescheitert`/`abgebrochen` when the order ends that
  way. The `now:` line still comes from the body/tool state (`z.kette` / active tool). Never tick a todo because the
  model claims it.
- **UI.** In `brain/index.html` the plan card title is the original task sentence (or short plan title), the checklist
  is `a.todos` when present and `a.etappen` otherwise. The footer counts the displayed checklist (`done of total`).
  A single stage is never repeated as both title and only todo. When the model is off, missing, over budget or a
  breakdown call fails, the card stays usable and shows the deterministic `etappen` exactly as today — no fake todos.
- **Tests.** Fake-LLM tests: build/task returns 2–6 todos, malformed/empty/extra todos are dropped or fall back;
  rule order `"baue ein haus für 2 personen"` shows multiple todos when a model is configured and one etappe offline;
  todo status changes only with measured etappe transitions; cache hit spends 0 tokens; old saved orders load.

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
7. After each measured stage/tool result, sync the visible `todos` status from that result; if a rule-handled order
   has no `todos` yet and a model is available, request the cached breakdown in the background without blocking
   execution.
8. On success, the agent ends with a short confirmation; the order/trace is saved, and the plan is cached or
   distilled into a rule/tool. On refusal/unclear, it ends with a chat answer, like #2 already does.
9. `stop`, disconnect, leave or a new order cancels the session; no leftover loop keeps spending tokens.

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

## Development slices

Build vertical slices, ordered by **impact divided by effort** and by dependencies. Do the cheap, high-impact
things first: make common requests free and reliable before adding an expensive agent loop, and prove the agent
loop with the most common actions before covering edge cases. Every slice is shippable behind `BLOCKMATE_AGENT`,
gives a user-visible or measurable benefit, can be validated early with offline tests plus one small live check,
and leaves rules/planner working as fallback. If a slice fails validation, turn the flag off; nothing else breaks.

Priority rule:

1. **P0 — free wins:** rule coverage, chat UX, metrics, plan cache, distillation. Highest value per line of code.
2. **P1 — common actions:** the tools players ask for most: get, bring, come/go, wait, follow, protect, build, chest,
   eat, replant.
3. **P2 — breadth and polish:** rare tools, research/wiki, conversation context, multi-agent, fancy UI.

### Slice 1: Chat path, measurement and fast rule wins (partly already live) — P0

**Delivered:** answer-only model replies are shown as normal chat, do not create failed orders and do not duplicate
“Failed” bubbles (`3619638`). The prompt also allows small talk and general questions.

**Still to add (cheap, immediate impact):**
- Add a compact metrics line per incoming message: route (`rule` / `planner` / `agent`), latency, tokens, cache hit
  and model name, in `~/.cache/blockmate/metrics.jsonl` (no message text or player names).
- Log unanswered sentences to `~/.cache/blockmate/unknown.jsonl`.
- Close obvious rule gaps for common requests (variants of get/bring/come/go/wait/stop/questions in English and
  German) using the README, scenarios and live unknowns as the source. Every rule added here is permanently free
  and reduces model cost.

**Validation (early):**
- Offline tests stay green; live `tell me a joke` and an impossible request each produce exactly one chat answer,
  no order entry, no “Failed” bubble.
- Metrics file grows and shows the first baseline: rule share, planner calls, tokens, latency.
- New rules have direct parser tests and are visible in `unknown.jsonl` becoming handled.

**Benefit:** immediate UX improvement, more requests understood for 0 tokens, and data to prioritize the rest.

### Slice 1b: Visible task breakdown (`todos`) — P0

**Problem:** the plan card in `brain/index.html` currently shows `a.etappen`. Rule-planned orders such as
`"baue ein haus für 2 personen"` have one `bauen` etappe, so the card repeats the generated title as its only todo
(“0 of 1”) instead of showing the concrete subtasks from the LLM like the old UI did.

**Deliver:**
- `orderbook.py` stores `todos` beside `etappen`; `worker.py` syncs todo status strictly from measured
  etappe/tool transitions.
- `planner.py` (planner JSON) and the agent loop (`update_plan`) return 2–6 concrete `todos`; rule-handled orders get
  one cached background breakdown call (labels only; skipped when model/budget is off; empty result falls back).
- `brain/index.html` plan card renders the original task title + `a.todos` checklist with progress (fallback
  `a.etappen`), no duplicate title/todo, keeps `now:` line.

**Validation (early):**
- Fake LLM tests: a build order shows 2–6 todos and checks only when the underlying stage is measured done; malformed
  or empty breakdown falls back; old order books load; cache hit spends 0 tokens; `BLOCKMATE_MODEL=off` behaves as
  before; `stop`/failure leaves no unfinished checkmark.

**Benefit:** the task card shows the real LLM breakdown the player expects, while execution, checkmarks and costs stay
deterministic and truthful.

### Slice 2: Cheap-by-default repeats (plan cache + distillation) — P0

Do this before the full agent loop: it needs no tool schema and immediately cuts the running cost of the existing
planner.

**Deliver:**
- Versioned plan cache for successful planner results: normalised sentence -> validated stages/answer, with schema
  version and lightweight precondition checks; invalidate on prompt/schema changes.
- Distillation workflow/script: rank `unknown.jsonl` and cache misses, turn frequent ones into rules, cached plans or
  new deterministic tools plus tests.
- Compact prompt/state summary (only what is needed) and token/cost breakdown per route.

**Validation (early):**
- Run the scenario suite twice: first with empty cache, second time solved repeats spend ~0 tokens.
- Cache entries are rejected when schema version or preconditions changed; malformed/unsafe cached plans are dropped
  and replanned.
- Live: a repeated new request costs 0 tokens; common tasks still hit rules; budget limit enforced.

**Benefit:** immediate token savings and reliability with small risk. Every repeated request becomes permanently free
before any agent-loop complexity is added.

### Slice 3: Minimal agent loop + first high-impact actions (`get_item`, `come_here`) — P1

Combine the walking skeleton with the very first useful action so this slice already has live value.

**Deliver:**
- `brain/tools.py` with schema validation and a small registry; `brain/agent.py` with OpenAI-compatible tool calling
  (DeepSeek first, OpenRouter fallback), feature flag `BLOCKMATE_AGENT`, step/timeout/day budget and compact trace
  in protocol/UI.
- Read-only tools: `get_state`, `list_capabilities`, `list_places`, `stop`.
- First write tools: `get_item` and `come_here`, implemented by creating existing `Etappe`/order entries and letting
  the worker/body execute and measure them. Tools wait for the deterministic result and return compact JSON
  (`{ok, done, delta, reason}`), not full state.
- Forced-agent test switch (`BLOCKMATE_AGENT=force`) and scripted fake LLM tests (`test_agent.py`, `test_tools.py`)
  with no network, no real tokens and no Minecraft.

**Validation (early):**
- Offline: malformed/unknown tool calls, loop limit, timeout, budget exhaustion and `stop` cancellation are covered.
- Live/lab check: a multi-step request with `get_item` then `come_here` changes server state, not just bot text.
  A failed tool (item unavailable) ends with a short reason instead of looping; `stop` cancels within 1–2 seconds.
- Existing 207 tests and rules remain green with the flag off and on; no tool can issue arbitrary commands.

**Benefit:** proves the full agentic act -> observe -> react cycle with the most common actions immediately, without
risking a single unusual capability first. This is the foundation for every later tool.

### Slice 4: High-frequency action tools in small batches — P1

Add the rest of the common tools one batch at a time, ordered by `unknown.jsonl`, scenario frequency and skilltree
demand. Each batch is a separate small change with schema, unit tests, scenario tests and, where it touches
Minecraft, a lab proof. Existing `worker`, `orderbook`, `body_client` and body safety stay in charge.

Suggested order:
1. movement/protection: `go_to`, `follow_player`, `wait_here`, `protect_player`;
2. delivery/building: `bring_item`, `build_house`, `take_from_chest`, `eat`, `replant`;
3. memory write tools: `remember_place`, `forget_place`;
4. sets/tools/armor are handled by the existing `get_item` layer, not one tool per item.

**Validation (early), per batch:**
- Offline tool tests + existing scenarios; no tool issues arbitrary commands; chest/build confirmations still work.
- One live or lab check per new tool; server state is the proof, never the model's report.
- Run all previous slices' tests and metrics; if cost or failure rate rises, disable the new batch.

**Benefit:** capability breadth grows visibly with every small batch; no big-bang release and no risk to existing
abilities.

### Slice 5: “Can do everything” expansion (continuous) — P2

**Deliver:**
- Add read-only `wiki_search` / `wiki_read` tools (7-day cache, marked as information) for unknown recipes, mods
  and guides.
- Keep a small, bounded conversation context per player (last relevant turns, places/chests; no logs, no secrets).
- Every new Minecraft ability enters the skilltree as a deterministic tool/skill + proof/test, immediately usable
  by rules and by the agent.
- Collapsible agent-step UI polish, budget dashboard, rollout on `mc.kai.gg` behind the flag; compare token
  cost/success with rules/planner and keep what wins.

**Validation (continuous):**
- Each new capability has its skilltree T1/T2 proof; live checks measure server state, not claims.
- Metrics gates per release: rule/cache share, token cost per new request, loop steps, `stop` latency, failure
  reasons, zero unsafe actions.
- If a new ability or tool makes results worse or more expensive, leave it behind the flag off.

**Benefit:** the toolbox grows toward “any request can be handled” without increasing the fixed per-request token
cost. The agentic character comes from combining validated deterministic tools, not from letting an LLM operate
every block.

### Slice gates (apply to every slice)

A slice ships only when:
1. Offline tests are green; no real LLM or Minecraft is needed for unit tests.
2. One cheap live/lab check proves the user-visible benefit on the real surface.
3. Metrics show route, latency and token cost; the day budget is still enforced.
4. `stop`, timeout, malformed arguments and unknown tools are handled safely.
5. With the flag off, rules/planner behave exactly as before.

## Testing

- Unit (no Minecraft): `brain/test_tools.py`, `brain/test_agent.py` with fake body and scripted LLM tool calls/
  errors/timeouts; budget and loop-limit tests; prompt injection and unvalidated argument tests; todo breakdown and
  measured-status tests from Slice 1b (including old books without `todos` and no-model fallback).
- Scenarios: existing `brain/test_scenarios.py` plus agent-path versions of the 50 orders; verify world state, not
  model text.
- Lab (T2): existing lab suite plus at least one real in-game agent flow (e.g. free-form request requiring two
  tools) after the deterministic path is covered.
- Security/safety: tool cannot leave allowed commands, cannot bypass chest confirmation or build checks, cannot
  leak secrets; malicious chat input cannot become a tool name.

## Open questions to decide before Slice 3

- Which model/keys are allowed for the agent (DeepSeek Flash direct vs opencode key vs OpenRouter free fallback)?
- Should the agent talk in the player's language, and how much conversation memory per player?
- Where should plan cache live: beside `book.json` or in `~/.cache/blockmate/plans.json`?
- Decided: the task's `todos` checklist is visible live in the plan card (Slice 1b); raw tool-by-tool agent steps
  remain collapsed under “Agent steps”.
- How much of `brain/planner.py` remains separate vs merged into `brain/agent.py`?

## Explicitly not part of this plan

- Reintroducing the old all-LLM controller that picks every block, path step and craft click. The LLM only labels
  the visible todo breakdown (Slice 1b); it does not execute or tick steps.
- Runtime use of the old Java `AgentController`/`ToolRegistry` as-is. They are reference material in
  `old-project`; the deterministic body/worker/order pipeline remains the executor.
- Unbounded autonomous loops without budget, stop or human owners.
