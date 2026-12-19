package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.construction.DestroyBlockTask;
import adris.altoclef.tasksystem.Task;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.util.math.BlockPos;

/** B19.4: eine Liste von Bloecken abbauen, geschuetzte bleiben stehen. */
public class DigTask extends Task {
    private final List<BlockPos> todo;
    private int cleared;
    private boolean done;

    public DigTask(List<BlockPos> positions) {
        this.todo = new ArrayList<>(positions);
    }

    public int cleared() {
        return cleared;
    }

    @Override
    protected void onStart() {
        done = false;
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (done) return null;
        for (int i = todo.size() - 1; i >= 0; i--) {
            if (mod.getWorld().isAir(todo.get(i))) {
                todo.remove(i);
                cleared++;
            }
        }
        if (todo.isEmpty()) {
            done = true;
            return null;
        }
        BlockPos pos = todo.get(0);
        if (!BuildGuard.mayBreak(mod, pos)) {
            todo.remove(0);
            return null;
        }
        setDebugState("Graben " + pos.toShortString() + ", noch " + todo.size());
        return new DestroyBlockTask(pos);
    }

    @Override
    protected void onStop(Task interruptTask) {
    }

    @Override
    public boolean isFinished() {
        return done;
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof DigTask;
    }

    @Override
    protected String toDebugString() {
        return "Dig blocks";
    }
}
