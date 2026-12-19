package gg.kai.body;

import net.minecraft.util.math.BlockPos;

/** M5.4: was der letzte Handels-Befehl wirklich bekommen hat. */
public final class TradeLog {
    private static volatile String item;
    private static volatile int count;
    private static volatile BlockPos pos;

    private TradeLog() {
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
