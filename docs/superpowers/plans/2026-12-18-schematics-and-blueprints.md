# Plan: schematics and blueprint library for houses, farms and contraptions

> **Status 18.12.2026:** Partly implemented. Working: `scripts/blueprints.py` (NBT, Litematica, Sponge, validation,
> Abfielder/MineSchematic search and download fallback), palette/cells parsing and external plan folder in
> `Blueprint.java`, `brain/plan_search.py` (scoring, small model calls, chat follow-ups), worker preview/yes flow;
> late placement for water buckets, farmland tilling, common crops and common redstone/farm blocks.
> `GET /plaene` catalogue endpoint and imported-house/farm lab fixtures are in place.
> `B22.2` T2 green: imported two-storey house 200/200 and farm 34/34, 8 of 8 each (16 of 16).
> Curated Abfielder plans in `plans/`, `GET /api/plaene` and UI plan menu added; `B22.3` T2 green: curated web
> plan built via chat/preview/yes 8 of 8 times (144 of 144 blocks).
> Added block registry validation (`PlanCheck`), newer/modded block mapping with conversion metadata,
> expanded placement (beds, signs, trapdoors, gates, buttons, levers, rails, chains, hanging lanterns),
> plan index, UI plan info and UI web-plan search/import (`/api/plan`, `/api/plan_suche`).

> **For agentic workers:** Use `superpowers:subagent-driven-development` (recommended) or
> `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Blockmate can import real Minecraft schematics and blueprints (`.schem`, `.litematic`) from a local file or a
URL, turn them into the existing internal `Blueprint` format, show the plan with size, materials and warnings, and
build it in survival after "yes". The same path works for multi-storey houses, farms, redstone contraptions and
decorative builds. Useful imports are kept in the local plan catalogue and covered by lab tests.

**Architecture:** Import is an offline preparation step, not part of a fight or a running build. A new Python tool
`scripts/blueprints.py` reads the schematic, normalizes it to the internal plan JSON already used by `Blueprint.java`,
and updates `plans/index.json`. The Java body serves the catalogue over `GET /plaene`, validates block states against
the real 1.21.1 registry, and builds through the existing `Blueprint`/`PlanSchematic`/`BuildTask` pipeline. The brain
selects a catalogue plan by rules or model, always shows the preview first, and builds only after "yes".

**Tech Stack:** Python 3.12 standard library only (`gzip`, `struct`, `json`, `urllib.request`), Java 21, Jackson
(already in `body/`), JUnit 5, existing Gradle build and `body/lab` harness.

**Related:** [ROADMAP](../../ROADMAP.md), skilltree `B11`, `B12`, `B22`, `M9`, `M12`, and
[scripts/research.py](../../../scripts/research.py).

## Fixed decisions

- **Personal project: licences are ignored on purpose.** The importer records `source_url`, `imported_at` and `sha256`
  for reproducibility, but does not filter by licence.
- **No network from the body while playing.** Import/download is a preparation command. Imported source files and
  converted plans are committed under `body/` so CI and the lab stay offline and reproducible.
- **One runtime format.** Importer output becomes the internal `Blueprint` JSON; `Blueprint.load`, `PlanSchematic`,
  `BuildTask` and the lab keep one battle-tested path instead of adding a live NBT reader to Minecraft.
- **The internal symbol format is extended, not replaced.** Existing plans (`hut.json`, `house.json`) keep working.
  Because imported palettes can have more unique block states than the available single-character symbols, add optional
  `"palette"` + `"cells"` support to `Blueprint.parse` (and to `body/lab/build.py`).
- **Survival only, never creative cheats.** Block entities are placed as blocks; item contents and entity/spawner NBT
  are never spawned. Creative-only or destructive blocks (`command_block`, `barrier`, `structure_block`, `jigsaw`,
  `bedrock`, `spawner`, `end_portal_frame`, etc.) reject the plan.
- **Preview is mandatory.** Every imported plan shows title, size, origin, material list, category and warnings; the
  bot builds only after "yes" from the same player, same as B12.
- **Version checks are real.** Plans are checked against Minecraft 1.21.1. Unknown block IDs/states are rejected with
  a readable reason; a different `DataVersion` is shown as a warning and still checked block by block.
- **Bounded input.** Default limits: 8 MB compressed input, 64 × 64 × 64 cells and 12,000 non-air blocks; configurable
  per import. Larger plans fail early instead of hanging the builder.
- **Layered placement.** Static structure first; then attachments, fluids, crops and redstone/containers in explicit
  phases. Dynamic block properties (`powered`, `lit`, `open`, `age`, `moisture`, `distance`, ...) are ignored when
  checking the final result, while orientation (`facing`, `axis`, `half`, `type`, ...) is verified.

## Target files

| File | Task |
|---|---|
| `scripts/blueprints.py` | NBT reader, schematic converter, validation, CLI import from file/URL, index maintenance |
| `scripts/test_blueprints.py` | offline tests with handcrafted Sponge/Litematica data and mocked download |
| `body/blueprints/` | optional raw imported files for provenance, or `.gitignore` cache if we only keep JSON |
| `body/src/main/resources/plans/index.json` | catalogue metadata: name, title, kind, tags, size, blocks, source, sha256 |
| `body/src/main/resources/plans/*.json` | existing plans plus imported converted plans |
| `body/src/main/java/gg/kai/body/decide/Blueprint.java` | palette/cells parsing, item/category helpers, validation hooks |
| `body/src/main/java/gg/kai/body/decide/PlanCatalog.java` | pure catalogue reading, filtering and selection by kind/tags |
| `body/src/main/java/gg/kai/body/decide/PlacePhase.java` | pure placement order: structure, attach, fluid, plant, redstone |
| `body/src/main/java/gg/kai/body/building/PlanCheck.java` | Java-side block-state validation with Minecraft registry |
| `body/src/main/java/gg/kai/body/building/BuildTask.java` | phased placement and expanded dynamic property handling |
| `body/src/main/java/gg/kai/body/building/PlanSchematic.java` | parser/compare updates for imported states and dynamic properties |
| `body/src/main/java/gg/kai/body/decide/Attach.java` | hand-placement rules for trapdoors, gates, signs, ladders, etc. |
| `body/src/main/java/gg/kai/body/api/Api.java` | `GET /plaene`, warnings/category in `GET /plan` |
| `body/src/test/java/gg/kai/body/decide/*Test.java` | T1 tests for catalogue, phases, item mapping, parsing |
| `body/lab/build.py`, `body/lab/schematic.py` | fixtures lab scenarios for imported house and simple farm |
| `brain/body_client.py`, `brain/worker.py`, `brain/understand.py`, `brain/planner.py` | catalogue cache, plan selection, preview flow |
| `brain/test_understand.py`, `brain/test_worker.py`, `brain/test_planner.py` | rule and model selection tests |
| `README.md`, `brain/README.md`, `body/README.md`, `docs/ROADMAP.md`, `docs/GAME_KNOWLEDGE.md` | interface and status updates |
| `docs/skilltree/skills.json`, `docs/skilltree/blockmate.md`, `docs/skilltree/tests.json` | map imported-plan checks to B22/M9/M12 after they are green |

## Task 1: NBT reader and schematic importer (T1)

**Files:** Create `scripts/blueprints.py`, `scripts/test_blueprints.py`. Create `body/blueprints/README.md` and a small
test fixture directory if needed.

**Produces:**
- `read_nbt(data: bytes) -> dict` — gzip auto-detect, NBT tags 0–12, depth and array-length limits.
- `parse_schematic(data: bytes) -> dict` — detects and parses Sponge `.schem` v2/v3 and Litematica `.litematic`:
  dimensions, palette, packed/varint block data, offset, data version, tile-entity/entity keys ignored safely.
- `to_plan(cells, title, meta) -> dict` — writes internal JSON with `title`, `front: "south"`, `palette`, `cells` and
  metadata. Coordinates map `x` east, `z` south, `y` up; rows run west→east, layers bottom→top; minimum corner is
  shifted to `0 0 0`, original offset goes to `meta`.
- `validate_plan(plan) -> list[str]` — size/block limits, palette/cell bounds, missing blocks, forbidden block IDs.
- CLI:
  `python3 scripts/blueprints.py import <file-or-url> --name <name> --title "<title>" --kind house --tags "house,multi-storey" [--max-blocks N]`
  writes `body/blueprints/<name>.<ext>` (raw source), `body/src/main/resources/plans/<name>.json`, and atomically
  updates `plans/index.json`. Also `list`, `validate <name>`, `remove <name>`.

Tests in `scripts/test_blueprints.py`:
- Handcrafted NBT bytes for a small Sponge v2/v3 schematic and a Litematica region (including signed packed longs and
  multi-property palette entries) parse to the expected cells.
- Orientation: a marker at schematic `(x=1, y=2, z=3)` lands at `cells[2][3][1]`; offset normalization is correct.
- More unique block states than one-character symbols still round-trip through `palette`/`cells`; air and "unchanged"
  cells are distinguished.
- Corrupt gzip, unknown version, truncated array, oversized dimensions/blocks and excessive NBT depth are rejected with
  clear errors.
- `import` from a local file creates JSON + index entry with `sha256`; URL mode is tested with `_download` mocked, no
  network; partial writes never corrupt the catalogue; no licence metadata is required.
- `python3 -m unittest discover -s scripts -p 'test_blueprints.py'` fails before implementation and passes after.

- [ ] write the tests, confirm they fail for the expected reasons
- [ ] implement NBT reader, Sponge v2/v3 and Litematica parsers, internal JSON writer, validation and CLI
- [ ] document supported formats and limits in `body/blueprints/README.md`
- [ ] run `scripts/check.sh`, commit, push

## Task 2: Body format, catalogue and validation (T1)

**Files:** Modify `body/src/main/java/gg/kai/body/decide/Blueprint.java`,
`body/src/main/java/gg/kai/body/api/Api.java`; create
`body/src/main/java/gg/kai/body/decide/PlanCatalog.java`,
`body/src/main/java/gg/kai/body/decide/PlacePhase.java`,
`body/src/main/java/gg/kai/body/building/PlanCheck.java`,
`body/src/main/resources/plans/index.json`; create tests
`body/src/test/java/gg/kai/body/decide/PlanCatalogTest.java`, `BlueprintTest.java`, `PlacePhaseTest.java`.

**Produces:**
- `Blueprint.parse` accepts both the old `symbols`/`layers` format and the new `palette`/`cells` format. Existing
  `hut.json`, `house.json` and `for_N` stay unchanged.
- `Blueprint.materials()` uses a complete `Blueprint.item()` map for imported blocks (`wall_torch` → `torch`,
  `redstone_wire` → `redstone`, doors upper half skip, water/lava → bucket, crops → seeds where relevant).
- `PlacePhase.of(block)` classifies cells as `STRUCTURE`, `ATTACH`, `FLUID`, `PLANT` or `REDSTONE`; `Blueprint.order()`
  uses this order and `Blueprint.attached()`/late placement stays compatible.
- `PlanCatalog` reads `plans/index.json`: `entries()`, `named(name)`, `search(kind, tags)` and returns immutable
  entries; it also exposes the generated `for_1`…`for_6` entries. Missing/malformed index fails clearly.
- `PlanCheck.problems(Blueprint)` in `building/` validates every block state through `Registries.BLOCK`/state parser,
  rejects forbidden creative-only blocks, ignores tile-entity payloads, and separates warnings (other `DataVersion`,
  ignored NBT, fluids/crops/redstone that need extra setup) from fatal errors.
- `GET /plaene` returns the catalogue (name, title, kind, tags, size, blocks, source metadata). `GET /plan?name=…`
  returns the existing fields plus `kategorie`, `hinweise` and `probleme`; fatal problems are HTTP 400.
- Tests cover: palette parsing and old-format compatibility, material list for imported blocks, phase classification,
  catalogue search/precedence, forbidden block detection (pure string rules) and malformed index handling.
- `./gradlew test` green; the existing Java T1 tests stay unchanged except intentional new cases.

- [ ] write `BlueprintTest`, `PlanCatalogTest`, `PlacePhaseTest` first; confirm red
- [ ] implement format/catalogue/phase/materials changes and `PlanCheck`
- [ ] add `GET /plaene` and plan warnings to `Api.java`; update `brain/body_client.py` with `plaene()` and `brain/README.md`
- [ ] build with `cd body && ./gradlew test`, run `scripts/check.sh`, commit, push

## Task 3: Build imported static multi-storey houses (T2)

**Files:** Modify `body/src/main/java/gg/kai/body/decide/Attach.java`,
`body/src/main/java/gg/kai/body/building/BuildTask.java`,
`body/src/main/java/gg/kai/body/building/PlanSchematic.java`,
`body/lab/build.py`; create `body/lab/schematic.py` and the imported house fixture plan
`body/src/main/resources/plans/house_two_storey.json`; update `body/lab/lab.py`.

**Produces:**
- Imported fixture `house_two_storey`: two floors, stairs/slabs, doors, trapdoors, fences/panes and torches, converted
  by `scripts/blueprints.py import` from a committed `.schem` fixture.
- `Attach.of/place` handles the extra hand-placed blocks in the fixture (trapdoors, fence gates, ladders, signs) with
  correct support/side/orientation; existing door/torch/stairs logic stays.
- `PlanSchematic.IGNORED` (and mirrored `body/lab/build.py` `IGNORED`) includes only game-controlled properties
  (`powered`, `open`, `lit`, `extended`, `triggered`, `distance`, `age`, `moisture`, `waterlogged`, etc.) while
  orientation and shape stay verified.
- `BuildTask` builds the imported plan from its minimum corner, verifies every cell at the end, removes scaffolding,
  and reports `[bau] Fertig …` exactly as today.
- Lab scenario in `body/lab/schematic.py` builds the imported two-storey house from server-provided materials and
  checks every block against the fixture plus zero leftover scaffold dirt; register it in `lab.py` under B22.2 (and
  B11 if it fits the existing grouping) and only write results with `body/lab/lab.py … --write`.

- [ ] add fixture `.schem` + convert with `scripts/blueprints.py import`, commit both source and JSON
- [ ] add T1 tests for attachment/item/ignored-property rules
- [ ] add lab scenario and run `python3 body/lab/lab.py B22.2 --runs 8` until 8 of 8
- [ ] update `docs/skilltree/tests.json` via the lab writer, regenerate skilltree pages, commit, push

## Task 4: Brain picks catalogue plans and keeps the yes-first flow (T1)

**Files:** Modify `brain/body_client.py`, `brain/worker.py`, `brain/understand.py`, `brain/planner.py`,
`brain/test_understand.py`, `brain/test_worker.py`, `brain/test_planner.py`, optionally `brain/scenario_model.json`.

**Produces:**
- Worker caches `GET /plaene` at startup and whenever the catalogue changes; failure to fetch keeps the existing
  `for_N` house path working.
- `verstehe(..., plaene=…)` understands descriptions with attributes: `"build a two-storey house"`,
  `"bau ein Haus mit 2 Etagen"`, `"build an automatic sugar cane farm"`, `"bau eine zuckerrohrfarm"`,
  `"build an iron farm"`. Matching uses kind/title/tags/aliases from `PlanCatalog`; unique best returns
  `Verstanden("bauen", was=<plan-name>)`, ambiguous returns a question listing up to 3 names, no match falls back to
  the existing `for_N` rule/planner.
- `_vorschlagen` calls `GET /plan?name=<name>&holz=…`, displays title, size, materials, location, category and warnings;
  it builds only after `"yes"` within `VORSCHLAG` seconds from the same player.
- `planner.py` prompt documents `{"art":"bauen","plan":"<catalogue-name>"}` and includes only a compact catalogue
  (name, title, tags, max 30 entries, no internal paths). `_etappe` rejects names not in the catalogue. A planner
  result containing a building stage is converted by `_geplantes` into the same preview/yes proposal, never straight
  into an order.
- Tests: rule matches multi-storey/farm plans and asks on ambiguity; unknown plan name from the model is rejected;
  planner building stage creates a proposal and no body command before "yes"; imported plan preview and yes flow works
  even when the player is not visible (builds next to the bot).

- [ ] write tests first and confirm red
- [ ] implement catalogue cache, rule selection, planner schema/validation and preview routing
- [ ] run `python3 -m unittest discover -s brain -p 'test_*.py'`, `scripts/check.sh`, commit, push

## Task 5: Farms, fluids, crops and redstone phases (T2)

**Files:** Modify `body/src/main/java/gg/kai/body/building/BuildTask.java`,
`body/src/main/java/gg/kai/body/decide/Attach.java`,
`body/src/main/java/gg/kai/body/decide/Blueprint.java`,
`body/src/main/java/gg/kai/body/building/PlanSchematic.java`; create `body/lab/farm.py` or extend
`body/lab/schematic.py`; update `body/lab/lab.py` and skilltree mapping for `M9`/`M12`.

**Produces:**
- Structure is built first. Then special phases:
  - fluids (`water`, `lava`) placed with buckets only after their containment exists, so water does not wash away
    farmland/redstone; waterlogged blocks handled after the base block;
  - farmland/crops/saplings planted only on valid support with light/water checks, using hoe/seeds from inventory;
  - redstone and containers (wire, repeater, comparator, piston, observer, hopper, dispenser, dropper, rail, button,
    lever, pressure plate) placed in dependency order; dynamic states are not compared strictly, orientation is.
- `GET /plan` warns before "yes" when a plan needs buckets/hoes/seeds/tools or contains non-static blocks; the player
  sees what must be supplied.
- Lab fixtures: a small irrigated crop farm with water source/farmland/water channels and an automatic sugar cane
  farm blueprint with observer, piston, hopper and chest. Verify block correctness, no unintended water flow, and the
  existing `M9.1`/`M9.2` checks (observer triggers piston, hoppers deliver to chest) using the lab's tick stepping.
- Do not make `M9.3`/`M12.3` (10 min / 1 hour runtime) part of the fast lab; mark those as daily/long checks in
  `tests.json` only after a real run.

- [ ] add pure `PlacePhase`/item tests for fluids, crops and redstone ordering
- [ ] implement phased placement and warnings; run Java T1 and `scripts/check.sh`
- [ ] add lab farm blueprint scenarios; run the targeted T2 checks until 8 of 8
- [ ] record results via lab writer, update `docs/GAME_KNOWLEDGE.md` with verified 1.21.1 rules, commit, push

## Task 6: Optional download from chat and source catalog

**Files:** Modify `scripts/blueprints.py` (reuse import function), `brain/worker.py`, `brain/understand.py`,
`brain/body_client.py`, `body/src/main/java/gg/kai/body/decide/Blueprint.java`,
`body/src/main/java/gg/kai/body/api/Api.java`; update `README.md`, `docs/OPERATIONS.md`.

**Produces:**
- A shared writable plan directory (env `BLOCKMATE_PLANS`, default `~/.local/share/blockmate/plans`) is checked by
  `Blueprint.load` after built-in `plans/` resources; the brain and body on the same machine see the same directory.
- Chat/UI command `"lade bauplan von <url>"` / `"load blueprint from <url>"` runs the same importer in the background
  (size/time limits, one download at a time), writes to that shared directory, validates, updates the catalogue, and
  replies with title/size/materials/warnings plus "say build it to preview". A direct URL to a `.schem`/`.litematic`
  file is enough; website HTML scraping is deliberately not implemented. For pages behind a download button, the
  player or an agent saves the file locally and imports that path.
- Existing `scripts/research.py` stays read-only for rules/guides; it is not used to fetch arbitrary files. Plan source
  URLs and hashes are shown in the UI list but never sent to the planner model.
- Tests cover invalid URL/scheme, oversized download, network failure cleanup, catalogue reload and no build before
  preview.

- [ ] add the shared directory lookup and reload endpoint with tests
- [ ] add rule + English/German chat sentences and background import worker
- [ ] document usage and limits in README and OPERATIONS

## Review focus

- A downloaded plan cannot make the bot place command blocks, barriers, spawners, items or entities; it is just
  blocks, checked against 1.21.1.
- An imported plan with unknown block IDs fails at import or preview with the offending block named, never halfway
  through a build.
- A plan with more unique block states than one character still parses in Java and in `body/lab/build.py`.
- Dynamic redstone/fluid states do not make the final block check fail; orientation mistakes still do.
- "Stop" still wins during preview, import and every build phase.
- Existing `hut`, `house` and `for_N` tests stay green throughout.
