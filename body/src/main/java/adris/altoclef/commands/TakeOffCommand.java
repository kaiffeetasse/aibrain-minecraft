package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.StringArg;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import adris.altoclef.tasks.misc.TakeOffArmorTask;
import adris.altoclef.util.helpers.StorageHelper;
import adris.altoclef.util.slots.PlayerSlot;
import gg.kai.body.decide.Gear;

/** U12.5: Helm, Brustplatte, Hose oder Stiefel ablegen. */
public class TakeOffCommand extends Command {
    public TakeOffCommand() throws CommandException {
        super("takeoff", "Takes off one armor piece: helmet, chestplate, leggings or boots",
                new StringArg("piece"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        String piece = parser.get(String.class);
        if (!Gear.validPiece(piece)) throw new RuntimeCommandException("Das ist kein Ruestungsteil: " + piece);
        PlayerSlot slot = switch (piece) {
            case "helmet" -> PlayerSlot.ARMOR_HELMET_SLOT;
            case "chestplate" -> PlayerSlot.ARMOR_CHESTPLATE_SLOT;
            case "leggings" -> PlayerSlot.ARMOR_LEGGINGS_SLOT;
            default -> PlayerSlot.ARMOR_BOOTS_SLOT;
        };
        if (StorageHelper.getItemStackInSlot(slot).isEmpty()) {
            throw new RuntimeCommandException("Ich trage keinen " + piece + ".");
        }
        mod.runUserTask(new TakeOffArmorTask(slot, piece), this::finish);
    }
}
