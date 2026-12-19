package gg.kai.body.decide;

/** U12.5: Welches Ruestungsteil ist das, und darf es abgelegt werden? */
public final class Gear {
    private Gear() {
    }

    public static String piece(String itemPath) {
        if (itemPath == null) return "";
        if (itemPath.endsWith("_helmet") || itemPath.equals("turtle_helmet")) return "helmet";
        if (itemPath.endsWith("_chestplate") || itemPath.equals("elytra")) return "chestplate";
        if (itemPath.endsWith("_leggings")) return "leggings";
        if (itemPath.endsWith("_boots")) return "boots";
        return "";
    }

    public static boolean isArmor(String itemPath) {
        return !piece(itemPath).isEmpty();
    }

    public static boolean validPiece(String piece) {
        return piece != null && (piece.equals("helmet") || piece.equals("chestplate")
                || piece.equals("leggings") || piece.equals("boots"));
    }
}
