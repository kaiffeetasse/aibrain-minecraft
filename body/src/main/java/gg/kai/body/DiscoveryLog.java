package gg.kai.body;

import net.minecraft.util.math.BlockPos;

/** B2.5: gefundenes Dorf und erkundete Strecke, gemessen vom Koerper. */
public final class DiscoveryLog {
    private static volatile BlockPos village;
    private static volatile BlockPos explored;
    private static volatile int distance;

    private DiscoveryLog() {
    }

    public static void recordVillage(BlockPos pos) {
        if (pos != null) village = pos.toImmutable();
    }

    public static void recordExplored(BlockPos pos, double blocks) {
        if (pos != null) explored = pos.toImmutable();
        distance = (int) Math.round(blocks);
    }

    public static BlockPos village() {
        return village;
    }

    public static BlockPos explored() {
        return explored;
    }

    public static int distance() {
        return distance;
    }
}
