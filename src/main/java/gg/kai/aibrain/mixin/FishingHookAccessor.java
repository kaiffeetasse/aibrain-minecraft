package gg.kai.aibrain.mixin;

import net.minecraft.world.entity.projectile.FishingHook;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

/**
 * Read access to the bobber's bite flag.
 *
 * <p>{@code FishingHook.biting} is private and has no getter, but it is the only
 * honest signal that a fish has taken the hook. Reeling in on a timer instead
 * retrieves the bobber early and catches nothing — the first fishing run
 * (2026-12-07 10:01) could not fish at all because no tool cast the rod; the
 * second problem right behind it is timing the reel-in.</p>
 */
@Mixin(FishingHook.class)
public interface FishingHookAccessor {
	@Accessor("biting")
	boolean aibrain$biting();
}
