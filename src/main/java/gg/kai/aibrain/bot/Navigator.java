package gg.kai.aibrain.bot;

import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.tags.FluidTags;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.level.block.state.BlockBehaviour;

import java.util.ArrayList;
import java.util.List;

import gg.kai.aibrain.util.GridAStar;

/**
 * Adapts the loader-independent {@link GridAStar} to a Minecraft level.
 *
 * <p>Movement rules a player would follow: walk on solid ground, step up one
 * block, drop up to three blocks, never walk into lava, fire or cactus, and do
 * not cut diagonal corners through solid blocks.</p>
 */
public final class Navigator {
	public static final int MAX_RANGE = 128;
	private static final int DEFAULT_NODES = 6000;

	private Navigator() {
	}

	public static List<Vec3> findPath(ServerLevel level, BlockPos start, BlockPos goal) {
		return findPath(level, start, goal, DEFAULT_NODES);
	}

	public static List<Vec3> findPath(ServerLevel level, BlockPos start, BlockPos goal, int maxNodes) {
		if (start.distSqr(goal) > (long) MAX_RANGE * MAX_RANGE) {
			return null;
		}
		List<GridAStar.Node> nodes = GridAStar.find(
			new LevelWorld(level),
			new GridAStar.Node(start.getX(), start.getY(), start.getZ()),
			new GridAStar.Node(goal.getX(), goal.getY(), goal.getZ()),
			maxNodes,
			// Radius 1 treated every cell within a 3x3x3 cube around the goal as
			// reached, so move_to to an adjacent block returned a one-node path
			// and the bot "arrived" without moving. Paths must end on the goal
			// itself; an unreachable goal has to fail loudly instead.
			0
		);
		if (nodes == null || nodes.isEmpty()) {
			return null;
		}
		List<Vec3> path = new ArrayList<>(nodes.size());
		for (GridAStar.Node node : nodes) {
			path.add(new Vec3(node.x() + 0.5, node.y(), node.z() + 0.5));
		}
		return path;
	}

	private record LevelWorld(ServerLevel level) implements GridAStar.World {
		@Override
		public boolean inBounds(int x, int y, int z) {
			return y >= level.getMinY() && y < level.getMaxY();
		}

		@Override
		public double enterCost(int fromX, int fromY, int fromZ, int x, int y, int z) {
			BlockPos to = new BlockPos(x, y, z);
			BlockPos from = new BlockPos(fromX, fromY, fromZ);
			int dy = y - fromY;

			if (isDangerous(to) || isDangerous(to.above())) {
				return -1;
			}
			if (dy < -1) {
				return -1;
			}

			boolean standable = isStandable(to);
			double extra = 0.0;
			if (!standable) {
				double fall = fallCost(to);
				if (fall < 0.0) {
					return -1;
				}
				extra += fall;
			}
			// Stepping up requires solid footing on the source block.
			if (dy > 0 && !isStandable(from)) {
				return -1;
			}
			if (x != fromX && z != fromZ) {
				if (!isPassable(new BlockPos(x, y, fromZ)) || !isPassable(new BlockPos(fromX, y, z))) {
					return -1;
				}
				extra += 0.41421356;
			}
			if (dy > 0) {
				extra += 1.2;
			}
			if (isWater(to)) {
				extra += 1.0;
			}
			return 1.0 + extra;
		}

		private boolean isPassable(BlockPos pos) {
			BlockState state = level.getBlockState(pos);
			return state.getCollisionShape(level, pos).isEmpty();
		}

		/** Two blocks of clearance and solid ground (or water) underneath. */
		private boolean isStandable(BlockPos pos) {
			if (!isPassable(pos) || !isPassable(pos.above())) {
				return false;
			}
			BlockPos below = pos.below();
			BlockState support = level.getBlockState(below);
			return !support.getCollisionShape(level, below).isEmpty() || isWater(pos);
		}

		/** Cost of dropping down to a landing spot within three blocks, or -1. */
		private double fallCost(BlockPos pos) {
			if (!isPassable(pos) || !isPassable(pos.above())) {
				return -1.0;
			}
			for (int depth = 1; depth <= 3; depth++) {
				BlockPos below = pos.below(depth);
				for (int k = 1; k < depth; k++) {
					if (!isPassable(pos.below(k))) {
						return -1.0;
					}
				}
				BlockState support = level.getBlockState(below);
				if (!support.getCollisionShape(level, below).isEmpty()) {
					return 0.5 * depth;
				}
			}
			return -1.0;
		}

		private boolean isWater(BlockPos pos) {
			return level.getFluidState(pos).is(FluidTags.WATER);
		}

		private boolean isDangerous(BlockPos pos) {
			BlockState state = level.getBlockState(pos);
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
	}
}
