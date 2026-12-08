package gg.kai.aibrain.skill;

import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.block.LeavesBlock;
import net.minecraft.world.level.block.state.BlockState;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.function.Predicate;

/**
 * Everything about one tree (TOK-2 step 2): is this really a natural tree, and
 * which logs belong to it.
 *
 * <p>Two rules come straight from measured mistakes:</p>
 * <ul>
 *   <li>A log column is a tree only when natural leaves ({@code persistent=false})
 *       grow next to it — a player's log house has {@code persistent=true} leaves
 *       or none at all (KNOWN_ISSUES #23).</li>
 *   <li>Logs are collected through the 26-block neighbourhood (Chebyshev distance 2)
 *       starting at the lowest log, so 2×2 spruce trunks and diagonal branches are
 *       included while a neighbouring house stays out.</li>
 * </ul>
 *
 * <p>The block source is a tiny interface so this class is unit-testable without
 * a running server.</p>
 */
public final class TreeFeller {
	public static final int MAX_LOGS = 96;
	private static final int NEIGHBOURHOOD = 2;

	/** Minimal world view: block id at a position, leaf state if the block is leaves. */
	public interface Blocks {
		String id(BlockPos pos);

		/** {@code null} when the block is not leaves, else whether it is persistent. */
		Boolean leafPersistent(BlockPos pos);
	}

	public static Blocks of(ServerLevel level) {
		return new Blocks() {
			@Override
			public String id(BlockPos pos) {
				return net.minecraft.core.registries.BuiltInRegistries.BLOCK
					.getKey(level.getBlockState(pos).getBlock()).toString();
			}

			@Override
			public Boolean leafPersistent(BlockPos pos) {
				BlockState state = level.getBlockState(pos);
				if (!state.is(net.minecraft.tags.BlockTags.LEAVES)) {
					return null;
				}
				return state.getValue(LeavesBlock.PERSISTENT);
			}
		};
	}

	/**
	 * A natural tree needs natural leaves within three blocks and no log directly
	 * below the base (otherwise the base is the middle of a bigger tree).
	 */
	public static boolean isNaturalTree(Blocks view, BlockPos base, Predicate<String> isLog) {
		if (isLog.test(view.id(base.below()))) {
			return false;
		}
		for (int dy = 0; dy <= 6; dy++) {
			for (int dx = -4; dx <= 4; dx++) {
				for (int dz = -4; dz <= 4; dz++) {
					Boolean persistent = view.leafPersistent(base.offset(dx, dy, dz));
					if (persistent != null && !persistent) {
						return true;
					}
				}
			}
		}
		return false;
	}

	/** All logs of the tree whose lowest block is {@code base}, sorted bottom-up. */
	public static List<BlockPos> collect(Blocks view, BlockPos base, Predicate<String> isLog) {
		List<BlockPos> found = new ArrayList<>();
		Set<BlockPos> seen = new HashSet<>();
		Deque<BlockPos> open = new ArrayDeque<>();
		open.add(base);
		seen.add(base);
		while (!open.isEmpty() && found.size() < MAX_LOGS) {
			BlockPos current = open.poll();
			if (!isLog.test(view.id(current)) || current.getY() < base.getY() - 1) {
				continue;
			}
			found.add(current);
			for (int dx = -NEIGHBOURHOOD; dx <= NEIGHBOURHOOD; dx++) {
				for (int dy = -NEIGHBOURHOOD; dy <= NEIGHBOURHOOD; dy++) {
					for (int dz = -NEIGHBOURHOOD; dz <= NEIGHBOURHOOD; dz++) {
						BlockPos next = current.offset(dx, dy, dz);
						if (seen.add(next)) {
							open.add(next);
						}
					}
				}
			}
		}
		found.sort(Comparator.comparingInt((BlockPos pos) -> pos.getY()).thenComparingInt(BlockPos::getX));
		return found;
	}

	/** True when at least one leaf block of the tree is natural (not placed). */
	public static boolean hasNaturalLeaves(Blocks view, BlockPos base) {
		for (int dy = 0; dy <= 5; dy++) {
			for (int dx = -3; dx <= 3; dx++) {
				for (int dz = -3; dz <= 3; dz++) {
					Boolean persistent = view.leafPersistent(base.offset(dx, dy, dz));
					if (persistent != null && !persistent) {
						return true;
					}
				}
			}
		}
		return false;
	}
}
