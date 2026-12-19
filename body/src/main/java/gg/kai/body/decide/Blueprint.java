package gg.kai.body.decide;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/**
 * B11: Ein Bauplan aus src/main/resources/plans. Schichten von unten nach oben, Zeilen von Norden nach Sueden,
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
    private final JsonNode meta;

    private Blueprint(String title, String[][][] cells, JsonNode meta) {
        this.title = title;
        this.cells = cells;
        this.meta = meta;
    }

    private Blueprint(String title, String[][][] cells) {
        this(title, cells, null);
    }

    /** Folder for plans downloaded by the brain (same user, same machine). */
    static Path planFolder() {
        String configured = System.getenv("BLOCKMATE_PLANS");
        if (configured != null && !configured.isBlank()) return Path.of(configured);
        return Path.of(System.getProperty("user.home"), ".local/share/blockmate/plans");
    }

    /** A plan from plans/, an imported plan from the shared folder, or "for_2": a design for 2 people (B12). */
    public static Blueprint load(String name) {
        if (name.matches("for_\\d{1,2}")) return Design.house(Integer.parseInt(name.substring(4)));
        if (!name.matches("[a-z][a-z0-9_]{0,29}")) throw new IllegalArgumentException("Bauplan " + name);
        try (InputStream in = Blueprint.class.getResourceAsStream("/plans/" + name + ".json")) {
            if (in != null) return parse(new ObjectMapper().readTree(in));
            Path imported = planFolder().resolve(name + ".json");
            if (Files.isRegularFile(imported)) return parse(new ObjectMapper().readTree(imported.toFile()));
            throw new IllegalArgumentException("Bauplan " + name + " gibt es nicht");
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    static Blueprint parse(JsonNode json) {
        if (json.has("palette") && json.has("cells")) return parsePalette(json);
        Map<Character, String> signs = new HashMap<>();
        json.path("symbols").fields().forEachRemaining(sign -> signs.put(sign.getKey().charAt(0),
                "minecraft:" + sign.getValue().asText()));
        JsonNode layers = json.path("layers");
        if (layers.isEmpty() || layers.get(0).isEmpty()) throw new IllegalArgumentException("Kein Bauplan: layers fehlt");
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
        return new Blueprint(json.path("title").asText(), cells, json.get("meta"));
    }

    /** Imported format: palette of block states and cells[y][z][x]: -1 = keep, -2 = air, >=0 palette. */
    static Blueprint parsePalette(JsonNode json) {
        JsonNode paletteNode = json.path("palette");
        String[] palette = new String[paletteNode.size()];
        for (int i = 0; i < palette.length; i++) {
            String block = paletteNode.get(i).asText();
            palette[i] = block.startsWith("minecraft:") ? block : "minecraft:" + block;
        }
        JsonNode layers = json.path("cells");
        int length = layers.get(0).size();
        int width = layers.get(0).get(0).size();
        String[][][] cells = new String[layers.size()][length][width];
        for (int y = 0; y < layers.size(); y++) {
            for (int z = 0; z < length; z++) {
                JsonNode row = layers.get(y).get(z);
                if (row.size() != width) throw new IllegalArgumentException("Zeile " + y + "/" + z + " ist ungleich lang");
                for (int x = 0; x < width; x++) {
                    int value = row.get(x).asInt();
                    if (value == -1) continue;
                    if (value == -2) {
                        cells[y][z][x] = AIR;
                    } else if (value >= 0 && value < palette.length) {
                        cells[y][z][x] = palette[value];
                    } else {
                        throw new IllegalArgumentException("Unbekannter Palettenindex " + value);
                    }
                }
            }
        }
        return new Blueprint(json.path("title").asText(), cells, json.get("meta"));
    }

    public String title() {
        return title;
    }

    public JsonNode meta() {
        return meta;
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
        return new Blueprint(title, copy, meta);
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

    /** Was er dafuer im Inventar braucht. Farming needs one hoe, regardless of how many farmland cells there are. */
    public Map<String, Integer> materials() {
        Map<String, Integer> need = new TreeMap<>();
        for (Step step : order()) {
            String item = item(step.block());
            if (item != null) need.merge(item, step.block().contains("type=double") ? 2 : 1, Integer::sum);
            if (id(step.block()).equals("farmland")) need.put("wooden_hoe", 1);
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
        steps.sort(Comparator.comparing(Step::late).thenComparingInt(Step::y)
                .thenComparingInt(step -> fluid(step.block())));
        return steps;
    }

    /** Wasser und Lava zuletzt auf gleicher Hoehe, damit die Umrandung schon steht. */
    private static int fluid(String block) {
        String id = id(block);
        return id.equals("water") || id.equals("lava") ? 1 : 0;
    }

    public record Named(String name, Blueprint plan) {
    }

    /** Built-in plans, generated for_N houses and external plans from the shared folder. */
    public static List<Named> catalog() {
        Map<String, Blueprint> found = new LinkedHashMap<>();
        List<String> configured = List.of("hut", "house", "web_tiny_starter_home", "web_medieval_house", "web_sugar_cane_farm");
        try (InputStream in = Blueprint.class.getResourceAsStream("/plans/index.json")) {
            if (in != null) {
                List<String> fromIndex = new ArrayList<>();
                new ObjectMapper().readTree(in).path("plans").forEach(entry -> {
                    String name = entry.path("name").asText();
                    if (name.matches("[a-z][a-z0-9_]{0,29}")) fromIndex.add(name);
                });
                if (!fromIndex.isEmpty()) configured = fromIndex;
            }
        } catch (IOException ignored) {
            // fall back to the fixed list
        }
        for (String name : configured) addPlan(found, name);
        for (int people = 1; people <= Design.MOST; people++) addPlan(found, "for_" + people);
        Path folder = planFolder();
        if (Files.isDirectory(folder)) {
            try (var files = Files.list(folder)) {
                files.filter(path -> path.getFileName().toString().matches("[a-z][a-z0-9_]{0,29}\\.json"))
                        .sorted().forEach(path -> addPlan(found, path.getFileName().toString().replaceFirst("\\.json$", "")));
            } catch (IOException ignored) {
                // an unreadable external folder must not break the built-in catalogue
            }
        }
        return found.entrySet().stream().map(entry -> new Named(entry.getKey(), entry.getValue())).toList();
    }

    private static void addPlan(Map<String, Blueprint> found, String name) {
        try {
            found.put(name, load(name));
        } catch (IllegalArgumentException | UncheckedIOException ignored) {
            // skip missing or broken plan
        }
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
        if (id.endsWith("_wall_sign")) return id.replace("_wall_sign", "_sign");
        return switch (id) {
            case "water", "flowing_water" -> "water_bucket";
            case "lava", "flowing_lava" -> "lava_bucket";
            case "farmland" -> "dirt";
            case "wheat" -> "wheat_seeds";
            case "carrots" -> "carrot";
            case "potatoes" -> "potato";
            case "beetroots" -> "beetroot_seeds";
            case "redstone_wire" -> "redstone";
            default -> id.replace("wall_torch", "torch");
        };
    }

    /** Late / by hand: doors, lights, fluids, crops, farmland and redstone placed on a supporting block. */
    public static boolean attached(String block) {
        String id = id(block);
        return id.endsWith("_door") || id.endsWith("torch") || id.endsWith("lantern")
                || id.equals("farmland") || id.equals("water") || id.equals("lava")
                || id.equals("wheat") || id.equals("carrots") || id.equals("potatoes") || id.equals("beetroots")
                || id.equals("sugar_cane") || id.equals("redstone_wire") || id.equals("repeater")
                || id.equals("comparator") || id.equals("tripwire_hook") || id.equals("daylight_detector")
                || id.endsWith("_pressure_plate") || id.endsWith("_bed") || id.endsWith("_sign")
                || id.endsWith("_trapdoor") || id.endsWith("_fence_gate") || id.endsWith("_button")
                || id.equals("lever") || id.equals("rail") || id.endsWith("_rail") || id.equals("chain");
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
