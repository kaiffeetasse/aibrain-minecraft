package gg.kai.aibrain.reflex;

import java.util.List;
import java.util.Optional;

/**
 * Snapshot the reflex policy decides on (TOK-3). Pure data on purpose: the
 * policy is a plain function of this record, so every rule is unit-testable.
 */
public record Situation(float health, int food, float saturation, int air, boolean onFire, boolean inLava,
						boolean tookDamageRecently, Optional<String> lastAttackerType,
						List<Threat> threats, boolean hasMeleeWeapon, boolean hasBow, int arrows,
						boolean hasFood, boolean hasFillerBlocks, long tick) {

	/** Nearest threat by distance; empty when nothing hostile is around. */
	public Optional<Threat> nearest() {
		Threat best = null;
		for (Threat threat : threats) {
			if (best == null || threat.distance() < best.distance()) {
				best = threat;
			}
		}
		return Optional.ofNullable(best);
	}

	/** Nearest threat within {@code radius}, or null. */
	public Threat nearestWithin(double radius) {
		return nearest().filter(threat -> threat.distance() <= radius).orElse(null);
	}

	/** Number of melee threats within {@code radius} (ranged shooters are not counted). */
	public int meleeWithin(double radius) {
		int count = 0;
		for (Threat threat : threats) {
			if (!threat.ranged() && threat.distance() <= radius) {
				count++;
			}
		}
		return count;
	}

	public boolean hasHazard() {
		return inLava || onFire || air < 60;
	}
}
