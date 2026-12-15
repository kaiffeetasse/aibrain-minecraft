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
import net.fabricmc.fabric.api.client.message.v1.ClientReceiveMessageEvents;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.DeathScreen;
import net.minecraft.client.gui.screens.DisconnectedScreen;

import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.inventory.AbstractFurnaceMenu;
import net.minecraft.world.inventory.ContainerInput;
import net.minecraft.world.inventory.CraftingMenu;
import net.minecraft.world.inventory.Slot;
import net.minecraft.network.chat.Component;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.AABB;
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
	/** /place answers only after the click and its CONFIRM_TICKS check, never on the client prediction. */
	private static final long PLACE_WAIT_MS = 5000L;
	/** /bucket answers only after the server had time to send the new fluid state (F-045/F-046). */
	private static final long BUCKET_WAIT_MS = 600L;
	/**
	 * Eye-to-block-centre distance at which /mine starts breaking instead of walking closer.
	 * F-137: was 3.5, so a cell 3.6 blocks away (diagonal in the 2-wide stair shaft) made the bot
	 * walk *to the solid block itself*, the planner ended 2.9 blocks away ("stopped short") and the
	 * pending mine was cancelled without ever breaking. Vanilla reach is 4.5; 4.3 keeps a margin.
	 */
	private static final double MINE_REACH = 4.3;

	/** Held item, expected fluid and click result of the running bucket action. */
	private static String bucketHand = "";
	private static String bucketExpect = "";
	private static String bucketBefore = "";
	private static String bucketClickResult = "";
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
	/** F-184c: Wasser-Rettung nur nach aktivem Auftrag, nicht nach /stop. */
	private static boolean autoRescue = true;
	private static int waterEscapeTicks;
	private static Vec3 waterEscapeTarget;
	/** Letzte Position je Tick + Ringpuffer der Auffälligkeiten (Teleport-Verdacht). */
	private static Vec3 lastTickPos;
	private static final java.util.ArrayDeque<String> motionTrail = new java.util.ArrayDeque<>();
	private static final int MOTION_TRAIL_MAX = 400;
	private static BlockPos goal;
	private static List<Pathfinder.Step> path;
	private static int pathIndex;
	/** Block the path follower is breaking right now, and for how many ticks. */
	private static BlockPos digTarget;
	private static int digTicks;
	/** F-183: Brueckenbau — Stuetzblock, auf den gerade gewartet wird, und Tickzaehler. */
	private static BlockPos bridgeTarget;
	private static int bridgeTicks;
	private static final DigGuard digGuard = new DigGuard();
	private static BlockPos mineTarget;
	private static BlockPos placeTarget;
	private static BlockPos pendingMine;
	/** F-184: kurzer Seitschritt, wenn das Ziel direkt unter den Fuessen liegt. */
	private static int strafeTicks;
	private static int strafeAttempts;
	private static BlockPos pendingPlace;
	/** The mine target was seen as a solid block (at /mine or while breaking it). */
	private static boolean mineSeenSolid;
	/** Ticks the mine target has read as air after it was seen solid. */
	private static int mineAirTicks;
	/** Block the held item places, set once sneak is pressed for the click. */
	private static Block placeExpected;
	private static int placeSneakTicks;
	/** Ticks spent stepping aside from a target cell inside the player's own body (F-029/F-036). */
	private static int placeStepTicks;
	private static final int PLACE_STEP_TICKS = 60;
	/** Position clicked, waiting CONFIRM_TICKS before the world is checked. */
	private static BlockPos placeCheck;
	private static int placeCheckTicks;
	/**
	 * A desynced hand put a different block than the requested item into the world (F-034). That block
	 * is mined again and its drop collected before /place answers, so no foreign block stays in a build.
	 */
	private static BlockPos placeWrongPos;
	private static Block placeWrongBlock;
	private static String placeWrongId = "";
	/** The target cell was air right before the click: only then may a foreign block be removed again. */
	private static boolean placeTargetWasAir;
	private static int placeCleanupTicks;
	private static int placeCleanupAirTicks;
	private static int placeCollectExpect;
	private static boolean placeCollecting;
	private static volatile boolean placeCleanupActive;
	/** Upper bound for removal + pickup of a wrongly placed block (15 s). */
	private static final int CLEANUP_MAX_TICKS = 300;
	/** Answer for the /place call that is still waiting: null while open, then the JSON it gets. */
	private static volatile String placeOutcome;
	/**
	 * Written by the client thread and by the action handlers: /goto, /mine and /place reset it
	 * before they answer, so a poll after the answer never sees the previous action's result.
	 */
	private static volatile String lastDetail = "idle";
	// --- Job engine: one task, many blocks, decided on the client tick -----------
	// A real player picks a cluster, keeps the tool in hand and mines block after
	// block; they do not ask a remote script per block. State lives here so the
	// outcome is deterministic and survives HTTP latency.
	private static boolean jobActive;
	private static String jobBlock = "";
	private static int jobWanted;
	private static int jobBaseline;
	private static int jobMined;
	private static int jobRadius = 32;
	private static String jobState = "idle"; // walk | mine | done | failed
	private static String jobDetail = "";
	// F-105: ein unerreichbares Ziel kostete 20 s (jobTicks-Deckel) und /job/status
	// sagte nicht, warum. Jetzt zaehlen Pfad-Fehlschlaege und der Grund steht im Status.
	private static int jobPathFails;
	private static String jobLastError = "kein Pfad";
	private static final java.util.List<BlockPos> jobTargets = new java.util.ArrayList<>();
	private static BlockPos jobTarget;
	private static int jobTicks;
	private static int jobSkipped;
	private static long jobStartedAt;
	private static int jobPickupTicks;
	private static boolean jobEnding;
	private static final java.util.List<BlockPos> jobMinedSpots = new java.util.ArrayList<>();

	private static HttpServer server;
	// Chat-Eingang: der Client hoert zu (vorher gab es nur /chat zum Senden).
	private static final java.util.ArrayDeque<String[]> CHAT_INBOX = new java.util.ArrayDeque<>();
	private static long chatSeq;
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
	// --- Crafting (recipe book free, deterministic click queue) ---
	private static final java.util.Deque<int[]> craftClicks = new java.util.ArrayDeque<>(); // {slot, button, input}
	private static volatile boolean craftActive;
	private static volatile boolean craftRecover;   // F-114: Grid/Cursor werden noch aufgeraeumt
	private static volatile int craftPlaced;        // nur "Klicks eingereiht", kein Erfolg
	private static volatile String craftItem = "";
	private static volatile int craftWanted;
	private static volatile int craftMade;
	private static int craftWait;
	// --- Kiste: Items hineinlegen (Container-Protokoll) ---
	private static volatile boolean depositActive;
	private static String depositItem = "";
	private static int depositWanted;
	private static int depositTicks;
	private static String depositDetail = "";
	private static volatile String craftDetail = "";
	// F-131: craftMade war eine Client-Behauptung ("Ergebnis-Slot war nicht leer"),
	// der Server konnte den Klick verworfen haben. Jetzt zaehlt nur, was im
	// (server-synchronisierten) Inventar wirklich ankommt.
	private static int craftBaseline;            // Bestand des Ergebnis-Items vor dem Craft
	private static volatile String craftVerifyId = "";  // tatsaechlich entnommene ID
	private static boolean craftPendingTake;     // QUICK_MOVE raus, Bestaetigung steht aus
	private static int craftTakeWait;
	private static int craftTakeRetry;
	// F-132: der HTTP-Server ist einspaennig, /menu blockiert hinter /craft — deshalb
	// schreibt der Tick selbst nach jedem Klick mit, wie Grid und Cursor aussehen.
	private static final java.util.ArrayDeque<String> craftTrace = new java.util.ArrayDeque<>();
	private static final int CRAFT_TRACE_MAX = 24;
	// F-133: der Ergebnis-Slot ist eine Client-Vorhersage. Bleibt er leer, obwohl das Grid
	// serverseitig voll ist (RCON 134->131), entscheidet der Server: ein blinder
	// QUICK_MOVE auf Slot 0 laesst ihn craften, auch ohne Client-Vorhersage.
	private static boolean craftBlindTake;
	// --- Ofen (Container-Klicks auf AbstractFurnaceMenu: 0 Einsatz, 1 Brennstoff, 2 Ergebnis) ---
	private static final java.util.Deque<int[]> smeltClicks = new java.util.ArrayDeque<>(); // {slot, button, input}
	private static int openMenuId;            // F-039: serverseitig offenes Container-Menue
	private static String openMenuLabel = "";
	private static boolean smeltActive;
	private static String smeltDetail = "";
	private static int smeltWanted;
	private static int smeltMade;
	private static int smeltWait;
	private static int smeltPhase;   // 0 = Ofen oeffnen, 1 = einlegen, 2 = warten, 3 = Ergebnis abholen
	private static int smeltTicks;
	private static int smeltHaveLast;  // F-026: letzter Ergebnisstand, um Stillstand zu erkennen
	private static int smeltStall;
	private static int smeltResultBefore;  // F-010: Bestand vor dem Schmelzen, damit "gemacht" ein Zuwachs ist
	private static int smeltRetries;
	private static BlockPos smeltFurnace;
	private static String smeltInput = "minecraft:raw_iron";   // F-010: beliebiges Ofen-Rezept
	private static String smeltFuel = "minecraft:coal";
	private static String smeltResult = "minecraft:iron_ingot";
	// --- Nahkampf / Selbstschutz ---
	private static boolean fightActive;
	private static int fightTicks;
	private static int fightSwing;
	private static String fightDetail = "";
	private static int fleeTicks;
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
		ClientReceiveMessageEvents.CHAT.register((message, signed, sender, bound, instant) -> {
			if (sender == null) return;
			rememberChat(sender.name(), message.getString());
		});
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
				var inv = c.player.getInventory();
				int size = inv.getContainerSize();
				Map<String, Integer> counts = new java.util.LinkedHashMap<>();
				StringBuilder slots = new StringBuilder("[");
				// Vanilla-Reihenfolge: 0..8 Hotbar, 9..35 Rucksack, 36..39 Ruestung
				// (Stiefel, Hose, Brust, Helm), 40 Schildhand. Die UI ordnet das.
				for (int slot = 0; slot < size; slot++) {
					if (slot > 0) slots.append(',');
					ItemStack stack = inv.getItem(slot);
					if (stack.isEmpty()) {
						slots.append("null");
						continue;
					}
					String id = BuiltInRegistries.ITEM.getKey(stack.getItem()).toString();
					slots.append("{\"id\":\"").append(id).append("\",\"count\":").append(stack.getCount()).append('}');
					counts.merge(id, stack.getCount(), Integer::sum);
				}
				slots.append(']');
				StringBuilder sb = new StringBuilder("{\"ok\":true,\"selected\":").append(inv.getSelectedSlot())
					.append(",\"size\":").append(size).append(",\"slots\":").append(slots).append(",\"items\":{");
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
				int radius = Math.max(1, Math.min(48, (int) num(query, "radius")));
				int limit = Math.max(1, Math.min(32, (int) num(query, "limit")));
				// F-042: /scan sah fest nur center.y+-8 — Lava unter y=40 war damit unsichtbar.
				// y0/y1 sind absolute Welt-Y-Grenzen; ohne Angabe bleibt das alte Verhalten.
				Integer y0 = query.containsKey("y0") ? (int) num(query, "y0") : null;
				Integer y1 = query.containsKey("y1") ? (int) num(query, "y1") : null;
				respond(exchange, onClientThread(() -> scan(wanted, radius, limit, y0, y1)));
			});

			server.createContext("/trace", exchange -> {
				Map<String, String> q = query(exchange);
				int limit = (int) Math.max(1, Math.min(MOTION_TRAIL_MAX, q.containsKey("n") ? num(q, "n") : 100));
				StringBuilder sb = new StringBuilder("{\"ok\":true,\"events\":[");
				java.util.List<String> snapshot;
				synchronized (ConnectorClient.class) {
					snapshot = new java.util.ArrayList<>(motionTrail);
				}
				int from = Math.max(0, snapshot.size() - limit);
				for (int i = from; i < snapshot.size(); i++) {
					if (i > from) sb.append(',');
					sb.append(snapshot.get(i));
				}
				sb.append("]}");
				respond(exchange, sb.toString());
			});

			server.createContext("/map", exchange -> {
				Map<String, String> q = query(exchange);
				Minecraft mine = client();
				int px = mine.player == null ? 0 : mine.player.blockPosition().getX();
				int pz = mine.player == null ? 0 : mine.player.blockPosition().getZ();
				int w = (int) Math.max(8, Math.min(128, q.containsKey("w") ? num(q, "w") : 64));
				int h = (int) Math.max(8, Math.min(128, q.containsKey("h") ? num(q, "h") : 64));
				int x0 = (int) (q.containsKey("x0") ? num(q, "x0") : px - w / 2);
				int z0 = (int) (q.containsKey("z0") ? num(q, "z0") : pz - h / 2);
				int yTop = (int) (q.containsKey("ytop") ? num(q, "ytop") : 96);
				int yBottom = (int) (q.containsKey("ybot") ? num(q, "ybot") : 40);
				boolean canopy = q.containsKey("canopy") && !"0".equals(q.get("canopy"));
				respond(exchange, onClientThread(() -> map(x0, z0, w, h, yTop, yBottom, canopy)));
			});

			server.createContext("/box", exchange -> {
				Map<String, String> q = query(exchange);
				int bx = (int) num(q, "x0");
				int by = (int) num(q, "y0");
				int bz = (int) num(q, "z0");
				int bw = (int) Math.max(1, Math.min(48, q.containsKey("w") ? num(q, "w") : 16));
				int bh = (int) Math.max(1, Math.min(32, q.containsKey("h") ? num(q, "h") : 16));
				int bd = (int) Math.max(1, Math.min(48, q.containsKey("d") ? num(q, "d") : 16));
				respond(exchange, onClientThread(() -> box(bx, by, bz, bw, bh, bd)));
			});

			server.createContext("/fight", exchange -> {
				Map<String, String> q = query(exchange);
				int seconds = (int) num(q, "seconds");
				final int ticks = Math.max(20, Math.min(1200, (seconds <= 0 ? 10 : seconds) * 20));
				respond(exchange, onClientThread(() -> {
					fightActive = true;
					fightTicks = ticks;
					fightDetail = "kaempfe";
					return "{\"ok\":true}";
				}));
			});

			server.createContext("/fight/status", exchange -> respond(exchange,
				"{\"active\":" + fightActive + ",\"detail\":\"" + fightDetail.replace("\"", "'") + "\"}"));

			server.createContext("/locate", exchange -> {
				Map<String, String> q = query(exchange);
				String biome = q.getOrDefault("biome", "forest").toLowerCase();
				int max = (int) num(q, "radius");
				final int limit = max <= 0 ? 768 : Math.min(2048, max);
				final String needle = biome;
				respond(exchange, onClientThread(() -> locateBiome(needle, limit)));
			});

			server.createContext("/hold", exchange -> {
				Map<String, String> q = query(exchange);
				String item = q.getOrDefault("item", "");
				if (!item.contains(":")) item = "minecraft:" + item;
				final String id = item;
				respond(exchange, onClientThread(() -> holdItem(id)));
			});

			// Inventar-Slot tauschen (kein GUI-Klick): Hotbar <-> Rucksack.
			// Noetig, weil /place und /hold nur Hotbar-Slots 0..8 sehen.
			server.createContext("/swap", exchange -> {
				Map<String, String> q = query(exchange);
				final int from = (int) num(q, "from");
				final int to = (int) num(q, "to");
				final String closed = onClientThread(() -> closeMenuIfOpen());
				if (!closed.isEmpty()) sleepQuietly(200L);
				respond(exchange, onClientThread(() -> swapSlots(from, to)));
			});

			// Item aus dem Rucksack in einen Hotbar-Slot holen und auswaehlen.
			server.createContext("/hotbar", exchange -> {
				Map<String, String> q = query(exchange);
				String item = q.getOrDefault("item", "");
				if (!item.contains(":")) item = "minecraft:" + item;
				final String id = item;
				final int wantedSlot = q.containsKey("slot") ? (int) num(q, "slot") : -1;
				// F-039: erst das offene Menue schliessen, sonst verwirft der Server den SWAP.
				final String closed = onClientThread(() -> closeMenuIfOpen());
				if (!closed.isEmpty()) sleepQuietly(200L);
				String result = onClientThread(() -> moveToHotbar(id, wantedSlot));
				if (!closed.isEmpty() && result.endsWith("}")) {
					result = result.substring(0, result.length() - 1) + ",\"closedScreen\":\"" + closed + "\"}";
				}
				respond(exchange, result);
			});

			server.createContext("/use", exchange -> {
				Map<String, String> q = query(exchange);
				BlockPos target = BlockPos.containing(num(q, "x"), num(q, "y"), num(q, "z"));
				respond(exchange, onClientThread(() -> useBlock(target)));
			});

			// Eimer: /use (useItemOn) fuellt keinen Eimer, weil der Eimer seine
			// Fluessigkeit in Item.use() per eigenem Raycast sucht. Darum hier der
			// echte Rechtsklick-Pfad (useItem): Blick auf den Wasserblock, Vanilla
			// raycastet mit SOURCE_ONLY und fuellt/leert den Eimer auf Client und
			// Server gleich.
			server.createContext("/bucket/fill", exchange -> {
				Map<String, String> q = query(exchange);
				BlockPos target = BlockPos.containing(num(q, "x"), num(q, "y"), num(q, "z"));
				respond(exchange, bucketUse(target, false));
			});
			server.createContext("/bucket/empty", exchange -> {
				Map<String, String> q = query(exchange);
				BlockPos target = BlockPos.containing(num(q, "x"), num(q, "y"), num(q, "z"));
				respond(exchange, bucketUse(target, true));
			});

			server.createContext("/craft", exchange -> {
				Map<String, String> q = query(exchange);
				String item = q.getOrDefault("item", "");
				if (!item.contains(":")) item = "minecraft:" + item;
				int count = Math.max(1, Math.min(64, (int) num(q, "count")));
				final String id = item;
				final int want = count;
				// F-131: Status VOR dem Absetzen zuruecksetzen. Der Client-Thread kann die
				// Anfrage verfehlen (onClientThread-Timeout = {"error":"timeout"}, kein
				// "ok":false) — dann lieferte dieser Endpunkt den Status des VORIGEN Crafts
				// als frischen Erfolg (live: ok:true,made:1 ohne fertiges Stueck).
				craftMade = 0;
				craftPlaced = 0;
				craftItem = id;
				craftWanted = want;
				craftDetail = "angefordert";
				String started = onClientThread(() -> startCraft(id, want));
				// Alles ausser einem ausdruecklichen ok:true ist ein Fehlschlag (Timeout, error-JSON).
				if (!started.contains("\"ok\":true")) {
					respond(exchange, started);
					return;
				}
				// F-114: ok:true erst, wenn wirklich etwas gefertigt wurde. "placed" ist nur
				// die Zahl der eingereihten Klicks; die Wahrheit steht in craftMade/craftDetail
				// (dieselben Werte wie /craft/status). Waehrend des Wartens laeuft der Tick
				// auf dem Client-Thread weiter — hier schlaeft nur der HTTP-Thread.
				long deadline = System.currentTimeMillis() + 30000;
				while (craftActive && System.currentTimeMillis() < deadline) {
					sleepQuietly(100);
				}
				String detail = craftDetail + (craftActive ? " (Zeitlimit, laeuft noch)" : "");
				respond(exchange, "{\"ok\":" + (craftMade > 0) + ",\"made\":" + craftMade
					+ ",\"wanted\":" + craftWanted + ",\"placed\":" + craftPlaced
					+ ",\"active\":" + craftActive + ",\"detail\":\"" + detail.replace("\"", "'") + "\"}");
			});

			server.createContext("/craft/status", exchange -> respond(exchange, craftStatus()));

			server.createContext("/deposit", exchange -> {
				Map<String, String> q = query(exchange);
				String item = q.getOrDefault("item", "");
				if (!item.contains(":")) item = "minecraft:" + item;
				final String id = item;
				final int count = Math.max(1, Math.min(2304, (int) num(q, "count")));
				final BlockPos chest = BlockPos.containing(num(q, "x"), num(q, "y"), num(q, "z"));
				respond(exchange, onClientThread(() -> startDeposit(chest, id, count)));
			});

			server.createContext("/deposit/status", exchange -> respond(exchange,
				"{\"active\":" + depositActive + ",\"item\":\"" + depositItem + "\",\"detail\":\""
					+ depositDetail.replace("\"", "'") + "\"}"));

			// F-114: lesbarer Blick in das offene Menue — Grid (Slots 1..9 bzw. 1..4) und
			// Carried-Stack stehen in keinem `data get entity … Inventory`, waren damit
			// unsichtbar und ein Verlust nicht messbar. `?action=recover` raeumt beides
			// per Container-Klicks zurueck ins Inventar.
			server.createContext("/menu", exchange -> {
				String action = query(exchange).getOrDefault("action", "");
				if (action.equals("recover")) {
					respond(exchange, onClientThread(ConnectorClient::recoverCraftMenu));
					return;
				}
				respond(exchange, onClientThread(ConnectorClient::menuReport));
			});

		// Ofen: /use auf den Ofen, dann Einsatz (raw_iron) + Brennstoff (Kohle) per
		// Container-Klick einlegen und das Ergebnis (iron_ingot) abholen.
		server.createContext("/smelt", exchange -> {
			Map<String, String> q = query(exchange);
			BlockPos furnace = BlockPos.containing(num(q, "x"), num(q, "y"), num(q, "z"));
			int count = Math.max(1, Math.min(16, (int) num(q, "count")));
			String input = q.getOrDefault("item", "minecraft:raw_iron");
			String fuel = q.getOrDefault("fuel", "minecraft:coal");
			if (!input.contains(":")) input = "minecraft:" + input;
			if (!fuel.contains(":")) fuel = "minecraft:" + fuel;
			String result = q.getOrDefault("result", smeltResultFor(input));
			if (!result.contains(":")) result = "minecraft:" + result;
			final String in = input;
			final String fu = fuel;
			final String re = result;
			respond(exchange, onClientThread(() -> startSmelt(furnace, count, in, fu, re)));
		});
		server.createContext("/smelt/status", exchange -> respond(exchange, smeltStatus()));

			server.createContext("/job", exchange -> {
				Map<String, String> query = query(exchange);
				String block = query.getOrDefault("block", "minecraft:sand");
				if (!block.contains(":")) block = "minecraft:" + block;
				int count = (int) num(query, "count");
				int radius = (int) num(query, "radius");
				final String id = block;
				final int want = Math.max(1, Math.min(512, count));
				final int rad = radius <= 0 ? 32 : Math.max(4, Math.min(48, radius));
				respond(exchange, onClientThread(() -> startJob(id, want, rad)));
			});

			server.createContext("/job/status", exchange -> respond(exchange, jobStatus()));
			server.createContext("/job/stop", exchange -> respond(exchange, stopJob("gestoppt")));

			server.createContext("/player", exchange -> {
				Map<String, String> q = query(exchange);
				String name = q.getOrDefault("name", "");
				respond(exchange, onClientThread(() -> playerPos(name)));
			});

			server.createContext("/chat/inbox", exchange -> {
				Map<String, String> q = query(exchange);
				long since = 0;
				try { since = Long.parseLong(q.getOrDefault("since", "0")); } catch (NumberFormatException ignored) { }
				respond(exchange, chatInbox(since));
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
					autoRescue = true;
					if (client.player != null && client.player.isInWater()) {
						// Erst ans Ufer (Wasser-Rettung), danach gilt wieder /move.
						lastDetail = "move verworfen: im Wasser";
						return;
					}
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
				trace("goto", coords(target));
				client.execute(() -> {
					autoRescue = true;
					if (client.player != null && client.player.isInWater()) {
						// Deterministisch: Wasser hat Vorrang. Der Tick setzt walkTarget auf den
						// naechsten trockenen Standplatz; ein /goto wuerde das sofort loeschen
						// und der Bot bleibt im Sumpf stehen (Anfaengerfehler).
						lastDetail = "goto verworfen: im Wasser (erst ans Ufer)";
						return;
					}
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
			server.createContext("/probe", exchange -> {
				Map<String, String> query = query(exchange);
				BlockPos pos = BlockPos.containing(num(query, "x"), num(query, "y"), num(query, "z"));
				String json = onClientThread(() -> {
					Minecraft client = client();
					if (client.level == null || client.player == null) return "{\"ok\":false,\"detail\":\"no world\"}";
					BlockState state = client.level.getBlockState(pos);
					Terrain terrain = Terrain.of(client.level, client.player);
					boolean passable = terrain.passable(pos);
					double breakCost = terrain.breakCost(pos);
					boolean supported = terrain.supported(pos.below());
					boolean own = Terrain.isProtected(pos);
					float progress = state.getDestroyProgress(client.player, client.level, pos);
					return String.format(java.util.Locale.ROOT,
						"{\"ok\":true,\"id\":\"%s\",\"passable\":%b,\"supportedBelow\":%b,\"breakCost\":%.2f,\"own\":%b,\"destroyProgress\":%.6f,\"hand\":\"%s\"}",
						BuiltInRegistries.BLOCK.getKey(state.getBlock()), passable, supported, breakCost, own, progress,
						BuiltInRegistries.ITEM.getKey(client.player.getMainHandItem().getItem()));
				});
				respond(exchange, json);
			});
			server.createContext("/path", exchange -> {
				Map<String, String> query = query(exchange);
				BlockPos target = BlockPos.containing(num(query, "x"), num(query, "y"), num(query, "z"));
				String json = onClientThread(() -> {
					Minecraft client = client();
					if (client.level == null || client.player == null) return "{\"ok\":false,\"detail\":\"no world\"}";
					List<Pathfinder.Step> found = Pathfinder.find(client.level, client.player,
						client.player.blockPosition(), target, 256);
					if (found == null) return "{\"ok\":true,\"length\":0,\"end\":null}";
					BlockPos end = found.get(found.size() - 1).feet();
					return String.format(java.util.Locale.ROOT,
						"{\"ok\":true,\"length\":%d,\"end\":[%d,%d,%d],\"start\":[%d,%d,%d]}",
						found.size(), end.getX(), end.getY(), end.getZ(),
						client.player.blockPosition().getX(), client.player.blockPosition().getY(),
						client.player.blockPosition().getZ());
				});
				respond(exchange, json);
			});
			server.createContext("/close", exchange -> respond(exchange, onClientThread(() -> closeScreen())));

			server.createContext("/stop", exchange -> {
				Minecraft client = Minecraft.getInstance();
				client.execute(() -> {
					autoRescue = false;
					waterEscapeTicks = 0;
					waterEscapeTarget = null;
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
					stopJob("vom Spieler abgebrochen");
					lastDetail = "stopped";
				});
				respond(exchange, "{\"ok\":true}");
			});
			server.createContext("/mine", exchange -> {
				Map<String, String> query = query(exchange);
				Minecraft client = Minecraft.getInstance();
				BlockPos target = BlockPos.containing(num(query, "x"), num(query, "y"), num(query, "z"));
				// F-184: erst pruefen, ob ein passendes Werkzeug im Inventar liegt (Stein mit
				// der Hand bricht ohne Drops — das ist kein Fortschritt).
				String missingTool = onClientThread(() -> {
					if (client().level == null || client().player == null) return "";
					BlockState st = client().level.getBlockState(target);
					return !st.isAir() && !hasHarvestTool(client().player, st)
						? "brauche besseres Werkzeug (Spitzhacke) fuer diesen Block" : "";
				});
				if (!missingTool.isEmpty()) {
					respond(exchange, "{\"ok\":false,\"detail\":\"" + missingTool + "\"}");
					return;
				}
				lastDetail = "mine " + coords(target);
				trace("mine", coords(target));
				client.execute(() -> {
					resetMineAndPlace();
					strafeTicks = 0;
					strafeAttempts = 0;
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
					// F-039: nie in ein offenes Menue hinein tauschen.
					String closed = onClientThread(() -> closeMenuIfOpen());
					if (!closed.isEmpty()) sleepQuietly(200L);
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
				// F-106b: the hand check used to run only inside the tick loop, i.e. AFTER the bot had
				// walked to the target. With a non-block in hand it walked a 73-node path and took fall
				// damage for a click that could never place anything (13.12. 01:03: health 20 -> 10.67).
				String handProblem = onClientThread(() -> {
					LocalPlayer player = client().player;
					if (player == null) {
						return "kein Spieler";
					}
					if (!(player.getMainHandItem().getItem() instanceof BlockItem)) {
						return "in der Hand liegt kein Block ("
							+ player.getMainHandItem().getItem().getDescriptionId() + ")";
					}
					return "";
				});
				if (!handProblem.isEmpty()) {
					lastDetail = "failed to place at " + coords(target) + ": " + handProblem;
					respond(exchange, "{\"ok\":false,\"detail\":\"" + handProblem.replace("\"", "'") + "\"}");
					return;
				}
				lastDetail = "place at " + coords(target);
				placeOutcome = null;
				client.execute(() -> {
					resetMineAndPlace();
					placeTarget = target;
					mineTarget = null;
					pendingMine = null;
					pendingPlace = null;
					lastDetail = "place at " + coords(target);
				});
				// Answer with what the world shows CONFIRM_TICKS after the click, not with the client prediction:
				// ok:true on an air cell was the lie behind F-012/F-015/F-022.
				String outcome = null;
				long deadline = System.currentTimeMillis() + PLACE_WAIT_MS;
				while (outcome == null && System.currentTimeMillis() < deadline) {
					outcome = placeOutcome;
					if (outcome == null && placeCleanupActive) {
						// A wrong block is being removed and its drop collected (F-034): keep waiting,
						// the cleanup itself is bounded by CLEANUP_MAX_TICKS.
						deadline = System.currentTimeMillis() + PLACE_WAIT_MS;
					}
					if (outcome == null) {
						try {
							Thread.sleep(25L);
						} catch (InterruptedException interrupted) {
							Thread.currentThread().interrupt();
							break;
						}
					}
				}
				if (outcome == null) {
					outcome = "{\"ok\":false,\"detail\":\"kein Serverbeweis nach " + (PLACE_WAIT_MS / 1000)
						+ "s (Status: " + lastDetail.replace("\"", "'") + ")\"}";
				}
				respond(exchange, outcome);
			});
			server.createContext("/entities", exchange -> {
				final double radius = Math.max(2, Math.min(64, num(query(exchange), "radius")));
				respond(exchange, onClientThread(() -> entitiesNear(radius)));
			});

			server.createContext("/eat", exchange -> respond(exchange, onClientThread(ConnectorClient::eatHeld)));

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

	// ---------------------------------------------------------------------------
	// Job engine
	// ---------------------------------------------------------------------------

	/** Blocks of one type around the player, nearest first, skipping ones that cannot be hit. */
	private static java.util.List<BlockPos> collectJobTargets(Minecraft client, LocalPlayer player, String blockId, int radius) {
		BlockPos center = player.blockPosition();
		Terrain terrain = Terrain.of(client.level, player);
		java.util.List<BlockPos> found = new java.util.ArrayList<>();
		for (BlockPos pos : BlockPos.betweenClosed(center.offset(-radius, -10, -radius), center.offset(radius, 10, radius))) {
			BlockState state = client.level.getBlockState(pos);
			if (state.isAir() || !BuiltInRegistries.BLOCK.getKey(state.getBlock()).toString().equals(blockId)) continue;
			// Trees are built differently: the trunk has a log above it and leaves
			// around it, so the sand rules below would filter every tree out.
			boolean log = blockId.endsWith("_log") || blockId.endsWith("_wood");
			if (log) {
				// A trunk is chopped from its base — the block whose neighbour has a real
				// standing spot. Mid-trunk logs at foot level hang 8+ blocks up the stem and
				// are unreachable (F-105: 158 targets in a birch forest, all skipped).
				// Dschungel: ringsum Blaetter, kein Standplatz. Erreichbar ist ein Stamm,
				// wenn IRGENDEINE Seite frei ist und er auf Spielerhoehe liegt.
				int feetY = player.blockPosition().getY();
				boolean sideFree = terrain.passable(pos.north()) || terrain.passable(pos.south())
					|| terrain.passable(pos.east()) || terrain.passable(pos.west()) || terrain.passable(pos.above());
				boolean reachableHeight = pos.getY() >= feetY - 1 && pos.getY() <= feetY + 5;
				if (standSpot(terrain, pos) == null && standSpotNear(terrain, pos) == null
					&& !(sideFree && reachableHeight)) continue;
			} else {
				// A block buried on all sides cannot be reached without digging a tunnel;
				// a real player takes the exposed ones first (in a shaft: the walls).
				// F-112: but a completely buried block is fair game when a player could
				// stand right next to it — otherwise a 1x2 pocket in rock finds nothing.
				if (!isExposed(terrain, pos) && !hitFrom(terrain, pos)) continue;
				// Only falling blocks need air above, otherwise sand buries you.
				boolean falls = blockId.endsWith("_sand") || blockId.endsWith("gravel") || blockId.endsWith("_concrete_powder");
				if (falls && !terrain.passable(pos.above())) continue;
				if (pos.getY() < player.blockPosition().getY() - 4) continue;
			}
			found.add(pos.immutable());
		}
		found.sort(java.util.Comparator.comparingDouble(pos -> pos.distSqr(center)));
		// Jungle trunks are 10+ blocks tall: the canopy is unreachable without scaffolding,
		// the base is not. A player chops the lowest trunk block first and works upward.
		if (blockId.endsWith("_log") || blockId.endsWith("_wood")) {
			found.sort((a, b) -> {
				int byY = Integer.compare(a.getY(), b.getY());
				return byY != 0 ? byY : Double.compare(a.distSqr(center), b.distSqr(center));
			});
		}
		return found;
	}

	/** True when the block below is the same block: mid-trunk logs are not a chop start. */
	private static boolean trunkBase(Minecraft client, BlockPos pos) {
		return client.level.getBlockState(pos).getBlock()
			== client.level.getBlockState(pos.below()).getBlock();
	}

	private static boolean isExposed(Terrain terrain, BlockPos pos) {
		return terrain.passable(pos.above()) || terrain.passable(pos.north()) || terrain.passable(pos.south())
			|| terrain.passable(pos.east()) || terrain.passable(pos.west());
	}

	/** F-112: a buried block a player could still hit — free stand cell with ground within arm reach. */
	private static boolean hitFrom(Terrain terrain, BlockPos block) {
		for (int dx = -2; dx <= 2; dx++) {
			for (int dy = -1; dy <= 1; dy++) {
				for (int dz = -2; dz <= 2; dz++) {
					BlockPos spot = block.offset(dx, dy, dz);
					if (!terrain.passable(spot) || !terrain.passable(spot.above()) || terrain.passable(spot.below())) continue;
					if (spot.distSqr(block) <= 12.25) return true;
				}
			}
		}
		return false;
	}

	/** Where a player would stand to hit {@code block}: an adjacent free spot with ground below. */
	private static BlockPos standSpot(Terrain terrain, BlockPos block) {
		BlockPos[] candidates = {block.north(), block.south(), block.east(), block.west()};
		for (BlockPos spot : candidates) {
			if (terrain.passable(spot) && terrain.passable(spot.above()) && !terrain.passable(spot.below())) {
				return spot;
			}
		}
		return null;
	}

	/** Standplatz bis 2 Bloecke entfernt — Dschungelstaemme sind am Fuss zugewuchert. */
	/** F-184: freie Nachbarzelle auf gleicher Hoehe, in die der Spieler ausweichen kann. */
	private static BlockPos sidestepSpot(Terrain terrain, LocalPlayer player, BlockPos block) {
		BlockPos origin = player.blockPosition();
		BlockPos best = null;
		double bestDist = Double.MAX_VALUE;
		for (Direction direction : Direction.Plane.HORIZONTAL) {
			BlockPos step = origin.relative(direction);
			if (step.equals(block) || step.getY() != origin.getY()) continue;
			if (!terrain.passable(step) || !terrain.passable(step.above()) || !terrain.supported(step.below())) continue;
			double dist = step.distSqr(block);
			if (dist < bestDist) {
				bestDist = dist;
				best = step;
			}
		}
		return best;
	}

	private static BlockPos standSpotNear(Terrain terrain, BlockPos block) {
		for (int dx = -2; dx <= 2; dx++) {
			for (int dz = -2; dz <= 2; dz++) {
				for (int dy = -1; dy <= 1; dy++) {
					BlockPos spot = block.offset(dx, dy, dz);
					if (terrain.passable(spot) && terrain.passable(spot.above()) && !terrain.passable(spot.below())) {
						return spot;
					}
				}
			}
		}
		return null;
	}

	private static int countItem(LocalPlayer player, String itemId) {
		int total = 0;
		for (ItemStack stack : player.getInventory()) {
			if (!stack.isEmpty() && BuiltInRegistries.ITEM.getKey(stack.getItem()).toString().equals(itemId)) total += stack.getCount();
		}
		return total;
	}

	/**
	 * Hold the fastest suitable tool for this block, from the hotbar OR the backpack
	 * (a player does not punch stone, and a pickaxe in slot 12 still counts). Prefers
	 * a tool that harvests drops (pickaxe for stone/ore) over raw speed. F-184.
	 */
	private static void equipBestTool(Minecraft client, LocalPlayer player, BlockState state) {
		if (state == null || state.isAir()) return;
		var inv = player.getInventory();
		int bestSlot = -1;
		double bestScore = scoreTool(inv.getSelectedItem(), state);
		for (int slot = 0; slot < 36; slot++) {
			ItemStack stack = inv.getItem(slot);
			if (stack.isEmpty()) continue;
			double score = scoreTool(stack, state);
			if (score > bestScore + 0.01) {
				bestScore = score;
				bestSlot = slot;
			}
		}
		if (bestSlot < 0 || bestSlot == inv.getSelectedSlot()) return;
		if (bestSlot < HOTBAR_SIZE) {
			inv.setSelectedSlot(bestSlot);
			return;
		}
		// Werkzeug liegt im Rucksack: per Container-SWAP in die aktive Hotbar-Zelle holen.
		if (client.player != null && client.gameMode != null) {
			lastDetail = "tool swap " + bestSlot + " -> hotbar";
			moveToHotbar(itemId(inv.getItem(bestSlot)), -1);
		}
	}

	/** Hoeher = besser fuer diesen Block: richtiges Werkzeug (liefert Drops) schlaegt rohe Geschwindigkeit. */
	private static double scoreTool(ItemStack stack, BlockState state) {
		if (stack.isEmpty()) return stack.getDestroySpeed(state); // Hand: 1.0
		return (stack.isCorrectToolForDrops(state) ? 1000.0 : 0.0) + stack.getDestroySpeed(state);
	}

	/** Hat der Spieler irgendwo ein Werkzeug, das von diesem Block Drops bekommt? F-184. */
	private static boolean hasHarvestTool(LocalPlayer player, BlockState state) {
		if (!state.requiresCorrectToolForDrops()) return true;
		var inv = player.getInventory();
		for (int slot = 0; slot < 36; slot++) {
			ItemStack stack = inv.getItem(slot);
			if (!stack.isEmpty() && stack.isCorrectToolForDrops(state)) return true;
		}
		return false;
	}

	private static String startJob(String blockId, int count, int radius) {
		Minecraft client = Minecraft.getInstance();
		LocalPlayer player = client.player;
		if (player == null || client.level == null) return "{\"ok\":false,\"detail\":\"no player\"}";
		// F-184: Stein/Erz ohne passende Spitzhacke gibt keine Drops — gar nicht erst anfangen.
		BlockState wantState = null;
		for (var block : BuiltInRegistries.BLOCK) {
			if (BuiltInRegistries.BLOCK.getKey(block).toString().equals(blockId)) {
				wantState = block.defaultBlockState();
				break;
			}
		}
		if (wantState != null && !hasHarvestTool(player, wantState)) {
			jobState = "failed";
			jobDetail = "brauche besseres Werkzeug (Spitzhacke) fuer " + blockId;
			return "{\"ok\":false,\"detail\":\"" + jobDetail + "\"}";
		}
		jobTargets.clear();
		jobTargets.addAll(collectJobTargets(client, player, blockId, radius));
		if (jobTargets.isEmpty()) {
			jobState = "failed";
			jobDetail = "kein " + blockId + " in " + radius + " Bloecken";
			return "{\"ok\":false,\"detail\":\"" + jobDetail + "\"}";
		}
		jobActive = true;
		jobBlock = blockId;
		jobWanted = count;
		jobBaseline = countOf(player, jobDrop(blockId));
		jobMined = 0;
		jobSkipped = 0;
		jobTarget = null;
		jobTicks = 0;
		jobPathFails = 0;
		jobLastError = "";
		jobPickupTicks = 0;
		jobEnding = false;
		jobMinedSpots.clear();
		jobState = "walk";
		jobDetail = jobTargets.size() + " Ziele gefunden";
		jobStartedAt = System.currentTimeMillis();
		mineTarget = null;
		pendingMine = null;
		lastDetail = "job " + blockId + " x" + count;
		return "{\"ok\":true,\"targets\":" + jobTargets.size() + "}";
	}

	private static int countOf(LocalPlayer player, String itemId) {
		return countItem(player, itemId);
	}

	/**
	 * The item a job block really yields: stone drops {@code cobblestone}, deepslate drops
	 * {@code cobbled_deepslate}, grass_block drops {@code dirt}. The progress counter used to
	 * count the *block* item itself, so a stone job mined block after block and still reported
	 * {@code mined:0, have:0} — live proof 13.12. 06:55 (3 cells air, counter 0, F-122).
	 */
	private static String jobDrop(String blockId) {
		return switch (blockId) {
			case "minecraft:stone" -> "minecraft:cobblestone";
			case "minecraft:deepslate" -> "minecraft:cobbled_deepslate";
			case "minecraft:grass_block" -> "minecraft:dirt";
			default -> blockId;
		};
	}

	private static String stopJob(String reason) {
		if (!jobActive) return "{\"ok\":true,\"detail\":\"kein Job\"}";
		finishJob(false, reason);
		return "{\"ok\":true,\"detail\":\"" + reason + "\"}";
	}

	private static void finishJob(boolean ok, String detail) {
		jobActive = false;
		jobState = ok ? "done" : "failed";
		jobDetail = detail;
		jobTarget = null;
		jobTargets.clear();
		releaseKeys(Minecraft.getInstance());
		lastDetail = (ok ? "job done: " : "job failed: ") + detail;
	}

	private static String jobStatus() {
		Minecraft client = Minecraft.getInstance();
		int have = client.player == null ? 0 : countItem(client.player, jobDrop(jobBlock));
		return "{\"active\":" + jobActive + ",\"block\":\"" + jobBlock + "\",\"state\":\"" + jobState + "\","
			+ "\"wanted\":" + jobWanted + ",\"mined\":" + jobMined + ",\"have\":" + have
			+ ",\"baseline\":" + jobBaseline + ",\"skipped\":" + jobSkipped
			+ ",\"remaining\":" + (jobTargets.size() + (jobTarget != null ? 1 : 0))
			+ ",\"target\":" + (jobTarget == null ? "null" : "[" + jobTarget.getX() + "," + jobTarget.getY() + "," + jobTarget.getZ() + "]")
			+ ",\"lastError\":\"" + jobLastError.replace("\"", "'") + "\""
			+ ",\"detail\":\"" + jobDetail.replace("\"", "'") + "\"}";
	}

	/**
	 * Next job target: prefer one already in reach (a player keeps mining the cluster
	 * around them), else the nearest one a standing spot really exists for (F-105:
	 * the old code picked a log inside the canopy, standSpot() returned null and the
	 * goal itself was an unpathable block, so the job hung in "walk").
	 */
	private static BlockPos pickNextTarget(Minecraft client, LocalPlayer player) {
		Terrain terrain = Terrain.of(client.level, player);
		while (!jobTargets.isEmpty()) {
			int pick = -1;
			double bestReach = 2.7 * 2.7;
			double bestAny = Double.MAX_VALUE;
			int nearest = -1;
			for (int i = 0; i < jobTargets.size(); i++) {
				BlockPos candidate = jobTargets.get(i);
				if (client.level.getBlockState(candidate).isAir()) continue;
				double d = player.getEyePosition().distanceToSqr(Vec3.atCenterOf(candidate));
				if (d < bestReach) {
					bestReach = d;
					pick = i;
				}
				if (d < bestAny) {
					bestAny = d;
					nearest = i;
				}
			}
			if (pick < 0) pick = nearest;
			if (pick < 0) return null;
			BlockPos candidate = jobTargets.remove(pick);
			if (Math.sqrt(player.getEyePosition().distanceToSqr(Vec3.atCenterOf(candidate))) <= 3.4) {
				return candidate;
			}
			if (standSpot(terrain, candidate) != null || standSpotNear(terrain, candidate) != null) {
				return candidate;
			}
			jobSkipped++;
			jobLastError = "kein Standplatz an " + coords(candidate);
			jobDetail = jobLastError;
		}
		return null;
	}

	/**
	 * One job step per tick: pick the next target, walk until it is in reach, equip the
	 * tool, keep breaking. Progress is read from the inventory (the server's truth).
	 */
	private static void tickJob(Minecraft client, LocalPlayer player) {
		if (!jobActive) return;
		if (player.isDeadOrDying() || player.getHealth() < 6.0f) {
			finishJob(false, "abgebrochen: Leben zu niedrig");
			return;
		}
		if (System.currentTimeMillis() - jobStartedAt > 900_000L) {
			finishJob(false, "Zeitlimit erreicht");
			return;
		}

		int have = countItem(player, jobDrop(jobBlock));
		jobMined = Math.max(jobMined, have - jobBaseline);
		if (have - jobBaseline >= jobWanted) {
			finishJob(true, (have - jobBaseline) + "/" + jobWanted + " " + jobBlock);
			return;
		}

		// Walking to a drop: stop as soon as it is close enough to be collected.
		if (jobPickupTicks > 0) {
			if (--jobPickupTicks == 0 || player.position().distanceToSqr(Vec3.atCenterOf(goal != null ? goal : player.blockPosition())) < 2.5) {
				jobPickupTicks = 0;
				goal = null;
				path = null;
			}
			return;
		}

		if (jobTarget == null) {
			jobTicks = 0;
			jobPathFails = 0;
			jobTarget = pickNextTarget(client, player);
			if (jobSkipped > 15 && jobMined == 0) {
				finishJob(false, "Gelaende ungeeignet: 15 Ziele ohne Abbau");
				return;
			}
			if (jobTarget == null) {
				jobEnding = true;
				if (!jobMinedSpots.isEmpty()) {
					BlockPos spot = jobMinedSpots.remove(0);
					goal = spot;
					path = null;
					jobPickupTicks = 25;
					jobDetail = "sammle Drops";
					return;
				}
				finishJob(have - jobBaseline >= jobWanted, (have - jobBaseline) + "/" + jobWanted + " " + jobBlock);
				return;
			}
			jobState = "walk";
			Terrain startTerrain = Terrain.of(client.level, player);
			BlockPos spot = standSpot(startTerrain, jobTarget);
			goal = spot != null ? spot : jobTarget;
			path = null;
			lastDetail = "job: gehe zu " + coords(jobTarget);
		}

		BlockState state = client.level.getBlockState(jobTarget);
		if (state.isAir()) {
			// Server confirmed the break: step into the hole, which also picks the
			// drops up. This is what a player does, and it keeps the pit going.
			goal = jobTarget;
			path = null;
			jobTarget = null;
			jobPickupTicks = 25;
			return;
		}

		double distance = Math.sqrt(player.getEyePosition().distanceToSqr(Vec3.atCenterOf(jobTarget)));
		if (distance > 3.4) {
			// Still walking; the path follower handles the movement.
			if (goal == null && path == null) {
				// Der Follower hat den Pfad verworfen ("no path") oder noch keinen
				// gesetzt: nach drei Fehlversuchen ist das Ziel unerreichbar (F-105).
				if (++jobPathFails >= 3) {
					jobSkipped++;
					jobLastError = "kein Pfad zu " + coords(jobTarget);
					jobDetail = jobLastError;
					jobTarget = null;
					jobTicks = 0;
					return;
				}
				Terrain terrain = Terrain.of(client.level, player);
				BlockPos spot = standSpot(terrain, jobTarget);
				goal = spot != null ? spot : jobTarget;
			}
			if (++jobTicks > 20 * 20) {
				jobSkipped++;
				jobLastError = "Ziel nicht erreichbar (" + coords(jobTarget) + ")";
				jobDetail = jobLastError;
				jobTarget = null;
				goal = null;
				path = null;
			}
			return;
		}

		// In reach: stop moving, aim, break.
		releaseKeys(client);
		goal = null;
		path = null;
		jobState = "mine";
		equipBestTool(client, player, state);
		lookAt(player, Vec3.atCenterOf(jobTarget));
		client.gameMode.continueDestroyBlock(jobTarget, Direction.UP);
		jobDetail = "baue ab " + coords(jobTarget);
		lastDetail = "job: " + jobDetail;
		if (++jobTicks > 20 * 12) {
			jobSkipped++;
			client.gameMode.stopDestroyBlock();
			jobDetail = "Block liess sich nicht brechen (" + coords(jobTarget) + ")";
			jobTarget = null;
			jobTicks = 0;
		}
	}

	// ---------------------------------------------------------------------------
	// Crafting: a player opens the inventory (2x2) or a table (3x3), puts the
	// ingredients in and takes the result. Clicks are queued and executed one per
	// tick so the server always sees a valid container state.
	// ---------------------------------------------------------------------------

	/** Grid slot layout for the open menu; -1 when the recipe needs a table. */
	private static int[] gridSlots(Minecraft client) {
		return client.player.containerMenu instanceof CraftingMenu ? new int[]{0, 1, 2, 3, 4, 5, 6, 7, 8} : new int[]{0, 1, 3, 4};
	}

	private static int gridSlotToMenu(Minecraft client, int grid) {
		int[] slots = gridSlots(client);
		for (int i = 0; i < slots.length; i++) if (slots[i] == grid) return i + 1; // menu slots 1..n
		return -1;
	}

	/** Menu slot index of an inventory item matching the predicate, or -1. */
	private static int findMenuSlot(Minecraft client, java.util.function.Predicate<ItemStack> match) {
		AbstractContainerMenu menu = client.player.containerMenu;
		for (int i = 0; i < menu.slots.size(); i++) {
			Slot slot = menu.slots.get(i);
			if (slot.container != client.player.getInventory()) continue;
			ItemStack stack = slot.getItem();
			if (!stack.isEmpty() && match.test(stack)) return i;
		}
		return -1;
	}

	private static String itemId(ItemStack stack) {
		return BuiltInRegistries.ITEM.getKey(stack.getItem()).toString();
	}

	private static boolean matchesIngredient(String kind, ItemStack stack) {
		String id = itemId(stack);
		return switch (kind) {
			case "log" -> id.endsWith("_log");
			case "planks" -> id.endsWith("_planks");
			case "stick" -> id.equals("minecraft:stick");
			case "wheat" -> id.equals("minecraft:wheat");
			case "coal" -> id.equals("minecraft:coal") || id.equals("minecraft:charcoal");
			case "cobblestone" -> id.equals("minecraft:cobblestone");
			// Volle IDs (z. B. minecraft:jungle_log fuer F-007) unveraendert vergleichen.
			default -> id.equals(kind.contains(":") ? kind : "minecraft:" + kind);
		};
	}

	/** Recipe table: result -> {grid slot, ingredient kind} pairs. */
	private static java.util.List<Object[]> recipe(String item) {
		java.util.List<Object[]> plan = new java.util.ArrayList<>();
		switch (item) {
			case "minecraft:planks" -> {
				// Generischer Alias: irgendein Stamm -> irgendwelche Planks.
				plan.add(new Object[]{0, "log"});
			}
			case "minecraft:stick" -> {
				plan.add(new Object[]{0, "planks"});
				plan.add(new Object[]{3, "planks"});
			}
			case "minecraft:crafting_table" -> {
				for (int slot : new int[]{0, 1, 3, 4}) plan.add(new Object[]{slot, "planks"});
			}
			case "minecraft:wooden_pickaxe" -> {
				for (int slot : new int[]{0, 1, 2}) plan.add(new Object[]{slot, "planks"});
				for (int slot : new int[]{4, 7}) plan.add(new Object[]{slot, "stick"});
			}
			case "minecraft:bread" -> {
				for (int slot : new int[]{0, 1, 2}) plan.add(new Object[]{slot, "wheat"});
			}
			case "minecraft:stone_pickaxe" -> {
				for (int slot : new int[]{0, 1, 2}) plan.add(new Object[]{slot, "cobblestone"});
				for (int slot : new int[]{4, 7}) plan.add(new Object[]{slot, "stick"});
			}
			// Fackel: Kohle oben (Slot 0), Stick darunter (Slot 3) -> 4 Fackeln.
			case "minecraft:torch" -> {
				plan.add(new Object[]{0, "coal"});
				plan.add(new Object[]{3, "stick"});
			}
			case "minecraft:stone_sword" -> {
				plan.add(new Object[]{0, "cobblestone"});
				plan.add(new Object[]{3, "cobblestone"});
				plan.add(new Object[]{6, "stick"});
			}
			case "minecraft:wooden_sword" -> {
				plan.add(new Object[]{0, "planks"});
				plan.add(new Object[]{3, "planks"});
				plan.add(new Object[]{6, "stick"});
			}
			// Hacke: 2 Planks oben (Slots 0,1), 2 Sticks (Slots 4,7) -> 1 Hacke. Jede Holzart.
			case "minecraft:wooden_hoe" -> {
				plan.add(new Object[]{0, "planks"});
				plan.add(new Object[]{1, "planks"});
				plan.add(new Object[]{4, "stick"});
				plan.add(new Object[]{7, "stick"});
			}
			// Tuer: 2x3 Planks (Slots 0,1 / 3,4 / 6,7) -> 3 Tueren. Jede Holzart.
			case "minecraft:oak_door", "minecraft:jungle_door", "minecraft:spruce_door",
					"minecraft:birch_door", "minecraft:acacia_door", "minecraft:dark_oak_door" -> {
				for (int slot : new int[]{0, 1, 3, 4, 6, 7}) plan.add(new Object[]{slot, "planks"});
			}
			// Ofen: 8 Cobblestone im 3x3-Ring (ohne Mitte) -> 1 Ofen.
			case "minecraft:furnace" -> {
				for (int slot : new int[]{0, 1, 2, 3, 5, 6, 7, 8}) plan.add(new Object[]{slot, "cobblestone"});
			}
			// Truhe: 8 Planks im 3x3-Ring (ohne Mitte) -> 1 Truhe. Jede Holzart.
			case "minecraft:chest" -> {
				for (int slot : new int[]{0, 1, 2, 3, 5, 6, 7, 8}) plan.add(new Object[]{slot, "planks"});
			}
			// Fensterscheibe: 6 Glas in 2 Reihen (Slots 0,1,3,4,6,7) -> 16 glass_pane.
			case "minecraft:glass_pane" -> {
				for (int slot : new int[]{0, 1, 3, 4, 6, 7}) plan.add(new Object[]{slot, "glass"});
			}
			// Eimer: 3 Eisenbarren im U (Slots 0, 2, 4) -> 1 Eimer.
			case "minecraft:bucket" -> {
				for (int slot : new int[]{0, 2, 4}) plan.add(new Object[]{slot, "iron_ingot"});
			}
			// Feuerzeug: Eisenbarren oben links (Slot 0) + Flint unten rechts (Slot 3) -> 1 Feuerzeug.
			// Vanilla-Rezept ist shaped: pattern ["I ", " F"] — Flint in Slot 1 ergibt kein Ergebnis.
			case "minecraft:flint_and_steel" -> {
				plan.add(new Object[]{0, "iron_ingot"});
				plan.add(new Object[]{3, "flint"});
			}
			case "minecraft:iron_pickaxe" -> {
				for (int slot : new int[]{0, 1, 2}) plan.add(new Object[]{slot, "iron_ingot"});
				for (int slot : new int[]{4, 7}) plan.add(new Object[]{slot, "stick"});
			}
			default -> {
				// F-007: Planks nur aus demselben Holz. Vorher ergab
				// item=minecraft:jungle_planks mit mangrove_log stumm mangrove_planks —
				// Vanilla kennt nur <wood>_log -> <wood>_planks, nie kreuzweise.
				if (item.endsWith("_planks")) {
					String wood = item.substring(item.indexOf(':') + 1, item.length() - "_planks".length());
					plan.add(new Object[]{0, "minecraft:" + wood + "_log"});
				}
			}
		}
		return plan;
	}

	/**
	 * Sample the biome grid around the player and report the nearest match.
	 * A player who needs wood does not wander: they head for the forest.
	 */
	private static String locateBiome(String needle, int limit) {
		Minecraft client = Minecraft.getInstance();
		LocalPlayer player = client.player;
		if (player == null || client.level == null) return "{\"ok\":false,\"detail\":\"no player\"}";
		BlockPos center = player.blockPosition();
		BlockPos best = null;
		double bestDist = Double.MAX_VALUE;
		for (int radius = 64; radius <= limit; radius += 64) {
			for (int i = 0; i < 16; i++) {
				double angle = (Math.PI * 2 * i) / 16.0;
				int x = center.getX() + (int) Math.round(Math.cos(angle) * radius);
				int z = center.getZ() + (int) Math.round(Math.sin(angle) * radius);
				var holder = client.level.getUncachedBiome(x, center.getY(), z);
				String key = holder.unwrapKey().map(k -> k.identifier().toString()).orElse("");
				if (!key.contains(needle)) continue;
				double dist = (x - center.getX()) * (double) (x - center.getX())
					+ (z - center.getZ()) * (double) (z - center.getZ());
				if (dist < bestDist) {
					bestDist = dist;
					best = new BlockPos(x, center.getY(), z);
				}
			}
			if (best != null) break;
		}
		if (best == null) return "{\"ok\":false,\"detail\":\"kein Biom gefunden\"}";
		return "{\"ok\":true,\"x\":" + best.getX() + ",\"y\":" + best.getY() + ",\"z\":" + best.getZ()
			+ ",\"distance\":" + (int) Math.sqrt(bestDist) + "}";
	}

	/**
	 * Inventar-Index (0..35, wie NBT `Inventory`) -> Slot im InventoryMenu.
	 * Vanilla: 9..35 = Rucksack, 36..44 = Hotbar, 45 = Offhand, 0..8 = Crafting/Ruestung.
	 * Der alte Code reichte den Inventar-Index unveraendert als Menue-Slot durch — damit
	 * landete ein Klick auf Menu-Slot 0 (Crafting-Ergebnis) und der Server verwarf ihn,
	 * waehrend der Client die Vorhersage behielt (Desync 05:10: Hotbar 0 = Tuer im Server,
	 * Planks im Client).
	 */
	private static int menuSlot(int invSlot) {
		return invSlot < HOTBAR_SIZE ? 36 + invSlot : invSlot;
	}

	private static String swapSlots(int from, int to) {
		Minecraft client = Minecraft.getInstance();
		LocalPlayer player = client.player;
		if (player == null) return "{\"ok\":false,\"detail\":\"no player\"}";
		int size = player.getInventory().getContainerSize();
		if (from < 0 || to < 0 || from >= size || to >= size || from == to) {
			return "{\"ok\":false,\"detail\":\"bad slot (0.." + (size - 1) + ")\"}";
		}
		// Ein Spieler zieht die Stacks im Inventar; der Server sieht nur Container-Klicks.
		// Client-seitiges Inventory.setItem() wird serverseitig zurueckgesetzt (getestet 04:20).
		if (to < HOTBAR_SIZE) {
			client.gameMode.handleContainerInput(player.inventoryMenu.containerId, menuSlot(from), to, ContainerInput.SWAP, player);
		} else {
			// Rucksack <-> Rucksack: Cursor-Kette (aufnehmen, ablegen, Rest zurueck).
			client.gameMode.handleContainerInput(player.inventoryMenu.containerId, menuSlot(from), 0, ContainerInput.PICKUP, player);
			client.gameMode.handleContainerInput(player.inventoryMenu.containerId, menuSlot(to), 0, ContainerInput.PICKUP, player);
			client.gameMode.handleContainerInput(player.inventoryMenu.containerId, menuSlot(from), 0, ContainerInput.PICKUP, player);
		}
		lastDetail = "swap " + from + "<->" + to;
		return "{\"ok\":true,\"from\":" + from + ",\"to\":" + to + "}";
	}

	/** Item aus dem Rucksack in die Hotbar holen (Slot wie ein Spieler per Ziehen, nur ohne GUI). */
	private static String moveToHotbar(String itemId, int wantedSlot) {
		Minecraft client = Minecraft.getInstance();
		LocalPlayer player = client.player;
		if (player == null) return "{\"ok\":false,\"detail\":\"no player\"}";
		var inv = player.getInventory();
		int found = -1;
		for (int slot = 0; slot < 36; slot++) {
			ItemStack stack = inv.getItem(slot);
			if (!stack.isEmpty() && itemId(stack).equals(itemId)) {
				found = slot;
				break;
			}
		}
		if (found < 0) return "{\"ok\":false,\"detail\":\"item nicht im Inventar\"}";
		int target = wantedSlot >= 0 && wantedSlot < 9 ? wantedSlot : inv.getSelectedSlot();
		if (found < 9) {
			inv.setSelectedSlot(found);
			return "{\"ok\":true,\"slot\":" + found + ",\"moved\":false}";
		}
		// HOTBAR_SWAP: Slot found mit Hotbar-Slot target tauschen — ein echter Container-Klick.
		client.gameMode.handleContainerInput(player.inventoryMenu.containerId, menuSlot(found), target, ContainerInput.SWAP, player);
		inv.setSelectedSlot(target);
		lastDetail = "hotbar swap " + found + "->" + target;
		return "{\"ok\":true,\"slot\":" + target + ",\"moved\":true,\"from\":" + found + "}";
	}

	private static String holdItem(String itemId) {
		Minecraft client = Minecraft.getInstance();
		if (client.player == null) return "{\"ok\":false,\"detail\":\"no player\"}";
		for (int slot = 0; slot < 9; slot++) {
			ItemStack stack = client.player.getInventory().getItem(slot);
			if (!stack.isEmpty() && itemId(stack).equals(itemId)) {
				client.player.getInventory().setSelectedSlot(slot);
				return "{\"ok\":true,\"slot\":" + slot + "}";
			}
		}
		return "{\"ok\":false,\"detail\":\"item nicht im Hotbar\"}";
	}

	/** Alle Entities in der Naehe: Spieler, Mobs, Item-Drops (Basis fuer flee/follow/collect). */
	private static String entitiesNear(double radius) {
		Minecraft client = Minecraft.getInstance();
		LocalPlayer player = client.player;
		if (player == null || client.level == null) return "{\"ok\":false,\"detail\":\"no world\"}";
		StringBuilder sb = new StringBuilder("{\"ok\":true,\"entities\":[");
		int n = 0;
		for (net.minecraft.world.entity.Entity entity : client.level.entitiesForRendering()) {
			if (entity == player) continue;
			double dist = entity.distanceTo(player);
			if (dist > radius) continue;
			if (n++ > 0) sb.append(',');
			sb.append("{\"type\":\"").append(net.minecraft.world.entity.EntityType.getKey(entity.getType())).append("\"")
			  .append(",\"pos\":[").append(Math.round(entity.getX())).append(',').append(Math.round(entity.getY()))
			  .append(',').append(Math.round(entity.getZ())).append("]")
			  .append(",\"dist\":").append(String.format(java.util.Locale.ROOT, "%.1f", dist));
			if (entity instanceof net.minecraft.world.entity.LivingEntity living) sb.append(",\"hp\":").append(Math.round(living.getHealth()));
			if (entity instanceof net.minecraft.world.entity.item.ItemEntity drop) sb.append(",\"item\":\"").append(net.minecraft.core.registries.BuiltInRegistries.ITEM.getKey(drop.getItem().getItem())).append("\"");
			sb.append('}');
		}
		return sb.append("]}").toString();
	}

	/** Gegessen wird mit rechtsklick auf das gehaltene Item (Vanilla-Verhalten). */
	private static String eatHeld() {
		Minecraft client = Minecraft.getInstance();
		LocalPlayer player = client.player;
		if (player == null) return "{\"ok\":false,\"detail\":\"no player\"}";
		ItemStack held = player.getMainHandItem();
		if (held.get(net.minecraft.core.component.DataComponents.FOOD) == null) return "{\"ok\":false,\"detail\":\"kein Essen in der Hand\"}";
		int before = player.getFoodData().getFoodLevel();
		client.gameMode.useItem(player, InteractionHand.MAIN_HAND);
		return "{\"ok\":true,\"food\":" + player.getFoodData().getFoodLevel() + ",\"before\":" + before + "}";
	}

	private static String useBlock(BlockPos pos) {
		Minecraft client = Minecraft.getInstance();
		LocalPlayer player = client.player;
		if (player == null || client.level == null) return "{\"ok\":false,\"detail\":\"no player\"}";
		if (player.getEyePosition().distanceToSqr(Vec3.atCenterOf(pos)) > 20) {
			return "{\"ok\":false,\"detail\":\"zu weit weg\"}";
		}
		lookAt(player, Vec3.atCenterOf(pos));
		BlockHitResult hit = new BlockHitResult(Vec3.atCenterOf(pos), Direction.UP, pos, false);
		client.gameMode.useItemOn(player, InteractionHand.MAIN_HAND, hit);
		return "{\"ok\":true,\"menu\":\"" + client.player.containerMenu.getClass().getSimpleName() + "\"}";
	}

	/**
	 * Bucket fills/empties only through {@link net.minecraft.world.item.BucketItem#use},
	 * which raycasts from the player's eyes itself. {@code /use} sends a constructed
	 * {@code BlockHitResult} through {@code useItemOn}; the server then never runs the
	 * bucket logic. So: aim, then send a real right-click (useItem) and let vanilla
	 * pick the fluid.
	 *
	 * <p>F-045: pouring works with {@code water_bucket} <em>and</em> {@code lava_bucket} —
	 * the fluid is derived from the held item, there is no hard-coded water check.</p>
	 * <p>F-046: vanilla puts the fluid into {@code hit.relative(hit.direction)}. Aiming at
	 * the centre of {@code pos} therefore pours into a neighbour cell (+1 y/−1 x measured).
	 * We now look at the face of a solid neighbour so the ray resolves {@code pos} itself,
	 * and the answer is built from the world after {@link #BUCKET_WAIT_MS} — never from
	 * the client prediction ({@code Success[swingSource=PREDICTED]} is not a proof).</p>
	 */
	private static String bucketUse(BlockPos pos, boolean empty) {
		String prep = onClientThread(() -> bucketClick(pos, empty));
		if (prep != null) return prep; // Vorbereitung gescheitert, nichts geklickt
		sleepQuietly(BUCKET_WAIT_MS);
		return onClientThread(() -> bucketVerdict(pos, empty));
	}

	/** Hand check, aim and click. Returns {@code null} when the click went out. */
	private static String bucketClick(BlockPos pos, boolean empty) {
		Minecraft client = Minecraft.getInstance();
		LocalPlayer player = client.player;
		if (player == null || client.level == null) return "{\"ok\":false,\"detail\":\"no player\"}";
		if (client.gui.screen() != null) return "{\"ok\":false,\"detail\":\"screen offen\"}";
		String held = itemId(player.getMainHandItem());
		bucketHand = held;
		bucketExpect = "";
		if (empty) {
			// F-045: Fluid aus dem Item ableiten, nicht hart auf Wasser verdrahten.
			if (held.equals("minecraft:water_bucket")) bucketExpect = "minecraft:water";
			else if (held.equals("minecraft:lava_bucket")) bucketExpect = "minecraft:lava";
			else {
				return "{\"ok\":false,\"detail\":\"hand ist " + held + ", nicht water_bucket oder lava_bucket\"}";
			}
		} else if (!held.equals("minecraft:bucket")) {
			return "{\"ok\":false,\"detail\":\"hand ist " + held + ", nicht minecraft:bucket\"}";
		}
		Vec3 center = Vec3.atCenterOf(pos);
		double distance = Math.sqrt(player.getEyePosition().distanceToSqr(center));
		if (distance * distance > 20.0) {
			return String.format(java.util.Locale.ROOT,
				"{\"ok\":false,\"detail\":\"zu weit weg: %.2f Bloecke (Reichweite 4.47)\"}", distance);
		}
		bucketBefore = fluidId(client.level.getFluidState(pos));
		if (!empty) bucketExpect = bucketBefore;
		Vec3 aim = empty ? pourFace(client, player, pos) : center;
		if (aim == null) {
			return "{\"ok\":false,\"detail\":\"keine Flaeche fuer den Guss an " + coords(pos) + "\"}";
		}
		lookAt(player, aim);
		var result = client.gameMode.useItem(player, InteractionHand.MAIN_HAND);
		bucketClickResult = result.toString();
		lastDetail = (empty ? "pour at " : "fill at ") + coords(pos);
		return null;
	}

	/** Read the real world state and answer with the cell that actually changed. */
	private static String bucketVerdict(BlockPos pos, boolean empty) {
		Minecraft client = Minecraft.getInstance();
		LocalPlayer player = client.player;
		if (player == null || client.level == null) return "{\"ok\":false,\"detail\":\"no player\"}";
		String handAfter = itemId(player.getMainHandItem());
		var fluid = client.level.getFluidState(pos);
		String at = fluidId(fluid);
		if (empty) {
			if (fluid.isSource() && at.equals(bucketExpect)) {
				return "{\"ok\":true,\"fluid\":\"" + at + "\",\"cell\":\"" + coords(pos)
					+ "\",\"handAfter\":\"" + handAfter + "\"}";
			}
			BlockPos[] around = {pos.east(), pos.west(), pos.north(), pos.south(), pos.above(), pos.below(),
				pos.east().above(), pos.west().above(), pos.north().above(), pos.south().above()};
			for (BlockPos candidate : around) {
				var near = client.level.getFluidState(candidate);
				if (near.isSource() && fluidId(near).equals(bucketExpect)) {
					// F-046: nicht "ok" melden, sondern die echte Zelle nennen.
					return "{\"ok\":false,\"detail\":\"Guss landete in " + coords(candidate) + " statt "
						+ coords(pos) + "\",\"cell\":\"" + coords(candidate)
						+ "\",\"handAfter\":\"" + handAfter + "\"}";
				}
			}
			String block = client.level.getBlockState(pos).getBlock().builtInRegistryHolder().key().identifier().toString();
			return "{\"ok\":false,\"detail\":\"kein " + bucketExpect + " an " + coords(pos) + " (dort: "
				+ block + ")\",\"handAfter\":\"" + handAfter + "\"}";
		}
		String wantBucket = bucketBefore.equals("minecraft:lava") ? "minecraft:lava_bucket" : "minecraft:water_bucket";
		if (at.equals("minecraft:empty") && handAfter.equals(wantBucket)) {
			return "{\"ok\":true,\"filled\":\"" + bucketBefore + "\",\"cell\":\"" + coords(pos)
				+ "\",\"handAfter\":\"" + handAfter + "\"}";
		}
		return "{\"ok\":false,\"detail\":\"Zelle " + coords(pos) + " ist " + at + ", Hand " + handAfter + "\"}";
	}

	/**
	 * Face to look at so vanilla's bucket raycast places the fluid into {@code pos}:
	 * hit block is {@code pos.relative(d)}, hit face is the opposite one, so
	 * {@code hit.relative(hit.direction) == pos}. Needs a solid neighbour and a clear
	 * line of sight to the centre of that face.
	 */
	private static Vec3 pourFace(Minecraft client, LocalPlayer player, BlockPos pos) {
		Vec3 eye = player.getEyePosition();
		for (Direction d : new Direction[]{Direction.DOWN, Direction.NORTH, Direction.SOUTH,
				Direction.WEST, Direction.EAST, Direction.UP}) {
			BlockPos support = pos.relative(d);
			if (client.level.getBlockState(support).canBeReplaced()) continue;
			// F-143: Ziel 0,02 in den Auflageblock hinein statt exakt auf die Flaeche —
			// der Clip endete sonst rechnerisch genau auf der Grenze (Float-Fehler) und
			// lieferte für JEDE Richtung "MISS" (live: 4x "keine Flaeche fuer den Guss").
			Vec3 face = Vec3.atCenterOf(pos).add(d.getStepX() * 0.52, d.getStepY() * 0.52, d.getStepZ() * 0.52);
			if (eye.distanceToSqr(face) > 20.0) continue;
			var hit = client.level.clip(new net.minecraft.world.level.ClipContext(eye, face,
				net.minecraft.world.level.ClipContext.Block.OUTLINE,
				net.minecraft.world.level.ClipContext.Fluid.NONE, player));
			if (hit.getType() != net.minecraft.world.phys.HitResult.Type.BLOCK) continue;
			if (!hit.getBlockPos().equals(support) || hit.getDirection() != d.getOpposite()) continue;
			return face;
		}
		return null;
	}

	private static String fluidId(net.minecraft.world.level.material.FluidState fluid) {
		return BuiltInRegistries.FLUID.getKey(fluid.getType()).toString();
	}

	/**
	 * F-039: while a container screen is open the server belongs to that menu and
	 * silently drops every inventory SWAP we send for the inventory menu — the
	 * client keeps its prediction and the hand desyncs (F-015/F-034). Close the
	 * screen first and give the server a moment to switch back.
	 *
	 * @return simple class name of the screen that was closed, "" if none was open
	 */
	private static String closeMenuIfOpen() {
		Minecraft client = Minecraft.getInstance();
		LocalPlayer player = client.player;
		if (player == null) return "";
		if (openMenuId == 0 && client.gui.screen() == null) return "";
		String label = openMenuLabel.isEmpty() ? "menu" : openMenuLabel;
		// clientSideCloseContainer() schliesst nur den Client-Screen; ohne dieses Paket bleibt das
		// Menue serverseitig offen und jeder Inventar-SWAP wird verworfen (F-039).
		if (openMenuId != 0 && player.connection != null) {
			player.connection.send(new net.minecraft.network.protocol.game.ServerboundContainerClosePacket(openMenuId));
		}
		player.clientSideCloseContainer();
		openMenuId = 0;
		openMenuLabel = "";
		lastDetail = "closed menu " + label;
		return label;
	}

	/** Sleep on the HTTP thread (never on the render thread) after closing a menu. */
	private static void sleepQuietly(long millis) {
		try {
			Thread.sleep(millis);
		} catch (InterruptedException interrupted) {
			Thread.currentThread().interrupt();
		}
	}

	/** Close the open container so mining and movement get input again (also server-side, F-039). */
	private static String closeScreen() {
		String closed = closeMenuIfOpen();
		return "{\"ok\":true,\"closed\":\"" + closed + "\"}";
	}

	private static String startCraft(String item, int count) {
		if (craftActive) {
			// F-114: ein zweiter Craft waehrend eines laufenden hat die Ruecklege-Klicks
			// des ersten verworfen — die Zutaten blieben auf dem Cursor/im Grid liegen.
			return "{\"ok\":false,\"detail\":\"craft laeuft noch (" + craftItem + ")\",\"busy\":true}";
		}
		craftMade = 0;
		craftPlaced = 0;
		craftRecover = false;
		craftPendingTake = false;
		craftBlindTake = false;
		craftTakeWait = 0;
		craftTakeRetry = 0;
		craftVerifyId = item;
		synchronized (craftTrace) {
			craftTrace.clear();
		}
		// F-131: Bestand vor dem Craft — nur ein Zuwachs hier gilt spaeter als Erfolg.
		craftBaseline = craftInventoryCount(Minecraft.getInstance().player, item, item.endsWith(":planks"));
		String result = queueCraft(item, count);
		if (result.contains("\"ok\":false")) {
			// F-039: auch ein abgelehnter Craft darf kein Menue offen lassen (sonst stirbt der naechste SWAP).
			endCraft(Minecraft.getInstance().player, result);
		}
		return result;
	}

	private static String startDeposit(BlockPos chest, String item, int count) {
		Minecraft client = Minecraft.getInstance();
		LocalPlayer player = client.player;
		if (player == null) return "{\"ok\":false,\"detail\":\"no player\"}";
		if (client.level.getBlockState(chest).isAir()) return "{\"ok\":false,\"detail\":\"keine Kiste da\"}";
		if (player.getEyePosition().distanceToSqr(Vec3.atCenterOf(chest)) > 20) {
			return "{\"ok\":false,\"detail\":\"zu weit weg von der Kiste\"}";
		}
		useBlock(chest);
		depositActive = true;
		depositItem = item;
		depositWanted = count;
		depositTicks = 0;
		depositDetail = "oeffne Kiste";
		return "{\"ok\":true}";
	}

	/** Ein Klick pro Tick: passende Stacks aus dem Inventar in die Kiste schieben. */
	private static void tickDeposit(Minecraft client, LocalPlayer player) {
		if (!depositActive) return;
		if (!(player.containerMenu instanceof net.minecraft.world.inventory.ChestMenu menu)) {
			if (++depositTicks > 40) {
				depositActive = false;
				depositDetail = "Kiste nicht offen";
			}
			return;
		}
		for (int index = 0; index < menu.slots.size(); index++) {
			Slot slot = menu.slots.get(index);
			if (slot.container != player.getInventory()) continue;
			ItemStack stack = slot.getItem();
			if (stack.isEmpty() || !itemId(stack).equals(depositItem)) continue;
			if (depositWanted <= 0) break;
			client.gameMode.handleContainerInput(menu.containerId, index, 0, ContainerInput.QUICK_MOVE, player);
			depositWanted -= stack.getCount();
			depositDetail = depositWanted > 0 ? "lege nach (" + depositWanted + ")" : "fertig";
			return;
		}
		depositActive = false;
		if (depositDetail.startsWith("lege")) depositDetail = "fertig";
		// F-039: nur setScreen(null) schliesst rein lokal — der Server haelt die Kiste
		// weiter offen und verwirft danach jeden Inventar-Klick (Craft scheitert).
		closeMenuIfOpen();
	}

	private static String craftStatus() {
		StringBuilder trace = new StringBuilder("[");
		synchronized (craftTrace) {
			for (String entry : craftTrace) {
				if (trace.length() > 1) trace.append(',');
				trace.append(entry);
			}
		}
		trace.append(']');
		return "{\"active\":" + craftActive + ",\"recovering\":" + craftRecover + ",\"item\":\"" + craftItem
			+ "\",\"wanted\":" + craftWanted + ",\"made\":" + craftMade + ",\"placed\":" + craftPlaced
			+ ",\"detail\":\"" + craftDetail.replace("\"", "'") + "\",\"trace\":" + trace + "}";
	}

	/** F-132: Grid + Cursor als eine Zeile — Beleg dafuer, welche Klicks der Server angenommen hat. */
	private static String gridSnapshot(AbstractContainerMenu menu, String click) {
		StringBuilder grid = new StringBuilder("[");
		int gridEnd = menu instanceof CraftingMenu ? 9 : 4;
		for (int slot = 1; slot <= gridEnd && slot < menu.slots.size(); slot++) {
			ItemStack stack = menu.getSlot(slot).getItem();
			if (stack.isEmpty()) continue;
			if (grid.length() > 1) grid.append(',');
			grid.append(slot).append(':').append(itemId(stack)).append('x').append(stack.getCount());
		}
		grid.append(']');
		ItemStack carried = menu.getCarried();
		ItemStack result = menu.getSlot(0).getItem();
		return "{\"click\":\"" + click.replace("\"", "'") + "\",\"grid\":\"" + grid
			+ "\",\"res\":\"" + (result.isEmpty() ? "-" : itemId(result) + "x" + result.getCount())
			+ "\",\"carried\":\"" + (carried.isEmpty() ? "-" : itemId(carried) + "x" + carried.getCount()) + "\"}";
	}

	private static void recordCraftTrace(AbstractContainerMenu menu, String click) {
		if (menu == null) return;
		String entry = gridSnapshot(menu, click);
		synchronized (craftTrace) {
			craftTrace.addLast(entry);
			while (craftTrace.size() > CRAFT_TRACE_MAX) craftTrace.removeFirst();
		}
	}

	/** F-114: was im offenen Menue liegt — Grid und Carried-Stack sieht kein Inventory-Read. */
	private static String menuReport() {
		Minecraft client = Minecraft.getInstance();
		LocalPlayer player = client.player;
		if (player == null) return "{\"ok\":false,\"detail\":\"no player\"}";
		AbstractContainerMenu menu = player.containerMenu;
		if (menu == null) return "{\"ok\":false,\"detail\":\"kein Menue\"}";
		int gridEnd = menu instanceof CraftingMenu ? 9 : 4;
		StringBuilder grid = new StringBuilder("[");
		for (int slot = 1; slot <= gridEnd && slot < menu.slots.size(); slot++) {
			ItemStack stack = menu.getSlot(slot).getItem();
			if (stack.isEmpty()) continue;
			if (grid.length() > 1) grid.append(',');
			grid.append("{\"slot\":").append(slot)
				.append(",\"item\":\"").append(itemId(stack))
				.append("\",\"count\":").append(stack.getCount()).append('}');
		}
		grid.append(']');
		ItemStack carried = menu.getCarried();
		String carriedJson = carried.isEmpty() ? "null"
			: "{\"item\":\"" + itemId(carried) + "\",\"count\":" + carried.getCount() + "}";
		return "{\"ok\":true,\"menuId\":" + menu.containerId + ",\"menu\":\"" + menu.getClass().getSimpleName()
			+ "\",\"screen\":\"" + (client.gui.screen() == null ? "" : client.gui.screen().getClass().getSimpleName())
			+ "\",\"grid\":" + grid + ",\"carried\":" + carriedJson + "}";
	}

	/**
	 * F-114: Grid und Cursor leeren, ohne einen Block zu setzen. Carried-Stack zuerst in
	 * einen leeren Inventar-Slot parken, dann jede Grid-Zelle per QUICK_MOVE zurueckholen.
	 */
	private static boolean planCraftRecovery(LocalPlayer player) {
		craftClicks.clear();
		AbstractContainerMenu menu = player.containerMenu;
		if (menu == null) return false;
		boolean any = false;
		if (!menu.getCarried().isEmpty()) {
			for (int i = 0; i < menu.slots.size(); i++) {
				Slot slot = menu.slots.get(i);
				if (slot.container != player.getInventory()) continue;
				if (!slot.getItem().isEmpty()) continue;
				craftClicks.add(new int[]{i, 0, 0});   // PICKUP links legt den Cursor-Stapel ab
				any = true;
				break;
			}
		}
		int gridEnd = menu instanceof CraftingMenu ? 9 : 4;
		for (int slot = 1; slot <= gridEnd && slot < menu.slots.size(); slot++) {
			if (menu.getSlot(slot).getItem().isEmpty()) continue;
			craftClicks.add(new int[]{slot, 0, 1});  // QUICK_MOVE zurueck ins Inventar
			any = true;
		}
		return any;
	}

	/** F-114: Aufraeumen als eigener Endpunkt (auch nach einem alten Verlust nutzbar). */
	private static String recoverCraftMenu() {
		LocalPlayer player = Minecraft.getInstance().player;
		if (player == null) return "{\"ok\":false,\"detail\":\"no player\"}";
		if (craftActive) return "{\"ok\":false,\"detail\":\"craft laeuft noch\"}";
		if (player.containerMenu == null) return "{\"ok\":false,\"detail\":\"kein Menue offen\"}";
		if (!planCraftRecovery(player)) {
			closeMenuIfOpen();
			return "{\"ok\":true,\"clicks\":0,\"detail\":\"nichts zu raeumen\"}";
		}
		int clicks = craftClicks.size();
		craftActive = true;
		craftRecover = true;
		craftWait = 0;
		craftDetail = "raeume Grid/Cursor auf";
		return "{\"ok\":true,\"clicks\":" + clicks + "}";
	}

	/** Queue the clicks for one craft; returns how many ingredients were found. */
	private static String queueCraft(String item, int count) {
		Minecraft client = Minecraft.getInstance();
		LocalPlayer player = client.player;
		if (player == null) return "{\"ok\":false,\"detail\":\"no player\"}";
		java.util.List<Object[]> plan = recipe(item);
		if (plan.isEmpty()) return "{\"ok\":false,\"detail\":\"kein Rezept bekannt\"}";
		// A 3x3 recipe needs the crafting table open.
		boolean needsTable = plan.stream().anyMatch(entry -> {
			int slot = (int) entry[0];
			return slot != 0 && slot != 1 && slot != 3 && slot != 4; // 2x2 deckt nur die Ecken ab
		});
		if (needsTable && !(player.containerMenu instanceof CraftingMenu)) {
			return "{\"ok\":false,\"detail\":\"crafting_table_noetig\"}";
		}
		craftClicks.clear();
		int placed = 0;
		// Zutaten nach Quell-Slot gruppieren: ein PICKUP holt den ganzen Stack, alle
		// Zielzellen dieser Gruppe werden per Rechtsklick gefuellt, dann zuruecklegen.
		// Vorher wurde pro Zutat einzeln "PICKUP / Rechtsklick / PICKUP" geplant — bei
		// zwei Zutaten aus demselben 1er-Stack (z.B. 2x planks aus 1 jungle_planks)
		// fand der zweite PICKUP den Slot leer und das Rezept blieb unvollstaendig
		// (07:33: Hacke ohne Ergebnis, grid = 1 plank + 2 sticks).
		java.util.LinkedHashMap<Integer, java.util.List<Integer>> groups = new java.util.LinkedHashMap<>();
		java.util.Map<Integer, Integer> used = new java.util.HashMap<>();
		AbstractContainerMenu menu = player.containerMenu;
		// Ein Slot kann fuer mehrere Zutaten dienen; dann zaehlt, was nach den bereits
		// verplanten Items noch drin liegt (2x planks aus 1er-Stack war der Bug).
		for (Object[] entry : plan) {
			int grid = (int) entry[0];
			String kind = (String) entry[1];
			int menuSlot = gridSlotToMenu(client, grid);
			if (menuSlot < 0) return "{\"ok\":false,\"detail\":\"grid slot\"}";
			int source = -1;
			for (int i = 0; i < menu.slots.size(); i++) {
				Slot slot = menu.slots.get(i);
				if (slot.container != player.getInventory()) continue;
				ItemStack stack = slot.getItem();
				if (stack.isEmpty() || !matchesIngredient(kind, stack)) continue;
				if (stack.getCount() - used.getOrDefault(i, 0) <= 0) continue;
				source = i;
				break;
			}
			if (source < 0) {
				return "{\"ok\":false,\"detail\":\"fehlt: " + kind + "\"}";
			}
			used.merge(source, 1, Integer::sum);
			groups.computeIfAbsent(source, k -> new java.util.ArrayList<>()).add(menuSlot);
			placed++;
		}
		for (java.util.Map.Entry<Integer, java.util.List<Integer>> group : groups.entrySet()) {
			craftClicks.add(new int[]{group.getKey(), 0, 0});   // PICKUP left: ganzer Stack
			for (int menuSlot : group.getValue()) {
				craftClicks.add(new int[]{menuSlot, 1, 0});     // PICKUP right: ein Item
			}
			craftClicks.add(new int[]{group.getKey(), 0, 0});    // Rest zuruecklegen
		}
		craftItem = item;
		craftWanted = count;
		craftPlaced += placed;
		craftWait = 0;
		craftActive = true;
		craftDetail = "lege Zutaten ein";
		return "{\"ok\":true,\"placed\":" + placed + "}";
	}

	/** F-131: Bestand eines Items im Spieler-Inventar (server-synchronisiert) — die Wahrheit statt craftMade. */
	private static int craftInventoryCount(LocalPlayer player, String id, boolean planksFamily) {
		if (player == null) return 0;
		int total = 0;
		var inventory = player.getInventory();
		for (int i = 0; i < inventory.getContainerSize(); i++) {
			ItemStack stack = inventory.getItem(i);
			if (stack.isEmpty()) continue;
			String got = itemId(stack);
			if (got.equals(id) || (planksFamily && got.endsWith("_planks"))) total += stack.getCount();
		}
		return total;
	}

	/** Execute one queued click per tick, then take the result. */
	private static void tickCraft(Minecraft client, LocalPlayer player) {
		if (!craftActive) return;
		if (player.containerMenu == null) {
			craftActive = false;
			craftRecover = false;
			craftDetail = craftDetail + " (kein Menue offen)";
			closeMenuIfOpen();
			return;
		}
		if (!craftClicks.isEmpty()) {
			int[] click = craftClicks.poll();
			// F-132: Zustand VOR diesem Klick = Antwort des Servers auf den vorigen (~2 Ticks alt).
			String label = "s" + click[0] + (click[2] == 0 ? (click[1] == 0 ? " pickup" : " place1") : " quick");
			recordCraftTrace(player.containerMenu, label);
			client.gameMode.handleContainerInput(player.containerMenu.containerId, click[0], click[1],
				click[2] == 0 ? ContainerInput.PICKUP : ContainerInput.QUICK_MOVE, player);
			craftWait = 2;
			return;
		}
		if (craftWait-- > 0) return;
		recordCraftTrace(player.containerMenu, "queue empty");

		// F-131: die Entnahme ist erst bestaetigt, wenn der Bestand im Inventar steigt.
		// Der Client rechnet den Ergebnis-Slot selbst; ein serverseitig verworfener
		// QUICK_MOVE sah bisher wie ein Erfolg aus.
		if (craftPendingTake) {
			if (craftTakeWait-- > 0) return;
			craftPendingTake = false;
			boolean family = craftItem.endsWith(":planks");
			String verify = craftVerifyId.isEmpty() ? craftItem : craftVerifyId;
			int now = craftInventoryCount(player, verify, family);
			if (now > craftBaseline + craftMade) {
				craftMade++;
				craftTakeRetry = 0;
				craftDetail = craftMade + "/" + craftWanted + " gefertigt (Inventar +" + (now - craftBaseline) + " belegt)";
				if (craftMade >= craftWanted) {
					endCraft(player, craftMade + "x " + craftItem + " (Inventar +" + (now - craftBaseline) + " belegt)");
					return;
				}
				String more = queueCraft(craftItem, craftWanted - craftMade);
				if (more.contains("\"ok\":false")) {
					endCraft(player, more);
					return;
				}
				craftWait = 4;
				return;
			}
			if (craftTakeRetry < 2) {
				// Server-Sync kann einen Tick spaeter kommen — zweimal nachfassen.
				craftTakeRetry++;
				craftPendingTake = true;
				craftTakeWait = 10;
				return;
			}
			endCraft(player, "Server hat den Craft nicht verbucht — Inventar unveraendert (" + verify
				+ " " + craftBaseline + " -> " + now + "), nichts gefertigt");
			return;
		}

		// F-114: das Menue ist leer (Grid + Cursor) — jetzt erst schliessen.
		if (craftRecover) {
			craftActive = false;
			craftRecover = false;
			closeMenuIfOpen();
			craftDetail = craftDetail + " (Grid/Cursor geraeumt)";
			return;
		}

		// All ingredients are in: take the result (shift-click moves it to the inventory).
		ItemStack result = player.containerMenu.getSlot(0).getItem();
		if (!result.isEmpty()) {
			// F-007: das Ergebnis muss die angeforderte ID sein, sonst bloss nichts entnehmen.
			String got = itemId(result);
			boolean genericPlanks = craftItem.endsWith(":planks") && got.endsWith("_planks");
			if (!got.equals(craftItem) && !genericPlanks) {
				endCraft(player, "falsches Ergebnis " + got + " statt " + craftItem + " — nicht entnommen");
				return;
			}
			if (craftMade == 0) {
				// F-131: Bestand der tatsaechlich gelieferten ID (Holzarten-Familie, F-007).
				craftVerifyId = got;
				craftBaseline = craftInventoryCount(player, got, genericPlanks);
			}
			client.gameMode.handleContainerInput(player.containerMenu.containerId, 0, 0, ContainerInput.QUICK_MOVE, player);
			craftPendingTake = true;
			craftTakeWait = 10;   // ~0,5 s auf den Server-Sync warten
			craftWait = 4;
			craftDetail = "entnehme " + got;
			return;
		}
		// Nothing in the result slot: the server has not caught up, or ingredients are missing.
		// F-133: der Client rechnet den Ergebnis-Slot selbst. Bleibt er leer, obwohl das Grid
		// vollstaendig ist, entscheidet der Server ueber einen blinden QUICK_MOVE auf Slot 0 —
		// wenn er den Craft kennt, entsteht das Stueck trotz leerer Client-Vorhersage.
		craftWait--;
		if (!craftBlindTake && craftWait <= -6) {
			craftBlindTake = true;
			client.gameMode.handleContainerInput(player.containerMenu.containerId, 0, 0, ContainerInput.QUICK_MOVE, player);
			craftPendingTake = true;
			craftTakeWait = 10;
			craftWait = 4;
			craftDetail = "Ergebnis-Slot client-leer — QUICK_MOVE blind (Server entscheidet)";
			return;
		}
		if (craftWait <= -20) {
			endCraft(player, "kein Ergebnis (Zutaten oder Tisch fehlen)");
		}
	}

	/** Default result item of a furnace recipe (input -> output), so callers may omit `result`. */
	private static String smeltResultFor(String input) {
		return switch (input) {
			case "minecraft:sand" -> "minecraft:glass";
			case "minecraft:raw_iron" -> "minecraft:iron_ingot";
			case "minecraft:raw_copper" -> "minecraft:copper_ingot";
			case "minecraft:raw_gold" -> "minecraft:gold_ingot";
			case "minecraft:cobblestone" -> "minecraft:stone";
			case "minecraft:clay_ball" -> "minecraft:brick";
			case "minecraft:wet_sponge" -> "minecraft:sponge";
			case "minecraft:kelp" -> "minecraft:dried_kelp";
			default -> input;
		};
	}

	/** Start smelting: open the furnace block, then let tickSmelt() drive the clicks. */
	private static String startSmelt(BlockPos furnace, int count, String input, String fuel, String result) {
		Minecraft client = Minecraft.getInstance();
		LocalPlayer player = client.player;
		if (player == null || client.level == null) return "{\"ok\":false,\"detail\":\"no player\"}";
		if (player.getEyePosition().distanceToSqr(Vec3.atCenterOf(furnace)) > 36) {
			return "{\"ok\":false,\"detail\":\"zu weit weg\"}";
		}
		if (!(client.level.getBlockState(furnace).getBlock() instanceof net.minecraft.world.level.block.AbstractFurnaceBlock)) {
			return "{\"ok\":false,\"detail\":\"dort ist kein Ofen\"}";
		}
		smeltFurnace = furnace;
		smeltWanted = count;
		smeltMade = 0;
		smeltClicks.clear();
		smeltPhase = 0;
		smeltTicks = 0;
		smeltWait = 0;
		smeltRetries = 0;
		smeltInput = input;
		smeltFuel = fuel;
		smeltResult = result;
		smeltActive = true;
		smeltDetail = "oeffne Ofen";
		return "{\"ok\":true,\"wanted\":" + count + ",\"item\":\"" + input + "\",\"fuel\":\"" + fuel
			+ "\",\"result\":\"" + result + "\"}";
	}

	private static String smeltStatus() {
		return "{\"active\":" + smeltActive + ",\"phase\":" + smeltPhase + ",\"wanted\":" + smeltWanted
			+ ",\"made\":" + smeltMade + ",\"item\":\"" + smeltInput + "\",\"result\":\"" + smeltResult
			+ "\",\"detail\":\"" + smeltDetail.replace("\"", "'") + "\"}";
	}

	/** Count items of one type in the player slots of the currently open menu. */
	private static int countInMenu(LocalPlayer player, String itemId) {
		if (player.containerMenu == null) return 0;
		int total = 0;
		for (int i = 0; i < player.containerMenu.slots.size(); i++) {
			Slot slot = player.containerMenu.slots.get(i);
			if (slot.container != player.getInventory()) continue;
			ItemStack stack = slot.getItem();
			if (!stack.isEmpty() && itemId(stack).equals(itemId)) total += stack.getCount();
		}
		return total;
	}

	private static int firstPlayerSlotWith(LocalPlayer player, String itemId) {
		if (player.containerMenu == null) return -1;
		for (int i = 0; i < player.containerMenu.slots.size(); i++) {
			Slot slot = player.containerMenu.slots.get(i);
			if (slot.container != player.getInventory()) continue;
			ItemStack stack = slot.getItem();
			if (!stack.isEmpty() && itemId(stack).equals(itemId)) return i;
		}
		return -1;
	}

	/** Count of one item type in a fixed menu slot (0 = Einsatz, 1 = Brennstoff, 2 = Ergebnis). */
	private static int menuSlotItem(LocalPlayer player, int menuSlot, String itemId) {
		if (player.containerMenu == null || menuSlot >= player.containerMenu.slots.size()) return 0;
		ItemStack stack = player.containerMenu.getSlot(menuSlot).getItem();
		return !stack.isEmpty() && itemId(stack).equals(itemId) ? stack.getCount() : 0;
	}

	/** Plan the clicks when the furnace menu is open: fuel to slot 1, input to slot 0. */
	private static void planSmelt(LocalPlayer player) {
		Minecraft client = Minecraft.getInstance();
		// F-026: Restgut im Ofen zaehlt mit — Einsatz und Brennstoff werden nur ergaenzt, nie verdoppelt.
		int inputInOven = menuSlotItem(player, 0, smeltInput);
		int fuelInOven = menuSlotItem(player, 1, smeltFuel);
		int needInput = Math.max(0, smeltWanted - inputInOven);
		// Ein Holz-Brennstoff brennt 15 s = 1,5 Items; n Items brauchen ceil(n * 2 / 3).
		int needFuel = Math.max(0, (smeltWanted * 2 + 2) / 3 - fuelInOven);
		int inputSrc = firstPlayerSlotWith(player, smeltInput);
		int fuelSrc = firstPlayerSlotWith(player, smeltFuel);
		// Nur so viele Rechtsklicks planen, wie im Quell-Slot liegen: ein Klick auf leeren Cursor
		// nimmt das eingelegte Item wieder heraus und macht die ganze Serie wirkungslos.
		int inputHave = inputSrc >= 0 ? player.containerMenu.getSlot(inputSrc).getItem().getCount() : 0;
		int fuelHave = fuelSrc >= 0 ? player.containerMenu.getSlot(fuelSrc).getItem().getCount() : 0;
		int putInput = Math.min(needInput, inputHave);
		int putFuel = Math.min(needFuel, fuelHave);
		if (needInput > 0 && inputSrc < 0) {
			endSmelt(player, "kein " + smeltInput.replace("minecraft:", "") + " im Inventar (Ofen: " + inputInOven
				+ ", gebraucht: " + smeltWanted + ")");
			return;
		}
		if (needFuel > 0 && fuelSrc < 0) {
			endSmelt(player, "kein Brennstoff (" + smeltFuel.replace("minecraft:", "") + ") im Inventar (Ofen: "
				+ fuelInOven + ", gebraucht: " + (needFuel + fuelInOven) + ")");
			return;
		}
		smeltClicks.clear();
		smeltResultBefore = countInMenu(player, smeltResult);
		if (putFuel > 0) {
			// Brennstoff: ganzen Stack aufnehmen, je 1 Rechtsklick in Slot 1, Rest zurueck.
			smeltClicks.add(new int[]{fuelSrc, 0, 0});
			for (int i = 0; i < putFuel; i++) {
				smeltClicks.add(new int[]{1, 1, 0});
			}
			smeltClicks.add(new int[]{fuelSrc, 0, 0});
		}
		if (putInput > 0) {
			// Einsatz: ganzen Stack aufnehmen, je 1 Rechtsklick in Slot 0, Rest zurueck.
			smeltClicks.add(new int[]{inputSrc, 0, 0});
			for (int i = 0; i < putInput; i++) {
				smeltClicks.add(new int[]{0, 1, 0});
			}
			smeltClicks.add(new int[]{inputSrc, 0, 0});
		}
		smeltPhase = 1;
		smeltWait = 0;
		smeltTicks = 0;
		smeltHaveLast = 0;
		smeltStall = 0;
		smeltDetail = "lege " + putInput + " " + smeltInput.replace("minecraft:", "")
			+ " ein (+" + inputInOven + " im Ofen, Brennstoff " + (putFuel + fuelInOven)
			+ (putFuel < needFuel ? " von " + (needFuel + fuelInOven) + " — reicht nicht fuer alle" : "") + ")";
	}

	/** F-039: close the furnace screen when the job ends — an open menu makes later SWAPs lie. */
	private static void endSmelt(LocalPlayer player, String detail) {
		smeltActive = false;
		smeltDetail = detail;
		closeMenuIfOpen();
	}

	/** Same for crafting: close the table when the job is done. */
	private static void endCraft(LocalPlayer player, String detail) {
		craftDetail = detail;
		craftRecover = false;
		craftPendingTake = false;
		craftBlindTake = false;
		craftTakeWait = 0;
		craftTakeRetry = 0;
		// F-114: erst Grid und Cursor leeren, dann schliessen. Vorher wurde sofort
		// geschlossen — lagen dort Zutaten (Abbruch, zweiter Craft), waren sie weg.
		if (player != null && planCraftRecovery(player)) {
			craftActive = true;
			craftRecover = true;
			craftWait = 0;
			craftDetail = detail + " — raeume Grid/Cursor auf";
			return;
		}
		craftActive = false;
		closeMenuIfOpen();
	}

	/**
	 * Furnace like a player: open it with /use, place fuel + input through real
	 * container clicks, wait for the smelt ticks, then shift-click the result out.
	 */
	private static void tickSmelt(Minecraft client, LocalPlayer player) {
		if (!smeltActive) return;
		if (player.containerMenu == null) {
			endSmelt(player, "kein Menue offen");
			return;
		}
		if (++smeltTicks > 2400) {
			endSmelt(player, "Zeitlimit erreicht (Phase " + smeltPhase + ")");
			return;
		}
		if (smeltPhase == 0) {
			if (player.containerMenu instanceof AbstractFurnaceMenu) {
				planSmelt(player);
				return;
			}
			if (smeltTicks % 10 != 1) return;
			if (smeltFurnace == null) {
				endSmelt(player, "kein Ofen-Ziel");
				return;
			}
			if (player.getEyePosition().distanceToSqr(Vec3.atCenterOf(smeltFurnace)) > 25) {
				endSmelt(player, "ausser Reichweite");
				return;
			}
			lookAt(player, Vec3.atCenterOf(smeltFurnace));
			BlockHitResult hit = new BlockHitResult(Vec3.atCenterOf(smeltFurnace), Direction.UP, smeltFurnace, false);
			client.gameMode.useItemOn(player, InteractionHand.MAIN_HAND, hit);
			smeltDetail = "oeffne Ofen bei " + coords(smeltFurnace);
			return;
		}
		if (smeltPhase == 1) {
			if (!smeltClicks.isEmpty()) {
				int[] click = smeltClicks.poll();
				client.gameMode.handleContainerInput(player.containerMenu.containerId, click[0], click[1],
					click[2] == 0 ? ContainerInput.PICKUP : ContainerInput.QUICK_MOVE, player);
				smeltWait = 2;
				return;
			}
			if (smeltWait-- > 0) return;
			smeltPhase = 2;
			smeltTicks = 0;
			smeltDetail = "schmelze";
			return;
		}
		if (smeltPhase == 2) {
			ItemStack out = player.containerMenu.slots.size() > 2 ? player.containerMenu.getSlot(2).getItem() : ItemStack.EMPTY;
			int have = out.isEmpty() ? 0 : out.getCount();
			smeltDetail = have + "/" + smeltWanted + " im Ofen";
			if (have >= smeltWanted) {
				smeltPhase = 3;
				smeltWait = 0;
				return;
			}
			if (have > smeltHaveLast) {
				smeltHaveLast = have;
				smeltStall = 0;
			} else if (++smeltStall > 400) {
				// F-026: 20 s ohne neues Ergebnis = der Brennstoff reicht nicht; ehrlich abbrechen statt 2 min warten.
				smeltPhase = 3;
				smeltWait = 0;
				smeltStall = 0;
				smeltDetail = "Brennstoff reichte nur fuer " + have + "/" + smeltWanted + " — hole ab";
			}
			return;
		}
		// Phase 3: take the result. The click is a prediction, so verify the
		// inventory count over a few tries before reporting success.
		if (smeltWait-- > 0) return;
		client.gameMode.handleContainerInput(player.containerMenu.containerId, 2, 0, ContainerInput.QUICK_MOVE, player);
		smeltWait = 20;
		int ingots = countInMenu(player, smeltResult);
		int gained = Math.max(0, ingots - smeltResultBefore);
		smeltMade = gained;
		if (gained >= smeltWanted) {
			endSmelt(player, gained + " " + smeltResult.replace("minecraft:", "") + " geschmolzen (" + ingots
				+ " im Inventar)");
		} else if (++smeltRetries > 6) {
			endSmelt(player, "nur " + gained + "/" + smeltWanted + " " + smeltResult.replace("minecraft:", "")
				+ " geschmolzen (" + ingots + " im Inventar)");
		}
	}

	/** Nearest hostile monster in reach of a fight, or null. */
	private static net.minecraft.world.entity.LivingEntity nearestMonster(Minecraft client, LocalPlayer player, double range) {
		net.minecraft.world.phys.AABB box = player.getBoundingBox().inflate(range);
		net.minecraft.world.entity.LivingEntity[] best = new net.minecraft.world.entity.LivingEntity[]{null};
		double[] bestDist = new double[]{Double.MAX_VALUE};
		for (net.minecraft.world.entity.Entity entity : client.level.getEntities(player, box,
			candidate -> candidate instanceof net.minecraft.world.entity.Mob mob && mob.isAggressive())) {
			double dist = entity.distanceToSqr(player);
			if (dist < bestDist[0]) {
				bestDist[0] = dist;
				best[0] = (net.minecraft.world.entity.LivingEntity) entity;
			}
		}
		return best[0];
	}

	/** Fight like a player: close in, swing on cooldown, run when badly hurt. */
	private static void tickFight(Minecraft client, LocalPlayer player) {
		if (fleeTicks > 0) {
			fleeTicks--;
			if (fleeTicks == 0) {
				walkTarget = null;
				releaseKeys(client);
			}
			return;
		}
		if (!fightActive) return;
		if (--fightTicks <= 0) {
			fightActive = false;
			fightDetail = "Kampf beendet";
			return;
		}
		net.minecraft.world.entity.LivingEntity enemy = nearestMonster(client, player, 8.0);
		if (enemy == null) {
			fightActive = false;
			fightDetail = "keine Gegner in Sicht";
			lastDetail = "keine Gegner";
			return;
		}
		if (player.getHealth() < 8.0f) {
			Vec3 away = player.position().subtract(enemy.position()).normalize().scale(10);
			walkTarget = player.position().add(away);
			fightActive = false;
			fleeTicks = 60;
			fightDetail = "Flucht (Leben " + Math.round(player.getHealth()) + ")";
			lastDetail = fightDetail;
			return;
		}
		double distance = player.distanceTo(enemy);
		lookAt(player, enemy.getEyePosition());
		if (distance > 3.0) {
			walkTarget = enemy.position();
			fightActive = true;
			fightDetail = "laufe zum Gegner (" + Math.round(distance) + ")";
			return;
		}
		walkTarget = null;
		keyForward.setDown(false);
		if (++fightSwing % 10 == 0) {
			client.gameMode.attack(player, enemy);
		}
		fightDetail = "schlage " + enemy.getName().getString();
		lastDetail = fightDetail;
	}

	/** Ereignis in die Spur schreiben (Ringpuffer, auch über /trace lesbar). */
	private static synchronized void trace(String kind, String detail) {
		String entry = "{\"t\":" + System.currentTimeMillis() + ",\"kind\":\"" + kind + "\",\"detail\":\""
			+ detail.replace("\"", "'").replace("\n", " ") + "\"}";
		motionTrail.addLast(entry);
		while (motionTrail.size() > MOTION_TRAIL_MAX) motionTrail.removeFirst();
	}

	/** Sprung ohne eigenes Zutun: der Server hat die Position gesetzt (Korrektur/Respawn/Tp). */
	private static synchronized void traceMove(Minecraft client, LocalPlayer player, double delta, Vec3 from, Vec3 to) {
		String entry = String.format(java.util.Locale.ROOT,
			"{\"t\":%d,\"kind\":\"external_move\",\"delta\":%.2f,\"from\":[%.2f,%.2f,%.2f],\"to\":[%.2f,%.2f,%.2f],"
				+ "\"path\":%d,\"detail\":\"%s\"}",
			System.currentTimeMillis(), delta, from.x, from.y, from.z, to.x, to.y, to.z,
			path == null ? 0 : path.size(), lastDetail.replace("\"", "'"));
		motionTrail.addLast(entry);
		while (motionTrail.size() > MOTION_TRAIL_MAX) motionTrail.removeFirst();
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
			lastTickPos = player == null ? null : player.position();
			trace("join", "client im Spiel, Position gesetzt");
			lastDisconnectReason = null;
			lastDisconnectKind = null;
		}

		// F-039: solange der Server ein Container-Menue offen hat, gehoert ihm der Inventar-Kanal;
		// Klicks auf das Inventar-Menue werden dann stillschweigend verworfen. ID merken, solange
		// sie sichtbar ist — clientSideCloseContainer() setzt den Client-Menuezustand zurueck.
		if (player.containerMenu != null && player.containerMenu.containerId != 0) {
			openMenuId = player.containerMenu.containerId;
			openMenuLabel = player.containerMenu.getClass().getSimpleName();
		}

		// Bewegungsspur: Sprünge > 0,8 Block je Tick sind kein Gehen, sondern gesetzt.
		Vec3 now = player.position();
		if (lastTickPos != null) {
			double delta = now.distanceTo(lastTickPos);
			double horizontal = Math.sqrt((now.x - lastTickPos.x) * (now.x - lastTickPos.x)
				+ (now.z - lastTickPos.z) * (now.z - lastTickPos.z));
			if (horizontal > 0.8 || (now.y - lastTickPos.y) > 0.6) {
				traceMove(client, player, delta, lastTickPos, now);
			}
		}
		lastTickPos = now;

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
		tickJob(client, player);
		tickCraft(client, player);
		tickDeposit(client, player);
		tickSmelt(client, player);
		tickFight(client, player);
		if (client.gui.screen() instanceof DeathScreen) {
			// Closing it while dead would only reopen it, so this waits for the living player.
			client.gui.setScreen(null);
		}

		// Mining: walk into reach first, then keep breaking until the block is gone.
		if (mineTarget != null) {
			double distance = Math.sqrt(player.getEyePosition().distanceToSqr(Vec3.atCenterOf(mineTarget)));
			if (distance > MINE_REACH && goal == null && path == null) {
				pendingMine = mineTarget;
				mineTarget = null;
				goal = pendingMine;
				walkTarget = null;
				lastDetail = "walking into reach of " + goal;
				return;
			}
			if (distance <= MINE_REACH) {
				if (client.level.getBlockState(mineTarget).isAir()) {
					if (!mineSeenSolid) {
						lastDetail = "failed: no block at " + coords(mineTarget);
						mineTarget = null;
					} else if (++mineAirTicks >= CONFIRM_TICKS) {
						lastDetail = "mined " + coords(mineTarget);
						mineTarget = null;
						strafeAttempts = 0;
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
					// Nie senkrecht unter sich selbst graben: wenn das Ziel die Stuetze der
					// Fuesse ist, erst einen Schritt daneben treten (wie ein Spieler).
					if (mineTarget.equals(player.blockPosition().below()) && player.onGround()) {
						Terrain terrain = Terrain.of(client.level, player);
						BlockPos spot = sidestepSpot(terrain, player, mineTarget);
						if (spot != null && strafeAttempts < 3) {
							strafeAttempts++;
							player.setYRot((float) (Math.toDegrees(Math.atan2(
								spot.getZ() + 0.5 - player.getZ(), spot.getX() + 0.5 - player.getX()))) - 90.0f);
							player.setXRot(0.0f);
							releaseKeys(client);
							goal = null;
							path = null;
							walkTarget = null;
							pendingMine = mineTarget;
							mineTarget = null;
							strafeTicks = 9;
							return;
						}
						// Kein Platz zum Ausweichen: lieber abbrechen als unter sich graben.
						lastDetail = "kein Platz zum Ausweichen — grabe nicht senkrecht nach unten";
						mineTarget = null;
						pendingMine = null;
						return;
					}
					mineSeenSolid = true;
					equipBestTool(client, player, client.level.getBlockState(mineTarget));
					lookAt(player, Vec3.atCenterOf(mineTarget));
					client.gameMode.continueDestroyBlock(mineTarget, Direction.UP);
					lastDetail = "mining " + mineTarget;
				}
			}
		}

		if (placeTarget != null) {
			double distance = Math.sqrt(player.getEyePosition().distanceToSqr(Vec3.atCenterOf(placeTarget)));
			if (distance > 4.2 && goal == null && path == null) {
				pendingPlace = placeTarget;
				placeTarget = null;
				goal = pendingPlace;
				lastDetail = "walking into reach of " + goal;
				placeOutcome = "{\"ok\":false,\"pending\":true,\"detail\":\"Ziel "
					+ coords(goal) + " ausser Reichweite, laeuft hin\"}";
				return;
			}
			if (distance <= 4.2) {
				// A cell inside our own body can never be filled: a block in the feet cell is refused and a
				// block in the head cell suffocates us (F-029/F-036). For the feet cell step out and place
				// from there (that is how F-029 works); for the head cell refuse — the body stays put.
				if (placeExpected == null && occupiesCell(player, placeTarget)) {
					// The eye cell is the head cell: never build there, the body cannot step out of it.
					boolean headCell = BlockPos.containing(player.getEyePosition()).equals(placeTarget);
					if (headCell || placeStepTicks >= PLACE_STEP_TICKS) {
						lastDetail = "failed to place at " + coords(placeTarget) + ": Ziel ist eigene Koerperzelle";
						placeOutcome = "{\"ok\":false,\"detail\":\"Ziel ist eigene Koerperzelle\"}";
						placeTarget = null;
						return;
					}
					placeStepTicks++;
					Vec3 away = new Vec3(player.getX() - (placeTarget.getX() + 0.5), 0.0,
						player.getZ() - (placeTarget.getZ() + 0.5));
					if (away.x * away.x + away.z * away.z < 1.0e-4) {
						away = new Vec3(1.0, 0.0, 0.0);
					}
					goal = null;
					path = null;
					walkTarget = player.position().add(away.normalize().scale(1.6));
					lastDetail = "Ziel " + coords(placeTarget) + " liegt in eigener Zelle, gehe einen Block zurueck";
					steerWalk(client, player);
					return;
				}
				Vec3 center = Vec3.atCenterOf(placeTarget);
				lookAt(player, center);
				if (placeExpected == null) {
					if (!(player.getMainHandItem().getItem() instanceof BlockItem blockItem)) {
						lastDetail = "failed to place at " + coords(placeTarget) + ": held item is not a block";
						placeOutcome = "{\"ok\":false,\"detail\":\"in der Hand liegt kein Block\"}";
						placeTarget = null;
					} else {
						// Sneak so a click on a chest, door or crafting table places instead of using it.
						placeExpected = blockItem.getBlock();
						placeSneakTicks = 0;
						keyShift.setDown(true);
						lastDetail = "placing at " + coords(placeTarget);
					}
				} else if (++placeSneakTicks >= SNEAK_TICKS) {
					placeTargetWasAir = client.level.getBlockState(placeTarget).isAir();
					BlockHitResult hit = supportHit(client.level, placeTarget, center);
					if (hit == null) {
						// F-108: ohne feste Zelle direkt am Ziel landet der Block sonst eine
						// Ebene tiefer (Vanilla ersetzt die ersetzbare Klickzelle) — ablehnen.
						keyShift.setDown(false);
						placeExpected = null;
						lastDetail = "failed to place at " + coords(placeTarget)
							+ ": kein Auflageblock direkt unter dem Ziel";
						placeOutcome = "{\"ok\":false,\"detail\":\"kein Auflageblock direkt unter dem Ziel — "
							+ "der Block waere eine Ebene tiefer gelandet\"}";
						placeTarget = null;
						return;
					}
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
			BlockState actual = client.level.getBlockState(placeCheck);
			boolean held = actual.is(placeExpected);
			String actualId = actual.getBlock().builtInRegistryHolder().key().identifier().toString();
			if (held) {
				// Eigene Bauten sind fuer den Pfad-Graben tabu (F-023): sonst tunnelt
				// der Planer beim Verlassen des Hauses durch die Wand.
				Terrain.protect(placeCheck);
				lastDetail = "placed " + coords(placeCheck);
				placeOutcome = "{\"ok\":true,\"detail\":\"" + lastDetail.replace("\"", "'") + "\"}";
			} else if (!actual.isAir() && placeTargetWasAir) {
				// The server hand held another item than the one we asked for: that foreign block is
				// already in the world. Remove it (and collect the drop) before answering — F-034.
				placeWrongPos = placeCheck.immutable();
				placeWrongBlock = actual.getBlock();
				placeWrongId = actualId;
				placeCleanupTicks = 0;
				placeCleanupAirTicks = 0;
				placeCollecting = false;
				placeCleanupActive = true;
				mineTarget = placeWrongPos;
				mineSeenSolid = true;
				mineAirTicks = 0;
				placeOutcome = null;
				lastDetail = "wrong item: " + placeWrongId + " at " + coords(placeWrongPos) + " - removing it";
			} else {
				lastDetail = "failed to place at " + coords(placeCheck) + " (dort: " + actualId + ")";
				placeOutcome = "{\"ok\":false,\"detail\":\"" + lastDetail.replace("\"", "'") + "\"}";
			}
			placeCheck = null;
			placeExpected = null;
		}

		// Cleanup of a wrongly placed block: mine it, wait for the server, then pick the drop up.
		if (placeCleanupActive && placeWrongPos != null) {
			placeCleanupTicks++;
			boolean cellAir = client.level.getBlockState(placeWrongPos).isAir();
			int carried = carriedCount(player, placeWrongBlock);
			if (placeCollecting) {
				if (carried >= placeCollectExpect || placeCleanupTicks > CLEANUP_MAX_TICKS) {
					placeCleanupActive = false;
					placeCollecting = false;
					walkTarget = null;
					lastDetail = "removed " + placeWrongId + " at " + coords(placeWrongPos)
						+ ", " + carried + " " + placeWrongId + " carried";
					placeOutcome = "{\"ok\":false,\"cleanup\":\"removed\",\"detail\":\"falsches Item ("
						+ placeWrongId + ") auf " + coords(placeWrongPos) + " gesetzt und wieder abgebaut, "
						+ carried + " im Inventar\"}";
				} else {
					lastDetail = "collecting drop of " + placeWrongId + " at " + coords(placeWrongPos);
				}
			} else if (placeCleanupTicks > CLEANUP_MAX_TICKS) {
				placeCleanupActive = false;
				mineTarget = null;
				lastDetail = "wrong block still at " + coords(placeWrongPos);
				placeOutcome = "{\"ok\":false,\"cleanup\":\"failed\",\"detail\":\"falsches Item ("
					+ placeWrongId + ") steht weiter auf " + coords(placeWrongPos) + "\"}";
			} else if (cellAir) {
				if (++placeCleanupAirTicks >= CONFIRM_TICKS) {
					placeCollecting = true;
					placeCollectExpect = carried + 1;
					mineTarget = null;
					goal = null;
					path = null;
					walkTarget = Vec3.atCenterOf(placeWrongPos);
				}
			} else {
				placeCleanupAirTicks = 0;
			}
		}

		// F-184: Seitschritt beim Graben unter den Fuessen (steuert den Tick selbst).
		if (strafeTicks > 0) {
			releaseKeys(client);
			keyForward.setDown(true);
			lastDetail = "weiche aus (nicht senkrecht graben)";
			if (--strafeTicks == 0) {
				releaseKeys(client);
				BlockPos resumed = pendingMine;
				pendingMine = null;
				if (resumed != null) {
					boolean stillOver = net.minecraft.util.Mth.floor(player.getX()) == resumed.getX()
						&& net.minecraft.util.Mth.floor(player.getZ()) == resumed.getZ();
					if (stillOver) {
						lastDetail = "kein Platz zum Ausweichen — grabe nicht senkrecht nach unten";
					} else {
						mineTarget = resumed;
						lastDetail = "weiter mit " + coords(resumed);
					}
				}
			}
			return;
		}

		// Straight steering (used by /move and by the step-aside in /place).
		steerWalk(client, player);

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
				// The planner may end on a fallback node next to an unreachable goal; saying
				// "arrived" there was a lie (F-004: goal y=58, bot stayed at y=57).
				double endDx = player.getX() - (goal.getX() + 0.5);
				double endDz = player.getZ() - (goal.getZ() + 0.5);
				double endHorizontal = Math.sqrt(endDx * endDx + endDz * endDz);
				boolean atGoalHeight = player.getY() > goal.getY() - 0.5 && player.getY() < goal.getY() + 2.0;
				boolean arrived = endHorizontal < 1.9 && atGoalHeight;
				if (arrived) {
					lastDetail = "arrived at " + goal;
				} else {
					lastDetail = String.format("stopped short of %s at %.2f,%.2f,%.2f", coords(goal),
						player.getX(), player.getY(), player.getZ());
					// F-137: the goal *is* the block to break, so the planner can never stand on it.
					// Ending 2-3 blocks away is fine as long as the block is inside reach — mine it
					// instead of dropping the pending mine (that dropped every diagonal cell).
					boolean mineInReach = pendingMine != null && Math.sqrt(player.getEyePosition()
						.distanceToSqr(Vec3.atCenterOf(pendingMine))) <= MINE_REACH;
					// No follow-up action from a place that is not the goal.
					if (mineInReach) {
						mineTarget = pendingMine;
						lastDetail += ", block in reach - mining from here";
					} else {
						pendingMine = null;
					}
					pendingPlace = null;
				}
				goal = null;
				path = null;
				digGuard.reset();
				if (arrived && pendingMine != null) {
					mineTarget = pendingMine;
					pendingMine = null;
				}
				if (arrived && pendingPlace != null) {
					placeTarget = pendingPlace;
					pendingPlace = null;
				}
			} else if (bridgeStep(client, player, path.get(pathIndex))) {
				// F-183: setzt einen Stuetzblock (Bruecke), danach wird weitergegangen.
			} else if (digStep(client, player, path.get(pathIndex))) {
				// Breaking the way open; steering resumes on a fresh path.
			} else {
				BlockPos waypoint = path.get(pathIndex).feet();
				openDoorOnPath(client, player, waypoint);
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
					// Right over the node but at the wrong height (e.g. standing on the edge of a block
					// above a 1-deep hole, 0.2 blocks from the centre): keep pushing forward so the
					// player actually drops into the node instead of hovering above it forever.
					keyForward.setDown(horizontal >= 0.3 || !atHeight);
					// A one-block step-up does not always collide: the player box can end exactly
					// on the block edge, then horizontalCollision stays false and the bot never
					// jumps (F-004: stairway stayed at y57 for three nodes). Jump whenever the
					// next node is one block higher and we are close enough to step onto it.
					boolean stepUp = vertical < -0.5;
					keyJump.setDown(player.onGround() && (player.horizontalCollision
						|| (stepUp && horizontal < 1.6)));
					lastDetail = String.format("path %d/%d (%.1f blocks)", pathIndex, path.size(), horizontal);
				}
			}
		}

		// In einer Pfütze gibt es keinen Pfad: nur Springen schwimmt den Körper hoch,
		// damit der nächste Schritt aufs Ufer trägt. Ohne das blieb der Bot in
		// 1-Block-Wasser stehen (01:50, 01:56) und /move lief ins Leere.
		if (player.isInWater()) {
			// F-008: Sauerstoff > 50 % ist Bedingung für den Wasserweg. Sinkt er,
			// wird der geplante Pfad verworfen und nur noch das Ufer angesteuert.
			if (player.getAirSupply() * 2 < player.getMaxAirSupply()) {
				if (path != null || goal != null) {
					lastDetail = "Sauerstoff knapp: Wasserweg abgebrochen";
				}
				path = null;
				goal = null;
			}
			if (!autoRescue) {
				// F-184c: Nach /stop darf die Wasser-Rettung nicht sofort wieder
				// loslaufen (live: /stop im Graben -> Bot lief endlos weiter).
				releaseKeys(client);
			} else if (goal == null && path == null && walkTarget == null) {
				BlockPos feet = player.blockPosition();
				BlockPos dry = Pathfinder.nearestDry(Terrain.of(client.level, player), feet, 8);
				// F-184c: Nur ein Ufer anpeilen, das aus dem Wasser erreichbar ist
				// (hoechstens 1 Block ueber den Fuessen). Vorher lief der Bot in
				// einem 1x1-Wassergraben mit 2 Block hohen Waenden endlos gegen die
				// Wand (jobs hingen, /goto verweigerte im Wasser).
				if (dry != null && dry.getY() <= feet.getY() + 1) {
					Vec3 target = new Vec3(dry.getX() + 0.5, dry.getY(), dry.getZ() + 0.5);
					if (waterEscapeTarget == null || waterEscapeTarget.distanceToSqr(target) > 0.01) {
						waterEscapeTarget = target;
						waterEscapeTicks = 0;
					}
					if (++waterEscapeTicks > 160) {
						// 8 s ohne Ankunft: ehrlich stehen bleiben statt Dauerlauf.
						releaseKeys(client);
						lastDetail = "im Wasser fest: Ufer nicht erreichbar";
					} else {
						// Geradeaus-Steuerung statt A*: aus dem Wasser heraus findet der
						// Planer keinen Pfad (Startzelle nicht begehbar), aber ein Schritt
						// zum Ufer genügt.
						walkTarget = target;
						lastDetail = "im Wasser: raus zu " + coords(dry);
					}
				} else {
					releaseKeys(client);
					lastDetail = dry == null ? "im Wasser fest: kein Ufer in Reichweite"
						: "im Wasser fest: Ufer zu hoch (y=" + dry.getY() + ")";
				}
			}
			if (autoRescue && walkTarget != null) {
				keyJump.setDown(true);
			}
		}

		// Stuck guard: if the player makes no horizontal progress for five seconds, stop honestly.
		// Only x/z count, so jumping against a wall is still stuck. Standing still while digging
		// is expected; the dig has its own timeout. Path following also has the per-node progress
		// and timeout checks above, which jitter around a node cannot reset.
		Vec3 position = player.position();
		double movedX = position.x - lastPosition.x;
		double movedZ = position.z - lastPosition.z;
		boolean bridging = path != null && pathIndex < path.size() && path.get(pathIndex).needsPlace();
		if (digTarget == null && !bridging && movedX * movedX + movedZ * movedZ < STUCK_DISTANCE * STUCK_DISTANCE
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
	 * Baritone plans around cliffs and lava; a straight line must at least refuse to
	 * walk off one. Checks the block in front: fluid, or no ground within 4 blocks.
	 */
	private static boolean hazardAhead(Minecraft client, LocalPlayer player, Vec3 target) {
		if (client.level == null) return true;
		Vec3 delta = target.subtract(player.position());
		double horizontal = Math.sqrt(delta.x * delta.x + delta.z * delta.z);
		if (horizontal < 0.01) return false;
		int dx = (int) Math.signum(delta.x / horizontal);
		int dz = (int) Math.signum(delta.z / horizontal);
		BlockPos front = player.blockPosition().offset(dx, 0, dz);
		for (int dy = 0; dy <= 1; dy++) {
			BlockState state = client.level.getBlockState(front.above(dy));
			if (!state.getFluidState().isEmpty()) {
				// F-008: steht der Bot schon im Wasser, ist Wasser voraus der
				// Uferwechsel und kein Hindernis. Lava bleibt in jedem Fall tabu.
				if (!player.isInWater() || state.getFluidState().is(net.minecraft.tags.FluidTags.LAVA)) {
					return true;
				}
			}
		}
		Terrain terrain = Terrain.of(client.level, player);
		boolean ground = false;
		for (int drop = 1; drop <= 4; drop++) {
			BlockPos below = front.below(drop);
			BlockState state = client.level.getBlockState(below);
			net.minecraft.world.level.material.FluidState fluid = state.getFluidState();
			if (!fluid.isEmpty()) {
				// F-160 (13.12. 19:33): am 641/-54/-491 war der Boden ein 2 Bloecke
				// tiefes Loch mit Lava. `passable` meldet Fluid als passierbar, also
				// galt die Lava als "Grund" — der Bot lief aus /move hinein und
				// ertrank (Inventar inkl. flint_and_steel verbrannt). Lava unter der
				// Vorderzelle ist deshalb IMMER ein Hindernis, Wasser kein Grund.
				if (fluid.is(net.minecraft.tags.FluidTags.LAVA)) {
					return true;
				}
				continue;
			}
			if (!terrain.passable(below)) {
				ground = true;
				break;
			}
		}
		return !ground;
	}

	/**
	 * Break the blocks of {@code step} that are still solid, one per call: stand still,
	 * aim, keep destroying. Returns false once the step is clear and can be walked into.
	 * A finished dig drops the path so the next tick plans again from the opened terrain.
	 */
	/**
	 * F-183: Bruecke ueber Wasser oder Abgrund — setzt den im Pfad geplanten
	 * Stuetzblock unter die naechste Zelle. Wie bei /place: zwei Ticks schleichen,
	 * dann mit einem echten Auflageblock-Klick (supportHit) setzen und CONFIRM_TICKS
	 * spaeter pruefen, ob der Block noch steht. Erst danach geht der Pfad weiter.
	 */
	private static int bridgeStage; // 0 = schleichen, 1 = Klick, 2 = warten/pruefen
	private static int bridgeStageTicks;

	private static boolean bridgeStep(Minecraft client, LocalPlayer player, Pathfinder.Step step) {
		if (!step.needsPlace() || client.level == null) return false;
		BlockPos target = null;
		for (BlockPos candidate : step.place()) {
			if (client.level.getBlockState(candidate).getCollisionShape(client.level, candidate).isEmpty()) {
				target = candidate;
				break;
			}
		}
		if (target == null) {
			if (bridgeTarget != null) {
				Terrain.protect(bridgeTarget);
			}
			keyShift.setDown(false);
			bridgeTarget = null;
			bridgeTicks = 0;
			bridgeStage = 0;
			bridgeStageTicks = 0;
			return false;
		}
		if (!target.equals(bridgeTarget)) {
			bridgeTarget = target;
			bridgeTicks = 0;
			bridgeStage = 0;
			bridgeStageTicks = 0;
		}
		releaseKeys(client);
		String item = Terrain.bridgeItem(player);
		if (item == null) {
			keyShift.setDown(false);
			giveUpPath(client, "keine Baubloecke fuer Bruecke bei " + coords(target));
			return true;
		}
		if (!"selected".equals(selectHotbar(client, item))) {
			moveToHotbar(item, -1);
			bridgeTicks++;
			lastDetail = "hole " + item + " fuer Bruecke";
			if (bridgeTicks > 60) {
				giveUpPath(client, "Baublock nicht in der Hotbar");
			}
			return true;
		}
		bridgeTicks++;
		if (bridgeTicks > 160) {
			keyShift.setDown(false);
			giveUpPath(client, "Bruecke bei " + coords(target) + " nicht gesetzt");
			return true;
		}
		if (bridgeStage == 0) {
			keyShift.setDown(true);
			lastDetail = "setze Bruecke bei " + coords(target);
			if (++bridgeStageTicks >= SNEAK_TICKS) {
				bridgeStage = 1;
				bridgeStageTicks = 0;
			}
			return true;
		}
		if (bridgeStage == 1) {
			keyShift.setDown(false);
			BlockHitResult hit = supportHit(client.level, target, Vec3.atCenterOf(target));
			if (hit == null) {
				giveUpPath(client, "kein Auflageblock fuer Bruecke bei " + coords(target));
				return true;
			}
			lookAt(player, Vec3.atCenterOf(target));
			client.gameMode.useItemOn(player, InteractionHand.MAIN_HAND, hit);
			lastDetail = "setze Bruecke bei " + coords(target);
			bridgeStage = 2;
			bridgeStageTicks = 0;
			return true;
		}
		// Stage 2: nach CONFIRM_TICKS pruefen, ob der Server den Block behaelt.
		if (++bridgeStageTicks >= CONFIRM_TICKS) {
			if (!client.level.getBlockState(target).getCollisionShape(client.level, target).isEmpty()) {
				Terrain.protect(target);
				lastDetail = "Bruecke gesetzt bei " + coords(target);
				bridgeTarget = null;
				bridgeTicks = 0;
				bridgeStage = 0;
				bridgeStageTicks = 0;
				return false;
			}
			bridgeStage = 0;
			bridgeStageTicks = 0;
			bridgeTicks += 10; // neuer Versuch erst nach kurzer Pause
		}
		return true;
	}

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
		equipBestTool(client, player, client.level.getBlockState(block));
		lookAt(player, Vec3.atCenterOf(block));
		client.gameMode.continueDestroyBlock(block, Direction.UP);
		lastDetail = "digging " + coords(block);
		return true;
	}

	/**
	 * A closed wooden door on the way gets a real right-click (F-021). Without this the
	 * walker plans through the door node but collides with it, and after the built-block
	 * ban the house has no other entrance at all.
	 */
	private static void openDoorOnPath(Minecraft client, LocalPlayer player, BlockPos waypoint) {
		if (client.level == null) return;
		for (BlockPos cell : java.util.List.of(waypoint, waypoint.above())) {
			BlockState state = client.level.getBlockState(cell);
			if (!state.is(net.minecraft.tags.BlockTags.DOORS)) continue;
			if (state.hasProperty(net.minecraft.world.level.block.state.properties.BlockStateProperties.OPEN)
				&& state.getValue(net.minecraft.world.level.block.state.properties.BlockStateProperties.OPEN)) {
				continue;
			}
			if (cell.getX() == player.blockPosition().getX()
				&& cell.getY() == player.blockPosition().getY()
				&& cell.getZ() == player.blockPosition().getZ()) {
				continue;
			}
			keyShift.setDown(false);
			releaseKeys(client);
			lookAt(player, Vec3.atCenterOf(cell));
			BlockHitResult hit = new BlockHitResult(Vec3.atCenterOf(cell), Direction.UP, cell, false);
			client.gameMode.useItemOn(player, InteractionHand.MAIN_HAND, hit);
			lastDetail = "opening door at " + coords(cell);
		}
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
		bridgeTarget = null;
		bridgeTicks = 0;
		bridgeStage = 0;
		bridgeStageTicks = 0;
		digGuard.reset();
	}

	/** Drop every movement, mine and place task (not the dig in progress: see {@link #abortDig}). */
	private static void clearTasks() {
		strafeTicks = 0;
		strafeAttempts = 0;
		walkTarget = null;
		mineTarget = null;
		placeTarget = null;
		pendingMine = null;
		pendingPlace = null;
		resetMineAndPlace();
		goal = null;
		path = null;
		bridgeTarget = null;
		bridgeTicks = 0;
		bridgeStage = 0;
		bridgeStageTicks = 0;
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
		placeStepTicks = 0;
		placeCheck = null;
		placeCheckTicks = 0;
		placeWrongPos = null;
		placeWrongBlock = null;
		placeWrongId = "";
		placeCleanupTicks = 0;
		placeCleanupAirTicks = 0;
		placeCollecting = false;
		placeCleanupActive = false;
		if (keyShift != null) {
			keyShift.setDown(false);
		}
	}

	/**
	 * True if {@code cell} is one of the block cells the player's body fills (F-036).
	 * <p>{@link AABB#intersects} misses a box that ends exactly on a block border (pos z = -486.30
	 * with width 0.6 ends at -486.00), which let /place set a block into the own head cell. Flooring
	 * both corners makes that touch count; the over-approximation is at most 1e-7 of a block.
	 */
	private static boolean occupiesCell(LocalPlayer player, BlockPos cell) {
		AABB box = player.getBoundingBox();
		int minX = (int) Math.floor(box.minX);
		int maxX = (int) Math.floor(box.maxX);
		int minY = (int) Math.floor(box.minY);
		int maxY = (int) Math.floor(box.maxY);
		int minZ = (int) Math.floor(box.minZ);
		int maxZ = (int) Math.floor(box.maxZ);
		return cell.getX() >= minX && cell.getX() <= maxX
			&& cell.getY() >= minY && cell.getY() <= maxY
			&& cell.getZ() >= minZ && cell.getZ() <= maxZ;
	}

	/** How many items of {@code block} the player carries; used to prove a cleanup drop arrived. */
	private static int carriedCount(LocalPlayer player, Block block) {
		if (player == null || block == null) {
			return 0;
		}
		int carried = 0;
		var inventory = player.getInventory();
		for (int slot = 0; slot < inventory.getContainerSize(); slot++) {
			ItemStack stack = inventory.getItem(slot);
			if (stack.is(block.asItem())) {
				carried += stack.getCount();
			}
		}
		return carried;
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
		// F-184: Item liegt im Rucksack — wie ein Spieler in die Hotbar ziehen.
		for (int slot = HOTBAR_SIZE; slot < 36; slot++) {
			ItemStack stack = player.getInventory().getItem(slot);
			if (!stack.isEmpty() && BuiltInRegistries.ITEM.getKey(stack.getItem()).toString().equals(wanted)) {
				String moved = moveToHotbar(wanted, -1);
				return moved.contains("\"ok\":true") ? "selected" : "failed to select item: " + moved;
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

	/**
	 * Placement needs a solid support to click on. Pillar placement clicks the block
	 * below (face UP). For a flat roof that block is AIR under the inner cells, so a
	 * player clicks the neighbouring block instead — same click, different face.
	 * Returns the hit to send for {@code target}; the block below wins when solid.
	 */
	private static BlockHitResult supportHit(Level level, BlockPos target, Vec3 center) {
		BlockPos below = target.below();
		if (level != null && !level.getBlockState(below).canBeReplaced()) {
			return new BlockHitResult(center, Direction.UP, below, false);
		}
		if (level != null) {
			for (Direction d : new Direction[]{Direction.NORTH, Direction.SOUTH, Direction.WEST, Direction.EAST, Direction.UP}) {
				BlockPos n = target.relative(d);
				if (!level.getBlockState(n).canBeReplaced()) {
					return new BlockHitResult(center, d.getOpposite(), n, false);
				}
			}
			// F-108: keine feste Zelle zum Klicken — NICHT die ersetzbare Zelle unter dem Ziel
			// anvisieren. Vanilla ersetzt eine ersetzbare Klickzelle selbst, d. h. der Block
			// landet eine Ebene tiefer als beauftragt (13.12. 01:34 live: Ziel -37/75/-16,
			// y74 = air -> Block auf y74, Antwort ok:false).
			return null;
		}
		// Nothing to click and no level: keep the old behaviour so the error message stays honest.
		return new BlockHitResult(center, Direction.UP, below, false);
	}

	/** Straight steering towards {@link #walkTarget}; used by /move and the step-aside in /place. */
	private static void steerWalk(Minecraft client, LocalPlayer player) {
		if (walkTarget == null) {
			return;
		}
		if (hazardAhead(client, player, walkTarget)) {
			releaseKeys(client);
			walkTarget = null;
			lastDetail = "Halt: Abgrund, Wasser oder Lava voraus";
			return;
		}
		Vec3 delta = walkTarget.subtract(player.position());
		double horizontal = Math.sqrt(delta.x * delta.x + delta.z * delta.z);
		double vertical = Math.abs(delta.y);
		if (horizontal < 1.2 && vertical > 0.5 && !player.isInWater()) {
			// F-135: /move lief geradeaus und meldete "arrived", sobald nur die
			// Horizontale stimmte — live stand der Bot 4 Bloecke ueber der
			// Standzelle im Schacht (14:41) und der Schacht kam nicht weiter.
			// Ziel auf anderer Ebene: der A*-Pfad kann Treppen/Absaetze, gerade
			// Steuerung nicht. Also an den Planer uebergeben statt zu luegen.
			releaseKeys(client);
			BlockPos asGoal = BlockPos.containing(walkTarget.x, walkTarget.y, walkTarget.z);
			walkTarget = null;
			goal = asGoal;
			path = null;
			lastDetail = "move: Ziel auf anderer Hoehe (" + coords(asGoal) + ") — Pfad statt gerade";
		} else if (horizontal < 1.2 && player.onGround() && vertical <= 0.5) {
			// "Angekommen" heisst: auf dem Boden und auf der Zielhoehe. Vorher galt
			// auch ein Schwimmer im Wasser 0.9 hoeher schon als angekommen (Sumpf-
			// Oszillation: arrived -> Sprung ins Wasser -> raus zu -> arrived ...).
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
	private static String scan(String blockId, int radius, int limit, Integer y0, Integer y1) {
		Minecraft c = client();
		if (c.player == null || c.level == null) return "{\"ok\":false,\"detail\":\"no world\"}";
		BlockPos center = c.player.blockPosition();
		int fromY = y0 != null ? y0 : center.getY() - 8;
		int toY = y1 != null ? y1 : center.getY() + 8;
		if (fromY > toY) { int t = fromY; fromY = toY; toY = t; }
		java.util.List<BlockPos> found = new java.util.ArrayList<>();
		for (BlockPos pos : BlockPos.betweenClosed(center.offset(-radius, 0, -radius), center.offset(radius, 0, radius))) {
			for (int y = fromY; y <= toY; y++) {
				BlockPos p = new BlockPos(pos.getX(), y, pos.getZ());
				BlockState state = c.level.getBlockState(p);
				if (!state.isAir() && BuiltInRegistries.BLOCK.getKey(state.getBlock()).toString().equals(blockId)) {
					found.add(p);
				}
			}
		}
		found.sort(java.util.Comparator.comparingDouble(pos -> pos.distSqr(center)));
		StringBuilder sb = new StringBuilder("{\"ok\":true,\"block\":\"" + blockId + "\",\"count\":" + found.size()
				// F-104: unquoted range (`"y":73..89`) was invalid JSON — every urllib client failed to parse /scan.
				+ ",\"y\":[" + fromY + "," + toY + "],\"yRange\":\"" + fromY + ".." + toY + "\",\"radius\":" + radius + ",\"pos\":[");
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

	/**
	 * 3D-Ausschnitt für die Bauabnahme: jede Zelle ein Block, Palette als Namensliste.
	 * Ein Haus ist 7x4x7 = 196 Zellen; das ist ein einziger Aufruf statt hunderter
	 * RCON-Proben und damit ein Prüfschritt, den jeder Baulauf leisten kann.
	 */
	private static String box(int x0, int y0, int z0, int w, int h, int d) {
		Minecraft c = client();
		if (c.player == null || c.level == null) return "{\"ok\":false,\"detail\":\"no world\"}";
		Level level = c.level;
		Map<String, Integer> palette = new java.util.LinkedHashMap<>();
		palette.put("minecraft:air", 0);
		StringBuilder grid = new StringBuilder("[");
		for (int dy = 0; dy < h; dy++) {
			if (dy > 0) grid.append(',');
			grid.append('[');
			for (int dz = 0; dz < d; dz++) {
				if (dz > 0) grid.append(',');
				grid.append('[');
				for (int dx = 0; dx < w; dx++) {
					BlockPos pos = new BlockPos(x0 + dx, y0 + dy, z0 + dz);
					String id = "minecraft:air";
					if (level.isLoaded(pos)) {
						id = BuiltInRegistries.BLOCK.getKey(level.getBlockState(pos).getBlock()).toString();
					}
					int idx = palette.computeIfAbsent(id, key -> palette.size());
					if (dx > 0) grid.append(',');
					grid.append(idx);
				}
				grid.append(']');
			}
			grid.append(']');
		}
		grid.append(']');
		StringBuilder names = new StringBuilder("[");
		for (String id : palette.keySet()) {
			if (names.length() > 1) names.append(',');
			names.append('"').append(id).append('"');
		}
		names.append(']');
		return "{\"ok\":true,\"x0\":" + x0 + ",\"y0\":" + y0 + ",\"z0\":" + z0
			+ ",\"w\":" + w + ",\"h\":" + h + ",\"d\":" + d
			+ ",\"palette\":" + names + ",\"grid\":" + grid + "}";
	}

	/**
	 * Top-down map: one column per (x,z), the highest block that is not air and not a
	 * replaceable plant (grass, flowers, snow layer). Water counts — a pond should be
	 * visible. Runs in a few milliseconds because the blocks come from the loaded
	 * client chunks instead of thousands of RCON probes.
	 */
	private static String map(int x0, int z0, int w, int h, int yTop, int yBottom, boolean canopy) {
		Minecraft c = client();
		if (c.player == null || c.level == null) return "{\"ok\":false,\"detail\":\"no world\"}";
		Level level = c.level;
		Map<String, Integer> palette = new java.util.LinkedHashMap<>();
		StringBuilder grid = new StringBuilder("[");
		StringBuilder heights = new StringBuilder("[");
		for (int dz = 0; dz < h; dz++) {
			if (dz > 0) { grid.append(','); heights.append(','); }
			grid.append('[');
			heights.append('[');
			for (int dx = 0; dx < w; dx++) {
				int x = x0 + dx;
				int z = z0 + dz;
				int foundY = -1;
				String foundId = null;
				for (int y = yTop; y >= yBottom; y--) {
					BlockPos pos = new BlockPos(x, y, z);
					if (!level.isLoaded(pos)) continue;
					BlockState state = level.getBlockState(pos);
					if (state.isAir()) continue;
					if (state.getFluidState().isEmpty() && state.canBeReplaced()) continue;
					// Ohne canopy=1 bleibt das Blätterdach weg: sonst ist die Karte nur Wald
					// und das Haus darunter unsichtbar.
					if (!canopy && state.is(net.minecraft.tags.BlockTags.LEAVES)) continue;
					foundY = y;
					foundId = BuiltInRegistries.BLOCK.getKey(state.getBlock()).toString();
					break;
				}
				int idx = foundId == null ? -1 : palette.computeIfAbsent(foundId, key -> palette.size());
				if (dx > 0) { grid.append(','); heights.append(','); }
				grid.append(idx);
				heights.append(foundY);
			}
			grid.append(']');
			heights.append(']');
		}
		grid.append(']');
		heights.append(']');
		StringBuilder names = new StringBuilder("[");
		for (String id : palette.keySet()) {
			if (names.length() > 1) names.append(',');
			names.append('"').append(id).append('"');
		}
		names.append(']');
		Vec3 p = c.player.position();
		return "{\"ok\":true,\"x0\":" + x0 + ",\"z0\":" + z0 + ",\"w\":" + w + ",\"h\":" + h
			+ ",\"ytop\":" + yTop + ",\"ybot\":" + yBottom + ",\"canopy\":" + canopy
			+ ",\"palette\":" + names + ",\"grid\":" + grid + ",\"y\":" + heights
			+ ",\"player\":{\"x\":" + String.format("%.2f", p.x) + ",\"y\":" + String.format("%.2f", p.y)
			+ ",\"z\":" + String.format("%.2f", p.z) + ",\"yaw\":" + String.format("%.1f", c.player.getYRot()) + "}"
			+ ",\"dimension\":\"" + level.dimension().identifier() + "\"}";
	}

	/** Position eines anderen Spielers (fuer "komm her" / "folge mir"). */
	private static String playerPos(String name) {
		Minecraft client = Minecraft.getInstance();
		if (client.level == null) return "{\"ok\":false,\"detail\":\"keine Welt\"}";
		for (net.minecraft.client.player.AbstractClientPlayer other : client.level.players()) {
			if (name.isEmpty() || other.getScoreboardName().equalsIgnoreCase(name)) {
				return "{\"ok\":true,\"name\":\"" + jsonEscape(other.getScoreboardName()) + "\","
					+ "\"pos\":[" + String.format("%.2f,%.2f,%.2f", other.getX(), other.getY(), other.getZ()) + "]}";
			}
		}
		return "{\"ok\":false,\"detail\":\"Spieler nicht in Sicht\"}";
	}

	/** Ringpuffer der letzten Chat-Zeilen (max. 100). */
	private static void rememberChat(String from, String text) {
		synchronized (CHAT_INBOX) {
			CHAT_INBOX.addLast(new String[]{String.valueOf(++chatSeq), from, text,
				String.valueOf(System.currentTimeMillis() / 1000)});
			while (CHAT_INBOX.size() > 100) CHAT_INBOX.removeFirst();
		}
	}

	private static String chatInbox(long since) {
		StringBuilder sb = new StringBuilder("{\"ok\":true,\"next\":" + chatSeq + ",\"messages\":[");
		boolean first = true;
		synchronized (CHAT_INBOX) {
			for (String[] entry : CHAT_INBOX) {
				if (Long.parseLong(entry[0]) <= since) continue;
				if (!first) sb.append(',');
				first = false;
				sb.append("{\"id\":").append(entry[0])
					.append(",\"from\":\"").append(jsonEscape(entry[1])).append("\"")
					.append(",\"text\":\"").append(jsonEscape(entry[2])).append("\"")
					.append(",\"t\":").append(entry[3]).append('}');
			}
		}
		sb.append("]}");
		return sb.toString();
	}

	private static String jsonEscape(String value) {
		return value.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", " ");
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
				+ "\"health\":%.1f,\"food\":%d,\"dimension\":\"%s\",\"onGround\":%s,\"path\":%d,"
				+ "\"screen\":\"%s\",\"detail\":\"%s\"}",
			player.getScoreboardName(), player.getX(), player.getY(), player.getZ(),
			player.getYRot(), player.getXRot(), player.getHealth(), player.getFoodData().getFoodLevel(),
			dimension, player.onGround(), path == null ? 0 : path.size(),
			client.gui.screen() == null ? "" : client.gui.screen().getClass().getSimpleName(),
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
