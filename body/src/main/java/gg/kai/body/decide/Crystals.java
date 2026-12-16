package gg.kai.body.decide;

import java.util.List;

/** Endkristalle: welcher zuerst, und von wo aus schiessen. */
public final class Crystals {
    /** Ab 12 Bloecken verletzt die Explosion niemanden mehr. */
    public static final int SAFE = 14;
    private static final int FARTHEST = 70;

    private Crystals() {
    }

    /**
     * @param distance   Entfernung zum Bot
     * @param fromGround laesst sich vom Boden aus abschiessen: Bogen dabei, kein Kaefig, freie Bahn
     */
    public record Crystal(double distance, boolean fromGround) {
    }

    /** @return Platz in der Liste, oder -1. Abschiessen kommt vor dem Klettern. */
    public static int first(List<Crystal> all) {
        int best = -1;
        for (int i = 0; i < all.size(); i++) {
            if (best < 0 || before(all.get(i), all.get(best))) best = i;
        }
        return best;
    }

    private static boolean before(Crystal a, Crystal b) {
        if (a.fromGround != b.fromGround) return a.fromGround;
        return a.distance < b.distance;
    }

    /**
     * Wer zu nah steht, trifft die Turmkante statt den Kristall.
     *
     * @param rise   Mitte des Kristalls ueber den Augen, die Turmflaeche liegt 2 Bloecke darunter
     * @param radius Radius des Turms
     * @return kleinste waagerechte Entfernung fuer einen freien Schuss, oder -1
     */
    public static int standoff(double rise, int radius) {
        for (int distance = SAFE; distance <= FARTHEST; distance++) {
            double pitch = Bow.pitch(distance, rise);
            if (!Double.isNaN(pitch) && Bow.heightAt(pitch, distance - radius - 0.5) >= rise - 1) return distance;
        }
        return -1;
    }
}
