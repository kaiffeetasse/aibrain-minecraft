package adris.altoclef.mixins;

import adris.altoclef.eventbus.EventBus;
import adris.altoclef.eventbus.events.BlockInteractEvent;
import net.minecraft.client.network.ClientPlayerEntity;
import net.minecraft.client.network.ClientPlayerInteractionManager;
import net.minecraft.client.world.ClientWorld;
import net.minecraft.util.ActionResult;
import net.minecraft.util.Hand;
import net.minecraft.util.hit.BlockHitResult;
import net.minecraft.util.math.BlockPos;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(ClientPlayerInteractionManager.class)
public final class ClientInteractWithBlockMixin {
    @Unique
    private BlockPos buildmatePlacedPos;
    @Unique
    private boolean buildmateWasAir;

    @Inject(
            method = "interactBlock",
            at = @At("HEAD")
    )

    //#if MC >= 11904
    private void onClientBlockInteract(ClientPlayerEntity player, Hand hand, BlockHitResult hitResult, CallbackInfoReturnable<ActionResult> ci) {
    //#else
    //$$ private void onClientBlockInteract(ClientPlayerEntity player, ClientWorld world, Hand hand, BlockHitResult hitResult, CallbackInfoReturnable<ActionResult> cir) {
    //#endif
        //Debug.logMessage("(client) INTERACTED WITH: " + (hitResult != null? hitResult.getBlockPos() : "(nothing)"));
        if (hitResult != null) {
            EventBus.publish(new BlockInteractEvent(hitResult));
            buildmatePlacedPos = hitResult.getBlockPos().offset(hitResult.getSide());
            buildmateWasAir = !player.getWorld().getBlockState(buildmatePlacedPos).isSolidBlock(player.getWorld(), buildmatePlacedPos);
        } else {
            buildmatePlacedPos = null;
        }

    }

    @Inject(
            method = "interactBlock",
            at = @At("RETURN")
    )
    //#if MC >= 11904
    private void onClientBlockPlaced(ClientPlayerEntity player, Hand hand, BlockHitResult hitResult, CallbackInfoReturnable<ActionResult> ci) {
    //#else
    //$$ private void onClientBlockPlaced(ClientPlayerEntity player, ClientWorld world, Hand hand, BlockHitResult hitResult, CallbackInfoReturnable<ActionResult> cir) {
    //#endif
        if (buildmatePlacedPos == null || ci.getReturnValue() != ActionResult.SUCCESS) return;
        if (buildmateWasAir && player.getWorld().getBlockState(buildmatePlacedPos).isSolidBlock(player.getWorld(), buildmatePlacedPos)) {
            gg.kai.body.BuildGuard.placed(buildmatePlacedPos);
        }
        buildmatePlacedPos = null;
    }
}
