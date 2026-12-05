package gg.kai.aibrain.bot;

/** A deterministic unit of work ticked on the server thread. */
public interface BotTask {
	void tick(AIBrainPlayer bot);

	boolean isDone();

	default boolean isFailed() {
		return false;
	}

	default String status() {
		return getClass().getSimpleName();
	}

	default void cancel(AIBrainPlayer bot) {
	}

	/** Structured result for the agent loop; null while work is running. */
	default String resultJson() {
		return null;
	}
}
