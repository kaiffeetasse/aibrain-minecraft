package gg.kai.aibrain.reflex;

/**
 * One hostile mob the scanner considers a threat. Pure data: no Minecraft
 * classes, so the decision table can be unit-tested.
 */
public record Threat(String type, int entityId, double distance, boolean ranged, boolean exploding,
					 boolean lineOfSight, float health) {
}
