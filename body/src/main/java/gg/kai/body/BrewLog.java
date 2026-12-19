package gg.kai.body;

import net.minecraft.util.math.BlockPos;

/** M8.4: was der letzte Brau-Befehl wirklich gebraut hat. */
public final class BrewLog {
    private static volatile String item;
    private static volatile int count;
    private static volatile BlockPos pos;

    private BrewLog() {
    }

    public static void record(String what, int amount, BlockPos where) {
        item = what;
        count = amount;
        pos = where == null ? null : where.toImmutable();
    }

    public static String item() {
        return item;
    }

    public static int count() {
        return count;
    }

    public static BlockPos pos() {
        return pos;
    }
}
