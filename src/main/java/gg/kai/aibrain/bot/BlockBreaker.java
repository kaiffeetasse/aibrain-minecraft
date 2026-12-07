package gg.kai.aibrain.bot;

import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.ai.attributes.AttributeModifier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;

import gg.kai.aibrain.AIBrainMod;

/**
 * Deterministic block breaking for a client-less player.
 *
 * <p>Vanilla advances break progress from packets the client sends. A fake
 * player has no client, so this class advances exactly the value the server
 * would have computed from those packets:
 * {@link BlockState#getDestroyProgress} already encodes hardness, the equipped
 * tool, enchantments, haste and water. Once the accumulated progress reaches
 * 1.0 the vanilla {@code ServerPlayerGameMode#destroyBlock} performs the break,
 * so drops, tool damage, statistics and exhaustion stay vanilla.</p>
 *
 * <p>No rendering, no vision, no input simulation: one float per tick.</p>
 */
public final class BlockBreaker {
	private static final int HOTBAR_SIZE = 9;

	private BlockPos target;
	private float progress;
	private int ticks;
	private int maxTicks;
	private int lastStage = -1;
	private boolean finished;
	private String error;

	public BlockPos target() {
		return target;
	}

	public float progress() {
		return Math.min(1.0f, progress);
	}

	public boolean isFinished() {
		return finished;
	}

	public boolean isFailed() {
		return error != null;
	}

	public String error() {
		return error;
	}

	public String status() {
		if (target == null) {
			return "idle";
		}
		if (finished) {
			return isFailed() ? "failed: " + error : "done";
		}
		return String.format("mining %s %.0f%%", target.toShortString(), progress * 100.0f);
	}

	/** Starts breaking the given block. Returns true when work is possible. */
	public boolean start(AIBrainPlayer bot, BlockPos pos) {
		this.target = pos.immutable();
		this.progress = 0.0f;
		this.ticks = 0;
		this.maxTicks = 1200;
		this.lastStage = -1;
		this.finished = false;
		this.error = null;
		this.botIdForOverlay = bot.getId();

		ServerLevel level = bot.level();
		BlockState state = level.getBlockState(target);
		if (state.isAir()) {
			finished = true;
			return true;
		}
		if (!bot.isWithinBlockInteractionRange(target, 1.0)) {
			return fail(bot, "target out of reach");
		}
		if (!level.mayInteract(bot, target)
			|| bot.blockActionRestricted(level, target, bot.gameMode.getGameModeForPlayer())) {
			return fail(bot, "not allowed to break " + target.toShortString());
		}

		equipBestTool(bot, state);
		BotActions.lookAt(bot, Vec3.atCenterOf(target));

		// Vanilla needs ceil(1 / progressPerTick) ticks; add a small margin so a
		// mismatch in enchantment/haste rounding does not abort a valid break.
		float delta = state.getDestroyProgress(bot, level, target);
		if (delta > 0.0f) {
			this.maxTicks = Math.min(1200, (int) Math.ceil(1.0f / delta) + 40);
		}
		return true;
	}

	/** Advances one tick. Returns true when the block is gone. */
	public boolean tick(AIBrainPlayer bot) {
		if (finished) {
			return true;
		}
		if (target == null) {
			return fail(bot, "no target");
		}

		ServerLevel level = bot.level();
		BlockState state = level.getBlockState(target);
		if (state.isAir()) {
			clearOverlay(level);
			finished = true;
			return true;
		}

		ticks++;
		if (ticks > maxTicks) {
			clearOverlay(level);
			return fail(bot, String.format("timeout after %d ticks, block still %s (progress %.2f)",
				ticks, state.getBlock(), progress));
		}
		if (!bot.isWithinBlockInteractionRange(target, 1.0)) {
			clearOverlay(level);
			return fail(bot, "moved out of reach");
		}

		if (bot.gameMode.isCreative()) {
			bot.gameMode.destroyBlock(target);
			finished = true;
			return level.getBlockState(target).isAir();
		}

		float delta = state.getDestroyProgress(bot, level, target);
		if (delta <= 0.0f) {
			return fail(bot, "block cannot be broken by this player: " + state.getBlock());
		}
		progress += delta;
		BotActions.lookAt(bot, Vec3.atCenterOf(target));

		// Crack overlay so other players see the same progress a real miner shows.
		int stage = (int) (progress * 10.0f);
		if (stage != lastStage && stage < 10) {
			level.destroyBlockProgress(bot.getId(), target, stage);
			lastStage = stage;
		}

		if (progress >= 1.0f) {
			clearOverlay(level);
			boolean broke = bot.gameMode.destroyBlock(target);
			finished = true;
			if (!broke && !level.getBlockState(target).isAir()) {
				error = "destroyBlock was rejected at " + target.toShortString();
				AIBrainMod.LOGGER.warn("BlockBreaker: {}", error);
				return false;
			}
			return true;
		}
		return false;
	}

	/** Stops breaking and clears the crack overlay. */
	public void cancel(AIBrainPlayer bot) {
		if (target != null && bot.level() instanceof ServerLevel level) {
			clearOverlay(level);
		}
		finished = true;
	}

	private void clearOverlay(ServerLevel level) {
		if (target != null && lastStage >= 0) {
			level.destroyBlockProgress(botIdForOverlay, target, -1);
			lastStage = -1;
		}
	}

	// Overlay ids are per-entity; the field avoids threading a player through
	// private helpers. Set on start/tick.
	private int botIdForOverlay = -1;

	private boolean fail(AIBrainPlayer bot, String reason) {
		this.error = reason;
		this.finished = true;
		AIBrainMod.LOGGER.warn("BlockBreaker failed: {} (target {})", reason, target);
		return false;
	}

	/**
	 * Picks the fastest correct tool for the block. A player does the same
	 * thing; doing it automatically keeps tasks fast without the LLM having to
	 * micro-manage hotbar slots.
	 */
	public static int bestToolSlot(AIBrainPlayer bot, BlockState state) {
		Inventory inventory = bot.getInventory();
		int bestSlot = -1;
		float bestScore = -1.0f;
		for (int slot = 0; slot < 36; slot++) {
			ItemStack stack = inventory.getItem(slot);
			if (stack.isEmpty()) {
				continue;
			}
			if (stack.isDamageableItem() && stack.getMaxDamage() - stack.getDamageValue() <= 1) {
				continue; // never finish off the last durability point
			}
			float speed = stack.getDestroySpeed(state);
			boolean correct = stack.isCorrectToolForDrops(state);
			float score = speed + (correct ? 64.0f : 0.0f);
			if (score > bestScore) {
				bestScore = score;
				bestSlot = slot;
			}
		}
		// A bare hand has speed 1 and needs no item; only report a slot when it
		// is actually better than mining by hand.
		if (bestSlot >= 0 && bestScore <= 1.0f) {
			return -1;
		}
		return bestSlot;
	}

	/**
	 * Hotbar slot to hold when mining by hand, so a sword or tool is not worn
	 * out on blocks it does not speed up. Keeps the selected slot if it is empty
	 * or holds a non-damageable item; otherwise the first empty slot, then the
	 * first non-damageable item, else -1.
	 */
	static int bareHandSlot(int selected, boolean[] empty, boolean[] damageable) {
		if (empty[selected] || !damageable[selected]) {
			return selected;
		}
		for (int i = 0; i < HOTBAR_SIZE; i++) {
			if (empty[i]) {
				return i;
			}
		}
		for (int i = 0; i < HOTBAR_SIZE; i++) {
			if (!damageable[i]) {
				return i;
			}
		}
		return -1;
	}

	private static void equipBareHand(Inventory inventory) {
		boolean[] empty = new boolean[HOTBAR_SIZE];
		boolean[] damageable = new boolean[HOTBAR_SIZE];
		for (int i = 0; i < HOTBAR_SIZE; i++) {
			ItemStack stack = inventory.getItem(i);
			empty[i] = stack.isEmpty();
			damageable[i] = stack.isDamageableItem();
		}
		int selected = inventory.getSelectedSlot();
		int slot = bareHandSlot(selected, empty, damageable);
		if (slot >= 0) {
			inventory.setSelectedSlot(slot);
			return;
		}
		for (int i = HOTBAR_SIZE; i < 36; i++) {
			if (inventory.getItem(i).isEmpty()) {
				AIBrainMod.LOGGER.info("BlockBreaker: moved {} from hotbar slot {} to backpack slot {} to mine by hand",
					inventory.getItem(selected), selected, i);
				inventory.setItem(i, inventory.getItem(selected));
				inventory.setItem(selected, ItemStack.EMPTY);
				inventory.setChanged();
				return;
			}
		}
	}

	/** Equips the best tool into the main hand, swapping from the backpack if needed. */
	public static void equipBestTool(AIBrainPlayer bot, BlockState state) {
		int slot = bestToolSlot(bot, state);
		Inventory inventory = bot.getInventory();
		if (slot < 0) {
			equipBareHand(inventory);
			return;
		}
		equipSlot(inventory, slot);
	}

	/** Brings the stack in {@code slot} (0..35) into the main hand, swapping from the backpack if needed. */
	static void equipSlot(Inventory inventory, int slot) {
		if (slot < HOTBAR_SIZE) {
			inventory.setSelectedSlot(slot);
			return;
		}
		int selected = inventory.getSelectedSlot();
		ItemStack hotbarStack = inventory.getItem(selected);
		ItemStack toolStack = inventory.getItem(slot);
		inventory.setItem(selected, toolStack);
		inventory.setItem(slot, hotbarStack);
		inventory.setSelectedSlot(selected);
		inventory.setChanged();
	}

	/**
	 * Slot (0..35) with the highest melee damage, or -1 when nothing beats the
	 * bare hand. {@code damage[i]} is the main-hand attack damage bonus of slot
	 * i; {@code spent[i]} marks stacks with at most one durability left.
	 */
	static int bestWeaponSlot(double[] damage, boolean[] spent) {
		int best = -1;
		double bestDamage = 0.0;
		for (int i = 0; i < damage.length; i++) {
			if (!spent[i] && damage[i] > bestDamage) {
				bestDamage = damage[i];
				best = i;
			}
		}
		return best;
	}

	/** Equips the strongest melee weapon, if any beats the bare hand. */
	public static void equipBestWeapon(AIBrainPlayer bot) {
		Inventory inventory = bot.getInventory();
		double[] damage = new double[36];
		boolean[] spent = new boolean[36];
		for (int i = 0; i < 36; i++) {
			ItemStack stack = inventory.getItem(i);
			if (stack.isEmpty()) {
				continue;
			}
			spent[i] = stack.isDamageableItem() && stack.getMaxDamage() - stack.getDamageValue() <= 1;
			double[] sum = {0.0};
			stack.forEachModifier(EquipmentSlot.MAINHAND, (attribute, modifier) -> {
				if (attribute.is(Attributes.ATTACK_DAMAGE.unwrapKey().orElseThrow())
					&& modifier.operation() == AttributeModifier.Operation.ADD_VALUE) {
					sum[0] += modifier.amount();
				}
			});
			damage[i] = sum[0];
		}
		int slot = bestWeaponSlot(damage, spent);
		if (slot >= 0) {
			equipSlot(inventory, slot);
		}
	}
}
