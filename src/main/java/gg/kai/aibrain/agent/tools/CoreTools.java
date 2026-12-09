package gg.kai.aibrain.agent.tools;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.tags.TagKey;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;

import java.util.List;
import java.util.function.Predicate;

import gg.kai.aibrain.agent.AgentController;
import gg.kai.aibrain.agent.AgentTool;
import gg.kai.aibrain.agent.ToolCallResult;
import gg.kai.aibrain.agent.ToolRegistry;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.InventoryTools;
import gg.kai.aibrain.bot.tasks.MineNearestTask;
import gg.kai.aibrain.bot.tasks.WaitTask;
import gg.kai.aibrain.body.BodyBackend;
import gg.kai.aibrain.body.LocalBody;
import gg.kai.aibrain.body.RemoteBody;
import gg.kai.aibrain.config.AIBrainConfig;
import gg.kai.aibrain.util.BlockScan;

import static gg.kai.aibrain.agent.ToolRegistry.bool;
import static gg.kai.aibrain.agent.ToolRegistry.integer;
import static gg.kai.aibrain.agent.ToolRegistry.props;
import static gg.kai.aibrain.agent.ToolRegistry.schema;
import static gg.kai.aibrain.agent.ToolRegistry.string;

/**
 * Deterministic world interaction. Every tool reads or writes the real level;
 * nothing here simulates keystrokes or interprets screenshots.
 */
public final class CoreTools {
	private CoreTools() {
	}

	/** Set when find_entities returned nothing; used to stop blind wandering. */
	private static boolean entitySearchEmpty = false;

	public static void resetSearchGuard() {
		entitySearchEmpty = false;
	}

	public static void register(ToolRegistry registry) {
		registry.register(stateTool());
		registry.register(scanTool());
		registry.register(locateBiomeTool());
		registry.register(waitTool());
		registry.register(inventoryTool());
		registry.register(moveTool());
		registry.register(mineTool());
		registry.register(mineNearestTool());
		registry.register(placeTool());
		registry.register(chatTool());
		registry.register(craftTool());
		registry.register(containerTool());
		registry.register(attackTool());
		registry.register(useBlockTool());
		registry.register(eatTool());
		registry.register(equipTool());
		registry.register(dropTool());
		registry.register(buildBoxTool());
		registry.register(ensureItemTool());
		registry.register(interactEntityTool());
		registry.register(collectItemsTool());
		registry.register(findEntitiesTool());
		registry.register(enterPortalTool());
		registry.register(shootTool());
		registry.register(fishTool());
		registry.register(finishTool());
	}

	// --- observation --------------------------------------------------------

	public static JsonObject snapshot(AIBrainPlayer bot) {
		JsonObject json = new JsonObject();
		json.add("pos", numbers(bot.getX(), bot.getY(), bot.getZ()));
		json.addProperty("block_pos", bot.blockPosition().toShortString());
		json.addProperty("dimension", bot.level().dimension().identifier().toString());
		json.addProperty("health", bot.getHealth());
		json.addProperty("food", bot.getFoodData().getFoodLevel());
		json.addProperty("gamemode", bot.gameMode.getGameModeForPlayer().getName());
		json.addProperty("held", InventoryTools.heldItem(bot));
		json.addProperty("on_ground", bot.onGround());
		json.addProperty("block_below", BuiltInRegistries.BLOCK
			.getKey(bot.level().getBlockState(bot.blockPosition().below()).getBlock()).toString());
		json.add("inventory", InventoryTools.summary(bot));

		JsonArray entities = new JsonArray();
		for (Entity entity : bot.level().getEntities(bot, bot.getBoundingBox().inflate(10.0), candidate -> true)) {
			if (entity == bot) {
				continue;
			}
			JsonObject entry = new JsonObject();
			entry.addProperty("type", BuiltInRegistries.ENTITY_TYPE.getKey(entity.getType()).toString());
			entry.addProperty("distance", round(entity.distanceTo(bot)));
			entry.add("pos", numbers(entity.getX(), entity.getY(), entity.getZ()));
			entry.addProperty("hostile", entity instanceof net.minecraft.world.entity.monster.Enemy);
			entry.addProperty("alive", entity.isAlive());
			entities.add(entry);
		}
		json.add("entities", entities);
		return json;
	}

	private static AgentTool stateTool() {
		return ToolRegistry.tool("get_state",
			"Current position, health, food, held item, inventory, dimension, time and nearby entities. "
				+ "Call this first when you are unsure about the situation.",
			schema(props(), new String[0]),
			(bot, args) -> {
				BodyBackend body = AIBrainConfig.body();
				if (body instanceof RemoteBody remote) {
					// HTTP never runs on the tick thread: read /state as an async task.
					return ToolCallResult.action(remote.stateTask());
				}
				JsonObject json = body.state(bot);
				json.addProperty("ok", true);
				return ToolCallResult.immediate(json.toString());
			});
	}

	/**
	 * Nächstes Biom über den Weltgenerator finden — der Weg aus einer Wüste ohne
	 * Bäume. Nutzt dieselbe Suche wie /locate biome, ohne Command-Output zu parsen.
	 */
	private static AgentTool locateBiomeTool() {
		JsonObject properties = props("biome",
			string("Biome id or tag, e.g. minecraft:forest or #minecraft:is_forest"));
		properties.add("radius", integer("Search radius in blocks, default 640, max 3200"));
		return ToolRegistry.tool("locate_biome",
			"Finds the nearest biome of a type (id or #tag) and returns its coordinates, distance and "
				+ "compass direction. Use it when scan_blocks finds nothing of the needed kind nearby: "
				+ "do not wander, locate the biome, then walk there in move_to steps of at most 128 blocks.",
			schema(properties),
			(bot, args) -> {
				String raw = args.has("biome") ? args.get("biome").getAsString().trim() : "";
				int radius = Math.max(64, Math.min(3200, optInt(args, "radius", 640)));
				if (raw.isEmpty()) {
					return ToolCallResult.immediate(
						"{\"ok\":false,\"error\":\"biome required, e.g. minecraft:forest or #minecraft:is_forest\"}");
				}
				boolean isTag = raw.startsWith("#");
				String idText = isTag ? raw.substring(1) : raw;
				if (!idText.contains(":")) {
					idText = "minecraft:" + idText;
				}
				net.minecraft.resources.Identifier id = net.minecraft.resources.Identifier.tryParse(idText);
				if (id == null) {
					return ToolCallResult.immediate("{\"ok\":false,\"error\":\"invalid biome id\"}");
				}
				net.minecraft.tags.TagKey<net.minecraft.world.level.biome.Biome> tagKey = isTag
					? net.minecraft.tags.TagKey.create(net.minecraft.core.registries.Registries.BIOME, id)
					: null;
				java.util.function.Predicate<net.minecraft.core.Holder<net.minecraft.world.level.biome.Biome>> predicate =
					holder -> tagKey != null ? holder.is(tagKey)
						: holder.unwrapKey().map(key -> key.identifier().equals(id)).orElse(false);
				com.mojang.datafixers.util.Pair<net.minecraft.core.BlockPos,
					net.minecraft.core.Holder<net.minecraft.world.level.biome.Biome>> found;
				try {
					net.minecraft.server.level.ServerLevel level = bot.level();
					found = level.getChunkSource().getGenerator().getBiomeSource().findClosestBiome3d(
						bot.blockPosition(), radius, 32, 64, predicate,
						level.getChunkSource().randomState(), level);
				} catch (RuntimeException error) {
					return ToolCallResult.immediate("{\"ok\":false,\"error\":\"biome search failed: "
						+ error.getMessage() + "\"}");
				}
				JsonObject json = new JsonObject();
				if (found == null) {
					json.addProperty("ok", false);
					json.addProperty("error", "no " + raw + " within " + radius + " blocks");
					json.addProperty("hint", "try another biome tag (e.g. #minecraft:is_forest) or a larger radius");
					return ToolCallResult.immediate(json.toString());
				}
				net.minecraft.core.BlockPos pos = found.getFirst();
				double dx = pos.getX() - bot.getX();
				double dz = pos.getZ() - bot.getZ();
				json.addProperty("ok", true);
				json.add("pos", numbers(pos.getX() + 0.5, pos.getY(), pos.getZ() + 0.5));
				json.addProperty("block_pos", pos.toShortString());
				json.addProperty("distance", round(Math.sqrt(dx * dx + dz * dz)));
				json.addProperty("direction", compass(dx, dz));
				json.addProperty("biome", found.getSecond().unwrapKey()
					.map(key -> key.identifier().toString()).orElse("unknown"));
				json.addProperty("hint", "walk there with move_to calls of at most 128 blocks, then scan again");
				return ToolCallResult.immediate(json.toString());
			});
	}

	private static AgentTool scanTool() {
		JsonObject properties = props(
			"block", string("Block id like minecraft:oak_log or a tag like #minecraft:logs (optional)."),
			"radius", integer("Search radius in blocks, 1-24. Default 8."),
			"limit", integer("Maximum results, default 10, max 40."));
		return ToolRegistry.tool("scan_blocks",
			"Finds blocks by id or tag around the bot, nearest first. Without a filter it returns a "
				+ "histogram of nearby blocks. Use it to locate resources instead of guessing coordinates.",
			schema(properties),
			(bot, args) -> {
				int radius = Math.max(1, Math.min(32, optInt(args, "radius", 8)));
				int limit = Math.max(1, Math.min(40, optInt(args, "limit", 10)));
				String spec = args.has("block") ? args.get("block").getAsString().trim() : "";
				JsonObject json = new JsonObject();
				if (spec.isEmpty()) {
					JsonObject histogram = new JsonObject();
					for (BlockPos pos : BlockScan.find(bot.level(), bot.blockPosition(), radius, state -> true, 4000)) {
						String id = BuiltInRegistries.BLOCK.getKey(bot.level().getBlockState(pos).getBlock()).toString();
						histogram.addProperty(id, histogram.has(id) ? histogram.get(id).getAsInt() + 1 : 1);
					}
					json.addProperty("ok", true);
					json.addProperty("mode", "histogram");
					json.add("blocks", histogram);
					return ToolCallResult.immediate(json.toString());
				}
				Predicate<BlockState> filter = filterFor(spec);
				if (filter == null) {
					return ToolCallResult.error("unknown block or tag: " + spec);
				}
				List<BlockPos> found = BlockScan.find(bot.level(), bot.blockPosition(), radius, filter, limit);
				JsonArray blocks = new JsonArray();
				for (BlockPos pos : found) {
					JsonObject entry = new JsonObject();
					entry.add("pos", numbers(pos.getX(), pos.getY(), pos.getZ()));
					var state = bot.level().getBlockState(pos);
					entry.addProperty("block", BuiltInRegistries.BLOCK.getKey(state.getBlock()).toString());
					// The id alone cannot tell a ripe crop from a seedling: wheat
					// is minecraft:wheat from age=0 to age=7 (measured 2026-12-07:
					// the agent planted wheat, scanned, saw "wheat", and had no way
					// to know it was still age=1). Carry the properties along.
					entry.addProperty("state", state.toString()
						.replace("Block{", "").replace("}", ""));
					entry.addProperty("distance", round(Math.sqrt(pos.distSqr(bot.blockPosition()))));
					blocks.add(entry);
				}
				json.addProperty("ok", true);
				json.addProperty("count", found.size());
				json.addProperty("filter", spec);
				json.add("blocks", blocks);
				return ToolCallResult.immediate(json.toString());
			});
	}

	private static AgentTool inventoryTool() {
		return ToolRegistry.tool("inventory",
			"Lists carried items with counts and the selected hotbar slot.",
			schema(props(), new String[0]),
			(bot, args) -> {
				JsonObject json = new JsonObject();
				json.addProperty("ok", true);
				json.addProperty("held", InventoryTools.heldItem(bot));
				json.addProperty("selected_slot", bot.getInventory().getSelectedSlot());
				json.add("items", InventoryTools.summary(bot));
				return ToolCallResult.immediate(json.toString());
			});
	}

	// --- actions ------------------------------------------------------------

	private static AgentTool waitTool() {
		JsonObject properties = props(
			"seconds", integer("How long to wait, 1-100 seconds. Default 30."));
		return ToolRegistry.tool("wait",
			"Pauses without touching the world, so slow processes can advance (wheat needs minutes "
				+ "to reach age=7 even with random_tick_speed, a furnace needs seconds per item). "
				+ "Use it instead of calling scan_blocks over and over: repeated identical calls are "
				+ "counted as a loop and end the task.",
			schema(properties),
			(bot, args) -> {
				int seconds = Math.max(1, Math.min(100, optInt(args, "seconds", 30)));
				return ToolCallResult.action(new WaitTask(seconds * 20));
			});
	}

	/** Nächste Zelle um {@code wanted}, in der der Körper stehen kann (max. ±12 y). */
	private static BlockPos snapToStandable(net.minecraft.server.level.ServerLevel level, BlockPos wanted) {
		for (int offset = 0; offset <= 12; offset++) {
			for (int direction : new int[] {1, -1}) {
				BlockPos candidate = wanted.offset(0, offset * direction, 0);
				if (!level.isLoaded(candidate)) {
					continue;
				}
				boolean feet = level.getBlockState(candidate).isAir();
				boolean head = level.getBlockState(candidate.above()).isAir();
				boolean ground = !level.getBlockState(candidate.below()).isAir();
				if (feet && head && ground) {
					return candidate;
				}
			}
		}
		return wanted;
	}

	private static AgentTool moveTool() {
		JsonObject properties = props(
			"x", integer("Target block x"),
			"y", integer("Target block y (feet level)"),
			"z", integer("Target block z"));
		return ToolRegistry.tool("move_to",
			"Walks a computed path to a block position (max 128 blocks per call). Returns arrived=false "
				+ "with a reason when the goal is unreachable, so chain shorter moves if needed.",
			schema(properties, "x", "y", "z"),
			(bot, args) -> {
				BlockPos wanted = new BlockPos(reqInt(args, "x"), reqInt(args, "y"), reqInt(args, "z"));
				// Der Agent rät die y-Höhe oft (Startwert minus eins). Ein Ziel mitten im
				// Sand scheitert dann mit "goal is solid". Wir snappen auf die nächste
				// Zelle mit zwei freien Blöcken über festem Boden (2026-12-09).
				BlockPos goal = snapToStandable(bot.level(), wanted);
				BodyBackend body = AIBrainConfig.body();
				// The guard measures from the fake player, so it only applies to the local body.
				double distance = Math.sqrt(goal.distSqr(bot.blockPosition()));
				if (body instanceof LocalBody && entitySearchEmpty && distance > 24.0) {
					return ToolCallResult.error("the last find_entities call found nothing; refusing to travel "
						+ distance + " blocks to a guess. Search another entity type or call finish with success=false.");
				}
				return body.moveTo(bot, goal);
			});
	}

	private static AgentTool mineTool() {
		JsonObject properties = props(
			"x", integer("Block x"),
			"y", integer("Block y"),
			"z", integer("Block z"));
		return ToolRegistry.tool("mine_block",
			"Breaks exactly the block at this position with the best available tool, then walks over and "
				+ "collects the drop. The bot walks into reach automatically.",
			schema(properties, "x", "y", "z"),
			(bot, args) -> {
				BlockPos target = new BlockPos(reqInt(args, "x"), reqInt(args, "y"), reqInt(args, "z"));
				return AIBrainConfig.body().mine(bot, target);
			});
	}

	private static AgentTool mineNearestTool() {
		JsonObject properties = props(
			"block", string("Block id or tag to mine, e.g. minecraft:oak_log or #minecraft:logs"),
			"count", integer("How many blocks to mine, default 1, max 64"),
			"radius", integer("Search radius, default 24, max 48"));
		return ToolRegistry.tool("mine_nearest",
			"Finds the nearest blocks of a type, walks to each, mines it and collects the drops. "
				+ "Preferred over repeated mine_block calls: one call can mine many blocks.",
			schema(properties, "block"),
			(bot, args) -> {
				String spec = args.get("block").getAsString().trim();
				Predicate<BlockState> filter = filterFor(spec);
				if (filter == null) {
					return ToolCallResult.error("unknown block or tag: " + spec);
				}
				int count = Math.max(1, Math.min(64, optInt(args, "count", 1)));
				int radius = Math.max(4, Math.min(48, optInt(args, "radius", 24)));
				return ToolCallResult.action(new MineNearestTask(spec, filter, count, radius));
			});
	}

	private static AgentTool placeTool() {
		JsonObject properties = props(
			"x", integer("Block x"),
			"y", integer("Block y"),
			"z", integer("Block z"),
			"item", string("Item id to place, e.g. minecraft:oak_planks"));
		return ToolRegistry.tool("place_block",
			"Places a block item at the position, using an adjacent solid block as support. "
				+ "The bot walks into reach first and reports what was actually placed.",
			schema(properties, "x", "y", "z", "item"),
			(bot, args) -> {
				Item item = resolveItem(args.get("item").getAsString().trim());
				if (item == null) {
					return ToolCallResult.error("unknown item: " + args.get("item").getAsString());
				}
				return AIBrainConfig.body().place(bot,
					new BlockPos(reqInt(args, "x"), reqInt(args, "y"), reqInt(args, "z")), item);
			});
	}

	private static AgentTool chatTool() {
		JsonObject properties = props("message", string("Text to say in public chat"));
		return ToolRegistry.tool("chat",
			"Sends a chat message as the bot. Use it sparingly for progress or questions.",
			schema(properties, "message"),
			(bot, args) -> {
				String message = args.get("message").getAsString();
				bot.level().getServer().getPlayerList().broadcastSystemMessage(
					Component.literal("<" + bot.getGameProfile().name() + "> " + message), false);
				JsonObject json = new JsonObject();
				json.addProperty("ok", true);
				json.addProperty("said", message);
				return ToolCallResult.immediate(json.toString());
			});
	}

	private static AgentTool finishTool() {
		JsonObject properties = props(
			"summary", string("Short factual summary of what was achieved and any blocker"));
		properties.add("success", bool("true only when every requested outcome was verified with a tool"));
		return ToolRegistry.tool("finish",
			"Ends the task. Call exactly once when the goal is reached or you are truly blocked. "
				+ "success=false whenever a requested stage is incomplete; never claim unverified work.",
			schema(properties, "summary", "success"),
			(bot, args) -> {
				String summary = args.get("summary").getAsString();
				boolean success = args.has("success") && args.get("success").getAsBoolean();
				AgentController.complete(summary, success);
				JsonObject json = new JsonObject();
				json.addProperty("ok", true);
				json.addProperty("finished", true);
				json.addProperty("success", success);
				return ToolCallResult.immediate(json.toString());
			});
	}

	private static AgentTool craftTool() {
		JsonObject properties = props(
			"item", string("Item id to craft, e.g. minecraft:oak_planks"),
			"count", integer("How many result items you want, default 1, max 64 — "
				+ "recipe output counts, e.g. 4 planks from one log"));
		return ToolRegistry.tool("craft",
			"Crafts an item from the real recipe list using items in the inventory. Checks the shape against "
				+ "the recipe, consumes exactly the ingredients and reports how many result items were made. "
				+ "count is the number of result items, not the number of craft operations.",
			schema(properties, "item"),
			(bot, args) -> {
				Item item = resolveItem(args.get("item").getAsString().trim());
				if (item == null) {
					return ToolCallResult.error("unknown item: " + args.get("item").getAsString());
				}
				int count = Math.max(1, Math.min(64, optInt(args, "count", 1)));
				return ToolCallResult.immediate(gg.kai.aibrain.bot.CraftingHelper.craftItems(bot, item, count).toString());
			});
	}

	private static AgentTool containerTool() {
		JsonObject properties = props(
			"x", integer("Container block x"),
			"y", integer("Container block y"),
			"z", integer("Container block z"),
			"action", string("deposit or withdraw"));
		properties.add("item", string("Optional item id filter, e.g. minecraft:cobblestone"));
		properties.add("count", integer("Maximum items to move, default 64"));
		return ToolRegistry.tool("container",
			"Moves items between the bot and a chest/barrel at the given position. action=deposit puts items "
				+ "in, action=withdraw takes them out. Optional item filter and count.",
			schema(properties, "x", "y", "z", "action"),
			(bot, args) -> {
				BlockPos pos = new BlockPos(reqInt(args, "x"), reqInt(args, "y"), reqInt(args, "z"));
				String action = args.get("action").getAsString().trim().toLowerCase();
				Item filter = args.has("item") && !args.get("item").getAsString().isBlank()
					? resolveItem(args.get("item").getAsString().trim()) : null;
				int limit = Math.max(1, Math.min(2304, optInt(args, "count", 64)));
				var blockEntity = bot.level().getBlockEntity(pos);
				if (!(blockEntity instanceof net.minecraft.world.Container container)) {
					return ToolCallResult.error("no container block at " + pos.toShortString());
				}
				int moved = action.equals("deposit")
					? deposit(bot, container, filter, limit)
					: withdraw(bot, container, filter, limit);
				JsonObject json = new JsonObject();
				json.addProperty("ok", moved > 0);
				json.addProperty("moved", moved);
				json.addProperty("action", action);
				json.addProperty("pos", pos.toShortString());
				if (moved == 0) {
					json.addProperty("error", "nothing matched or no space");
				}
				return ToolCallResult.immediate(json.toString());
			});
	}

	private static AgentTool attackTool() {
		JsonObject properties = props(
			"target", string("Entity id like minecraft:zombie, or 'hostile' for any monster"),
			"count", integer("How many to defeat, default 1"));
		return ToolRegistry.tool("attack",
			"Fights the nearest matching entity: walks into reach and hits on the vanilla attack cooldown "
				+ "until the requested number is defeated.",
			schema(properties),
			(bot, args) -> {
				String target = args.has("target") ? args.get("target").getAsString().trim() : "hostile";
				boolean hostiles = target.isBlank() || "hostile".equalsIgnoreCase(target) || "any".equalsIgnoreCase(target);
				int count = Math.max(1, Math.min(32, optInt(args, "count", 1)));
				return ToolCallResult.action(new gg.kai.aibrain.bot.tasks.AttackTask(hostiles ? "" : target, hostiles, count));
			});
	}

	private static AgentTool useBlockTool() {
		JsonObject properties = props(
			"x", integer("Block x"),
			"y", integer("Block y"),
			"z", integer("Block z"));
		return ToolRegistry.tool("use_block",
			"Right-clicks a block as a player would: opens doors, presses buttons, flips levers, uses "
				+ "crafting tables, beds and mod machines that respond to interaction.",
			schema(properties, "x", "y", "z"),
			(bot, args) -> {
				BlockPos pos = new BlockPos(reqInt(args, "x"), reqInt(args, "y"), reqInt(args, "z"));
				if (!bot.isWithinBlockInteractionRange(pos, 1.0)) {
					// "use move_to first" left the model guessing (measured 2026-12-07
					// 18:42: a furnace one block diagonally away was never opened and
					// the agent built a second one instead). Name the cell to stand on.
					JsonObject json = new JsonObject();
					json.addProperty("ok", false);
					json.addProperty("error", "block out of reach");
					BlockPos stand = gg.kai.aibrain.bot.tasks.MineBlockTask.findStandSpot(bot.level(), pos);
					if (stand != null) {
						json.addProperty("stand_at", stand.toShortString());
						json.addProperty("hint", "move_to " + stand.getX() + " " + stand.getY() + " " + stand.getZ()
							+ ", then call use_block on " + pos.toShortString() + " again");
					} else {
						json.addProperty("hint", "no standable cell next to " + pos.toShortString()
							+ " — walk closer and call use_block again");
					}
					return ToolCallResult.immediate(json.toString());
				}
				net.minecraft.core.Direction face = BotActions.facing(bot, pos);
				BlockState before = bot.level().getBlockState(pos);
				net.minecraft.world.phys.BlockHitResult hit = new net.minecraft.world.phys.BlockHitResult(
					net.minecraft.world.phys.Vec3.atCenterOf(pos), face, pos, false);
				BotActions.lookAt(bot, net.minecraft.world.phys.Vec3.atCenterOf(pos));
				var result = bot.gameMode.useItemOn(bot, bot.level(), bot.getMainHandItem(),
					net.minecraft.world.InteractionHand.MAIN_HAND, hit);
				BlockState after = bot.level().getBlockState(pos);
				JsonObject json = new JsonObject();
				json.addProperty("ok", result.consumesAction());
				json.addProperty("result", result.toString());
				json.addProperty("block", BuiltInRegistries.BLOCK
					.getKey(bot.level().getBlockState(pos).getBlock()).toString());
				json.addProperty("face", face.getName());
				json.addProperty("changed", !before.equals(after));
				if (!result.consumesAction() && !before.equals(after)) {
					json.addProperty("block_before", BuiltInRegistries.BLOCK.getKey(before.getBlock()).toString());
				}
				// "Pass[]" says nothing about why: the hoe transform refuses a covered
				// block (measured 2026-12-07 14:02: the agent clicked grass blocks with
				// plants above, scan_blocks showed no farmland and it gave up).
				if (!result.consumesAction()) {
					BlockState above = bot.level().getBlockState(pos.above());
					String aboveId = BuiltInRegistries.BLOCK.getKey(above.getBlock()).toString();
					boolean hoe = bot.getMainHandItem().is(net.minecraft.world.item.Items.WOODEN_HOE)
						|| bot.getMainHandItem().is(net.minecraft.world.item.Items.STONE_HOE);
					if (!above.isAir()) {
						json.addProperty("above", aboveId);
					}
					if (hoe && !above.isAir()) {
						json.addProperty("hint", "nothing happened: the cell above " + pos.toShortString()
							+ " is " + aboveId + " — tilling needs air directly above the soil");
					} else if (hoe && above.isAir()) {
						json.addProperty("hint", "nothing happened: the right-click on " + pos.toShortString()
							+ " had no effect although the cell above is air — the soil may be the wrong block"
							+ " for a hoe (farmland needs dirt or grass_block)");
					} else {
						// Measured 2026-12-07 19:52: use_block on grass_block answered
						// {"ok":false,"result":"Fail[]"} with no clue that the block simply
						// has no use — the model retried the same cell instead of checking
						// its coordinates. Name the block that was actually clicked.
						json.addProperty("hint", "nothing happened: " + BuiltInRegistries.BLOCK.getKey(before.getBlock())
							+ " at " + pos.toShortString() + " did not react to a right-click ("
							+ result + "). This block type has no interaction — do not retry it; verify the "
							+ "coordinates with status or scan_blocks");
					}
				}
				return ToolCallResult.immediate(json.toString());
			});
	}

	private static AgentTool eatTool() {
		return ToolRegistry.tool("eat",
			"Eats food from the inventory until hunger is restored or no food is left.",
			schema(props(), new String[0]),
			(bot, args) -> {
				int eaten = 0;
				for (int pass = 0; pass < 8 && bot.getFoodData().getFoodLevel() < 20; pass++) {
					int slot = -1;
					for (int i = 0; i < bot.getInventory().getContainerSize(); i++) {
						ItemStack stack = bot.getInventory().getItem(i);
						if (!stack.isEmpty() && stack.has(net.minecraft.core.component.DataComponents.FOOD)) {
							slot = i;
							break;
						}
					}
					if (slot < 0) {
						break;
					}
					bot.getInventory().setSelectedSlot(slot < 9 ? slot : bot.getInventory().getSelectedSlot());
					ItemStack stack = bot.getInventory().getItem(slot);
					stack.finishUsingItem(bot.level(), bot);
					if (stack.isEmpty()) {
						bot.getInventory().setItem(slot, ItemStack.EMPTY);
					}
					eaten++;
				}
				JsonObject json = new JsonObject();
				json.addProperty("ok", eaten > 0);
				json.addProperty("eaten", eaten);
				json.addProperty("food", bot.getFoodData().getFoodLevel());
				if (eaten == 0) {
					json.addProperty("error", bot.getFoodData().getFoodLevel() >= 20 ? "not hungry" : "no food in inventory");
				}
				return ToolCallResult.immediate(json.toString());
			});
	}

	private static AgentTool equipTool() {
		JsonObject properties = props("item", string("Item id to hold, e.g. minecraft:iron_sword"));
		return ToolRegistry.tool("equip",
			"Puts an item from the inventory into the main hand (swapping from the backpack if needed).",
			schema(properties, "item"),
			(bot, args) -> {
				Item item = resolveItem(args.get("item").getAsString().trim());
				if (item == null) {
					return ToolCallResult.error("unknown item: " + args.get("item").getAsString());
				}
				boolean ok = InventoryTools.select(bot, item);
				JsonObject json = new JsonObject();
				json.addProperty("ok", ok);
				json.addProperty("held", InventoryTools.heldItem(bot));
				if (!ok) {
					json.addProperty("error", "item not in inventory");
				}
				return ToolCallResult.immediate(json.toString());
			});
	}

	private static AgentTool dropTool() {
		JsonObject properties = props(
			"item", string("Item id to drop"),
			"count", integer("How many, default 1"));
		return ToolRegistry.tool("drop",
			"Drops items out of the inventory, thrown in front of the bot. Use it to free main-inventory "
				+ "slots when collect_items reports the backpack is full.",
			schema(properties, "item"),
			(bot, args) -> {
				Item item = resolveItem(args.get("item").getAsString().trim());
				if (item == null) {
					return ToolCallResult.error("unknown item: " + args.get("item").getAsString());
				}
				int count = Math.max(1, Math.min(256, optInt(args, "count", 1)));
				int dropped = 0;
				for (int slot = 0; slot < bot.getInventory().getContainerSize() && dropped < count; slot++) {
					ItemStack stack = bot.getInventory().getItem(slot);
					if (stack.isEmpty() || !stack.is(item)) {
						continue;
					}
					int take = Math.min(stack.getCount(), count - dropped);
					ItemStack part = stack.copy();
					part.setCount(take);
					// Thrown forward with a 5 s pickup lock: spawning the stack
					// at the bot's feet let vanilla pick it straight back up
					// as soon as the slot it had just freed was empty, so a
					// "drop 192 saplings" call left the backpack at 36/36
					// (measured 2026-12-06 18:45).
					Vec3 look = bot.getLookAngle();
					double x = bot.getX() + look.x * 0.9;
					double z = bot.getZ() + look.z * 0.9;
					ItemEntity entity = new ItemEntity(bot.level(), x, bot.getEyeY() - 0.4, z, part);
					entity.setDeltaMovement(look.x * 0.35, 0.12, look.z * 0.35);
					entity.setPickUpDelay(100);
					bot.level().addFreshEntity(entity);
					stack.shrink(take);
					if (stack.isEmpty()) {
						bot.getInventory().setItem(slot, ItemStack.EMPTY);
					}
					dropped += take;
				}
				JsonObject json = new JsonObject();
				json.addProperty("ok", dropped > 0);
				json.addProperty("dropped", dropped);
				if (dropped == 0) {
					json.addProperty("error", "item not in inventory");
				}
				return ToolCallResult.immediate(json.toString());
			});
	}

	private static int deposit(AIBrainPlayer bot, net.minecraft.world.Container container, Item filter, int limit) {
		int moved = 0;
		for (int slot = 0; slot < bot.getInventory().getContainerSize() && moved < limit; slot++) {
			ItemStack stack = bot.getInventory().getItem(slot);
			if (stack.isEmpty() || (filter != null && !stack.is(filter))) {
				continue;
			}
			int take = Math.min(stack.getCount(), limit - moved);
			ItemStack part = stack.copy();
			part.setCount(take);
			int inserted = insert(container, part);
			if (inserted > 0) {
				stack.shrink(inserted);
				if (stack.isEmpty()) {
					bot.getInventory().setItem(slot, ItemStack.EMPTY);
				}
				moved += inserted;
			}
		}
		container.setChanged();
		return moved;
	}

	private static int insert(net.minecraft.world.Container container, ItemStack stack) {
		int inserted = 0;
		for (int pass = 0; pass < 2 && !stack.isEmpty(); pass++) {
			for (int slot = 0; slot < container.getContainerSize() && !stack.isEmpty(); slot++) {
				// canPlaceItem keeps a furnace's fuel out of the input slot and
				// anything out of the result slot; chests answer true for all.
				if (!container.canPlaceItem(slot, stack)) {
					continue;
				}
				ItemStack existing = container.getItem(slot);
				if (pass == 0 && !existing.isEmpty() && ItemStack.isSameItemSameComponents(existing, stack)) {
					int space = existing.getMaxStackSize() - existing.getCount();
					int move = Math.min(space, stack.getCount());
					if (move > 0) {
						existing.grow(move);
						stack.shrink(move);
						container.setItem(slot, existing);
						inserted += move;
					}
				} else if (pass == 1 && existing.isEmpty()) {
					ItemStack copy = stack.copy();
					container.setItem(slot, copy);
					inserted += copy.getCount();
					stack.setCount(0);
				}
			}
		}
		return inserted;
	}

	private static int withdraw(AIBrainPlayer bot, net.minecraft.world.Container container, Item filter, int limit) {
		int moved = 0;
		for (int slot = 0; slot < container.getContainerSize() && moved < limit; slot++) {
			ItemStack stack = container.getItem(slot);
			if (stack.isEmpty() || (filter != null && !stack.is(filter))) {
				continue;
			}
			int take = Math.min(stack.getCount(), limit - moved);
			ItemStack part = stack.copy();
			part.setCount(take);
			if (bot.getInventory().add(part)) {
				container.removeItem(slot, take);
				moved += take;
			}
		}
		container.setChanged();
		return moved;
	}

	private static AgentTool buildBoxTool() {
		JsonObject properties = props(
			"x1", integer("First corner x"),
			"y1", integer("First corner y"),
			"z1", integer("First corner z"));
		properties.add("x2", integer("Second corner x"));
		properties.add("y2", integer("Second corner y"));
		properties.add("z2", integer("Second corner z"));
		properties.add("block", string("Block item id to build with, e.g. minecraft:oak_planks"));
		properties.add("hollow", bool("true builds only the outer shell, false fills the whole box"));
		properties.add("door", string("Optional doorway side: n, s, e or w. Leaves a two-block-high gap in the "
			+ "middle of that wall and walks you inside when the shell is done."));
		return ToolRegistry.tool("build_box",
			"Builds a solid or hollow box between two corners, bottom layer first, nearest block first, "
				+ "verifying every placement. Use it for floors, walls, roofs and simple houses instead of "
				+ "placing blocks one by one. It refuses before placing anything when the site is covered, "
				+ "when you stand inside the box, or when you carry fewer blocks than the shell needs "
				+ "(a 3×3×3 hollow shell needs 26). Gather the material first, then call it once.",
			schema(properties, "x1", "y1", "z1", "x2", "y2", "z2", "block"),
			(bot, args) -> {
				Item item = resolveItem(args.get("block").getAsString().trim());
				if (item == null) {
					return ToolCallResult.error("unknown block item: " + args.get("block").getAsString());
				}
				if (InventoryTools.count(bot, item) <= 0) {
					return ToolCallResult.error("no " + args.get("block").getAsString() + " in inventory; craft or gather it first");
				}
				BlockPos cornerA = new BlockPos(reqInt(args, "x1"), reqInt(args, "y1"), reqInt(args, "z1"));
				BlockPos cornerB = new BlockPos(reqInt(args, "x2"), reqInt(args, "y2"), reqInt(args, "z2"));
				boolean hollow = args.has("hollow") && args.get("hollow").getAsBoolean();
				String door = args.has("door") ? args.get("door").getAsString().trim().toLowerCase(java.util.Locale.ROOT) : "";
				if (!door.isEmpty() && !java.util.Set.of("n", "s", "e", "w").contains(door)) {
					return ToolCallResult.error("door must be one of n, s, e, w (or omitted)");
				}
				String problem = gg.kai.aibrain.bot.tasks.BuildBoxTask.preflight(bot, cornerA, cornerB, item, hollow, door);
				if (problem != null) {
					gg.kai.aibrain.AIBrainMod.LOGGER.info("build_box refused: {}", problem);
					return ToolCallResult.error("build_box refused before placing anything: " + problem);
				}
				return ToolCallResult.action(new gg.kai.aibrain.bot.tasks.BuildBoxTask(cornerA, cornerB, item, hollow, door));
			});
	}

	private static AgentTool ensureItemTool() {
		JsonObject properties = props(
			"item", string("Item id to obtain, e.g. minecraft:bone"),
			"count", integer("How many, default 1"));
		return ToolRegistry.tool("ensure_item",
			"Obtains N items using a deterministic source plan: inventory, then the block that drops it, "
				+ "then the mob that drops it. Use it when you need a material but do not want to guess "
				+ "where it comes from.",
			schema(properties, "item"),
			(bot, args) -> {
				Item item = resolveItem(args.get("item").getAsString().trim());
				if (item == null) {
					return ToolCallResult.error("unknown item: " + args.get("item").getAsString());
				}
				int count = Math.max(1, Math.min(64, optInt(args, "count", 1)));
				return ToolCallResult.action(new gg.kai.aibrain.bot.tasks.EnsureItemTask(item, count));
			});
	}

	private static AgentTool interactEntityTool() {
		JsonObject properties = props(
			"entity", string("Entity id, e.g. minecraft:wolf"),
			"item", string("Optional item to hold while interacting, e.g. minecraft:bone"));
		return ToolRegistry.tool("interact_entity",
			"Right-clicks the nearest entity of a type, e.g. feeding a bone to a wolf to tame it, "
				+ "shearing a sheep or breeding animals. The bot must already be within 3 blocks.",
			schema(properties, "entity"),
			(bot, args) -> {
				String typeId = args.get("entity").getAsString().trim();
				List<net.minecraft.world.entity.Entity> found = bot.level().getEntities(bot,
					bot.getBoundingBox().inflate(8.0),
					entity -> BuiltInRegistries.ENTITY_TYPE.getKey(entity.getType()).toString().equals(typeId));
				if (found.isEmpty()) {
					return ToolCallResult.error("no " + typeId + " within 8 blocks");
				}
				net.minecraft.world.entity.Entity nearest = found.getFirst();
				for (net.minecraft.world.entity.Entity entity : found) {
					if (entity.distanceTo(bot) < nearest.distanceTo(bot)) {
						nearest = entity;
					}
				}
				if (nearest.distanceTo(bot) > 3.5) {
					return ToolCallResult.error("nearest " + typeId + " is " + round(nearest.distanceTo(bot))
						+ " blocks away; move_to its position first");
				}
				if (args.has("item") && !args.get("item").getAsString().isBlank()) {
					Item item = resolveItem(args.get("item").getAsString().trim());
					if (item == null || !InventoryTools.select(bot, item)) {
						return ToolCallResult.error("item not available: " + args.get("item").getAsString());
					}
				}
				BotActions.lookAt(bot, nearest.position().add(0.0, nearest.getBbHeight() * 0.5, 0.0));
				var result = bot.interactOn(nearest, net.minecraft.world.InteractionHand.MAIN_HAND,
					nearest.position().add(0.0, nearest.getBbHeight() * 0.5, 0.0));
				JsonObject json = new JsonObject();
				json.addProperty("ok", result.consumesAction());
				json.addProperty("result", result.toString());
				json.addProperty("entity", typeId);
				json.addProperty("distance", round(nearest.distanceTo(bot)));
				if (nearest instanceof net.minecraft.world.entity.TamableAnimal tamable) {
					json.addProperty("tamed", tamable.isTame());
					json.addProperty("owner", tamable.getOwner() == null ? "" : tamable.getOwner().getName().getString());
				}
				return ToolCallResult.immediate(json.toString());
			});
	}

	private static AgentTool collectItemsTool() {
		JsonObject properties = props("radius", integer("Search radius in blocks, default 8"));
		return ToolRegistry.tool("collect_items",
			"Walks to dropped items within the radius and picks them up, e.g. bones after a fight or "
				+ "drops from a broken block.",
			schema(properties),
			(bot, args) -> ToolCallResult.action(new gg.kai.aibrain.bot.tasks.CollectItemsTask(
				args.has("radius") ? args.get("radius").getAsDouble() : 8.0)));
	}

	private static AgentTool findEntitiesTool() {
		JsonObject properties = props("type", string("Optional entity id, e.g. minecraft:wolf"));
		properties.add("radius", integer("Search radius in blocks, default 32, max 128"));
		return ToolRegistry.tool("find_entities",
			"Lists entities around the bot with exact positions and distance. Use this instead of walking "
				+ "around when you need to locate a mob. When a typed search finds nothing inside the radius, "
				+ "the answer names the nearest mob of that type beyond it (distance, compass direction, "
				+ "position) instead of only count 0.",
			schema(properties),
			(bot, args) -> {
				String typeId = args.has("type") ? args.get("type").getAsString().trim() : "";
				int radius = Math.max(4, Math.min(128, optInt(args, "radius", 32)));
				JsonArray entities = new JsonArray();
				for (net.minecraft.world.entity.Entity entity : bot.level().getEntities(bot,
					bot.getBoundingBox().inflate(radius),
					candidate -> typeId.isEmpty()
						|| BuiltInRegistries.ENTITY_TYPE.getKey(candidate.getType()).toString().equals(typeId))) {
					if (entity == bot) {
						continue;
					}
					JsonObject entry = new JsonObject();
					entry.addProperty("type", BuiltInRegistries.ENTITY_TYPE.getKey(entity.getType()).toString());
					entry.add("pos", numbers(entity.getX(), entity.getY(), entity.getZ()));
					entry.addProperty("distance", round(entity.distanceTo(bot)));
					entry.addProperty("alive", entity.isAlive());
					if (entity instanceof net.minecraft.world.entity.TamableAnimal tamable) {
						entry.addProperty("tamed", tamable.isTame());
					}
					entities.add(entry);
				}
				JsonObject json = new JsonObject();
				json.addProperty("ok", true);
				json.addProperty("radius", radius);
				json.addProperty("count", entities.size());
				json.add("entities", entities);
				// "Nothing within 64 blocks" is not "no mob exists". Measured 2026-12-06 23:40:
				// 14 find_entities(spider, radius 64) answered count 0 while spiders stood 87 and
				// 96 blocks away; the empty-search guard below then refused every move_to > 24
				// blocks, so the agent could never close that gap. A typed search that finds
				// nothing in range now reports the nearest target further out, which also keeps
				// the guard honest: it only fires when really nothing of that type is known.
				nearestBeyondMatch = null;
				if (entities.isEmpty() && !typeId.isEmpty()) {
					net.minecraft.world.entity.Entity nearest = null;
					for (net.minecraft.world.entity.Entity entity : bot.level().getEntities(bot,
						bot.getBoundingBox().inflate(FAR_SEARCH_RADIUS),
						candidate -> BuiltInRegistries.ENTITY_TYPE.getKey(candidate.getType()).toString()
							.equals(typeId))) {
						if (entity == bot) {
							continue;
						}
						if (nearest == null || entity.distanceTo(bot) < nearest.distanceTo(bot)) {
							nearest = entity;
						}
					}
					if (nearest != null) {
						double dx = nearest.getX() - bot.getX();
						double dz = nearest.getZ() - bot.getZ();
						JsonObject far = new JsonObject();
						far.addProperty("type", typeId);
						far.add("pos", numbers(nearest.getX(), nearest.getY(), nearest.getZ()));
						far.addProperty("block_pos", nearest.blockPosition().toShortString());
						far.addProperty("distance", round(nearest.distanceTo(bot)));
						far.addProperty("direction", compass(dx, dz));
						json.add("nearest_beyond_radius", far);
						json.addProperty("hint", "no " + typeId + " within " + radius + " blocks; nearest one is "
							+ round(nearest.distanceTo(bot)) + " blocks " + compass(dx, dz) + " at "
							+ nearest.blockPosition().toShortString() + " — walk there with move_to calls of at most "
							+ "128 blocks instead of searching in place again");
						nearestBeyondMatch = far;
					}
				}
				entitySearchEmpty = entities.isEmpty() && nearestBeyondMatch == null;
				return ToolCallResult.immediate(json.toString());
			});
	}

	/** Search reach used to point the agent at a typed mob beyond the requested radius. */
	private static final double FAR_SEARCH_RADIUS = 192.0;

	/** Last far target reported by find_entities; lets move_to lead the bot there. */
	private static JsonObject nearestBeyondMatch;

	/** Eight-way compass name for a horizontal offset (Minecraft: +x east, +z south). */
	public static String compass(double dx, double dz) {
		String[] names = {"east", "southeast", "south", "southwest", "west", "northwest", "north", "northeast"};
		double angle = Math.toDegrees(Math.atan2(dz, dx));
		int index = (int) Math.round(((angle + 360.0) % 360.0) / 45.0) % 8;
		return names[index];
	}

	private static AgentTool enterPortalTool() {
		JsonObject properties = props("radius", integer("Search radius for a nether portal, default 8"));
		return ToolRegistry.tool("enter_portal",
			"Walks into a nether portal and waits until the dimension changes. Returns the new dimension "
				+ "and position, or fails when no portal is in range.",
			schema(properties),
			(bot, args) -> ToolCallResult.action(new gg.kai.aibrain.bot.tasks.EnterPortalTask(
				args.has("radius") ? args.get("radius").getAsDouble() : 8.0)));
	}

	/**
	 * The only way to fish for a server-side player: vanilla fishing is a
	 * client loop (cast, watch the bobber, reel), and {@code use_block} cannot
	 * cast a rod. Measured 2026-12-07 10:01: the agent crafted the rod, stood on
	 * a clay shore and reported "use_block returns Pass[] on water and never
	 * spawns a minecraft:fishing_bobber entity".
	 */
	private static AgentTool fishTool() {
		return ToolRegistry.tool("fish",
			"Casts the held fishing rod at the water in front of the bot, waits for a real bite and reels "
				+ "the catch in. Craft and equip minecraft:fishing_rod first and stand within a few blocks of "
				+ "open water, facing it.",
			schema(props(), new String[0]),
			(bot, args) -> ToolCallResult.action(new gg.kai.aibrain.bot.tasks.FishingTask()));
	}

	private static AgentTool shootTool() {
		JsonObject properties = props(
			"type", string("Entity type id, e.g. minecraft:blaze"),
			"arrows", integer("Maximum arrows to fire, default 6"),
			"range", integer("Search range in blocks, default 24"));
		return ToolRegistry.tool("shoot",
			"Ranged attack with a bow. Use it for flying targets such as blazes, phantoms or ghasts. "
				+ "It aims and charges automatically and needs a bow plus arrows in the inventory.",
			schema(properties, "type"),
			(bot, args) -> ToolCallResult.action(new gg.kai.aibrain.bot.tasks.ShootTask(
				args.get("type").getAsString(),
				args.has("arrows") ? args.get("arrows").getAsInt() : 6,
				args.has("range") ? args.get("range").getAsDouble() : 24.0)));
	}

	// --- helpers ------------------------------------------------------------

	public static Predicate<BlockState> filterFor(String spec) {
		if (spec.startsWith("#")) {
			Identifier id = Identifier.tryParse(spec.substring(1));
			if (id == null) {
				return null;
			}
			TagKey<Block> tag = TagKey.create(Registries.BLOCK, id);
			return state -> state.is(tag);
		}
		Block block = resolveBlock(spec);
		return block == null ? null : state -> state.is(block);
	}

	public static Block resolveBlock(String spec) {
		Identifier id = Identifier.tryParse(spec.contains(":") ? spec : "minecraft:" + spec);
		if (id == null) {
			return null;
		}
		Block block = BuiltInRegistries.BLOCK.getValue(id);
		if (block == null || block == net.minecraft.world.level.block.Blocks.AIR) {
			return null;
		}
		return block;
	}

	public static Item resolveItem(String spec) {
		Identifier id = Identifier.tryParse(spec.contains(":") ? spec : "minecraft:" + spec);
		if (id == null) {
			return null;
		}
		Item item = BuiltInRegistries.ITEM.getValue(id);
		if (item == null || item == net.minecraft.world.item.Items.AIR) {
			return null;
		}
		return item;
	}

	public static JsonArray numbers(double... values) {
		JsonArray array = new JsonArray();
		for (double value : values) {
			array.add(round(value));
		}
		return array;
	}

	public static double round(double value) {
		return Math.round(value * 10.0) / 10.0;
	}

	static int optInt(JsonObject args, String name, int fallback) {
		return args.has(name) && !args.get(name).isJsonNull() ? args.get(name).getAsInt() : fallback;
	}

	static int reqInt(JsonObject args, String name) {
		return args.get(name).getAsInt();
	}

	/** True when the bot carries a usable tool and no hostile mob is adjacent. */
	public static boolean isSafe(AIBrainPlayer bot) {
		for (Entity entity : bot.level().getEntities(bot, bot.getBoundingBox().inflate(4.0))) {
			if (entity instanceof LivingEntity living && living instanceof net.minecraft.world.entity.monster.Enemy
				&& living.isAlive()) {
				return false;
			}
		}
		return true;
	}

	static ItemStack held(AIBrainPlayer bot) {
		return bot.getMainHandItem();
	}

	static void look(AIBrainPlayer bot, BlockPos pos) {
		BotActions.lookAt(bot, net.minecraft.world.phys.Vec3.atCenterOf(pos));
	}
}
