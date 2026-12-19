package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import adris.altoclef.tasks.misc.EquipArmorTask;
import adris.altoclef.util.ItemTarget;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import net.minecraft.entity.EquipmentSlot;
import net.minecraft.item.ArmorItem;
import net.minecraft.item.Item;
import net.minecraft.item.ItemStack;

/** U12.5: alle Ruestungsteile anziehen, die er hat. */
public class WearCommand extends Command {
    public WearCommand() throws CommandException {
        super("wear", "Equips every armor piece the bot has");
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        List<ItemTarget> targets = new ArrayList<>();
        Set<Item> seen = new HashSet<>();
        var player = mod.getPlayer();
        var inventory = player.getInventory();
        for (int i = 0; i < inventory.size(); i++) add(targets, seen, inventory.getStack(i));
        for (EquipmentSlot slot : new EquipmentSlot[]{EquipmentSlot.HEAD, EquipmentSlot.CHEST,
                EquipmentSlot.LEGS, EquipmentSlot.FEET}) add(targets, seen, player.getEquippedStack(slot));
        if (targets.isEmpty()) {
            throw new RuntimeCommandException("Ich habe keine Ruestung.");
        }
        mod.runUserTask(new EquipArmorTask(targets.toArray(new ItemTarget[0])), this::finish);
    }

    private static void add(List<ItemTarget> targets, Set<Item> seen, ItemStack stack) {
        if (stack.isEmpty() || !(stack.getItem() instanceof ArmorItem) || !seen.add(stack.getItem())) return;
        targets.add(new ItemTarget(stack.getItem(), 1));
    }
}
