package gg.kai.connector;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Executors;

import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.DeathScreen;
import net.minecraft.client.gui.screens.DisconnectedScreen;
import net.minecraft.network.chat.Component;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;

/**
 * Client-side control API for the AIBrain connector.
 *
 * <p>The agent talks to a real Minecraft client over a tiny local HTTP server,
 * so it can join any server the way a player does: no server-side mod, no RCON.
 * The client owns the world knowledge (chunks) and executes movement, mining and
 * placing; the LLM only decides what to do.</p>
 */
public final class ConnectorClient implements ClientModInitializer {
	private static final int PORT = Integer.getInteger("connector.port", 18799);
	/** Loopback by default; the docker image sets 0.0.0.0 and publishes the port on 127.0.0.1 only. */
	private static final String BIND = System.getProperty("connector.bind", "127.0.0.1");
	/** Give up on a block the path wants dug after this many ticks (10 s). */
	private static final int DIG_TIMEOUT_TICKS = 200;
	private static final int HOTBAR_SIZE = 9;
	/** Ticks a mined or placed block must stay that way before it counts: the server can undo a prediction. */
	private static final int CONFIRM_TICKS = 5;
	/** Ticks between pressing sneak and clicking, so the server has the sneak state before the click. */
	private static final int SNEAK_TICKS = 2;
	/** Give up on a path when the player moves less than this horizontally ... */
	private static final double STUCK_DISTANCE = 0.05;
	/** ... for this many ticks (5 s). Hopping in place does not count as progress. */
	private static final int STUCK_TICKS = 100;
	/** The distance to the current path node must shrink by this much ... */
	private static final double PROGRESS_DISTANCE = 0.1;
	/** ... within this many ticks (5 s, digging excluded), or the path is given up as stuck. */
	private static final int PROGRESS_TICKS = 100;
	/** Give up on a path node not reached after this many ticks (10 s), whatever the distance does. */
	private static final int NODE_TIMEOUT_TICKS = 200;
	/** Ticks between respawn requests while the server has not answered the last one. */
	private static final int RESPAWN_RETRY_TICKS = 40;

	private static Vec3 walkTarget;
	private static BlockPos goal;
	private static List<Pathfinder.Step> path;
	private static int pathIndex;
	/** Block the path follower is breaking right now, and for how many ticks. */
	private static BlockPos digTarget;
	private static int digTicks;
	private static final DigGuard digGuard = new DigGuard();
	private static BlockPos mineTarget;
	private static BlockPos placeTarget;
	private static BlockPos pendingMine;
	private static BlockPos pendingPlace;
	/** The mine target was seen as a solid block (at /mine or while breaking it). */
	private static boolean mineSeenSolid;
	/** Ticks the mine target has read as air after it was seen solid. */
	private static int mineAirTicks;
	/** Block the held item places, set once sneak is pressed for the click. */
	private static Block placeExpected;
	private static int placeSneakTicks;
	/** Position clicked, waiting CONFIRM_TICKS before the world is checked. */
	private static BlockPos placeCheck;
	private static int placeCheckTicks;
	/**
	 * Written by the client thread and by the action handlers: /goto, /mine and /place reset it
	 * before they answer, so a poll after the answer never sees the previous action's result.
	 */
	private static volatile String lastDetail = "idle";
	private static HttpServer server;
	private static KeyMapping keyForward;
	private static KeyMapping keyJump;
	private static KeyMapping keyShift;
	private static Vec3 lastPosition = Vec3.ZERO;
	private static int stuckTicks;
	private static int respawnCooldown;
	/** Steering ticks spent on the current path node. */
	private static int nodeTicks;
	/** Closest the player has come to the current path node, and ticks since that last improved. */
	private static double bestNodeDistance;
	private static int progressTicks;
	/** A player was in the world last tick; false while in menus or connecting. */
	private static boolean joined;
	private static volatile String lastBlock;
	/**
	 * CON-8: the last disconnect reason the client showed on screen. The manager
	 * turns it into an errorCode; without it a whitelist kick only shows up as
	 * join_timeout after two minutes (the client log does not carry the reason).
	 */
	private static volatile String lastDisconnectReason;
	private static volatile String lastDisconnectKind;
	private static volatile long lastDisconnectAt;
	private static java.lang.reflect.Field disconnectDetailsField;

	@Override
	public void onInitializeClient() {
		startServer();
		ClientTickEvents.END_CLIENT_TICK.register(client -> tick(client));
		maybeAutoConnect();
	}

	/** Join the server named by -Dconnector.server=host:port, retrying after kicks. */
	private static void maybeAutoConnect() {
		String target = System.getProperty("connector.server", "");
		if (target.isBlank()) {
			return;
		}
		Thread thread = new Thread(() -> {
			Minecraft client = Minecraft.getInstance();
			int cooldown = 0;
			for (int attempt = 0; attempt < 3600; attempt++) {
				try {
					Thread.sleep(500);
				} catch (InterruptedException interrupted) {
					return;
				}
				if (client.player != null) {
					cooldown = 40;
					continue;
				}
				if (client.getConnection() != null) {
					continue;
				}
				if (cooldown-- > 0 || attempt < 16) {
					continue;
				}
				cooldown = 40;
				client.execute(() -> {
					try {
						net.minecraft.client.multiplayer.resolver.ServerAddress address =
							net.minecraft.client.multiplayer.resolver.ServerAddress.parseString(target);
						net.minecraft.client.multiplayer.ServerData data =
							new net.minecraft.client.multiplayer.ServerData("connector", target,
								net.minecraft.client.multiplayer.ServerData.Type.OTHER);
						net.minecraft.client.gui.screens.ConnectScreen.startConnecting(
							null, client, address, data, false, null);
						lastDetail = "connecting to " + target;
					} catch (Throwable error) {
						System.err.println("[connector] auto-connect failed: " + error);
					}
				});
			}
		}, "connector-autoconnect");
		thread.setDaemon(true);
		thread.start();
	}

	private static void startServer() {
		try {
			server = HttpServer.create(new InetSocketAddress(BIND, PORT), 0);
			server.setExecutor(Executors.newSingleThreadExecutor());
			server.createContext("/state", exchange -> respond(exchange, state()));
			server.createContext("/connection", exchange -> respond(exchange, connection()));
			server.createContext("/inventory", exchange -> respond(exchange, onClientThread(() -> {
				Minecraft c = client();
				if (c.player == null) return "{\"ok\":false,\"detail\":\"no player\"}";
				Map<String, Integer> counts = new java.util.LinkedHashMap<>();
				for (ItemStack stack : c.player.getInventory()) {
					if (stack.isEmpty()) continue;
					counts.merge(BuiltInRegistries.ITEM.getKey(stack.getItem()).toString(), stack.getCount(), Integer::sum);
				}
				StringBuilder sb = new StringBuilder("{\"ok\":true,\"items\":{");
				boolean first = true;
				for (Map.Entry<String, Integer> entry : counts.entrySet()) {
					if (!first) sb.append(',');
					first = false;
					sb.append('"').append(entry.getKey()).append("\":").append(entry.getValue());
				}
				sb.append("}}");
				return sb.toString();
			})));

			server.createContext("/scan", exchange -> {
				Map<String, String> query = query(exchange);
				String wanted = query.getOrDefault("block", "minecraft:stone");
				int radius = Math.max(1, Math.min(32, (int) num(query, "radius")));
				int limit = Math.max(1, Math.min(32, (int) num(query, "limit")));
				respond(exchange, onClientThread(() -> scan(wanted, radius, limit)));
			});

			server.createContext("/chat", exchange -> {
				String text = query(exchange).getOrDefault("text", "");
				Minecraft client = Minecraft.getInstance();
				client.execute(() -> {
					if (client.player != null && client.player.connection != null && !text.isBlank()) {
						if (text.startsWith("/")) {
							client.player.connection.sendCommand(text.substring(1));
						} else {
							client.player.connection.sendChat(text);
						}
						lastDetail = "chat: " + text;
					}
				});
				respond(exchange, "{\"ok\":true}");
			});
			server.createContext("/move", exchange -> {
				Map<String, String> query = query(exchange);
				Minecraft client = Minecraft.getInstance();
				client.execute(() -> {
					walkTarget = new Vec3(num(query, "x"), num(query, "y"), num(query, "z"));
					goal = null;
					path = null;
					abortDig(client);
					lastDetail = "walk to " + walkTarget;
				});
				respond(exchange, "{\"ok\":true}");
			});
			server.createContext("/goto", exchange -> {
				Map<String, String> query = query(exchange);
				Minecraft client = Minecraft.getInstance();
				BlockPos target = BlockPos.containing(num(query, "x"), num(query, "y"), num(query, "z"));
				lastDetail = "goto " + coords(target);
				client.execute(() -> {
					goal = target;
					path = null;
					walkTarget = null;
					pendingMine = null;
					pendingPlace = null;
					abortDig(client);
					lastDetail = "goto " + coords(target);
				});
				respond(exchange, "{\"ok\":true}");
			});
			server.createContext("/stop", exchange -> {
				Minecraft client = Minecraft.getInstance();
				client.execute(() -> {
					walkTarget = null;
					mineTarget = null;
					placeTarget = null;
					pendingMine = null;
					pendingPlace = null;
					resetMineAndPlace();
					goal = null;
					path = null;
					abortDig(client);
					releaseKeys(client);
					lastDetail = "stopped";
				});
				respond(exchange, "{\"ok\":true}");
			});
			server.createContext("/mine", exchange -> {
				Map<String, String> query = query(exchange);
				Minecraft client = Minecraft.getInstance();
				BlockPos target = BlockPos.containing(num(query, "x"), num(query, "y"), num(query, "z"));
				lastDetail = "mine " + coords(target);
				client.execute(() -> {
					resetMineAndPlace();
					mineTarget = target;
					placeTarget = null;
					pendingMine = null;
					pendingPlace = null;
					// Far targets may sit in an unloaded chunk (reads as air); the in-reach check covers them.
					mineSeenSolid = client.level != null && !client.level.getBlockState(target).isAir();
					lastDetail = "mine " + coords(target);
				});
				respond(exchange, "{\"ok\":true}");
			});
			server.createContext("/place", exchange -> {
				Map<String, String> query = query(exchange);
				Minecraft client = Minecraft.getInstance();
				BlockPos target = BlockPos.containing(num(query, "x"), num(query, "y"), num(query, "z"));
				String item = query.getOrDefault("item", "");
				if (!item.isBlank()) {
					String selected = onClientThread(() -> selectHotbar(client(), item));
					if ("missing".equals(selected)) {
						respond(exchange, "{\"ok\":false,\"detail\":\"item not in hotbar\"}");
						return;
					}
					if (!"selected".equals(selected)) {
						respond(exchange, "{\"ok\":false,\"detail\":\"failed to select item: "
							+ selected.replace("\"", "'") + "\"}");
						return;
					}
				}
				lastDetail = "place at " + coords(target);
				client.execute(() -> {
					resetMineAndPlace();
					placeTarget = target;
					mineTarget = null;
					pendingMine = null;
					pendingPlace = null;
					lastDetail = "place at " + coords(target);
				});
				respond(exchange, "{\"ok\":true}");
			});
			server.createContext("/block", exchange -> {
				Map<String, String> query = query(exchange);
				BlockPos pos = BlockPos.containing(num(query, "x"), num(query, "y"), num(query, "z"));
				respond(exchange, onClientThread(() -> describe(client(), pos)));
			});
			server.createContext("/debug", exchange -> {
				Map<String, String> query = query(exchange);
				BlockPos pos = BlockPos.containing(num(query, "x"), num(query, "y"), num(query, "z"));
				respond(exchange, onClientThread(() -> {
					Minecraft client = client();
					BlockPos nearest = Pathfinder.nearestWalkable(client.level, pos, 4);
					return String.format(
						"{\"query\":[%d,%d,%d],\"walkableHere\":%s,\"nearest\":\"%s\",\"walkableNearest\":%s}",
						pos.getX(), pos.getY(), pos.getZ(),
						Pathfinder.walkable(client.level, pos), nearest, nearest != null);
				}));
			});
			server.start();
			System.out.println("[connector] control API on " + BIND + ":" + PORT);
		} catch (IOException error) {
			System.err.println("[connector] could not start control API: " + error);
		}
	}


	private static Minecraft client() {
		return Minecraft.getInstance();
	}

	/** Run a supplier on the render thread and wait for its result (level access must be thread-safe). */
	private static String onClientThread(java.util.function.Supplier<String> supplier) {
		java.util.concurrent.CountDownLatch latch = new java.util.concurrent.CountDownLatch(1);
		String[] holder = new String[1];
		Minecraft client = client();
		client.execute(() -> {
			try {
				holder[0] = supplier.get();
			} catch (Throwable error) {
				holder[0] = "{\"error\":\"" + error + "\"}";
			} finally {
				latch.countDown();
			}
		});
		try {
			latch.await(2, java.util.concurrent.TimeUnit.SECONDS);
		} catch (InterruptedException interrupted) {
			Thread.currentThread().interrupt();
		}
		return holder[0] == null ? "{\"error\":\"timeout\"}" : holder[0];
	}

	private static String describe(Minecraft client, BlockPos pos) {
		if (client.level == null) {
			return "{\"error\":\"no level\"}";
		}
		BlockState state = client.level.getBlockState(pos);
		return String.format(
			"{\"pos\":[%d,%d,%d],\"id\":\"%s\",\"passable\":%s,\"walkable\":%s}",
			pos.getX(), pos.getY(), pos.getZ(),
			state.getBlock().builtInRegistryHolder().key().identifier(),
			state.getCollisionShape(client.level, pos).isEmpty(),
			Pathfinder.walkable(client.level, pos));
	}

	private static void tick(Minecraft client) {
		LocalPlayer player = client.player;
		if (player == null || client.level == null || client.gameMode == null) {
			clearTasks();
			digTarget = null;
			joined = false;
			captureDisconnect(client);
			return;
		}
		if (keyForward == null) {
			keyForward = client.options.keyUp;
			keyJump = client.options.keyJump;
			keyShift = client.options.keyShift;
		}
		if (!joined) {
			joined = true;
			lastDetail = "idle";
			lastDisconnectReason = null;
			lastDisconnectKind = null;
		}

		// Dead: ask the server to respawn (as the death screen's button does), then close that screen.
		if (player.isDeadOrDying()) {
			if (respawnCooldown-- <= 0) {
				respawnCooldown = RESPAWN_RETRY_TICKS;
				abortDig(client);
				clearTasks();
				releaseKeys(client);
				player.respawn();
				lastDetail = "respawned";
			}
			return;
		}
		respawnCooldown = 0;
		if (client.gui.screen() instanceof DeathScreen) {
			// Closing it while dead would only reopen it, so this waits for the living player.
			client.gui.setScreen(null);
		}

		// Mining: walk into reach first, then keep breaking until the block is gone.
		if (mineTarget != null) {
			double distance = Math.sqrt(player.getEyePosition().distanceToSqr(Vec3.atCenterOf(mineTarget)));
			if (distance > 3.5 && goal == null && path == null) {
				pendingMine = mineTarget;
				mineTarget = null;
				goal = pendingMine;
				walkTarget = null;
				lastDetail = "walking into reach of " + goal;
				return;
			}
			if (distance <= 3.5) {
				if (client.level.getBlockState(mineTarget).isAir()) {
					if (!mineSeenSolid) {
						lastDetail = "failed: no block at " + coords(mineTarget);
						mineTarget = null;
					} else if (++mineAirTicks >= CONFIRM_TICKS) {
						lastDetail = "mined " + coords(mineTarget);
						mineTarget = null;
						mineSeenSolid = false;
						mineAirTicks = 0;
					} else {
						lastDetail = "confirming break at " + coords(mineTarget);
					}
				} else if (mineAirTicks > 0) {
					// It read as air, now it is back: the server rejected the predicted break.
					client.gameMode.stopDestroyBlock();
					lastDetail = "failed: block restored at " + coords(mineTarget);
					mineTarget = null;
					mineSeenSolid = false;
					mineAirTicks = 0;
				} else {
					mineSeenSolid = true;
					lookAt(player, Vec3.atCenterOf(mineTarget));
					client.gameMode.continueDestroyBlock(mineTarget, Direction.UP);
					lastDetail = "mining " + mineTarget;
				}
			}
		}

		if (placeTarget != null) {
			double distance = Math.sqrt(player.getEyePosition().distanceToSqr(Vec3.atCenterOf(placeTarget)));
			if (distance > 3.5 && goal == null && path == null) {
				pendingPlace = placeTarget;
				placeTarget = null;
				goal = pendingPlace;
				lastDetail = "walking into reach of " + goal;
				return;
			}
			if (distance <= 3.5) {
				Vec3 center = Vec3.atCenterOf(placeTarget);
				lookAt(player, center);
				if (placeExpected == null) {
					if (!(player.getMainHandItem().getItem() instanceof BlockItem blockItem)) {
						lastDetail = "failed to place at " + coords(placeTarget) + ": held item is not a block";
						placeTarget = null;
					} else {
						// Sneak so a click on a chest, door or crafting table places instead of using it.
						placeExpected = blockItem.getBlock();
						placeSneakTicks = 0;
						keyShift.setDown(true);
						lastDetail = "placing at " + coords(placeTarget);
					}
				} else if (++placeSneakTicks >= SNEAK_TICKS) {
					BlockHitResult hit = new BlockHitResult(center, Direction.UP, placeTarget.below(), false);
					client.gameMode.useItemOn(player, InteractionHand.MAIN_HAND, hit);
					keyShift.setDown(false);
					placeCheck = placeTarget;
					placeCheckTicks = 0;
					placeTarget = null;
					lastDetail = "checking place at " + coords(placeCheck);
				}
			}
		}

		// The client predicts placements; only the block that is still there CONFIRM_TICKS later counts.
		if (placeCheck != null && ++placeCheckTicks >= CONFIRM_TICKS) {
			lastDetail = client.level.getBlockState(placeCheck).is(placeExpected)
				? "placed " + coords(placeCheck)
				: "failed to place at " + coords(placeCheck);
			placeCheck = null;
			placeExpected = null;
		}

		// Straight steering (used by /move).
		if (walkTarget != null) {
			Vec3 delta = walkTarget.subtract(player.position());
			double horizontal = Math.sqrt(delta.x * delta.x + delta.z * delta.z);
			if (horizontal < 1.2) {
				releaseKeys(client);
				lastDetail = "arrived at " + walkTarget;
				walkTarget = null;
			} else {
				float yaw = (float) (Math.toDegrees(Math.atan2(delta.z, delta.x))) - 90.0f;
				player.setYRot(yaw);
				player.setXRot(0.0f);
				keyForward.setDown(true);
				keyJump.setDown(player.onGround() && (player.horizontalCollision || delta.y > 0.6));
				lastDetail = String.format("walking %.1f blocks to %s", horizontal, walkTarget);
			}
		}

		// A* path following.
		if (goal != null && path == null) {
			path = Pathfinder.find(client.level, player, player.blockPosition(), goal, 256);
			pathIndex = 0;
			resetNodeProgress();
			if (path == null || path.isEmpty()) {
				lastDetail = "no path to " + goal;
				goal = null;
				path = null;
			} else {
				lastDetail = "path with " + path.size() + " nodes to " + goal;
			}
		}
		if (path != null && !path.isEmpty()) {
			if (pathIndex >= path.size()) {
				releaseKeys(client);
				lastDetail = "arrived at " + goal;
				goal = null;
				path = null;
				digGuard.reset();
				if (pendingMine != null) {
					mineTarget = pendingMine;
					pendingMine = null;
				}
				if (pendingPlace != null) {
					placeTarget = pendingPlace;
					pendingPlace = null;
				}
			} else if (digStep(client, player, path.get(pathIndex))) {
				// Breaking the way open; steering resumes on a fresh path.
			} else {
				BlockPos waypoint = path.get(pathIndex).feet();
				Vec3 center = new Vec3(waypoint.getX() + 0.5, player.getY(), waypoint.getZ() + 0.5);
				Vec3 delta = center.subtract(player.position());
				double horizontal = Math.sqrt(delta.x * delta.x + delta.z * delta.z);
				// A drop or step-up node counts only once the feet are at its height: at a ledge the
				// player is already within 0.9 horizontally, and the next step must not start up there.
				double vertical = player.getY() - waypoint.getY();
				boolean atHeight = vertical > -0.5 && vertical < 1.0;
				double distance = Math.sqrt(delta.x * delta.x + delta.z * delta.z + vertical * vertical);
				if (distance < bestNodeDistance - PROGRESS_DISTANCE) {
					bestNodeDistance = distance;
					progressTicks = 0;
				}
				if (horizontal < 0.9 && atHeight) {
					pathIndex++;
					resetNodeProgress();
				} else if (++nodeTicks > NODE_TIMEOUT_TICKS) {
					// Hovering over a node at the wrong height (water, an unplanned landing) never
					// reaches it, and the small moves around it would keep the other guards quiet.
					giveUpPath(client, String.format("stuck at node %s (feet y=%.2f)", coords(waypoint), player.getY()));
				} else if (++progressTicks > PROGRESS_TICKS) {
					giveUpPath(client, String.format("stuck at %.2f,%.2f,%.2f (no progress to node %s)",
						player.getX(), player.getY(), player.getZ(), coords(waypoint)));
				} else {
					float yaw = (float) (Math.toDegrees(Math.atan2(delta.z, delta.x))) - 90.0f;
					player.setYRot(yaw);
					// Right over the node but at the wrong height: stop pushing and let it settle.
					keyForward.setDown(horizontal >= 0.3);
					keyJump.setDown(player.onGround() && player.horizontalCollision);
					lastDetail = String.format("path %d/%d (%.1f blocks)", pathIndex, path.size(), horizontal);
				}
			}
		}

		// Stuck guard: if the player makes no horizontal progress for five seconds, stop honestly.
		// Only x/z count, so jumping against a wall is still stuck. Standing still while digging
		// is expected; the dig has its own timeout. Path following also has the per-node progress
		// and timeout checks above, which jitter around a node cannot reset.
		Vec3 position = player.position();
		double movedX = position.x - lastPosition.x;
		double movedZ = position.z - lastPosition.z;
		if (digTarget == null && movedX * movedX + movedZ * movedZ < STUCK_DISTANCE * STUCK_DISTANCE
			&& (path != null || walkTarget != null)) {
			stuckTicks++;
			if (stuckTicks > STUCK_TICKS) {
				releaseKeys(client);
				lastDetail = "stuck at " + position;
				goal = null;
				path = null;
				digGuard.reset();
				walkTarget = null;
				stuckTicks = 0;
			}
		} else {
			stuckTicks = 0;
			lastPosition = position;
		}
	}

	/**
	 * Break the blocks of {@code step} that are still solid, one per call: stand still,
	 * aim, keep destroying. Returns false once the step is clear and can be walked into.
	 * A finished dig drops the path so the next tick plans again from the opened terrain.
	 */
	private static boolean digStep(Minecraft client, LocalPlayer player, Pathfinder.Step step) {
		Terrain terrain = Terrain.of(client.level, player);
		BlockPos block = null;
		for (BlockPos candidate : step.dig()) {
			if (!terrain.passable(candidate)) {
				block = candidate;
				break;
			}
		}
		if (block == null) {
			if (digTarget == null) {
				return false;
			}
			digTarget = null;
			path = null;
			return true;
		}
		releaseKeys(client);
		// A fresh dig (after a replan) of a block dug before means the server put it back.
		boolean rejected = digTarget == null && !digGuard.tryDig(block);
		if (!block.equals(digTarget)) {
			digTarget = block;
			digTicks = 0;
		}
		if (rejected || ++digTicks > DIG_TIMEOUT_TICKS) {
			abortDig(client);
			lastDetail = "dig timeout at " + coords(block);
			goal = null;
			path = null;
			return true;
		}
		lookAt(player, Vec3.atCenterOf(block));
		client.gameMode.continueDestroyBlock(block, Direction.UP);
		lastDetail = "digging " + coords(block);
		return true;
	}

	/** Start counting progress toward a new path node. */
	private static void resetNodeProgress() {
		nodeTicks = 0;
		progressTicks = 0;
		bestNodeDistance = Double.MAX_VALUE;
	}

	/** Stop following the path: release the keys and report why. */
	private static void giveUpPath(Minecraft client, String detail) {
		releaseKeys(client);
		lastDetail = detail;
		goal = null;
		path = null;
		digGuard.reset();
	}

	/** Drop every movement, mine and place task (not the dig in progress: see {@link #abortDig}). */
	private static void clearTasks() {
		walkTarget = null;
		mineTarget = null;
		placeTarget = null;
		pendingMine = null;
		pendingPlace = null;
		resetMineAndPlace();
		goal = null;
		path = null;
		digGuard.reset();
	}

	/** Stop any dig in progress; callers drop or replace the goal, so the attempt counts go too. */
	private static void abortDig(Minecraft client) {
		if (digTarget != null && client.gameMode != null) {
			client.gameMode.stopDestroyBlock();
		}
		digTarget = null;
		digGuard.reset();
	}

	/** Forget mine and place progress; releases sneak if a place was waiting to click. */
	private static void resetMineAndPlace() {
		mineSeenSolid = false;
		mineAirTicks = 0;
		placeExpected = null;
		placeSneakTicks = 0;
		placeCheck = null;
		placeCheckTicks = 0;
		if (keyShift != null) {
			keyShift.setDown(false);
		}
	}

	/** Select the hotbar slot holding {@code itemId}: "selected", "missing" or "no player". */
	private static String selectHotbar(Minecraft client, String itemId) {
		LocalPlayer player = client.player;
		if (player == null) {
			return "no player";
		}
		String wanted = itemId.contains(":") ? itemId : "minecraft:" + itemId;
		for (int slot = 0; slot < HOTBAR_SIZE; slot++) {
			ItemStack stack = player.getInventory().getItem(slot);
			if (!stack.isEmpty() && BuiltInRegistries.ITEM.getKey(stack.getItem()).toString().equals(wanted)) {
				player.getInventory().setSelectedSlot(slot);
				return "selected";
			}
		}
		return "missing";
	}

	private static String coords(BlockPos pos) {
		return pos.getX() + "," + pos.getY() + "," + pos.getZ();
	}

	private static void lookAt(LocalPlayer player, Vec3 target) {
		Vec3 eye = player.getEyePosition();
		Vec3 delta = target.subtract(eye);
		double horizontal = Math.sqrt(delta.x * delta.x + delta.z * delta.z);
		player.setYRot((float) (Math.toDegrees(Math.atan2(delta.z, delta.x))) - 90.0f);
		player.setXRot((float) (-Math.toDegrees(Math.atan2(delta.y, horizontal))));
	}

	private static void releaseKeys(Minecraft client) {
		if (keyForward != null) {
			keyForward.setDown(false);
			keyJump.setDown(false);
		}
	}

	/** Structured connection view for the manager (CON-8): phase and last kick reason. */
	private static String connection() {
		boolean inPlay = Minecraft.getInstance().player != null;
		String reason = lastDisconnectReason;
		String phase = inPlay ? "PLAY" : (reason != null ? "DISCONNECTED" : "CONNECTING");
		String last = reason == null ? "null" : String.format(
			"{\"reason\":\"%s\",\"kind\":\"%s\",\"at\":%d}",
			reason.replace("\\", "\\\\").replace("\"", "'").replace("\n", " ").replace("\r", ""),
			lastDisconnectKind == null ? "transient" : lastDisconnectKind, lastDisconnectAt);
		return String.format("{\"phase\":\"%s\",\"lastDisconnect\":%s}", phase, last);
	}

	/** Read the reason off the vanilla disconnect screen (private field, unnamed module). */
	private static void captureDisconnect(Minecraft client) {
		if (!(client.gui.screen() instanceof DisconnectedScreen screen)) {
			return;
		}
		try {
			if (disconnectDetailsField == null) {
				java.lang.reflect.Field field = DisconnectedScreen.class.getDeclaredField("details");
				field.setAccessible(true);
				disconnectDetailsField = field;
			}
			Object details = disconnectDetailsField.get(screen);
			if (details == null) {
				return;
			}
			Object reasonObject = details.getClass().getMethod("reason").invoke(details);
			if (!(reasonObject instanceof Component component)) {
				return;
			}
			String text = component.getString().strip();
			if (text.isEmpty() || text.equals(lastDisconnectReason)) {
				return;
			}
			lastDisconnectReason = text;
			lastDisconnectKind = kindFor(text);
			lastDisconnectAt = System.currentTimeMillis();
		} catch (ReflectiveOperationException | RuntimeException ignored) {
			// Older clients without the field keep the log fallback (join_timeout).
		}
	}

	private static String kindFor(String reason) {
		String lowered = reason.toLowerCase(java.util.Locale.ROOT);
		if (lowered.contains("white-list") || lowered.contains("whitelist") || lowered.contains("banned")) {
			return "permanent";
		}
		if (lowered.contains("another location")) {
			return "duplicate";
		}
		if (lowered.contains("verify username") || lowered.contains("invalid session")
			|| lowered.contains("authenticat") || lowered.contains("not authenticated")) {
			return "auth";
		}
		return "transient";
	}

	/** Nächste Blöcke eines Typs um den Spieler (Client kennt die Chunks). */
	private static String scan(String blockId, int radius, int limit) {
		Minecraft c = client();
		if (c.player == null || c.level == null) return "{\"ok\":false,\"detail\":\"no world\"}";
		BlockPos center = c.player.blockPosition();
		java.util.List<BlockPos> found = new java.util.ArrayList<>();
		for (BlockPos pos : BlockPos.betweenClosed(center.offset(-radius, -8, -radius), center.offset(radius, 8, radius))) {
			BlockState state = c.level.getBlockState(pos);
			if (!state.isAir() && BuiltInRegistries.BLOCK.getKey(state.getBlock()).toString().equals(blockId)) {
				found.add(pos.immutable());
			}
		}
		found.sort(java.util.Comparator.comparingDouble(pos -> pos.distSqr(center)));
		StringBuilder sb = new StringBuilder("{\"ok\":true,\"block\":\"" + blockId + "\",\"count\":" + found.size() + ",\"pos\":[");
		int used = 0;
		for (BlockPos pos : found) {
			if (used >= limit) break;
			if (used > 0) sb.append(',');
			sb.append('[').append(pos.getX()).append(',').append(pos.getY()).append(',').append(pos.getZ()).append(']');
			used++;
		}
		sb.append("]}");
		return sb.toString();
	}

	private static String state() {
		Minecraft client = Minecraft.getInstance();
		LocalPlayer player = client.player;
		if (player == null) {
			return "{\"inGame\":false,\"detail\":\"no player (menu or connecting)\"}";
		}
		String dimension = client.level == null ? "?" : client.level.dimension().identifier().toString();
		return String.format(
			"{\"inGame\":true,\"name\":\"%s\",\"pos\":[%.2f,%.2f,%.2f],\"yaw\":%.1f,\"pitch\":%.1f,"
				+ "\"health\":%.1f,\"food\":%d,\"dimension\":\"%s\",\"onGround\":%s,\"path\":%d,\"detail\":\"%s\"}",
			player.getScoreboardName(), player.getX(), player.getY(), player.getZ(),
			player.getYRot(), player.getXRot(), player.getHealth(), player.getFoodData().getFoodLevel(),
			dimension, player.onGround(), path == null ? 0 : path.size(),
			lastDetail.replace("\"", "'"));
	}

	private static void respond(HttpExchange exchange, String body) throws IOException {
		byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
		exchange.getResponseHeaders().add("content-type", "application/json");
		exchange.sendResponseHeaders(200, bytes.length);
		try (OutputStream out = exchange.getResponseBody()) {
			out.write(bytes);
		}
	}

	private static Map<String, String> query(HttpExchange exchange) {
		Map<String, String> values = new HashMap<>();
		String raw = exchange.getRequestURI().getRawQuery();
		if (raw == null) {
			return values;
		}
		for (String pair : raw.split("&")) {
			int split = pair.indexOf('=');
			if (split > 0) {
				values.put(URLDecoder.decode(pair.substring(0, split), StandardCharsets.UTF_8),
					URLDecoder.decode(pair.substring(split + 1), StandardCharsets.UTF_8));
			}
		}
		return values;
	}

	private static double num(Map<String, String> query, String key) {
		return Double.parseDouble(query.getOrDefault(key, "0"));
	}
}
