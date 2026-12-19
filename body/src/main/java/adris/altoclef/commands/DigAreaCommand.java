package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.IntArg;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import gg.kai.body.BuildGuard;
import gg.kai.body.DigTask;
import gg.kai.body.WorkLog;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.util.math.BlockPos;

/** B19.4: einen Quader abbauen, geschuetzte Bloecke bleiben stehen. */
public class DigAreaCommand extends Command {
    public DigAreaCommand() throws CommandException {
        super("digarea", "Digs the blocks in a box: digarea <x1> <y1> <z1> <x2> <y2> <z2>",
                new IntArg("x1"), new IntArg("y1"), new IntArg("z1"),
                new IntArg("x2"), new IntArg("y2"), new IntArg("z2"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        int x1 = parser.get(Integer.class), y1 = parser.get(Integer.class), z1 = parser.get(Integer.class);
        int x2 = parser.get(Integer.class), y2 = parser.get(Integer.class), z2 = parser.get(Integer.class);
        int ax = Math.min(x1, x2), ay = Math.min(y1, y2), az = Math.min(z1, z2);
        int bx = Math.max(x1, x2), by = Math.max(y1, y2), bz = Math.max(z1, z2);
        int volume = (bx - ax + 1) * (by - ay + 1) * (bz - az + 1);
        if (volume > 64) throw new RuntimeCommandException("Zu gross: hoechstens 64 Bloecke.");
        List<BlockPos> positions = new ArrayList<>();
        for (BlockPos pos : BlockPos.iterate(new BlockPos(ax, ay, az), new BlockPos(bx, by, bz))) {
            if (!mod.getWorld().isAir(pos) && BuildGuard.mayBreak(mod, pos)) positions.add(pos.toImmutable());
        }
        DigTask task = new DigTask(positions);
        mod.runUserTask(task, () -> {
            if (task.isFinished() && task.cleared() > 0) WorkLog.record("dig", "", task.cleared());
            finish();
        });
    }
}
