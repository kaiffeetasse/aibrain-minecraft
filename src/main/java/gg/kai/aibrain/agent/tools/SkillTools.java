package gg.kai.aibrain.agent.tools;

import com.google.gson.JsonObject;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.Item;
import net.minecraft.world.level.block.state.BlockState;

import java.util.function.Predicate;

import gg.kai.aibrain.agent.AgentTool;
import gg.kai.aibrain.agent.ToolCallResult;
import gg.kai.aibrain.agent.ToolRegistry;
import gg.kai.aibrain.bot.tasks.FollowTask;
import gg.kai.aibrain.bot.tasks.GatherWoodTask;
import gg.kai.aibrain.bot.tasks.MineResourceTask;
import gg.kai.aibrain.bot.tasks.ObtainItemTask;
import gg.kai.aibrain.skill.DropTable;

import static gg.kai.aibrain.agent.ToolRegistry.integer;
import static gg.kai.aibrain.agent.ToolRegistry.number;
import static gg.kai.aibrain.agent.ToolRegistry.props;
import static gg.kai.aibrain.agent.ToolRegistry.schema;
import static gg.kai.aibrain.agent.ToolRegistry.string;

/**
 * The macro skills of TOK-2 as LLM tools: one call, no per-step thinking.
 * Short descriptions keep the prompt small (TOK-7).
 */
public final class SkillTools {
	private SkillTools() {
	}

	public static void register(ToolRegistry registry) {
		registry.register(gatherWood());
		registry.register(mineResource());
		registry.register(obtainItem());
		registry.register(followPlayer());
	}

	private static AgentTool gatherWood() {
		JsonObject properties = props(
			"count", integer("How many more logs to get, 1-256"),
			"radius", integer("Search radius in blocks, default 32"),
			"log_type", string("Optional exact log id, e.g. minecraft:birch_log"));
		return ToolRegistry.tool("gather_wood",
			"Find trees, fell them completely and collect the logs until you hold count more logs. "
				+ "Deterministic; it walks, mines and picks up drops itself.",
			schema(properties, "count"),
			(bot, args) -> ToolCallResult.action(new GatherWoodTask(
				optInt(args, "count", 1), optInt(args, "radius", 32), optString(args, "log_type"))));
	}

	private static AgentTool mineResource() {
		JsonObject properties = props(
			"block", string("Block id or tag, e.g. minecraft:stone"),
			"count", integer("How many drops to mine, 1-256"),
			"radius", integer("Search radius in blocks, default 32"));
		return ToolRegistry.tool("mine_resource",
			"Mine count drops of a surface block or tag (stone, sand, gravel, dirt, visible ores). "
				+ "Fails with stopped=no_tool and needs=<tool> when the tool is missing.",
			schema(properties, "block", "count"),
			(bot, args) -> {
				String spec = args.get("block").getAsString().trim();
				Predicate<BlockState> filter = CoreTools.filterFor(spec);
				if (filter == null) {
					return ToolCallResult.error("unknown block or tag: " + spec);
				}
				String drop = DropTable.dropFor(spec.startsWith("#") ? "minecraft:stone" : spec);
				return ToolCallResult.action(new MineResourceTask(spec, filter, drop,
					optInt(args, "count", 1), optInt(args, "radius", 32)));
			});
	}

	private static AgentTool obtainItem() {
		JsonObject properties = props(
			"item", string("Item id, e.g. minecraft:wooden_pickaxe"),
			"count", integer("How many to hold in total from now on, 1-256"));
		return ToolRegistry.tool("obtain_item",
			"Get count of an item by any means: inventory, recipe tree (crafts intermediates and tools), "
				+ "gathering or mob drops. Use this for anything craftable.",
			schema(properties, "item", "count"),
			(bot, args) -> {
				Item item = resolveItem(args.get("item").getAsString().trim());
				if (item == null) {
					return ToolCallResult.error("unknown item: " + args.get("item").getAsString());
				}
				return ToolCallResult.action(new ObtainItemTask(item, optInt(args, "count", 1)));
			});
	}

	private static AgentTool followPlayer() {
		JsonObject properties = props(
			"name", string("Exact player name"),
			"distance", number("Stay this close, default 3 blocks"),
			"duration_s", integer("How long to follow, default 300 s"));
		return ToolRegistry.tool("follow_player",
			"Walk after a player and stay within distance blocks, re-planning the path while they move.",
			schema(properties, "name"),
			(bot, args) -> ToolCallResult.action(new FollowTask(
				args.get("name").getAsString().trim(),
				optDouble(args, "distance", 3.0),
				optInt(args, "duration_s", 300))));
	}

	private static Item resolveItem(String spec) {
		Identifier id = Identifier.tryParse(spec.contains(":") ? spec : "minecraft:" + spec);
		return id == null ? null : BuiltInRegistries.ITEM.getOptional(id).orElse(null);
	}

	static int optInt(JsonObject args, String name, int fallback) {
		if (args == null || !args.has(name) || args.get(name).isJsonNull()) {
			return fallback;
		}
		try {
			return args.get(name).getAsInt();
		} catch (RuntimeException exception) {
			return fallback;
		}
	}

	static double optDouble(JsonObject args, String name, double fallback) {
		if (args == null || !args.has(name) || args.get(name).isJsonNull()) {
			return fallback;
		}
		try {
			return args.get(name).getAsDouble();
		} catch (RuntimeException exception) {
			return fallback;
		}
	}

	static String optString(JsonObject args, String name) {
		if (args == null || !args.has(name) || args.get(name).isJsonNull()) {
			return null;
		}
		return args.get(name).getAsString();
	}
}
