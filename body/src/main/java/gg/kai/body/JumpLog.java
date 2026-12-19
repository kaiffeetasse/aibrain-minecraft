package gg.kai.body;

/** B2.4: zaehlt wirklich ausgeführte Spruenge, fuer die Messung im Gehirn. */
public final class JumpLog {
    private static volatile int count;

    private JumpLog() {
    }

    public static void record() {
        count++;
    }

    public static int count() {
        return count;
    }
}
