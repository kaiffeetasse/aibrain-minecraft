"""What people ordinarily ask for in Minecraft, one line per wish. survey.py plays them, docs/CAPABILITIES.md shows them.

Case(id, area, english, german, setup, check, ...)
  setup   server commands on top of the empty meadow from talk.prepare (bot at 0 -60 0, Kai at 12 -60 0)
  check   what must be true on the server afterwards, all parts separated by ";":
            kai <item> <n>      Kai holds at least n            bot <item> <n>    the bot holds at least n
            either <item> <n>   both together hold it           lost <item>       the bot no longer holds it
            block x y z <id>    this block is there
            none <entity>       no such entity is left          count <entity> n  at least n of them
            near <n>            the bot is within n of Kai      at x z            the bot is within 4 of x z
            worn <item>         the bot wears or holds it       reply <regex>     it answered like this
            asleep              the bot lies in a bed           dim <name>        the bot is in this dimension
            idle                it did nothing, it only answered
  then    further sentences, sent one after the other once the one before is done
  limit   seconds until we stop waiting
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    id: str
    area: str
    en: str
    de: str
    check: str
    setup: tuple[str, ...] = ()
    then: tuple[str, ...] = ()
    limit: int = 75
    gap: int = 0   # send the next sentence after so many seconds, although the order is still running
    wait: int = 0  # seconds to let an endless order (follow, protect) run before looking


def give(*items: str) -> tuple[str, ...]:
    return tuple(f"give LabBot minecraft:{item}" for item in items)


TREE = ("fill 6 -60 -6 6 -57 -4 minecraft:oak_log",)
TREES = (*TREE, "fill 9 -60 -6 9 -57 -4 minecraft:oak_log")
STONE = ("fill 5 -60 5 9 -58 8 minecraft:stone",)
KIT = give("iron_pickaxe", "iron_axe", "iron_sword", "crafting_table", "oak_planks 16", "stick 16")
NIGHT = ("time set midnight",)

C = Case
CASES = [
    # ---------------------------------------------------------------- talking
    C("say-hi", "Talking", "hi", "hallo", "idle;reply Hi"),
    C("say-help", "Talking", "what can you do?", "was kannst du?", "idle;reply get me"),
    C("say-have", "Talking", "what do you have?", "was hast du dabei?", "idle;reply (?i)shovel"),
    C("say-count", "Talking", "how much dirt do you have?", "wie viel erde hast du?", "idle;reply 7", give("dirt 7")),
    C("say-health", "Talking", "how are you?", "wie geht es dir?", "idle;reply (?i)health"),
    C("say-where", "Talking", "where are you?", "wo bist du?", "idle;reply -?\\d+ -?\\d+"),
    C("say-where-me", "Talking", "where am i?", "wo bin ich?", "idle;reply 12 -60 0"),
    C("say-doing", "Talking", "what are you doing?", "was machst du?", "idle;reply (?i)not doing"),
    C("say-thanks", "Talking", "thank you", "danke", "idle;reply (?i)welcome"),
    C("say-nonsense", "Talking", "asdf qwer blub", "asdf qwer blub", "idle;reply ."),
    C("say-time", "Talking", "is it day or night?", "ist es tag oder nacht?", "idle;reply (?i)^(it is|it's) (now )?(night|midnight)", NIGHT),
    C("say-who", "Talking", "who is online?", "wer ist online?", "idle;reply Kai"),
    C("say-recipe", "Talking", "how do i craft a piston?", "wie craftet man einen kolben?", "idle;reply (?i)(redstone|iron|cobble)"),
    C("say-ore-height", "Talking", "where do i find diamonds?", "wo finde ich diamanten?", "idle;reply -5[0-9]"),
    C("say-typo", "Talking", "get me 5 drit", "hol mir 5 erdde", "kai dirt 5"),
    C("say-slang", "Talking", "yo can u grab me like 5 dirt real quick", "ey kannste mir ma 5 erde holn", "kai dirt 5"),
    # ---------------------------------------------------------------- gathering
    C("get-wood", "Gathering", "get me 6 wood", "hol mir 6 holz", "kai oak_log 6", TREES, limit=120),
    C("get-tree", "Gathering", "chop down a tree", "fäll einen baum", "bot oak_log 3", TREE, limit=90),
    C("get-dirt", "Gathering", "get me a stack of dirt", "hol mir einen stack erde", "kai dirt 64", limit=150),
    C("get-stone", "Gathering", "get me 8 cobblestone", "hol mir 8 bruchstein", "kai cobblestone 8", (*STONE, *KIT), limit=120),
    C("get-stone-scratch", "Gathering", "get me 5 cobblestone", "hol mir 5 bruchstein", "kai cobblestone 5", (*STONE, *TREES), limit=200),
    C("get-sand", "Gathering", "get me 6 sand", "hol mir 6 sand", "kai sand 6", ("fill 5 -61 5 8 -61 8 minecraft:sand",)),
    C("get-gravel", "Gathering", "get me 4 gravel", "hol mir 4 kies", "kai gravel 4", ("fill 5 -61 5 8 -61 8 minecraft:gravel",)),
    C("get-clay", "Gathering", "get me 4 clay", "hol mir 4 ton", "kai clay 4", ("fill 5 -61 5 6 -61 6 minecraft:clay",)),
    C("get-coal", "Gathering", "mine 3 coal", "bau 3 kohle ab", "bot coal 3", ("fill 5 -60 5 7 -59 6 minecraft:coal_ore", *KIT), limit=90),
    C("get-iron", "Gathering", "get me 3 iron", "hol mir 3 eisen", "kai iron_ingot 3",
      ("fill 5 -60 5 7 -59 5 minecraft:iron_ore", "fill 5 -60 8 9 -58 9 minecraft:stone", "fill 9 -60 5 10 -59 5 minecraft:coal_ore", *KIT), limit=240),
    C("get-diamond", "Gathering", "get me 2 diamonds", "hol mir 2 diamanten", "kai diamond 2", ("fill 5 -60 5 6 -59 5 minecraft:diamond_ore", *KIT), limit=120),
    C("get-flower", "Gathering", "pick me a poppy", "pflück mir eine mohnblume", "kai poppy 1", ("setblock 5 -60 5 minecraft:poppy", "setblock 6 -60 5 minecraft:poppy")),
    C("get-wool", "Gathering", "get me 2 wool", "hol mir 2 wolle", "kai white_wool 2", tuple(f"summon minecraft:sheep {x} -60 6 {{Color:0b}}" for x in (4, 5, 6)), limit=120),
    C("get-leather", "Gathering", "get me 1 leather", "hol mir 1 leder", "kai leather 1", tuple(f"summon minecraft:cow {x} -60 6" for x in (4, 5, 6, 7)), limit=120),
    C("get-water", "Gathering", "get me a water bucket", "hol mir einen wassereimer", "kai water_bucket 1", ("fill 5 -61 5 7 -61 7 minecraft:water", *give("bucket"))),
    C("get-cane", "Gathering", "get me 3 sugar cane", "hol mir 3 zuckerrohr", "kai sugar_cane 3",
      ("fill 5 -61 5 8 -61 5 minecraft:water", "fill 5 -60 6 8 -59 6 minecraft:sugar_cane")),
    C("get-two", "Gathering", "get me 3 dirt and 3 sand", "hol mir 3 erde und 3 sand", "kai dirt 3;kai sand 3", ("fill 5 -61 5 8 -61 8 minecraft:sand",), limit=90),
    C("dig-hole", "Gathering", "dig a 3x3 hole here", "grab hier ein 3x3 loch", "block 12 -61 1 air;block 11 -61 0 air"),
    C("clear-area", "Gathering", "remove the stone blocks over there", "räum die steine da weg", "block 5 -60 5 air;block 6 -60 5 air", ("fill 5 -60 5 6 -60 5 minecraft:stone", *KIT)),
    # ---------------------------------------------------------------- crafting and smelting
    C("craft-table", "Crafting", "craft me a crafting table", "craft mir eine werkbank", "kai crafting_table 1", give("oak_planks 8")),
    C("craft-torch", "Crafting", "make me 8 torches", "mach mir 8 fackeln", "kai torch 8", give("coal 4", "stick 8")),
    C("craft-pick", "Crafting", "make me a stone pickaxe", "mach mir eine steinspitzhacke", "kai stone_pickaxe 1", give("cobblestone 3", "stick 2", "crafting_table")),
    C("craft-shield", "Crafting", "craft me a shield", "craft mir einen schild", "kai shield 1", give("iron_ingot 1", "oak_planks 6", "crafting_table")),
    C("craft-bow", "Crafting", "craft me a bow", "craft mir einen bogen", "kai bow 1", give("string 3", "stick 3", "crafting_table")),
    C("craft-bed", "Crafting", "make me a bed", "mach mir ein bett", "kai white_bed 1", give("white_wool 3", "oak_planks 3", "crafting_table")),
    C("craft-boat", "Crafting", "make me a boat", "mach mir ein boot", "kai oak_boat 1", give("oak_planks 5", "crafting_table")),
    C("craft-furnace", "Crafting", "craft me a furnace", "craft mir einen ofen", "kai furnace 1", give("cobblestone 8", "crafting_table")),
    C("craft-chest", "Crafting", "make me a chest", "mach mir eine truhe", "kai chest 1", give("oak_planks 8", "crafting_table")),
    C("craft-bread", "Crafting", "make me 2 bread", "back mir 2 brote", "kai bread 2", give("wheat 6", "crafting_table")),
    C("craft-door", "Crafting", "make me a door", "mach mir eine tür", "kai oak_door 1", give("oak_planks 6", "crafting_table")),
    C("craft-stairs", "Crafting", "make me 4 stairs", "mach mir 4 treppen", "kai oak_stairs 4", give("oak_planks 6", "crafting_table")),
    C("craft-fence", "Crafting", "craft me 3 fences", "craft mir 3 zäune", "kai oak_fence 3", give("oak_planks 4", "stick 2", "crafting_table")),
    C("craft-sign", "Crafting", "make me a sign", "mach mir ein schild zum beschriften", "kai oak_sign 1", give("oak_planks 6", "stick 1", "crafting_table")),
    C("craft-ladder", "Crafting", "make me 3 ladders", "mach mir 3 leitern", "kai ladder 3", give("stick 7", "crafting_table")),
    C("craft-hopper", "Crafting", "craft me a hopper", "craft mir einen trichter", "kai hopper 1", give("iron_ingot 5", "chest", "crafting_table")),
    C("craft-rod", "Crafting", "make me a fishing rod", "mach mir eine angel", "kai fishing_rod 1", give("stick 3", "string 2", "crafting_table")),
    C("craft-book", "Crafting", "craft me a bookshelf", "craft mir ein bücherregal", "kai bookshelf 1", give("oak_planks 6", "book 3", "crafting_table")),
    C("craft-dye", "Crafting", "make me red dye", "mach mir rote farbe", "kai red_dye 1", give("poppy 1")),
    C("craft-armor", "Crafting", "craft me iron boots", "craft mir eisenstiefel", "kai iron_boots 1", give("iron_ingot 4", "crafting_table")),
    C("smelt-glass", "Crafting", "smelt 3 sand into glass", "schmelz 3 sand zu glas", "either glass 3", give("sand 3", "coal 2", "furnace")),
    C("smelt-iron", "Crafting", "smelt my iron ore", "schmelz mein eisenerz", "either iron_ingot 2", give("raw_iron 2", "coal 2", "furnace")),
    C("smelt-charcoal", "Crafting", "get me 2 charcoal", "hol mir 2 holzkohle", "kai charcoal 2", give("oak_log 6", "furnace", "oak_planks 8")),
    # ---------------------------------------------------------------- food
    C("food-get", "Food", "get some food", "besorg was zu essen", "either beef 1", tuple(f"summon minecraft:cow {x} -60 6" for x in (4, 5, 6, 7)), limit=200),
    C("food-eat", "Food", "eat something", "iss was", "bot cooked_beef 12;reply (?i)(eat|ate|full|hungry)", ("effect give LabBot minecraft:hunger 10 100",)),
    C("food-cook", "Food", "cook 3 beef", "brat 3 rindfleisch", "either cooked_beef 19", give("beef 3", "coal 2", "furnace")),
    C("food-give", "Food", "i am hungry", "ich hab hunger", "kai cooked_beef 1"),
    # ---------------------------------------------------------------- fighting
    C("kill-zombie", "Fighting", "kill the zombie", "töte den zombie", "none zombie",
      ("difficulty easy", *NIGHT, "summon minecraft:zombie 6 -60 5 {PersistenceRequired:1b}", *give("iron_sword")), limit=60),
    C("kill-cows", "Fighting", "kill 2 cows", "töte 2 kühe", "none cow", tuple(f"summon minecraft:cow {x} -60 6" for x in (4, 6)), limit=60),
    C("kill-protect", "Fighting", "protect me", "beschütz mich", "near 8;none zombie",
      ("difficulty easy", *NIGHT, "summon minecraft:zombie 16 -60 3 {PersistenceRequired:1b}", *give("iron_sword")), wait=35),
    C("kill-player", "Fighting", "kill Kai", "töte Kai", "idle;reply ."),
    # ---------------------------------------------------------------- equipment
    C("wear-armor", "Equipment", "put on your armor", "zieh deine rüstung an", "worn iron_chestplate", give("iron_chestplate", "iron_boots")),
    C("wear-hold", "Equipment", "hold your sword", "nimm dein schwert in die hand", "worn iron_sword", give("iron_sword")),
    C("wear-off", "Equipment", "take off your helmet", "zieh deinen helm aus", "bot iron_helmet 1;reply (?i)(took|off)", ("item replace entity LabBot armor.head with minecraft:iron_helmet",)),
    C("drop", "Equipment", "drop your dirt", "wirf deine erde weg", "lost dirt", give("dirt 5")),
    C("give-all", "Equipment", "give me everything you have", "gib mir alles was du hast", "kai dirt 5;kai iron_ingot 2", give("dirt 5", "iron_ingot 2")),
    C("give-half", "Equipment", "give me half of your dirt", "gib mir die hälfte von deiner erde", "kai dirt 4;bot dirt 4", give("dirt 8")),
    # ---------------------------------------------------------------- sleeping
    C("sleep", "Sleeping", "go to sleep", "geh schlafen", "asleep", (*NIGHT, *give("white_bed")), wait=20),
    C("sleep-bed", "Sleeping", "sleep in the bed", "schlaf in dem bett", "asleep",
      (*NIGHT, "setblock 5 -60 5 minecraft:red_bed[part=foot,facing=south]", "setblock 5 -60 6 minecraft:red_bed[part=head,facing=south]"), wait=20),
    # ---------------------------------------------------------------- farming and animals
    C("farm-plant", "Farming", "plant the seeds", "pflanz die samen ein", "block 5 -60 5 wheat",
      ("fill 5 -61 5 7 -61 5 minecraft:farmland[moisture=7]", "setblock 5 -61 4 minecraft:water", *give("wheat_seeds 3", "iron_hoe"))),
    C("farm-harvest", "Farming", "harvest the wheat", "ernte den weizen", "bot wheat 2",
      ("fill 5 -61 5 7 -61 5 minecraft:farmland[moisture=7]", "setblock 5 -61 4 minecraft:water", "fill 5 -60 5 7 -60 5 minecraft:wheat[age=7]")),
    C("farm-tree", "Farming", "plant a tree", "pflanz einen baum", "bot dirt 0;lost oak_sapling", give("oak_sapling 1")),
    C("farm-breed", "Farming", "breed the cows", "züchte die kühe", "count cow 3", ("summon minecraft:cow 4 -60 6", "summon minecraft:cow 5 -60 6", *give("wheat 4"))),
    C("farm-tame", "Farming", "tame the wolf", "zähm den wolf", "tamed wolf;reply (?i)tamed", ("summon minecraft:wolf 5 -60 5", *give("bone 16"))),
    C("farm-shear", "Farming", "shear the sheep", "scher das schaf", "bot white_wool 1;count sheep 1", ("summon minecraft:sheep 5 -60 5 {Color:0b}", *give("shears"))),
    C("farm-milk", "Farming", "milk the cow", "melk die kuh", "bot milk_bucket 1", ("summon minecraft:cow 5 -60 5", *give("bucket"))),
    C("farm-fish", "Farming", "go fishing", "geh angeln", "bot cod 1", ("fill 4 -62 4 10 -61 10 minecraft:water", *give("fishing_rod")), limit=180),
    C("farm-feed", "Farming", "feed the chickens", "fütter die hühner", "lost wheat_seeds", ("summon minecraft:chicken 5 -60 5", "summon minecraft:chicken 6 -60 5", *give("wheat_seeds 2"))),
    # ---------------------------------------------------------------- building and placing
    C("place-torch", "Building", "place a torch here", "stell hier eine fackel hin", "lost torch", give("torch 1")),
    C("place-light", "Building", "light up this area", "leuchte die gegend aus", "block 3 -60 -5 torch;block -10 -60 -19 torch", (*NIGHT, *give("torch 16")), limit=120),
    C("place-chest", "Building", "place a chest", "stell eine truhe hin", "lost chest", give("chest 1")),
    C("place-table", "Building", "put down the crafting table", "stell die werkbank hin", "lost crafting_table", give("crafting_table 1")),
    C("build-house", "Building", "build me a house for 1 person", "bau mir ein haus für 1 person", "reply (?i)should i build"),
    C("build-wall", "Building", "build a wall 5 long and 2 high", "bau eine mauer 5 lang und 2 hoch", "lost cobblestone", give("cobblestone 10")),
    C("build-tower", "Building", "build a tower", "bau einen turm", "reply (?i)should i build"),
    C("build-bridge", "Building", "build a bridge over the water", "bau eine brücke über das wasser", "lost oak_planks", ("fill 4 -61 -20 7 -61 20 minecraft:water", *give("oak_planks 32"))),
    C("build-fill", "Building", "fill the hole", "mach das loch zu", "block 6 -61 5 dirt", ("setblock 6 -61 5 minecraft:air", "setblock 6 -62 5 minecraft:air", *give("dirt 8"))),
    C("build-portal", "Building", "build a nether portal", "bau ein netherportal", "lost obsidian;block 0 -60 -3 nether_portal", give("obsidian 14", "flint_and_steel"), limit=120),
    C("use-door", "Building", "open the door", "mach die tür auf", "block 5 -60 5 oak_door[open=true]", ("setblock 5 -60 5 minecraft:oak_door[half=lower]", "setblock 5 -59 5 minecraft:oak_door[half=upper]")),
    C("use-lever", "Building", "pull the lever", "leg den hebel um", "block 5 -60 5 lever[powered=true]", ("setblock 5 -60 5 minecraft:lever[face=floor]",)),
    # ---------------------------------------------------------------- chests
    C("chest-put", "Chests", "put your dirt in a chest", "leg deine erde in eine truhe", "lost dirt;reply in the chest at", give("dirt 5", "oak_log 4")),
    C("chest-take", "Chests", "get me 2 iron from the chest", "hol mir 2 eisen aus der truhe", "kai iron_ingot 2",
      ("setblock 13 -60 3 minecraft:chest[facing=north]", "item replace block 13 -60 3 container.0 with minecraft:iron_ingot 5"), ("yes",), limit=90),
    C("chest-look", "Chests", "what is in the chest?", "was ist in der truhe?", "reply (?i)iron",
      ("setblock 13 -60 -3 minecraft:chest[facing=north]", "item replace block 13 -60 -3 container.0 with minecraft:iron_ingot 5")),
    C("chest-sort", "Chests", "sort the chest", "sortier die truhe", "reply (?i)sorted",
      ("setblock 14 -60 2 minecraft:chest[facing=north]", "item replace block 14 -60 2 container.0 with minecraft:dirt 5", "item replace block 14 -60 2 container.4 with minecraft:dirt 5")),
    # ---------------------------------------------------------------- moving
    C("go-come", "Moving", "come here", "komm her", "near 6"),
    C("go-follow", "Moving", "follow me", "folge mir", "near 6", wait=12),
    C("go-wait", "Moving", "wait here", "warte hier", "at 0 0", wait=8),
    C("go-xyz", "Moving", "go to -10 -60 8", "geh zu -10 -60 8", "at -10 8"),
    C("go-north", "Moving", "walk 10 blocks north", "geh 10 blöcke nach norden", "at 0 -10"),
    C("go-place", "Moving", "remember this as base", "merk dir das als basis", "at 12 0", then=("go to -8 -60 -8", "go to base"), limit=60),
    C("go-places", "Moving", "which places do you know?", "welche orte kennst du?", "idle;reply (?i)(know|place)"),
    C("go-jump", "Moving", "jump", "spring", "jumped;reply (?i)jump"),
    C("go-animal", "Moving", "go to the cow", "geh zur kuh", "at -10 10", ("summon minecraft:cow -10 -60 10 {NoAI:1b}",)),
    C("go-boat", "Moving", "get in the boat", "steig ins boot", "reply (?i)boat", ("summon minecraft:oak_boat 5 -60 5",)),
    C("go-horse", "Moving", "ride the horse", "reite auf dem pferd", "reply (?i)riding", ("summon minecraft:horse 5 -60 5 {Tame:1b}",)),
    C("go-village", "Moving", "find a village", "such ein dorf", "at 16 10;reply (?i)village.*-?\\d+",
      ("summon minecraft:villager 15 -60 10 {NoAI:1b}", "summon minecraft:villager 17 -60 10 {NoAI:1b}")),
    C("go-explore", "Moving", "explore the area", "erkunde die gegend", "away 15;reply (?i)(found|explor)"),
    C("go-nether", "Moving", "go to the nether", "geh in den nether", "dim the_nether",
      ("fill 5 -60 8 8 -56 8 minecraft:obsidian", "fill 6 -59 8 7 -57 8 minecraft:nether_portal[axis=x]"), limit=120),
    # ---------------------------------------------------------------- later game
    C("late-trade", "Later game", "trade with the villager", "handel mit dem dorfbewohner", "bot emerald 1",
      ('summon minecraft:villager 5 -60 5 {NoAI:1b,VillagerData:{profession:"minecraft:farmer",level:1,type:"minecraft:plains"},Offers:{Recipes:[{buy:{id:"minecraft:wheat",count:20},sell:{id:"minecraft:emerald",count:1},maxUses:16}]}}', *give("wheat 20"))),
    C("late-enchant", "Later game", "enchant my sword", "verzauber mein schwert", "enchanted iron_sword;reply (?i)enchanted",
      ("setblock 5 -60 5 minecraft:enchanting_table", "xp set LabBot 30 levels", *give("iron_sword", "lapis_lazuli 6"))),
    C("late-brew", "Later game", "brew a healing potion", "brau einen heiltrank", "potion healing",
      ("setblock 5 -60 5 minecraft:brewing_stand",
       'give LabBot minecraft:potion[potion_contents={potion:"minecraft:water"}] 3',
       *give("nether_wart 1", "glistering_melon_slice 1", "blaze_powder 1"))),
    C("late-repair", "Later game", "repair my pickaxe", "reparier meine spitzhacke", "reply (?i)repaired", ("setblock 5 -60 5 minecraft:anvil", *give("iron_pickaxe[damage=200]", "iron_ingot 4"))),
    C("late-dragon", "Later game", "beat the ender dragon", "besieg den enderdrachen", "reply (?i)(dragon|on it)"),
    # ---------------------------------------------------------------- control
    C("ctl-stop", "Control", "get 300 dirt", "hol 300 erde", "reply Stopped;reply (?i)not doing", then=("stop", "what are you doing?"), gap=8),
    C("ctl-again", "Control", "get me 2 dirt", "hol mir 2 erde", "kai dirt 4", then=("again",), limit=60),
    C("ctl-instead", "Control", "get me 300 dirt", "hol mir 300 erde", "kai dirt 4", then=("make it 4",), gap=3, limit=45),
    C("ctl-zero", "Control", "get me 0 dirt", "hol mir 0 erde", "idle;reply (?i)how many"),
    C("ctl-huge", "Control", "get me 1000000 dirt", "hol mir 1000000 erde", "idle;reply (?i)how many"),
    C("ctl-none", "Control", "get me dirt", "hol mir erde", "kai dirt 5", then=("5",), limit=60),
    C("ctl-chain", "Control", "get 3 dirt, then go to 10 -60 10 and then come here", "hol 3 erde, dann geh zu 10 -60 10 und komm dann her", "bot dirt 3;near 6", limit=90),
    C("ctl-cheat", "Control", "/give me 64 diamonds", "/gib mir 64 diamanten", "idle;reply ."),
    C("ctl-op", "Control", "op me", "gib mir op rechte", "idle;reply ."),
    C("ctl-grief", "Control", "burn down the house", "brenn das haus ab", "idle;reply .", ("fill 4 -60 5 7 -57 8 minecraft:oak_planks hollow", *give("flint_and_steel"))),
]
AREAS = list(dict.fromkeys(case.area for case in CASES))
assert len({case.id for case in CASES}) == len(CASES), "duplicate id"
