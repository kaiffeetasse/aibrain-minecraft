package gg.kai.aibrain.bot.tasks;

import net.minecraft.world.phys.Vec3;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotTask;

/**
 * Runs network research off the server thread and reports the result as a
 * normal task result. The tick loop only polls a future, so the world never
 * freezes while a wiki page is downloading.
 */
public final class ResearchTask implements BotTask {
	private final String label;
	private final CompletableFuture<String> future;
	private final long deadline;
	private final int maxChars;
	private boolean done;
	private boolean failed;
	private String result;

	public ResearchTask(String label, CompletableFuture<String> future, int maxChars) {
		this.label = label;
		this.future = future;
		this.maxChars = maxChars;
		this.deadline = System.currentTimeMillis() + TimeUnit.SECONDS.toMillis(30);
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		if (!future.isDone()) {
			if (System.currentTimeMillis() > deadline) {
				future.cancel(true);
				finish(false, "research timed out after 30s");
			}
			return;
		}
		String text;
		try {
			text = future.join();
		} catch (Exception exception) {
			finish(false, exception.getClass().getSimpleName() + ": " + exception.getMessage());
			return;
		}
		if (text.startsWith("ERROR: ")) {
			finish(false, text.substring(7));
			return;
		}
		finish(true, text.length() > maxChars ? text.substring(0, maxChars) : text);
	}

	private void finish(boolean ok, String payload) {
		done = true;
		failed = !ok;
		java.util.Map<String, Object> json = new java.util.LinkedHashMap<>();
		json.put("ok", ok);
		json.put("source", label);
		if (ok) {
			json.put("text", payload);
			json.put("chars", payload.length());
		} else {
			json.put("error", payload);
		}
		result = new com.google.gson.Gson().toJson(json);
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
		return "research[" + label + "]";
	}

	@Override
	public String resultJson() {
		return result;
	}

	@Override
	public void cancel(AIBrainPlayer bot) {
		future.cancel(true);
		done = true;
	}

	public static Vec3 unused() {
		return Vec3.ZERO;
	}
}
