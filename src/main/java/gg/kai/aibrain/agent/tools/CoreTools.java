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
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;

import java.util.List;
import java.util.function.Predicate;

import gg.kai.aibrain.agent.AgentController;
import gg.kai.aibrain.agent.AgentTool;
import gg.kai.aibrain.agent.ToolCallResult;
import gg.kai.aibrain.agent.ToolRegistry;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.InventoryTools;
import gg.kai.aibrain.bot.tasks.MineBlockTask;
import gg.kai.aibrain.bot.tasks.MineNearestTask;
import gg.kai.aibrain.bot.tasks.MoveToTask;
import gg.kai.aibrain.bot.tasks.PlaceBlockTask;
import gg.kai.aibrain.util.BlockScan;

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

	public static void register(ToolRegistry registry) {
		registry.register(stateTool());
		registry.register(scanTool());
		registry.register(inventoryTool());
		registry.register(moveTool());
		registry.register(mineTool());
		registry.register(mineNearestTool());
		registry.register(placeTool());
		registry.register(chatTool());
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
				JsonObject json = snapshot(bot);
				json.addProperty("ok", true);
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
				int radius = Math.max(1, Math.min(24, optInt(args, "radius", 8)));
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
					entry.addProperty("block", BuiltInRegistries.BLOCK.getKey(bot.level().getBlockState(pos).getBlock()).toString());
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

	private static AgentTool moveTool() {
		JsonObject properties = props(
			"x", integer("Target block x"),
			"y", integer("Target block y (feet level)"),
			"z", integer("Target block z"));
		return ToolRegistry.tool("move_to",
			"Walks a computed path to a block position (max 128 blocks per call). Returns arrived=false "
				+ "with a reason when the goal is unreachable, so chain shorter moves if needed.",
			schema(properties, "x", "y", "z"),
			(bot, args) -> ToolCallResult.action(new MoveToTask(new BlockPos(
				reqInt(args, "x"), reqInt(args, "y"), reqInt(args, "z")))));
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
				if (bot.level().getBlockState(target).isAir()) {
					return ToolCallResult.error("there is no block at " + target.toShortString());
				}
				return ToolCallResult.action(new MineBlockTask(target));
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
				if (InventoryTools.count(bot, item) <= 0) {
					return ToolCallResult.error("no " + args.get("item").getAsString() + " in inventory");
				}
				return ToolCallResult.action(new PlaceBlockTask(
					new BlockPos(reqInt(args, "x"), reqInt(args, "y"), reqInt(args, "z")), item));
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
		return ToolRegistry.tool("finish",
			"Ends the task. Call exactly once when the goal is reached or you are truly blocked. "
				+ "Only state facts you verified with tools.",
			schema(properties, "summary"),
			(bot, args) -> {
				String summary = args.get("summary").getAsString();
				AgentController.complete(summary);
				JsonObject json = new JsonObject();
				json.addProperty("ok", true);
				json.addProperty("finished", true);
				return ToolCallResult.immediate(json.toString());
			});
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
