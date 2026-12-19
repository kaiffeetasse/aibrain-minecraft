package adris.altoclef.tasks.container;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.InteractWithBlockTask;
import adris.altoclef.tasksystem.Task;
import adris.altoclef.trackers.storage.ContainerType;
import adris.altoclef.util.helpers.StorageHelper;
import adris.altoclef.util.slots.ChestSlot;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.item.ItemStack;
import net.minecraft.registry.Registries;
import net.minecraft.screen.GenericContainerScreenHandler;
import net.minecraft.screen.ScreenHandler;
import net.minecraft.screen.slot.SlotActionType;
import net.minecraft.util.math.BlockPos;

/** B8.3: gleiche Stapel in einer Truhe zusammenlegen, bis jeder Gegenstand in einem Fach liegt. */
public class SortInChestTask extends Task {
    private final BlockPos pos;
    private final Map<String, Integer> items = new LinkedHashMap<>();
    private boolean done;
    private int ticks;
    private int pending = -1;
    private int settle;

    public SortInChestTask(BlockPos pos) {
        this.pos = pos;
    }

    public Map<String, Integer> items() {
        return items;
    }

    private static List<ItemStack> stacks(ScreenHandler handler) {
        List<ItemStack> result = new ArrayList<>();
        int containerSlots = handler.slots.size() - 36;
        for (int i = 0; i < containerSlots; i++) result.add(handler.slots.get(i).getStack());
        return result;
    }

    @Override
    protected void onStart() {
        items.clear();
        done = false;
        ticks = 0;
        pending = -1;
        settle = 0;
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (done) return null;
        if (!ContainerType.screenHandlerMatches(ContainerType.CHEST)) {
            if (++ticks > 300) return null;
            setDebugState("Oeffne Truhe " + pos.toShortString());
            return new InteractWithBlockTask(pos);
        }
        ScreenHandler handler = mod.getPlayer().currentScreenHandler;
        if (handler.getRevision() == 0) return null;
        boolean big = handler instanceof GenericContainerScreenHandler screen && screen.getRows() == 6;
        if (pending >= 0) {
            if (mod.getSlotHandler().canDoSlotAction()) {
                mod.getSlotHandler().clickSlot(new ChestSlot(pending, big), 0, SlotActionType.PICKUP);
                pending = -1;
                settle = 2;
            }
            return null;
        }
        if (settle > 0) {
            settle--;
            return null;
        }
        List<ItemStack> now = stacks(handler);
        int from = -1, to = -1;
        outer:
        for (int i = 0; i < now.size(); i++) {
            ItemStack a = now.get(i);
            if (a.isEmpty()) continue;
            for (int j = 0; j < now.size(); j++) {
                if (i == j) continue;
                ItemStack b = now.get(j);
                if (b.isEmpty() || !ItemStack.areItemsAndComponentsEqual(a, b)) continue;
                if (a.getCount() + b.getCount() <= a.getMaxCount()) {
                    from = Math.max(i, j);
                    to = Math.min(i, j);
                    break outer;
                }
            }
        }
        if (from >= 0) {
            if (mod.getSlotHandler().canDoSlotAction()) {
                mod.getSlotHandler().clickSlot(new ChestSlot(from, big), 0, SlotActionType.PICKUP);
                pending = to;
            }
            return null;
        }
        for (ItemStack stack : now) {
            if (stack.isEmpty()) continue;
            String id = Registries.ITEM.getId(stack.getItem()).getPath();
            items.merge(id, stack.getCount(), Integer::sum);
        }
        setDebugState("Fertig sortiert");
        StorageHelper.closeScreen();
        done = true;
        return null;
    }

    @Override
    protected void onStop(Task interruptTask) {
        if (ContainerType.screenHandlerMatches(ContainerType.CHEST)) StorageHelper.closeScreen();
    }

    @Override
    public boolean isFinished() {
        return done;
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof SortInChestTask task && task.pos.equals(pos);
    }

    @Override
    protected String toDebugString() {
        return "Sort chest " + pos.toShortString();
    }
}
