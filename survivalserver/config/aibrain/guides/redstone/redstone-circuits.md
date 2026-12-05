# Redstone circuits

Category: redstone
Source: https://minecraft.wiki/w/Redstone_circuits
License: CC BY-NC-SA 3.0 (minecraft.wiki)

A redstone circuit is a build that primarily focuses on dealing with logic and redstone signals using redstone. Circuits can be used to transmit redstone signals, perform operations with logic gates, store information, shorten and lengthen redstone signals, make redstone clocks, and more.
A useful distinction can be made between a circuit performing operations on signals (generating, modifying, combining, etc.), and a mechanism using the environment (moving blocks, opening doors, changing the light level, producing sound, etc). Making this distinction allows us to talk about the various circuits separately, and let all players choose whichever circuits are useful for their purposes. The machines controlled by redstone circuits can range from simple devices such as automatic doors and light switches to complex devices such as elevators, automatic farms, or even in-game computers. However, this article provides only an overview of redstone circuits as above. These can be used to control simple mechanisms, or combined as parts of a larger build. Each circuit type on this page has links to its own page, which provides greater detail about them and give schematics for multiple variations of each.
Before working with any but the most basic redstone circuits, an understanding of some basic concepts is required: power, signal strength, redstone ticks, block updates, etc. Some relevant articles are listed below:

The Redstone mechanics article provides more information on these concepts.
The Redstone components article adds a list and description of all blocks that interact with redstone power in general.
The Mechanisms tutorial complements this article with an assortment of mechanism designs using circuits described here.
The Redstone tips tutorial gives general advice about building redstone mechanisms.

== Describing circuits ==
Most circuits are described using Schematic diagrams; some of these require multiple images to show one or two layers per image. See the Help:Schematic page for details on how various blocks and components are represented.

=== Size ===
The wiki describes circuit size (the volume of the rectangular solid it occupies) with the notation of depth × width × height, including support/floor blocks, but not including inputs/outputs.
Another method used for describing circuit size in the Minecraft community is to ignore non-redstone blocks simply used for support (for example, blocks under redstone dust or repeaters). However, this method is unable to distinguish between flat and 1-high circuits, as well as some other circuit differences.
Sometimes it is convenient to compare circuits simply by the area of their footprint (e.g., 3×4 for a circuit three-block wide by four blocks long), or by a single dimension important in a particular context (e.g., length in a sequence of sub-circuits, height in a confined space, etc.).

=== Features ===
Several features may be considered desirable design goals:

1-high
A circuit is 1-high (aka "1-tall") if its vertical dimension is one block high (meaning it can't have any redstone components that require support blocks under them, like redstone dust, repeaters, etc). Also see flat.
1-wide
A circuit is 1-wide if at least 1 of its horizontal dimensions is exactly 1 block wide.
Flat
A circuit is flat if it generally can be laid out on the ground with no components above another (support blocks under components are okay). Flat structures are usually easier for beginners to understand and build, and fit nicely under floors or on top of roofs. Also see 1-high.
Flush
A circuit is flush if it doesn't extend beyond a flat wall, floor, or ceiling and can still provide utility to the other side, though redstone mechanisms can be visible in the wall. Flush is a design goal for piston-extenders, piston doors, etc. Also see hipster and seamless.
Hipster
A circuit is hipster if it is initially hidden behind a flat wall, floor, or ceiling and can still provide utility to the other side. See also flush and seamless.
Instant
A circuit is instant if its output responds immediately to the input (no delay).
Seamless
A circuit is seamless if no redstone components are visible both before and after it completes its task (but it's okay if some are visible during operation). Seamless is a desirable design goal for piston-extenders, piston doors, etc. See also flush and hipster.
Silent
A circuit is silent if it doesn't make noise (such as from piston movement, dispenser/dropper activating when empty, etc.). Silent structures are desirable for traps or peaceful homes.
Stackable
A circuit is stackable if it can be placed directly on top of other copies of itself, and they all can be controlled as a single unit. Also see tileable.
Expandable
A circuit is expandable if it can be placed directly next to other copies of itself, and they all can be controlled as a single unit. Also see tileable.
Tileable
A circuit is tileable if it can be placed directly next to or on top of other copies of itself, and each copy can still be controlled independently. Also see stackable.
Circuits might be described as "2-wide tileable" (tileable every two spaces in one dimension), or "2×4 tileable" (tileable in two directions), etc. Some structures might be described as "alternating tileable", meaning they can be placed next to each other if every other one is flipped or a slightly different design.
Other design goals may include reducing the delay a sub-circuit adds to a larger circuit, reducing the use of resource-expensive components (redstone, nether quartz, etc.), and re-arranging or redesigning a circuit to make it as small as possible.
Some components are not available before a player has access to the Nether, which limits the designs available. In particular, redstone comparators, observers and daylight detectors require nether quartz, which is available only from the Nether. Additionally, redstone lamps require glowstone, which is occasionally available from trading or witches, but is much more plentiful in the Nether.

== Circuit types ==
Although the number of ways to construct circuits is endless, certain patterns of construction occur repeatedly. The following sections attempt to categorize the circuits that have proven useful to the Minecraft community, while the main articles describe the specific circuits that fall into those categories.
Some of these circuits might be used by themselves for simple control of mechanisms, but frequently the player needs to combine them into more complex circuits to meet the needs of a mechanism.

=== Transmission circuit ===

Some aspects of signal transmission can be helpful to understand: transmission types, vertical transmission, repeaters, and diodes.

Vertical transmission
Although horizontal signal transmission is straightforward, vertical transmission involves options and trade-offs.
Redstone staircases
The simplest way but not the best way to transmit signals vertically is by placing redstone dust on blocks diagonally upward, either in a straight staircase of blocks, in a 2×2 spiral of blocks, or in another similar variation. Redstone staircases can transmit signals both upward and downward but can take up much space and require repeaters every 15 blocks.
Redstone ladders
Because glowstone, top slabs, glass, and upside-down stairs can support redstone dust but don't cut redstone dust, signals can be transmitted vertically (upward only) by alternating these blocks in a 2×1 "ladder". Redstone ladders take up less space than redstone staircases, but also require repeaters every 15 blocks. In Bedrock Edition, glass and pistons can be used to create two-way vertical ladders that transmit signals both upward and downward (glowstone, hoppers, and slabs still allow the dust to power upward but not downward).
Torch towers and torch ladders
A redstone torch can power a block above it, or redstone dust beneath it, allowing vertical transmission both upward and downward (different designs are required for each). Because it takes each torch a little time to change state, a torch tower can introduce some delay into a circuit, but no repeaters are necessary. However, every torch inverts the redstone signal (i.e. changes it from powered to unpowered), so having an even number of torches is required.
Observer towers
An observer can power a block of a redstone circuit above or below it, allowing vertical transmission both upward and downward. Placing blocks that can be activated, such as redstone dust, note blocks or doors, both above and below it creates a state change to the block above when the observer is looking downward or to the block below when the observer is looking upward. Repeating this pattern means that updates are chained.
Daylight detector exploiting
You can use daylight detectors to send a Redstone signal downward in 1 tick, but the path needs to be unobstructed by anything. You need to have a piston push a block over the sensor. It detects the change in light and emits a Redstone pulse. This design is extendable upward as far as you want, but you need to have the original hole open to sunlight. It also works only during the day, because it uses shadows to activate, though a second daylight sensor can be employed to compare to and get around this restriction.
Bubble columns
An observer can be used to detect the block update that occurs when a water source changes to a bubble column (or vice versa). When swapping the block below a column of water sources to soul sand or a magma block from some other block, the entire column immediately changes to bubble column blocks. This can be used to quickly transmit a redstone signal upward to an observer facing the top water source/bubble column block.
Wall updating
A setup that can carry a pulse signal downward across any distance involves walls of any type, a piston, and an observer. When a wall block has a solid block on two opposing sides and non-solid blocks (e.g., air) on the other two sides, it takes a flat shape. This is vertically repeatable up to any height. However, when a wall/solid block is placed into one of the two air blocks around a flat wall, the flat wall block and every flat wall block below it are updated to a different version of the wall with a column in the middle. This update is instant and can be detected by an observer watching any flat wall in the tower. The update can be made repeatable by having a regular piston face the flat wall at the top of the tower, since the piston head also triggers the wall update.
Scaffold updating
A signal can be propagated upwards across any distance by using scaffolding supported by a solid block, and extended out over a top trapdoor and then upwards.  An observer placed anywhere on the scaffold tower can then detect the state change when the trapdoor is toggled at the bottom, as it updates the "overhang" state of every scaffold supported by the trapdoor.
Repeater
To "repeat" a signal means to boost it back up to full strength. The easiest way to do this is with a redstone repeater. Variations include:
Instant repeater
Repeats a solid signal without the delay introduced by a redstone repeater.
Two-way repeater
Repeats a signal in both directions.
Comparator
A comparator has two modes: comparing and subtracting. Comparing mode compares the signal strength from the side with the input; if the side signal is stronger than the input signal, the output is off, otherwise it is on. In Subtracting mode, the comparator subtracts the side signal from the input.

Diode
A diode is a one-way circuit that allows a signal to travel in one direction. It is used to protect another circuit from the chance of a signal trying to enter through the output, which could incorrectly change the circuit's state or interfere with its timing. It is also used in a compact circuit to keep one part of the circuit from interfering with another. Common choices for a diode include a redstone repeater or a height elevation to glass‌[Java Edition  only] or 
