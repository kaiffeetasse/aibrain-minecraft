package adris.altoclef.tasks.misc;

import adris.altoclef.AltoClef;
import adris.altoclef.tasksystem.Task;
import adris.altoclef.util.helpers.StorageHelper;
import adris.altoclef.util.slots.PlayerSlot;
import net.minecraft.screen.slot.SlotActionType;

/** U12.5: ein Ruestungsteil aus dem Ruestungsplatz in das Inventar legen. */
public class TakeOffArmorTask extends Task {
    private final PlayerSlot slot;
    private final String piece;

    public TakeOffArmorTask(PlayerSlot slot, String piece) {
        this.slot = slot;
        this.piece = piece;
    }

    @Override
    protected void onStart() {
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (StorageHelper.getItemStackInSlot(slot).isEmpty()) return null;
        if (mod.getSlotHandler().canDoSlotAction()) {
            setDebugState("Lege " + piece + " ab");
            mod.getSlotHandler().clickSlot(slot, 0, SlotActionType.QUICK_MOVE);
        }
        return null;
    }

    @Override
    public boolean isFinished() {
        return StorageHelper.getItemStackInSlot(slot).isEmpty();
    }

    @Override
    protected void onStop(Task interruptTask) {
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof TakeOffArmorTask task && task.slot.equals(slot);
    }

    @Override
    protected String toDebugString() {
        return "Take off " + piece;
    }
}
