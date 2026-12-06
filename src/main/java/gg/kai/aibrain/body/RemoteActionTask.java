package gg.kai.aibrain.body;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;

import java.net.http.HttpResponse;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotTask;

/**
 * Runs one connector action: sends the action request, then polls {@code /state}
 * every {@value #POLL_INTERVAL_TICKS} ticks until the connector's {@code detail}
 * reports success or failure. All HTTP is asynchronous; a tick only starts a
 * request or looks at a finished one, so the server thread never waits.
 *
 * <p>With a null action path the task reads {@code /state} once (get_state).</p>
 */
public final class RemoteActionTask implements BotTask {
	static final int POLL_INTERVAL_TICKS = 10;
	static final int TIMEOUT_TICKS = 1200;
	private static final List<String> FAILURE_PREFIXES = List.of("no path", "stuck", "dig timeout", "failed");

	private enum Phase { SEND, AWAIT_ACK, POLL, AWAIT_STATE }

	private final RemoteBody body;
	private final String label;
	private final String actionPath;
	private final String successPrefix;

	private Phase phase;
	private CompletableFuture<HttpResponse<String>> inflight;
	private int ticks;
	private int nextPollTick;
	/** The connector accepted the action, so it is acting until it reports an end or is stopped. */
	private boolean acknowledged;
	private String detail = "";
	private boolean done;
	private boolean failed;
	private String result;

	RemoteActionTask(RemoteBody body, String label, String actionPath, String successPrefix) {
		this.body = body;
		this.label = label;
		this.actionPath = actionPath;
		this.successPrefix = successPrefix;
		this.phase = actionPath == null ? Phase.POLL : Phase.SEND;
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		poll();
	}

	/** One server tick of work; never blocks. */
	void poll() {
		if (done) {
			return;
		}
		ticks++;
		if (ticks > TIMEOUT_TICKS) {
			if (inflight != null) {
				inflight.cancel(true);
				inflight = null;
			}
			fail("timeout after " + TIMEOUT_TICKS + " ticks; last detail: " + detail);
			return;
		}
		switch (phase) {
			case SEND -> {
				inflight = body.get(actionPath);
				phase = Phase.AWAIT_ACK;
			}
			case AWAIT_ACK -> {
				JsonObject ack = take();
				if (ack == null) {
					return;
				}
				try {
					if (ack.has("ok") && !ack.get("ok").getAsBoolean()) {
						fail(text(ack, "detail", text(ack, "error", "connector refused " + actionPath)));
						return;
					}
				} catch (RuntimeException malformed) {
					fail(malformed(ack.toString()));
					return;
				}
				// The connector resets its detail before acknowledging, so the next read is fresh.
				acknowledged = true;
				phase = Phase.POLL;
				nextPollTick = ticks + 1;
			}
			case POLL -> {
				if (ticks >= nextPollTick) {
					inflight = body.get("/state");
					phase = Phase.AWAIT_STATE;
				}
			}
			case AWAIT_STATE -> {
				JsonObject state = take();
				if (state == null) {
					return;
				}
				try {
					evaluate(state);
				} catch (RuntimeException malformed) {
					fail(malformed(state.toString()));
				}
			}
		}
	}

	private void evaluate(JsonObject state) {
		state.addProperty("body", "remote");
		detail = text(state, "detail", "");
		if (actionPath == null) {
			state.addProperty("ok", true);
			finish(false, state);
			return;
		}
		if (state.has("inGame") && !state.get("inGame").getAsBoolean()) {
			fail("connector is not in game: " + detail);
			return;
		}
		if (detail.startsWith(successPrefix)) {
			JsonObject json = new JsonObject();
			json.addProperty("ok", true);
			json.addProperty("body", "remote");
			json.addProperty("detail", detail);
			if (state.has("pos")) {
				json.add("pos", state.get("pos"));
			}
			finish(false, json);
			return;
		}
		for (String prefix : FAILURE_PREFIXES) {
			if (detail.startsWith(prefix)) {
				fail(detail);
				return;
			}
		}
		phase = Phase.POLL;
		nextPollTick = ticks + POLL_INTERVAL_TICKS;
	}

	/** The finished response as JSON, null while it is still running; failures end the task. */
	private JsonObject take() {
		if (inflight == null || !inflight.isDone()) {
			return null;
		}
		CompletableFuture<HttpResponse<String>> future = inflight;
		inflight = null;
		HttpResponse<String> response;
		try {
			response = future.join();
		} catch (Exception exception) {
			fail(body.unreachable(exception));
			return null;
		}
		if (response.statusCode() != 200) {
			fail("connector answered HTTP " + response.statusCode() + " to " + label);
			return null;
		}
		try {
			return JsonParser.parseString(response.body()).getAsJsonObject();
		} catch (RuntimeException malformed) {
			fail(malformed(response.body()));
			return null;
		}
	}

	/** Ends the task as failed; an acknowledged action is stopped on the connector too. */
	private void fail(String reason) {
		if (acknowledged) {
			body.stop();
		}
		JsonObject json = new JsonObject();
		json.addProperty("ok", false);
		json.addProperty("body", "remote");
		json.addProperty("error", reason);
		finish(true, json);
		AIBrainMod.LOGGER.warn("RemoteActionTask {}: {}", label, reason);
	}

	private void finish(boolean failure, JsonObject json) {
		done = true;
		failed = failure;
		result = json.toString();
	}

	private static String malformed(String raw) {
		String shown = raw == null ? "null" : raw.length() > 200 ? raw.substring(0, 200) + "..." : raw;
		return "malformed connector answer: " + shown;
	}

	private static String text(JsonObject json, String key, String fallback) {
		return json.has(key) && !json.get(key).isJsonNull() ? json.get(key).getAsString() : fallback;
	}

	/** Test hook: wait until the request started by the last {@link #poll()} has finished. */
	void awaitInflight(long millis) {
		CompletableFuture<HttpResponse<String>> future = inflight;
		if (future == null) {
			return;
		}
		try {
			future.get(millis, TimeUnit.MILLISECONDS);
		} catch (Exception ignored) {
			// poll() reports the failure.
		}
	}

	@Override
	public boolean isDone() {
		return done;
	}

	@Override
	public boolean isFailed() {
		return failed;
	}

	@Override
	public String status() {
		return "remote " + label + (detail.isEmpty() ? "" : ": " + detail);
	}

	@Override
	public String resultJson() {
		return result;
	}

	@Override
	public void cancel(AIBrainPlayer bot) {
		if (inflight != null) {
			inflight.cancel(true);
			inflight = null;
		}
		// Once the action request is out, the connector may act on it: stop it.
		if (!done && actionPath != null && phase != Phase.SEND) {
			body.stop();
		}
		done = true;
	}
}
