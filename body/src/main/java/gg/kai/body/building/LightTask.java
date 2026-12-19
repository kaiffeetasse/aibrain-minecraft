package gg.kai.body.building;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.construction.PlaceBlockTask;
import adris.altoclef.tasksystem.Task;
import gg.kai.body.decide.Torches;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.block.BlockState;
import net.minecraft.block.Blocks;
import net.minecraft.util.math.BlockPos;
import net.minecraft.world.LightType;

/** B14.2: Beleuchtet die Flaeche um den Spieler. Wo es dunkel ist, setzt er Fackeln nach dem Plan aus B14.1. */
public final class LightTask extends Task {
    private static final long MAX_MS = 180_000;
    private static final int MAX_RADIUS = 40;

    private final int radius;
    private List<BlockPos> spots;
    private int index;
    private boolean started;
    private boolean finished;
    private long since;

    public LightTask(int radius) {
        this.radius = Math.max(1, Math.min(MAX_RADIUS, radius));
    }

    @Override
    protected void onStart() {
        started = false;
        finished = false;
        index = 0;
        since = System.currentTimeMillis();
    }

    private void plan(AltoClef mod) {
        started = true;
        BlockPos center = mod.getPlayer().getBlockPos();
        int width = 2 * radius + 1;
        spots = new ArrayList<>();
        for (int[] spot : Torches.place(width, width)) {
            BlockPos pos = new BlockPos(center.getX() - radius + spot[0], center.getY(), center.getZ() - radius + spot[1]);
            if (!mod.getWorld().getBlockState(pos).isAir()) continue;
            if (!mod.getWorld().getBlockState(pos.down()).isSolidBlock(mod.getWorld(), pos.down())) continue;
            spots.add(pos);
        }
        System.out.println("[licht] " + spots.size() + " Fackeln fuer Radius " + radius);
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (!started) plan(mod);
        if (finished) return null;
        if (System.currentTimeMillis() - since > MAX_MS) {
            finished = true;
            return null;
        }
        while (spots != null && index < spots.size()) {
            BlockPos pos = spots.get(index);
            BlockState state = mod.getWorld().getBlockState(pos);
            if (state.isOf(Blocks.TORCH) || state.isOf(Blocks.WALL_TORCH)) {
                index++;
                continue;
            }
            if (mod.getWorld().getLightLevel(LightType.BLOCK, pos) > 0) {
                index++;
                continue;
            }
            setDebugState("Fackel nach " + pos.toShortString());
            return new PlaceBlockTask(pos, Blocks.TORCH);
        }
        finished = true;
        return null;
    }

    @Override
    protected void onStop(Task interruptTask) {
    }

    @Override
    public boolean isFinished() {
        return finished;
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof LightTask task && task.radius == radius;
    }

    @Override
    protected String toDebugString() {
        return "Beleuchtet Radius " + radius;
    }
}
