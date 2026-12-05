# Piglin

Category: mobs
Source: https://minecraft.wiki/w/Piglin
License: CC BY-NC-SA 3.0 (minecraft.wiki)

A piglin is a neutral mob found in the Nether. It is hostile to players unless they wear at least one piece of golden armor. It can be given gold ingots to barter for various items. It wields either a golden sword, a golden spear, or a crossbow and uses either melee, spear charge, or ranged attacks, respectively.
Baby piglins do not grow up, are passive, and take gold without giving anything in return.

== Spawning ==
Piglins spawn in groups of 4 in nether wastes and 3-4 in crimson forest biomes at light levels of 11‌[Java Edition  only] or 7‌[Bedrock Edition  only] and below. They can spawn on most blocks other than nether wart blocks and magma blocks.
Piglins also spawn within bastion remnants upon generation.
Each piglin has a 20%‌[Java Edition  only] or 5%‌[Bedrock Edition  only] chance to spawn as a baby.
Every adult piglin spawns with a weapon: either a golden sword (45% chance), a golden spear (5% chance) or a crossbow (50% chance). Adult piglins can also spawn with golden armor, with each armor slot independently having a 10% chance to be equipped. Therefore, each piglin has a 34.39% chance to spawn with at least 1 piece of armor, and a 0.01% chance to spawn with a full set. Baby piglins never spawn with weapons or armor.
A baby piglin can also be spawned by using a piglin spawn egg on an adult piglin, similar to other mobs with a baby variant.

== Drops ==

=== On death ===
Java Edition:Bedrock Edition:
If a piglin is killed in one hit while admiring a gold ingot, the ingot drops. However, if the piglin is hit and not killed, the piglin stops admiring the item. This causes the item to vanish from its hands and subsequently not drop when the piglin is killed.

=== Equipment ===
Adults have an 8.5%‌[JE  only]/25%‌[BE  only] chance of dropping each naturally held or worn  piece of equipment when killed by a player or tamed wolf. The dropped item has a random durability. Each level of Looting used to kill the piglin increases the drop chance for each piece of equipment by 1%.
Babies always spawn without equipment.

==== Weapons ====
A piglin naturally spawns with one of these weapons:

Golden Sword (45%, or 9⁄20)
Crossbow (50%, or 1⁄2)
Golden Spear (5%, or 1⁄20)

==== Armor ====
Adult piglins have a 10% chance per slot to spawn wearing any of the following armor pieces, which may additionally be enchanted:

Golden Helmet
Golden Chestplate
Golden Leggings
Golden Boots
Piglins prefer gold armor over any other armor type. If they are given gold armor while wearing another type of armor, the piglin dons the gold armor and discard the other piece, (unless the armor is enchanted with Curse of Binding, in which it takes the armor without wearing it.)

=== Picked up equipment ===
Piglins always drop picked-up equipment upon death.
Piglins can pick up any type of armor or weapon, as long as the new equipment is better than the current equipment. This can include the Soul Speed boots it barters. See § Picking up items.
In Java Edition, a picked-up item can lose durability based on the amount of uses the item has withstood, however, it cannot break.
In Bedrock Edition, armor ​[more information needed] picked up by piglins can lose durability and even break (if it takes enough damage).

=== Other picked up items ===
Piglins do not drop any gold ingots, raw porkchops, or cooked porkchops that they have picked up. However, any other items they have picked up are dropped.

=== Experience ===
Adults drop 5XP, which is not affected by armor, if killed by a player or tamed wolf. Baby piglins drop 5XP‌[JE  only] or 1XP‌[BE  only].

== Behavior ==
Piglins snort enviously while watching players holding a gold-related item.
Like villagers, piglins can open and close wooden and copper doors, but cannot open fence gates, trapdoors, or iron doors. They also cannot climb ladders.
Piglins cannot swim and can drown if submerged. Unlike zombified piglins, they are not naturally immune to fire or lava.
Idle piglins retreat from zombified piglins (except babies), zoglins, soul fire, soul torches, soul lanterns, and lit soul campfires. Piglins ignore soul fire items when pursuing the player, but still run from zombified piglins and zoglins. Baby piglins additionally retreat from wither skeletons and withers.
Crossbow piglins stop attempting to load their crossbows if their target gets out of sight unlike pillagers.
Baby piglins are passive and play with baby hoglins, running around and riding upon them. Up to 3 baby piglins may stack on top of each other while riding a baby hoglin.
Baby piglins can be given gold, but they do not give anything in return. Baby piglins can also pick up and wear armor as well as hold gold tools or weapons. However, they are unable to pick up leather.
Unlike many other mobs, piglins cannot be spawned holding any items in their off-hand; instead, the item in question is placed into their inventory or, if applicable, their main hand or an armor slot. As a consequence, they cannot fire special ammunition from their crossbows, such as firework rockets or tipped arrows, and they cannot use a totem of undying alongside a melee weapon. If spawned with a gold ingot in their off-hand, the piglin immediately drops a random bartering good without examining the ingot.
As they are monsters, golden dandelions do not work on baby piglins.

=== Aggravation ===
Adult piglins are neutral if the player is wearing at least one piece of golden armor.
In Java Edition, the list of items that make piglins neutral can be modified in a data pack, by putting an item in the #piglin_safe_armor tag, which contains golden armor by default.
In Bedrock Edition, the list of items that make piglins neutral can be modified in a behavior pack, by putting an entity filter like this in the piglin.json file, in the alert_for_attack_targets component group, and in the minecraft:behavior.nearest_attackable_target.
{ "test": "has_equipment", "subject": "other", "domain": "<any armor slot>", "operator": "not", "value": "<item>" }
This filter contains golden armor by default.
Piglins are provoked by any player who:

Is not wearing any piece of gold armor.
Short range, light aggravation
Attacks a piglin or piglin brute, regardless of whether the player kills it in one hit or not.
Long range, heavy aggravation to the damaged piglin, medium aggravation to other piglins
Opens or breaks a chest, trapped chest, copper chest, ender chest, shulker box, barrel, minecart with chest, or boat with chest.
Opening is short range, medium aggravation
Breaking is mid-range, medium aggravation
Breaks a block of gold, gold ore, gilded blackstone, nether gold ore, block of raw gold, or deepslate gold ore.
Mid-range, medium aggravation

==== Aggravation range ====

Short range: When a piglin has been aggravated by a player not wearing gold armor, or opening a container, piglins from up to around 15 blocks centered around the player become aggravated by the player if there is a straight line of sight to the player.
Mid range: When a piglin has been aggravated by a player breaking a golden block or a container, piglins from up to 16 blocks from the player’s feet become aggravated. No line of sight is required.
Long range: When a piglin has been aggravated by a player damaging a piglin or piglin brute, piglins from up to 16 blocks from the damaged piglin (rather than the player) become aggravated. No line of sight is required.

==== Light aggravation ====
Light aggravation occurs when a piglin has been aggravated by a player not wearing gold armor.
The piglin can de-aggravate when the player puts on gold armor, distracts the piglin with gold, or the piglin loses a line of sight with the player.

==== Medium aggravation ====
Medium aggravation occurs when a piglin has been aggravated by a player opening/breaking a container or breaking a golden block, or when a piglin witnesses a piglin brute or another piglin getting damaged by a player.
Piglins under medium aggravation can be distracted with gold.
In Java Edition, a piglin already under light aggravation does not re-aggravate to medium aggravation, but in Bedrock Edition, even a piglin already under light aggravation re-aggravates to medium aggravation. This means that in Java Edition, if a piglin knows a player performed an action that causes medium aggravation near them after already going after them due to them not wearing gold armor, the player can de-aggravate that piglin by putting on gold armor or losing the line of sight even though the player performed that action.

==== Heavy aggravation ====
Heavy aggravation occurs if a piglin is damaged.
The piglin cannot be distracted by gold and is unable to barter while under heavy aggravation.

==== Other ====
A player who is under the influence of the Invisibility effect can open containers in front of piglins without aggravating them. The player, while invisible, can also break containers or gold blocks without aggravating them.
In Java Edition, a player under the Invisibility effect who is not wearing any armor can attack piglins without causing the piglins to retaliate. This is not the case with any other hostile or neutral mob because mobs attacked by an invisible player still attack the player.
Opening or breaking a hopper does not provoke piglins. Piglins do not react to the opening or breaking of other containers. Breaking a bell does not provoke them either, even though piglins admire them as gold.
When provoked, piglins remain hostile for 30 seconds.
Unlike other neutral mobs, piglins don't count toward the AngryAt tag.

=== Attacking ===
Piglins have different attacking behavior based on the weapon they are wielding.

==== Using swords ====
Piglins wielding swords and most other items rush at the player. When attacking with a sword it holds its dominant arm and sword in front of it, similarly to a vindicator.

==== Using crossbows ====
When attacking with a crossbow, piglins shoot arrows every 2 seconds. In Java Edition, they walk backward (stopping if at the edge of a drop) as soon as the target is close. In Java Edition, their crossbows can break if it runs out of durability, making the piglins use their fists, while in Bedrock Edition their crossbows never break. Unlike mobs armed with bows, they do not strafe from left to right while shooting. Also, unlike pillagers, piglins cannot fire firework rockets or special kinds of arrows, since they cannot hold them in their off-hand if spawned so. If a piglin accidentally shoots an arrow at a neutral or hostile mob (except goats), the mob retaliates and attacks that piglin.

==== Using spears ====
Piglins wielding spears use the spear's charge attack while running toward their target. They hold the charge through its full duration, using all 3 stages. Once the charge attack has ended or they get too close to their target, they move away to increase the distance between them and their target before turning around to begin another charge. Since attacking piglins run toward their target, the damage of their spear charge is increased. If a piglin accidentally damages a neutral or hostile mob (except goats) with a spear's charge attack, the mob retaliates and attacks that piglin.

==== Hostility ====
Adult piglins congregate within 16 blocks and attack in hordes. If a group of piglins successfully defeats their target, they gather at the site of their target's demise and emit "celebration sounds". However, piglins do not have a chance of dancing unless their target was a hoglin.
Adult piglins are hostile toward wither skeletons and withers.
Iron golems attack both adult and baby piglins; however, piglins do not attack iron golems without provocation.
The detection range of piglins is reduced to half of their normal range (17.5 blocks) when the player is wearing a piglin head.
Piglins also retaliate to being rammed by a goat.‌[Java Edition  only]

==== Hunting ====

Piglins sometimes attack hoglins, causing other piglins and piglin brutes‌[Bedrock Edition  only] in that area to atta
