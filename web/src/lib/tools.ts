export type ToolCategory =
  | "Observation"
  | "Movement"
  | "World"
  | "Items"
  | "Research"
  | "Learning"
  | "Control";

export type Tool = {
  name: string;
  category: ToolCategory;
  summary: string;
  args: string;
};

export const TOOLS: Tool[] = [
  { name: "get_state", category: "Observation", summary: "Position, health, food, held item, inventory, nearby entities", args: "—" },
  { name: "scan_blocks", category: "Observation", summary: "Find blocks by id or tag, nearest first; histogram without filter", args: "block?, radius, limit" },
  { name: "inventory", category: "Observation", summary: "Carried items with counts and the selected slot", args: "—" },
  { name: "find_entities", category: "Observation", summary: "Entity positions, distance and tamed state", args: "type?, radius" },
  { name: "list_mods", category: "Observation", summary: "Loaded Fabric mods with id and version", args: "—" },
  { name: "move_to", category: "Movement", summary: "A* path to a block position, 128-block limit, stuck detection", args: "x, y, z" },
  { name: "mine_block", category: "World", summary: "Break one exact block with the best tool and collect the drop", args: "x, y, z" },
  { name: "mine_nearest", category: "World", summary: "Mine N blocks of a type, nearest first, collecting drops", args: "block, count, radius" },
  { name: "place_block", category: "World", summary: "Place a block item against a neighbouring solid face", args: "x, y, z, item" },
  { name: "build_box", category: "World", summary: "Floor, walls or roof between two corners, bottom-up, verified", args: "x1..z2, block, hollow" },
  { name: "use_block", category: "World", summary: "Right-click doors, buttons, levers, tables, mod machines", args: "x, y, z" },
  { name: "attack", category: "World", summary: "Melee on the vanilla cooldown until N targets are down", args: "target?, count" },
  { name: "container", category: "World", summary: "Deposit or withdraw items from a chest or barrel", args: "x, y, z, action, item?, count?" },
  { name: "collect_items", category: "World", summary: "Walk to nearby drops and pick them up", args: "radius" },
  { name: "interact_entity", category: "World", summary: "Feed, tame, shear or breed; reports tamed and owner", args: "entity, item?" },
  { name: "craft", category: "Items", summary: "Real recipes, shape-checked, 3x3 needs a crafting table", args: "item, count" },
  { name: "ensure_item", category: "Items", summary: "Obtain N via inventory, block source or mob drop", args: "item, count" },
  { name: "eat", category: "Items", summary: "Eat food until hunger is restored", args: "—" },
  { name: "equip", category: "Items", summary: "Move an item into the main hand", args: "item" },
  { name: "drop", category: "Items", summary: "Drop items at the bot's feet", args: "item, count" },
  { name: "web_search", category: "Research", summary: "Search the web, returns readable text", args: "query" },
  { name: "fetch_url", category: "Research", summary: "Fetch a page as plain text, allowlisted and cached", args: "url, maxChars?" },
  { name: "github_file", category: "Research", summary: "Read raw source from a GitHub repository", args: "repo, path, ref?" },
  { name: "save_skill", category: "Learning", summary: "Store a reusable procedure that future prompts receive", args: "name, when_to_use, steps" },
  { name: "list_skills", category: "Learning", summary: "List stored skills with success counters", args: "—" },
  { name: "recall_skills", category: "Learning", summary: "Find skills by keyword overlap", args: "query" },
  { name: "remember", category: "Learning", summary: "Store a durable fact", args: "key, value" },
  { name: "recall", category: "Learning", summary: "Look up stored facts", args: "query, limit?" },
  { name: "chat", category: "Control", summary: "Say something in public chat as the bot", args: "message" },
  { name: "finish", category: "Control", summary: "End the task with a verified summary", args: "summary" },
];

export const TOOL_CATEGORIES: ToolCategory[] = [
  "Observation",
  "Movement",
  "World",
  "Items",
  "Research",
  "Learning",
  "Control",
];
