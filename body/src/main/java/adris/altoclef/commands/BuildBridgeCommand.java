package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.IntArg;
import adris.altoclef.commandsystem.args.StringArg;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import adris.altoclef.util.ItemTarget;
import gg.kai.body.BuildShapeTask;
import gg.kai.body.BuiltLog;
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

/** B12.3: eine Bruecke ueber Wasser in der Naehe bauen: buildbridge <item> <x> <y> <z>. */
public class BuildBridgeCommand extends Command {
    public BuildBridgeCommand() throws CommandException {
        super("buildbridge", "Builds a bridge over nearby water: buildbridge <item> <x> <y> <z>",
                new StringArg("item"), new IntArg("x"), new IntArg("y"), new IntArg("z"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        String name = parser.get(String.class);
        int x = parser.get(Integer.class), y = parser.get(Integer.class), z = parser.get(Integer.class);
        Item item = Registries.ITEM.get(Identifier.ofVanilla(name));
        Block block = Block.getBlockFromItem(item);
        if (item == Items.AIR || block == Blocks.AIR) throw new RuntimeCommandException("Kein Block: " + name);
        int have = mod.getItemStorage().getItemCount(new ItemTarget(item, 1));
        List<int[]> water = new ArrayList<>();
        for (int dx = -16; dx <= 16; dx++) {
            for (int dz = -16; dz <= 16; dz++) {
                BlockPos pos = new BlockPos(x + dx, y, z + dz);
                if (mod.getWorld().getBlockState(pos).isOf(Blocks.WATER)) water.add(new int[]{pos.getX(), pos.getZ()});
            }
        }
        List<BlockPos> positions = new ArrayList<>();
        for (int[] cell : Shapes.bridge(water, have, x, z)) positions.add(new BlockPos(cell[0], y, cell[1]));
        if (positions.isEmpty()) throw new RuntimeCommandException("Kein Wasser in der Naehe.");
        BuildShapeTask task = new BuildShapeTask(positions, block, item);
        String id = Registries.ITEM.getId(item).getPath();
        mod.runUserTask(task, () -> {
            if (task.isFinished() && !task.placed().isEmpty()) BuiltLog.record("bridge", id, task.placed());
            finish();
        });
    }
}
