package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.StringArg;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import adris.altoclef.tasks.construction.PlaceBlockNearbyTask;
import gg.kai.body.BuildGuard;
import gg.kai.body.PlaceLog;
import net.minecraft.block.Block;
import net.minecraft.block.Blocks;
import net.minecraft.item.Item;
import net.minecraft.item.Items;
import net.minecraft.registry.Registries;
import net.minecraft.util.Identifier;
import net.minecraft.util.math.BlockPos;

/** B19.3: einen Block neben dem Spieler hinsetzen, ohne Gebautes anzufassen. */
public class PlaceCommand extends Command {
    public PlaceCommand() throws CommandException {
        super("place", "Places a block the bot carries next to itself", new StringArg("item"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        String name = parser.get(String.class);
        Item item = Registries.ITEM.get(Identifier.ofVanilla(name));
        if (item == Items.AIR) throw new RuntimeCommandException("Kenne ich nicht: " + name);
        Block block = Block.getBlockFromItem(item);
        if (block == Blocks.AIR) throw new RuntimeCommandException("Kein Block: " + name);
        if (!mod.getItemStorage().hasItem(item)) throw new RuntimeCommandException("Habe keinen " + name + " dabei.");
        PlaceBlockNearbyTask task = new PlaceBlockNearbyTask(pos -> BuildGuard.mayBreak(mod, pos), block);
        mod.runUserTask(task, () -> {
            BlockPos pos = task.getPlaced();
            if (pos != null) {
                Block there = mod.getWorld().getBlockState(pos).getBlock();
                PlaceLog.record(pos, Registries.BLOCK.getId(there).getPath());
            }
            finish();
        });
    }
}
