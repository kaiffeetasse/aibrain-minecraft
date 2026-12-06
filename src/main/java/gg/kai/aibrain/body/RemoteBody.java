package gg.kai.aibrain.body;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.item.Item;

import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

import gg.kai.aibrain.agent.ToolCallResult;
import gg.kai.aibrain.bot.AIBrainPlayer;

/**
 * A connector client (connector/mod) driven over its local HTTP control API.
 * Actions return a {@link RemoteActionTask} that polls {@code /state} without
 * blocking the server tick.
 */
public final class RemoteBody implements BodyBackend {
	private static final Duration REQUEST_TIMEOUT = Duration.ofSeconds(5);
	/** Upper bound for the synchronous {@link #state} call; the get_state tool uses {@link #stateTask()}. */
	private static final long STATE_TIMEOUT_MS = 2000;

	private final String baseUrl;
	private final HttpClient http;

	public RemoteBody(String baseUrl, HttpClient http) {
		this.baseUrl = baseUrl.endsWith("/") ? baseUrl.substring(0, baseUrl.length() - 1) : baseUrl;
		this.http = http;
	}

	@Override
	public String name() {
		return "remote";
	}

	String baseUrl() {
		return baseUrl;
	}

	@Override
	public ToolCallResult moveTo(AIBrainPlayer bot, BlockPos goal) {
		return ToolCallResult.action(new RemoteActionTask(this, "move_to", actionPath("goto", goal, null), "arrived"));
	}

	@Override
	public ToolCallResult mine(AIBrainPlayer bot, BlockPos pos) {
		return ToolCallResult.action(new RemoteActionTask(this, "mine_block", actionPath("mine", pos, null), "mined"));
	}

	@Override
	public ToolCallResult place(AIBrainPlayer bot, BlockPos pos, Item item) {
		String id = item == null ? null : BuiltInRegistries.ITEM.getKey(item).toString();
		return ToolCallResult.action(new RemoteActionTask(this, "place_block", actionPath("place", pos, id), "placed"));
	}

	/**
	 * Blocking read of the connector state, bounded by a short timeout. Do not call it on
	 * the server thread; the get_state tool uses {@link #stateTask()} instead.
	 */
	@Override
	public JsonObject state(AIBrainPlayer bot) {
		try {
			HttpResponse<String> response = get("/state").get(STATE_TIMEOUT_MS, TimeUnit.MILLISECONDS);
			return withBody(response.body());
		} catch (Exception exception) {
			JsonObject json = new JsonObject();
			json.addProperty("ok", false);
			json.addProperty("error", unreachable(exception));
			return json;
		}
	}

	/** Non-blocking /state read for the tick thread. */
	public RemoteActionTask stateTask() {
		return new RemoteActionTask(this, "get_state", null, null);
	}

	CompletableFuture<HttpResponse<String>> get(String pathAndQuery) {
		HttpRequest request = HttpRequest.newBuilder(URI.create(baseUrl + pathAndQuery))
			.timeout(REQUEST_TIMEOUT)
			.GET()
			.build();
		return http.sendAsync(request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
	}

	/** Fire-and-forget stop, used on timeout and cancel. */
	void stop() {
		get("/stop").exceptionally(error -> null);
	}

	String unreachable(Throwable error) {
		Throwable cause = error;
		while (cause.getCause() != null && cause.getCause() != cause) {
			cause = cause.getCause();
		}
		String message = cause.getMessage();
		return "connector unreachable at " + baseUrl + ": " + cause.getClass().getSimpleName()
			+ (message == null || message.isBlank() ? "" : " " + message);
	}

	static JsonObject withBody(String body) {
		JsonObject json = JsonParser.parseString(body).getAsJsonObject();
		json.addProperty("body", "remote");
		return json;
	}

	static String actionPath(String endpoint, BlockPos pos, String item) {
		String path = "/" + endpoint + "?x=" + pos.getX() + "&y=" + pos.getY() + "&z=" + pos.getZ();
		if (item != null) {
			path += "&item=" + URLEncoder.encode(item, StandardCharsets.UTF_8);
		}
		return path;
	}
}
