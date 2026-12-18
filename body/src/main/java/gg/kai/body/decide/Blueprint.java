package gg.kai.body.decide;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/**
 * B11: Ein Bauplan aus src/main/resources/plaene. Schichten von unten nach oben, Zeilen von Norden nach Sueden,
 * Zeichen von Westen nach Osten. "." heisst leer und innen, " " heisst egal: dort bleibt, was schon steht.
 * "{holz}" wird die Holzart, die erst beim Bauen feststeht.
 */
public final class Blueprint {
    public static final String AIR = "minecraft:air";

    /** Ein Block an seiner Stelle. late: Tueren und Fackeln, die erst an fertige Waende koennen. */
    public record Step(int x, int y, int z, String block, boolean late) {
    }

    private final String title;
    private final String[][][] cells; // [y][z][x], null heisst egal

    private Blueprint(String title, String[][][] cells) {
        this.title = title;
        this.cells = cells;
    }

    /** Ein Plan aus plaene/, oder "fuer_2": ein Entwurf fuer 2 Personen (B12). */
    public static Blueprint load(String name) {
        if (name.matches("fuer_\\d{1,2}")) return Design.house(Integer.parseInt(name.substring(5)));
        if (!name.matches("[a-z_]{1,30}")) throw new IllegalArgumentException("Bauplan " + name);
        try (InputStream in = Blueprint.class.getResourceAsStream("/plaene/" + name + ".json")) {
            if (in == null) throw new IllegalArgumentException("Bauplan " + name + " gibt es nicht");
            return parse(new ObjectMapper().readTree(in));
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    static Blueprint parse(JsonNode json) {
        Map<Character, String> signs = new HashMap<>();
        json.path("zeichen").fields().forEachRemaining(sign -> signs.put(sign.getKey().charAt(0),
                "minecraft:" + sign.getValue().asText()));
        JsonNode layers = json.path("schichten");
        int length = layers.get(0).size();
        int width = layers.get(0).get(0).asText().length();
        String[][][] cells = new String[layers.size()][length][width];
        for (int y = 0; y < layers.size(); y++) {
            for (int z = 0; z < length; z++) {
                String row = layers.get(y).get(z).asText();
                if (row.length() != width) throw new IllegalArgumentException("Zeile " + y + "/" + z + " ist ungleich lang");
                for (int x = 0; x < width; x++) {
                    char sign = row.charAt(x);
                    if (sign == ' ') continue;
                    String block = sign == '.' ? AIR : signs.get(sign);
                    if (block == null) throw new IllegalArgumentException("Zeichen '" + sign + "' fehlt");
                    cells[y][z][x] = block;
                }
            }
        }
        return new Blueprint(json.path("titel").asText(), cells);
    }

    public String title() {
        return title;
    }

    public Blueprint withWood(String wood) {
        if (!Wood.KINDS.contains(wood)) throw new IllegalArgumentException("Holz " + wood);
        Blueprint copy = copy();
        for (String[][] layer : copy.cells) {
            for (String[] row : layer) {
                for (int x = 0; x < row.length; x++) if (row[x] != null) row[x] = row[x].replace("{holz}", wood);
            }
        }
        return copy;
    }

    /** Kopie mit einem anderen Block an dieser Stelle, null heisst egal. */
    public Blueprint with(int x, int y, int z, String block) {
        Blueprint copy = copy();
        copy.cells[y][z][x] = block;
        return copy;
    }

    private Blueprint copy() {
        String[][][] copy = new String[cells.length][][];
        for (int y = 0; y < cells.length; y++) {
            copy[y] = new String[cells[y].length][];
            for (int z = 0; z < cells[y].length; z++) copy[y][z] = cells[y][z].clone();
        }
        return new Blueprint(title, copy);
    }

    public int width() {
        return cells[0][0].length;
    }

    public int height() {
        return cells.length;
    }

    public int length() {
        return cells[0].length;
    }

    public boolean inside(int x, int y, int z) {
        return x >= 0 && y >= 0 && z >= 0 && x < width() && y < height() && z < length();
    }

    /** Block mit Zustand, etwa "minecraft:oak_log[axis=y]". null: egal oder ausserhalb. */
    public String at(int x, int y, int z) {
        return inside(x, y, z) ? cells[y][z][x] : null;
    }

    /** Was er dafuer im Inventar braucht. */
    public Map<String, Integer> materials() {
        Map<String, Integer> need = new TreeMap<>();
        for (Step step : order()) {
            String item = item(step.block());
            if (item != null) need.merge(item, step.block().contains("type=double") ? 2 : 1, Integer::sum);
        }
        return need;
    }

    /** Erst der Rohbau von unten nach oben, dann was an Waenden haengt. */
    public List<Step> order() {
        List<Step> steps = new ArrayList<>();
        for (int y = 0; y < height(); y++) {
            for (int z = 0; z < length(); z++) {
                for (int x = 0; x < width(); x++) {
                    String block = cells[y][z][x];
                    if (block != null && !block.equals(AIR)) steps.add(new Step(x, y, z, block, attached(block)));
                }
            }
        }
        steps.sort(Comparator.comparing(Step::late).thenComparingInt(Step::y));
        return steps;
    }

    /** "minecraft:oak_log[axis=y]" wird "oak_log". */
    public static String id(String block) {
        String id = block.startsWith("minecraft:") ? block.substring(10) : block;
        int props = id.indexOf('[');
        return props < 0 ? id : id.substring(0, props);
    }

    /** Gegenstand fuer diesen Block, null wenn keiner noetig ist (obere Tuerhaelfte). */
    public static String item(String block) {
        String id = id(block);
        if (id.endsWith("_door") && block.contains("half=upper")) return null;
        return id.replace("wall_torch", "torch");
    }

    public static boolean attached(String block) {
        String id = id(block);
        return id.endsWith("_door") || id.endsWith("torch") || id.endsWith("lantern");
    }

    static boolean light(String block) {
        String id = id(block);
        return id.endsWith("torch") || id.endsWith("lantern") || id.equals("glowstone");
    }

    /** Laesst Luft und Mobs durch: leer, egal, Fackeln. */
    static boolean open(String block) {
        return block == null || block.equals(AIR) || id(block).endsWith("torch");
    }

    /** Duenn: steht in der Wand, aber zurueckgesetzt. */
    static boolean thin(String block) {
        String id = id(block);
        return id.endsWith("_pane") || id.endsWith("_door") || id.endsWith("_trapdoor") || id.endsWith("_bars")
                || id.endsWith("_fence");
    }

    static boolean roofish(String block) {
        String id = id(block);
        return id.endsWith("_stairs") || id.endsWith("_slab");
    }
}
