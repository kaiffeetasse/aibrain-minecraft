package gg.kai.aibrain.util;

import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.function.Predicate;

/**
 * Programmatic world observation: reads block states directly from the level.
 * No screen, no pixels, no client - the server already knows every block.
 */
public final class BlockScan {
	private BlockScan() {
	}

	public static List<BlockPos> find(Level level, BlockPos center, int radius, Predicate<BlockState> filter, int limit) {
		List<BlockPos> found = new ArrayList<>();
		BlockPos.MutableBlockPos cursor = new BlockPos.MutableBlockPos();
		for (int dy = -radius; dy <= radius; dy++) {
			for (int dx = -radius; dx <= radius; dx++) {
				for (int dz = -radius; dz <= radius; dz++) {
					cursor.set(center.getX() + dx, center.getY() + dy, center.getZ() + dz);
					if (!level.isLoaded(cursor)) {
						continue;
					}
					BlockState state = level.getBlockState(cursor);
					if (state.isAir()) {
						continue;
					}
					if (filter.test(state)) {
						found.add(cursor.immutable());
					}
				}
			}
		}
		found.sort(Comparator.comparingDouble(pos -> pos.distSqr(center)));
		if (found.size() > limit) {
			return new ArrayList<>(found.subList(0, limit));
		}
		return found;
	}

	public static BlockPos nearest(Level level, BlockPos center, int radius, Predicate<BlockState> filter) {
		List<BlockPos> found = find(level, center, radius, filter, 1);
		return found.isEmpty() ? null : found.getFirst();
	}

	/**
	 * Like {@link #find} but the filter also sees the position, which is needed
	 * for rules such as "only blocks with an open side" (TOK-2 mine_resource).
	 */
	public static List<BlockPos> findWhere(Level level, BlockPos center, int radius,
			java.util.function.BiPredicate<BlockPos, BlockState> filter, int limit) {
		List<BlockPos> found = new ArrayList<>();
		BlockPos.MutableBlockPos cursor = new BlockPos.MutableBlockPos();
		for (int dy = -radius; dy <= radius; dy++) {
			for (int dx = -radius; dx <= radius; dx++) {
				for (int dz = -radius; dz <= radius; dz++) {
					cursor.set(center.getX() + dx, center.getY() + dy, center.getZ() + dz);
					if (!level.isLoaded(cursor)) {
						continue;
					}
					BlockState state = level.getBlockState(cursor);
					if (state.isAir()) {
						continue;
					}
					if (filter.test(cursor, state)) {
						found.add(cursor.immutable());
					}
				}
			}
		}
		found.sort(Comparator.comparingDouble(pos -> pos.distSqr(center)));
		if (found.size() > limit) {
			return new ArrayList<>(found.subList(0, limit));
		}
		return found;
	}
}
