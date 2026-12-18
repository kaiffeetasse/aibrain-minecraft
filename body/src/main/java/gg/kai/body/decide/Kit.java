package gg.kai.body.decide;

import java.util.ArrayList;
import java.util.List;

/** E9.1: vor dem Endkampf pruefen, ob alles fuer die Kristalle dabei ist. */
public final class Kit {
    public static final int ARROWS = 64;
    public static final int FOOD = 16;
    public static final int BLOCKS = 64;

    private Kit() {
    }

    /** @return was fehlt, in fester Reihenfolge; leer heisst vollstaendig. */
    public static List<String> missing(int bows, int arrows, int food, int blocks, int waterBuckets) {
        List<String> out = new ArrayList<>();
        if (bows < 1) out.add("bogen");
        if (arrows < ARROWS) out.add("pfeile");
        if (food < FOOD) out.add("essen");
        if (blocks < BLOCKS) out.add("bloecke");
        if (waterBuckets < 1) out.add("wassereimer");
        return List.copyOf(out);
    }
}
