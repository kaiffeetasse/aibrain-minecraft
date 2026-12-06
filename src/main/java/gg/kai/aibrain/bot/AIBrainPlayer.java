package gg.kai.aibrain.bot;

import com.mojang.authlib.GameProfile;
import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ClientInformation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;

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
		applyMissingGravity();
		// Keep chunk tracking and position bookkeeping alive without a client.
		if (this.level().getServer().getTickCount() % 10 == 0) {
			this.connection.resetPosition();
			this.level().getChunkSource().move(this);
		}
	}

	/**
	 * The client normally moves the player, including the fall after the block
	 * under the feet is gone. Without a connection nothing pulls the bot down,
	 * so after mining its own floor it hovered in midair: {@code move_to} then
	 * answered "no path" for an adjacent block for minutes and {@code place_block}
	 * had no face to attach to. This restores the missing half of the model.
	 *
	 * <p>Falls are kinematic like {@link BotActions#stepToward} (at most half a
	 * block per tick) and use the vanilla fall-damage rule on landing.</p>
	 */
	private void applyMissingGravity() {
		if (!this.isAlive() || this.isPassenger() || this.isSpectator()) {
			return;
		}
		ServerLevel level = this.level();
		Vec3 pos = this.position();
		// The cell the feet plane is in. A tiny epsilon keeps standing exactly
		// on a block top (y = 137.0) inside cell 137 and not cell 136.
		BlockPos feet = BlockPos.containing(pos.x, pos.y + 1.0e-4, pos.z);
		if (!isPassable(level, feet) || !isPassable(level, feet.above())) {
			return;
		}
		BlockPos probe = feet;
		double landing = pos.y - 64.0;
		for (int depth = 0; depth <= 64; depth++) {
			probe = probe.below();
			if (!isPassable(level, probe)) {
				landing = probe.getY() + 1.0;
				break;
			}
		}
		if (pos.y <= landing + 1.0e-3) {
			this.setOnGround(true);
			this.resetFallDistance();
			return;
		}
		double nextY = Math.max(landing, pos.y - 0.5);
		this.setOnGround(false);
		this.setPos(pos.x, nextY, pos.z);
		this.setDeltaMovement(0.0, 0.0, 0.0);
		this.fallDistance = this.fallDistance + (pos.y - nextY);
		if (nextY <= landing + 1.0e-6) {
			double distance = this.fallDistance;
			this.resetFallDistance();
			this.setOnGround(true);
			// The player is in survival (game type 0); a fall past three blocks
			// hurts exactly like vanilla. Creative and spectator never reach here.
			if (distance > 3.0) {
				this.causeFallDamage((float) distance, 1.0F, this.damageSources().fall());
			}
		}
	}

	private static boolean isPassable(ServerLevel level, BlockPos pos) {
		BlockState state = level.getBlockState(pos);
		return state.getCollisionShape(level, pos).isEmpty();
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
