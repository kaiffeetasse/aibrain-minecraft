package adris.altoclef.mixins;

import adris.altoclef.eventbus.EventBus;
import adris.altoclef.eventbus.events.SlotClickChangedEvent;
import net.minecraft.entity.player.PlayerEntity;
import net.minecraft.item.ItemStack;
import net.minecraft.screen.ScreenHandler;
import net.minecraft.screen.slot.Slot;
import net.minecraft.screen.slot.SlotActionType;
import net.minecraft.util.collection.DefaultedList;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

import java.util.ArrayList;
import java.util.List;

/**
 * Meldet, was ein Klick in einem Fenster veraendert hat. Haengte frueher nur am Aufruf, mit dem internalOnSlotClick sich
 * selbst aufruft. Normale Klicks gingen daran vorbei, und ContainerStoredTracker zaehlte nie etwas (B20.3).
 */
@Mixin(ScreenHandler.class)
public abstract class SlotClickMixin {
    @Shadow
    @Final
    public DefaultedList<Slot> slots;

    @Unique
    private List<ItemStack> buildmateBefore;

    @Inject(method = "onSlotClick", at = @At("HEAD"))
    private void beforeClick(int slotIndex, int button, SlotActionType actionType, PlayerEntity player, CallbackInfo ci) {
        buildmateBefore = new ArrayList<>(slots.size());
        for (Slot slot : slots) buildmateBefore.add(slot.getStack().copy());
    }

    @Inject(method = "onSlotClick", at = @At("RETURN"))
    private void afterClick(int slotIndex, int button, SlotActionType actionType, PlayerEntity player, CallbackInfo ci) {
        List<ItemStack> before = buildmateBefore;
        buildmateBefore = null;
        if (before == null) return;
        for (int i = 0; i < before.size() && i < slots.size(); i++) {
            ItemStack after = slots.get(i).getStack();
            if (!ItemStack.areEqual(before.get(i), after)) {
                adris.altoclef.util.slots.Slot slot = adris.altoclef.util.slots.Slot.getFromCurrentScreen(i);
                if (slot == null) return; // Fenster, das AltoClef nicht kennt, etwa ein Haendler
                EventBus.publish(new SlotClickChangedEvent(slot, before.get(i), after.copy()));
            }
        }
    }
}
