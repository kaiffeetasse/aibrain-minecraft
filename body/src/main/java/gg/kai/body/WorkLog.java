package gg.kai.body;

/** B19.4: letzte Grabe-, Raeum- oder Fuellaktion, fuer die Messung im Gehirn. */
public final class WorkLog {
    private static volatile String lastKind = "";
    private static volatile String lastItem = "";
    private static volatile int lastCount;

    private WorkLog() {
    }

    public static void record(String kind, String item, int count) {
        if (kind == null || kind.isEmpty() || count <= 0) return;
        lastKind = kind;
        lastItem = item == null ? "" : item;
        lastCount = count;
    }

    public static String lastKind() {
        return lastKind;
    }

    public static String lastItem() {
        return lastItem;
    }

    public static int lastCount() {
        return lastCount;
    }
}
