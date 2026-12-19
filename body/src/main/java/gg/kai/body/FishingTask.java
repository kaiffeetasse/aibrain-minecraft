package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.movement.GetToBlockTask;
import adris.altoclef.tasksystem.Task;
import adris.altoclef.util.helpers.LookHelper;
import adris.altoclef.util.helpers.WorldHelper;
import java.lang.reflect.Field;
import java.util.List;
import net.minecraft.block.Blocks;
import net.minecraft.client.MinecraftClient;
import net.minecraft.entity.Entity;
import net.minecraft.entity.projectile.FishingBobberEntity;
import net.minecraft.item.Item;
import net.minecraft.item.Items;
import net.minecraft.util.Hand;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Box;
import net.minecraft.util.math.Vec3d;

/** M3.3: geht zum Wasser, wirft die Angel aus, wartet auf den Biss und holt den Fisch ein. */
public class FishingTask extends Task {
    private enum State { SEEK, WALK, CAST, WAIT, REEL, DONE }

    private static final Field CAUGHT_FISH;

    static {
        try {
            CAUGHT_FISH = FishingBobberEntity.class.getDeclaredField("caughtFish");
            CAUGHT_FISH.setAccessible(true);
        } catch (ReflectiveOperationException e) {
            throw new RuntimeException("FishingBobberEntity.caughtFish nicht gefunden", e);
        }
    }

    private final Item target;
    private final int want;
    private final String targetName;
    private State state = State.SEEK;
    private BlockPos water;
    private BlockPos stand;
    private Task move;
    private int ticks;
    private int stateTicks;
    private int resultCount;
    private BlockPos resultPos;
    private boolean done;

    public FishingTask(Item target, int want, String targetName) {
        this.target = target;
        this.want = want;
        this.targetName = targetName;
    }

    public String caughtItem() {
        return targetName;
    }

    public int caughtCount() {
        return resultCount;
    }

    public BlockPos resultPos() {
        return resultPos;
    }

    private boolean findSpot(AltoClef mod) {
        BlockPos center = mod.getPlayer().getBlockPos();
        Vec3d from = mod.getPlayer().getPos();
        double best = Double.POSITIVE_INFINITY;
        BlockPos bestWater = null;
        BlockPos bestStand = null;
        for (int dx = -12; dx <= 12; dx++) {
            for (int dy = -4; dy <= 4; dy++) {
                for (int dz = -12; dz <= 12; dz++) {
                    BlockPos pos = center.add(dx, dy, dz);
                    if (!mod.getWorld().getBlockState(pos).isOf(Blocks.WATER)) continue;
                    if (!mod.getWorld().getBlockState(pos.up()).isAir()) continue;
                    for (int[] dir : new int[][]{{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) {
                        BlockPos ground = pos.add(dir[0], 0, dir[1]);
                        if (!WorldHelper.isSolidBlock(ground)) continue;
                        BlockPos st = ground.up();
                        if (!mod.getWorld().getBlockState(st).isAir()) continue;
                        if (!mod.getWorld().getBlockState(st.up()).isAir()) continue;
                        double d = new Vec3d(st.getX() + 0.5, st.getY(), st.getZ() + 0.5).squaredDistanceTo(from);
                        if (d < best) {
                            best = d;
                            bestWater = pos.toImmutable();
                            bestStand = st.toImmutable();
                        }
                    }
                }
            }
        }
        if (bestWater == null) return false;
        water = bestWater;
        stand = bestStand;
        return true;
    }

    private FishingBobberEntity bobber(AltoClef mod) {
        Vec3d p = mod.getPlayer().getPos();
        Box box = new Box(p.add(-24, -12, -24), p.add(24, 12, 24));
        List<FishingBobberEntity> found = mod.getWorld().getEntitiesByClass(FishingBobberEntity.class, box, Entity::isAlive);
        if (found.isEmpty()) return null;
        FishingBobberEntity best = found.get(0);
        double bestD = best.squaredDistanceTo(mod.getPlayer());
        for (FishingBobberEntity b : found) {
            double d = b.squaredDistanceTo(mod.getPlayer());
            if (d < bestD) {
                bestD = d;
                best = b;
            }
        }
        return best;
    }

    private boolean isCaught(FishingBobberEntity bobber) {
        try {
            return CAUGHT_FISH.getBoolean(bobber);
        } catch (IllegalAccessException e) {
            return false;
        }
    }

    private Vec3d aim() {
        return new Vec3d(water.getX() + 0.5, water.getY() + 0.8, water.getZ() + 0.5);
    }

    private void useRod(AltoClef mod) {
        mod.getSlotHandler().forceEquipItem(Items.FISHING_ROD);
        MinecraftClient.getInstance().interactionManager.interactItem(mod.getPlayer(), Hand.MAIN_HAND);
        mod.getPlayer().swingHand(Hand.MAIN_HAND);
    }

    @Override
    protected void onStart() {
        state = State.SEEK;
        water = null;
        stand = null;
        move = null;
        ticks = 0;
        stateTicks = 0;
        resultCount = 0;
        resultPos = null;
        done = false;
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (state == State.DONE) return null;
        switch (state) {
            case SEEK -> {
                if (!findSpot(mod)) {
                    setDebugState("Suche Wasser");
                    if (++ticks > 200) {
                        done = true;
                        state = State.DONE;
                    }
                    return null;
                }
                move = new GetToBlockTask(stand);
                state = State.WALK;
                stateTicks = 0;
                return null;
            }
            case WALK -> {
                Vec3d pos = mod.getPlayer().getPos();
                double d = pos.squaredDistanceTo(stand.getX() + 0.5, stand.getY(), stand.getZ() + 0.5);
                if (d <= 1.6 * 1.6) {
                    state = State.CAST;
                    stateTicks = 0;
                    return null;
                }
                setDebugState("Gehe zum Wasser");
                stateTicks++;
                if (stateTicks > 300) {
                    ticks = 0;
                    state = State.SEEK;
                    return null;
                }
                return move;
            }
            case CAST -> {
                mod.getSlotHandler().forceEquipItem(Items.FISHING_ROD);
                LookHelper.lookAt(mod, aim());
                stateTicks++;
                if (stateTicks >= 5) {
                    useRod(mod);
                    state = State.WAIT;
                    stateTicks = 0;
                }
                return null;
            }
            case WAIT -> {
                FishingBobberEntity bobber = bobber(mod);
                if (bobber == null) {
                    if (++stateTicks > 60) {
                        state = State.CAST;
                        stateTicks = 0;
                    }
                    return null;
                }
                stateTicks = 0;
                if (isCaught(bobber)) {
                    setDebugState("Biss!");
                    state = State.REEL;
                    stateTicks = 0;
                    return null;
                }
                setDebugState("Warte auf Biss");
                return null;
            }
            case REEL -> {
                if (stateTicks == 0) {
                    setDebugState("Ziehe ein");
                    LookHelper.lookAt(mod, aim());
                    useRod(mod);
                }
                stateTicks++;
                if (stateTicks >= 8) {
                    int have = mod.getItemStorage().getItemCount(target);
                    if (have >= want) {
                        resultCount = have;
                        resultPos = mod.getPlayer().getBlockPos();
                        done = true;
                        state = State.DONE;
                        return null;
                    }
                    state = State.CAST;
                    stateTicks = 0;
                }
                return null;
            }
            default -> {
                return null;
            }
        }
    }

    @Override
    protected void onStop(Task interruptTask) {
    }

    @Override
    public boolean isFinished() {
        return done;
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof FishingTask;
    }

    @Override
    protected String toDebugString() {
        return "Go fishing";
    }
}
