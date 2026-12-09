package gg.kai.aibrain.bot;

import com.google.gson.Gson;
import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.mojang.authlib.GameProfile;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.UUIDUtil;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.Item;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.network.protocol.PacketFlow;
import net.minecraft.network.protocol.game.ClientboundPlayerInfoUpdatePacket;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ClientInformation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.world.level.GameType;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.nio.file.Files;
import java.nio.file.Path;

import net.minecraft.world.item.ItemStack;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.config.AIBrainConfig;

/**
 * Spawns and owns exactly one virtual player. The spawn sequence follows the
 * proven Carpet approach: create a ServerPlayer, place it through PlayerList
 * with a socket-less Connection, then position it.
 */
public final class BotManager {
	private static MinecraftServer server;
	private static AIBrainPlayer bot;
	private static String botName = "AIBrain";
	private static int respawnAtTick = -1;
	private static String lastDeathMessage = "";
	private static Vec3 respawnPos;
	private static ServerLevel respawnLevel;
	/** Last spot where no hostile was within 12 blocks; respawn target. */
	private static Vec3 lastSafePos;
	private static ServerLevel lastSafeLevel;
	private static final List<ItemStack> savedInventory = new ArrayList<>();
	private static final List<ItemStack> lastKnownInventory = new ArrayList<>();
	private static final Gson GSON = new Gson();
	private static final double SAFE_RESPAWN_RADIUS = 12.0;

	private BotManager() {
	}

	public static void initialize() {
		// No-op hook kept for symmetry with the mod initializer.
	}

	public static void onServerStarted(MinecraftServer startedServer) {
		server = startedServer;
	}

	public static void onServerStopping(MinecraftServer stoppingServer) {
		remove();
		server = null;
	}

	public static AIBrainPlayer getBot() {
		return bot;
	}

	public static String getBotName() {
		return botName;
	}

	public static boolean isSpawned() {
		return bot != null && !bot.isRemoved() && bot.level().getServer() != null;
	}

	public static AIBrainPlayer spawn(MinecraftServer targetServer, ServerLevel level, Vec3 position, float yaw, float pitch, String name) {
		if (isSpawned()) {
			remove();
		}
		server = targetServer;
		botName = sanitizeName(name);
		// A body placed exactly on a block corner (x=96.0, z=-32.0) straddles
		// two columns with its 0.6-wide hitbox. When one of them is solid the
		// bot suffocates forever, even though its own cell is air (measured
		// 2026-12-06 14:20-14:24 at 96,-32, y=131: lift to 132, fall back,
		// repeat until death). Centre the spawn on a block instead.
		Vec3 requestedSpawn = new Vec3(Math.floor(position.x) + 0.5, position.y, Math.floor(position.z) + 0.5);
		// The RCON command source sits on the world spawn, which earlier runs
		// have hollowed out. Measured 2026-12-07 01:09: the body fell 17
		// blocks through an old 1x1 shaft to y=128 and every move_to after
		// that failed ("no path"/"stuck") because solid walls surrounded its
		// feet on all four sides — the scenario never reached the surface.
		Vec3 spawnPos = safeStandPosition(level, requestedSpawn);
		if (!spawnPos.equals(requestedSpawn)) {
			AIBrainMod.LOGGER.info("Spawn point {} is not standable, using {} instead", requestedSpawn, spawnPos);
		}

		// A restart clears our static handle but leaves the player in the list,
		// so spawn must clean up every stale instance of this name first.
		for (ServerPlayer stale : java.util.List.copyOf(targetServer.getPlayerList().getPlayers())) {
			if (stale.getScoreboardName().equalsIgnoreCase(botName)) {
				targetServer.getPlayerList().remove(stale);
				AIBrainMod.LOGGER.info("Removed stale virtual player '{}'", botName);
			}
		}

		UUID uuid = UUIDUtil.createOfflinePlayerUUID(botName);
		GameProfile profile = new GameProfile(uuid, botName);
		ClientInformation information = ClientInformation.createDefault();

		AIBrainPlayer player = new AIBrainPlayer(targetServer, level, profile, information);
		player.setAfterSpawn(() -> player.snapTo(spawnPos.x, spawnPos.y, spawnPos.z, yaw, pitch));

		CommonListenerCookie cookie = new CommonListenerCookie(profile, 0, information, false, null);
		targetServer.getPlayerList().placeNewPlayer(new FakeConnection(), player, cookie);
		player.runAfterSpawn();

		player.stopRiding();
		player.teleportTo(level, spawnPos.x, spawnPos.y, spawnPos.z, Set.of(), yaw, pitch, true);
		restoreInventoryFromDisk(player, botName);
		player.setHealth(20.0F);
		player.getFoodData().setFoodLevel(20);
		player.getFoodData().setSaturation(5.0F);
		player.reviveAfterSpawn();
		player.gameMode.changeGameModeForPlayer(GameType.SURVIVAL);
		player.getAbilities().flying = false;
		player.onUpdateAbilities();
		player.showAllSkinLayers();

		targetServer.getPlayerList().broadcastAll(new ClientboundPlayerInfoUpdatePacket(ClientboundPlayerInfoUpdatePacket.Action.ADD_PLAYER, player));
		bot = player;
		AIBrainMod.LOGGER.info("Spawned virtual player '{}' at {} {} {} in {}", botName, spawnPos.x, spawnPos.y, spawnPos.z, level.dimension().identifier());
		return player;
	}

	/**
	 * Nearest block a body can stand on and walk away from.
	 *
	 * <p>The spawn position is the RCON command source, i.e. the world spawn
	 * block. Previous lab runs dig shafts right there, so the configured point
	 * can be air above a 1x1 hole. A body in such a shaft has solid walls on
	 * all four sides: gravity pulls it to the bottom and every {@code move_to}
	 * answers "no path" or "stuck" because stepping up needs an air cell.
	 * Candidates therefore need two blocks of clearance, solid ground
	 * underneath and at least one free horizontal neighbour.</p>
	 */
	private static Vec3 safeStandPosition(ServerLevel level, Vec3 requested) {
		BlockPos base = BlockPos.containing(requested);
		BlockPos best = null;
		double bestScore = Double.MAX_VALUE;
		for (int dx = -8; dx <= 8; dx++) {
			for (int dz = -8; dz <= 8; dz++) {
				for (int dy = 2; dy >= -12; dy--) {
					BlockPos feet = base.offset(dx, dy, dz);
					if (!standable(level, feet) || !hasEscape(level, feet)) {
						continue;
					}
					double score = Math.sqrt(dx * dx + dz * dz) + Math.abs(dy) * 3.0;
					if (score < bestScore) {
						bestScore = score;
						best = feet;
					}
				}
			}
		}
		if (best == null) {
			return requested;
		}
		return new Vec3(best.getX() + 0.5, best.getY(), best.getZ() + 0.5);
	}

	private static boolean standable(ServerLevel level, BlockPos feet) {
		if (!BotActions.isPassable(level, feet) || !BotActions.isPassable(level, feet.above())) {
			return false;
		}
		BlockPos below = feet.below();
		return !level.getBlockState(below).getCollisionShape(level, below).isEmpty();
	}

	/** At least one horizontal neighbour is walkable, otherwise this is a pit. */
	private static boolean hasEscape(ServerLevel level, BlockPos feet) {
		for (Direction direction : Direction.Plane.HORIZONTAL) {
			BlockPos side = feet.relative(direction);
			if (BotActions.isPassable(level, side) && BotActions.isPassable(level, side.above())) {
				return true;
			}
		}
		return false;
	}

	public static boolean remove() {
		if (bot == null) {
			return false;
		}
		AIBrainPlayer removed = bot;
		saveInventoryToDisk(removed);
		bot = null;
		try {
			removed.connection.disconnect(net.minecraft.network.chat.Component.literal("AIBrain removed"));
		} catch (Exception exception) {
			AIBrainMod.LOGGER.warn("Could not disconnect virtual player cleanly", exception);
		}
		// disconnect() only hands a packet to the connection; the real teardown
		// normally runs in the client-side listener, which this fake player does
		// not have. Measured 2026-12-07 17:22: after "aibrain remove" the server
		// still listed AIBrain as online and "data get entity AIBrain Pos"
		// returned 570.5 110 602.5, so checks could read the inventory of a body
		// the lab believed gone (BACKLOG 14).
		net.minecraft.server.MinecraftServer owner = removed.level().getServer();
		if (owner != null) {
			net.minecraft.server.players.PlayerList list = owner.getPlayerList();
			if (list.getPlayer(removed.getUUID()) != null) {
				list.remove(removed);
			}
		}
		removed.discard();
		AIBrainMod.LOGGER.info("Removed virtual player '{}'", removed.getGameProfile().name());
		return true;
	}

	/** Inventory survives a restart: written on remove, read on spawn. */
	private static Path inventoryPath(String name) {
		return FabricLoader.getInstance().getConfigDir().resolve("aibrain").resolve(name + "-inventory.json");
	}

	public static void saveInventoryToDisk(AIBrainPlayer player) {
		try {
			JsonObject root = new JsonObject();
			root.addProperty("name", player.getScoreboardName());
			JsonArray items = new JsonArray();
			for (int slot = 0; slot < player.getInventory().getContainerSize(); slot++) {
				ItemStack stack = player.getInventory().getItem(slot);
				if (stack.isEmpty()) {
					continue;
				}
				JsonObject entry = new JsonObject();
				entry.addProperty("id", BuiltInRegistries.ITEM.getKey(stack.getItem()).toString());
				entry.addProperty("count", stack.getCount());
				items.add(entry);
			}
			root.add("items", items);
			Path path = inventoryPath(player.getScoreboardName());
			Files.createDirectories(path.getParent());
			Files.writeString(path, GSON.toJson(root));
			AIBrainMod.LOGGER.info("Saved {} inventory stacks for '{}'", items.size(), player.getScoreboardName());
		} catch (Exception error) {
			AIBrainMod.LOGGER.warn("Could not save inventory: {}", error.toString());
		}
	}

	public static void restoreInventoryFromDisk(AIBrainPlayer player, String name) {
		try {
			Path path = inventoryPath(name);
			if (!Files.isRegularFile(path)) {
				return;
			}
			JsonObject root = GSON.fromJson(Files.readString(path), JsonObject.class);
			JsonArray items = root.getAsJsonArray("items");
			int restored = 0;
			for (var element : items) {
				JsonObject entry = element.getAsJsonObject();
				Identifier id = Identifier.parse(entry.get("id").getAsString());
				Optional<Item> item = BuiltInRegistries.ITEM.getOptional(id);
				if (item.isEmpty()) {
					continue;
				}
				player.getInventory().add(new ItemStack(item.get(), entry.get("count").getAsInt()));
				restored++;
			}
			AIBrainMod.LOGGER.info("Restored {} inventory stacks for '{}'", restored, name);
		} catch (Exception error) {
			AIBrainMod.LOGGER.warn("Could not restore inventory: {}", error.toString());
		}
	}

	/** True while an auto-respawn is scheduled but has not happened yet. */
	public static boolean respawnPending() {
		return respawnAtTick >= 0;
	}

	/** Death message of the most recent bot death, empty before the first one. */
	public static String lastDeathMessage() {
		return lastDeathMessage;
	}

	public static void onBotDied(ServerPlayer player, net.minecraft.world.damagesource.DamageSource source) {
		String deathMessage = source.getLocalizedDeathMessage(player).getString();
		lastDeathMessage = deathMessage;
		AIBrainMod.LOGGER.info("Virtual player '{}' died: {}", player.getGameProfile().name(), deathMessage);
		// WEB-3: the web event feed shows the death with the exact position.
		com.google.gson.JsonObject death = new com.google.gson.JsonObject();
		death.addProperty("text", gg.kai.aibrain.agent.EventLog.clip(deathMessage));
		com.google.gson.JsonArray pos = new com.google.gson.JsonArray();
		pos.add(Math.round(player.getX() * 10.0) / 10.0);
		pos.add(Math.round(player.getY() * 10.0) / 10.0);
		pos.add(Math.round(player.getZ() * 10.0) / 10.0);
		death.add("pos", pos);
		gg.kai.aibrain.agent.EventLog.record("bot_died", death);
		if (!AIBrainConfig.autoRespawn() || bot == null || server == null) {
			return;
		}
		// A dead ServerPlayer is a corpse: no movement, no tasks. Remember where
		// it died and what it carried, then rebuild it a couple of seconds later.
		// Vanilla clears the inventory on death before this callback runs, so the
		// live inventory is often empty here. Never throw away a known-good
		// snapshot just because the corpse is empty.
		List<ItemStack> snapshot = new ArrayList<>();
		for (int slot = 0; slot < player.getInventory().getContainerSize(); slot++) {
			ItemStack stack = player.getInventory().getItem(slot);
			if (!stack.isEmpty()) {
				snapshot.add(stack.copy());
			}
		}
		if (snapshot.isEmpty()) {
			for (ItemStack stack : lastKnownInventory) {
				snapshot.add(stack.copy());
			}
		}
		if (!snapshot.isEmpty() || savedInventory.isEmpty()) {
			savedInventory.clear();
			savedInventory.addAll(snapshot);
		}
		respawnPos = player.position();
		respawnLevel = player.level();
		respawnAtTick = server.getTickCount() + 40;
		// Respawning exactly where the bot died put it back into the same mob
		// group: measured 2026-12-06 14:07-14:09, eleven deaths in two minutes,
		// each respawn two seconds later at the same coordinates. Prefer the
		// last position that had no hostile within 12 blocks, otherwise the
		// world spawn (vanilla behaviour for a player without a bed).
		if (lastSafePos != null) {
			respawnPos = lastSafePos;
			respawnLevel = lastSafeLevel;
			AIBrainMod.LOGGER.info("Auto-respawn: last safe spot {}", respawnPos);
		} else if (server.overworld().getRespawnData().globalPos() != null) {
			var spawn = server.overworld().getRespawnData().globalPos().pos();
			respawnPos = Vec3.atBottomCenterOf(spawn);
			respawnLevel = server.overworld();
			AIBrainMod.LOGGER.info("Auto-respawn: world spawn {}", respawnPos);
		}
		AIBrainMod.LOGGER.info("Auto-respawn scheduled in 40 ticks at {}", respawnPos);
	}

	/** Runs every server tick; rebinds after a dimension change and respawns after death. */
	public static void tick(MinecraftServer tickingServer) {
		if (bot != null && bot.isRemoved()) {
			ServerPlayer byName = tickingServer.getPlayerList().getPlayerByName(botName);
			if (byName instanceof AIBrainPlayer rebound) {
				bot = rebound;
				AIBrainMod.LOGGER.info("Rebound virtual player '{}' after removal", botName);
			}
		}
		if (bot != null && tickingServer.getTickCount() % 20 == 0) {
			lastKnownInventory.clear();
			for (int slot = 0; slot < bot.getInventory().getContainerSize(); slot++) {
				ItemStack stack = bot.getInventory().getItem(slot);
				if (!stack.isEmpty()) {
					lastKnownInventory.add(stack.copy());
				}
			}
			boolean hostilesNear = !bot.level().getEntities(bot,
				bot.getBoundingBox().inflate(SAFE_RESPAWN_RADIUS),
				entity -> entity instanceof net.minecraft.world.entity.monster.Enemy).isEmpty();
			if (!hostilesNear) {
				lastSafePos = bot.position();
				lastSafeLevel = bot.level();
			}
		}
		if (respawnAtTick < 0 || tickingServer.getTickCount() < respawnAtTick) {
			return;
		}
		respawnAtTick = -1;
		Vec3 position = respawnPos != null ? respawnPos
			: Vec3.atBottomCenterOf(tickingServer.overworld().getRespawnData().globalPos().pos());
		ServerLevel level = respawnLevel != null ? respawnLevel : tickingServer.overworld();
		// Remembering a "safe" spot is not enough: the world keeps its mobs,
		// so the cell that was clear at noon is the middle of a zombie group
		// at night. Measured 2026-12-07 06:48: ten respawns within two minutes
		// at 102.5,137,-30, each followed by "was slain by Zombie" 12 s later,
		// until the agent gave up with "virtual player disappeared". Re-check
		// the candidate here and move to the nearest hostile-free cell.
		position = safeRespawnSpot(level, position);
		String name = bot != null ? bot.getGameProfile().name() : botName;
		AIBrainPlayer fresh = spawn(tickingServer, level, position, 0.0f, 0.0f, name);
		if (fresh == null) {
			// Keep the snapshot: a later attempt should still restore the items.
			AIBrainMod.LOGGER.warn("Respawn of '{}' failed, keeping {} saved stacks", name, savedInventory.size());
			return;
		}
		for (ItemStack stack : savedInventory) {
			fresh.getInventory().add(stack);
		}
		savedInventory.clear();
		lastKnownInventory.clear();
		for (int slot = 0; slot < fresh.getInventory().getContainerSize(); slot++) {
			ItemStack stack = fresh.getInventory().getItem(slot);
			if (!stack.isEmpty()) {
				lastKnownInventory.add(stack.copy());
			}
		}
		fresh.setHealth(20.0f);
		fresh.getFoodData().setFoodLevel(20);
		AIBrainMod.LOGGER.info("Auto-respawned '{}' at {}", name, position);
	}

	/** Number of hostile mobs within {@link #SAFE_RESPAWN_RADIUS} of a point. */
	private static int hostilesNear(ServerLevel level, Vec3 pos) {
		var box = net.minecraft.world.phys.AABB.ofSize(pos,
			SAFE_RESPAWN_RADIUS * 2, SAFE_RESPAWN_RADIUS * 2, SAFE_RESPAWN_RADIUS * 2);
		return level.getEntitiesOfClass(net.minecraft.world.entity.monster.Monster.class, box).size();
	}

	/** Two blocks of air with solid ground underneath. */
	private static boolean isStandable(ServerLevel level, BlockPos feet) {
		return level.getBlockState(feet).getCollisionShape(level, feet).isEmpty()
			&& level.getBlockState(feet.above()).getCollisionShape(level, feet.above()).isEmpty()
			&& !level.getBlockState(feet.below()).getCollisionShape(level, feet.below()).isEmpty();
	}

	/**
	 * Returns {@code preferred} when no hostile stands within
	 * {@link #SAFE_RESPAWN_RADIUS}, else the nearest surface cell without one.
	 *
	 * <p>The caller is the auto-respawn, and a stale "last safe spot" is how
	 * the bot ended up in a respawn/kill loop (2026-12-07 06:48, ten deaths in
	 * two minutes at the same coordinates). The search walks rings of 4 blocks
	 * out to 64 blocks, so a respawn near a mob group costs one scan, not a
	 * new death. Nothing found means honesty, not a silent loop: the log says
	 * so and the old position is kept.</p>
	 */
	private static Vec3 safeRespawnSpot(ServerLevel level, Vec3 preferred) {
		if (hostilesNear(level, preferred) == 0) {
			return preferred;
		}
		AIBrainMod.LOGGER.info("Auto-respawn: {} is not safe any more, searching for a hostile-free cell",
			preferred);
		int baseX = net.minecraft.util.Mth.floor(preferred.x);
		int baseZ = net.minecraft.util.Mth.floor(preferred.z);
		for (int radius = 8; radius <= 64; radius += 4) {
			for (int dx = -radius; dx <= radius; dx += 4) {
				for (int dz = -radius; dz <= radius; dz += 4) {
					if (Math.max(Math.abs(dx), Math.abs(dz)) < radius) {
						continue; // ring only, the inner area was already checked
					}
					int x = baseX + dx;
					int z = baseZ + dz;
					int y = level.getHeight(
						net.minecraft.world.level.levelgen.Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x, z);
					BlockPos feet = new BlockPos(x, y, z);
					if (!isStandable(level, feet)) {
						continue;
					}
					Vec3 candidate = new Vec3(x + 0.5, y, z + 0.5);
					if (hostilesNear(level, candidate) == 0) {
						AIBrainMod.LOGGER.info("Auto-respawn: using {} ({} blocks away, no hostile within {} blocks)",
							candidate, radius, (int) SAFE_RESPAWN_RADIUS);
						return candidate;
					}
				}
			}
		}
		AIBrainMod.LOGGER.warn("Auto-respawn: no hostile-free cell within 64 blocks of {}, keeping it", preferred);
		return preferred;
	}

	private static String sanitizeName(String name) {
		if (name == null || name.isBlank()) {
			return "AIBrain";
		}
		String cleaned = name.trim().replaceAll("[^A-Za-z0-9_]", "_");
		if (cleaned.length() > 16) {
			cleaned = cleaned.substring(0, 16);
		}
		return cleaned.isBlank() ? "AIBrain" : cleaned;
	}
}
