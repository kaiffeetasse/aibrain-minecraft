package gg.kai.body.decide;

/** U8: Mindestvorrat an Essen je Etappe, in denselben Punkten wie StorageHelper.calculateInventoryFoodScore. */
public final class Provisions {
    public static final int OVERWORLD = 8;
    public static final int NETHER = 16;
    public static final int END = 32;

    private Provisions() {
    }

    /** @return Mindestvorrat fuer diese Dimension; unbekannt oder null zaehlt wie Oberwelt. */
    public static int need(String dimension) {
        if (dimension == null) return OVERWORLD;
        return switch (dimension) {
            case "the_end", "END", "end" -> END;
            case "the_nether", "NETHER", "nether" -> NETHER;
            default -> OVERWORLD;
        };
    }
}
