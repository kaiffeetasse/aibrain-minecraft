package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.tasksystem.Task;
import adris.altoclef.util.helpers.LookHelper;
import baritone.api.utils.Rotation;
import baritone.api.utils.input.Input;
import gg.kai.body.decide.Bow;
import net.minecraft.item.Items;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Vec3d;

/** M1: mit dem Bogen auf einen Zielblock schiessen. */
public class ShootTargetTask extends Task {
    private static final int AIM_TICKS = 2;
    private static final int FINISH_TICKS = 5;

    private final BlockPos target;
    private boolean drawing;
    private boolean shot;
    private boolean failed;
    private int aimTicks;
    private int finishTicks;

    public ShootTargetTask(BlockPos target) {
        this.target = target;
    }

    @Override
    protected void onStart() {
        drawing = false;
        shot = false;
        failed = false;
        aimTicks = 0;
        finishTicks = 0;
    }

    private Rotation aim(AltoClef mod) {
        Vec3d eye = mod.getPlayer().getEyePos();
        double dx = target.getX() + 0.5 - eye.x;
        double dz = target.getZ() + 0.5 - eye.z;
        double distance = Math.sqrt(dx * dx + dz * dz);
        double angle = Bow.pitch(distance, target.getY() + 0.5 - eye.y);
        if (Double.isNaN(angle)) return null;
        float yaw = (float) (Math.toDegrees(Math.atan2(dz, dx)) - 90);
        return new Rotation(yaw, (float) -angle);
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (mod.getPlayer() == null) return null;
        if (shot) {
            finishTicks++;
            return null;
        }
        if (!mod.getItemStorage().hasItem(Items.BOW) || !mod.getItemStorage().hasItem(Items.ARROW)) {
            mod.logWarning("Kein Bogen oder keine Pfeile");
            failed = true;
            return null;
        }
        Rotation look = aim(mod);
        if (look == null) {
            mod.logWarning("Ziel ist ausser Reichweite");
            failed = true;
            return null;
        }
        LookHelper.lookAt(look);
        if (!mod.getSlotHandler().forceEquipItem(Items.BOW)) return null;
        if (aimTicks < AIM_TICKS) {
            aimTicks++;
            setDebugState("ziele");
            return null;
        }
        if (!drawing) {
            mod.getInputControls().hold(Input.CLICK_RIGHT);
            drawing = true;
            setDebugState("spanne");
            return null;
        }
        if (mod.getPlayer().getItemUseTime() > 20 && mod.getPlayer().getActiveItem().getItem() == Items.BOW) {
            mod.getInputControls().release(Input.CLICK_RIGHT);
            drawing = false;
            shot = true;
            setDebugState("Pfeil abgeschossen");
        }
        return null;
    }

    @Override
    protected void onStop(Task interruptTask) {
        if (drawing) AltoClef.getInstance().getInputControls().release(Input.CLICK_RIGHT);
    }

    @Override
    public boolean isFinished() {
        return failed || (shot && finishTicks >= FINISH_TICKS);
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof ShootTargetTask task && task.target.equals(target);
    }

    @Override
    protected String toDebugString() {
        return "ShootTarget " + target.toShortString();
    }
}
