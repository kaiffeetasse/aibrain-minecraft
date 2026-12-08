package gg.kai.aibrain.reflex;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;

/**
 * TOK-3 AC1: the decision table. Every row is a situation a player survives
 * or dies in; the policy must pick the reflex the story names, without an LLM.
 */
class ReflexPolicyTest {
	private static final ReflexConfig CFG = ReflexConfig.DEFAULTS;

	// --- no threat ---------------------------------------------------------

	@Test
	void healthyBotWithoutThreatsDoesNothing() {
		ReflexPolicy.Decision decision = decide(situation().build(), ReflexPolicy.Reflex.NONE);
		assertEquals(ReflexPolicy.Reflex.NONE, decision.reflex());
		assertEquals(0.0, decision.utility(), 1.0e-9);
	}

	@Test
	void neutralEndermanIsNotAThreat() {
		Situation situation = situation().threat("minecraft:enderman", 3, true, false, true).build();
		assertEquals(ReflexPolicy.Reflex.NONE, decide(situation, ReflexPolicy.Reflex.NONE).reflex());
	}

	// --- fight -------------------------------------------------------------

	@Test
	void swordAgainstZombieInRangeFights() {
		Situation situation = situation().sword().threat("minecraft:zombie", 3.0, false, false, true).build();
		ReflexPolicy.Decision decision = decide(situation, ReflexPolicy.Reflex.NONE);
		assertEquals(ReflexPolicy.Reflex.FIGHT, decision.reflex());
		assertEquals("minecraft:zombie", decision.target());
		// 0.6 + 0.3 * (1 - 3/8)
		assertEquals(0.7875, decision.utility(), 1.0e-9);
	}

	@Test
	void bareHandsFightAZombie() {
		Situation situation = situation().threat("minecraft:zombie", 3.0, false, false, true).build();
		ReflexPolicy.Decision decision = decide(situation, ReflexPolicy.Reflex.NONE);
		assertEquals(ReflexPolicy.Reflex.FIGHT, decision.reflex());
		assertEquals(0.55, decision.utility(), 1.0e-9);
	}

	@Test
	void bareHandsDoNotFightASkeleton() {
		Situation situation = situation().threat("minecraft:skeleton", 3.0, true, false, true).build();
		assertEquals(ReflexPolicy.Reflex.NONE, decide(situation, ReflexPolicy.Reflex.NONE).reflex());
	}

	@Test
	void zombieOutsideEngageRadiusIsIgnored() {
		Situation situation = situation().sword().threat("minecraft:zombie", 10.0, false, false, true).build();
		assertEquals(ReflexPolicy.Reflex.NONE, decide(situation, ReflexPolicy.Reflex.NONE).reflex());
	}

	@Test
	void recentAttackerWithoutLineOfSightStillGetsFought() {
		Situation situation = situation().sword().damaged("minecraft:zombie")
			.threat("minecraft:zombie", 3.0, false, false, false).build();
		assertEquals(ReflexPolicy.Reflex.FIGHT, decide(situation, ReflexPolicy.Reflex.NONE).reflex());
	}

	@Test
	void fightAtTheEdgeOfTheEngageRadiusStaysAboveThreshold() {
		Situation situation = situation().sword().threat("minecraft:zombie", 7.9, false, false, true).build();
		ReflexPolicy.Decision decision = decide(situation, ReflexPolicy.Reflex.NONE);
		assertEquals(ReflexPolicy.Reflex.FIGHT, decision.reflex());
		assertTrue(decision.utility() >= CFG.threshold());
	}

	@Test
	void bowCountsAsWeapon() {
		Situation situation = situation().bow().threat("minecraft:skeleton", 4.0, true, false, true).build();
		assertEquals(ReflexPolicy.Reflex.FIGHT, decide(situation, ReflexPolicy.Reflex.NONE).reflex());
	}

	// --- flee --------------------------------------------------------------

	@Test
	void lowHealthAgainstCloseThreatFlees() {
		Situation situation = situation().health(5.0f).sword()
			.threat("minecraft:zombie", 5.0, false, false, true).build();
		ReflexPolicy.Decision decision = decide(situation, ReflexPolicy.Reflex.NONE);
		assertEquals(ReflexPolicy.Reflex.FLEE, decision.reflex());
		assertEquals(0.95, decision.utility(), 1.0e-9);
	}

	@Test
	void lowHealthFleesEvenWithSword() {
		Situation situation = situation().health(6.0f).sword()
			.threat("minecraft:zombie", 3.0, false, false, true).build();
		assertEquals(ReflexPolicy.Reflex.FLEE, decide(situation, ReflexPolicy.Reflex.NONE).reflex());
	}

	@Test
	void swellingCreeperAtFourBlocksFlees() {
		Situation situation = situation().sword().threat("minecraft:creeper", 4.0, false, true, true).build();
		assertEquals(ReflexPolicy.Reflex.FLEE, decide(situation, ReflexPolicy.Reflex.NONE).reflex());
	}

	@Test
	void fourZombiesInMeleeRangeFlee() {
		Situation situation = situation().sword()
			.threat("minecraft:zombie", 3.0, false, false, true)
			.threat("minecraft:zombie", 3.5, false, false, true)
			.threat("minecraft:zombie", 4.0, false, false, true)
			.threat("minecraft:zombie", 4.5, false, false, true)
			.build();
		assertEquals(ReflexPolicy.Reflex.FLEE, decide(situation, ReflexPolicy.Reflex.NONE).reflex());
	}

	@Test
	void neverFightMobIsAlwaysFled() {
		Situation situation = situation().sword().threat("minecraft:warden", 10.0, false, false, true).build();
		ReflexPolicy.Decision decision = decide(situation, ReflexPolicy.Reflex.NONE);
		assertEquals(ReflexPolicy.Reflex.FLEE, decision.reflex());
		assertEquals(0.98, decision.utility(), 1.0e-9);
	}

	// --- hazard ------------------------------------------------------------

	@Test
	void lavaBeatsEverything() {
		Situation situation = situation().inLava(true)
			.threat("minecraft:zombie", 3.0, false, false, true).build();
		assertEquals(ReflexPolicy.Reflex.ESCAPE_HAZARD, decide(situation, ReflexPolicy.Reflex.FIGHT).reflex());
	}

	@Test
	void fireAndDrowningEscapeToo() {
		assertEquals(ReflexPolicy.Reflex.ESCAPE_HAZARD,
			decide(situation().onFire(true).build(), ReflexPolicy.Reflex.NONE).reflex());
		assertEquals(ReflexPolicy.Reflex.ESCAPE_HAZARD,
			decide(situation().air(40).build(), ReflexPolicy.Reflex.NONE).reflex());
	}

	@Test
	void normalAirIsNoHazard() {
		assertEquals(ReflexPolicy.Reflex.NONE,
			decide(situation().air(120).build(), ReflexPolicy.Reflex.NONE).reflex());
	}

	// --- eat ---------------------------------------------------------------

	@Test
	void hungryAndSafeEats() {
		Situation situation = situation().food(12).foodInPack(true).build();
		ReflexPolicy.Decision decision = decide(situation, ReflexPolicy.Reflex.NONE);
		assertEquals(ReflexPolicy.Reflex.EAT, decision.reflex());
		assertEquals(0.6, decision.utility(), 1.0e-9);
	}

	@Test
	void hungerThresholdIsInclusive() {
		assertEquals(ReflexPolicy.Reflex.EAT,
			decide(situation().food(14).foodInPack(true).build(), ReflexPolicy.Reflex.NONE).reflex());
	}

	@Test
	void doesNotEatWithAThreatWithinTwelveBlocks() {
		Situation situation = situation().food(12).foodInPack(true)
			.threat("minecraft:zombie", 10.0, false, false, true).build();
		assertEquals(ReflexPolicy.Reflex.NONE, decide(situation, ReflexPolicy.Reflex.NONE).reflex());
	}

	@Test
	void eatsWhenTheThreatIsFarAway() {
		Situation situation = situation().food(12).foodInPack(true)
			.threat("minecraft:zombie", 13.0, false, false, true).build();
		assertEquals(ReflexPolicy.Reflex.EAT, decide(situation, ReflexPolicy.Reflex.NONE).reflex());
	}

	@Test
	void noFoodMeansNoEat() {
		Situation situation = situation().food(4).foodInPack(false).build();
		assertEquals(ReflexPolicy.Reflex.NONE, decide(situation, ReflexPolicy.Reflex.NONE).reflex());
	}

	@Test
	void lowHealthWithModerateFoodCountsAsHungry() {
		Situation situation = situation().health(10.0f).food(17).foodInPack(true).build();
		assertEquals(ReflexPolicy.Reflex.EAT, decide(situation, ReflexPolicy.Reflex.NONE).reflex());
	}

	// --- hysteresis / cooldown --------------------------------------------

	@Test
	void keepsFleeingWhenFightIsOnlySlightlyBetter() {
		// Four zombies at 3 blocks: FLEE 0.8, FIGHT 0.7875. Switching would
		// bounce the bot between both every scan, so the running reflex stays.
		Situation situation = situation().sword()
			.threat("minecraft:zombie", 2.0, false, false, true)
			.threat("minecraft:zombie", 5.0, false, false, true)
			.threat("minecraft:zombie", 5.5, false, false, true)
			.threat("minecraft:zombie", 5.9, false, false, true)
			.build();
		ReflexPolicy.Decision decision = decide(situation, ReflexPolicy.Reflex.FLEE);
		assertEquals(ReflexPolicy.Reflex.FLEE, decision.reflex());
		assertTrue(decision.reason().contains("hysteresis"));
	}

	@Test
	void switchesToFightWhenClearlyBetter() {
		Situation situation = situation().sword()
			.threat("minecraft:zombie", 3.0, false, false, true).build();
		ReflexPolicy.Decision decision = decide(situation, ReflexPolicy.Reflex.FLEE);
		assertEquals(ReflexPolicy.Reflex.FIGHT, decision.reflex());
	}

	@Test
	void dropsARunningReflexWhoseReasonDisappeared() {
		// Fight was active, the mob is gone and the bot is now hungry: EAT wins
		// without waiting for hysteresis because FIGHT no longer applies.
		Situation situation = situation().food(12).foodInPack(true).build();
		assertEquals(ReflexPolicy.Reflex.EAT, decide(situation, ReflexPolicy.Reflex.FIGHT).reflex());
	}

	@Test
	void configDefaultsMatchTheStory() {
		assertTrue(CFG.enabled());
		assertEquals(16, CFG.scanRadius());
		assertEquals(8, CFG.engageRadius());
		assertEquals(6, CFG.fleeHealth());
		assertEquals(14, CFG.eatFood());
		assertEquals(3, CFG.maxMelee());
		assertEquals(0.5, CFG.threshold(), 1.0e-9);
		assertEquals(0.15, CFG.hysteresis(), 1.0e-9);
		assertFalse(CFG.neverFight().isEmpty());
	}

	// --- fixtures ----------------------------------------------------------

	private static ReflexPolicy.Decision decide(Situation situation, ReflexPolicy.Reflex active) {
		return ReflexPolicy.decide(situation, CFG, active);
	}

	private static Builder situation() {
		return new Builder();
	}

	/** Mutable test fixture: every field has the value of a healthy, safe bot. */
	private static final class Builder {
		private float health = 20.0f;
		private int food = 20;
		private int air = 300;
		private boolean onFire;
		private boolean inLava;
		private boolean tookDamage;
		private String attacker;
		private boolean sword;
		private boolean bow;
		private boolean hasFood;
		private final List<Threat> threats = new ArrayList<>();

		Builder health(float value) {
			health = value;
			return this;
		}

		Builder food(int value) {
			food = value;
			return this;
		}

		Builder air(int value) {
			air = value;
			return this;
		}

		Builder onFire(boolean value) {
			onFire = value;
			return this;
		}

		Builder inLava(boolean value) {
			inLava = value;
			return this;
		}

		Builder damaged(String type) {
			tookDamage = true;
			attacker = type;
			return this;
		}

		Builder sword() {
			sword = true;
			return this;
		}

		Builder bow() {
			bow = true;
			return this;
		}

		Builder foodInPack(boolean value) {
			hasFood = value;
			return this;
		}

		Builder threat(String type, double distance, boolean ranged, boolean exploding, boolean sight) {
			threats.add(new Threat(type, threats.size() + 1, distance, ranged, exploding, sight, 20.0f));
			return this;
		}

		Situation build() {
			return new Situation(health, food, 5.0f, air, onFire, inLava, tookDamage,
				Optional.ofNullable(attacker), List.copyOf(threats), sword, bow, bow ? 16 : 0,
				hasFood, true, 0L);
		}
	}
}