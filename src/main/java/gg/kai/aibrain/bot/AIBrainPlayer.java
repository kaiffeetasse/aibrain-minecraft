package gg.kai.aibrain.bot;

import com.mojang.authlib.GameProfile;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ClientInformation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.damagesource.DamageSource;

/**
 * The virtual player. It is a normal ServerPlayer in every respect that
 * matters to the world: inventory, hunger, permissions, game mode, chunk
 * tracking and death. Only the network connection is a no-op.
 */
public class AIBrainPlayer extends ServerPlayer {
	private Runnable afterSpawn = () -> {};

	public AIBrainPlayer(MinecraftServer server, ServerLevel level, GameProfile profile, ClientInformation information) {
		super(server, level, profile, information);
	}

	public void showAllSkinLayers() {
		this.entityData.set(DATA_PLAYER_MODE_CUSTOMISATION, (byte) 0x7f);
	}

	public void reviveAfterSpawn() {
		this.unsetRemoved();
	}

	public void setAfterSpawn(Runnable afterSpawn) {
		this.afterSpawn = afterSpawn;
	}

	public void runAfterSpawn() {
		afterSpawn.run();
	}

	@Override
	public void tick() {
		super.tick();
		// Keep chunk tracking and position bookkeeping alive without a client.
		if (this.level().getServer().getTickCount() % 10 == 0) {
			this.connection.resetPosition();
			this.level().getChunkSource().move(this);
		}
	}

	@Override
	public void die(DamageSource source) {
		super.die(source);
		// Keep the companion usable after death. The inventory drop is vanilla
		// behaviour; BotManager respawns it at the configured home position.
		BotManager.onBotDied(this, source);
	}

	@Override
	public String getIpAddress() {
		return "127.0.0.1";
	}

	@Override
	public boolean allowsListing() {
		return true;
	}
}
