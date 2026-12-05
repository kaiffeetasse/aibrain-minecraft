# Damage

Category: combat
Source: https://minecraft.wiki/w/Damage
License: CC BY-NC-SA 3.0 (minecraft.wiki)

Damage is the reduction of an entity's health.

== Health ==

Players and mobs have a number of health points that are reduced when they receive damage. When health reaches zero, the player or mob dies. Health is stored internally as a floating-point number.
Players
Players have 20HP × 10 health points by default. The amount of health is shown in the HUD, where each half of a heart is 1HP point. Fractional values are rounded up to the next integer; for example, 6.2HP × 3.1 is shown as 7HP.
Mobs
Each type of mob has its own default number of health points, which are not usually visible to the player with certain exceptions:

While the player is riding a mount, the mount's health is displayed in the HUD, where each point is represented by .
The angle of a tamed wolf's tail indicates how much health it has.
Axolotls play dead when they have low health.
The texture of an iron golem changes with its health, where the amount of cracking indicates how damaged it is.
Boss mobs display a health bar at the top of the screen to show how much health they have remaining.

== Effects ==
When a player takes damage, a hurt sound is played, a white outline flashes around the health bar on their HUD, and their screen tilts to signify that damage was taken. Many sources of damage also cause knockback, and some confer status effects.
Java Edition
The health bar flashes repeatedly for 1 second after taking damage, and unless the health bar is using the freeze damage graphics, it additionally shows pale-colored hearts equal to the amount of health that was just lost. If the player took damage from an entity, the screen tilt will be angled towards the entity that dealt the damage, creating an effect as if the player's head were being whipped to the side by inertia from the knockback (although the effect still occurs even if no knockback was caused). If no entity was involved or the damage was dealt through an explosion, then it will "remember" the last direction that the screen tilted and reuse that, defaulting to the player's left if no damage has been taken from entities since loading the world.
The damage tilt can be adjusted and disabled in "Options" → "Accessibility Settings" → "Damage Tilt"
Bedrock Edition
The health bar only flashes once, shows no pale hearts indicating the damage taken, and the screen always tilts to the left regardless of if the player was damaged by an entity or not.
The damage tilt can be adjusted and disabled in "Settings" → "Video" → "Accessibility: Video" → "Damage Tilt".

== Adjustments ==
Different game mechanics can increase or decrease the amount of damage mobs take from various sources. If damage is reduced to 0HP, the other effects of the damage, such as knockback and screen tilt, are not cancelled.

=== Reductions ===
Invulnerability

Creative and Spectator games modes make the player invulnerable to most damage
Invulnerability immediately after being attacked
Armor and shields

Armor reduces a percentage of incoming damage and has its durability reduced in the process.
Horse armor and nautilus armor reduce a percentage of damage, but do not have a durability to reduce.
Wolf armor completely blocks incoming damage, but suffers a greater durability loss than regular armor.
Shields block most types of damage at the expense of durability
Armor enchantments

Protection reduces most kinds of damage.
Blast Protection, Fire Protection, Projectile Protection, and Feather Falling reduce damage from specific sources and are more effective than Protection for that type of damage.
Effects

Resistance reduces damage from all sources.
Fire Resistance negates all damage from fire-related sources.
Mob-specific

Magic damage dealt to witches is reduced to 15% of the original damage.
Damage dealt to all parts of the ender dragon except the head is modified to 1⁄4 × original damage + min(1, original damage).
Damage dealt to armadillo when it rolls up is (original damage - 1) / 2. In Bedrock Edition, damage with type self_destruct is not affected by this.
The following table shows the conditions under which damage adjustments can adjust the damage that the mobs take.

=== Increases ===
Weapon enchantments
Sharpness, Smite, Bane of Arthropods, Impaling, Power, Density
In Bedrock Edition, the damage from lightning that the turtle and axolotl take is 2000 × original damage, or 10000HP × 5000.
In Bedrock Edition, if the damage taken by iron golem, snow golem, wither, ender dragon, frog, allay, mooshroom, bat, chicken, parrot, pig, turtle, villager, wandering trader, goat, axolotl, cat, ocelot, bee, fox, llama, ghast, blaze, creeper, magma cube, breeze and armadillo is less than 1HP and greater than 0HP, the damage taken is rounded up to 1HP.

== Dealing damage ==
Players can deal damage and knockback by attacking most entities with targets at close (melee) range. Attacking without a weapon (or with items not intended for attacking) does 1HP damage. While falling, melee attacks deal a critical hit (150% of the weapon's damage, including potion effects, but before enchantments are applied, rounded down to the nearest hit point).
There are several melee weapons in the game:

Swords are a melee weapon that have exclusive access to Looting and Knockback. In Java Edition, they have high attack speed and the highest DPS, and can do sweep attacks that hit multiple entities at once.
Axes are a melee weapon that can disable shields. In Java Edition, they have low attack speeds and higher damage than their sword counterparts.
Maces are a melee weapon that can do smash attacks, dealing more damage the farther a player falls before attacking and nullifying fall damage. In Java Edition, they have the lowest attack speed of any melee weapon. In Bedrock Edition, they have the highest DPS versus entities wearing diamond armor or better when enchanted with Breach IV, greater than that of even Sharpness V netherite swords.
Spears are a melee weapon with longer reach that can do charge attacks. The damage of the charge attack scales with speed. However, they cannot hit if the target is within a 2-block radius of attacker.
Pickaxes and shovels can be used as melee weapons to deal more damage than bare fists. In Java Edition, pickaxes have middling attack speed greater than that of axes but slower than that of swords. Shovels are strictly inferior to axes, having the same attack speed as most axes but with lower damage.
Hoes can also be used as a melee weapon. In Bedrock Edition, they deal identical damage to pickaxes of the same tier, while in Java Edition they are strictly inferior to bare fists.
Any other item (excluding tridents) is equivalent to bare fists.
There is one weapon in the game that functions as both a melee weapon and a throwable projectile:

Tridents are a melee weapon that can be thrown as a projectile. They have higher damage than any sword type, aside from in Bedrock Edition where their damage is identical to that of a netherite sword. In Java Edition, they have a low attack speed that is slightly lower than that of pickaxes.
There are several ranged weapons, throwable projectiles, and ammunition types in the game:

Bows are a ranged weapon that can shoot arrows at varying strength and speed. They have slightly lower damage than crossbows, but can exceed crossbows in damage with the Power enchantment.
Crossbows are a ranged weapon that can shoot arrows at any time after being charged in advance. They have slightly longer charging time than bows, but can exceed bows in charging speed with the Quick Charge enchantment. They can also use firework rockets as ammunition.
Arrows are ammunition used by bows and crossbows. When shot by a bow, their damage depends on the charging state of the bow prior to firing. The damage of a arrow fired at maximum charge, called critical charge for bows, is 6-11 randomly for bows and 7-11 randomly for crossbows.
Firework rockets are ammunition used by crossbows that explode on impact with blocks and entities. They deal damage only when crafted with firework stars, with their damage depending on the amount of firework stars used to craft them. The damage of a maxed firework shot by a crossbow is 11-18 randomly.
Snowballs and eggs are projectiles that can be used to knock back mobs, but not players. Snowballs deal damage in addition to their knockback when used against blazes.
Splash potions and lingering potions are projectiles that inflict various effects depending on their type. Splash potions deal their effects on impact, while lingering potions do not, instead leaving a lingering cloud of their effect on the ground.
Fishing rods in Bedrock Edition can be used to knock back entities when attaching.
The values below on the table show the base damage dealt per hit using various weapons. Critical hits do 50% extra damage.

=== Damage by weapon ===
Java Edition:
Damage calculation starts with the weapon's base damage, then adds damage from effects, then multiplies by 1.5 if it's a critical hit, and then adds damage from enchantments.

Bedrock Edition:

=== Attack cooldown ===

When a player swings a weapon or switches to a weapon, they are locked into a cooldown meter that limits how much damage they can deal and requires them to wait before being able to deal maximum damage again. The base damage done depends on the time between attacks, and is also reflected in the height of the held weapon on screen and the attack indicator bar. The fill-level of the attack indicator bar (as a proportion of its total width) is exactly equal to the damage the held weapon would deal if it were used now, in proportion to its maximum damage. Therefore, the attack indicator appears fully charged when the damage dealt after cooldown reaches 100% of the maximum. There are settings for the attack indicators in the options menu. At 84.8% attack cooldown charge, critical hits, sweep attacks, and sprint-knockback attacks become possible.

The attack_speed attribute controls the length of the cooldown time, with the time taken being T = 20 / attack_speed ticks. The damage multiplier is then 0.2 + ((t + 0.5) / T) ^ 2 * 0.8, restricted to the range 0.2 – 1, where t is the number of ticks since the last attack or item switch.
Damage done by enchantments (Sharpness, Smite, and Bane of Arthropods) is also reduced, but not as severely (the multiplier is not squared):

=== Critical hit ===

A critical hit is a type of attack that deals extra damage compared to a regular attack. Critical hits cause small cross-shaped particles to fly out of the target. A critical hit is performed when a player attacks an entity while falling, and increases the damage of the attack by 50% (after strength is applied and before‌[JE  only],​[until: JE Combat Tests] / after‌[BE  only] enchantments or armor are applied).
In Java Edition, critical hits can be performed only if the attack cooldown of the weapon is at 84.8% or higher. Critical hits cannot be performed at the same time as sprint-knockback attacks​[until: JE Combat Tests] . They also cannot be performed while in water, while climbing a ladder or vines (including its variants), while under the effect of Slow Falling or Blindness, while riding a mount, or while flying.

=== Maximum damage values ===
In Survival mode, the maximum damage that can be dealt by a player depends on various factors.
Melee attack
Java Edition

Bedrock Edition

Ranged attack

== Invulnerability timer ==

After sustaining damage from any source, a mob or player turns red for 10 game ticks (0.5 seconds). During this period, the target is invulnerable to most kinds of further damage. For instance, if the player attacks a mob by repeatedly hitting the attack button, attacks that land while the mob is invulnerable deal no damage, and do not reduce the durability of a melee weapon. Unsuccessful attacks also do not anger neutral mobs. This mechanic is called the invulnerability timer.
While invulnerable, any damage less than or equal to the original damage that caused the invulnera
