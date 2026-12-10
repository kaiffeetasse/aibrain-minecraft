package gg.kai.aibrain.guard;

import java.util.List;

/**
 * QA-2: the decision itself. Kept separate from {@link Guard} so the whole
 * matrix (4 modes × blacklist/whitelist/protected/region/per-bot) runs in a
 * unit test without a server and without touching a file.
 */
public final class GuardRules {

	/** What the tool is about to do to the target. */
	public enum Action {
		/** Place a block or an item (place_block, build_box, bucket). */
		PLACE,
		/** Break a block (mine_block, mine_nearest, mine_resource, gather_wood). */
		BREAK,
		/** Right-click a block (use_block, container). */
		USE,
		/** Hit an entity (attack, shoot). */
		ATTACK,
		/**
		 * Turn items into an item (craft). No world block is touched, so
		 * {@code protected_blocks} cannot apply — otherwise "someone else's
		 * furnace" would forbid crafting a furnace of your own (measured
		 * 2026-12-10 20:25, charcoal-torch: craft furnace denied).
		 */
		CRAFT
	}

	/** One object the call touches; {@code pos} is null when only an id is known. */
	public record Target(String id, Integer x, Integer y, Integer z) {
		public static Target of(String id) {
			return new Target(id, null, null, null);
		}
	}

	/** verdict: allow | warn | deny; rule names the list that fired. */
	public record Decision(String verdict, String rule, String target, String mode, String reason) {
		public boolean denied() {
			return "deny".equals(verdict);
		}
	}

	private GuardRules() {
	}

	public static Decision evaluate(GuardConfig config, String bot, String dimension, Action action,
			List<Target> targets) {
		String mode = config.modeFor(bot, dimension);
		if (config.panic()) {
			return new Decision("deny", "panic", "", mode, "guard panic: all actions stopped");
		}
		if (GuardConfig.OFF.equals(mode)) {
			return allow(mode, targets);
		}
		Decision hit = null;
		for (Target target : targets) {
			if (target.id() == null || target.id().isBlank()) {
				continue;
			}
			String id = GuardConfig.normalizeId(target.id());
			// AC3: a whitelisted target beats every list, but only that target.
			if (GuardConfig.matches(config.whitelistFor(bot, dimension), id)) {
				continue;
			}
			if (GuardConfig.matches(config.blacklistFor(bot, dimension), id)) {
				hit = new Decision(verdictFor(mode), "blacklist:" + id, id, mode,
						"denied by guard: " + id + " is on the blacklist (" + mode + ")");
				break;
			}
			boolean destructive = action == Action.BREAK || action == Action.USE;
			if (destructive && GuardConfig.matches(config.protectedBlocks(), id)) {
				hit = new Decision(verdictFor(mode), "protected:" + id, id, mode,
						"denied by guard: " + id + " is protected (someone else's build) (" + mode + ")");
				break;
			}
			if (target.x() != null && action != Action.ATTACK) {
				GuardConfig.Region region = config.regionAt(dimension, target.x(), target.y(), target.z());
				if (region != null) {
					hit = new Decision(verdictFor(mode), "region:" + region.name(), id, mode,
							"denied by guard: " + region.name() + " is a protected region (" + mode + ")");
					break;
				}
			}
		}
		return hit == null ? allow(mode, targets) : hit;
	}

	/**
	 * Off and warn both let the action through; warn still produces an audit
	 * line (the point of `warn` is "see what the guard would stop").
	 */
	private static String verdictFor(String mode) {
		return GuardConfig.WARN.equals(mode) ? "warn" : "deny";
	}

	private static Decision allow(String mode, List<Target> targets) {
		return new Decision("allow", "", targets.isEmpty() ? "" : targets.get(0).id(), mode, "");
	}
}
