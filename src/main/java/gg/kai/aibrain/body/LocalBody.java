package gg.kai.aibrain.body;

import com.google.gson.JsonObject;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.item.Item;

import gg.kai.aibrain.agent.ToolCallResult;
import gg.kai.aibrain.agent.tools.CoreTools;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.InventoryTools;
import gg.kai.aibrain.bot.tasks.MineBlockTask;
import gg.kai.aibrain.bot.tasks.MoveToTask;
import gg.kai.aibrain.bot.tasks.PlaceBlockTask;

/** The server-side fake player: the tasks the tools have always used. */
public final class LocalBody implements BodyBackend {
	@Override
	public String name() {
		return "local";
	}

	@Override
	public ToolCallResult moveTo(AIBrainPlayer bot, BlockPos goal) {
		return ToolCallResult.action(new MoveToTask(goal));
	}

	@Override
	public ToolCallResult mine(AIBrainPlayer bot, BlockPos pos) {
		if (bot.level().getBlockState(pos).isAir()) {
			return ToolCallResult.error("there is no block at " + pos.toShortString());
		}
		return ToolCallResult.action(new MineBlockTask(pos));
	}

	@Override
	public ToolCallResult place(AIBrainPlayer bot, BlockPos pos, Item item) {
		if (InventoryTools.count(bot, item) <= 0) {
			return ToolCallResult.error("no " + BuiltInRegistries.ITEM.getKey(item) + " in inventory");
		}
		return ToolCallResult.action(new PlaceBlockTask(pos, item));
	}

	@Override
	public JsonObject state(AIBrainPlayer bot) {
		return CoreTools.snapshot(bot);
	}
}
