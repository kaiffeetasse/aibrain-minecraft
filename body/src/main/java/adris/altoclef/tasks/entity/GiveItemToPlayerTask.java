package adris.altoclef.tasks.entity;

import adris.altoclef.AltoClef;
import adris.altoclef.TaskCatalogue;
import adris.altoclef.commandsystem.GotoTarget;
import adris.altoclef.tasks.movement.FollowPlayerTask;
import adris.altoclef.tasks.movement.GetToBlockTask;
import adris.altoclef.tasks.squashed.CataloguedResourceTask;
import adris.altoclef.tasksystem.Task;
import adris.altoclef.util.ItemTarget;
import adris.altoclef.util.helpers.LookHelper;
import adris.altoclef.util.helpers.StorageHelper;
import adris.altoclef.util.slots.Slot;
import net.minecraft.screen.slot.SlotActionType;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Vec3d;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Optional;

public class GiveItemToPlayerTask extends Task {

    private static final double THROW_RANGE = 3;
    private static final int LOOK_TICKS = 3;

    private final String playerName;
    private final ItemTarget[] targets;

    private final CataloguedResourceTask resourceTask;
    private final List<ItemTarget> throwTarget = new ArrayList<>();
    private Vec3d targetPos;
    private boolean droppingItems;
    private int lookingTicks;
    private boolean atGoal;
    private GotoTarget cords = null;

    private Task throwTask;

    public GiveItemToPlayerTask(String player, ItemTarget... targets) {
        playerName = player;
        this.targets = targets;
        resourceTask = TaskCatalogue.getSquashedItemTask(targets);
    }

    public GiveItemToPlayerTask(String player, GotoTarget gotocords, ItemTarget... targets) {
        playerName = player;
        this.targets = targets;
        this.cords = gotocords;
        resourceTask = TaskCatalogue.getSquashedItemTask(targets);
    }

    @Override
    protected void onStart() {
        // Also runs after every interruption (eating, fighting): what was already thrown stays thrown.
        lookingTicks = 0;
        atGoal = false;
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();

        if (throwTask != null && throwTask.isActive() && !throwTask.isFinished()) {
            setDebugState("Throwing items");
            return throwTask;
        }

        if (cords == null) {
            Optional<Vec3d> lastPos = mod.getEntityTracker().getPlayerMostRecentPosition(playerName);
            if (lastPos.isEmpty()) {
                setDebugState("No player found/detected. Doing nothing until player loads into render distance.");
                return null;
            }
            targetPos = lastPos.get().add(0, 1f, 0);
        }


        if (!droppingItems && !StorageHelper.itemTargetsMet(mod, targets)) {
            setDebugState("Collecting resources...");
            return resourceTask;
        }

        if (cords != null) {
            if (!atGoal) {
                atGoal = true;
                return new GetToBlockTask(new BlockPos(cords.getX(), cords.getY(), cords.getZ()), cords.getDimension());
            }
            Optional<Vec3d> lastPos = mod.getEntityTracker().getPlayerMostRecentPosition(playerName);
            if (lastPos.isEmpty()) {
                setDebugState("No player found/detected. Doing nothing until player loads into render distance.");
                return null;
            }
            targetPos = lastPos.get().add(0, 2f, 0);
        }

        if (targetPos.isInRange(mod.getPlayer().getPos(), THROW_RANGE)) {
            if (!mod.getEntityTracker().isPlayerLoaded(playerName)) {
                mod.logWarning("Failed to get to player \"" + playerName + "\". We moved to where we last saw them but now have no idea where they are.");
                stop();
                return null;
            }
            if (!droppingItems) {
                droppingItems = true;
                throwTarget.addAll(Arrays.asList(targets));
            }
            setDebugState("Throwing items");
            LookHelper.lookAt(mod, targetPos);
            // The server only learns where we look at the end of the tick. Throwing right away goes anywhere.
            if (++lookingTicks > LOOK_TICKS) throwNext(mod);
            return null;
        }
        lookingTicks = 0;

        setDebugState("Going to player...");
        return new FollowPlayerTask(playerName);
    }

    /** One click per call, the slot handler does not allow more. Throws exactly the requested amount. */
    private void throwNext(AltoClef mod) {
        if (!mod.getSlotHandler().canDoSlotAction()) return;
        while (!throwTarget.isEmpty()) {
            ItemTarget target = throwTarget.getFirst();
            Optional<Slot> slot = mod.getItemStorage().getSlotsWithItemPlayerInventory(false, target.getMatches())
                    .stream().findFirst();
            int wanted = target.getTargetCount();
            if (wanted <= 0 || slot.isEmpty()) {
                throwTarget.removeFirst();
                continue;
            }
            int there = StorageHelper.getItemStackInSlot(slot.get()).getCount();
            boolean wholeStack = there <= wanted;
            mod.getSlotHandler().clickSlot(slot.get(), wholeStack ? 1 : 0, SlotActionType.THROW);
            throwTarget.set(0, new ItemTarget(target, wanted - (wholeStack ? there : 1)));
            return;
        }
        mod.log("Finished giving items.");
        stop();
    }

    @Override
    protected void onStop(Task interruptTask) {

    }

    @Override
    protected boolean isEqual(Task other) {
        if (other instanceof GiveItemToPlayerTask task) {
            if (!task.playerName.equals(playerName)) return false;
            return Arrays.equals(task.targets, targets);
        }
        return false;
    }

    @Override
    protected String toDebugString() {
        return "Giving items to " + playerName;
    }
}