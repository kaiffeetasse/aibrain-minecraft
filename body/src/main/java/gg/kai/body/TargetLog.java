package gg.kai.body;

import net.minecraft.util.math.BlockPos;

/** B2.3: welches Tier der letzte Geh-Befehl erreicht hat. */
public final class TargetLog {
    private static volatile String lastMob;
    private static volatile BlockPos lastPos;

    private TargetLog() {
    }

    public static void record(String mob, BlockPos pos) {
        if (mob == null || mob.isEmpty() || pos == null) return;
        lastMob = mob;
        lastPos = pos.toImmutable();
    }

    public static String lastMob() {
        return lastMob;
    }

    public static BlockPos lastPos() {
        return lastPos;
    }
}
