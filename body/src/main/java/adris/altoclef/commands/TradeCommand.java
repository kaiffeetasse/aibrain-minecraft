package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.exception.CommandException;
import gg.kai.body.TradeLog;
import gg.kai.body.TradeTask;

/** M5.4: mit dem naechsten Dorfbewohner handeln. */
public class TradeCommand extends Command {
    public TradeCommand() throws CommandException {
        super("trade", "Trades with the nearest villager");
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        TradeTask task = new TradeTask();
        mod.runUserTask(task, () -> {
            if (task.isFinished() && task.tradedItem() != null) {
                TradeLog.record(task.tradedItem(), task.tradedCount(), task.resultPos());
            }
            finish();
        });
    }
}
