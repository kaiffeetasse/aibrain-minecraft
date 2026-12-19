package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.eventbus.EventBus;
import adris.altoclef.eventbus.events.BlockBrokenEvent;
import gg.kai.body.decide.Protect;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import net.minecraft.block.BlockState;
import net.minecraft.client.world.ClientWorld;
import net.minecraft.registry.Registries;
import net.minecraft.util.math.BlockPos;

/**
 * B19: Fremde Bauten bleiben stehen. Was der Bot selbst gesetzt hat, steht in einer Datei und
 * ueberlebt einen Neustart.
 */
public final class BuildGuard {
    private static final Set<BlockPos> OWN = ConcurrentHashMap.newKeySet();
    private static final Path FILE = Path.of("altoclef", "blockmate_built.txt");
    /** B11: was gerade gebaut wird und schon richtig steht, bleibt stehen, auch wenn er es selbst gesetzt hat. */
    private static volatile java.util.function.Predicate<BlockPos> building = pos -> false;

    static {
        load();
        EventBus.subscribe(BlockBrokenEvent.class, evt -> broken(evt.blockPos));
    }

    private BuildGuard() {
    }

    public static void placed(BlockPos pos) {
        if (OWN.add(pos.toImmutable())) save();
    }

    public static void building(java.util.function.Predicate<BlockPos> keep) {
        building = keep != null ? keep : pos -> false;
    }

    /** B11: was er selbst gesetzt hat, in diesem Quader. Das Geruest beim Bauen. */
    public static List<BlockPos> ownWithin(BlockPos from, BlockPos to) {
        List<BlockPos> inside = new ArrayList<>();
        for (BlockPos pos : OWN) {
            if (pos.getX() >= from.getX() && pos.getY() >= from.getY() && pos.getZ() >= from.getZ()
                    && pos.getX() <= to.getX() && pos.getY() <= to.getY() && pos.getZ() <= to.getZ()) inside.add(pos);
        }
        return inside;
    }

    /** B20.3: was er selbst gesetzt hat und worauf das zutrifft. */
    public static List<BlockPos> own(java.util.function.Predicate<BlockPos> wanted) {
        return OWN.stream().filter(wanted).toList();
    }

    public static void broken(BlockPos pos) {
        if (OWN.remove(pos)) save();
    }

    /** B20: hat der Bot diesen Block selbst gesetzt? */
    public static boolean isOwn(BlockPos pos) {
        return OWN.contains(pos);
    }

    /** Bretter, Glas, Tueren, Betten, Truhen. */
    static boolean human(BlockState state) {
        String id = Registries.BLOCK.getId(state.getBlock()).getPath();
        return id.endsWith("_planks") || id.equals("planks") || id.contains("glass")
                || id.endsWith("_door") || id.endsWith("_bed") || id.endsWith("chest") || id.equals("barrel")
                || id.endsWith("shulker_box"); // "chest" ohne Unterstrich: auch die normale Truhe
    }

    /** @return true, wenn der Bot diesen Block abbrechen darf. */
    public static boolean mayBreak(AltoClef mod, BlockPos pos) {
        if (building.test(pos)) return false;
        ClientWorld world = mod.getWorld();
        if (OWN.contains(pos)) { // B20.3: in seinen Truhen liegen Sachen von Spielern, die baut er nicht ab
            return Protect.mayBreak(false, false, false, true) && (world == null || !ChestGuard.isChest(world, pos));
        }
        if (world == null) return true;
        BlockState state = world.getBlockState(pos);
        boolean human = human(state);
        boolean nearby = false;
        if (!human) {
            for (int dx = -Protect.NEAR; dx <= Protect.NEAR && !nearby; dx++) {
                for (int dy = -Protect.NEAR; dy <= Protect.NEAR && !nearby; dy++) {
                    for (int dz = -Protect.NEAR; dz <= Protect.NEAR && !nearby; dz++) {
                        if (dx == 0 && dy == 0 && dz == 0) continue;
                        BlockPos near = pos.add(dx, dy, dz);
                        if (!OWN.contains(near) && human(world.getBlockState(near))) nearby = true;
                    }
                }
            }
        }
        boolean area = mod.getModSettings() != null && mod.getModSettings().isPositionExplicitlyProtected(pos);
        return Protect.mayBreak(area, human, nearby, false);
    }

    private static void load() {
        if (!Files.exists(FILE)) return;
        try {
            for (String line : Files.readAllLines(FILE)) {
                String[] parts = line.trim().split(" ");
                if (parts.length == 3) {
                    OWN.add(new BlockPos(Integer.parseInt(parts[0]), Integer.parseInt(parts[1]),
                            Integer.parseInt(parts[2])));
                }
            }
        } catch (IOException | NumberFormatException e) {
            System.out.println("[bau] Liste nicht lesbar: " + e);
        }
    }

    private static void save() {
        List<String> lines = new ArrayList<>();
        for (BlockPos pos : OWN) lines.add(pos.getX() + " " + pos.getY() + " " + pos.getZ());
        try {
            Files.createDirectories(FILE.getParent());
            Files.write(FILE, lines);
        } catch (IOException e) {
            System.out.println("[bau] Liste nicht schreibbar: " + e);
        }
    }
}
