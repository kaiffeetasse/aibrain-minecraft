package gg.kai.body.decide;

import java.util.function.IntPredicate;

/** Ist dieser Stamm ein Baum? Pfeiler in Minen und Schiffswracks sind oft naeher, aber kaum zu erreichen. */
public final class Trees {
    private static final int MAX_COVER = 3;

    private Trees() {
    }

    /** @param cover liegt in dieser Hoehe Boden oder Wasser ueber dem Stamm? Laub und Staemme zaehlen nicht. */
    public static boolean buried(int logY, int topY, IntPredicate cover) {
        int covered = 0;
        for (int y = logY + 1; y <= topY; y++) {
            if (cover.test(y) && ++covered > MAX_COVER) return true;
        }
        return false;
    }
}
