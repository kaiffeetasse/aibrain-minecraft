package gg.kai.body;

import net.minecraft.util.math.BlockPos;

/** B7.4: was der letzte Tierpflege-Befehl wirklich erreicht hat. */
public final class AnimalLog {
    private static volatile String art;
    private static volatile String mob;
    private static volatile int count;
    private static volatile BlockPos pos;

    private AnimalLog() {
    }

    public static void record(String action, String kind, int amount, BlockPos where) {
        art = action;
        mob = kind;
        count = amount;
        pos = where == null ? null : where.toImmutable();
    }

    public static String art() {
        return art;
    }

    public static String mob() {
        return mob;
    }

    public static int count() {
        return count;
    }

    public static BlockPos pos() {
        return pos;
    }
}
