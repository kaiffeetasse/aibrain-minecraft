package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.movement.GetToEntityTask;
import adris.altoclef.tasksystem.Task;
import adris.altoclef.util.helpers.LookHelper;
import adris.altoclef.util.helpers.StorageHelper;
import java.util.List;
import net.minecraft.client.MinecraftClient;
import net.minecraft.entity.Entity;
import net.minecraft.entity.passive.VillagerEntity;
import net.minecraft.item.Item;
import net.minecraft.item.ItemStack;
import net.minecraft.network.packet.c2s.play.SelectMerchantTradeC2SPacket;
import net.minecraft.registry.Registries;
import net.minecraft.screen.MerchantScreenHandler;
import net.minecraft.screen.slot.SlotActionType;
import net.minecraft.util.Hand;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Box;
import net.minecraft.util.math.Vec3d;
import net.minecraft.village.TradeOffer;
import net.minecraft.village.TradeOfferList;

/** M5.4: geht zum naechsten Dorfbewohner und nimmt das erste bezahlbare Angebot an. */
public class TradeTask extends Task {
    private enum State { SEEK, WALK, OPEN, SELECT, WAIT_SELECT, CLICK, WAIT_CLICK, DONE }

    private State state = State.SEEK;
    private VillagerEntity villager;
    private int ticks;
    private int stateTicks;
    private int clicks;
    private int offerIndex = -1;
    private Item sellItem;
    private int beforeSell;
    private int gained;
    private String resultItem;
    private BlockPos resultPos;
    private boolean done;

    public String tradedItem() {
        return resultItem;
    }

    public int tradedCount() {
        return gained;
    }

    public BlockPos resultPos() {
        return resultPos;
    }

    private VillagerEntity nearest(AltoClef mod) {
        Vec3d from = mod.getPlayer().getPos();
        Box box = new Box(from.add(-24, -12, -24), from.add(24, 12, 24));
        List<VillagerEntity> found = mod.getWorld().getEntitiesByClass(VillagerEntity.class, box, Entity::isAlive);
        VillagerEntity best = null;
        double bestDist = Double.POSITIVE_INFINITY;
        for (VillagerEntity v : found) {
            double d = v.squaredDistanceTo(from);
            if (d < bestDist) {
                bestDist = d;
                best = v;
            }
        }
        return best;
    }

    private void close() {
        if (MinecraftClient.getInstance().player != null
                && MinecraftClient.getInstance().player.currentScreenHandler instanceof MerchantScreenHandler) {
            StorageHelper.closeScreen();
        }
    }

    @Override
    protected void onStart() {
        state = State.SEEK;
        villager = null;
        ticks = 0;
        stateTicks = 0;
        clicks = 0;
        offerIndex = -1;
        sellItem = null;
        beforeSell = 0;
        gained = 0;
        resultItem = null;
        resultPos = null;
        done = false;
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (state == State.DONE) return null;
        switch (state) {
            case SEEK -> {
                villager = nearest(mod);
                if (villager == null) {
                    setDebugState("Suche Dorfbewohner");
                    if (++ticks > 200) {
                        done = true;
                        state = State.DONE;
                    }
                    return null;
                }
                state = State.WALK;
                stateTicks = 0;
                return null;
            }
            case WALK -> {
                if (villager == null || !villager.isAlive()) {
                    state = State.SEEK;
                    return null;
                }
                double d = villager.squaredDistanceTo(mod.getPlayer());
                if (d <= 2.2 * 2.2) {
                    setDebugState("Oeffne Handel");
                    LookHelper.lookAt(mod, villager.getEyePos());
                    state = State.OPEN;
                    stateTicks = 0;
                    return null;
                }
                setDebugState("Gehe zum Dorfbewohner");
                if (++stateTicks > 300) {
                    state = State.SEEK;
                    stateTicks = 0;
                    return null;
                }
                return new GetToEntityTask(villager, 1.8, false);
            }
            case OPEN -> {
                if (mod.getPlayer().currentScreenHandler instanceof MerchantScreenHandler) {
                    setDebugState("Handel offen");
                    state = State.SELECT;
                    stateTicks = 0;
                    return null;
                }
                if (villager != null && villager.isAlive()) {
                    LookHelper.lookAt(mod, villager.getEyePos());
                    if (stateTicks % 10 == 2) {
                        mod.getController().interactEntity(mod.getPlayer(), villager, Hand.MAIN_HAND);
                        mod.getPlayer().swingHand(Hand.MAIN_HAND);
                    }
                }
                if (++stateTicks > 100) {
                    state = State.WALK;
                    stateTicks = 0;
                }
                return null;
            }
            case SELECT -> {
                if (!(mod.getPlayer().currentScreenHandler instanceof MerchantScreenHandler handler)) {
                    state = State.OPEN;
                    stateTicks = 0;
                    return null;
                }
                TradeOfferList offers = handler.getRecipes();
                boolean selected = false;
                for (int i = 0; i < offers.size(); i++) {
                    TradeOffer offer = offers.get(i);
                    if (offer.isDisabled() || offer.getUses() >= offer.getMaxUses()) continue;
                    if (offer.getSecondBuyItem().isPresent()) continue;
                    ItemStack buy = offer.getDisplayedFirstBuyItem();
                    if (buy.isEmpty()) continue;
                    if (offer.isDisabled()) continue;
                    if (mod.getItemStorage().getItemCount(buy.getItem()) < buy.getCount()) continue;
                    ItemStack sell = offer.getSellItem();
                    if (sell.isEmpty()) continue;
                    offerIndex = i;
                    sellItem = sell.getItem();
                    beforeSell = mod.getItemStorage().getItemCount(sellItem);
                    handler.setRecipeIndex(i);
                    handler.switchTo(i);
                    if (MinecraftClient.getInstance().getNetworkHandler() != null) {
                        MinecraftClient.getInstance().getNetworkHandler().sendPacket(new SelectMerchantTradeC2SPacket(i));
                    }
                    state = State.WAIT_SELECT;
                    stateTicks = 0;
                    selected = true;
                    break;
                }
                if (!selected) {
                    setDebugState("Kein Angebot");
                    if (++stateTicks > 40) {
                        close();
                        done = true;
                        state = State.DONE;
                    }
                }
                return null;
            }
            case WAIT_SELECT -> {
                if (++stateTicks >= 10) {
                    clicks = 0;
                    state = State.CLICK;
                    stateTicks = 0;
                }
                return null;
            }
            case CLICK -> {
                if (!(mod.getPlayer().currentScreenHandler instanceof MerchantScreenHandler handler)) {
                    state = State.OPEN;
                    stateTicks = 0;
                    return null;
                }
                setDebugState("Handle");
                mod.getController().clickSlot(handler.syncId, 2, 0, SlotActionType.QUICK_MOVE, mod.getPlayer());
                state = State.WAIT_CLICK;
                stateTicks = 0;
                return null;
            }
            case WAIT_CLICK -> {
                if (++stateTicks < 10) return null;
                int now = sellItem == null ? 0 : mod.getItemStorage().getItemCount(sellItem);
                if (sellItem != null && now > beforeSell) {
                    gained = now - beforeSell;
                    resultItem = Registries.ITEM.getId(sellItem).getPath();
                    resultPos = villager != null ? villager.getBlockPos() : mod.getPlayer().getBlockPos();
                    close();
                    done = true;
                    state = State.DONE;
                    return null;
                }
                if (++clicks < 3) {
                    state = State.CLICK;
                    stateTicks = 0;
                } else {
                    close();
                    done = true;
                    state = State.DONE;
                }
                return null;
            }
            default -> {
                return null;
            }
        }
    }

    @Override
    protected void onStop(Task interruptTask) {
        close();
    }

    @Override
    public boolean isFinished() {
        return done;
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof TradeTask;
    }

    @Override
    protected String toDebugString() {
        return "Trade with a villager";
    }
}
