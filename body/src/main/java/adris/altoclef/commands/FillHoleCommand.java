package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.StringArg;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import adris.altoclef.util.ItemTarget;
import gg.kai.body.FillHolesTask;
import gg.kai.body.WorkLog;
import net.minecraft.block.Block;
import net.minecraft.block.Blocks;
import net.minecraft.item.Item;
import net.minecraft.item.Items;
import net.minecraft.registry.Registries;
import net.minecraft.util.Identifier;

/** B19.4: Loecher im Boden neben dem Spieler mit einem Block fuellen. */
public class FillHoleCommand extends Command {
    public FillHoleCommand() throws CommandException {
        super("fillhole", "Fills surface holes nearby with an item from the inventory",
                new StringArg("item", "dirt"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        String name = parser.get(String.class);
        Item item = Registries.ITEM.get(Identifier.ofVanilla(name));
        if (item == Items.AIR) throw new RuntimeCommandException("Kenne ich nicht: " + name);
        Block block = Block.getBlockFromItem(item);
        if (block == Blocks.AIR) throw new RuntimeCommandException("Kein Block: " + name);
        ItemTarget target = new ItemTarget(item, 1);
        if (mod.getItemStorage().getItemCount(target) < 1) throw new RuntimeCommandException("Habe keinen " + name + " dabei.");
        String id = Registries.ITEM.getId(item).getPath();
        FillHolesTask task = new FillHolesTask(block, item);
        mod.runUserTask(task, () -> {
            if (task.filled() > 0) WorkLog.record("fill", id, task.filled());
            finish();
        });
    }
}
