# Nether fortress

Category: nether
Source: https://minecraft.wiki/w/Nether_fortress
License: CC BY-NC-SA 3.0 (minecraft.wiki)

A Nether fortress is an uncommon large structure made of Nether bricks found in the Nether, consisting of bridges, corridors, and towers. Nether fortresses are the only place where wither skeletons and blazes spawn. They also contain Nether wart.

== Generation ==
Nether fortresses generate in all Nether biomes.
The Nether is divided into 432×432‌[JE  only]/480×480‌[BE  only] regions, within which the game attempts to generate either a Nether fortress or a bastion remnant. There is a 40%‌[JE  only]/33.3%‌[BE  only] chance for a Nether fortress to be selected. If a bastion remnant is selected for generation within a basalt delta, it is replaced by a Nether fortress, making fortresses the most common in this biome. Each region is separated from the next by a 4 chunk-wide gap to the south and east.
In the following diagrams, the regions are outlined in black, the red areas represent the 4 chunk gap, and the green areas represent the space where Nether fortresses or bastion remnants can generate:

Nether fortresses can generate buried in netherrack. In such a case, the interior is not filled with netherrack; all hallways and passages are clear except for open walkways and bridges. It is possible but rare for glowstone or crimson and warped huge fungi to generate inside the fortress pathways.

== Structure ==

Nether fortresses are large complexes composed of Nether bricks, Nether brick fences or Nether brick stairs supported by pillars that tower high above the lava seas.
The fortress generation starts with a plain four-way crossing centered at chunk coordinates 11, ~, 11 of the designated chunk.
A fortress has two areas, an exterior area of open bridges and an interior area of enclosed corridors. Both the bridges and corridors can end in an unfinished passageway structure or may simply end without elaboration. Fortresses can tunnel through netherrack, giving the exterior areas an appearance of tunnels with Nether brick floor and netherrack walls and ceilings. At broken sections the terrain is not cleared, which may create a tunnel that leads straight into a wall of netherrack.

=== Components ===
Nether fortresses are hardcoded structures that cannot be customized, though they can be generated with /place in Java Edition.

==== Bridge ====

==== Castle ====

=== Bounding boxes ===

The structure bounding box for the 4-way intersection is pictured above (top-down view), and consists of a 19×11×19 volume centered on the floor block in the center of the intersection.
This contrasts many of the other structure bounding boxes as their outlines tend to tightly follow the physical bounds of the structure. Notably, this also means that the fortress supports, which generate outside of that volume and go down to the ground and often into the lava ocean, are not considered part of the fortress for spawning purposes.
The area bounding box is a rectangular box that covers the entire fortress (again, excluding the supports). This is simply the smallest rectangular bounding box that can hold the bounding boxes of all structure pieces in the fortress.

== Mobs ==
Fortresses use a list of possible mobs to spawn that is separate from the rest of the Nether, regardless of the biome the fortress generates in. This includes zombified piglins, skeletons, and magma cubes, as well as two exclusive mobs not found anywhere else: blazes and wither skeletons.

Mobs spawn at a much higher rate if the fortress is surrounded by soul sand valley or warped forest biomes, as hostile mobs in these biomes spawn much less frequently, allowing more hostile mobs to spawn in the fortress‌[JE  only].

=== Java Edition ===
In Java Edition, the spawning algorithm has two checks:

It checks if the spawn coordinates are within the "bounding box" of a single piece (e.g. corridor or walkway) of the fortress. (referred as "structure bounding box" above) In this case the block type of the ground does not matter.
It checks if the spawn coordinates are within the "bounding box" (referred as "area bounding box" above) of the entire fortress and whether the ground consists of Nether bricks (not Nether brick slabs).
If either check passes, it uses the special mob list for fortresses rather than the list for the biome when choosing the mob to spawn. The actual mob spawning proceeds as normal for the mob chosen from this list.

=== Bedrock Edition ===
In Bedrock Edition, instead of spawning anywhere within a structural bounding box, most mobs spawn only in structure spawn locations along varied-length lines spaced apart 4-11 blocks throughout the fortress. They are not set to a particular Y level other than "inside the structure" and are indeed columns several blocks high. They do not require any special type of block, any regular spawnable block suffices.
To identify these spawning columns, glass panes or iron bars can be placed all over the fortress, 1 block above surface blocks. This keeps the mobs stationary. (This technique works in Bedrock because structure spawns occur in the northwest corner of blocks.) Note that these spots may be on top of the raised side blocks, so these side blocks have to be removed before a glass pane grid can be placed.

== Loot ==

Fortresses generate Nether fortress loot with chests in the indoor sections placed at some corridor turns.
In Java Edition and Bedrock Edition, each nether fortress chest contains  items drawn from 2 pools,  with the following distribution:

== Data values ==

=== ID ===
Java Edition:

Bedrock Edition:

=== Config ===
Java Edition:

== Advancements ==

== Videos ==

== History ==

=== Teaser ===

=== Java Edition ===

=== Bedrock Edition ===

=== Legacy Console Edition ===

=== New Nintendo 3DS Edition ===

== Issues ==
Issues relating to "Nether Fortress" are maintained on the bug tracker. Issues should be reported and viewed there.

== Trivia ==
In rare cases, a fortress may not generate any indoor rooms except one single lava room. This usually occurs when a portion of the exterior section of the fortress blocks the exit to the interior section of the lava well room.
Sometimes, two or more fortresses can generate close to or even within one another, creating an even larger cumulative fortress.
There is an opening out of the fortress under the lava well, with a single block of Nether bricks from which the lava spreads out.
The soul sand valley bone blocks and basalt pillars (down to within three blocks as-usual of a walkway) can replace more Nether bricks. Less-often, huge fungi, Nether wart blocks, warped wart blocks, crimson stems, and warped stems can replace Nether brick, most visibly along walls.
A fortress can be seen in the background in the Nether in A Minecraft Movie.

== Gallery ==

=== Screenshots ===

=== Mojang screenshots ===

=== Historical screenshots ===

=== In other media ===

== References ==

== Navigation ==
