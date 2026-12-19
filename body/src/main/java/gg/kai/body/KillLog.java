package gg.kai.body;

/** U3.3: was der letzte Toete-Befehl wirklich erledigt hat, fuer die Messung im Gehirn. */
public final class KillLog {
    private static volatile String lastMob;
    private static volatile int lastCount;

    private KillLog() {
    }

    public static void record(String mob, int count) {
        if (mob == null || mob.isEmpty() || count <= 0) return;
        lastMob = mob;
        lastCount = count;
    }

    public static String lastMob() {
        return lastMob;
    }

    public static int lastCount() {
        return lastCount;
    }
}
