package gg.kai.aibrain.agent;

import com.google.gson.JsonObject;
import gg.kai.aibrain.bot.AIBrainPlayer;

/** One capability the LLM can call. Tools are deterministic Java code. */
public interface AgentTool {
	String name();

	String description();

	/** JSON Schema for the arguments object. */
	JsonObject parameters();

	ToolCallResult call(AIBrainPlayer bot, JsonObject args) throws Exception;
}
