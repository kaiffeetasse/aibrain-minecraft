package gg.kai.aibrain.agent;

import com.google.gson.Gson;
import com.google.gson.JsonObject;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;

/**
 * WEB-3: what the agent did, in order, small enough to ship over RCON.
 *
 * <p>A ring buffer of the last {@value #CAPACITY} events. RCON clients ask for
 * everything after a sequence number ({@code aibrain events <since>}), which is
 * exactly what the web hub does once per second. No Minecraft classes on
 * purpose: the unit tests run without a server.</p>
 */
public final class EventLog {
	public static final int CAPACITY = 500;
	/** Argument strings are clipped so one event cannot blow up the RCON answer. */
	public static final int CLIP = 300;

	private static final Gson GSON = new Gson();
	private static final Deque<JsonObject> EVENTS = new ArrayDeque<>();
	private static long lastSeq;

	private EventLog() {
	}

	/** Appends one event and returns its sequence number. */
	public static synchronized long record(String type, JsonObject data) {
		lastSeq += 1;
		JsonObject event = new JsonObject();
		event.addProperty("seq", lastSeq);
		event.addProperty("ts", System.currentTimeMillis());
		event.addProperty("type", type);
		event.add("data", data == null ? new JsonObject() : data);
		EVENTS.addLast(event);
		while (EVENTS.size() > CAPACITY) {
			EVENTS.removeFirst();
		}
		return lastSeq;
	}

	/** Convenience for the common {@code {"text": …}} payload. */
	public static long record(String type, String text) {
		JsonObject data = new JsonObject();
		data.addProperty("text", clip(text));
		return record(type, data);
	}

	/** Events with {@code seq > after}, oldest first, at most {@code limit} (1..100). */
	public static synchronized List<JsonObject> since(long after, int limit) {
		int capped = Math.max(1, Math.min(100, limit));
		List<JsonObject> found = new ArrayList<>();
		for (JsonObject event : EVENTS) {
			if (event.get("seq").getAsLong() > after) {
				found.add(event);
			}
		}
		if (found.size() > capped) {
			return new ArrayList<>(found.subList(found.size() - capped, found.size()));
		}
		return found;
	}

	public static synchronized long lastSeq() {
		return lastSeq;
	}

	/** Number of events currently retained (never more than {@value #CAPACITY}). */
	public static synchronized int size() {
		return EVENTS.size();
	}

	/** Test hook: forget everything (a fresh server starts at seq 0). */
	public static synchronized void clear() {
		EVENTS.clear();
		lastSeq = 0;
	}

	/** Shortens long tool arguments/results to {@value #CLIP} characters. */
	public static String clip(String text) {
		if (text == null) {
			return "";
		}
		String flat = text.replace('\n', ' ').replace('\r', ' ');
		return flat.length() <= CLIP ? flat : flat.substring(0, CLIP - 3) + "...";
	}

	/** Compact one-line rendering of JSON arguments, clipped like any other string. */
	public static String clipJson(Object value) {
		return clip(value == null ? "" : GSON.toJson(value));
	}
}
