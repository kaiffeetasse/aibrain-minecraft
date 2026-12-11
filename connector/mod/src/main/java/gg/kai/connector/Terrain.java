package gg.kai.connector;

import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;

/**
 * What the pathfinder needs to know about a block position.
 *
 * <p>Kept free of {@link Level} so the planner can be unit-tested with a fake world.</p>
 */
interface Terrain {
	/** Break cost of a block the planner may dig through. */
	double DIG_COST = 5.0;

	/** The player's body fits through this position (no collision shape). */
	boolean passable(BlockPos p);

	/** A player standing on top of this position does not fall. */
	boolean supported(BlockPos p);

	/**
	 * Cost of breaking the block at {@code p}; negative means it must not be broken.
	 * Only consulted for positions that are not {@link #passable passable}.
	 */
	double breakCost(BlockPos p);

	/** Terrain backed by the client's chunk data; {@code player} may be null (then nothing is breakable). */
	static Terrain of(Level level, LocalPlayer player) {
		return new LevelTerrain(level, player);
	}

	final class LevelTerrain implements Terrain {
		private final Level level;
		private final LocalPlayer player;

		LevelTerrain(Level level, LocalPlayer player) {
			this.level = level;
			this.player = player;
		}

		@Override
		public boolean passable(BlockPos p) {
			BlockState state = level.getBlockState(p);
			// Wasser und Lava sind keine Wege: der Bot ist im Dschungel ertrunken,
			// weil der Planer sie als frei ansah. Lieber Umweg als Tod.
			if (!state.getFluidState().isEmpty()) return false;
			return state.getCollisionShape(level, p).isEmpty();
		}

		@Override
		public boolean supported(BlockPos p) {
			BlockState state = level.getBlockState(p);
			// Wasser trägt nicht. Vorher galt eine Wasserzelle als Boden, der Planer
			// schickte den Bot mitten in die Pfütze und er kam nicht mehr heraus
			// (01:08, 01:50 und 01:56 je einmal). Nur feste Blöcke tragen.
			return !state.getCollisionShape(level, p).isEmpty();
		}

		@Override
		public double breakCost(BlockPos p) {
			if (passable(p)) {
				return 0.0;
			}
			BlockState state = level.getBlockState(p);
			if (player == null
				|| state.getDestroySpeed(level, p) < 0
				|| !state.getFluidState().isEmpty()
				|| hazard(state.getBlock())
				|| !level.getBlockState(p.above()).getFluidState().isEmpty()
				|| state.getDestroyProgress(player, level, p) <= 0) {
				return -1.0;
			}
			return DIG_COST;
		}

		private static boolean hazard(Block block) {
			return block == Blocks.FIRE || block == Blocks.SOUL_FIRE || block == Blocks.LAVA
				|| block == Blocks.MAGMA_BLOCK;
		}
	}
}
