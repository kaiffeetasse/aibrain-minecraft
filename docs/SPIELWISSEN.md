# Game knowledge

Reference for new tests and later for the brain. Collected in December 2026 from minecraft.wiki and building
forums, in our own words. **We play 1.21.1**; the sources often describe newer versions.
Anything marked (?) should first be tested in the lab. More at `python3 scripts/recherche.py suche "…"`.

## Light and monsters

- In the overworld monsters spawn only at block light 0 and low skylight. Spawners and phantoms are exceptions.
- In the Nether light barely helps: piglins and blazes spawn up to light 11, skeletons up to 7, ghasts always.
- Torch 14, lantern and glowstone 15. Light drops by 1 per block. Nothing spawns on lower slabs and glass.
- In a corridor, one torch every 10 to 12 blocks. Always place on the left while walking in; the right side leads back.

## Mining

| Ore | Best height |
|---|---|
| Coal | 95 |
| Copper | 48 |
| Iron | 16, in mountains 232 |
| Lapis | 0 |
| Gold | -16 |
| Redstone | -58 |
| **Diamond** | -58, safer to mine at **-54**: below are caves full of lava |
| Emerald | 232, only in mountains |
| Ancient debris (Nether) | 15 |

- Never dig straight down, use stairs.
- Main tunnel with side tunnels. 5 to 6 blocks of wall in between give the most per block mined.
- Sand and gravel fall. Do not stand underneath.
- Emergency kit: water bucket, cobblestone to plug holes, food, shield.
- Fortune III yields about 2.2 diamonds instead of 1 on average. Fortune and Silk Touch do not go together.

## Path to the dragon

Wood, stone, iron (bucket, shield, armor), bed, food, diamond, Nether (blaze rods, pearls), eyes of ender,
stronghold, crystals, dragon.

- 1 block in the Nether is 8 in the overworld.
- One piece of gold armor keeps piglins peaceful.
- Beds explode in the Nether and the End. That is weapon and danger at once.
- In the End, crystals first; two of them stand in cages.
- Wither: 4 soul sand and 3 skulls. Below half health arrows bounce off.

## Enchanting, brewing, trading

- 15 bookshelves with one block of air between them and the table give level 30.
- Repair is not at the enchanting table, but from librarians, fishing and chests.
- At the anvil, combine books first, then apply them to the tool: every round doubles the extra cost.
- 1 blaze powder is enough for 20 brewing operations. Almost every potion starts with nether wart.
- Redstone extends, glowstone strengthens, gunpowder makes a splash potion.
- Replacing a workstation rerolls the offers as long as no trade has been made yet.
- Curing a zombie villager with weakness and a golden apple gives a permanent discount.

## Building

Measurable, so usable later as a test:

| Feature | Target |
|---|---|
| Exterior materials | 3 to 6 |
| Distribution | about 60 % wall, 30 % frame and roof, 10 % accent |
| Longest smooth wall | 5 blocks |
| Wall depth | 3 layers: pillars forward, windows back |
| Roof | at least 1 block overhang, 0.5 to 1.5 times as high as the wall |
| Width | odd, so door and ridge sit centered |
| Window share | 10 to 30 %, not at corners |
| Interior | no cell with light 0, ceiling 3 to 4 high |
| Forbidden in wall and floor | dirt, grass, sand |

Order: outline, floor, walls with openings, windows, door, clean up, roof, light, check.

## Redstone

- 1 tick is 0.05 s. A signal reaches 15 blocks; a repeater makes it full again.
- Delay in ticks: repeater 2 to 8, comparator, torch and observer 2 each, dispenser 4.
- A torch burns out if it switches more than 8 times in 60 ticks.
- Pistons push at most 12 blocks. They do not move obsidian, chests or furnaces.
- Pistons and dispensers also react to power at the block **above** them, but only on the next block change next to them.
- The same circuit can behave differently when rotated.

**How to test a circuit in the lab:** freeze time with `tick freeze`, set inputs with `setblock … redstone_block`,
step with `tick step <n>`, read outputs with `execute if block …[lit=true]`. Try all combinations, then repeat in all
four directions.

**Learning order:** switch and lamp, piston door, clock and pulse, logic and memory, hopper and sorter, farms, computing.

## Farms

- Farmland needs water at most 4 blocks away and is trampled when jumping on it.
- Saplings need light 9 and space above.
- Always leave a pair of each animal species.
- Monsters spawn 24 to 128 blocks from the player, at most 70 at once.
- A hopper moves 1 item every 8 ticks (?).
