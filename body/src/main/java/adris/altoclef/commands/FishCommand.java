package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import gg.kai.body.FishingLog;
import gg.kai.body.FishingTask;
import net.minecraft.item.Items;

/** M3.3: angeln gehen und einen Kabeljau fangen. */
public class FishCommand extends Command {
    public FishCommand() throws CommandException {
        super("fish", "Goes to nearby water and catches a cod");
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        if (!mod.getItemStorage().hasItem(Items.FISHING_ROD)) {
            throw new RuntimeCommandException("Ich habe keine Angel dabei.");
        }
        FishingTask task = new FishingTask(Items.COD, 1, "cod");
        mod.runUserTask(task, () -> {
            if (task.isFinished()) FishingLog.record(task.caughtItem(), task.caughtCount(), task.resultPos());
            finish();
        });
    }
}
