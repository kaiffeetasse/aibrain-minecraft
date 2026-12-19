package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.entity.AbstractDoToEntityTask;
import adris.altoclef.tasksystem.Task;
import java.util.HashSet;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import net.minecraft.entity.Entity;
import net.minecraft.entity.EntityType;
import net.minecraft.entity.passive.AnimalEntity;
import net.minecraft.entity.passive.ChickenEntity;
import net.minecraft.entity.passive.CowEntity;
import net.minecraft.entity.passive.WolfEntity;
import net.minecraft.item.Item;
import net.minecraft.item.Items;
import net.minecraft.util.Hand;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Box;
import net.minecraft.util.math.Vec3d;

/** B7.4: Tiere zuechten, fuettern oder zaehmen. */
public class AnimalActionTask extends AbstractDoToEntityTask {
    public enum Action { BREED, FEED, TAME }

    private final Action action;
    private final EntityType<?> type;
    private final String mob;
    private final Set<Integer> fed = new HashSet<>();
    private int startBabies;
    private int startSeeds;
    private int count;
    private int cooldown;
    private boolean done;
    private BlockPos resultPos;

    public AnimalActionTask(Action action, EntityType<?> type, String mob) {
        super(0, -1, -1, false);
        this.action = action;
        this.type = type;
        this.mob = mob;
    }

    public String actionName() {
        return switch (action) {
            case BREED -> "breed";
            case FEED -> "feed";
            case TAME -> "tame";
        };
    }

    public String mobName() {
        return mob;
    }

    public int resultCount() {
        return count;
    }

    public BlockPos resultPos() {
        return resultPos;
    }

    public static Item feedItem(EntityType<?> type) {
        if (type == EntityType.COW || type == EntityType.SHEEP) return Items.WHEAT;
        if (type == EntityType.CHICKEN) return Items.WHEAT_SEEDS;
        if (type == EntityType.PIG) return Items.CARROT;
        if (type == EntityType.WOLF) return Items.BONE;
        return Items.WHEAT;
    }

    private int currentBabies(AltoClef mod) {
        Vec3d pos = mod.getPlayer().getPos();
        Box box = new Box(pos.add(-24, -12, -24), pos.add(24, 12, 24));
        int n = 0;
        for (Entity e : mod.getWorld().getEntitiesByClass(Entity.class, box, e -> e.getType() == type && e.isAlive())) {
            if (e instanceof AnimalEntity animal && animal.isBaby()) n++;
        }
        return n;
    }

    private boolean hasTamed(AltoClef mod) {
        Vec3d pos = mod.getPlayer().getPos();
        Box box = new Box(pos.add(-24, -12, -24), pos.add(24, 12, 24));
        for (Entity e : mod.getWorld().getEntitiesByClass(Entity.class, box, e -> e.getType() == type && e.isAlive())) {
            if (e instanceof WolfEntity wolf && wolf.isTamed()) return true;
        }
        return false;
    }

    @Override
    protected void onStart() {
        super.onStart();
        count = 0;
        cooldown = 0;
        done = false;
        resultPos = null;
        fed.clear();
        startBabies = action == Action.BREED ? currentBabies(AltoClef.getInstance()) : 0;
        startSeeds = action == Action.FEED ? AltoClef.getInstance().getItemStorage().getItemCount(feedItem(type)) : 0;
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (done) return null;
        if (cooldown > 0) cooldown--;
        if (action == Action.BREED) {
            int babies = currentBabies(mod);
            if (babies > startBabies) {
                count = babies - startBabies;
                resultPos = mod.getPlayer().getBlockPos();
                done = true;
                setDebugState("Jungtier da");
                return null;
            }
        } else if (action == Action.FEED) {
            int left = mod.getItemStorage().getItemCount(feedItem(type));
            if (startSeeds > 0 && left < startSeeds) count = startSeeds - left;
            if (startSeeds > 0 && left == 0) {
                resultPos = mod.getPlayer().getBlockPos();
                done = true;
                setDebugState("Gefuettert");
                return null;
            }
        } else if (action == Action.TAME && hasTamed(mod)) {
            count = 1;
            resultPos = mod.getPlayer().getBlockPos();
            done = true;
            setDebugState("Gezaehmt");
            return null;
        }
        return super.onTick();
    }

    @Override
    protected Task onEntityInteract(AltoClef mod, Entity entity) {
        if (cooldown > 0 || done) return null;
        Item item = feedItem(type);
        if (!mod.getItemStorage().hasItem(item)) return null;
        if (action != Action.TAME && fed.contains(entity.getId())) return null;
        if (mod.getSlotHandler().forceEquipItem(item)) {
            mod.getController().interactEntity(mod.getPlayer(), entity, Hand.MAIN_HAND);
            if (action != Action.TAME) fed.add(entity.getId());
            cooldown = 5;
        }
        return null;
    }

    @Override
    protected Optional<Entity> getEntityTarget(AltoClef mod) {
        Vec3d from = mod.getPlayer().getPos();
        Box box = new Box(from.add(-16, -8, -16), from.add(16, 8, 16));
        List<Entity> found = mod.getWorld().getEntitiesByClass(Entity.class, box, entity -> {
            if (!entity.isAlive() || entity.getType() != type) return false;
            if (action == Action.TAME) {
                return entity instanceof WolfEntity wolf && !wolf.isTamed();
            }
            if (entity instanceof AnimalEntity animal) {
                if (animal.isBaby() || fed.contains(entity.getId())) return false;
                return entity instanceof CowEntity || entity instanceof ChickenEntity;
            }
            return false;
        });
        Entity best = null;
        double bestDist = Double.POSITIVE_INFINITY;
        for (Entity entity : found) {
            double d = entity.squaredDistanceTo(from);
            if (d < bestDist) {
                bestDist = d;
                best = entity;
            }
        }
        return Optional.ofNullable(best);
    }

    @Override
    protected boolean isSubEqual(AbstractDoToEntityTask other) {
        return other instanceof AnimalActionTask task && task.action == action && task.type == type;
    }

    @Override
    public boolean isFinished() {
        return done;
    }

    @Override
    protected String toDebugString() {
        return actionName() + " " + mob;
    }
}
