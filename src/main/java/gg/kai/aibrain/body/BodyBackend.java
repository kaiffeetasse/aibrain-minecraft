package gg.kai.aibrain.body;

import com.google.gson.JsonObject;
import net.minecraft.core.BlockPos;
import net.minecraft.world.item.Item;

import gg.kai.aibrain.agent.ToolCallResult;
import gg.kai.aibrain.bot.AIBrainPlayer;

/**
 * The body the agent's movement, mining and placing tools drive: the server-side
 * fake player ({@link LocalBody}) or a remote connector client ({@link RemoteBody}).
 */
public interface BodyBackend {
	String name();

	ToolCallResult moveTo(AIBrainPlayer bot, BlockPos goal);

	ToolCallResult mine(AIBrainPlayer bot, BlockPos pos);

	ToolCallResult place(AIBrainPlayer bot, BlockPos pos, Item item);

	JsonObject state(AIBrainPlayer bot);
}
