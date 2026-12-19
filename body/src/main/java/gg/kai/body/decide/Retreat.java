package gg.kai.body.decide;

/** U2.1: Wann zieht er sich zurueck? Nach Leben, Gegnern in der Naehe und Essen. */
public final class Retreat {
    /** Bis hierhin gilt der Bot als verletzt, das sind fuenf Herzen. */
    public static final float LOW = 10;
    /** Ab hier gilt ein Gegner als nah genug, um ernst zu sein. */
    public static final double NEAR = 8;

    private Retreat() {
    }

    /**
     * @param health  Leben, 0 bis 20
     * @param enemies Gegner in der Naehe
     * @param hasFood er hat Essen dabei und kann sich damit heilen
     */
    public static boolean now(float health, int enemies, boolean hasFood) {
        if (enemies <= 0) return false;
        if (health > LOW) return false;
        if (health <= 6) return true;          // drei Herzen: egal, was dabei ist
        if (!hasFood) return true;             // ohne Essen wird das nichts mehr
        return enemies >= 2;                   // mit Essen bleibt er bei einem Gegner
    }
}
