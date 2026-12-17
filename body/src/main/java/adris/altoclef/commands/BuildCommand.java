package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.IntArg;
import adris.altoclef.commandsystem.args.StringArg;
import adris.altoclef.commandsystem.exception.CommandException;
import gg.kai.body.building.BuildTask;
import gg.kai.body.decide.Blueprint;
import gg.kai.body.decide.Wood;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.block.Block;
import net.minecraft.item.ItemStack;
import net.minecraft.registry.Registries;
import net.minecraft.util.Identifier;
import net.minecraft.util.math.BlockPos;

/** B11: "build huette 10 64 -5 [holz]" baut einen Bauplan, die Ecke im Nordwesten unten liegt bei x y z. */
public class BuildCommand extends Command {
    private static final int NEAR = 64;

    public BuildCommand() throws CommandException {
        super("build", "Baut nach Bauplan: build <plan> <x> <y> <z> [holz]",
                new StringArg("plan"), new IntArg("x"), new IntArg("y"), new IntArg("z"), new StringArg("holz", ""));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        String name = parser.get(String.class);
        int x = parser.get(Integer.class), y = parser.get(Integer.class), z = parser.get(Integer.class);
        String wood = parser.get(String.class);
        Blueprint plan;
        try {
            plan = Blueprint.load(name);
            if (wood == null || wood.isEmpty()) wood = Wood.choose(inventory(mod), nearbyLogs(mod));
            plan = plan.withWood(wood);
        } catch (IllegalArgumentException e) {
            mod.logWarning(e.getMessage());
            finish();
            return;
        }
        mod.runUserTask(new BuildTask(plan, new BlockPos(x, y, z)), this::finish);
    }

    private static Map<String, Integer> inventory(AltoClef mod) {
        Map<String, Integer> items = new HashMap<>();
        var inventory = mod.getPlayer().getInventory();
        for (int i = 0; i < inventory.size(); i++) {
            ItemStack stack = inventory.getStack(i);
            if (!stack.isEmpty()) items.merge(Registries.ITEM.getId(stack.getItem()).getPath(), stack.getCount(), Integer::sum);
        }
        return items;
    }

    private static Map<String, Integer> nearbyLogs(AltoClef mod) {
        Map<String, Integer> logs = new HashMap<>();
        for (String kind : Wood.KINDS) {
            Block log = Registries.BLOCK.get(Identifier.of("minecraft", kind + "_log"));
            long count = mod.getBlockScanner().getKnownLocations(log).stream()
                    .filter(pos -> pos.isWithinDistance(mod.getPlayer().getBlockPos(), NEAR)).count();
            if (count > 0) logs.put(kind + "_log", (int) count);
        }
        return logs;
    }
}
