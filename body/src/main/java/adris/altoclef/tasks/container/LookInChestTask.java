package adris.altoclef.tasks.container;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.InteractWithBlockTask;
import adris.altoclef.tasksystem.Task;
import adris.altoclef.trackers.storage.ContainerType;
import adris.altoclef.util.helpers.StorageHelper;
import java.util.LinkedHashMap;
import java.util.Map;
import net.minecraft.item.ItemStack;
import net.minecraft.registry.Registries;
import net.minecraft.screen.ScreenHandler;
import net.minecraft.util.math.BlockPos;

/** B9.3: eine Truhe oeffnen, den Inhalt ablesen und wieder schliessen. */
public class LookInChestTask extends Task {
    private final BlockPos pos;
    private final Map<String, Integer> items = new LinkedHashMap<>();
    private boolean read;
    private int ticks;

    public LookInChestTask(BlockPos pos) {
        this.pos = pos;
    }

    public Map<String, Integer> items() {
        return items;
    }

    @Override
    protected void onStart() {
        items.clear();
        read = false;
        ticks = 0;
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (ContainerType.screenHandlerMatches(ContainerType.CHEST)) {
            ScreenHandler handler = mod.getPlayer().currentScreenHandler;
            if (handler.getRevision() == 0) return null;
            int containerSlots = handler.slots.size() - 36;
            for (int i = 0; i < containerSlots; i++) {
                ItemStack stack = handler.slots.get(i).getStack();
                if (stack.isEmpty()) continue;
                String id = Registries.ITEM.getId(stack.getItem()).getPath();
                items.merge(id, stack.getCount(), Integer::sum);
            }
            read = true;
            StorageHelper.closeScreen();
            return null;
        }
        if (read) return null;
        if (++ticks > 300) return null;
        setDebugState("Oeffne Truhe " + pos.toShortString());
        return new InteractWithBlockTask(pos);
    }

    @Override
    protected void onStop(Task interruptTask) {
        if (ContainerType.screenHandlerMatches(ContainerType.CHEST)) StorageHelper.closeScreen();
    }

    @Override
    public boolean isFinished() {
        return read;
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof LookInChestTask task && task.pos.equals(pos);
    }

    @Override
    protected String toDebugString() {
        return "Look in chest " + pos.toShortString();
    }
}
