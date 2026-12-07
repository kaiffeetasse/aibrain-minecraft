package gg.kai.aibrain.util;

/**
 * How close the body has to be to a path waypoint (or the goal block) to count
 * as reached.
 *
 * <p>Loader-independent so the rule can be unit-tested without a server.</p>
 *
 * <p>Why the vertical tolerance matters: the first version allowed 1.2 blocks
 * of vertical slack per waypoint. A body that dropped into a trench could
 * therefore "reach" the waypoints of the surface path above it, burn through
 * the whole list and report {@code arrived} at a goal it never stood on.
 * Measured 2026-12-07 06:22:32 — path from 98,146,-32, bot at 104.1,141.5 while
 * waypoint 6 was at 104.5,143.0, and 06:23:53 "{@code WalkTask arrived at
 * 119,133,-10}" for goal {@code 118,134,-10} (one block lower, 0.6 aside).
 * Movement is kinematic, so a genuine arrival lands exactly on the waypoint's
 * feet level; 0.6 is slack for float noise, not for a missed block.</p>
 */
public final class ReachRule {
	/** Horizontal distance from the cell centre that still counts as reached. */
	public static final double HORIZONTAL = 0.6;
	/** Vertical distance that still counts as reached: same feet level. */
	public static final double VERTICAL = 0.35;

	private ReachRule() {
	}

	public static boolean isReached(double wx, double wy, double wz,
									double x, double y, double z) {
		double dx = wx - x;
		double dz = wz - z;
		return Math.sqrt(dx * dx + dz * dz) <= HORIZONTAL && Math.abs(wy - y) <= VERTICAL;
	}
}
