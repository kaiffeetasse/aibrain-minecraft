package gg.kai.aibrain.agent.tools;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.InteractionHand;

import java.util.ArrayList;
import java.util.List;

import gg.kai.aibrain.agent.AgentTool;
import gg.kai.aibrain.agent.ToolCallResult;
import gg.kai.aibrain.agent.ToolRegistry;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.InventoryTools;
import gg.kai.aibrain.bot.farming.FieldPlan;

import static gg.kai.aibrain.agent.ToolRegistry.integer;
import static gg.kai.aibrain.agent.ToolRegistry.props;
import static gg.kai.aibrain.agent.ToolRegistry.schema;
import static gg.kai.aibrain.agent.ToolRegistry.string;

/**
 * CMP-7 step 2: {@code farm_plot} tills a small rectangle and sows one crop per
 * cell, the way a player does it — hoe on the top face, then seeds on the
 * farmland. Every cell is verified in the level afterwards, so the result JSON
 * is evidence, not intent.
 *
 * <p>Why a macro skill: the lab scenario {@code farm-wheat} burned 80 agent
 * steps on the till/plant chain (run 2026-12-10 22:55: twelve dirt columns dug,
 * seeds clicked onto coal ore) although the same body planted correctly at
 * 21:22 when it happened to click the right cells. The deterministic part of
 * farming belongs in a tool; the model only picks the field.</p>
 */
public final class FarmTools {
	private FarmTools() {
	}

	public static void register(ToolRegistry registry) {
		registry.register(farmPlotTool());
	}

	private record Crop(String name, Item seed, Block plant) {
	}

	private static Crop crop(String name) {
		return switch (name) {
			case "carrot" -> new Crop("carrot", Items.CARROT, Blocks.CARROTS);
			case "potato" -> new Crop("potato", Items.POTATO, Blocks.POTATOES);
			case "beetroot" -> new Crop("beetroot", Items.BEETROOT_SEEDS, Blocks.BEETROOTS);
			default -> new Crop("wheat", Items.WHEAT_SEEDS, Blocks.WHEAT);
		};
	}

	private static AgentTool farmPlotTool() {
		JsonObject properties = props(
			"x1", integer("First corner x"),
			"z1", integer("First corner z"),
			"x2", integer("Opposite corner x"),
			"z2", integer("Opposite corner z"),
			"y", integer("Soil level y; omit to use the surface under the bot"),
			"crop", string("wheat (default), carrot, potato or beetroot"));
		return ToolRegistry.tool("farm_plot",
			"Tills a rectangle of grass/dirt with the hoe and sows one seed per cell (max 9x9). "
				+ "Needs a hoe and the matching seeds in the inventory; clears short grass and flowers "
				+ "above the soil first. Every cell must be within reach — the answer names the stand "
				+ "cell for cells that are too far. Use it instead of clicking block by block.",
			schema(properties, "x1", "z1", "x2", "z2"),
			(bot, args) -> {
				Crop crop = crop(args.has("crop") && !args.get("crop").isJsonNull()
					? args.get("crop").getAsString().toLowerCase() : "wheat");
				FieldPlan plan;
				try {
					plan = FieldPlan.of(CoreTools.reqInt(args, "x1"), CoreTools.reqInt(args, "z1"),
						CoreTools.reqInt(args, "x2"), CoreTools.reqInt(args, "z2"),
						args.has("y") && !args.get("y").isJsonNull()
							? args.get("y").getAsInt() : bot.blockPosition().getY() - 1);
				} catch (IllegalArgumentException error) {
					return ToolCallResult.error(error.getMessage() + " — split the field or pick a smaller one");
				}
				int hoeSlot = hoeSlot(bot);
				int seedSlot = InventoryTools.findSlot(bot, crop.seed());
				if (hoeSlot < 0 || seedSlot < 0) {
					JsonObject json = new JsonObject();
					json.addProperty("ok", false);
					JsonArray missing = new JsonArray();
					if (hoeSlot < 0) {
						missing.add("hoe");
					}
					if (seedSlot < 0) {
						missing.add(crop.seed().toString());
					}
					json.add("missing", missing);
					json.addProperty("hint", "get the missing item first (mine_nearest / craft), then call farm_plot again");
					return ToolCallResult.immediate(json.toString());
				}

				JsonObject json = new JsonObject();
				JsonArray planted = new JsonArray();
				JsonArray skipped = new JsonArray();
				int tilled = 0;
				for (BlockPos cell : plan.soilCells()) {
					String why = prepare(bot, cell, crop, hoeSlot, seedSlot);
					if (why == null) {
						planted.add(CoreTools.numbers(cell.getX(), cell.getY(), cell.getZ()));
					} else {
						JsonObject entry = new JsonObject();
						entry.add("pos", CoreTools.numbers(cell.getX(), cell.getY(), cell.getZ()));
						entry.addProperty("why", why);
						skipped.add(entry);
					}
					if (bot.level().getBlockState(cell).is(Blocks.FARMLAND)) {
						tilled++;
					}
				}
				json.addProperty("ok", planted.size() > 0);
				json.addProperty("tilled", tilled);
				json.addProperty("planted", planted.size());
				json.add("cells", planted);
				if (skipped.size() > 0) {
					json.add("skipped", skipped);
				}
				FieldPlan.FluidLookup water = (x, y, z) -> !bot.level().getFluidState(new BlockPos(x, y, z)).isEmpty();
				boolean hydrated = plan.hydrated(water);
				json.addProperty("hydrated", hydrated);
				if (!hydrated) {
					json.addProperty("warning", "no water within 4 blocks of every cell — the farmland will dry "
						+ "back to dirt; till next to a water strip");
				}
				return ToolCallResult.immediate(json.toString());
			});
	}

	/**
	 * Tills and sows one cell. Returns null on success, otherwise the reason it
	 * was skipped (with a stand cell when the body is simply too far away).
	 */
	private static String prepare(AIBrainPlayer bot, BlockPos cell, Crop crop, int hoeSlot, int seedSlot) {
		if (bot.blockPosition().equals(cell)) {
			return "standing on it — trampling would turn the farmland back to dirt; step aside";
		}
		if (!bot.isWithinBlockInteractionRange(cell, 1.0)) {
			BlockPos stand = gg.kai.aibrain.bot.tasks.MineBlockTask.findStandSpot(bot.level(), cell);
			return stand == null ? "out of reach; walk closer"
				: "out of reach; stand at " + stand.toShortString() + " first";
		}
		BlockState above = bot.level().getBlockState(cell.above());
		if (!above.isAir()) {
			// A plant on the cell blocks tilling; grass and flowers are instant
			// to break for a player, so this is not a shortcut.
			float hardness = above.getDestroySpeed(bot.level(), cell.above());
			if (hardness != 0.0f || above.getBlock() == Blocks.BEDROCK) {
				return "block above is " + BuiltInRegistries.BLOCK.getKey(above.getBlock())
					+ " — remove it first (tilling needs air above)";
			}
			bot.gameMode.destroyBlock(cell.above());
			if (!bot.level().getBlockState(cell.above()).isAir()) {
				return "could not clear " + BuiltInRegistries.BLOCK.getKey(above.getBlock()) + " above the cell";
			}
		}
		BlockState soil = bot.level().getBlockState(cell);
		if (!soil.is(Blocks.FARMLAND)) {
			if (!soil.is(Blocks.GRASS_BLOCK) && !soil.is(Blocks.DIRT) && !soil.is(Blocks.DIRT_PATH)) {
				return "not soil: " + BuiltInRegistries.BLOCK.getKey(soil.getBlock())
					+ " (a hoe needs grass_block or dirt)";
			}
			if (!useOn(bot, cell, hoeSlot)) {
				return "the hoe did nothing on " + BuiltInRegistries.BLOCK.getKey(soil.getBlock());
			}
			if (!bot.level().getBlockState(cell).is(Blocks.FARMLAND)) {
				return "hoe did not turn " + BuiltInRegistries.BLOCK.getKey(soil.getBlock()) + " into farmland";
			}
		}
		if (bot.level().getBlockState(cell.above()).is(crop.plant())) {
			return "already planted";
		}
		if (!useOn(bot, cell, seedSlot)) {
			return "seeds did nothing on the farmland";
		}
		if (!bot.level().getBlockState(cell.above()).is(crop.plant())) {
			return "no " + BuiltInRegistries.BLOCK.getKey(crop.plant()).getPath() + " appeared above the cell";
		}
		return null;
	}

	/** Right-clicks the top face of {@code cell} with the item in {@code slot}. */
	private static boolean useOn(AIBrainPlayer bot, BlockPos cell, int slot) {
		bot.getInventory().setSelectedSlot(slot < 9 ? slot : bot.getInventory().getSelectedSlot());
		if (slot >= 9) {
			// Backpack slot: swap it into the hotbar first, otherwise the hand
			// holds something else and the click does nothing.
			ItemStack stack = bot.getInventory().getItem(slot);
			Item item = stack.getItem();
			if (!InventoryTools.select(bot, item)) {
				return false;
			}
		}
		BlockHitResult hit = new BlockHitResult(Vec3.atCenterOf(cell), Direction.UP, cell, false);
		BotActions.lookAt(bot, Vec3.atCenterOf(cell));
		var result = bot.gameMode.useItemOn(bot, bot.level(), bot.getMainHandItem(),
			InteractionHand.MAIN_HAND, hit);
		return result.consumesAction();
	}

	private static int hoeSlot(AIBrainPlayer bot) {
		for (int slot = 0; slot < bot.getInventory().getContainerSize(); slot++) {
			ItemStack stack = bot.getInventory().getItem(slot);
			if (stack.isEmpty()) {
				continue;
			}
			if (BuiltInRegistries.ITEM.getKey(stack.getItem()).getPath().endsWith("_hoe")) {
				return slot;
			}
		}
		return -1;
	}
}
