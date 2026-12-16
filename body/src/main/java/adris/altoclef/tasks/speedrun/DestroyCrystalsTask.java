package adris.altoclef.tasks.speedrun;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.movement.GetToBlockTask;
import adris.altoclef.tasks.movement.GetToXZTask;
import adris.altoclef.tasks.movement.GetToYTask;
import adris.altoclef.tasks.resources.GetBuildingMaterialsTask;
import adris.altoclef.tasksystem.Task;
import adris.altoclef.util.helpers.LookHelper;
import adris.altoclef.util.helpers.StorageHelper;
import adris.altoclef.util.helpers.WorldHelper;
import adris.altoclef.util.time.TimerGame;
import baritone.api.utils.Rotation;
import baritone.api.utils.input.Input;
import gg.kai.body.decide.Bow;
import gg.kai.body.decide.Crystals;
import net.minecraft.block.Blocks;
import net.minecraft.client.network.ClientPlayerEntity;
import net.minecraft.entity.decoration.EndCrystalEntity;
import net.minecraft.item.Items;
import net.minecraft.util.hit.HitResult;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Direction;
import net.minecraft.util.math.Vec3d;
import net.minecraft.world.RaycastContext;

import java.util.ArrayList;
import java.util.List;

/**
 * Destroys every end crystal: shoots the open ones from the ground, climbs up to the others and comes back down.
 */
public class DestroyCrystalsTask extends Task {
    private static final double EYES = 1.62;
    private static final int FULL_DRAW = 22;
    private static final int SPARE_BLOCKS = 10;
    private static final BlockPos CENTER = BlockPos.ORIGIN;
    /** The towers stand 43 blocks from the center. From farther out, the places to shoot from are not loaded yet. */
    private static final int RING = 50;
    private static final int[] TURNS = {0, 30, -30, 60, -60, 90, -90};

    // An arrow needs up to a second to arrive, don't waste a second one on the same crystal.
    private final TimerGame nextShot = new TimerGame(1.5);
    private EndCrystalEntity target;
    /** Where to shoot from, or null when the bot has to climb. */
    private BlockPos spot;
    private Task collectBlocks;
    /** Feet height on solid ground next to the tower. */
    private int ground;

    @Override
    protected void onStart() {
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (target != null && !target.isAlive()) {
            stopShooting(mod);
            if (spot == null && mod.getPlayer().getBlockY() > ground) {
                setDebugState("Coming back down");
                return new GetToYTask(ground);
            }
            target = null;
        }
        if (target == null) {
            if (!WorldHelper.inRangeXZ(mod.getPlayer(), CENTER, RING)) {
                setDebugState("Going to the island first");
                return new GetToXZTask(CENTER.getX(), CENTER.getZ());
            }
            choose(mod);
        }
        if (target == null) return null;

        if (spot != null && canShoot(mod)) {
            if (hasClearShot(mod, mod.getPlayer().getEyePos(), target)) {
                shoot(mod, target);
                return null;
            }
            stopShooting(mod);
            GetToXZTask walk = new GetToXZTask(spot.getX(), spot.getZ());
            if (!walk.isFinished()) {
                setDebugState("Looking for a clear shot");
                return walk;
            }
        }
        // Caged, out of arrows, or no clear shot after all.
        spot = null;
        stopShooting(mod);
        return climb(mod, target);
    }

    /** Sticks to one crystal until it is gone. */
    private void choose(AltoClef mod) {
        List<EndCrystalEntity> crystals = crystals(mod);
        List<BlockPos> spots = new ArrayList<>();
        List<Crystals.Crystal> known = new ArrayList<>();
        for (EndCrystalEntity crystal : crystals) {
            BlockPos from = canShoot(mod) && !isCaged(mod, crystal) ? shootingSpot(mod, crystal) : null;
            spots.add(from);
            known.add(new Crystals.Crystal(crystal.distanceTo(mod.getPlayer()), from != null));
        }
        int next = Crystals.first(known);
        if (next < 0) return;
        target = crystals.get(next);
        spot = spots.get(next);
        ground = groundBeside(mod, target);
    }

    private static boolean canShoot(AltoClef mod) {
        return mod.getItemStorage().hasItem(Items.BOW) && mod.getItemStorage().hasItem(Items.ARROW);
    }

    private static List<EndCrystalEntity> crystals(AltoClef mod) {
        return mod.getEntityTracker().getTrackedEntities(EndCrystalEntity.class).stream()
                .filter(EndCrystalEntity::isAlive).toList();
    }

    private Task climb(AltoClef mod, EndCrystalEntity crystal) {
        // Once there are enough, forget the task. It would start again with the first block we place.
        if (collectBlocks != null && collectBlocks.isFinished()) collectBlocks = null;
        int height = crystal.getBlockY() - mod.getPlayer().getBlockY();
        if (collectBlocks == null && StorageHelper.getBuildingMaterialCount() < height) {
            collectBlocks = new GetBuildingMaterialsTask(height + SPARE_BLOCKS);
        }
        if (collectBlocks != null) {
            setDebugState("Collecting blocks for the pillar");
            return collectBlocks;
        }
        setDebugState("Climbing to crystal");
        if (crystal.isInRange(mod.getPlayer(), 7)) {
            mod.getControllerExtras().attack(crystal);
        }
        return new GetToBlockTask(crystal.getBlockPos().add(1, 0, 0), false);
    }

    private void shoot(AltoClef mod, EndCrystalEntity crystal) {
        setDebugState("Shooting crystal");
        ClientPlayerEntity player = mod.getPlayer();
        // The arrow inherits our speed, so stand still.
        mod.getClientBaritone().getPathingBehavior().cancelEverything();
        if (!mod.getSlotHandler().forceEquipItem(Items.BOW)) return;
        Vec3d target = crystal.getBoundingBox().getCenter();
        Rotation aim = new Rotation(LookHelper.getLookRotation(mod, target).getYaw(),
                (float) -pitchTo(player.getEyePos(), target));
        LookHelper.lookAt(aim);
        if (!nextShot.elapsed()) return;
        if (player.isUsingItem() && player.getItemUseTime() >= FULL_DRAW && player.isOnGround()) {
            mod.getInputControls().release(Input.CLICK_RIGHT);
            nextShot.reset();
        } else {
            mod.getInputControls().hold(Input.CLICK_RIGHT);
        }
    }

    private static void stopShooting(AltoClef mod) {
        if (mod.getPlayer().getActiveItem().isOf(Items.BOW)) mod.getInputControls().release(Input.CLICK_RIGHT);
    }

    private static double pitchTo(Vec3d eyes, Vec3d target) {
        return Bow.pitch(target.subtract(eyes).horizontalLength(), target.y - eyes.y);
    }

    /** Follows the arrow through the world, block by block. */
    private static boolean hasClearShot(AltoClef mod, Vec3d eyes, EndCrystalEntity crystal) {
        Vec3d target = crystal.getBoundingBox().getCenter();
        double distance = target.subtract(eyes).horizontalLength();
        double pitch = pitchTo(eyes, target);
        if (distance < Crystals.SAFE || Double.isNaN(pitch)) return false;
        Vec3d direction = target.subtract(eyes).multiply(1, 0, 1).normalize();
        Vec3d from = eyes;
        // Stop at the edge of the crystal, it burns on top of its own bedrock.
        for (double x = 1; x < distance - 1; x++) {
            Vec3d to = eyes.add(direction.multiply(x)).add(0, Bow.heightAt(pitch, x), 0);
            HitResult hit = mod.getWorld().raycast(new RaycastContext(from, to, RaycastContext.ShapeType.COLLIDER,
                    RaycastContext.FluidHandling.NONE, mod.getPlayer()));
            if (hit.getType() != HitResult.Type.MISS) return false;
            from = to;
        }
        return true;
    }

    /** @return a place on the ground, on the side of the island's center, or null */
    private static BlockPos shootingSpot(AltoClef mod, EndCrystalEntity crystal) {
        Vec3d target = crystal.getBoundingBox().getCenter();
        Vec3d inward = new Vec3d(-target.x, 0, -target.z).normalize();
        int radius = towerRadius(mod, crystal);
        for (int turn : TURNS) {
            Vec3d direction = inward.rotateY((float) Math.toRadians(turn));
            // The ground is not flat, so the second look uses its height at the spot found first.
            double eyes = groundBeside(mod, crystal) + EYES;
            for (int look = 0; look < 2; look++) {
                int distance = Crystals.standoff(target.y - eyes, radius);
                if (distance < 0) break;
                Vec3d spot = target.add(direction.multiply(distance + 1));
                BlockPos block = BlockPos.ofFloored(spot);
                int floor = WorldHelper.getGroundHeight(block.getX(), block.getZ());
                eyes = floor + 1 + EYES;
                if (look == 1 && mod.getWorld().getBlockState(block.withY(floor)).isSolid()
                        && hasClearShot(mod, new Vec3d(block.getX() + 0.5, eyes, block.getZ() + 0.5), crystal)) {
                    return block;
                }
            }
        }
        return null;
    }

    private static int towerRadius(AltoClef mod, EndCrystalEntity crystal) {
        BlockPos top = crystal.getBlockPos().down(2);
        int radius = 0;
        while (radius < 6 && mod.getWorld().getBlockState(top.east(radius + 1)).isOf(Blocks.OBSIDIAN)) radius++;
        return radius;
    }

    /** The island next to the tower, not where the bot came from: that can be a hole or the spawn platform. */
    private static int groundBeside(AltoClef mod, EndCrystalEntity crystal) {
        int away = towerRadius(mod, crystal) + 4;
        return Direction.Type.HORIZONTAL.stream().map(side -> crystal.getBlockPos().offset(side, away))
                .mapToInt(pos -> WorldHelper.getGroundHeight(pos.getX(), pos.getZ()) + 1).max().orElseThrow();
    }

    private static boolean isCaged(AltoClef mod, EndCrystalEntity crystal) {
        return Direction.Type.HORIZONTAL.stream().anyMatch(side ->
                mod.getWorld().getBlockState(crystal.getBlockPos().offset(side, 2)).isOf(Blocks.IRON_BARS));
    }

    @Override
    protected void onStop(Task interruptTask) {
        stopShooting(AltoClef.getInstance());
    }

    @Override
    public boolean isFinished() {
        return target == null && crystals(AltoClef.getInstance()).isEmpty();
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof DestroyCrystalsTask;
    }

    @Override
    protected String toDebugString() {
        return "Destroying end crystals";
    }
}
