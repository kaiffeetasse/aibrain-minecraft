package gg.kai.body.decide;

/** Darf dieser Block weg? Fremdes Bauwerk bleibt stehen. */
public final class Protect {
    /** So weit in der Naehe gilt ein Block als Teil eines Bauwerks. */
    public static final int NEAR = 1;

    private Protect() {
    }

    /**
     * @param inProtectedArea ausgeschriebenes Schutzgebiet
     * @param humanBlock      Bretter, Glas, Tueren, Betten, Truhen: was nur Menschen setzen
     * @param humanNearby     so ein Block steht direkt daneben
     * @param selfPlaced      der Bot hat den Block selbst gesetzt
     */
    public static boolean mayBreak(boolean inProtectedArea, boolean humanBlock, boolean humanNearby,
                                   boolean selfPlaced) {
        if (selfPlaced) return true;
        return !inProtectedArea && !humanBlock && !humanNearby;
    }
}
