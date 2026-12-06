package gg.kai.aibrain.bot;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.tags.FluidTags;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.FallingBlock;
import net.minecraft.world.level.block.state.BlockState;

/**
 * What the server navigator needs to know about a block position.
 *
 * <p>Kept free of {@link ServerLevel} so {@link Navigator#plan} can be unit-tested
 * with a fake world.</p>
 */
public interface NavTerrain {
	/** Break cost of a block the planner may dig through. */
	double DIG_COST = 5.0;

	/** The player's body fits through this position (no collision shape). */
	boolean passable(BlockPos p);

	/** The block has a collision shape. */
	boolean solid(BlockPos p);

	boolean water(BlockPos p);

	/** Lava, fire, cactus and other blocks the bot must never stand in. */
	boolean dangerous(BlockPos p);

	/** Gravel, sand, concrete powder and other blocks that fall once their support is gone. */
	boolean falls(BlockPos p);

	/** Lava (source or flowing) occupies this position. */
	boolean lava(BlockPos p);

	/**
	 * Cost of breaking the block at {@code p}; negative means it must not be broken.
	 * Only consulted for positions that are not {@link #passable passable}.
	 */
	double breakCost(BlockPos p);

	/** Lava in one of the four horizontal neighbours would flow into the cell once it is open. */
	default boolean lavaBeside(BlockPos p) {
		for (Direction direction : Direction.Plane.HORIZONTAL) {
			if (lava(p.relative(direction))) {
				return true;
			}
		}
		return false;
	}

	/** Build-height limits; a fake world has none. */
	default boolean inBounds(BlockPos p) {
		return true;
	}

	/** Terrain backed by a server level; {@code bot} may be null (then nothing is breakable). */
	static NavTerrain of(ServerLevel level, AIBrainPlayer bot) {
		return new LevelTerrain(level, bot);
	}

	final class LevelTerrain implements NavTerrain {
		private final ServerLevel level;
		private final AIBrainPlayer bot;

		LevelTerrain(ServerLevel level, AIBrainPlayer bot) {
			this.level = level;
			this.bot = bot;
		}

		@Override
		public boolean inBounds(BlockPos p) {
			return p.getY() >= level.getMinY() && p.getY() < level.getMaxY();
		}

		@Override
		public boolean passable(BlockPos p) {
			return level.getBlockState(p).getCollisionShape(level, p).isEmpty();
		}

		@Override
		public boolean solid(BlockPos p) {
			return !passable(p);
		}

		@Override
		public boolean water(BlockPos p) {
			return level.getFluidState(p).is(FluidTags.WATER);
		}

		@Override
		public boolean falls(BlockPos p) {
			return level.getBlockState(p).getBlock() instanceof FallingBlock;
		}

		@Override
		public boolean lava(BlockPos p) {
			return level.getFluidState(p).is(FluidTags.LAVA);
		}

		@Override
		public boolean dangerous(BlockPos p) {
			BlockState state = level.getBlockState(p);
			if (state.getFluidState().is(FluidTags.LAVA)) {
				return true;
			}
			return state.is(Blocks.FIRE)
				|| state.is(Blocks.SOUL_FIRE)
				|| state.is(Blocks.MAGMA_BLOCK)
				|| state.is(Blocks.CACTUS)
				|| state.is(Blocks.POWDER_SNOW)
				|| state.is(Blocks.SWEET_BERRY_BUSH)
				|| state.is(Blocks.CAMPFIRE)
				|| state.is(Blocks.SOUL_CAMPFIRE);
		}

		@Override
		public double breakCost(BlockPos p) {
			if (passable(p)) {
				return 0.0;
			}
			BlockState state = level.getBlockState(p);
			if (bot == null
				|| state.getDestroySpeed(level, p) < 0
				|| !state.getFluidState().isEmpty()
				|| hazard(state.getBlock())
				|| !level.getBlockState(p.above()).getFluidState().isEmpty()
				|| lavaBeside(p)
				|| state.getDestroyProgress(bot, level, p) <= 0) {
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
