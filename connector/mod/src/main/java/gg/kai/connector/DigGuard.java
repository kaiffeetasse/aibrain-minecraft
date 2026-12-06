package gg.kai.connector;

import java.util.HashMap;
import java.util.Map;

import net.minecraft.core.BlockPos;

/**
 * Counts how often the path follower starts digging the same block for the current goal.
 * Counts only reset when the goal ends or changes: client-side position and block state
 * are both predictions, so "the bot walked through it" is no proof the server agreed.
 *
 * <p>The client predicts a break locally, so a block the server rejects (spawn
 * protection, claims, reach) turns to air, the path is replanned, and the block
 * comes back. Without this count the bot would dig it forever.</p>
 */
final class DigGuard {
	static final int MAX_ATTEMPTS = 3;

	private final Map<BlockPos, Integer> attempts = new HashMap<>();

	/** Record a fresh dig of {@code pos}; false once it was already dug {@link #MAX_ATTEMPTS} times. */
	boolean tryDig(BlockPos pos) {
		return attempts.merge(pos, 1, Integer::sum) <= MAX_ATTEMPTS;
	}

	/** A new goal (or none): forget all counts. */
	void reset() {
		attempts.clear();
	}
}
