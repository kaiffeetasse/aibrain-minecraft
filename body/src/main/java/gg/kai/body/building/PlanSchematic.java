package gg.kai.body.building;

import baritone.api.schematic.IStaticSchematic;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import gg.kai.body.decide.Blueprint;
import java.util.List;
import java.util.Set;
import net.minecraft.block.BlockState;
import net.minecraft.command.argument.BlockArgumentParser;
import net.minecraft.registry.Registries;
import net.minecraft.state.property.Property;

/** B11: Ein Bauplan als Baritone-Schematic. Zellen ohne Block ("egal") bleiben, wie sie sind. */
public final class PlanSchematic implements IStaticSchematic {
    /** Stellt das Spiel selbst ein, je nach Nachbarn oder Spieler. Beim Vergleichen zaehlt das nicht. */
    public static final List<String> IGNORED = List.of("north", "south", "east", "west", "up", "shape", "waterlogged",
            "powered", "open", "distance", "persistent", "hinge", "age", "moisture", "power", "lit", "extended",
            "triggered", "delay", "locked", "conditional", "in_wall", "attached", "part", "rotation");
    private static final Set<String> IGNORED_SET = Set.copyOf(IGNORED);

    private final BlockState[][][] states; // [y][z][x]

    /** @param late auch Tueren und Fackeln; ohne sie bleibt deren Platz frei, damit der Eingang offen bleibt */
    public PlanSchematic(Blueprint plan, boolean late) {
        states = new BlockState[plan.height()][plan.length()][plan.width()];
        for (Blueprint.Step step : plan.order()) {
            states[step.y()][step.z()][step.x()] = parse(late || !step.late() ? step.block() : Blueprint.AIR);
        }
        for (int y = 0; y < plan.height(); y++) { // leer heisst: dort muss Luft sein
            for (int z = 0; z < plan.length(); z++) {
                for (int x = 0; x < plan.width(); x++) {
                    if (Blueprint.AIR.equals(plan.at(x, y, z))) states[y][z][x] = parse(Blueprint.AIR);
                }
            }
        }
    }

    public static BlockState parse(String block) {
        try {
            return BlockArgumentParser.block(Registries.BLOCK.getReadOnlyWrapper(), block, false).blockState();
        } catch (CommandSyntaxException e) {
            throw new IllegalArgumentException("Block " + block + ": " + e.getMessage(), e);
        }
    }

    /** Gleicher Block, und alle Eigenschaften gleich, die nicht das Spiel selbst setzt. */
    public static boolean matches(BlockState have, BlockState want) {
        if (want == null) return true;
        if (want.isAir()) return have.isAir();
        if (have.getBlock() != want.getBlock()) return false;
        for (Property<?> property : want.getProperties()) {
            if (!IGNORED_SET.contains(property.getName()) && !have.get(property).equals(want.get(property))) return false;
        }
        return true;
    }

    /** null: egal, auch ausserhalb des Plans. Baritone fragt dort ebenfalls nach. */
    public BlockState get(int x, int y, int z) {
        boolean inside = y >= 0 && y < states.length && z >= 0 && z < states[0].length && x >= 0 && x < states[0][0].length;
        return inside ? states[y][z][x] : null;
    }

    @Override
    public BlockState getDirect(int x, int y, int z) {
        return get(x, y, z);
    }

    @Override
    public boolean inSchematic(int x, int y, int z, BlockState current) {
        return get(x, y, z) != null;
    }

    @Override
    public BlockState desiredState(int x, int y, int z, BlockState current, List<BlockState> approxPlaceable) {
        BlockState want = get(x, y, z);
        return want != null ? want : current;
    }

    @Override
    public int widthX() {
        return states[0][0].length;
    }

    @Override
    public int heightY() {
        return states.length;
    }

    @Override
    public int lengthZ() {
        return states[0].length;
    }
}
