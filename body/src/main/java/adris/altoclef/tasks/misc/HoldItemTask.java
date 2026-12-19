package adris.altoclef.tasks.misc;

import adris.altoclef.AltoClef;
import adris.altoclef.tasksystem.Task;
import adris.altoclef.util.ItemTarget;
import adris.altoclef.util.helpers.StorageHelper;
import adris.altoclef.util.slots.PlayerSlot;

/** U12.5: ein Stueck in die Haupthand nehmen, bis es ausgewaehlt ist. */
public class HoldItemTask extends Task {
    private final ItemTarget target;

    public HoldItemTask(ItemTarget target) {
        this.target = target;
    }

    @Override
    protected void onStart() {
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (isFinished()) return null;
        setDebugState("Halte " + target);
        mod.getSlotHandler().forceEquipItem(target, true);
        return null;
    }

    @Override
    public boolean isFinished() {
        return target.matches(StorageHelper.getItemStackInSlot(PlayerSlot.getEquipSlot()).getItem());
    }

    @Override
    protected void onStop(Task interruptTask) {
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof HoldItemTask task && task.target.equals(target);
    }

    @Override
    protected String toDebugString() {
        return "Hold " + target;
    }
}
