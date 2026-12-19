package gg.kai.body;

/** B6.3: wie viel der letzte Ernte-Befehl wirklich geerntet hat. */
public final class ErnteLog {
    private static volatile String lastItem;
    private static volatile int lastCount;

    private ErnteLog() {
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
