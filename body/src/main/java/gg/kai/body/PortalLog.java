package gg.kai.body;

import net.minecraft.util.math.BlockPos;

/** B10.3: wo der letzte Portal-Befehl ein Portal gebaut hat. */
public final class PortalLog {
    private static volatile BlockPos lastPos;

    private PortalLog() {
    }

    public static void record(BlockPos pos) {
        if (pos == null) return;
        lastPos = pos.toImmutable();
    }

    public static BlockPos lastPos() {
        return lastPos;
    }
}
