package gg.kai.aibrain.bot;

import com.google.gson.JsonObject;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;

/** Inventory helpers shared by tools and tasks. */
public final class InventoryTools {
	private InventoryTools() {
	}

	public static int count(AIBrainPlayer bot, Item item) {
		int total = 0;
		for (int slot = 0; slot < bot.getInventory().getContainerSize(); slot++) {
			ItemStack stack = bot.getInventory().getItem(slot);
			if (!stack.isEmpty() && stack.is(item)) {
				total += stack.getCount();
			}
		}
		return total;
	}

	public static int findSlot(AIBrainPlayer bot, Item item) {
		for (int slot = 0; slot < bot.getInventory().getContainerSize(); slot++) {
			ItemStack stack = bot.getInventory().getItem(slot);
			if (!stack.isEmpty() && stack.is(item)) {
				return slot;
			}
		}
		return -1;
	}

	/** Puts the item in the main hand, swapping it in from the backpack if needed. */
	public static boolean select(AIBrainPlayer bot, Item item) {
		int slot = findSlot(bot, item);
		if (slot < 0) {
			return false;
		}
		if (slot < 9) {
			bot.getInventory().setSelectedSlot(slot);
			return true;
		}
		int selected = bot.getInventory().getSelectedSlot();
		ItemStack hotbar = bot.getInventory().getItem(selected);
		ItemStack stack = bot.getInventory().getItem(slot);
		bot.getInventory().setItem(selected, stack);
		bot.getInventory().setItem(slot, hotbar);
		bot.getInventory().setSelectedSlot(selected);
		bot.getInventory().setChanged();
		return true;
	}

	public static JsonObject summary(AIBrainPlayer bot) {
		JsonObject inventory = new JsonObject();
		for (int slot = 0; slot < bot.getInventory().getContainerSize(); slot++) {
			ItemStack stack = bot.getInventory().getItem(slot);
			if (stack.isEmpty()) {
				continue;
			}
			String id = BuiltInRegistries.ITEM.getKey(stack.getItem()).toString();
			inventory.addProperty(id, inventory.has(id) ? inventory.get(id).getAsInt() + stack.getCount() : stack.getCount());
		}
		return inventory;
	}

	public static String heldItem(AIBrainPlayer bot) {
		ItemStack stack = bot.getMainHandItem();
		return stack.isEmpty() ? "empty" : BuiltInRegistries.ITEM.getKey(stack.getItem()).toString();
	}
}
