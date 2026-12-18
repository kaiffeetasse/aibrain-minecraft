package adris.altoclef.control;

import adris.altoclef.AltoClef;
import adris.altoclef.eventbus.EventBus;
import adris.altoclef.eventbus.events.BlockBreakingCancelEvent;
import adris.altoclef.eventbus.events.BlockBreakingEvent;
import net.minecraft.entity.Entity;
import net.minecraft.entity.player.PlayerEntity;
import net.minecraft.item.SwordItem;
import net.minecraft.network.packet.c2s.play.ClientCommandC2SPacket;
import net.minecraft.util.Hand;
import net.minecraft.util.math.BlockPos;

public class PlayerExtraController {

    private final AltoClef mod;
    private BlockPos blockBreakPos;
    private double blockBreakProgress;

    public PlayerExtraController(AltoClef mod) {
        this.mod = mod;

        EventBus.subscribe(BlockBreakingEvent.class, evt -> onBlockBreak(evt.blockPos, evt.progress));
        EventBus.subscribe(BlockBreakingCancelEvent.class, evt -> onBlockStopBreaking());
    }

    private void onBlockBreak(BlockPos pos, double progress) {
        blockBreakPos = pos;
        blockBreakProgress = progress;
    }

    private void onBlockStopBreaking() {
        blockBreakPos = null;
        blockBreakProgress = 0;
    }

    public BlockPos getBreakingBlockPos() {
        return blockBreakPos;
    }

    public boolean isBreakingBlock() {
        return blockBreakPos != null;
    }

    public double getBreakingBlockProgress() {
        return blockBreakProgress;
    }

    public boolean inRange(Entity entity) {
        return mod.getPlayer().isInRange(entity, mod.getModSettings().getEntityReachRange());
    }

    /** B3: Spieler greift er nie an. Steht einer neben dem Ziel, schlaegt er im Sprint zu: dann gibt es keinen Rundumschlag. */
    public void attack(Entity entity) {
        if (entity instanceof PlayerEntity || !inRange(entity)) return;
        boolean spare = playerBeside(entity);
        var network = mod.getPlayer().networkHandler;
        if (spare) network.sendPacket(new ClientCommandC2SPacket(mod.getPlayer(), ClientCommandC2SPacket.Mode.START_SPRINTING));
        mod.getController().attackEntity(mod.getPlayer(), entity);
        mod.getPlayer().swingHand(Hand.MAIN_HAND);
        if (spare && !mod.getPlayer().isSprinting()) {
            network.sendPacket(new ClientCommandC2SPacket(mod.getPlayer(), ClientCommandC2SPacket.Mode.STOP_SPRINTING));
        }
    }

    /** Wuerde ein Rundumschlag mit dem Schwert einen anderen Spieler treffen? Etwas weiter gefasst als im Spiel. */
    private boolean playerBeside(Entity target) {
        if (!(mod.getPlayer().getMainHandStack().getItem() instanceof SwordItem)) return false;
        var reach = target.getBoundingBox().expand(1.5, 0.5, 1.5);
        return mod.getWorld().getPlayers().stream().anyMatch(other -> other != mod.getPlayer()
                && other.getBoundingBox().intersects(reach) && mod.getPlayer().squaredDistanceTo(other) < 16);
    }
}
