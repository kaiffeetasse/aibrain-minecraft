package gg.kai.body;

import adris.altoclef.AltoClef;
import gg.kai.body.decide.Chests;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import net.minecraft.block.BarrelBlock;
import net.minecraft.block.Block;
import net.minecraft.block.ChestBlock;
import net.minecraft.client.world.ClientWorld;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Direction;

/**
 * B20: Fremde Truhen bleiben zu. Freigegebene stehen in einer Datei und ueberleben einen Neustart.
 */
public final class ChestGuard {
    private static final Set<BlockPos> RELEASED = ConcurrentHashMap.newKeySet();
    private static final Path FILE = Path.of("altoclef", "blockmate_chests.txt");
    /** So weit um eine Stelle sucht er nach der gemeinten Truhe. */
    public static final int SEARCH = 6;

    static {
        load();
    }

    private ChestGuard() {
    }

    public static boolean isChest(ClientWorld world, BlockPos pos) {
        Block block = world.getBlockState(pos).getBlock();
        return block instanceof ChestBlock || block instanceof BarrelBlock;
    }

    /** Die Truhe, die der Stelle am naechsten ist. */
    public static Optional<BlockPos> nearest(AltoClef mod, BlockPos around) {
        ClientWorld world = mod.getWorld();
        BlockPos best = null;
        for (BlockPos pos : BlockPos.iterate(around.add(-SEARCH, -SEARCH, -SEARCH), around.add(SEARCH, SEARCH, SEARCH))) {
            if (isChest(world, pos) && (best == null || pos.getSquaredDistance(around) < best.getSquaredDistance(around))) {
                best = pos.toImmutable();
            }
        }
        return Optional.ofNullable(best);
    }

    /** Freigeben oder wieder sperren, die zweite Haelfte einer grossen Truhe gleich mit. */
    public static void release(AltoClef mod, BlockPos pos, boolean released) {
        List<BlockPos> halves = new ArrayList<>(List.of(pos.toImmutable()));
        for (Direction side : Direction.Type.HORIZONTAL) {
            BlockPos next = pos.offset(side);
            if (mod.getWorld() != null && mod.getWorld().getBlockState(next).getBlock() instanceof ChestBlock
                    && mod.getWorld().getBlockState(pos).getBlock() instanceof ChestBlock) halves.add(next.toImmutable());
        }
        boolean changed = released ? RELEASED.addAll(halves) : RELEASED.removeAll(halves);
        if (changed) save();
    }

    /** B20.3: wo er selbst eine Truhe gesetzt hat oder eine freigegeben ist. Nur geladene Stellen. */
    public static List<BlockPos> ours(AltoClef mod) {
        List<BlockPos> found = new ArrayList<>(BuildGuard.own(pos -> isChest(mod.getWorld(), pos)));
        for (BlockPos pos : RELEASED) if (isChest(mod.getWorld(), pos) && !found.contains(pos)) found.add(pos);
        return found;
    }

    public static boolean isReleased(BlockPos pos) {
        return RELEASED.contains(pos);
    }

    /** @param looting Pluendern im Drachen-Run statt Wunsch eines Spielers */
    public static boolean mayOpen(AltoClef mod, BlockPos pos, boolean looting) {
        ClientWorld world = mod.getWorld();
        boolean nearby = false;
        if (world != null) {
            for (BlockPos near : BlockPos.iterate(pos.add(-Chests.NEAR, -Chests.NEAR, -Chests.NEAR),
                    pos.add(Chests.NEAR, Chests.NEAR, Chests.NEAR))) {
                if (!BuildGuard.isOwn(near) && !isChest(world, near) && BuildGuard.human(world.getBlockState(near))) {
                    nearby = true;
                    break;
                }
            }
        }
        boolean area = mod.getModSettings() != null && mod.getModSettings().isPositionExplicitlyProtected(pos);
        return Chests.mayOpen(BuildGuard.isOwn(pos), isReleased(pos), area, nearby, looting);
    }

    private static void load() {
        if (!Files.exists(FILE)) return;
        try {
            for (String line : Files.readAllLines(FILE)) {
                String[] parts = line.trim().split(" ");
                if (parts.length == 3) {
                    RELEASED.add(new BlockPos(Integer.parseInt(parts[0]), Integer.parseInt(parts[1]),
                            Integer.parseInt(parts[2])));
                }
            }
        } catch (IOException | NumberFormatException e) {
            System.out.println("[truhen] Liste nicht lesbar: " + e);
        }
    }

    private static void save() {
        List<String> lines = new ArrayList<>();
        for (BlockPos pos : RELEASED) lines.add(pos.getX() + " " + pos.getY() + " " + pos.getZ());
        try {
            Files.createDirectories(FILE.getParent());
            Files.write(FILE, lines);
        } catch (IOException e) {
            System.out.println("[truhen] Liste nicht schreibbar: " + e);
        }
    }
}
