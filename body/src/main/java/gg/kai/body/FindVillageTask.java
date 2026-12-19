package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.movement.GetToBlockTask;
import adris.altoclef.tasks.movement.GetToEntityTask;
import adris.altoclef.tasks.movement.TimeoutWanderTask;
import adris.altoclef.tasksystem.Task;
import adris.altoclef.util.helpers.WorldHelper;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.entity.passive.VillagerEntity;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Box;
import net.minecraft.util.math.Vec3d;

/** B2.5: sucht ein Dorf in der Naehe, geht hin und merkt sich den Ort. */
public class FindVillageTask extends Task {
    private BlockPos villagePos;
    private Task move;
    private Task wander;
    private boolean arrived;
    private int ticks;

    public BlockPos villagePos() {
        return villagePos;
    }

    public boolean arrived() {
        return arrived;
    }

    private List<VillagerEntity> villagers(AltoClef mod) {
        Vec3d p = mod.getPlayer().getPos();
        Box box = new Box(p.x - 64, p.y - 16, p.z - 64, p.x + 64, p.y + 16, p.z + 64);
        List<VillagerEntity> found = new ArrayList<>();
        for (VillagerEntity v : mod.getWorld().getEntitiesByClass(VillagerEntity.class, box, e -> e.isAlive())) {
            found.add(v);
        }
        return found;
    }

    private boolean open(AltoClef mod, BlockPos pos) {
        return mod.getWorld().getBlockState(pos).isAir() && mod.getWorld().getBlockState(pos.up()).isAir()
                && WorldHelper.isSolidBlock(pos.down());
    }

    private boolean scan(AltoClef mod) {
        List<VillagerEntity> all = villagers(mod);
        Vec3d from = mod.getPlayer().getPos();
        Vec3d bestCenter = null;
        double bestDist = Double.POSITIVE_INFINITY;
        VillagerEntity anchor = null;
        for (VillagerEntity v : all) {
            List<VillagerEntity> group = new ArrayList<>();
            for (VillagerEntity other : all) {
                if (other.squaredDistanceTo(v) <= 16 * 16) group.add(other);
            }
            if (group.size() < 2) continue;
            double cx = 0, cy = 0, cz = 0;
            for (VillagerEntity g : group) {
                cx += g.getX();
                cy += g.getY();
                cz += g.getZ();
            }
            cx /= group.size();
            cy /= group.size();
            cz /= group.size();
            double d = from.squaredDistanceTo(cx, cy, cz);
            if (d < bestDist) {
                bestDist = d;
                bestCenter = new Vec3d(cx, cy, cz);
                anchor = v;
            }
        }
        if (bestCenter == null) return false;
        BlockPos center = new BlockPos((int) Math.floor(bestCenter.x), (int) Math.floor(bestCenter.y),
                (int) Math.floor(bestCenter.z));
        villagePos = center;
        if (open(mod, center)) {
            move = new GetToBlockTask(center);
        } else {
            BlockPos stand = null;
            for (int[] off : new int[][]{{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) {
                BlockPos p = center.add(off[0], 0, off[1]);
                if (open(mod, p)) {
                    stand = p;
                    break;
                }
            }
            move = stand != null ? new GetToBlockTask(stand) : new GetToEntityTask(anchor, 1.5, false);
        }
        return true;
    }

    @Override
    protected void onStart() {
        villagePos = null;
        move = null;
        wander = null;
        arrived = false;
        ticks = 0;
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (arrived) return null;
        if (villagePos != null) {
            Vec3d pos = mod.getPlayer().getPos();
            double d = pos.distanceTo(new Vec3d(villagePos.getX() + 0.5, villagePos.getY(), villagePos.getZ() + 0.5));
            if (d <= 4.0) {
                arrived = true;
                setDebugState("Dorf gefunden " + villagePos.toShortString());
                return null;
            }
            setDebugState("Gehe zum Dorf " + villagePos.toShortString());
            return move;
        }
        if (scan(mod)) {
            return move;
        }
        setDebugState("Suche Dorf");
        if (++ticks > 1200) {
            arrived = false;
            return null;
        }
        if (wander == null) wander = new TimeoutWanderTask(true);
        return wander;
    }

    @Override
    protected void onStop(Task interruptTask) {
    }

    @Override
    public boolean isFinished() {
        return arrived;
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof FindVillageTask;
    }

    @Override
    protected String toDebugString() {
        return "Find a village";
    }
}
