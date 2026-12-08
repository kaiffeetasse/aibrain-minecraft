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

	/**
	 * Called when a reflex (TOK-3) interrupts the task, e.g. to fight a zombie.
	 * The task must stop moving but keep its goal; {@link #onResume} re-plans.
	 */
	default void onPause(AIBrainPlayer bot) {
	}

	/** Called after the reflex finished; macro tasks re-plan path and target. */
	default void onResume(AIBrainPlayer bot) {
	}

	/** Structured result for the agent loop; null while work is running. */
	default String resultJson() {
		return null;
	}
}
