package gg.kai.connector;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.Executors;

import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;

/**
 * Client-side control API for the AIBrain connector.
 *
 * <p>The agent talks to a real Minecraft client over a tiny local HTTP server,
 * so it can join any server the way a player does: no server-side mod, no RCON.
 * Movement is deliberately simple steering (look, walk, jump); the LLM decides
 * where to go, this class only executes.</p>
 */
public final class ConnectorClient implements ClientModInitializer {
	private static final int PORT = Integer.getInteger("connector.port", 8799);

	private static Vec3 walkTarget;
	private static BlockPos mineTarget;
	private static Vec3 placeTarget;
	private static String lastDetail = "idle";
	private static HttpServer server;
	private static KeyMapping keyForward;
	private static KeyMapping keyJump;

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
			server = HttpServer.create(new InetSocketAddress("127.0.0.1", PORT), 0);
			server.setExecutor(Executors.newSingleThreadExecutor());
			server.createContext("/state", exchange -> respond(exchange, state()));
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
					lastDetail = "walk to " + walkTarget;
				});
				respond(exchange, "{\"ok\":true,\"target\":\"" + walkTarget + "\"}");
			});
			server.createContext("/stop", exchange -> {
				Minecraft client = Minecraft.getInstance();
				client.execute(() -> {
					walkTarget = null;
					mineTarget = null;
					placeTarget = null;
					releaseKeys(client);
					lastDetail = "stopped";
				});
				respond(exchange, "{\"ok\":true}");
			});
			server.createContext("/mine", exchange -> {
				Map<String, String> query = query(exchange);
				Minecraft client = Minecraft.getInstance();
				client.execute(() -> {
					mineTarget = BlockPos.containing(num(query, "x"), num(query, "y"), num(query, "z"));
					lastDetail = "mine " + mineTarget;
				});
				respond(exchange, "{\"ok\":true}");
			});
			server.createContext("/place", exchange -> {
				Map<String, String> query = query(exchange);
				Minecraft client = Minecraft.getInstance();
				client.execute(() -> {
					placeTarget = new Vec3(num(query, "x"), num(query, "y"), num(query, "z"));
					lastDetail = "place at " + placeTarget;
				});
				respond(exchange, "{\"ok\":true}");
			});
			server.start();
			System.out.println("[connector] control API on 127.0.0.1:" + PORT);
		} catch (IOException error) {
			System.err.println("[connector] could not start control API: " + error);
		}
	}

	private static void tick(Minecraft client) {
		LocalPlayer player = client.player;
		if (player == null || client.level == null || client.gameMode == null) {
			walkTarget = null;
			mineTarget = null;
			placeTarget = null;
			return;
		}
		if (keyForward == null) {
			keyForward = client.options.keyUp;
			keyJump = client.options.keyJump;
		}
		if (walkTarget != null) {
			Vec3 eye = player.position();
			Vec3 delta = walkTarget.subtract(eye);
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
				// Hop over one-block steps and fences; cheap but effective.
				keyJump.setDown(player.horizontalCollision || player.onGround() && delta.y > 0.6);
				lastDetail = String.format("walking %.1f blocks to %s", horizontal, walkTarget);
			}
		}
		if (mineTarget != null) {
			if (client.level.getBlockState(mineTarget).isAir()) {
				mineTarget = null;
				lastDetail = "block broken";
			} else {
				Vec3 center = Vec3.atCenterOf(mineTarget);
				lookAt(player, center);
				client.gameMode.continueDestroyBlock(mineTarget, Direction.UP);
				lastDetail = "mining " + mineTarget;
			}
		}
		if (placeTarget != null) {
			Vec3 center = Vec3.atCenterOf(BlockPos.containing(placeTarget));
			lookAt(player, center);
			BlockPos pos = BlockPos.containing(placeTarget);
			BlockHitResult hit = new BlockHitResult(center, Direction.UP, pos.below(), false);
			client.gameMode.useItemOn(player, InteractionHand.MAIN_HAND, hit);
			placeTarget = null;
			lastDetail = "placed at " + pos;
		}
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

	private static String state() {
		Minecraft client = Minecraft.getInstance();
		LocalPlayer player = client.player;
		if (player == null) {
			return "{\"inGame\":false,\"detail\":\"no player (menu or connecting)\"}";
		}
		String dimension = client.level == null ? "?" : client.level.dimension().identifier().toString();
		return String.format(
			"{\"inGame\":true,\"name\":\"%s\",\"pos\":[%.2f,%.2f,%.2f],\"yaw\":%.1f,\"pitch\":%.1f,"
				+ "\"health\":%.1f,\"food\":%d,\"dimension\":\"%s\",\"onGround\":%s,\"detail\":\"%s\"}",
			player.getScoreboardName(), player.getX(), player.getY(), player.getZ(),
			player.getYRot(), player.getXRot(), player.getHealth(), player.getFoodData().getFoodLevel(),
			dimension, player.onGround(), lastDetail.replace("\"", "'"));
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
