package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.construction.DestroyBlockTask;
import adris.altoclef.tasks.movement.RunAwayFromHostilesTask;
import adris.altoclef.tasksystem.Task;
import adris.altoclef.util.helpers.LookHelper;
import adris.altoclef.util.helpers.StorageHelper;
import adris.altoclef.util.slots.Slot;
import gg.kai.body.decide.Retreat;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import net.minecraft.block.BlockState;
import net.minecraft.entity.LivingEntity;
import net.minecraft.item.BlockItem;
import net.minecraft.item.Item;
import net.minecraft.item.ItemStack;
import net.minecraft.util.ActionResult;
import net.minecraft.util.Hand;
import net.minecraft.util.hit.BlockHitResult;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Direction;
import net.minecraft.util.math.Vec3d;

/** U2.2: erst weg von den Gegnern, dann einmauern, heilen und wieder heraus. */
public class RetreatTask extends Task {
    private enum Phase { FLEE, WALL, HEAL, OUT, DONE }

    private static final double SAFE = 16;      // so weit weg, dass Zeit zum Mauern bleibt
    private static final float HEALED = 12;     // ueber LOW (10), mit Abstand
    private static final long MAX_MS = 150_000;
    private static final int WALL_BLOCKS = 8;   // vier Seiten, zwei hoch

    private Phase phase = Phase.FLEE;
    private final List<BlockPos> wall = new ArrayList<>();
    private final Set<BlockPos> blocked = new HashSet<>();
    private BlockPos center;
    private BlockPos lastAir;
    private int airTries;
    private long since;
    private long healSince;
    private long nextTry;
    private boolean finished;

    @Override
    protected void onStart() {
        if (since == 0) since = System.currentTimeMillis();
    }

    private static double nearest(AltoClef mod) {
        double best = Double.MAX_VALUE;
        for (LivingEntity mob : mod.getEntityTracker().getHostiles()) {
            if (mob == null || !mob.isAlive()) continue;
            best = Math.min(best, mob.squaredDistanceTo(mod.getPlayer()));
        }
        return best;
    }

    private void computeWall(AltoClef mod) {
        wall.clear();
        center = mod.getPlayer().getBlockPos();
        for (int[] d : new int[][]{{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) {
            for (int dy = 0; dy <= 1; dy++) {
                BlockPos pos = center.add(d[0], dy, d[1]);
                if (mod.getWorld().getBlockState(pos).isAir()) wall.add(pos);
            }
        }
    }

    /** Einen Block direkt neben den Spieler setzen, ohne dass er dafuer laeuft. */
    private boolean placeAt(AltoClef mod, BlockPos pos) {
        Optional<Slot> slot = StorageHelper.getSlotWithThrowawayBlock(mod, true);
        if (slot.isEmpty()) return false;
        ItemStack stack = StorageHelper.getItemStackInSlot(slot.get());
        if (!(stack.getItem() instanceof BlockItem)) return false;
        Item item = stack.getItem();
        mod.getSlotHandler().forceEquipItem(new Item[]{item}, true);
        Direction side = null;
        for (Direction d : new Direction[]{Direction.DOWN, Direction.NORTH, Direction.SOUTH,
                Direction.WEST, Direction.EAST, Direction.UP}) {
            BlockPos neighbour = pos.offset(d);
            if (mod.getWorld().getBlockState(neighbour).isSolidBlock(mod.getWorld(), neighbour)) {
                side = d;
                break;
            }
        }
        if (side == null) return false;
        BlockPos neighbour = pos.offset(side);
        Vec3d hitPos = Vec3d.ofCenter(pos).add(side.getOffsetX() * 0.5, side.getOffsetY() * 0.5, side.getOffsetZ() * 0.5);
        LookHelper.lookAt(mod, hitPos);
        BlockHitResult hit = new BlockHitResult(hitPos, side.getOpposite(), neighbour, false);
        ActionResult result = mod.getController().interactBlock(mod.getPlayer(), Hand.MAIN_HAND, hit);
        if (result.shouldSwingHand()) mod.getPlayer().swingHand(Hand.MAIN_HAND);
        return true;
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (finished) return null;
        if (System.currentTimeMillis() - since > MAX_MS) {
            finished = true;
            return null;
        }
        return switch (phase) {
            case FLEE -> {
                boolean canWall = StorageHelper.getNumberOfThrowawayBlocks(mod) >= WALL_BLOCKS;
                if (!canWall && mod.getPlayer().getHealth() > Retreat.LOW) {
                    finished = true;
                    yield null;
                }
                if (canWall && nearest(mod) > SAFE * SAFE) {
                    // In die Mitte des Blocks ruecken, sonst haengt die Wand am eigenen Koerper.
                    BlockPos c = mod.getPlayer().getBlockPos();
                    mod.getPlayer().setVelocity(Vec3d.ZERO);
                    mod.getPlayer().setPosition(c.getX() + 0.5, mod.getPlayer().getY(), c.getZ() + 0.5);
                    computeWall(mod);
                    blocked.clear();
                    lastAir = null;
                    airTries = 0;
                    healSince = System.currentTimeMillis();
                    nextTry = 0;
                    phase = wall.isEmpty() ? Phase.HEAL : Phase.WALL;
                    yield null;
                }
                setDebugState("Weg von den Gegnern");
                yield new RunAwayFromHostilesTask(SAFE + 8, true);
            }
            case WALL -> {
                if (!mod.getPlayer().getBlockPos().equals(center)) computeWall(mod);
                BlockPos air = null;
                for (BlockPos pos : wall) {
                    if (!blocked.contains(pos) && mod.getWorld().getBlockState(pos).isAir()) {
                        air = pos;
                        break;
                    }
                }
                if (air == null) {
                    phase = Phase.HEAL;
                    healSince = System.currentTimeMillis();
                    yield null;
                }
                if (!air.equals(lastAir)) {
                    lastAir = air;
                    airTries = 0;
                }
                if (System.currentTimeMillis() >= nextTry) {
                    airTries++;
                    if (airTries > 6 || !placeAt(mod, air)) {
                        blocked.add(air);
                        lastAir = null;
                        yield null;
                    }
                    nextTry = System.currentTimeMillis() + 250;
                }
                setDebugState("Mauere " + air.toShortString());
                yield null;
            }
            case HEAL -> {
                float health = mod.getPlayer().getHealth();
                if (health >= HEALED || System.currentTimeMillis() - healSince > 60_000) {
                    phase = Phase.OUT;
                }
                setDebugState("Heilen, Leben " + health);
                yield null;
            }
            case OUT -> {
                for (BlockPos pos : wall) {
                    BlockState state = mod.getWorld().getBlockState(pos);
                    if (!state.isAir() && state.isSolidBlock(mod.getWorld(), pos)) {
                        if (!BuildGuard.mayBreak(mod, pos)) continue;
                        yield new DestroyBlockTask(pos);
                    }
                }
                phase = Phase.DONE;
                finished = true;
                yield null;
            }
            case DONE -> null;
        };
    }

    @Override
    protected void onStop(Task interruptTask) {
    }

    @Override
    public boolean isFinished() {
        return finished;
    }

    /** Hinter der Mauer: jetzt darf er in Ruhe essen und heilen. */
    public boolean isWalled() {
        return phase == Phase.HEAL;
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof RetreatTask;
    }

    @Override
    protected String toDebugString() {
        return "Einmauern und heilen";
    }
}
