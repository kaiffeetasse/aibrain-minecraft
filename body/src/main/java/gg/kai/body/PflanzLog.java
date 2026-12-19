package gg.kai.body;

/** B6.3: wie viele Samen der letzte Sae-Befehl wirklich gesetzt hat. */
public final class PflanzLog {
    private static volatile String lastItem;
    private static volatile int lastCount;

    private PflanzLog() {
    }

    public static void record(String item, int count) {
        if (item == null || item.isEmpty() || count <= 0) return;
        lastItem = item;
        lastCount = count;
    }

    public static String lastItem() {
        return lastItem;
    }

    public static int lastCount() {
        return lastCount;
    }
}
