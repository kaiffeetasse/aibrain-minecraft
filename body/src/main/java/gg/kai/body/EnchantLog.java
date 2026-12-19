package gg.kai.body;

import net.minecraft.util.math.BlockPos;

/** M6.4: was der letzte Verzauber-Befehl wirklich verzaubert hat. */
public final class EnchantLog {
    private static volatile String item;
    private static volatile int count;
    private static volatile BlockPos pos;

    private EnchantLog() {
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
