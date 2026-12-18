package gg.kai.body.decide;

/** B20: Darf er diese Truhe oeffnen? Fremde Truhen bleiben zu, bis jemand sie freigibt. */
public final class Chests {
    /** So weit um die Truhe herum zaehlt Gebautes als ihr Haus. */
    public static final int NEAR = 2;

    private Chests() {
    }

    /**
     * @param selfPlaced      der Bot hat die Truhe selbst gesetzt
     * @param released        ein Chef hat sie freigegeben
     * @param inProtectedArea ausgeschriebenes Schutzgebiet
     * @param humanNearby     Bretter, Glas, Tueren, Betten in der Naehe: sie steht in einem Haus
     * @param looting         Pluendern im Drachen-Run (Tempel, Portalruinen), kein Wunsch eines Spielers
     */
    public static boolean mayOpen(boolean selfPlaced, boolean released, boolean inProtectedArea, boolean humanNearby,
                                  boolean looting) {
        if (selfPlaced || released) return true;
        return looting && !inProtectedArea && !humanNearby;
    }
}
