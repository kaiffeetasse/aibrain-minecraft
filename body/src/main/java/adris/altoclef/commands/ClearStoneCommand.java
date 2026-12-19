package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.exception.CommandException;
import gg.kai.body.BuildGuard;
import gg.kai.body.DigTask;
import gg.kai.body.WorkLog;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.block.Blocks;
import net.minecraft.util.math.BlockPos;

/** B19.4: Steine in der Naehe abbauen, fremde Bauten bleiben stehen. */
public class ClearStoneCommand extends Command {
    public ClearStoneCommand() throws CommandException {
        super("clearstone", "Removes natural stone blocks nearby");
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        BlockPos at = mod.getPlayer().getBlockPos();
        List<BlockPos> positions = new ArrayList<>();
        for (BlockPos pos : BlockPos.iterate(at.add(-12, -4, -12), at.add(12, 4, 12))) {
            if (mod.getWorld().getBlockState(pos).isOf(Blocks.STONE) && BuildGuard.mayBreak(mod, pos)) {
                positions.add(pos.toImmutable());
            }
        }
        DigTask task = new DigTask(positions);
        mod.runUserTask(task, () -> {
            if (task.isFinished() && task.cleared() > 0) WorkLog.record("clear", "stone", task.cleared());
            finish();
        });
    }
}
