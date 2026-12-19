package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.StringArg;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import gg.kai.body.BrewLog;
import gg.kai.body.BrewTask;

/** M8.4: einen Heiltrank am Braustand brauen. */
public class BrewCommand extends Command {
    public BrewCommand() throws CommandException {
        super("brew", "Brews a healing potion at the nearest brewing stand", new StringArg("potion"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        String potion = parser.get(String.class);
        if (!"healing_potion".equals(potion)) {
            throw new RuntimeCommandException("Kenne ich nicht: " + potion);
        }
        BrewTask task = new BrewTask();
        mod.runUserTask(task, () -> {
            if (task.isFinished() && task.brewedCount() > 0) {
                BrewLog.record(task.brewedItem(), task.brewedCount(), task.resultPos());
            }
            finish();
        });
    }
}
