package gg.kai.aibrain.bot.farming;

import java.util.ArrayList;
import java.util.List;

import net.minecraft.core.BlockPos;

/**
 * Geometry of a rectangular crop field (CMP-7 step 1): which cells get tilled
 * and where the body may stand without trampling them.
 *
 * <p>Pure arithmetic on purpose — no level access — so the field rules are
 * unit-testable. {@link #hydrated(FluidLookup)} takes the world as a predicate,
 * exactly like {@code FarmBlock.isNearWater}: water within 4 blocks
 * horizontally on the soil level or one block above keeps farmland moist.</p>
 */
public record FieldPlan(int x1, int z1, int x2, int z2, int y) {
	/** Vanilla farmland is only kept by water within 4 blocks; fields stay small. */
	public static final int MAX_SIDE = 9;
	/** Water hydrates farmland up to this horizontal distance (FarmBlock.isNearWater). */
	public static final int WATER_RANGE = 4;

	public FieldPlan {
		if (Math.abs(x2 - x1) + 1 > MAX_SIDE || Math.abs(z2 - z1) + 1 > MAX_SIDE) {
			throw new IllegalArgumentException("field larger than " + MAX_SIDE + "x" + MAX_SIDE);
		}
	}

	public static FieldPlan of(int x1, int z1, int x2, int z2, int y) {
		return new FieldPlan(Math.min(x1, x2), Math.min(z1, z2), Math.max(x1, x2), Math.max(z1, z2), y);
	}

	/** Soil cells row by row (snake order), so a walking body crosses each row once. */
	public List<BlockPos> soilCells() {
		List<BlockPos> cells = new ArrayList<>();
		boolean leftToRight = true;
		for (int z = z1; z <= z2; z++) {
			if (leftToRight) {
				for (int x = x1; x <= x2; x++) {
					cells.add(new BlockPos(x, y, z));
				}
			} else {
				for (int x = x2; x >= x1; x--) {
					cells.add(new BlockPos(x, y, z));
				}
			}
			leftToRight = !leftToRight;
		}
		return cells;
	}

	/** Cells around the field the body may stand on: one ring, field cells excluded. */
	public List<BlockPos> standCells() {
		List<BlockPos> cells = new ArrayList<>();
		for (int z = z1 - 1; z <= z2 + 1; z++) {
			for (int x = x1 - 1; x <= x2 + 1; x++) {
				if (x >= x1 && x <= x2 && z >= z1 && z <= z2) {
					continue;
				}
				cells.add(new BlockPos(x, y, z));
			}
		}
		return cells;
	}

	/**
	 * True when every soil cell has water within {@link #WATER_RANGE} blocks on
	 * its own level or one above — the condition vanilla uses before it lets
	 * farmland keep its moisture.
	 */
	public boolean hydrated(FluidLookup water) {
		for (BlockPos cell : soilCells()) {
			if (!cellHydrated(cell, water)) {
				return false;
			}
		}
		return true;
	}

	public boolean cellHydrated(BlockPos cell, FluidLookup water) {
		for (int dy = 0; dy <= 1; dy++) {
			for (int dz = -WATER_RANGE; dz <= WATER_RANGE; dz++) {
				for (int dx = -WATER_RANGE; dx <= WATER_RANGE; dx++) {
					if (water.isWater(cell.getX() + dx, cell.getY() + dy, cell.getZ() + dz)) {
						return true;
					}
				}
			}
		}
		return false;
	}

	/** World access for {@link #hydrated(FluidLookup)}. */
	public interface FluidLookup {
		boolean isWater(int x, int y, int z);
	}
}
