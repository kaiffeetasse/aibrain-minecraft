package gg.kai.body;

import net.minecraft.util.math.BlockPos;

/** B19.5: was der letzte Tuere/Hebel-Befehl wirklich benutzt hat. */
public final class UseLog {
    private static volatile String art;
    private static volatile BlockPos pos;

    private UseLog() {
    }

    public static void record(String kind, BlockPos where) {
        art = kind;
        pos = where == null ? null : where.toImmutable();
    }

    public static String art() {
        return art;
    }

    public static BlockPos pos() {
        return pos;
    }
}
