package gg.kai.body.decide;

import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * B11.2: Wie setzt man diesen Block von Hand? Fuer das, was Baritone nicht schafft: Tueren, Wandfackeln und Bloecke,
 * zu denen er keinen Weg findet.
 *
 * @param supportX Block, an den geklickt wird, relativ zum Ziel
 * @param side     Flaeche dieses Blocks, die angeklickt wird
 * @param look     Blickrichtung, die zaehlt (Tueren und Treppen richten sich nach dem Spieler), sonst null
 * @param standX   Wo er steht, relativ zum Ziel; 0 und 0: irgendwo daneben, die Hoehe sucht er sich
 * @param high     in die obere Haelfte der Flaeche klicken (Treppe kopfueber an der Seite)
 */
public record Attach(int supportX, int supportY, int supportZ, String side, String look, int standX, int standZ,
                     boolean high) {
    private static final Pattern FACING = Pattern.compile("facing=(north|south|east|west)");
    private static final Pattern AXIS = Pattern.compile("axis=([xyz])");
    private static final Pattern FACE = Pattern.compile("face=(floor|wall|ceiling)");
    private static final Map<String, int[]> STEP = Map.of("north", new int[]{0, 0, -1}, "south", new int[]{0, 0, 1},
            "east", new int[]{1, 0, 0}, "west", new int[]{-1, 0, 0}, "up", new int[]{0, 1, 0},
            "down", new int[]{0, -1, 0});
    private static final Map<String, String> OPPOSITE = Map.of("north", "south", "south", "north", "east", "west",
            "west", "east", "up", "down", "down", "up");
    private static final List<String> SIDES = List.of("north", "south", "west", "east");

    /** Tueren und Fackeln, die nur auf eine Art halten. null: ein gewoehnlicher Block, siehe {@link #place}. */
    public static Attach of(String block) {
        String id = Blueprint.id(block);
        Matcher facing = FACING.matcher(block);
        if (id.endsWith("_door") && facing.find()) {
            int[] behind = STEP.get(OPPOSITE.get(facing.group(1)));
            return new Attach(0, -1, 0, "up", facing.group(1), behind[0], behind[2], false);
        }
        if ((id.endsWith("wall_torch") || id.endsWith("_wall_sign") || id.endsWith("_wall_banner")) && facing.find()) {
            int[] out = STEP.get(facing.group(1));
            return new Attach(-out[0], 0, -out[2], facing.group(1), null, out[0], out[2], false);
        }
        if (id.equals("lantern") && block.contains("hanging=true")) {
            return new Attach(0, 1, 0, "down", null, 0, 1, false);
        }
        if (id.endsWith("torch") || id.endsWith("lantern")) return new Attach(0, -1, 0, "up", null, 0, 1, false);
        if (id.equals("farmland") || id.equals("water") || id.equals("lava")) {
            return new Attach(0, -1, 0, "up", null, 0, 0, false);
        }
        if (id.equals("wheat") || id.equals("carrots") || id.equals("potatoes") || id.equals("beetroots")
                || id.equals("sugar_cane") || id.equals("redstone_wire") || id.equals("tripwire_hook")
                || id.equals("daylight_detector") || id.endsWith("_pressure_plate")
                || id.equals("rail") || id.endsWith("_rail")) {
            return new Attach(0, -1, 0, "up", null, 0, 0, false);
        }
        if (id.equals("repeater") || id.equals("comparator")) {
            return new Attach(0, -1, 0, "up", facing.find() ? facing.group(1) : null, 0, 0, false);
        }
        if (id.endsWith("_bed") || id.endsWith("_sign") || id.endsWith("_trapdoor") || id.endsWith("_fence_gate")
                || id.endsWith("_banner")) {
            return new Attach(0, -1, 0, "up", facing.find() ? facing.group(1) : null, 0, 0, false);
        }
        if (id.endsWith("_button") || id.equals("lever")) {
            Matcher face = FACE.matcher(block);
            Matcher dir = FACING.matcher(block);
            String look = dir.find() ? dir.group(1) : null;
            if (face.find()) {
                if (face.group(1).equals("ceiling")) return new Attach(0, 1, 0, "down", look, 0, 0, false);
                if (face.group(1).equals("wall") && look != null) {
                    int[] out = STEP.get(look);
                    return new Attach(-out[0], 0, -out[2], look, null, out[0], out[2], false);
                }
            }
            return new Attach(0, -1, 0, "up", look, 0, 0, false);
        }
        return null;
    }

    /**
     * @param solid Richtungen vom Ziel aus, in denen schon ein Block zum Anklicken steht
     * @return null: hier haelt der Block noch nicht
     */
    public static Attach place(String block, Set<String> solid) {
        String id = Blueprint.id(block);
        Matcher facing = FACING.matcher(block);
        String look = facing.find() ? facing.group(1) : null;
        if (id.endsWith("_stairs") || id.endsWith("_slab")) {
            boolean top = block.contains("half=top") || block.contains("type=top");
            if (!top && solid.contains("down")) return on("down", look, false);
            if (top && solid.contains("up")) return on("up", look, false);
            for (String side : SIDES) {
                if (solid.contains(side)) return on(side, look, top);
            }
            return null;
        }
        Matcher axis = AXIS.matcher(block);
        if (axis.find()) {
            List<String> ends = switch (axis.group(1)) {
                case "x" -> List.of("west", "east");
                case "z" -> List.of("north", "south");
                default -> List.of("down", "up");
            };
            for (String end : ends) {
                if (solid.contains(end)) return on(end, null, false);
            }
            return null;
        }
        for (String side : List.of("down", "north", "south", "west", "east", "up")) {
            if (solid.contains(side)) return on(side, look, false);
        }
        return null;
    }

    /** An den Nachbarn in Richtung {@code toward} klicken, auf seine uns zugewandte Flaeche. */
    private static Attach on(String toward, String look, boolean high) {
        int[] step = STEP.get(toward);
        return new Attach(step[0], step[1], step[2], OPPOSITE.get(toward), look, 0, 0, high);
    }
}
