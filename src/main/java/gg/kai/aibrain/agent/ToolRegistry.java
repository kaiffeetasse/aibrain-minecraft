package gg.kai.aibrain.agent;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;

import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.Map;

import gg.kai.aibrain.bot.AIBrainPlayer;

/** Name -> tool lookup plus the JSON schema list sent to the model. */
public final class ToolRegistry {
	private final Map<String, AgentTool> tools = new LinkedHashMap<>();

	public void register(AgentTool tool) {
		tools.put(tool.name(), tool);
	}

	public AgentTool get(String name) {
		return tools.get(name);
	}

	/**
	 * BIZ-2: a role gets its own registry. Tools outside the allowlist are not
	 * registered at all, so they never reach the model's schema list (shorter
	 * prompt, fewer wrong grabs) and a direct call cannot run them.
	 */
	public ToolRegistry filtered(java.util.Collection<String> allowed) {
		ToolRegistry subset = new ToolRegistry();
		for (String name : allowed) {
			AgentTool tool = tools.get(name);
			if (tool != null) {
				subset.tools.put(name, tool);
			}
		}
		return subset;
	}

	public java.util.Set<String> names() {
		return tools.keySet();
	}

	public int size() {
		return tools.size();
	}

	public Collection<AgentTool> all() {
		return tools.values();
	}

	public JsonArray schemas() {
		JsonArray array = new JsonArray();
		for (AgentTool tool : tools.values()) {
			JsonObject function = new JsonObject();
			function.addProperty("name", tool.name());
			function.addProperty("description", tool.description());
			function.add("parameters", tool.parameters());
			JsonObject wrapper = new JsonObject();
			wrapper.addProperty("type", "function");
			wrapper.add("function", function);
			array.add(wrapper);
		}
		return array;
	}

	// --- schema helpers -----------------------------------------------------

	public static JsonObject schema(JsonObject properties, String... required) {
		JsonObject schema = new JsonObject();
		schema.addProperty("type", "object");
		schema.add("properties", properties);
		JsonArray requiredArray = new JsonArray();
		for (String name : required) {
			requiredArray.add(name);
		}
		schema.add("required", requiredArray);
		schema.addProperty("additionalProperties", false);
		return schema;
	}

	public static JsonObject prop(String type, String description) {
		JsonObject property = new JsonObject();
		property.addProperty("type", type);
		property.addProperty("description", description);
		return property;
	}

	public static JsonObject integer(String description) {
		return prop("integer", description);
	}

	public static JsonObject number(String description) {
		return prop("number", description);
	}

	public static JsonObject string(String description) {
		return prop("string", description);
	}

	public static JsonObject bool(String description) {
		return prop("boolean", description);
	}

	public static JsonObject properties() {
		return new JsonObject();
	}

	public static JsonObject props() {
		return new JsonObject();
	}

	/** Convenience for building a properties object inline. */
	public static JsonObject props(String name, JsonObject schema) {
		JsonObject properties = new JsonObject();
		properties.add(name, schema);
		return properties;
	}

	public static JsonObject props(String n1, JsonObject s1, String n2, JsonObject s2) {
		JsonObject properties = props(n1, s1);
		properties.add(n2, s2);
		return properties;
	}

	public static JsonObject props(String n1, JsonObject s1, String n2, JsonObject s2, String n3, JsonObject s3) {
		JsonObject properties = props(n1, s1, n2, s2);
		properties.add(n3, s3);
		return properties;
	}

	public static JsonObject props(String n1, JsonObject s1, String n2, JsonObject s2, String n3, JsonObject s3,
			String n4, JsonObject s4) {
		JsonObject properties = props(n1, s1, n2, s2, n3, s3);
		properties.add(n4, s4);
		return properties;
	}

	public static JsonObject props(String n1, JsonObject s1, String n2, JsonObject s2, String n3, JsonObject s3,
			String n4, JsonObject s4, String n5, JsonObject s5) {
		JsonObject properties = props(n1, s1, n2, s2, n3, s3, n4, s4);
		properties.add(n5, s5);
		return properties;
	}

	public static JsonObject props(String n1, JsonObject s1, String n2, JsonObject s2, String n3, JsonObject s3,
			String n4, JsonObject s4, String n5, JsonObject s5, String n6, JsonObject s6) {
		JsonObject properties = props(n1, s1, n2, s2, n3, s3, n4, s4, n5, s5);
		properties.add(n6, s6);
		return properties;
	}

	/** Builds a simple tool from a lambda. */
	public static AgentTool tool(String name, String description, JsonObject parameters, ToolFn function) {
		return new AgentTool() {
			@Override
			public String name() {
				return name;
			}

			@Override
			public String description() {
				return description;
			}

			@Override
			public JsonObject parameters() {
				return parameters;
			}

			@Override
			public ToolCallResult call(AIBrainPlayer bot, JsonObject args) throws Exception {
				return function.call(bot, args);
			}
		};
	}

	@FunctionalInterface
	public interface ToolFn {
		ToolCallResult call(AIBrainPlayer bot, JsonObject args) throws Exception;
	}
}
