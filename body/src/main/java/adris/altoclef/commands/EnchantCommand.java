package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.StringArg;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import gg.kai.body.EnchantLog;
import gg.kai.body.EnchantTask;
import java.util.Locale;
import net.minecraft.item.Item;
import net.minecraft.registry.Registries;
import net.minecraft.util.Identifier;

/** M6.4: einen Gegenstand am Zaubertisch verzaubern. */
public class EnchantCommand extends Command {
    public EnchantCommand() throws CommandException {
        super("enchant", "Enchants an item at the nearest enchanting table", new StringArg("item"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        String name = parser.get(String.class).toLowerCase(Locale.ROOT);
        Identifier id = Identifier.tryParse("minecraft:" + name);
        Item item = id == null ? null : Registries.ITEM.get(id);
        if (item == null || !mod.getItemStorage().hasItem(item)) {
            throw new RuntimeCommandException("Ich habe keinen solchen Gegenstand: " + name);
        }
        EnchantTask task = new EnchantTask(item, name);
        mod.runUserTask(task, () -> {
            if (task.isFinished() && task.enchantedCount() > 0) {
                EnchantLog.record(task.enchantedItem(), task.enchantedCount(), task.resultPos());
            }
            finish();
        });
    }
}
