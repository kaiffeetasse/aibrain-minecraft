package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.IntArg;
import adris.altoclef.commandsystem.exception.CommandException;
import gg.kai.body.building.LightTask;

/** B14.2: "light 16" beleuchtet die Flaeche im Radius 16 um den Spieler mit Fackeln. */
public class LightCommand extends Command {
    public LightCommand() throws CommandException {
        super("light", "Beleuchtet die Flaeche um den Spieler: light <radius>", new IntArg("radius"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        mod.runUserTask(new LightTask(parser.get(Integer.class)), this::finish);
    }
}
