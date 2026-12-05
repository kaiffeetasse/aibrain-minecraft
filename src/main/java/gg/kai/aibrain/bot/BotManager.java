package gg.kai.aibrain.bot;

import com.mojang.authlib.GameProfile;
import net.minecraft.core.UUIDUtil;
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
import java.util.Set;
import java.util.UUID;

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
	private static Vec3 respawnPos;
	private static ServerLevel respawnLevel;
	private static final List<ItemStack> savedInventory = new ArrayList<>();
	private static final List<ItemStack> lastKnownInventory = new ArrayList<>();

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
		player.setAfterSpawn(() -> player.snapTo(position.x, position.y, position.z, yaw, pitch));

		CommonListenerCookie cookie = new CommonListenerCookie(profile, 0, information, false);
		targetServer.getPlayerList().placeNewPlayer(new FakeConnection(), player, cookie);
		player.runAfterSpawn();

		player.stopRiding();
		player.teleportTo(level, position.x, position.y, position.z, Set.of(), yaw, pitch, true);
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
		AIBrainMod.LOGGER.info("Spawned virtual player '{}' at {} {} {} in {}", botName, position.x, position.y, position.z, level.dimension().identifier());
		return player;
	}

	public static boolean remove() {
		if (bot == null) {
			return false;
		}
		AIBrainPlayer removed = bot;
		bot = null;
		try {
			removed.connection.disconnect(net.minecraft.network.chat.Component.literal("AIBrain removed"));
		} catch (Exception exception) {
			AIBrainMod.LOGGER.warn("Could not disconnect virtual player cleanly", exception);
		}
		if (!removed.isRemoved()) {
			removed.discard();
		}
		AIBrainMod.LOGGER.info("Removed virtual player '{}'", removed.getGameProfile().name());
		return true;
	}

	public static void onBotDied(ServerPlayer player, net.minecraft.world.damagesource.DamageSource source) {
		AIBrainMod.LOGGER.info("Virtual player '{}' died: {}", player.getGameProfile().name(), source.getLocalizedDeathMessage(player).getString());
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
		}
		if (respawnAtTick < 0 || tickingServer.getTickCount() < respawnAtTick) {
			return;
		}
		respawnAtTick = -1;
		Vec3 position = respawnPos != null ? respawnPos
			: Vec3.atBottomCenterOf(tickingServer.overworld().getRespawnData().globalPos().pos());
		ServerLevel level = respawnLevel != null ? respawnLevel : tickingServer.overworld();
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
