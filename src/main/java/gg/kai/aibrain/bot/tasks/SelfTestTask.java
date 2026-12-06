package gg.kai.aibrain.bot.tasks;

import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.Blocks;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BlockBreaker;
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.TaskManager;

/**
 * Deterministic live test of the core primitives. No LLM involved: it proves
 * that the virtual player can place, mine with the correct tool, pick up the
 * drop and move on a real server.
 */
public final class SelfTestTask implements BotTask {
	private enum Phase { PREPARE, PLACE, MINE, PICKUP, MOVE, REPORT, DONE }

	private final BlockBreaker breaker = new BlockBreaker();
	private Phase phase = Phase.PREPARE;
	private int ticks;
	private BlockPos target;
	private int startCount;
	private double startX;
	private double startZ;
	private net.minecraft.world.phys.Vec3 moveTarget;
	private String equippedTool = "none";
	private boolean miningStarted;
	private boolean failed;
	private String detail = "";

	@Override
	public void tick(AIBrainPlayer bot) {
		ticks++;
		switch (phase) {
			case PREPARE -> prepare(bot);
			case PLACE -> place(bot);
			case MINE -> mine(bot);
			case PICKUP -> pickup(bot);
			case MOVE -> move(bot);
			case REPORT -> report(bot);
			case DONE -> {
			}
		}
	}

	private void prepare(AIBrainPlayer bot) {
		MinecraftServer server = bot.level().getServer();
		server.getCommands().performPrefixedCommand(server.createCommandSourceStack(),
			"give " + bot.getGameProfile().name() + " minecraft:oak_log 4");
		server.getCommands().performPrefixedCommand(server.createCommandSourceStack(),
			"give " + bot.getGameProfile().name() + " minecraft:iron_axe 1");
		target = chooseTarget(bot.blockPosition(), pos -> BotActions.isPassable(bot.level(), pos));
		if (target == null) {
			fail("no free spot with solid support 2 blocks around " + bot.blockPosition());
			return;
		}
		if (BotActions.findItemSlot(bot, Items.OAK_LOG) < 0) {
			fail("no oak_log in inventory after give");
			return;
		}
		bot.getInventory().setSelectedSlot(BotActions.findItemSlot(bot, Items.OAK_LOG));
		startCount = BotActions.countItem(bot, Items.OAK_LOG);
		startX = bot.getX();
		startZ = bot.getZ();
		phase = Phase.PLACE;
		ticks = 0;
	}

	/**
	 * First spot two blocks away that is free AND has a solid block below it to
	 * place against. The old fallback was inverted (it left a spot because its
	 * support was solid) and failed on any slope.
	 */
	static BlockPos chooseTarget(BlockPos origin, java.util.function.Predicate<BlockPos> passable) {
		int[][] offsets = {{2, 0}, {-2, 0}, {0, 2}, {0, -2}};
		for (int[] o : offsets) {
			BlockPos candidate = origin.offset(o[0], 0, o[1]);
			if (passable.test(candidate) && !passable.test(candidate.below())) {
				return candidate;
			}
		}
		return null;
	}

	private void place(AIBrainPlayer bot) {
		if (ticks > 20) {
			fail("timeout placing block");
			return;
		}
		if (bot.level().getBlockState(target).is(Blocks.OAK_LOG)) {
			phase = Phase.MINE;
			ticks = 0;
			return;
		}
		if (ticks == 1 && !BotActions.placeBlock(bot, target)) {
			fail("placeBlock returned false at " + target);
		}
	}

	private void mine(AIBrainPlayer bot) {
		if (!miningStarted) {
			miningStarted = true;
			if (!breaker.start(bot, target)) {
				fail("breaker rejected target: " + breaker.error());
				return;
			}
			ItemStack inHand = bot.getMainHandItem();
			equippedTool = inHand.isEmpty() ? "empty hand" : inHand.getItem().toString();
			if (!inHand.is(Items.IRON_AXE)) {
				fail("auto tool selection equipped " + equippedTool + " instead of minecraft:iron_axe");
				return;
			}
			return;
		}
		boolean gone = breaker.tick(bot);
		if (breaker.isFailed()) {
			fail("mining failed: " + breaker.error());
			return;
		}
		if (gone) {
			phase = Phase.PICKUP;
			ticks = 0;
		}
	}

	private void pickup(AIBrainPlayer bot) {
		// The drop spawns with a pickup delay (~10 ticks); a single attempt right
		// after the break never succeeded, and the old count check (>= 1) hid it.
		BotActions.pickupNearbyItems(bot, 3.0);
		if (BotActions.countItem(bot, Items.OAK_LOG) >= startCount) {
			phase = Phase.MOVE;
			ticks = 0;
		} else if (ticks > 60) {
			fail("drop not picked up within 60 ticks (oak_log " + startCount + "->"
				+ BotActions.countItem(bot, Items.OAK_LOG) + ")");
		}
	}

	private void move(AIBrainPlayer bot) {
		if (moveTarget == null) {
			moveTarget = bot.position().add(0.0, 0.0, 3.0);
		}
		if (ticks > 120) {
			fail("timeout moving");
			return;
		}
		boolean arrived = BotActions.moveStep(bot, moveTarget, 0.3);
		if (arrived) {
			phase = Phase.REPORT;
			ticks = 0;
		}
	}

	private void report(AIBrainPlayer bot) {
		double moved = Math.sqrt(Math.pow(bot.getX() - startX, 2) + Math.pow(bot.getZ() - startZ, 2));
		int endCount = BotActions.countItem(bot, Items.OAK_LOG);
		boolean blockGone = bot.level().getBlockState(target).isAir();
		if (!blockGone) {
			fail("block still present at end");
			return;
		}
		if (moved < 1.0) {
			fail(String.format("moved only %.2f blocks", moved));
			return;
		}
		if (endCount < startCount) {
			fail("oak_log was not picked up (" + startCount + "->" + endCount + ")");
			return;
		}
		detail = String.format("placed+mined oak_log at %s with %s, moved %.2f blocks, oak_log %d->%d",
			target, equippedTool, moved, startCount, endCount);
		TaskManager.setLastResult("OK selftest: " + detail);
		MinecraftServer server = bot.level().getServer();
		server.getPlayerList().broadcastSystemMessage(Component.literal("[AIBrain] SELFTEST PASS: " + detail), false);
		AIBrainMod.LOGGER.info("SELFTEST PASS: {}", detail);
		phase = Phase.DONE;
	}

	private void fail(String reason) {
		failed = true;
		detail = reason;
		TaskManager.setLastResult("FAIL selftest: " + reason);
		AIBrainMod.LOGGER.error("SELFTEST FAIL: {}", reason);
		phase = Phase.DONE;
	}

	@Override
	public boolean isDone() {
		return phase == Phase.DONE;
	}

	@Override
	public boolean isFailed() {
		return failed;
	}

	@Override
	public String status() {
		return "selftest[" + phase + (detail.isBlank() ? "" : ": " + detail) + "]";
	}

	@Override
	public String resultJson() {
		return detail.isBlank() ? status() : "selftest: " + detail;
	}

	@Override
	public void cancel(AIBrainPlayer bot) {
		breaker.cancel(bot);
	}
}
