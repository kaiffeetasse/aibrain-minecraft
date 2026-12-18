package gg.kai.body.decide;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

/**
 * B12: Ein Haus nach Beschreibung, "fuer N Personen". Aufgebaut wie die Huette: Bruchsteinboden, Brettwaende mit
 * Stammecken, Fenster an den Seiten, Tuer nach Sueden, flaches Dach mit Ueberstand. Mit den Personen waechst der Raum.
 */
public final class Design {
    public static final int MOST = 6;
    private static final int WALL = 3; // Schichten Wand ueber dem Boden

    private Design() {
    }

    /** Innenraum: 3 x 3 fuer einen, 7 x 9 fuer sechs. Ungerade, damit Tuer und Fackeln mittig sitzen. */
    public static Blueprint house(int persons) {
        return Blueprint.parse(json(persons));
    }

    static ObjectNode json(int persons) {
        if (persons < 1 || persons > MOST) throw new IllegalArgumentException("Haus für " + persons + " Personen");
        int inX = 3 + 2 * ((persons - 1) / 2), inZ = 3 + 2 * (persons / 2);
        int width = inX + 4, length = inZ + 4; // je ein Feld Wand und ein Feld Dachueberstand
        int west = 1, east = width - 2, north = 1, south = length - 2, middle = width / 2;
        char[][][] cells = new char[WALL + 2][length][width];
        for (int y = 0; y < cells.length; y++) {
            for (int z = 0; z < length; z++) {
                for (int x = 0; x < width; x++) {
                    boolean rim = x < west || x > east || z < north || z > south;
                    boolean wall = x == west || x == east || z == north || z == south;
                    boolean corner = (x == west || x == east) && (z == north || z == south);
                    char cell;
                    if (y == 0) cell = rim ? ' ' : '#';
                    else if (y == WALL + 1) cell = 'P';
                    else if (rim) cell = ' ';
                    else if (corner) cell = 'I';
                    else if (wall) cell = (x == west || x == east) && y == 2 && (z - north) % 2 == 0 ? 'G' : 'P';
                    else cell = '.';
                    cells[y][z][x] = cell;
                }
            }
        }
        cells[1][south][middle] = 'D';
        cells[2][south][middle] = 'd';
        cells[2][north + 1][middle] = 't';
        if (persons > 1) cells[WALL][south - 1][middle] = 'n';

        ObjectMapper mapper = new ObjectMapper();
        ObjectNode plan = mapper.createObjectNode();
        plan.put("titel", persons == 1 ? "Hütte für 1 Person" : "Haus für " + persons + " Personen");
        plan.put("vorne", "south");
        ObjectNode signs = plan.putObject("zeichen");
        signs.put("#", "cobblestone");
        signs.put("D", "{holz}_door[facing=north,half=lower,hinge=left,open=false]");
        signs.put("G", "glass_pane");
        signs.put("I", "{holz}_log[axis=y]");
        signs.put("P", "{holz}_planks");
        signs.put("d", "{holz}_door[facing=north,half=upper,hinge=left,open=false]");
        signs.put("n", "wall_torch[facing=north]");
        signs.put("t", "wall_torch[facing=south]");
        ArrayNode layers = plan.putArray("schichten");
        for (char[][] layer : cells) {
            ArrayNode rows = layers.addArray();
            for (char[] row : layer) rows.add(new String(row));
        }
        return plan;
    }
}
