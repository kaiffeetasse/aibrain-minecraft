package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.tasksystem.Task;
import baritone.api.utils.input.Input;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.block.Blocks;
import net.minecraft.client.MinecraftClient;
import net.minecraft.item.Items;
import net.minecraft.util.Hand;
import net.minecraft.util.hit.BlockHitResult;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Direction;
import net.minecraft.util.math.Vec3d;

/** B10.3: baut einen Netherportalrahmen aus Obsidian und entzuendet ihn. */
public class PortalBuildTask extends Task {
    private final BlockPos origin; // untere innere Ecke des Portals
    private final List<BlockPos> frame = new ArrayList<>();
    private BuildShapeTask build;
    private boolean walkingOff;
    private BlockPos portalPos;
    private boolean done;
    private int igniteTicks;
    private Integer fallHeight;

    public PortalBuildTask(BlockPos origin) {
        this.origin = origin;
    }

    public BlockPos portalPos() {
        return portalPos;
    }

    @Override
    protected void onStart() {
        AltoClef mod = AltoClef.getInstance();
        frame.clear();
        int x = origin.getX(), y = origin.getY(), z = origin.getZ();
        // Erst der Boden, dann die Seiten von unten nach oben, zuletzt der Sturz.
        for (int dz = -1; dz <= 2; dz++) frame.add(new BlockPos(x, y - 1, z + dz));
        for (int dy = 0; dy <= 2; dy++) {
            frame.add(new BlockPos(x, y + dy, z - 1));
            frame.add(new BlockPos(x, y + dy, z + 2));
        }
        for (int dz = -1; dz <= 2; dz++) frame.add(new BlockPos(x, y + 3, z + dz));
        fallHeight = mod.getClientBaritoneSettings().maxFallHeightNoWater.value;
        mod.getClientBaritoneSettings().maxFallHeightNoWater.value = Math.max(fallHeight, 6);
        build = new BuildShapeTask(frame, Blocks.OBSIDIAN, Items.OBSIDIAN);
        walkingOff = false;
        portalPos = null;
        done = false;
        igniteTicks = 0;
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (done) return null;
        if (!build.isFinished()) {
            setDebugState("Baue Portalrahmen");
            return build;
        }
        for (int dy = 0; dy <= 2; dy++) {
            BlockPos inner = origin.up(dy);
            if (mod.getWorld().getBlockState(inner).isOf(Blocks.NETHER_PORTAL)) {
                portalPos = inner.toImmutable();
                done = true;
                return null;
            }
        }
        if (++igniteTicks > 800) {
            done = true;
            return null;
        }
        if (mod.getPlayer().getBlockPos().getY() > origin.getY()) {
            // Nach dem Dach zuerst wieder auf den Boden steigen.
            mod.getPlayer().setYaw(-90f);
            mod.getInputControls().hold(Input.MOVE_FORWARD);
            walkingOff = true;
            setDebugState("Steige runter " + mod.getPlayer().getBlockPos().toShortString());
            return null;
        }
        if (walkingOff) {
            mod.getInputControls().release(Input.MOVE_FORWARD);
            walkingOff = false;
        }
        BlockPos bottom = origin.down();
        Vec3d goal = new Vec3d(bottom.getX() + 0.5, bottom.getY() + 1.0, bottom.getZ() + 0.5);
        mod.getSlotHandler().forceEquipItem(Items.FLINT_AND_STEEL);
        if (igniteTicks % 5 == 0) {
            setDebugState("Entzuende Portal");
            BlockHitResult hit = new BlockHitResult(goal, Direction.UP, bottom, false);
            MinecraftClient.getInstance().interactionManager.interactBlock(mod.getPlayer(), Hand.MAIN_HAND, hit);
            mod.getPlayer().swingHand(Hand.MAIN_HAND);
        }
        return null;
    }

    @Override
    protected void onStop(Task interruptTask) {
        if (walkingOff) {
            AltoClef.getInstance().getInputControls().release(Input.MOVE_FORWARD);
            walkingOff = false;
        }
        if (fallHeight != null) {
            AltoClef.getInstance().getClientBaritoneSettings().maxFallHeightNoWater.value = fallHeight;
            fallHeight = null;
        }
    }

    @Override
    public boolean isFinished() {
        return done;
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof PortalBuildTask task && task.origin.equals(origin);
    }

    @Override
    protected String toDebugString() {
        return "Build nether portal";
    }
}
