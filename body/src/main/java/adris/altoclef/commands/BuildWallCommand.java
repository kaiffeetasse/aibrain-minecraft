package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.IntArg;
import adris.altoclef.commandsystem.args.StringArg;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import adris.altoclef.util.ItemTarget;
import gg.kai.body.BuiltLog;
import gg.kai.body.BuildShapeTask;
import gg.kai.body.decide.Shapes;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.block.Block;
import net.minecraft.block.Blocks;
import net.minecraft.item.Item;
import net.minecraft.item.Items;
import net.minecraft.registry.Registries;
import net.minecraft.util.Identifier;
import net.minecraft.util.math.BlockPos;

/** B12.3: eine Mauer neben dem Spieler bauen: buildwall <laenge> <hoehe> <item> <x> <y> <z>. */
public class BuildWallCommand extends Command {
    public BuildWallCommand() throws CommandException {
        super("buildwall", "Builds a wall: buildwall <length> <height> <item> <x> <y> <z>",
                new IntArg("length"), new IntArg("height"), new StringArg("item"),
                new IntArg("x"), new IntArg("y"), new IntArg("z"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        int length = parser.get(Integer.class), height = parser.get(Integer.class);
        String name = parser.get(String.class);
        int x = parser.get(Integer.class), y = parser.get(Integer.class), z = parser.get(Integer.class);
        if (length < 1 || length > 12 || height < 1 || height > 6) {
            throw new RuntimeCommandException("Mauer: 1 bis 12 lang, 1 bis 6 hoch.");
        }
        Item item = Registries.ITEM.get(Identifier.ofVanilla(name));
        Block block = Block.getBlockFromItem(item);
        if (item == Items.AIR || block == Blocks.AIR) throw new RuntimeCommandException("Kein Block: " + name);
        List<BlockPos> positions = new ArrayList<>();
        for (int[] cell : Shapes.wall(length, height)) {
            positions.add(new BlockPos(x + cell[0], y + cell[1], z + cell[2]));
        }
        long need = positions.stream().filter(pos -> !mod.getWorld().getBlockState(pos).isOf(block)).count();
        if (mod.getItemStorage().getItemCount(new ItemTarget(item, 1)) < need) {
            throw new RuntimeCommandException("Habe nicht genug " + name + " fuer die Mauer.");
        }
        BuildShapeTask task = new BuildShapeTask(positions, block, item);
        String id = Registries.ITEM.getId(item).getPath();
        mod.runUserTask(task, () -> {
            if (task.isFinished() && !task.placed().isEmpty()) BuiltLog.record("wall", id, task.placed());
            finish();
        });
    }
}
