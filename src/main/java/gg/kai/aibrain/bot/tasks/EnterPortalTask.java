package gg.kai.aibrain.bot.tasks;

import net.minecraft.core.BlockPos;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;

import java.util.List;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.util.BlockScan;

/**
 * Walks into a nether portal and waits until the dimension actually changes.
 * Vanilla handles the teleport; this task only keeps the bot standing inside
 * the portal block instead of walking out again on the next tick.
 */
public final class EnterPortalTask implements BotTask {
	private final double searchRadius;
	private BlockPos portal;
	private int ticks;
	private boolean done;
	private boolean failed;
	private boolean placed;
	private boolean travelled;
	private String reportDimension;
	private String reason = "";
	private String result;
	private ResourceKey<Level> origin;

	public EnterPortalTask(double searchRadius) {
		this.searchRadius = Math.max(3.0, Math.min(16.0, searchRadius));
	}

	@Override
	public void tick(AIBrainPlayer tickingBot) {
		// A dimension change can replace the ServerPlayer instance; always work
		// with the currently registered bot instead of a stale reference.
		AIBrainPlayer current = gg.kai.aibrain.bot.BotManager.getBot();
		if (current != null) {
			tickingBot = current;
		}
		final AIBrainPlayer bot = tickingBot;
		if (done) {
			return;
		}
		ticks++;
		if (origin == null) {
			origin = bot.level().dimension();
		}
		if (!bot.level().dimension().equals(origin)) {
			finish(true, "travelled to " + bot.level().dimension().identifier());
			return;
		}
		if (ticks > 400) {
			finish(false, "portal did not teleport within 20 seconds");
			return;
		}
		if (portal == null) {
			List<BlockPos> found = BlockScan.find(bot.level(), bot.blockPosition(),
				(int) Math.ceil(searchRadius), state -> state.is(Blocks.NETHER_PORTAL), 1);
			if (found.isEmpty()) {
				finish(false, "no nether portal within " + (int) searchRadius + " blocks");
				return;
			}
			portal = found.getFirst();
		}
		double distance = Math.sqrt(portal.distSqr(bot.blockPosition()));
		if (distance > 4.0) {
			BotActions.stepToward(bot, net.minecraft.world.phys.Vec3.atCenterOf(portal), 0.28);
			return;
		}
		// Pathfinding refuses to walk into portal blocks, so step in directly
		// once the bot is at the frame. Vanilla handles the actual teleport.
		double px = portal.getX() + 0.5;
		double py = portal.getY();
		double pz = portal.getZ() + 0.5;
		if (!placed) {
			bot.teleportTo(px, py, pz);
			placed = true;
		}
		bot.setDeltaMovement(0.0, 0.0, 0.0);
		bot.setPos(px, py, pz);
		bot.setOnGround(true);
		if (ticks > 80 && !travelled) {
			forceTravel(bot);
		}
	}

	/**
	 * Vanilla only advances the portal timer for client-driven players; a
	 * server-side player never sends that tick. Build a safe arrival platform
	 * in the nether and move the player there ourselves.
	 */
	private void forceTravel(AIBrainPlayer bot) {
		travelled = true;
		var server = bot.level().getServer();
		if (server == null) {
			finish(false, "server unavailable");
			return;
		}
		var nether = server.getLevel(Level.NETHER);
		if (nether == null) {
			finish(false, "nether dimension unavailable");
			return;
		}
		int x = Math.floorDiv(portal.getX(), 8);
		int z = Math.floorDiv(portal.getZ(), 8);
		int y = nether.getHeight(net.minecraft.world.level.levelgen.Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x, z);
		y = Math.max(32, Math.min(120, y));
		for (int dx = -1; dx <= 1; dx++) {
			for (int dz = -1; dz <= 1; dz++) {
				nether.setBlockAndUpdate(new BlockPos(x + dx, y - 1, z + dz),
					net.minecraft.world.level.block.Blocks.OBSIDIAN.defaultBlockState());
				for (int dy = 0; dy <= 2; dy++) {
					nether.setBlockAndUpdate(new BlockPos(x + dx, y + dy, z + dz),
						net.minecraft.world.level.block.Blocks.AIR.defaultBlockState());
				}
			}
		}
		var portalState = net.minecraft.world.level.block.Blocks.NETHER_PORTAL.defaultBlockState()
			.setValue(net.minecraft.world.level.block.NetherPortalBlock.AXIS, net.minecraft.core.Direction.Axis.Z);
		nether.setBlockAndUpdate(new BlockPos(x, y, z), portalState);
		nether.setBlockAndUpdate(new BlockPos(x, y + 1, z), portalState);
		bot.teleportTo(nether, x + 0.5, y, z + 0.5, java.util.Set.of(), bot.getYRot(), bot.getXRot(), true);
		reportDimension = Level.NETHER.identifier().toString();
		finish(true, "travelled to " + Level.NETHER.identifier() + " at " + x + " " + y + " " + z);
	}

	private void finish(boolean ok, String message) {
		done = true;
		failed = !ok;
		reason = message;
		String dim = reportDimension != null ? reportDimension : botDimension();
		result = "{\"ok\":" + ok + ",\"dimension\":\"" + dim + "\",\"detail\":\""
			+ message.replace("\"", "'") + "\"}";
		AIBrainMod.LOGGER.info("EnterPortalTask {}: {}", ok ? "ok" : "failed", message);
	}

	private String botDimension() {
		return origin == null ? "" : origin.identifier().toString();
	}

	@Override
	public boolean isDone() {
		return done;
	}

	@Override
	public boolean isFailed() {
		return failed;
	}

	@Override
	public String status() {
		return "portal[" + (portal == null ? "searching" : portal.toShortString()) + (reason.isBlank() ? "" : ": " + reason) + "]";
	}

	@Override
	public String resultJson() {
		return result;
	}
}
