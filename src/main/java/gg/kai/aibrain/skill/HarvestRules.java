package gg.kai.aibrain.skill;

import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.state.BlockState;

import java.util.List;
import java.util.Optional;
import java.util.Set;

/**
 * Which tool does a block need before it drops anything (TOK-2 step 3)?
 *
 * <p>Two views of the same rule: {@link #minimumTool(BlockState)} asks the
 * running game (correct for every mod block), {@link #minimumPickaxeForId}
 * answers offline for the planner, which must stay unit-testable. The offline
 * table is only a hint — the live check wins at execution time.</p>
 */
public final class HarvestRules {
	/**
	 * Cheapest first; the first entry that harvests the block is the requirement.
	 * Lazy holder: touching {@code Items.*} needs a bootstrapped registry, and the
	 * offline table must stay usable in plain unit tests without a server.
	 */
	private static List<Item> pickaxes() {
		return Pickaxes.ALL;
	}

	private static final class Pickaxes {
		static final List<Item> ALL = List.of(
			Items.WOODEN_PICKAXE, Items.STONE_PICKAXE, Items.IRON_PICKAXE,
			Items.DIAMOND_PICKAXE, Items.NETHERITE_PICKAXE);
	}

	private static final Set<String> NEEDS_DIAMOND = Set.of(
		"minecraft:obsidian", "minecraft:crying_obsidian", "minecraft:ancient_debris",
		"minecraft:netherite_block", "minecraft:respawn_anchor", "minecraft:enchanting_table");

	private static final Set<String> NEEDS_IRON = Set.of(
		"minecraft:gold_ore", "minecraft:deepslate_gold_ore", "minecraft:gold_block",
		"minecraft:redstone_ore", "minecraft:deepslate_redstone_ore", "minecraft:emerald_ore",
		"minecraft:deepslate_emerald_ore", "minecraft:diamond_ore",
		"minecraft:deepslate_diamond_ore", "minecraft:diamond_block",
		"minecraft:emerald_block", "minecraft:raw_gold_block");

	private static final Set<String> NEEDS_STONE = Set.of(
		"minecraft:iron_ore", "minecraft:deepslate_iron_ore", "minecraft:iron_block",
		"minecraft:raw_iron_block", "minecraft:lapis_ore", "minecraft:deepslate_lapis_ore",
		"minecraft:lapis_block", "minecraft:copper_ore", "minecraft:deepslate_copper_ore",
		"minecraft:copper_block", "minecraft:raw_copper_block", "minecraft:lightning_rod");

	/** Blocks that drop nothing without a pickaxe at all? Every stone-like block needs wood. */
	private static final Set<String> NEEDS_WOOD = Set.of(
		"minecraft:stone", "minecraft:cobblestone", "minecraft:deepslate", "minecraft:cobbled_deepslate",
		"minecraft:coal_ore", "minecraft:deepslate_coal_ore", "minecraft:coal_block",
		"minecraft:andesite", "minecraft:diorite", "minecraft:granite", "minecraft:tuff",
		"minecraft:calcite", "minecraft:dripstone_block", "minecraft:sandstone", "minecraft:red_sandstone",
		"minecraft:stone_bricks", "minecraft:bricks", "minecraft:netherrack", "minecraft:basalt",
		"minecraft:blackstone", "minecraft:nether_quartz_ore", "minecraft:nether_gold_ore",
		"minecraft:furnace", "minecraft:blast_furnace", "minecraft:smoker", "minecraft:stonecutter",
		"minecraft:terracotta", "minecraft:packed_ice", "minecraft:blue_ice", "minecraft:amethyst_block");

	private HarvestRules() {
	}

	/** Live answer from the running game; empty means "no tool needed". */
	public static Optional<Item> minimumTool(BlockState state) {
		if (!state.requiresCorrectToolForDrops()) {
			return Optional.empty();
		}
		for (Item pickaxe : pickaxes()) {
			if (new ItemStack(pickaxe).isCorrectToolForDrops(state)) {
				return Optional.of(pickaxe);
			}
		}
		// A block that needs a tool we do not model (shears, axe tiers): report the
		// strongest pickaxe, which is honest about "a pickaxe alone will not do it".
		return Optional.of(Items.NETHERITE_PICKAXE);
	}

	/** Offline table for the planner: block id -> cheapest pickaxe id, empty = hand is enough. */
	public static Optional<String> minimumPickaxeForId(String blockId) {
		String id = blockId.contains(":") ? blockId : "minecraft:" + blockId;
		if (NEEDS_DIAMOND.contains(id)) {
			return Optional.of("minecraft:diamond_pickaxe");
		}
		if (NEEDS_IRON.contains(id)) {
			return Optional.of("minecraft:iron_pickaxe");
		}
		if (NEEDS_STONE.contains(id)) {
			return Optional.of("minecraft:stone_pickaxe");
		}
		if (NEEDS_WOOD.contains(id)) {
			return Optional.of("minecraft:wooden_pickaxe");
		}
		return Optional.empty();
	}

	public static String id(Item item) {
		return BuiltInRegistries.ITEM.getKey(item).toString();
	}
}
