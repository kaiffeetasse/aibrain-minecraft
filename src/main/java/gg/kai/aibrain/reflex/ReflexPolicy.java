package gg.kai.aibrain.reflex;

import java.util.List;

/**
 * Rule-based reflex choice (TOK-3): utility values with hysteresis, no
 * Minecraft classes and no LLM. Every branch is a pure function of the
 * {@link Situation}, so the decision table is unit-testable.
 */
public final class ReflexPolicy {

	public enum Reflex {
		NONE, FIGHT, FLEE, EAT, ESCAPE_HAZARD
	}

	/** Chosen reflex plus a human-readable reason for the server log. */
	public record Decision(Reflex reflex, String target, double utility, String reason) {
	}

	private ReflexPolicy() {
	}

	/**
	 * Picks the strongest reflex above the threshold. A running reflex is only
	 * replaced when the new utility beats it by {@code hysteresis}, which stops
	 * the bot from oscillating between fight and flee at a health boundary.
	 */
	public static Decision decide(Situation situation, ReflexConfig cfg, Reflex active) {
		Decision best = best(situation, cfg);
		if (active == null || active == Reflex.NONE) {
			return best;
		}
		double activeUtility = utility(situation, cfg, active);
		if (activeUtility <= 0) {
			// The reason for the running reflex disappeared: switch immediately.
			return best;
		}
		if (best.reflex() != active && best.utility() < activeUtility + cfg.hysteresis()) {
			return new Decision(active, target(situation, cfg, active), activeUtility,
				"keep " + active.name().toLowerCase() + " (hysteresis)");
		}
		return best;
	}

	private static Decision best(Situation s, ReflexConfig cfg) {
		Decision best = new Decision(Reflex.NONE, "", 0.0, "no reflex");
		for (Reflex reflex : new Reflex[] {Reflex.ESCAPE_HAZARD, Reflex.FLEE, Reflex.FIGHT, Reflex.EAT}) {
			double utility = utility(s, cfg, reflex);
			if (utility >= cfg.threshold() && utility > best.utility()) {
				best = new Decision(reflex, target(s, cfg, reflex), utility, reason(s, cfg, reflex));
			}
		}
		return best;
	}

	/** Utility 0 means "not applicable right now". */
	public static double utility(Situation s, ReflexConfig cfg, Reflex reflex) {
		List<Threat> threats = relevant(s, cfg);
		Threat nearest = nearest(threats);
		Threat neverFight = firstOfType(threats, cfg.neverFight());
		return switch (reflex) {
			case NONE -> 0.0;
			case ESCAPE_HAZARD -> {
				if (s.inLava()) {
					yield 1.0;
				}
				if (s.onFire()) {
					yield 0.95;
				}
				yield s.air() < 60 ? 0.9 : 0.0;
			}
			case FLEE -> {
				if (neverFight != null) {
					yield 0.98;
				}
				if (nearest == null) {
					yield 0.0;
				}
				double utility = 0.0;
				if (nearest.exploding() && nearest.distance() <= 5.0) {
					utility = 0.9;
				}
				if (s.health() <= cfg.fleeHealth() && nearest.distance() <= 8.0) {
					utility = Math.max(utility, 0.95);
				}
				if (s.meleeWithin(6.0) > cfg.maxMelee()) {
					utility = Math.max(utility, 0.8);
				}
				yield utility;
			}
			case FIGHT -> {
				if (s.health() <= cfg.fleeHealth()) {
					yield 0.0;
				}
				Threat target = engageTarget(s, cfg, threats);
				if (target == null || cfg.neverFight().contains(target.type())) {
					yield 0.0;
				}
				double ramp = 0.3 * (1.0 - Math.min(1.0, target.distance() / cfg.engageRadius()));
				if (s.hasMeleeWeapon() || s.hasBow()) {
					yield 0.6 + ramp;
				}
				// Bare hands only against the two mobs a player wins against
				// without gear; anything else is a flee decision.
				yield bareHanded(target.type()) ? 0.55 : 0.0;
			}
			case EAT -> {
				if (!s.hasFood()) {
					yield 0.0;
				}
				if (nearest != null && nearest.distance() <= 12.0) {
					yield 0.0;
				}
				boolean hungry = s.food() <= cfg.eatFood() || (s.health() < 14.0f && s.food() < 18);
				yield hungry ? 0.6 : 0.0;
			}
		};
	}

	private static String target(Situation s, ReflexConfig cfg, Reflex reflex) {
		List<Threat> threats = relevant(s, cfg);
		Threat nearest = nearest(threats);
		return switch (reflex) {
			case FIGHT -> {
				Threat target = engageTarget(s, cfg, threats);
				yield target == null ? "" : target.type();
			}
			case FLEE -> nearest == null ? "" : nearest.type();
			case EAT -> "food";
			case ESCAPE_HAZARD -> s.inLava() ? "lava" : s.onFire() ? "fire" : "drowning";
			case NONE -> "";
		};
	}

	private static String reason(Situation s, ReflexConfig cfg, Reflex reflex) {
		List<Threat> threats = relevant(s, cfg);
		Threat nearest = nearest(threats);
		String distance = nearest == null ? "-" : String.format("%.1f", nearest.distance());
		return switch (reflex) {
			case ESCAPE_HAZARD -> s.inLava() ? "lava" : s.onFire() ? "on fire" : "air " + s.air();
			case FLEE -> cfg.neverFight().contains(nearest == null ? "" : nearest.type())
				? "never fight " + nearest.type()
				: nearest != null && nearest.exploding() ? "creeper " + distance
				: s.health() <= cfg.fleeHealth() ? "low health " + String.format("%.1f", s.health())
				: "outnumbered " + s.meleeWithin(6.0);
			case FIGHT -> nearest == null ? "fight"
				: (s.lastAttackerType().isPresent() && s.tookDamageRecently() ? "attacked by " : "threat ")
					+ (engageTarget(s, cfg, threats) == null ? "?" : engageTarget(s, cfg, threats).type())
					+ "@" + distance;
			case EAT -> "food " + s.food() + ", health " + String.format("%.1f", s.health());
			case NONE -> "no reflex";
		};
	}

	/** The threat FIGHT would engage: nearest one in range with sight or fresh damage. */
	private static Threat engageTarget(Situation s, ReflexConfig cfg, List<Threat> threats) {
		Threat best = null;
		for (Threat threat : threats) {
			if (threat.distance() > cfg.engageRadius()) {
				continue;
			}
			boolean relevant = threat.lineOfSight()
				|| (s.tookDamageRecently() && s.lastAttackerType().orElse("").equals(threat.type()));
			if (!relevant) {
				continue;
			}
			if (best == null || threat.distance() < best.distance()) {
				best = threat;
			}
		}
		return best;
	}

	private static Threat firstOfType(List<Threat> threats, List<String> types) {
		for (Threat threat : threats) {
			if (types.contains(threat.type())) {
				return threat;
			}
		}
		return null;
	}

	private static Threat nearest(List<Threat> threats) {
		Threat best = null;
		for (Threat threat : threats) {
			if (best == null || threat.distance() < best.distance()) {
				best = threat;
			}
		}
		return best;
	}

	private static List<Threat> relevant(Situation s, ReflexConfig cfg) {
		return s.threats().stream().filter(threat -> !cfg.neutral().contains(threat.type())).toList();
	}

	private static boolean bareHanded(String type) {
		return type.equals("minecraft:zombie") || type.equals("minecraft:husk")
			|| type.equals("minecraft:drowned") || type.equals("minecraft:spider")
			|| type.equals("minecraft:cave_spider");
	}
}
