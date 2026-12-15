package gg.kai.aibrain.bot.tasks;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import net.minecraft.core.BlockPos;
import net.minecraft.tags.BlockTags;
import net.minecraft.tags.ItemTags;
import net.minecraft.world.item.ItemStack;
import net.minecraft.tags.TagKey;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.function.Predicate;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.InventoryTools;
import gg.kai.aibrain.bot.Navigator;
import gg.kai.aibrain.memory.GuideStore;
import gg.kai.aibrain.skill.TreeFeller;
import gg.kai.aibrain.util.BlockScan;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.Item;
import net.minecraft.world.phys.Vec3;

/**
 * Deterministic macro skill "get N more logs" (TOK-2 step 2).
 *
 * <p>No LLM in the execution: find a natural tree (persistent=false leaves), fell
 * every log bottom-up, collect the drops, repeat until the inventory holds
 * {@code have_before + count} logs. The goal is absolute, so an interruption can
 * re-plan instead of restarting.</p>
 *
 * <p>Honest reporting: logs the bot cannot reach stay standing and are counted in
 * {@code floating_logs_left}; {@code gained} is always the inventory difference.</p>
 */
public final class GatherWoodTask implements BotTask {
	private static final int[] RADII = {32, 64, 96};
	private static final int CANDIDATES = 5;
	/** A pillar of at most this many blocks is worth building for one tree. */
	static final int MAX_COLUMN = 24;
	/**
	 * Blocks a player would use to pillar up. Deliberately worthless material:
	 * dirt, gravel, granite, cobblestone. Sand is left out because it falls.
	 */
	private static final String[] FILLERS = {
		"minecraft:dirt", "minecraft:coarse_dirt", "minecraft:gravel", "minecraft:cobblestone",
		"minecraft:cobbled_deepslate", "minecraft:granite", "minecraft:andesite", "minecraft:diorite",
		"minecraft:netherrack", "minecraft:stone",
	};

	private final int count;
	private final int startRadius;
	private final Predicate<ItemStack> itemFilter;
	/** Exact log block when the order named one (BOT-12 AC4: "10 spruce"); null = any log. */
	private final String exactLogId;
	private final Block exactBlock;
	/** Guide hits of the knowledge stage (BOT-12 AC4, Stufe 4): what the library knew. */
	private final List<String> guideHits = new ArrayList<>();
	/** Ladder strategies the forest travel actually used, in order. */
	private final java.util.LinkedHashSet<String> travelStrategies = new java.util.LinkedHashSet<>();
	private boolean knowledgeDone;
	private String biomeTagUsed = "is_forest";
	private final Set<BlockPos> tried = new HashSet<>();
	/** Logs a pillar could not reach either: retried at most once. */
	private final Set<BlockPos> gaveUp = new HashSet<>();
	/** Filler blocks this skill placed and still has to remove. */
	private final List<BlockPos> column = new ArrayList<>();
	private final List<TreeReport> trees = new ArrayList<>();

	private int haveBefore = -1;
	private int interruptsAtStart = -1;
	private int target;
	private int ticks;
	private int radiusIndex;
	/** Wald-Ziel, wenn im Suchradius kein Baum steht (Wüste). */
	private BlockPos travelGoal;
	private boolean travelTried;
	private int treesFelled;
	private int treesAbandoned;
	private int mined;
	private int floating;
	private int failedBreaks;
	private int columnsBuilt;
	private int lastSeenProgress = -1;
	private int stalledTicks;
	private boolean treeRetried;
	private List<BlockPos> currentLogs = List.of();
	private BlockPos currentTree;
	private boolean sweepPending;
	private Deque<BlockPos> queue = new ArrayDeque<>();
	private BotTask child;
	private int childSince;
	private BlockPos mineTarget;
	private BlockPos climbTarget;
	/** Base cell of the pillar for {@link #climbTarget}; chosen next to, never inside, the trunk. */
	private BlockPos climbSpot;
	private BotTask walkToSpot;
	private int walkToSpotSince;
	private int walkTries;
	private int climbTicks;
	private boolean tearingDown;
	private Deque<BlockPos> tearDown = new ArrayDeque<>();
	private boolean done;
	private boolean failed;
	private String stopped;
	private String error;
	private String result;

	public GatherWoodTask(int count, int radius, String logType) {
		this.count = Math.max(1, Math.min(256, count));
		int wanted = Math.max(8, Math.min(96, radius));
		this.startRadius = wanted;
		final String fullId = logType == null || logType.isBlank() ? null
			: (logType.contains(":") ? logType : "minecraft:" + logType);
		final net.minecraft.world.item.Item exact = fullId == null ? null : resolveItem(fullId);
		this.itemFilter = exact == null ? stack -> stack.is(ItemTags.LOGS) : stack -> stack.is(exact);
		// Inventory counting (above) is not enough: the tree search must honour
		// the named log too, or "10 spruce" fells the nearest oak (AC4).
		Block resolved = exact == null ? null : BuiltInRegistries.BLOCK
			.getOptional(Identifier.parse(fullId)).orElse(null);
		this.exactBlock = resolved;
		this.exactLogId = resolved == null ? null : fullId;
	}

	private static net.minecraft.world.item.Item resolveItem(String id) {
		String full = id.contains(":") ? id : "minecraft:" + id;
		return net.minecraft.core.registries.BuiltInRegistries.ITEM
			.getOptional(net.minecraft.resources.Identifier.parse(full)).orElse(null);
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		if (haveBefore < 0) {
			haveBefore = countLogs(bot);
			interruptsAtStart = gg.kai.aibrain.bot.TaskManager.interrupts();
			target = haveBefore + count;
			radiusIndex = 0;
			while (radiusIndex < RADII.length - 1 && RADII[radiusIndex] < startRadius) {
				radiusIndex++;
			}
		}
		if (ticks > count * 2000 + 2400) {
			stop("timeout", "timeout after " + ticks + " ticks with " + countLogs(bot) + "/" + target + " logs");
			return;
		}
		int seenProgress = mined + Math.max(0, countLogs(bot) - haveBefore);
		if (seenProgress != lastSeenProgress) {
			lastSeenProgress = seenProgress;
			stalledTicks = 0;
		} else {
			stalledTicks++;
		}
		// Progress watchdog (KNOWN_ISSUES #27): an unreachable tree used to hold
		// the skill for minutes at 6/26 while it tried the same logs. After two
		// minutes without a single log in the inventory, close the tree honestly
		// and let the next one be felled.
		if (currentTree != null && stalledTicks > 20 * 150) {
			closeTree(bot, "no inventory progress for " + stalledTicks + " ticks");
			return;
		}
		// A good player does not stop halfway up a trunk: finish the tree in hand
		// (including the temporary pillar) before reporting success, even when the
		// count is already reached.
		if (countLogs(bot) >= target && child == null && queue.isEmpty() && currentTree == null
			&& climbTarget == null && !tearingDown) {
			finish(true, null);
			return;
		}

		// The pillar is part of the tree: climb first, tear it down afterwards.
		if (tearingDown) {
			tickTeardown(bot);
			return;
		}
		if (climbTarget != null) {
			tickClimb(bot);
			return;
		}

		if (child != null) {
			child.tick(bot);
			if (ticks - childSince > 20 * 60) {
				child.cancel(bot);
				child = null;
				mineTarget = null;
				failedBreaks++;
			} else if (child.isDone()) {
				boolean childFailed = child.isFailed();
				String childStatus = child.status();
				BlockPos attempted = mineTarget;
				child = null;
				mineTarget = null;
				if (sweepPending) {
					sweepPending = false;
				} else if (childFailed) {
					// One unreachable block must not abort the skill: the other logs
					// of the tree are still worth it. A log above the reachable
					// height is exactly what the pillar (step 2b) is for.
					// Two honest failure texts mean "not reachable from the
					// ground": no standing cell at all, or a cell on top of the
					// trunk that no route leads to (measured 18:21: the top layer
					// stayed standing because only "no standable spot" was
					// treated as pillar-worthy).
					boolean unreachable = attempted != null
						&& (childStatus.contains("no standable spot") || childStatus.contains("no path to"));
					boolean reachableByPillar = unreachable && !gaveUp.contains(attempted)
						&& pillarWorthTrying(bot, attempted);
					if (reachableByPillar) {
						climbTarget = attempted;
						climbSpot = null;
						climbTicks = 0;
					} else {
						String blocker = !unreachable ? null : climbBlocker(bot, attempted);
						if (blocker != null) {
							AIBrainMod.LOGGER.info("GatherWoodTask no pillar for {}: {}",
								attempted.toShortString(), blocker);
						}
						failedBreaks++;
					}
				} else {
					mined++;
				}
			}
			return;
		}

		if (!queue.isEmpty()) {
			BlockPos next = queue.poll();
			BlockState state = bot.level().getBlockState(next);
			if (!isWantedLog(state)) {
				return;
			}
			// On our own pillar the drops are collected once at the end: walking
			// to them after every log used to pull the bot back to the ground and
			// made it build a fresh column for each trunk (TOK-2 AC8).
			child = new MineBlockTask(next, column.isEmpty());
			mineTarget = next;
			childSince = ticks;
			return;
		}

		if (currentTree != null) {
			// Logs that still stand get one retry: the pillar may reach them now
			// that the trunk below is gone (KNOWN_ISSUES #27).
			List<BlockPos> remaining = standingLogs(bot, currentLogs);
			if (!remaining.isEmpty() && !treeRetried) {
				treeRetried = true;
				queue = new ArrayDeque<>(remaining);
				return;
			}
			closeTree(bot, remaining.isEmpty() ? null : "gave up on " + remaining.size() + " logs");
			return;
		}

		BlockPos tree = findTree(bot);
		if (tree == null) {
			if (radiusIndex < RADII.length - 1) {
				radiusIndex++;
				return;
			}
			// Kein Baum in Reichweite heißt nicht "es gibt keinen": 2026-12-09 stand
			// der Bot in einer Wüste und gab nach 96 Blöcken auf. Jetzt läuft er zum
			// nächsten Wald und sucht dort weiter.
			if (travelGoal == null && !travelTried) {
				travelTried = true;
				knowledgeStage(bot);
				travelGoal = biomeTarget(bot);
				if (travelGoal != null) {
					AIBrainMod.LOGGER.info("GatherWoodTask: kein Baum in {} Blöcken, laufe zum Wald bei {}",
						RADII[RADII.length - 1], travelGoal.toShortString());
				}
			}
			if (travelGoal != null) {
				double left = Math.sqrt(travelGoal.distSqr(bot.blockPosition()));
				if (left <= 48) {
					travelGoal = null;
					radiusIndex = 0;
					return;
				}
				for (int step : new int[] {96, 64, 32}) {
					BlockPos leg = legGoal(bot.level(), bot.blockPosition(), travelGoal, step);
					// BOT-12 ladder, not the plain plan: a forest over a trench or
					// ridge is a detour job, not a "no path" ending.
					Navigator.Route route = Navigator.findPersistentWalkRoute(bot.level(), bot,
							bot.blockPosition(), leg);
					if (route != null && !route.steps().isEmpty()) {
						travelStrategies.addAll(route.strategies());
						child = WalkTask.route(route.steps(), route.leg());
						childSince = ticks;
						return;
					}
				}
				stop("blocked", "Wald (" + biomeTagUsed + ") bei " + travelGoal.toShortString()
						+ " nach Leiter " + travelStrategies + " nicht erreichbar von "
						+ bot.blockPosition().toShortString() + "; scanned radii " + scannedRadii()
						+ ", guide hits " + guideHits);
				return;
			}
			stop("blocked", "no natural tree within " + RADII[RADII.length - 1] + " blocks of "
				+ bot.blockPosition().toShortString() + "; scanned radii " + scannedRadii()
					+ ", guide hits " + guideHits + ", biome search (" + biomeTagUsed
					+ ") found none within 3200 blocks");
			return;
		}
		tried.add(tree);
		currentTree = tree;
		treeRetried = false;
		List<BlockPos> logs = TreeFeller.collect(TreeFeller.of(bot.level()), tree, this::isWantedLogId);
		if (logs.isEmpty()) {
			currentTree = null;
			return;
		}
		currentLogs = logs;
		queue = new ArrayDeque<>(logs);
	}


	/**
	 * BOT-12 AC4 Wissensstufe: ask the guide library where this wood lives
	 * before travelling. The hits are recorded in the result JSON — an honest
	 * record of what the library knew, even when the biome search below is
	 * what actually finds the forest.
	 */
	private void knowledgeStage(AIBrainPlayer bot) {
		if (knowledgeDone) {
			return;
		}
		knowledgeDone = true;
		String wood = exactLogId == null ? "wood"
				: exactLogId.replace("minecraft:", "").replace("_log", "").replace("_wood", "");
		String query = wood + " wood forest";
		try {
			for (GuideStore.Guide guide : GuideStore.search(query, null, 3)) {
				guideHits.add(guide.id());
			}
		} catch (RuntimeException error) {
			AIBrainMod.LOGGER.warn("GatherWoodTask guide search failed: {}", error.getMessage());
		}
		AIBrainMod.LOGGER.info("GatherWoodTask knowledge stage: query '{}' -> guide hits {}, biome tag {}",
				query, guideHits, biomeTagNameFor(exactLogId));
	}

	/** Biome the wanted log grows in; spruce -> taiga, jungle -> jungle, else any forest. */
	private BlockPos biomeTarget(AIBrainPlayer bot) {
		biomeTagUsed = biomeTagNameFor(exactLogId);
		BlockPos found = findBiome(bot, biomeTagFor(exactLogId));
		if (found == null && !"is_forest".equals(biomeTagUsed)) {
			found = findBiome(bot, net.minecraft.tags.BiomeTags.IS_FOREST);
			biomeTagUsed = "is_forest (fallback)";
		}
		return found;
	}

	/** Nächster Wald über den Weltgenerator; null, wenn keiner in 3200 Blöcken liegt. */
	private static BlockPos findBiome(AIBrainPlayer bot, TagKey<Biome> tag) {
		net.minecraft.server.level.ServerLevel level = bot.level();
		try {
			com.mojang.datafixers.util.Pair<BlockPos,
				net.minecraft.core.Holder<net.minecraft.world.level.biome.Biome>> found =
				level.getChunkSource().getGenerator().getBiomeSource().findClosestBiome3d(
					bot.blockPosition(), 3200, 32, 64,
					holder -> holder.is(tag),
					level.getChunkSource().randomState(), level);
			return found == null ? null : found.getFirst();
		} catch (RuntimeException error) {
			AIBrainMod.LOGGER.warn("GatherWoodTask: Waldsuche fehlgeschlagen: {}", error.getMessage());
			return null;
		}
	}

	static String biomeTagNameFor(String exactLogId) {
		if (exactLogId != null && exactLogId.contains("spruce")) {
			return "is_taiga";
		}
		if (exactLogId != null && exactLogId.contains("jungle")) {
			return "is_jungle";
		}
		return "is_forest";
	}

	private static TagKey<Biome> biomeTagFor(String exactLogId) {
		return switch (biomeTagNameFor(exactLogId)) {
			case "is_taiga" -> net.minecraft.tags.BiomeTags.IS_TAIGA;
			case "is_jungle" -> net.minecraft.tags.BiomeTags.IS_JUNGLE;
			default -> net.minecraft.tags.BiomeTags.IS_FOREST;
		};
	}

	private String scannedRadii() {
		StringBuilder out = new StringBuilder("[");
		for (int i = 0; i <= radiusIndex && i < RADII.length; i++) {
			out.append(i == 0 ? "" : ", ").append(RADII[i]);
		}
		return out.append(']').toString();
	}

	/** Zwischenziel höchstens {@code step} Blöcke in Richtung {@code target}, auf festen Boden gesetzt. */
	private static BlockPos legGoal(net.minecraft.server.level.ServerLevel level, BlockPos from,
			BlockPos target, int step) {
		double dx = target.getX() - from.getX();
		double dz = target.getZ() - from.getZ();
		double len = Math.sqrt(dx * dx + dz * dz);
		int x = len <= step ? target.getX() : (int) Math.round(from.getX() + dx / len * step);
		int z = len <= step ? target.getZ() : (int) Math.round(from.getZ() + dz / len * step);
		// F-184: echte Säulen-Suche statt Offsets um die geratene Biom-Y (±24
		// passte nicht auf natürliches Gelände). Fenster nur als grobe Klammer;
		// Blätter/Stämme sind kein Boden (sonst landet das Ziel im Blätterdach),
		// Wasser/Gefahr an Füßen oder Kopf sperrt die Zelle.
		gg.kai.aibrain.bot.NavTerrain terrain = gg.kai.aibrain.bot.NavTerrain.of(level, null);
		Predicate<BlockPos> ground = pos -> terrain.solid(pos)
				&& !level.getBlockState(pos).is(BlockTags.LEAVES)
				&& !level.getBlockState(pos).is(BlockTags.LOGS);
		Predicate<BlockPos> blocked = pos -> terrain.water(pos) || terrain.dangerous(pos);
		int lo = Math.max(target.getY() - 64, level.getMinY() + 1);
		int hi = Math.min(target.getY() + 32, level.getMaxY() - 2);
		for (BlockPos column : legColumns(x, z, 3)) {
			// Kein isLoaded-Guard: Etappenziele liegen regelmäßig in noch
			// ungeladenen Chunks (Arena-Rand, 2026-12-15 live belegt) — die
			// Säulen-Suche lädt/generiert sie wie der Navigator selbst.
			BlockPos stand = standInColumn(column.getX(), column.getZ(), lo, hi,
					terrain::passable, ground, blocked);
			if (stand != null) {
				return stand;
			}
		}
		return new BlockPos(x, target.getY(), z);
	}

	/** Säulen um (x,z) im Radius, nächste zuerst (die Etappen-Säule selbst zuerst). */
	static List<BlockPos> legColumns(int x, int z, int radius) {
		List<BlockPos> columns = new ArrayList<>();
		for (int dz = -radius; dz <= radius; dz++) {
			for (int dx = -radius; dx <= radius; dx++) {
				columns.add(new BlockPos(x + dx, 0, z + dz));
			}
		}
		columns.sort((a, b) -> {
			int da = (a.getX() - x) * (a.getX() - x) + (a.getZ() - z) * (a.getZ() - z);
			int db = (b.getX() - x) * (b.getX() - x) + (b.getZ() - z) * (b.getZ() - z);
			int byDist = Integer.compare(da, db);
			if (byDist != 0) {
				return byDist;
			}
			int byDx = Integer.compare(a.getX(), b.getX());
			return byDx != 0 ? byDx : Integer.compare(a.getZ(), b.getZ());
		});
		return columns;
	}

	/**
	 * Höchste Standzelle der Säule (x,z) in [lo,hi]: frei an Füßen+Kopf, kein
	 * Wasser/Gefahr dort, Boden {@code ground} darunter. Null, wenn keine.
	 * Die Prädikate halten den Kern ohne ServerLevel testbar (F-184).
	 */
	static BlockPos standInColumn(int x, int z, int lo, int hi, Predicate<BlockPos> passable,
			Predicate<BlockPos> ground, Predicate<BlockPos> blocked) {
		for (int y = hi; y >= lo; y--) {
			BlockPos feet = new BlockPos(x, y, z);
			if (passable.test(feet) && passable.test(feet.above())
					&& !blocked.test(feet) && !blocked.test(feet.above())
					&& ground.test(feet.below())) {
				return feet;
			}
		}
		return null;
	}

	/** Logs of the tree that are still standing — the honest "floating" number. */
	private static int countLogsLeft(AIBrainPlayer bot, List<BlockPos> logs) {
		return standingLogs(bot, logs).size();
	}

	private static List<BlockPos> standingLogs(AIBrainPlayer bot, List<BlockPos> logs) {
		List<BlockPos> left = new ArrayList<>();
		for (BlockPos pos : logs) {
			if (bot.level().getBlockState(pos).is(BlockTags.LOGS)) {
				left.add(pos);
			}
		}
		return left;
	}

	/**
	 * Ends the tree in hand: one honest entry in the report, the rest counted as
	 * floating logs, then the pillar is torn down and the drops are collected.
	 * A tree only counts as felled when no log of it is left standing.
	 */
	private void closeTree(AIBrainPlayer bot, String reason) {
		if (child != null) {
			child.cancel(bot);
			child = null;
		}
		queue.clear();
		climbTarget = null;
		climbSpot = null;
		walkToSpot = null;
		climbTicks = 0;
		int left = countLogsLeft(bot, currentLogs);
		if (left == 0) {
			treesFelled++;
		} else {
			treesAbandoned++;
		}
		floating += left;
		trees.add(new TreeReport(currentTree, currentLogs.size(), left));
		if (reason != null) {
			AIBrainMod.LOGGER.info("GatherWoodTask {} at {}: {}", reason, currentTree.toShortString(), left + " logs left");
		}
		currentTree = null;
		currentLogs = List.of();
		sweepPending = true;
		if (!column.isEmpty()) {
			startTeardown();
			return;
		}
		child = new CollectItemsTask(6);
		childSince = ticks;
	}

	// --- pillar from filler material (TOK-2 step 2b) -------------------------

	/**
	 * Geometry of the pillar: it starts at a free cell, so the log must lie above
	 * that cell and at most three blocks away horizontally. Pure, unit-tested.
	 */
	static boolean columnCanReach(BlockPos base, BlockPos log) {
		return log.getY() > base.getY()
			&& Math.abs(log.getX() - base.getX()) <= 3
			&& Math.abs(log.getZ() - base.getZ()) <= 3;
	}

	/**
	 * True when a pillar is worth trying at all, regardless of the cell the bot
	 * currently stands in: the log must be above it nearby, filler in the pack,
	 * and the column limit not exhausted. The actual spot is chosen in
	 * {@link #choosePillarSpot}; measured 2026-12-08, a bot inside the hollowed
	 * trunk has no headroom there but two blocks to the side it does.
	 */
	boolean pillarWorthTrying(AIBrainPlayer bot, BlockPos log) {
		BlockPos feet = bot.blockPosition();
		return columnCanReach(feet, log)
			&& column.size() + 1 < MAX_COLUMN
			&& fillerItem(bot) != null;
	}

	/** Reason a pillar cannot start at {@code base} for {@code log}; null when it can. */
	static String climbBlockerAt(net.minecraft.world.level.Level level, BlockPos base, BlockPos log,
		boolean fillerAvailable, int columnLength) {
		if (!columnCanReach(base, log)) {
			return "log is not above the bot within 3 blocks";
		}
		if (columnLength + 1 >= MAX_COLUMN) {
			return "column limit reached";
		}
		if (!fillerAvailable) {
			return "no filler block in the inventory";
		}
		if (!BotActions.isPassable(level, base)) {
			return "no room at " + base.toShortString();
		}
		if (!BotActions.isPassable(level, base.above())) {
			return "no headroom at " + base.above().toShortString();
		}
		if (!BotActions.isPassable(level, base.above(2))) {
			return "no headroom above " + base.above(2).toShortString();
		}
		return null;
	}

	/** Same, for a log the bot could not reach from where it stands. */
	String climbBlocker(AIBrainPlayer bot, BlockPos log) {
		return climbBlockerAt(bot.level(), bot.blockPosition(), log, fillerItem(bot) != null, column.size());
	}

	/**
	 * The cell the pillar starts in: the bot's own cell when it has headroom,
	 * else a free neighbour within two blocks of the bot, at most three from the
	 * log, with solid ground and a walkable route. Null means "no pillar today",
	 * reported honestly instead of mining into the trunk and standing stuck.
	 */
	BlockPos choosePillarSpot(AIBrainPlayer bot, BlockPos log) {
		BlockPos feet = bot.blockPosition();
		boolean filler = fillerItem(bot) != null;
		List<BlockPos> candidates = new ArrayList<>();
		candidates.add(feet);
		for (int r = 1; r <= 2; r++) {
			for (int dx = -r; dx <= r; dx++) {
				for (int dz = -r; dz <= r; dz++) {
					if (Math.max(Math.abs(dx), Math.abs(dz)) != r) {
						continue;
					}
					candidates.add(feet.offset(dx, 0, dz));
				}
			}
		}
		for (BlockPos cell : candidates) {
			if (climbBlockerAt(bot.level(), cell, log, filler, column.size()) != null) {
				continue;
			}
			if (!cell.equals(feet)) {
				// The pillar has to stand on something and be walkable; a cell in
				// mid-air or behind a wall would trade one stuck spot for another.
				if (BotActions.isPassable(bot.level(), cell.below())) {
					continue;
				}
				if (Navigator.findWalkRoute(bot.level(), bot, feet, cell) == null) {
					continue;
				}
			}
			return cell;
		}
		return null;
	}

	/** Cheapest filler the bot actually carries; null means "no pillar today". */
	static Item fillerItem(AIBrainPlayer bot) {
		for (String id : FILLERS) {
			Item item = BuiltInRegistries.ITEM.getOptional(Identifier.parse(id)).orElse(null);
			if (item != null && InventoryTools.count(bot, item) > 0) {
				return item;
			}
		}
		return null;
	}

	/**
	 * One pillar block per tick: jump off the ground and place the filler into the
	 * cell the feet just left — the same motion a player uses to pillar up. The
	 * jump is kinematic like every other move of this body, so both happen in one
	 * tick; otherwise gravity pulls the bot back into the target cell and vanilla
	 * refuses to place a block inside the player.
	 */
	private void tickClimb(AIBrainPlayer bot) {
		if (!column.isEmpty()) {
			// Already standing on the column: the next block goes under the feet.
			// Walking back to the base cell would make WalkTask dig the block we
			// just placed (measured 16:10: same cell filled 23 times, column
			// never grew, "column limit reached").
			climbSpot = bot.blockPosition();
		}
		if (climbSpot == null) {
			climbSpot = choosePillarSpot(bot, climbTarget);
			AIBrainMod.LOGGER.info("GatherWoodTask climb {} from {}: spot={} column={}", climbTarget.toShortString(),
				bot.blockPosition().toShortString(), climbSpot == null ? "none" : climbSpot.toShortString(), column.size());
			if (climbSpot == null) {
				giveUpOnClimb("no pillar spot with headroom next to " + climbTarget.toShortString());
				return;
			}
		}
		if (walkToSpot != null) {
			walkToSpot.tick(bot);
			if (!walkToSpot.isDone()) {
				if (ticks - walkToSpotSince > 20 * 45) {
					walkToSpot.cancel(bot);
					walkToSpot = null;
					giveUpOnClimb("could not walk to pillar spot " + climbSpot.toShortString());
				}
				return;
			}
			boolean walked = !walkToSpot.isFailed();
			walkToSpot = null;
			BlockPos arrived = bot.blockPosition();
			if (walked && climbBlockerAt(bot.level(), arrived, climbTarget,
				fillerItem(bot) != null, column.size()) == null) {
				// One block off the plan is fine: what counts is a valid base cell
				// where the body actually stands (measured 16:04: the walk ended
				// at y=121 for a plan to y=120 and looped forever).
				climbSpot = arrived;
				walkTries = 0;
				return;
			}
			AIBrainMod.LOGGER.info("GatherWoodTask walk to {} ended at {} (tries {})",
				climbSpot.toShortString(), arrived.toShortString(), walkTries + 1);
			if (++walkTries >= 2) {
				giveUpOnClimb("could not stand on pillar spot " + climbSpot.toShortString());
			}
			return;
		}
		BlockPos feet = bot.blockPosition();
		if (!feet.equals(climbSpot)) {
			walkToSpot = new MoveToTask(climbSpot);
			walkToSpotSince = ticks;
			return;
		}
		if (MineBlockTask.inReachFrom(feet, climbTarget)) {
			// Back into the tree queue: the log is mined by the normal path.
			AIBrainMod.LOGGER.info("GatherWoodTask log {} reachable from {} after {} column blocks",
				climbTarget.toShortString(), feet.toShortString(), column.size());
			queue.addFirst(climbTarget);
			climbTarget = null;
			climbSpot = null;
			return;
		}
		climbTicks++;
		String blocker = climbBlockerAt(bot.level(), feet, climbTarget, fillerItem(bot) != null, column.size());
		if (climbTicks > 20 * 45 || blocker != null) {
			giveUpOnClimb(blocker == null ? "climb budget exhausted" : blocker);
			return;
		}
		Item filler = fillerItem(bot);
		if (filler == null || !InventoryTools.select(bot, filler)) {
			giveUpOnClimb("no filler block in the inventory");
			return;
		}
		double feetY = feet.getY();
		double x = bot.getX();
		double z = bot.getZ();
		bot.setPos(x, feetY + 1.05, z);
		bot.setDeltaMovement(Vec3.ZERO);
		boolean invoked = BotActions.placeBlock(bot, feet);
		if (invoked && !bot.level().getBlockState(feet).isAir()) {
			column.add(feet);
			columnsBuilt++;
			bot.setPos(x, feetY + 1.0, z);
			bot.setDeltaMovement(Vec3.ZERO);
			bot.setOnGround(true);
			bot.resetFallDistance();
			AIBrainMod.LOGGER.info("GatherWoodTask pillar block {} (column {}, feet now {})",
				feet.toShortString(), column.size(), bot.blockPosition().toShortString());
			return;
		}
		// Vanilla refused the placement: stand still again and report honestly.
		bot.setPos(x, feetY, z);
		bot.setDeltaMovement(Vec3.ZERO);
		giveUpOnClimb("vanilla refused the pillar block at " + feet.toShortString());
	}

	private void giveUpOnClimb(String why) {
		if (climbTarget != null) {
			AIBrainMod.LOGGER.info("GatherWoodTask no pillar for {}: {}", climbTarget.toShortString(), why);
			gaveUp.add(climbTarget);
			failedBreaks++;
			queue.addFirst(climbTarget);
		}
		if (walkToSpot != null) {
			// No cancel: the walk only wrote a route; dropping the reference stops it.
			walkToSpot = null;
		}
		climbTarget = null;
		climbSpot = null;
	}

	/** Removes the pillar from the top down, one block per landing. */
	private void startTeardown() {
		tearingDown = true;
		tearDown = new ArrayDeque<>();
		for (int i = column.size() - 1; i >= 0; i--) {
			tearDown.add(column.get(i));
		}
	}

	private void tickTeardown(AIBrainPlayer bot) {
		if (child != null) {
			child.tick(bot);
			if (child.isDone()) {
				child = null;
			}
			return;
		}
		while (!tearDown.isEmpty()) {
			BlockPos cell = tearDown.poll();
			if (bot.level().getBlockState(cell).isAir()) {
				continue;
			}
			// Standing on the block being mined is the intended move: breaking it
			// drops the bot exactly one block, which is a safe landing.
			child = new MineBlockTask(cell);
			childSince = ticks;
			return;
		}
		column.clear();
		tearingDown = false;
		child = new CollectItemsTask(6);
		childSince = ticks;
	}

	private static boolean isLogId(String id) {
		return id.endsWith("_log") || id.endsWith("_wood") || id.endsWith("_stem") || id.endsWith("_hyphae");
	}

	/** Pure log-id match: the exact log when one was named, else any log family. */
	static boolean logIdMatches(String exactLogId, String id) {
		return exactLogId == null ? isLogId(id) : exactLogId.equals(id);
	}

	boolean isWantedLogId(String id) {
		return logIdMatches(exactLogId, id);
	}

	boolean isWantedLog(BlockState state) {
		return exactBlock != null ? state.is(exactBlock) : state.is(BlockTags.LOGS);
	}

	/** One felled tree, as reported in the skill JSON (for the AC8 block probe). */
	record TreeReport(BlockPos base, int logs, int left) {
	}

	/** Nearest natural tree base inside the current radius, preferring the cheapest path. */
	private BlockPos findTree(AIBrainPlayer bot) {
		int radius = RADII[radiusIndex];
		List<BlockPos> logs = BlockScan.find(bot.level(), bot.blockPosition(), radius,
			this::isWantedLog, 256);
		List<BlockPos> candidates = new ArrayList<>();
		TreeFeller.Blocks view = TreeFeller.of(bot.level());
		for (BlockPos pos : logs) {
			if (candidates.size() >= CANDIDATES) {
				break;
			}
			if (tried.contains(pos) || isWantedLog(bot.level().getBlockState(pos.below()))) {
				continue;
			}
			if (!TreeFeller.isNaturalTree(view, pos, this::isWantedLogId)) {
				continue;
			}
			candidates.add(pos);
		}
		if (candidates.isEmpty()) {
			return null;
		}
		BlockPos best = null;
		int bestLength = Integer.MAX_VALUE;
		for (BlockPos candidate : candidates) {
			List<Navigator.Step> route = Navigator.findWalkRoute(bot.level(), bot, bot.blockPosition(),
				candidate.above());
			if (route != null && route.size() < bestLength) {
				bestLength = route.size();
				best = candidate;
			}
		}
		return best != null ? best : candidates.getFirst();
	}

	private int countLogs(AIBrainPlayer bot) {
		int total = 0;
		for (int slot = 0; slot < bot.getInventory().getContainerSize(); slot++) {
			ItemStack stack = bot.getInventory().getItem(slot);
			if (!stack.isEmpty() && itemFilter.test(stack)) {
				total += stack.getCount();
			}
		}
		return total;
	}

	private void stop(String reason, String message) {
		stopped = reason;
		error = message;
		finish(false, message);
	}

	private void finish(boolean ok, String message) {
		if (done) {
			return;
		}
		done = true;
		failed = !ok;
		AIBrainPlayer bot = gg.kai.aibrain.bot.BotManager.getBot();
		int haveAfter = bot == null ? 0 : countLogs(bot);
		if (bot != null && !currentLogs.isEmpty()) {
			// Stopped in the middle of a tree: those logs count as standing too.
			floating += countLogsLeft(bot, currentLogs);
			currentLogs = List.of();
		}
		int gained = haveBefore < 0 ? 0 : haveAfter - haveBefore;
		JsonObject json = new JsonObject();
		json.addProperty("ok", ok && gained >= count);
		json.addProperty("skill", "gather_wood");
		json.addProperty("wanted", count);
		json.addProperty("have_before", Math.max(0, haveBefore));
		json.addProperty("have_after", haveAfter);
		json.addProperty("gained", gained);
		json.addProperty("stopped", stopped);
		json.addProperty("error", message == null ? (ok ? null : "") : message);
		json.addProperty("ticks", ticks);
		json.addProperty("trees_felled", treesFelled);
		json.addProperty("trees_abandoned", treesAbandoned);
		json.addProperty("floating_logs_left", floating);
		json.addProperty("failed_breaks", failedBreaks);
		json.addProperty("columns_built", columnsBuilt);
		json.addProperty("column_left", column.size());
		JsonArray treeJson = new JsonArray();
		for (TreeReport tree : trees) {
			JsonObject entry = new JsonObject();
			entry.addProperty("base", tree.base().getX() + "," + tree.base().getY() + "," + tree.base().getZ());
			entry.addProperty("logs", tree.logs());
			entry.addProperty("left", tree.left());
			treeJson.add(entry);
		}
		json.add("trees", treeJson);
		json.addProperty("log_type", exactLogId == null ? "any" : exactLogId);
		JsonObject knowledge = new JsonObject();
		JsonArray hits = new JsonArray();
		for (String hit : guideHits) {
			hits.add(hit);
		}
		knowledge.add("guide_hits", hits);
		JsonArray radii = new JsonArray();
		for (int i = 0; i <= radiusIndex && i < RADII.length; i++) {
			radii.add(RADII[i]);
		}
		knowledge.add("scanned_radii", radii);
		knowledge.addProperty("biome_tag", biomeTagUsed);
		knowledge.addProperty("travel_goal", travelGoal == null ? null : travelGoal.toShortString());
		json.add("knowledge", knowledge);
		JsonArray strategiesJson = new JsonArray();
		for (String strategy : travelStrategies) {
			strategiesJson.add(strategy);
		}
		json.add("travel_strategies", strategiesJson);
		json.addProperty("interrupts", interruptsAtStart < 0 ? 0
			: gg.kai.aibrain.bot.TaskManager.interrupts() - interruptsAtStart);
		json.addProperty("llm_calls", 0);
		result = json.toString();
		AIBrainMod.LOGGER.info(
			"GatherWoodTask {}: gained {}/{} logs, {} trees, {} logs still standing, {} failed breaks",
			ok ? "ok" : "failed", gained, count, treesFelled, floating, failedBreaks);
	}

	@Override
	public boolean isDone() {
		return done;
	}

	@Override
	public boolean isFailed() {
		return failed || (done && result != null && result.contains("\"ok\":false"));
	}

	@Override
	public String status() {
		AIBrainPlayer bot = gg.kai.aibrain.bot.BotManager.getBot();
		int have = bot == null ? 0 : countLogs(bot);
		return "gather_wood[" + have + "/" + (target == 0 ? count : target) + " logs"
			+ (currentTree != null ? ", tree " + currentTree.toShortString() : "")
			+ (error == null ? "" : ": " + error) + "]";
	}

	@Override
	public String resultJson() {
		return result;
	}

	@Override
	public void onPause(AIBrainPlayer bot) {
		// The skill keeps its goal and tree; only the sub-task stops moving, so
		// onResume can re-plan from the cell the fight ended on (TOK-3).
		if (child != null) {
			child.onPause(bot);
		}
	}

	@Override
	public void onResume(AIBrainPlayer bot) {
		if (child != null) {
			child.onResume(bot);
		}
		// A walk planned before the fight may lead straight into the mob.
		walkToSpot = null;
		stalledTicks = 0;
	}

	@Override
	public void cancel(AIBrainPlayer bot) {
		if (child != null) {
			child.cancel(bot);
		}
		if (!done) {
			stop("cancelled", "cancelled by task manager");
		}
	}
}
