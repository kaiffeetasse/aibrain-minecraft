package gg.kai.body;

import net.minecraft.util.math.BlockPos;

/** B19.3: wo der Bot zuletzt etwas hingesetzt hat, fuer die Messung im Gehirn. */
public final class PlaceLog {
    private static volatile BlockPos lastPos;
    private static volatile String lastBlock = "";

    private PlaceLog() {
    }

    public static void record(BlockPos pos, String block) {
        if (pos == null || block == null || block.isEmpty()) return;
        lastPos = pos.toImmutable();
        lastBlock = block;
    }

    public static BlockPos lastPos() {
        return lastPos;
    }

    public static String lastBlock() {
        return lastBlock;
    }
}
