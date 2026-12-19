package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.InteractWithBlockTask;
import adris.altoclef.tasksystem.Task;
import adris.altoclef.util.helpers.StorageHelper;
import net.minecraft.block.Blocks;
import net.minecraft.client.MinecraftClient;
import net.minecraft.component.DataComponentTypes;
import net.minecraft.component.type.PotionContentsComponent;
import net.minecraft.item.Item;
import net.minecraft.item.ItemStack;
import net.minecraft.item.Items;
import net.minecraft.potion.Potion;
import net.minecraft.potion.Potions;
import net.minecraft.registry.entry.RegistryEntry;
import net.minecraft.screen.BrewingStandScreenHandler;
import net.minecraft.screen.slot.SlotActionType;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Vec3d;

/** M8.4: braut am naechsten Braustand einen Heiltrank. */
public class BrewTask extends Task {
    private enum State { SEEK, INTERACT, RUN, DONE }

    private State state = State.SEEK;
    private BlockPos stand;
    private Task interact;
    private int ticks;
    private int stateTicks;
    private int phase;
    private int resultCount;
    private BlockPos resultPos;
    private boolean done;

    public String brewedItem() {
        return "healing_potion";
    }

    public int brewedCount() {
        return resultCount;
    }

    public BlockPos resultPos() {
        return resultPos;
    }

    private BlockPos findStand(AltoClef mod) {
        BlockPos center = mod.getPlayer().getBlockPos();
        Vec3d from = mod.getPlayer().getPos();
        BlockPos best = null;
        double bestDist = Double.POSITIVE_INFINITY;
        for (int dx = -12; dx <= 12; dx++) {
            for (int dy = -4; dy <= 4; dy++) {
                for (int dz = -12; dz <= 12; dz++) {
                    BlockPos pos = center.add(dx, dy, dz);
                    if (!mod.getWorld().getBlockState(pos).isOf(Blocks.BREWING_STAND)) continue;
                    double d = new Vec3d(pos.getX() + 0.5, pos.getY() + 0.5, pos.getZ() + 0.5).squaredDistanceTo(from);
                    if (d < bestDist) {
                        bestDist = d;
                        best = pos.toImmutable();
                    }
                }
            }
        }
        return best;
    }

    private int findSlot(BrewingStandScreenHandler handler, Item what, int from) {
        for (int i = from; i < handler.slots.size(); i++) {
            if (handler.getSlot(i).getStack().isOf(what)) return i;
        }
        return -1;
    }

    private boolean hasPotion(ItemStack stack, RegistryEntry<Potion> potion) {
        if (!stack.isOf(Items.POTION)) return false;
        PotionContentsComponent contents = stack.get(DataComponentTypes.POTION_CONTENTS);
        return contents != null && contents.matches(potion);
    }

    private boolean bottlesAre(BrewingStandScreenHandler handler, RegistryEntry<Potion> potion) {
        int found = 0;
        for (int i = 0; i < 3; i++) {
            ItemStack stack = handler.getSlot(i).getStack();
            if (stack.isEmpty()) continue;
            if (!hasPotion(stack, potion)) return false;
            found++;
        }
        return found > 0;
    }

    private void click(AltoClef mod, BrewingStandScreenHandler handler, int slot, SlotActionType type) {
        mod.getController().clickSlot(handler.syncId, slot, 0, type, mod.getPlayer());
    }

    private int healingInInventory(BrewingStandScreenHandler handler, ItemStack[] none) {
        int found = 0;
        for (int i = 5; i < handler.slots.size(); i++) {
            ItemStack stack = handler.getSlot(i).getStack();
            if (hasPotion(stack, Potions.HEALING) || hasPotion(stack, Potions.STRONG_HEALING)) {
                found += stack.getCount();
            }
        }
        return found;
    }

    private void close() {
        if (MinecraftClient.getInstance().player != null
                && MinecraftClient.getInstance().player.currentScreenHandler instanceof BrewingStandScreenHandler) {
            StorageHelper.closeScreen();
        }
    }

    @Override
    protected void onStart() {
        state = State.SEEK;
        stand = null;
        interact = null;
        ticks = 0;
        stateTicks = 0;
        phase = 0;
        resultCount = 0;
        resultPos = null;
        done = false;
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (state == State.DONE) return null;
        if (state == State.SEEK) {
            stand = findStand(mod);
            if (stand == null) {
                setDebugState("Suche Braustand");
                if (++ticks > 200) {
                    done = true;
                    state = State.DONE;
                }
                return null;
            }
            interact = new InteractWithBlockTask(stand);
            state = State.INTERACT;
            stateTicks = 0;
            return null;
        }
        if (state == State.INTERACT) {
            if (mod.getPlayer().currentScreenHandler instanceof BrewingStandScreenHandler) {
                setDebugState("Braue");
                state = State.RUN;
                phase = 0;
                stateTicks = 0;
                return null;
            }
            if (++stateTicks > 200) {
                done = true;
                state = State.DONE;
                return null;
            }
            return interact;
        }
        if (!(mod.getPlayer().currentScreenHandler instanceof BrewingStandScreenHandler handler)) {
            close();
            done = true;
            state = State.DONE;
            return null;
        }
        stateTicks++;
        switch (phase) {
            case 0 -> {
                if (stateTicks >= 5) {
                    int slot = -1;
                    for (int i = 5; i < handler.slots.size(); i++) {
                        if (hasPotion(handler.getSlot(i).getStack(), Potions.WATER)) {
                            slot = i;
                            break;
                        }
                    }
                    if (slot < 0) {
                        close();
                        done = true;
                        state = State.DONE;
                        return null;
                    }
                    click(mod, handler, slot, SlotActionType.QUICK_MOVE);
                    phase = 1;
                    stateTicks = 0;
                }
            }
            case 1 -> {
                if (stateTicks >= 5) {
                    int slot = findSlot(handler, Items.BLAZE_POWDER, 5);
                    if (slot >= 0) click(mod, handler, slot, SlotActionType.QUICK_MOVE);
                    phase = 2;
                    stateTicks = 0;
                }
            }
            case 2 -> {
                if (stateTicks >= 5) {
                    int slot = findSlot(handler, Items.NETHER_WART, 5);
                    if (slot >= 0) click(mod, handler, slot, SlotActionType.QUICK_MOVE);
                    phase = 3;
                    stateTicks = 0;
                }
            }
            case 3 -> {
                if (stateTicks >= 10 && bottlesAre(handler, Potions.AWKWARD)) {
                    int slot = findSlot(handler, Items.GLISTERING_MELON_SLICE, 5);
                    if (slot < 0) {
                        close();
                        done = true;
                        state = State.DONE;
                        return null;
                    }
                    click(mod, handler, slot, SlotActionType.QUICK_MOVE);
                    phase = 4;
                    stateTicks = 0;
                } else if (stateTicks > 600) {
                    close();
                    done = true;
                    state = State.DONE;
                }
            }
            case 4 -> {
                if (stateTicks >= 10 && (bottlesAre(handler, Potions.HEALING) || bottlesAre(handler, Potions.STRONG_HEALING))) {
                    int count = healingInInventory(handler, null);
                    resultCount = count;
                    resultPos = stand;
                    phase = 5;
                    stateTicks = 0;
                } else if (stateTicks > 600) {
                    close();
                    done = true;
                    state = State.DONE;
                }
            }
            case 5 -> {
                if (stateTicks >= 5) {
                    for (int i = 0; i < 5; i++) {
                        if (!handler.getSlot(i).getStack().isEmpty()) click(mod, handler, i, SlotActionType.QUICK_MOVE);
                    }
                    phase = 6;
                    stateTicks = 0;
                }
            }
            case 6 -> {
                if (stateTicks >= 10) {
                    int found = healingInInventory(handler, null);
                    if (found > 0) {
                        resultCount = found;
                        resultPos = stand;
                    } else {
                        resultCount = 0;
                    }
                    close();
                    done = true;
                    state = State.DONE;
                }
            }
            default -> {
            }
        }
        return null;
    }

    @Override
    protected void onStop(Task interruptTask) {
        close();
    }

    @Override
    public boolean isFinished() {
        return done;
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof BrewTask;
    }

    @Override
    protected String toDebugString() {
        return "Brew healing potion";
    }
}
