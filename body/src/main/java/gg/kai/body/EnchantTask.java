package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.InteractWithBlockTask;
import adris.altoclef.tasksystem.Task;
import adris.altoclef.util.helpers.StorageHelper;
import net.minecraft.block.Blocks;
import net.minecraft.client.MinecraftClient;
import net.minecraft.item.Item;
import net.minecraft.item.ItemStack;
import net.minecraft.item.Items;
import net.minecraft.registry.Registries;
import net.minecraft.screen.EnchantmentScreenHandler;
import net.minecraft.screen.slot.SlotActionType;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Vec3d;

/** M6.4: geht zum Zaubertisch, legt Gegenstand und Lapis ein, verzaubert und nimmt alles wieder mit. */
public class EnchantTask extends Task {
    private enum State { SEEK, INTERACT, RUN, DONE }

    private final Item item;
    private final String itemName;
    private State state = State.SEEK;
    private BlockPos table;
    private Task interact;
    private int ticks;
    private int stateTicks;
    private int phase;
    private int resultCount;
    private BlockPos resultPos;
    private boolean done;

    public EnchantTask(Item item, String itemName) {
        this.item = item;
        this.itemName = itemName;
    }

    public String enchantedItem() {
        return itemName;
    }

    public int enchantedCount() {
        return resultCount;
    }

    public BlockPos resultPos() {
        return resultPos;
    }

    private BlockPos findTable(AltoClef mod) {
        BlockPos center = mod.getPlayer().getBlockPos();
        Vec3d from = mod.getPlayer().getPos();
        BlockPos best = null;
        double bestDist = Double.POSITIVE_INFINITY;
        for (int dx = -12; dx <= 12; dx++) {
            for (int dy = -4; dy <= 4; dy++) {
                for (int dz = -12; dz <= 12; dz++) {
                    BlockPos pos = center.add(dx, dy, dz);
                    if (!mod.getWorld().getBlockState(pos).isOf(Blocks.ENCHANTING_TABLE)) continue;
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

    private int findSlot(EnchantmentScreenHandler handler, Item what, int from) {
        for (int i = from; i < handler.slots.size(); i++) {
            ItemStack stack = handler.getSlot(i).getStack();
            if (stack.isOf(what)) return i;
        }
        return -1;
    }

    private int emptySlot(EnchantmentScreenHandler handler) {
        for (int i = 2; i < handler.slots.size(); i++) {
            if (handler.getSlot(i).getStack().isEmpty()) return i;
        }
        return -1;
    }

    private void click(AltoClef mod, EnchantmentScreenHandler handler, int slot, SlotActionType type) {
        mod.getController().clickSlot(handler.syncId, slot, 0, type, mod.getPlayer());
    }

    private void close() {
        if (MinecraftClient.getInstance().player != null
                && MinecraftClient.getInstance().player.currentScreenHandler instanceof EnchantmentScreenHandler) {
            StorageHelper.closeScreen();
        }
    }

    @Override
    protected void onStart() {
        state = State.SEEK;
        table = null;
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
            table = findTable(mod);
            if (table == null) {
                setDebugState("Suche Zaubertisch");
                if (++ticks > 200) {
                    done = true;
                    state = State.DONE;
                }
                return null;
            }
            interact = new InteractWithBlockTask(table);
            state = State.INTERACT;
            stateTicks = 0;
            return null;
        }
        if (state == State.INTERACT) {
            if (mod.getPlayer().currentScreenHandler instanceof EnchantmentScreenHandler) {
                setDebugState("Verzaubere");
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
        if (!(mod.getPlayer().currentScreenHandler instanceof EnchantmentScreenHandler handler)) {
            close();
            done = true;
            state = State.DONE;
            return null;
        }
        stateTicks++;
        switch (phase) {
            case 0 -> {
                if (stateTicks >= 5) {
                    int sword = findSlot(handler, item, 2);
                    if (sword < 0) {
                        close();
                        done = true;
                        state = State.DONE;
                        return null;
                    }
                    click(mod, handler, sword, SlotActionType.QUICK_MOVE);
                    phase = 1;
                    stateTicks = 0;
                }
            }
            case 1 -> {
                if (stateTicks >= 5) {
                    int lapis = findSlot(handler, Items.LAPIS_LAZULI, 2);
                    if (lapis >= 0) click(mod, handler, lapis, SlotActionType.QUICK_MOVE);
                    phase = 2;
                    stateTicks = 0;
                }
            }
            case 2 -> {
                if (stateTicks >= 10) {
                    boolean ready = handler.getSlot(0).getStack().isOf(item)
                            && !handler.getSlot(1).getStack().isEmpty() && handler.getSlot(0).getStack().getCount() == 1;
                    if (!ready) {
                        if (stateTicks > 80) {
                            close();
                            done = true;
                            state = State.DONE;
                        }
                        return null;
                    }
                    int level = mod.getPlayer().experienceLevel;
                    boolean creative = mod.getPlayer().getAbilities().creativeMode;
                    int lapisCount = handler.getSlot(1).getStack().getCount();
                    int button = -1;
                    for (int i = 2; i >= 0; i--) {
                        int power = handler.enchantmentPower[i];
                        if (power <= 0) continue;
                        if (level < i + 1) continue;
                        if (!creative && level < power) continue;
                        if (lapisCount < i + 1) continue;
                        button = i;
                        break;
                    }
                    if (button >= 0) {
                        MinecraftClient.getInstance().interactionManager.clickButton(handler.syncId, button);
                        phase = 3;
                        stateTicks = 0;
                    } else if (stateTicks > 80) {
                        close();
                        done = true;
                        state = State.DONE;
                    }
                }
            }
            case 3 -> {
                ItemStack out = handler.getSlot(0).getStack();
                if (!out.isEmpty() && out.hasEnchantments() && stateTicks >= 5) {
                    click(mod, handler, 0, SlotActionType.QUICK_MOVE);
                    phase = 4;
                    stateTicks = 0;
                } else if (stateTicks > 80) {
                    close();
                    done = true;
                    state = State.DONE;
                }
            }
            case 4 -> {
                if (stateTicks >= 5) {
                    if (!handler.getSlot(1).getStack().isEmpty()) {
                        click(mod, handler, 1, SlotActionType.QUICK_MOVE);
                    }
                    phase = 5;
                    stateTicks = 0;
                }
            }
            case 5 -> {
                if (stateTicks >= 5) {
                    int found = 0;
                    for (int i = 2; i < handler.slots.size(); i++) {
                        ItemStack stack = handler.getSlot(i).getStack();
                        if (stack.isOf(item) && stack.hasEnchantments()) found += stack.getCount();
                    }
                    if (found > 0) {
                        resultCount = found;
                        resultPos = table;
                        close();
                        done = true;
                        state = State.DONE;
                        return null;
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
        return other instanceof EnchantTask task && task.item == item;
    }

    @Override
    protected String toDebugString() {
        return "Enchant " + itemName;
    }
}
