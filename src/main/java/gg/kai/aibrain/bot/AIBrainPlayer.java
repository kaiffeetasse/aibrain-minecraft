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

import gg.kai.aibrain.AIBrainMod;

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
		// A real player gets its simulation tick (Player.tick -> attack
		// cooldown, hunger, item use, baseTick) from its connection:
		// ServerGamePacketListenerImpl.tick() calls ServerPlayer.doTick().
		// The fake connection never ticks, so without this the attack charge
		// stayed frozen at 0.10 and AttackTask waited five minutes without a
		// single hit (measured 2026-12-06 12:50-12:55).
		this.doTick();
		ensureNotEmbedded();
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

	/**
	 * A teleport target or a safe spot sampled earlier can be inside terrain
	 * after hours of digging and building (measured 2026-12-06 14:11: five
	 * deaths "suffocated in a wall" within 70 s, all at the same respawn
	 * coordinates). Lift the body out of colliding cells before the physics
	 * runs, so the bot neither suffocates nor stays stuck in a wall.
	 */
	private void ensureNotEmbedded() {
		if (!this.isAlive() || this.isSpectator() || !this.isInWall()) {
			return;
		}
		double startY = this.getY();
		// 0) Centring is the fix for the most common case: a 0.6-wide body
		// only fits a 1x1 shaft when it sits on the cell centre. Measured
		// 2026-12-06 15:34: at x=92.2 the vertical lift changed nothing
		// (the wall is horizontal), HP fell 20 -> 0 in 12 s.
		this.setPos(Math.floor(this.getX()) + 0.5, startY, Math.floor(this.getZ()) + 0.5);
		if (!this.isInWall()) {
			reportEscape(startY, this.getY());
			return;
		}
		// 1) Straight up. Enough for a low ceiling, not for a 1x1 shaft the
		// bot dug itself: gravity pulls it back onto the same block.
		for (int up = 1; up <= 3; up++) {
			this.setPos(this.getX(), Math.floor(startY) + up, this.getZ());
			if (!this.isInWall()) {
				reportEscape(startY, this.getY());
				return;
			}
		}
		// 2) Nearest free column next to the shaft (feet + head passable,
		// solid floor below). Measured 2026-12-06 14:20: the bot suffocated at
		// y=131, was lifted to 132 every tick and fell straight back in.
		ServerLevel level = this.level();
		for (int radius = 1; radius <= 3; radius++) {
			int[][] offsets = {{radius, 0}, {-radius, 0}, {0, radius}, {0, -radius}};
			for (int[] offset : offsets) {
				double x = Math.floor(this.getX()) + 0.5 + offset[0];
				double z = Math.floor(this.getZ()) + 0.5 + offset[1];
				for (int dy = 0; dy <= 3; dy++) {
					double y = Math.floor(startY) + dy;
					BlockPos feet = BlockPos.containing(x, y + 1.0e-4, z);
					if (isPassable(level, feet) && isPassable(level, feet.above())
						&& !isPassable(level, feet.below())) {
						this.setPos(x, y, z);
						if (!this.isInWall()) {
							reportEscape(startY, y);
							return;
						}
					}
				}
			}
		}
		AIBrainMod.LOGGER.warn("Bot stuck in solid blocks at {} (feet block {}), no free cell found",
			this.position(), this.blockPosition());
	}

	private void reportEscape(double fromY, double toY) {
		this.setDeltaMovement(0.0, 0.0, 0.0);
		this.setOnGround(true);
		this.resetFallDistance();
		if (this.level().getServer().getTickCount() % 40 == 0) {
			AIBrainMod.LOGGER.info("Escaped solid blocks at {} {}: y {} -> {}", this.getX(), this.getZ(), fromY, toY);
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
