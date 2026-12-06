package gg.kai.connector;

import java.util.HashMap;
import java.util.Map;

import net.minecraft.core.BlockPos;

/**
 * Counts how often the path follower starts digging the same block for the current goal.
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

	/** The bot stood at {@code feet}, so its feet and head blocks really are open. */
	void entered(BlockPos feet) {
		attempts.remove(feet);
		attempts.remove(feet.above());
	}

	/** A new goal (or none): forget all counts. */
	void reset() {
		attempts.clear();
	}
}
