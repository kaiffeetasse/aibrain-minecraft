package adris.altoclef.tasks.misc;

import adris.altoclef.AltoClef;
import adris.altoclef.tasksystem.Task;
import baritone.api.utils.input.Input;
import net.minecraft.entity.player.PlayerEntity;

/** B2.4: einmal springen und wieder landen. */
public class JumpTask extends Task {
    private boolean jumped;
    private int ticks;

    public boolean jumped() {
        return jumped;
    }

    @Override
    protected void onStart() {
        jumped = false;
        ticks = 0;
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        PlayerEntity player = mod.getPlayer();
        ticks++;
        if (!jumped) {
            mod.getInputControls().hold(Input.JUMP);
            if (!player.isOnGround() || player.getVelocity().y > 0.05) {
                jumped = true;
            }
        } else {
            mod.getInputControls().release(Input.JUMP);
        }
        return null;
    }

    @Override
    protected void onStop(Task interruptTask) {
        AltoClef.getInstance().getInputControls().release(Input.JUMP);
    }

    @Override
    public boolean isFinished() {
        if (ticks > 60) {
            AltoClef.getInstance().getInputControls().release(Input.JUMP);
            return true;
        }
        return jumped && AltoClef.getInstance().getPlayer().isOnGround() && ticks > 2;
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof JumpTask;
    }

    @Override
    protected String toDebugString() {
        return "Jump";
    }
}
