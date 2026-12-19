"""Turn a sentence into stages, a follow-up question or "unklar" (unclear). Rules, no model, 0 tokens.

A sentence only counts as understood if every word is understood. Otherwise "get 10 wood from the red chest" could
become a wrong order because the chest detail falls through the cracks. English and German commands are accepted.
"""
from __future__ import annotations

import re
from dataclasses import replace, dataclass, field
from typing import Iterable

HOECHSTENS = 1000  # mehr passt mit Werkzeug und Beifang nicht sicher ins Inventar
WOERTER = {
    "log": "holz baumstamm baumstämme stamm stämme", "planks": "bretter brett holzbretter", "stick": "stock stöcke",
    "cobblestone": "bruchstein bruchsteine cobble pflasterstein", "stone": "stein steine", "dirt": "erde",
    "sand": "sand", "gravel": "kies", "clay_ball": "ton", "glass": "glas", "coal": "kohle", "charcoal": "holzkohle",
    "red_dye": "rotfarbstoff rotfarbe rotefarbe",
    "iron_ingot": "eisen eisenbarren", "gold_ingot": "gold goldbarren", "copper_ingot": "kupfer kupferbarren",
    "diamond": "diamant diamanten", "emerald": "smaragd smaragde", "redstone": "redstone", "obsidian": "obsidian",
    "lapis_lazuli": "lapis lapislazuli", "flint": "feuerstein", "torch": "fackel fackeln",
    "crafting_table": "werkbank", "furnace": "ofen", "chest": "truhe truhen kiste kisten", "bed": "bett betten",
    "ladder": "leiter leitern", "bucket": "eimer", "water_bucket": "wassereimer", "lava_bucket": "lavaeimer",
    "shears": "schere", "flint_and_steel": "feuerzeug", "shield": "schild", "bow": "bogen", "arrow": "pfeil pfeile",
    "boat": "boot", "bread": "brot brote", "wheat": "weizen", "wheat_seeds": "weizensamen samen",
    "carrot": "karotte karotten möhren", "potato": "kartoffel kartoffeln", "sugar_cane": "zuckerrohr",
    "apple": "apfel äpfel", "wool": "wolle", "leather": "leder", "feather": "feder federn", "string": "faden fäden",
    "bone": "knochen", "bone_meal": "knochenmehl", "gunpowder": "schwarzpulver", "ender_pearl": "enderperle enderperlen",
    "cooked_beef": "steak steaks", "cooked_porkchop": "schweinefleisch", "cooked_chicken": "hähnchen",
    "paper": "papier", "book": "buch bücher", "hopper": "trichter", "rail": "schiene schienen", "minecart": "lore",
    "netherrack": "netherrack", "glowstone": "glowstone leuchtstein", "quartz": "quarz",
    "egg": "ei eier", "milk": "milch", "cookie": "keks kekse", "cake": "kuchen", "pumpkin_pie": "kürbiskuchen",
    "golden_apple": "goldapfel goldäpfel", "baked_potato": "ofenkartoffel ofenkartoffeln", "pumpkin": "kürbis kürbisse",
    "rotten_flesh": "zombiefleisch", "slime_ball": "schleimball schleimbälle", "blaze_rod": "lohenrute lohenruten",
    "ender_eye": "enderauge enderaugen", "cactus": "kaktus kakteen", "bamboo": "bambus",
    "diamond_block": "diamantblock diamantblöcke", "iron_block": "eisenblock eisenblöcke", "gold_block": "goldblock goldblöcke",
    "netherite_ingot": "netherit netheritbarren", "stone_bricks": "steinziegel", "glass_pane": "glasscheibe glasscheiben",
    "glass_bottle": "glasflasche glasflaschen", "lantern": "laterne laternen", "campfire": "lagerfeuer",
    "fishing_rod": "angel angeln", "crossbow": "armbrust", "compass": "kompass", "clock": "uhr", "map": "karte",
    "lead": "leine leinen", "tnt": "tnt dynamit", "piston": "kolben", "sticky_piston": "klebekolben",
    "observer": "beobachter", "dispenser": "werfer", "dropper": "spender", "lever": "hebel", "repeater": "verstärker",
    "anvil": "amboss", "enchanting_table": "zaubertisch", "bookshelf": "bücherregal bücherregale",
    "brewing_stand": "braustand", "ender_chest": "endertruhe", "barrel": "fass fässer", "smoker": "räucherofen",
    "blast_furnace": "schmelzofen", "jukebox": "plattenspieler", "note_block": "notenblock", "painting": "gemälde bild",
    "item_frame": "rahmen", "flower_pot": "blumentopf", "door": "tür türen tuer", "stairs": "treppe treppen",
    "fence": "zaun zäune", "trapdoor": "falltür falltüren", "poppy": "mohnblume mohnblumen", "dandelion": "löwenzahn",
}
STOFFE = {"wooden": "holz", "stone": "stein", "iron": "eisen", "golden": "gold", "diamond": "diamant"}
WERKZEUGE = {"pickaxe": "spitzhacke spitzhacken", "axe": "axt äxte", "shovel": "schaufel schaufeln",
             "sword": "schwert schwerter", "hoe": "hacke hacken"}
RUESTUNG = {"helmet": "helm helme", "chestplate": "brustplatte brustpanzer brustplatten", "leggings": "hose beinschutz",
            "boots": "stiefel"}
for _stoff, _wort in STOFFE.items():
    for _teil, _namen in (WERKZEUGE if _stoff in ("wooden", "stone") else WERKZEUGE | RUESTUNG).items():
        WOERTER[f"{_stoff}_{_teil}"] = " ".join(_wort + _name for _name in _namen.split())
# Ein Wort fuer mehrere Gegenstaende: "Eisenruestung" sind vier Teile. Jedes Teil wird einzeln geholt und gemessen.
SETS = {f"{stoff}_{art}": [f"{stoff}_{teil}" for teil in teile] for stoff in STOFFE
        for art, teile in (("armor", RUESTUNG), ("tools", WERKZEUGE)) if art == "tools" or stoff not in ("wooden", "stone")}
SLANG = {"dia": "diamant", "dias": "diamant", "diamanten": "diamant", "eiserne": "eisen", "goldene": "gold"}
SET = re.compile(r"(?:(?:full|volle?|komplette?s?|ganze?s?|alle)\s+)*(?:(?P<stoff>" + "|".join(STOFFE.values()) + r")\s?)?"
                 r"(?:(?P<armor>rüstung(?:en)?)|(?P<tools>werkzeuge?))(?:\s+aus\s+(?P<aus>" + "|".join(STOFFE.values()) + "))?")
NAME = {wort: name for name, woerter in WOERTER.items() for wort in woerter.split()}
EINZELN = re.compile(r".*_(?:pickaxe|axe|shovel|sword|hoe|helmet|chestplate|leggings|boots|dye)|crafting_table|furnace|bed|"
                     r"shield|bow|boat|shears|flint_and_steel|(?:water_|lava_)?bucket|fishing_rod|crossbow|compass|clock|"
                     r"map|anvil|enchanting_table|brewing_stand|cake|smoker|blast_furnace|jukebox")
ZAHLEN = {wort: zahl for zahl, woerter in enumerate(
    ("null", "ein eine einen eins einem nen ne", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn", "elf",
     "zwölf")) for wort in woerter.split()} | {"zwanzig": 20, "dreißig": 30, "fünfzig": 50, "hundert": 100, "tausend": 1000}
EINHEITEN = {"stack": 64, "stacks": 64, "dutzend": 12, "million": 10 ** 6, "millionen": 10 ** 6}
VERBEN = set("hol hole holen bring bringe bringen besorg besorge besorgen sammel sammle sammeln gib geben craft crafte "
             "craften mach mache machen farm farme farmen brauche brauch will möchte hätte "
             "krieg kriege".split())
FUELLWOERTER = set("bitte mal eben schnell kannst könntest du gerade jetzt doch dir stück stücke gern gerne pls "
                   "please danke hey".split())
EINES = re.compile(r"\b(?:an?|eine?[nrs]?) ")
FUER_SPIELER = {"mir", "uns", "ich", "wir"}
# B2: steht vor STOPP. "warte" allein und "bleib stehen" bleiben Stopp.
WARTEN = re.compile(r"(?:warte|bleib)(?: bitte| mal| kurz)* (?:(?:hier|da|dort)(?: bitte)?(?: auf mich)?|auf mich)(?: bitte)?")
STOPP = re.compile(r"(?:st+o+p+|halt|warte|hör auf|hoer auf|aufhören|abbrechen|abbruch|brich ab|"
                   r"bleib(?: hier)?(?: stehen)?)\b|"
                   r"(?:(?:nein|ach|och|ne)[, ]+)*(?:(?:lass|vergiss) (?:das|es)|schluss|genug|egal|nein|nicht|(?:doch )?(?:lieber )?nicht)"
                   r"(?: sein| jetzt| damit| bleiben)*$")
STATUS = re.compile(r"(?:was (?:machst|tust) du|status|wie weit bist du|wo bist du)\b")
DANKE = re.compile(r"(?:vielen |ok |super )?(?:danke|dankeschön|thx)(?: schön| dir| sehr| blockmate)*")
NOCHMAL = re.compile(r"(?:bitte )?(?:das (?:gleiche|selbe) )?(?:noch ?mal|noch ?einmal)(?: bitte| das gleiche| dasselbe)?")
WEITER = re.compile(r"(?:mach(?:e)?|arbeite|und)? ?weiter(?: machen| so)?")
# Fragen an ihn selbst. Beantwortet aus dem letzten Blick auf den Koerper.
INVENTAR = re.compile(r"(?:was (?:hast|trägst) du(?: alles| noch| so)*(?: dabei| im inventar| bei dir| in der tasche)?|"
                      r"(?:zeig(?: mir)? )?(?:dein )?inventar)")
BEFINDEN = re.compile(r"wie geht(?:['’ ]?e?s)?(?: es)?(?: dir)?(?: so)?|alles (?:ok|okay|gut|klar)(?: bei dir)?|hast du hunger|"
                      r"wie ?viele? (?:leben|herzen|hunger) hast du(?: noch)?|lebst du noch|bist du (?:ok|okay|verletzt)")
WIE_VIEL = re.compile(r"wie ?viele? (.+?) hast du(?: noch| dabei| schon)*|"
                      r"hast du (?:noch |schon |genug |etwas |ein(?:e|en)? )*(.+?)(?: dabei)?")
WO = re.compile(r"wo (?:ist|steckt|liegt) (.+)|wo (bin ich)")
HILFE = re.compile(r"was kannst du(?: alles| so| denn)*|hilfe|help|befehle")
UHRZEIT = re.compile(r"(?:is it(?: now| currently)? )?(?:day or night|night or day)|"
                     r"(?:is it(?: now| currently)?|ist es(?: jetzt| gerade)?) "
                     r"(?:day or night|night or day|day|night|tag oder nacht|nacht oder tag|tag|nacht)")
ONLINE = re.compile(r"who(?:'s| is) online|who else is online|wer ist online|wer spielt(?: gerade)?(?: noch)? mit")
TRUHE_INHALT = re.compile(r"what(?:'s| is) in (?:(?:the|this|that) )?(?:chest|box)|"
                          r"was ist in (?:der|dieser|deren|meiner) (?:truhe|kiste)")
TRUHE_SORTIEREN = re.compile(r"(?:sort|tidy) (?:the |this |that )?(?:chest|box)|"
                             r"sortier(?:e)? (?:die |diese |deine )?(?:truhe|kiste)")
ESSEN = re.compile(r"(?:iss|iß|esse|friss)(?: bitte)? (?:was|etwas)")
SCHLAFEN = re.compile(r"(?:geh(?:e)? )?(?:schlafen(?: gehen)?|ins bett(?: gehen)?|zu bett(?: gehen)?)|"
                      r"schlaf(?:e)?(?: (?:im|in dem|in deinem|in dein) bett)?|leg dich(?: ins bett)?(?: schlafen)?")
ANZIEHEN = re.compile(r"(?:(?:zieh|ziehe|setz|setze) (?:dir )?(?:deine? |die |ne )?(?:rüstung|armor)(?: an)?|"
                      r"rüste dich aus|leg (?:deine? |die )?rüstung an)")
AUSZIEHEN = re.compile(r"(?:zieh|ziehe|nimm|nehme) (?:deine?n? |den |die |das )?"
                       r"(helm|brustplatte|brustpanzer|hose|beinschutz|stiefel)(?: aus| ab)?")
HALTEN = re.compile(r"(?:halte?|nimm|nimmst) (?:deine?n? |das |die |den )?"
                    r"(schwert|spitzhacke|axt|schaufel|hacke|schild)(?: in (?:die|der) hand)?")
RUESTUNGSTEILE = {"helm": "helmet", "brustplatte": "chestplate", "brustpanzer": "chestplate",
                 "hose": "leggings", "beinschutz": "leggings", "stiefel": "boots"}
WERKZEUG_ENDUNG = {"schwert": "sword", "spitzhacke": "pickaxe", "axt": "axe", "schaufel": "shovel",
                   "hacke": "hoe", "schild": "shield"}
SPRINGEN = re.compile(r"jump(?: once)?|spring(?:e)?|hüpf(?:e)?")
PLATZIEREN = re.compile(r"(?:stell|stelle|setz|setze|leg|lege|pack|packe) (?:hier |da |dort )?"
                        r"(?:(?:eine?n?|die|der|das|deine?n?|meine?n?)\s+)?(?P<was>.+?)"
                        r"(?:\s+(?:hier|da|dort|hin|ab))*")
BAUM = re.compile(r"(?:chop|cut) (?:down )?(?:a |one |the )?tree|"
                  r"(?:fäll|fälle|falle|hau|haue) (?:einen |den )?baum(?: um)?")
PFLANZEN = re.compile(r"plant (?:a |the |some )?(?:tree|sapling)|pflanz(?:e)? (?:einen )?baum(?: ein)?")
ERNTE = re.compile(r"(?:harvest|reap|collect) (?:the |some |ripe )?(?:wheat|crops)|"
                   r"ernt(?:e)? (?:den |die |das |reifen )?(?:weizen|pflanzen|feld|feldfrucht|ernte)")
SAEN = re.compile(r"plant (?:the |some |a )?(?:seeds?|wheat seeds?|weizensamen)|"
                  r"pflanz(?:e)? (?:die |ein paar |etwas )?(?:samen|weizensamen)(?: ein| aus)?")
LOCH = re.compile(r"(?:dig|grab|grabe|buddel|buddle) (?:hier |da |dort )?(?:a |an |ein |eine |einen )?"
                  r"(\d)x(\d) (?:hole|loch|grube)(?: hier| da| dort| here| there)?")
WEGRAEUMEN = re.compile(r"(?:remove|clear|break) (?:the |those |these |some )?(?:stone|cobblestone)(?: blocks?)?"
                        r"(?: over there| there| here)?|"
                        r"räum(?:e)? (?:die |den |das )?(?:steine?|bruchstein)(?: da| dort| hier)?(?: weg)?|"
                        r"entfern(?:e)? (?:die )?(?:steine?|bruchstein)")
FUELLEN = re.compile(r"fill (?:the |this |that )?(?:hole|pit)|"
                     r"füll(?:e)? (?:das |die |den )?(?:loch|grube)(?: zu| auf)?|"
                     r"mach(?:e)? (?:das |die )?(?:loch|grube) zu")
MAUER = re.compile(r"(?:bau|baue|baust) (?:mir |uns )?(?:eine |einen |ein )?(?:mauer|wand) (\d+) "
                   r"(?:blöcke |block )?(?:lang) (?:und )?(\d+) (?:blöcke |block )?(?:hoch)")
BRUECKE = re.compile(r"(?:bau|baue|baust) (?:mir |uns )?(?:eine |einen |ein )?(?:brücke|bruecke)"
                     r"(?: über (?:das |den |die )?wasser)?")
PORTAL = re.compile(r"(?:build|make|construct) (?:a |me |us )?(?:nether )?portal|"
                    r"(?:bau|baue|baust) (?:mir |uns )?(?:ein )?(?:netherportal|nether portal|portal)")
TUER = re.compile(r"(?:open|öffne|oeffne|mach(?:e)?) (?:die |eine )?tür(?: auf)?")
HEBEL = re.compile(r"(?:zieh|ziehe|leg|lege|drück|druecke|betätige) (?:den )?hebel(?: um)?")
DORF = re.compile(r"(?:find|look for|search for|locate) (?:a |the )?village|such(?:e)? (?:ein |das )?dorf")
ERKUNDEN = re.compile(r"(?:explore|scout) (?:the |this |the whole )?(?:area|surroundings)|"
                      r"erkund(?:e)? (?:die |mal die )?gegend")
LICHT = re.compile(r"(?:light|brighten) (?:up )?(?:this |the |the whole )?(?:area|place|spot|room)|"
                   r"leucht(?:e)? (?:hier |mal |bitte )?(?:die |das )?(?:gegend|fläche|flaeche|umgebung|ecke|area)(?: aus)?|"
                   r"mach(?:e)? (?:hier |es )?(?:licht|hell)(?: an)?|"
                   r"beleucht(?:e)? (?:die |das )?(?:gegend|fläche|flaeche|umgebung|ecke|area)")
ZUECHTEN = re.compile(r"(?:breed|mate) (?:the |my |your )?(?P<was>cows?|sheep|pigs?|chickens?|rabbits?)|"
                      r"zücht(?:e)? (?:die |meine |deine )?(?P<de>kühe|kuehe|schafe|schweine|hühner|huehner|hasen|kaninchen)")
FUETTERN = re.compile(r"feed (?:the |my |your )?(?P<was>chickens?|cows?|pigs?|sheep)|"
                      r"fütter(?:e)? (?:die |meine |deine )?(?P<de>hühner|huehner|kühe|kuehe|schweine|schafe)")
ZAHMEN = re.compile(r"tame (?:the |that )?(?P<was>wolf|wolves)|"
                    r"zähm(?:e)? (?:den |die |das )?(?P<de>wolf|wölfe|woelfe)")
ANGLEN = re.compile(r"(?:go )?fish(?:ing)?|catch (?:a |some )?fish|geh(?:e)? (?:angeln|fischen)|angel(?:n)?")
HANDELN = re.compile(r"(?:trade|barter) with (?:the |a |that )?villager|"
                     r"handel(?:e)? mit (?:dem |einem |diesem )?dorfbewohner")
VERZAUBERN = re.compile(r"(?:verzauber(?:e)?|bezauber(?:e)?) (?:mein(?:e|en)? |das |die |den )?"
                        r"(?P<was>schwert|spitzhacke|axt|schaufel|hacke|helm|brustplatte|brustpanzer|hose|beinschutz|stiefel)")
VERZAUBERN_ENDUNG = {"schwert": "sword", "spitzhacke": "pickaxe", "axt": "axe", "schaufel": "shovel", "hacke": "hoe",
                     "helm": "helmet", "brustplatte": "chestplate", "brustpanzer": "chestplate",
                     "hose": "leggings", "beinschutz": "leggings", "stiefel": "boots"}
BRAUEN = re.compile(r"(?:brew|make|prepare) (?:a |an )?healing potion|brau(?:e)? (?:einen |ein )?heiltrank")
MELKEN = re.compile(r"(?:milk|milch|melk|melke) (?:die |eine |den )?(?:kuh|kühe|kuehe|cow|cows)")
ZU_TIER = re.compile(r"(?:geh|gehe|lauf|laufe|reise|renn) (?:zu|zum|zur|nach) "
                     r"(?:dem |der |den |die |das )?(?P<was>[a-zäöüß]+)")
MOB_WOERTER = {
    "cow": "cow", "cows": "cow", "kuh": "cow", "kühe": "cow", "kuehe": "cow", "rind": "cow", "rinder": "cow",
    "zombie": "zombie", "zombies": "zombie",
    "sheep": "sheep", "schaf": "sheep", "schafe": "sheep",
    "pig": "pig", "pigs": "pig", "schwein": "pig", "schweine": "pig",
    "chicken": "chicken", "chickens": "chicken", "huhn": "chicken", "hühner": "chicken", "huehner": "chicken",
    "rabbit": "rabbit", "rabbits": "rabbit", "hase": "rabbit", "hasen": "rabbit", "kaninchen": "rabbit",
    "horse": "horse", "horses": "horse", "pferd": "horse", "pferde": "horse",
    "skeleton": "skeleton", "skeletons": "skeleton", "skelett": "skeleton", "skelette": "skeleton",
    "creeper": "creeper", "creepers": "creeper",
    "spider": "spider", "spiders": "spider", "spinne": "spider", "spinnen": "spider",
    "enderman": "enderman", "endermen": "enderman",
    "villager": "villager", "villagers": "villager", "dorfbewohner": "villager",
}
MOB_IDS = set(MOB_WOERTER.values())
TOETEN = re.compile(r"(?:töte?|toete?|erschlag(?:e)?) (?:(?:den|die|das|einen|eine|ein)\s+)?"
                    r"(?:(?P<zahl>\d+)\s+)?(?P<was>[a-zäöüß]+)")
ORTE = re.compile(r"(?:welche orte|was für orte) kennst du(?: alles| so)*|(?:deine )?orte")
# Orte, Richtungen und Dimensionen
ZAHLEN_ORT = r"-?\d{1,7}[\s,/]+(?:-?\d{1,4}[\s,/]+)?-?\d{1,7}"
MERKEN = re.compile(rf"(?:merke? dir|speichere?)\s+(?:(?P<ort>{ZAHLEN_ORT})|(?:das|die|den|diesen|diese|dir|hier|ort|stelle|platz|\s)+)"
                    r"(?:\s*als\s+(?P<name>.+))?|(?:das )?hier ist (?P<ist>(?:mein|unser|die|der|das)\w* .+|(?:zuhause|zu hause|daheim))")
VERGISS = re.compile(r"vergiss (?!das$|es$)(?:den ort )?(.+)")
GEH = r"(?:geh|gehe|lauf|laufe|reise|komm)"
ZUM_ORT = re.compile(GEH + r"\s+(?:zurück\s+)?(?:(?:zu|zur|zum|nach|an|in)\s+)?(.+)")
DIMENSIONEN = {"NETHER": ("the_nether", "nether hölle"), "OVERWORLD": ("overworld", "oberwelt overworld"),
               "END": ("the_end", "end ende")}
WELT = {wort: name for name, (_, woerter) in DIMENSIONEN.items() for wort in woerter.split()}
IN_DIMENSION = re.compile(GEH + r"\s+(?:zurück\s+)?(?:in\s+(?:den|die|das)|ins|zum|zur)\s+(" + "|".join(WELT) + r")(?: zurück)?")
IM = re.compile(r"\s+(?:im|in der)\s+(" + "|".join(WELT) + ")$")
HOEHE = re.compile(r"(?:" + GEH + r"|grab|grabe|buddel|buddle)\s+(?:(?:dich|runter|hoch|rauf|nach unten|nach oben)\s+)*"
                   r"(?:auf|bis|zu)\s+(?:auf\s+)?(?:höhe|y|ebene|level)\s*=?\s*(-?\d{1,3})")
RICHTUNGEN = {"norden": (0, -1), "süden": (0, 1), "osten": (1, 0), "westen": (-1, 0)}
RICHTUNG = re.compile(GEH + r"\s+(\d{1,5})\s*(?:blöcke|block|schritte|meter|m)?\s*(?:weiter\s+)?(?:nach|richtung)\s+("
                      + "|".join(RICHTUNGEN) + ")")
# B20.3: "leg 10 Holz in die Truhe", "lager dein Eisen ein". Welche Truhe, entscheidet der Koerper
LEGEN = r"(?:lege?|packe?|tue?|stecke?|lagere?|räume?|verstaue?)"
ABLEGEN = re.compile(LEGEN + r"\s+(?P<was>.+?)\s+(?:(?:in|zu)\s+(?:(?:1|die|der|eine|einer|ne|deine|deiner|unsere|unserer)\s+)?"
                     r"(?:truhen?|kisten?)(?: rein| ein| hier)?|ein)")
PROVIANT = re.compile(r"cooked_\w+|bread|(?:enchanted_)?(?:golden_)?(?:apple|carrot)|baked_potato|cookie|pumpkin_pie|"
                      r"melon_slice|sweet_berries|dried_kelp|\w+_(?:stew|soup)")
ES = {"es", "das", "sie", "die", "ihn", "alles davon"}
ALLES_DAVON = re.compile(r"(?:(?:all(?:e|es|en)?|deine?n?|das|die|den|ganze[sn]?|gesamte[sn]?|restliche[sn]?)\s+)+(?P<was>.+)")
# "hol 10 Holz, dann komm her": vor jedem neuen Verb faengt ein neuer Teil an
TEILE = re.compile(r"\s*(?:[,;.]|\bund\b)?\s*\b(?:dann|danach|anschließend)\b\s*|"
                   r"\s*(?:[,;]|\bund\b)\s+(?=(?:" + GEH + r"|folge?|hole?|bringe?|gib|besorge?|crafte?|mache?|samm(?:el|le)|"
                   + LEGEN + r")\b)")
BRING_ES = re.compile(r"(?:bringe?|gib) (?:sie|es|das|ihn|die|alles)(?: (?:mir|uns|her|zu mir))*(?: zu (\w{1,16}))?")
GIB = r"(?:gib|bringe?|schenke?)\s+(?:mir\s+|uns\s+)?"
ALLES = re.compile(GIB + r"alles(?: was (?:du )?(?:dabei )?hast| aus deinem inventar| her)?")
BESITZ = re.compile(GIB + r"(?:(?P<halb>(?:die )?hälfte)\s+(?:von\s+|vom\s+)?(?:deine[mnrs]?\s+|dem\s+|des\s+)?|"
                    r"(?:all(?:e|es|en)?\s+|deine?n?\s+|das\s+|ganze[sn]?\s+|gesamte[sn]?\s+|restliche[sn]?\s+)+)(?P<was>.+?)"
                    r"(?:\s+(?:das|die|was) (?:du )?(?:dabei )?hast)?")
ARTIKEL = re.compile(r"^(?:(?:mein|dein|unser|der|die|das|dem|den|dir|ein)(?:e|er|es|em|en)?\s+)+")
HEIM = {"hause", "zu hause", "heim", "daheim", "home", "nach hause", "haus"}
ORT = re.compile(r"(?:geh|gehe|lauf|laufe|reise)\s+(?:zu|nach)?\s*(?:x\s*=\s*)?(-?\d{1,7})[\s,/]+(?:y\s*=\s*)?(-?\d{1,7})"
                 r"(?:[\s,/]+(?:z\s*=\s*)?(-?\d{1,7}))?")
ORT_XZ = re.compile(r"(?:geh|gehe|lauf|laufe|reise)\s+(?:zu|nach)?\s*x\s*=?\s*(-?\d{1,7})[\s,/]+z\s*=?\s*(-?\d{1,7})")
ZU_SPIELER = re.compile(r"(?:geh|gehe|lauf|laufe|reise|komm)\s+(?:zu|nach)\s+(\w{1,16})")
FOLGE_SPIELER = re.compile(r"(?:folge?|begleite)\s+(\w{1,16})")
# B3: beim Spieler bleiben und abwehren, was ihn angreift
SCHUETZE = re.compile(r"(?:beschütze?|beschuetze?|pass auf)\s+(\w{1,16})(?:\s+auf)?")
ENDLOS = ("folgen", "schuetzen")  # hoeren nie von selbst auf, also nur als letzte Etappe
# B12: Haus nach Beschreibung. Den Plan macht der Koerper (Design.java), gebaut wird erst nach dem Ja.
PERSONEN = 6  # wie Design.MOST
HOLZARTEN = {"oak": "eiche, eichenholz", "spruce": "fichte, fichtenholz", "birch": "birke, birkenholz",
             "jungle": "tropenholz, dschungelholz", "acacia": "akazie, akazienholz", "dark_oak": "schwarzeiche, dunkle eiche",
             "mangrove": "mangrove, mangrovenholz", "cherry": "kirsche, kirschholz"}
HOLZ = {wort_: art for art, woerter in HOLZARTEN.items() for wort_ in woerter.split(", ")}
ZAHLEN_WORT = "|".join(sorted(ZAHLEN, key=len, reverse=True))
PERSONEN_WORT = r"(?:personen|person|leute|spieler|menschen|people|persons|players)"
BAUEN = re.compile(r"(?:(?:kannst|könntest) du |bitte )*(?:(?P<verb>bau|baue|errichte)\s+)?(?:mir |uns |dir |mal |bitte )*"
                   r"(?:ein|eine|einen)?\s*(?:kleine?s? |neue?s? |schöne?s? )*(?P<was>haus|hütte|huette|unterkunft)"
                   r"(?:\s+(?:für|fuer)\s+(?:(?P<wen>mich|uns)"
                   r"|(?P<zahl>(?:-?\d+|" + ZAHLEN_WORT + r"))(?:\s+" + PERSONEN_WORT + r")?"
                   r"|(?P<zahl2>\w+)\s+" + PERSONEN_WORT + r"))?"
                   r"(?:\s+aus\s+(?P<holz>[a-zäöü ]+?))?(?P<ende>\s+bauen)?(?: bitte)?")
AUS_TRUHE = re.compile(r"(?P<rest>.+?) aus (?:der|dieser|deiner|meiner|einer) (?:truhe|kiste)(?: hier| da| neben mir)?")
JA = re.compile(r"(?:ja|jo|jap|jep|jawohl|klar|ok|okay|gerne?|los|mach(?:e)? (?:das|es|mal)|bau(?:e)? (?:es|das|los)"
                r"|bau(?:e)? (?:es|das) (?:hier|da|dort)(?: wo du (?:gerade )?(?:bist|stehst))?"
                r"|bau(?:e)? (?:es|das) wo du (?:gerade )?(?:bist|stehst))"
                r"(?: bitte| gerne?| los| mach| klar)*")
NEIN = re.compile(r"(?:nein|ne|nö|nee|lieber nicht|doch nicht|nicht bauen|lass (?:es|das)|bau (?:es|das) nicht)(?: danke| bitte)*")
KANN = ("I can do things like: \"get me 64 wood\", \"come here\", \"follow me\", \"wait here\", \"protect me\", "
        "\"go to 100 64 -20\", \"remember this as base\", \"go to the Nether\", \"build a house for 2 people\", "
        "\"what do you have?\", \"stop\".")
KEIN_ZUHAUSE = "I don't know your home yet. Stand somewhere and say \"remember this as home\"."
GREETING = re.compile(r"^(?:hi|hello|hey|yo|hiya|howdy|hallo|servus)(?: (?:there|bro|mate|blockmate))?$")
GREETING_ANTWORT = ("Hi! I'm Blockmate. Tell me what to do, for example \"get me 64 wood\", \"come here\", "
                    "or \"what do you have?\".")

# English command adapter: translate common English sentences into the existing rule grammar.
EN_NUMBERS = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
              "eight": "8", "nine": "9", "ten": "10", "eleven": "11", "twelve": "12", "twenty": "20",
              "thirty": "30", "forty": "40", "fifty": "50", "hundred": "100", "thousand": "1000"}
EN_WOOD = {"oak": "eiche", "spruce": "fichte", "birch": "birke", "jungle": "tropenholz", "acacia": "akazie",
           "dark oak": "schwarzeiche", "mangrove": "mangrove", "cherry": "kirsche"}
EN_DIR = {"north": "norden", "south": "süden", "east": "osten", "west": "westen"}
EN_HINT = re.compile(r"\b(?:the|me|my|your|please|can|could|would|get|fetch|collect|gather|mine|chop|cut|craft|make|"
                     r"obtain|bring|give|deliver|take|come|follow|wait|protect|guard|defend|go|walk|run|travel|return|"
                     r"remember|forget|what|which|where|how|yes|no|yeah|nope|sure|ok|okay|stop|halt|cancel|abort|enough|hi|put|store|stash|deposit|"
                     r"hello|hey|thanks|thank|help|again|repeat|continue|keep|build|construct|from|with|out|and|then|"
                     r"blocks?|north|south|east|west|height|level|torch|torches|wood|logs?|planks?|sticks?|iron|"
                     r"diamond|stone|dirt|sand|bread|apples?|wheat|seeds|carrots?|potato(?:es)?|eggs?|buckets?|shield|"
                     r"bow|arrows?|boats?|beds?|chests?|furnace|cobblestone|coal|gold|copper|obsidian|leather|wool|"
                     r"feathers?|string|bones?|flint|shears|paper|books?|cake|cookie|milk|glass|lantern|campfire|"
                     r"compass|clock|map|lead|tnt|piston|anvil|barrel|smoker|painting|armor|armour|tools|"
                     r"pickaxes?|swords?|axes?|shovels?|hoes?|helmets?|chestplates?|leggings|boots|eat|eating|"
                     r"sleep|sleeping|kill|slay|hunt)\b")

def _en_numbers(s: str) -> str:
    s = re.sub(r"\bhalf (?:a |an )?stack\b", "halber stack", s)
    s = re.sub(r"\b(" + "|".join(EN_NUMBERS) + r")\b", lambda m: EN_NUMBERS[m[1]], s)
    s = re.sub(r"\b(?:a|an) stack of\b", "1 stack", s)
    s = re.sub(r"\b(\d+) stacks? of\b", r"\1 stacks", s)
    s = re.sub(r"\b(?:a|an) dozen(?: of)?\b", "1 dutzend", s)
    s = re.sub(r"\b(\d+) dozens?(?: of)?\b", r"\1 dutzend", s)
    return s

def _en_set(m: re.Match) -> str:
    full = "full " if m[1] else ""
    material = {"wooden": "holz", "stone": "stein", "iron": "eisen", "golden": "gold", "gold": "gold",
                "diamond": "diamant"}[m[2]]
    kind = "rüstung" if m[3] in ("armor", "armour") else "werkzeuge"
    return full + material + " " + kind

def _en_items(s: str) -> str:
    s = re.sub(r"\b(?:a |an )?(full|complete) (?:set of )?(wooden|stone|iron|golden|gold|diamond) (armor|armour|tools)\b",
               _en_set, s)
    s = re.sub(r"\b(wooden|stone|iron|golden|gold|diamond) (armor|armour|tools)\b", _en_set, s)
    pairs = [
        (r"\b(?:oak|spruce|birch|jungle|acacia|dark oak|mangrove|cherry) planks?\b", "bretter"),
        (r"\b(?:oak|spruce|birch|jungle|acacia|dark oak|mangrove|cherry) (?:logs?|wood)\b", "holz"),
        (r"\b(?:wood|woods|logs?)\b", "holz"),
        (r"\bplanks?\b", "bretter"),
        (r"\bsticks\b", "stock"),
        (r"\btorches\b", "fackel"),
        (r"\bdiamonds\b", "diamond"),
        (r"\bemeralds\b", "emerald"),
        (r"\bapples\b", "apple"),
        (r"\bcarr?ots\b", "karotte"), (r"\bcarrots\b", "karotte"),
        (r"\bpotatoes\b", "kartoffel"),
        (r"\beggs\b", "ei"),
        (r"\b(?:feathers)\b", "feder"),
        (r"\bbones\b", "knochen"),
        (r"\b(?:water|lava) buckets?\b", lambda m: "wassereimer" if m[0].startswith("water") else "lavaeimer"),
        (r"\bflint and steel\b", "feuerzeug"),
        (r"\bsugar cane\b", "zuckerrohr"),
        (r"\bred dye\b", "rotfarbstoff"),
        (r"\bwheat seeds\b", "weizensamen"),
        (r"\bseeds\b", "weizensamen"),
        (r"\bbuckets\b", "eimer"),
        (r"\bbeds\b", "bett"),
        (r"\bchests\b", "truhe"),
        (r"\bboats\b", "boot"),
        (r"\barrows\b", "pfeil"),
        (r"\bbooks\b", "buch"),
        (r"\bcookies\b", "keks"),
        (r"\b(?:oak logs?|spruce logs?)\b", "holz"),
        (r"\b(?:red|blue|yellow|white|black|green|brown|pink|gray|grey|cyan|purple|orange|light blue|lime|magenta) wool\b", "wolle"),
        (r"\biron\b(?!\s+(?:ingot|ore|block|nugget|helmet|chestplate|leggings|boots|sword|pickaxe|axe|shovel|hoe))", "iron_ingot"),
        (r"\bgold\b(?!\s+(?:ingot|ore|block|nugget|helmet|chestplate|leggings|boots|sword|pickaxe|axe|shovel|hoe))", "gold_ingot"),
        (r"\bcopper\b(?!\s+(?:ingot|ore|block))", "copper_ingot"),
    ]
    for pattern, replacement in pairs:
        s = re.sub(pattern, replacement, s)
    return s

def _en_clause(s: str) -> str:
    s = " ".join(s.split()).strip(" ,;.")
    s = re.sub(r"\b(?:please|pls)\b", "", s)
    s = re.sub(r"\bsome\b", "", s)
    s = re.sub(r"\b(?:a|an) (?!stack\b|dozen\b)(?=(?:(?:wooden|stone|iron|golden|gold|diamond) )?"
               r"(?:torch|pickaxe|sword|axe|shovel|hoe|helmet|chestplate|leggings|boots|shield|bow|boat|bed|bucket|"
               r"crafting table|furnace|chest|apple|bread|carrot|potato|egg|diamond|emerald|iron|gold|copper)\b)", "1 ", s)
    s = " ".join(s.split())
    # Short intents
    if re.fullmatch(r"(?:yes|yeah|yep|yup|sure|ok|okay|alright|go ahead|do it|sounds good"
                    r"|build it(?: (?:here|there|where you (?:are|stand)(?: standing)?))?)(?: please)?", s):
        return "ja"
    if re.fullmatch(r"(?:no|nope|nah|not now|never mind|forget it|cancel|abort|enough)(?: thanks)?", s):
        return "nein" if s.startswith(("no", "nope", "nah", "not")) else "stopp"
    if re.fullmatch(r"(?:stop|halt|freeze|pause)(?: it| now)?", s):
        return "stopp"
    if re.fullmatch(r"(?:thanks|thank you|thx|cheers)(?: a lot| so much| bro)?", s):
        return "danke"
    if re.fullmatch(r"(?:again|repeat(?: it)?|do it again|one more time)(?: please)?", s):
        return "nochmal"
    if re.fullmatch(r"(?:continue|keep going|go on|carry on|resume)(?: please)?", s):
        return "mach weiter"
    if m := re.fullmatch(r"(?:make it|instead|rather|prefer|do) (\d+)(?: please)?", s):
        return f"lieber {m[1]}"
    # Questions and status
    if re.fullmatch(r"(?:what|which) (?:can|do) you do(?: for me)?|what are your commands|commands|help(?: me)?", s):
        s = "hilfe"
    elif re.fullmatch(r"what are you doing|what are you up to|what(?:'s| is) your status|status|where are you", s):
        s = "was machst du"
    elif re.fullmatch(r"how are you(?: doing)?|how(?:'s| is) it going|are you (?:ok|okay|alright)|how do you feel", s):
        s = "wie geht es dir"
    elif re.fullmatch(r"what do you have(?: with you| on you)?|what(?:'s| is) in your inventory|show(?: me)? your inventory|inventory", s):
        s = "was hast du dabei"
    elif re.fullmatch(r"(?:what|which) (?:places|locations)(?: do you know)?|(?:your )?places", s):
        s = "welche orte kennst du"
    elif re.fullmatch(r"how (?:much health|(?:many )?(?:hearts|lives|hunger))(?: do you have)?|are you hungry|do you have hunger", s):
        s = "hast du hunger" if "hung" in s else "wie viele leben hast du"
    elif m := re.fullmatch(r"how (?:much|many) (.+?)(?: do you have| have you got)(?: left| with you| on you)?", s):
        s = f"wie viel {m[1]} hast du"
    elif m := re.fullmatch(r"(?:do )?you have (?:any |some |a |an )?(.+)", s):
        s = f"hast du {m[1]}"
    elif m := re.fullmatch(r"where(?:'s| is) (.+)", s):
        s = f"wo ist {m[1]}"
    elif re.fullmatch(r"where am i", s):
        s = "wo bin ich"
    # Places / memory
    elif re.fullmatch(r"(?:this|here) is (?:my |our )?(home|base|camp|mine|base camp)", s):
        s = "das hier ist mein " + re.fullmatch(r"(?:this|here) is (?:my |our )?(.+)", s)[1]
    elif m := re.fullmatch(r"(?:remember|save|mark) (?:this|this place|here)(?: as (?:the )?(.+))?", s):
        s = "merk dir das" + (f" als {m[1]}" if m[1] else "")
    elif m := re.fullmatch(r"(?:remember|save|mark) (-?\d+) (-?\d+) (-?\d+) as (?:the )?(.+)", s):
        s = f"merk dir {m[1]} {m[2]} {m[3]} als {m[4]}"
    elif re.fullmatch(r"(?:remove|clear|break) (?:the |those |these |some )?(?:stone|cobblestone)(?: blocks?)?"
                      r"(?: over there| there| here)?", s):
        s = "räum die steine weg"
    elif m := re.fullmatch(r"(?:forget|delete|remove) (?:about )?(?:the )?(.+)", s):
        s = f"vergiss {m[1]}"
    # Building a wall or bridge
    elif m := re.fullmatch(r"(?:build|make|construct) (?:me |us |a |an )?(?:wall|mauer) (\d+) "
                           r"(?:blocks? )?(?:long) (?:and )?(\d+) (?:blocks? )?(?:high)", s):
        s = f"bau eine mauer {m[1]} lang und {m[2]} hoch"
    elif re.fullmatch(r"(?:build|make|construct) (?:me |us |a |an )?(?:bridge|brücke|bruecke)"
                      r"(?: over (?:the )?water)?", s):
        s = "bau eine brücke über das wasser"
    # Building
    elif m := re.fullmatch(r"(?:build|construct|make) (me |us )?(?:a |an )?(house|home|hut|cabin|shelter)"
                           r"(?: for (?:me|us|(\d+) (?:people|persons?|players?)))?"
                           r"(?: (?:out of|from|of|with) (.+))?", s):
        kind = "hütte" if m[2] in ("hut", "cabin", "shelter") else "haus"
        article = "eine" if kind == "hütte" else "ein"
        personen = ""
        if m[3]:
            personen = f" für {m[3]} personen"
        elif " for me" in s:
            personen = " für mich"
        elif " for us" in s:
            personen = " für uns"
        holz = ""
        if m[4]:
            wo = m[4].strip()
            if wo not in ("wood", "wooden", "any"):
                holz = " aus " + EN_WOOD.get(wo, wo)
        s = f"bau {'mir ' if m[1] else ''}{article} {kind}{personen}{holz}"
    # Killing
    elif m := re.fullmatch(r"(?:kill|slay|hunt) (?:(?:the|a|an|some) )?(?:(\d+) )?([a-z]+)", s):
        zahl = f"{m[1]} " if m[1] else ""
        s = f"töte {zahl}{m[2]}"
    # Jumping
    elif re.fullmatch(r"jump(?: once)?|spring", s):
        s = "spring"
    # Equipment
    elif re.fullmatch(r"(?:put on|wear|equip) (?:your |the |some )?(?:armou?r|armor)", s):
        s = "zieh deine rüstung an"
    elif m := re.fullmatch(r"(?:take|pull|put) off (?:your |the )?(helmet|chestplate|leggings|boots)", s):
        deutsch = {"helmet": "helm", "chestplate": "brustplatte", "leggings": "hose", "boots": "stiefel"}[m[1]]
        s = f"zieh deinen {deutsch} aus"
    elif m := re.fullmatch(r"(?:hold|wield) (?:your |the |a )?(sword|pickaxe|axe|shovel|hoe|shield)(?: in (?:your )?hand)?", s):
        deutsch = {"sword": "schwert", "pickaxe": "spitzhacke", "axe": "axt", "shovel": "schaufel",
                   "hoe": "hacke", "shield": "schild"}[m[1]]
        s = f"halte dein {deutsch}"
    # Sleeping
    elif re.fullmatch(r"(?:go to|get some|have some) sleep|sleep(?: in (?:the|your) bed| in bed| now| here)?|"
                      r"go to bed|get in(?:to)? bed", s):
        s = "geh schlafen"
    # Movement
    elif re.fullmatch(r"come(?: here| to me| back| back here)?", s):
        s = "komm her"
    elif m := re.fullmatch(r"come to (\w+)", s):
        s = f"komm zu {m[1]}"
    elif m := re.fullmatch(r"follow(?: (?:me|us)| (\w+))?", s):
        s = f"folge {m[1] or 'mir'}"
    elif re.fullmatch(r"wait here|stay here|stay put|stay", s):
        s = "warte hier"
    elif re.fullmatch(r"wait for me|wait", s):
        s = "warte auf mich" if "for me" in s else "warte"
    elif re.fullmatch(r"(?:protect|guard|defend) (?:me|us)", s):
        s = "beschütz mich"
    elif m := re.fullmatch(r"(?:protect|guard|defend) (\w+)", s):
        s = f"beschütze {m[1]}"
    elif m := re.fullmatch(r"(?:go|walk|run|travel|head|return) (?:back )?(?:in)?to (?:the )?(nether|overworld|end)", s):
        s = {"nether": "geh in den nether", "overworld": "geh in die oberwelt", "end": "geh ins ende"}[m[1]]
    elif m := re.fullmatch(r"(?:go|walk|run|travel|head) (up|down)? ?to (?:height|level|y) (-?\d+)", s):
        prefix = {"up": "hoch ", "down": "runter "}.get(m[1] or "", "")
        s = f"geh {prefix}auf höhe {m[2]}"
    elif m := re.fullmatch(r"(?:go|walk|run|travel|head) (?:to )?(-?\d+)[\s,]+(-?\d+)(?:[\s,]+(-?\d+))?"
                           r"(?: (?:in|to) (?:the )?(nether|overworld|end))?", s):
        ziel = " ".join(z for z in m.groups()[:3] if z)
        extra = f" im {m[4]}" if m[4] else ""
        s = f"geh zu {ziel}{extra}"
    elif m := re.fullmatch(r"(?:go|walk|run|travel|head) (?:to )?x\s*=?\s*(-?\d+)[\s,]+z\s*=?\s*(-?\d+)"
                           r"(?: (?:in|to) (?:the )?(nether|overworld|end))?", s):
        s = f"geh nach x={m[1]} z={m[2]}" + (f" im {m[3]}" if m[3] else "")
    elif m := re.fullmatch(r"(?:go|walk|run|travel|head) (?:to )?(\d+)\s*(?:blocks?|meters?|steps?)?\s*"
                           r"(?:to the )?(north|south|east|west)", s):
        s = f"geh {m[1]} blöcke nach {EN_DIR[m[2]]}"
    elif m := re.fullmatch(r"(?:go|walk|run|travel|head) (north|south|east|west)\s*(?:for)?\s*(\d+)\s*"
                           r"(?:blocks?|meters?|steps?)?", s):
        s = f"geh {m[2]} blöcke nach {EN_DIR[m[1]]}"
    elif re.fullmatch(r"(?:go|walk|run|travel|head|return) (?:back )?home", s):
        s = "geh nach hause"
    elif m := re.fullmatch(r"(?:go|walk|run|travel|head|return|come) (?:back )?to (?:the )?(.+)", s):
        s = f"geh zu {m[1]}"
    # Storing
    elif m := (re.fullmatch(r"(?:put|store|stash|deposit|drop|place) (.+?) (?:away )?(?:in|into|inside) "
                            r"(?:(?:the|1|your|my|our|this) )?(?:chests?|box)", s)
               or re.fullmatch(r"(?:store|stash|deposit) (.+)", s)):
        was = m[1]
        if was in ("it", "them", "that", "those", "this"):
            was = "es"
        elif re.fullmatch(r"(?:everything|all)(?: (?:of )?(?:your |the )?(?:stuff|items|things|inventory))?(?: you have)?", was):
            was = "alles"
        elif viel := re.fullmatch(r"(?:all )?(?:of )?(?:the|your) (.+)|all (.+)", was):
            was = "dein " + (viel[1] or viel[2])
        s = f"leg {was} in die truhe"
    # Placing one block
    elif re.fullmatch(r"(?:find|look for|search for|locate) (?:a |the )?village", s):
        s = "such ein dorf"
    elif re.fullmatch(r"(?:explore|scout)(?: (?:the |this )?(?:area|surroundings))?", s):
        s = "erkunde die gegend"
    elif m := re.fullmatch(r"(?:breed|mate) (?:the |my |your )?(cows?|sheep|pigs?|chickens?|rabbits?)", s):
        deutsch = {"cow": "kühe", "cows": "kühe", "sheep": "schafe", "pig": "schweine", "pigs": "schweine",
                   "chicken": "hühner", "chickens": "hühner", "rabbit": "hasen", "rabbits": "hasen"}[m[1]]
        s = f"züchte die {deutsch}"
    elif m := re.fullmatch(r"feed (?:the |my |your )?(chickens?|cows?|pigs?|sheep)", s):
        deutsch = {"cow": "kühe", "cows": "kühe", "sheep": "schafe", "pig": "schweine", "pigs": "schweine",
                   "chicken": "hühner", "chickens": "hühner"}[m[1]]
        s = f"fütter die {deutsch}"
    elif re.fullmatch(r"tame (?:the |that )?(wolf|wolves)", s):
        s = "zähm den wolf"
    elif re.fullmatch(r"(?:go )?fish(?:ing)?|catch (?:a |some )?fish", s):
        s = "geh angeln"
    elif re.fullmatch(r"(?:trade|barter) with (?:the |a |that )?villager", s):
        s = "handel mit dem dorfbewohner"
    elif re.fullmatch(r"(?:brew|make|prepare) (?:a |an )?healing potion", s):
        s = "brau einen heiltrank"
    elif m := re.fullmatch(r"(?:enchant|bewitch) (?:my |the |a )?(sword|pickaxe|axe|shovel|hoe|helmet|chestplate|leggings|boots)", s):
        deutsch = {"sword": "schwert", "pickaxe": "spitzhacke", "axe": "axt", "shovel": "schaufel", "hoe": "hacke",
                   "helmet": "helm", "chestplate": "brustplatte", "leggings": "hose", "boots": "stiefel"}[m[1]]
        s = f"verzauber mein {deutsch}"
    elif re.fullmatch(r"(?:light|brighten) (?:up )?(?:this |the |the whole )?(?:area|place|spot|room)", s):
        s = "leuchte die gegend aus"
    elif re.fullmatch(r"open (?:the )?door", s):
        s = "mach die tür auf"
    elif re.fullmatch(r"(?:pull|flip|toggle) (?:the )?lever", s):
        s = "leg den hebel um"
    elif m := re.fullmatch(r"(?:place|put down|set down|put) (?:a |an |1 |the |your |my )?(.+?)(?: (?:here|there|down))?", s):
        item = {"torch": "fackel", "chest": "truhe", "crafting table": "werkbank",
                "crafting_table": "werkbank"}.get(m[1], m[1])
        s = f"stell {item} hin"
    # Giving / bringing / getting
    elif re.fullmatch(r"(?:chop|cut) (?:down )?(?:a |one |the )?tree", s):
        s = "fäll einen baum"
    elif re.fullmatch(r"eat(?: something| sth| something to eat)?|have something to eat", s):
        s = "iss was"
    elif re.fullmatch(r"(?:get|fetch|find|grab|bring)(?: me| us)? (?:some |something to )?food", s):
        s = "besorg essen"
    elif re.fullmatch(r"(?:give|hand) (?:me|us) (?:all|everything)(?: (?:you have|you got|of it|that you have))?", s):
        s = "gib mir alles was du hast"
    elif m := re.fullmatch(r"(?:give|hand) (?:me|us) (?:half|half of)(?: of)? (?:your|the)? ?(.+)", s):
        s = f"gib mir die hälfte von deinem {m[1]}"
    elif m := re.fullmatch(r"(?:give|hand) (?:me|us) (?:all |all of )?(?:your|the) (.+)", s):
        s = f"gib mir dein {m[1]}"
    elif m := re.fullmatch(r"(?:give|hand) (?:me|us) (?:your|the) (.+)", s):
        s = f"gib mir dein {m[1]}"
    elif m := re.fullmatch(r"(?:bring|give|deliver|take) (.+?) to (\w+)", s):
        s = f"bring {m[2]} {m[1]}"
    elif m := re.fullmatch(r"(get|fetch|collect|gather|mine|chop|cut|obtain|grab|take|craft|make|bring|give|deliver) (?:me|us) (.+)", s):
        verb = m[1]
        target = {"get": "hol mir", "fetch": "hol mir", "collect": "hol mir", "gather": "hol mir", "mine": "hol mir",
                  "chop": "hol mir", "cut": "hol mir", "obtain": "hol mir", "grab": "hol mir", "take": "hol mir",
                  "craft": "craft mir", "make": "craft mir", "bring": "bring mir", "deliver": "bring mir", "give": "gib mir"}[verb]
        s = f"{target} {m[2]}"
    elif m := re.fullmatch(r"(?:bring|give) (\w+) (.+)", s):
        s = f"{'gib' if s.startswith('give') else 'bring'} {m[1]} {m[2]}"
    elif m := re.fullmatch(r"(get|fetch|collect|gather|mine|chop|cut|obtain|grab|take|craft|make|bring|give|deliver) (.+)", s):
        verb = m[1]
        target = {"get": "hol", "fetch": "hol", "collect": "hol", "gather": "hol", "mine": "hol", "chop": "hol",
                  "cut": "hol", "obtain": "hol", "grab": "hol", "take": "hol", "craft": "craft", "make": "craft",
                  "bring": "bring", "deliver": "bring", "give": "gib"}[verb]
        s = f"{target} {m[2]}"
    # from the chest -> aus der Truhe
    s = re.sub(r"\s+(?:out of|from) (?:the |this |that |a |an )?(?:chest|box)(?: next to me| here| there)?", " aus der truhe", s)
    s = _en_items(s)
    s = re.sub(r"\band\b", "und", s)
    s = re.sub(r"\bthe\b", "", s)
    s = " ".join(s.split()).strip()
    return s

def _english_to_german(s: str) -> str:
    s = " ".join(s.split())
    while re.match(r"^(?:yo|hey|hi|hello|bro|mate|please|pls)[\s,]+", s):
        s = re.sub(r"^(?:yo|hey|hi|hello|bro|mate|please|pls)[\s,]+", "", s)
    s = re.sub(r"\s+(?:please|pls)$", "", s)
    s = re.sub(r"^(?:(?:can|could|would|will) you|do you think you can)\s+", "", s)
    s = _en_numbers(s)
    s = re.sub(r",?\s*\band\s+then\s+", " ,then ", s)
    s = re.sub(r",?\s*\bthen\s+", " ,then ", s)
    s = re.sub(r",?\s+\band\s+(?=(?:come|follow|wait|stay|protect|guard|defend|go|walk|run|travel|return|bring|"
               r"give|get|fetch|collect|gather|mine|chop|cut|craft|make|stop|put|store|stash|deposit)\b)", " ,then ", s)
    parts = [p.strip(" ,") for p in s.split(" ,then ") if p.strip(" ,")]
    return ", dann ".join(_en_clause(part) for part in parts)


@dataclass
class Etappe:
    art: str  # holen, bringen, gehen, kommen, folgen, warten, schuetzen, essen, bauen, truhe, pflanzen, ablegen, schlafen, anziehen, ausziehen, halten, platzieren, toeten, hintier, springen, truhe_lesen, truhe_sortieren, ernten, saen, loch, wegraeumen, fuellen, mauer, bruecke, portal, benutzen, dorf, erkunden, zuechten, fuettern, zahmen, angeln, handeln, verzaubern, brauen
    was: str = ""
    anzahl: int = 0
    ziel: str | list[int] | None = None
    vorhanden: bool = False  # "gib mir 3 Eisen": was er schon hat, zaehlt mit
    dim: str = ""            # gehen: NETHER, OVERWORLD, END oder egal
    relativ: bool = False    # gehen: ziel ist ein Abstand (x, z) von dort, wo er dann steht
    holz: str = ""           # bauen: Holzart, steht schon fest, wenn der Plan gezeigt wird
    titel: str = ""          # bauen: wie der Plan heisst

    def text(self) -> str:
        if self.art == "gehen":
            return self._weg()
        if self.art == "bauen":
            return f"build {self.titel or 'house'} at {' '.join(map(str, self.ziel))}"
        if self.art == "anziehen":
            return "wear armor"
        if self.art == "ausziehen":
            return f"take off {self.was}"
        if self.art == "halten":
            return f"hold {wort(self.was)}"
        if self.art == "platzieren":
            return f"place {wort(self.was)}"
        if self.art == "toeten":
            return f"kill {self.anzahl} {self.was}"
        if self.art == "hintier":
            return f"go to the {self.was}"
        if self.art == "springen":
            return "jump"
        if self.art == "truhe_lesen":
            return f"look in the chest at {' '.join(map(str, self.ziel))}"
        if self.art == "truhe_sortieren":
            return f"sort the chest at {' '.join(map(str, self.ziel))}"
        if self.art == "ernten":
            return f"harvest {self.was}"
        if self.art == "saen":
            return f"plant {wort(self.was)}"
        if self.art == "loch":
            return f"dig a {self.anzahl}x{self.anzahl} hole here"
        if self.art == "wegraeumen":
            return f"clear {self.was} blocks"
        if self.art == "fuellen":
            return f"fill the hole with {wort(self.was)}"
        if self.art == "mauer":
            return f"build a {self.ziel[0]}x{self.ziel[1]} wall"
        if self.art == "bruecke":
            return "build a bridge over the water"
        if self.art == "portal":
            return "build a nether portal"
        if self.art == "benutzen":
            return "open the door" if self.was == "door" else "pull the lever"
        if self.art == "dorf":
            return "find a village"
        if self.art == "erkunden":
            return "explore the area"
        if self.art == "zuechten":
            return f"breed the {self.was}"
        if self.art == "fuettern":
            return f"feed the {self.was}"
        if self.art == "zahmen":
            return f"tame the {self.was}"
        if self.art == "angeln":
            return "go fishing"
        if self.art == "handeln":
            return "trade with the villager"
        if self.art == "verzaubern":
            return f"enchant {self.was}"
        if self.art == "brauen":
            return "brew a healing potion"
        if self.art == "licht":
            return "light up the area"
        was = f"{self.anzahl} {wort(self.was)}"
        if self.art == "truhe":
            return f"get {was} from the chest" + (f" at {' '.join(map(str, self.ziel))}" if self.ziel else "")
        if self.art == "ablegen":
            return f"put {was} in a chest"
        return {"holen": f"get {was}", "bringen": f"bring {was} to {self.ziel}", "kommen": f"come to {self.ziel}",
                "folgen": f"follow {self.ziel}", "warten": "wait here", "schuetzen": f"protect {self.ziel}", "essen": "get food",
                "pflanzen": "replant trees", "schlafen": "sleep"}[self.art]

    def _weg(self) -> str:
        ziel = self.ziel if isinstance(self.ziel, list) else []
        if self.relativ:
            name = next(name for name, (x, z) in RICHTUNGEN.items() if (x * ziel[0] + z * ziel[1]) > 0)
            name = {"norden": "north", "süden": "south", "osten": "east", "westen": "west"}[name]
            return f"walk {abs(ziel[0] + ziel[1])} blocks {name}"
        if self.was:
            return f"go to {self.was.capitalize()}"
        wo = {"NETHER": " in the Nether", "OVERWORLD": " in the Overworld", "END": " in the End"}.get(self.dim, "")
        if not ziel:
            return {"NETHER": "go to the Nether", "OVERWORLD": "go to the Overworld", "END": "go to the End"}[self.dim]
        return (f"go to height {ziel[0]}" if len(ziel) == 1 else "go to " + " ".join(map(str, ziel))) + wo


@dataclass
class Verstanden:
    art: str  # auftrag, stopp, status, frage, unklar, antwort, nochmal, weiter, menge, merken, vergessen und Fragen:
    #           inventar, wie_viel, befinden, hunger, wo, hilfe, orte, uhrzeit, online
    etappen: list[Etappe] = field(default_factory=list)
    antwort: str = ""
    offen: str = ""  # bei einer Rueckfrage: der Satz mit einer Luecke {} fuer die Zahl
    was: str = ""  # Gegenstand oder Name, um den es geht
    ort: list[int] | None = None
    anzahl: int = 0
    ersetzt: bool = False  # "lieber ...": was er gerade fuer den Spieler tut, gilt nicht mehr
    holz: str = ""  # bauen: Holzart, leer heisst die, die er hat oder findet


def titel(etappen: list[Etappe]) -> str:
    """Kurz, wie in einer Aufgabenliste: "64 Holz holen" statt "hol mir 64 Holz und bring es mir"."""
    haupt: list[Etappe] = []
    for e in etappen:
        if e.art == "pflanzen":
            continue
        if e.art in ("bringen", "ablegen") and any(h.art == "holen" and h.was == e.was for h in haupt):
            continue  # gehoert zum Holen davor
        gleich = next((h for h in haupt if (h.art, h.was, h.ziel) == (e.art, e.was, e.ziel) and e.art in ("holen", "bringen", "truhe", "ablegen")), None)
        if gleich:
            gleich.anzahl += e.anzahl  # Touren
            continue
        haupt.append(replace(e))
    if not haupt:
        return ""
    if len(haupt) == 1:
        return haupt[0].text()
    return haupt[0].text() + " and " + (haupt[1].text() if len(haupt) == 2 else f"{len(haupt) - 1} more")


def wort(name: str) -> str:
    """The item as a human calls it."""
    return {"log": "wood", "iron_ingot": "iron"}.get(name, name.replace("_", " ")).capitalize()


def _gegenstand(worte: str, katalog: dict) -> str | None:
    if aus := re.fullmatch(r"(\w+) aus (\w+)", worte):  # "Schwert aus Eisen"
        worte = f"{aus[2]} {aus[1]}"
    stoff, _, rest = worte.partition(" ")
    zusammen = NAME.get(SLANG.get(stoff, stoff) + rest, "") if rest else ""
    if EINZELN.fullmatch(zusammen) and zusammen in katalog:  # "Eisen Schwert", aber nicht "Holz Kohle"
        return zusammen
    roh = worte.replace(" ", "_")
    for name in (NAME.get(worte), roh, roh.removesuffix("s"), NAME.get(worte.removesuffix("n"))):
        if name in katalog:
            return name
    return None


def _set(worte: str, stoff: str, katalog: dict) -> tuple[list[str], str]:
    """(Teile, Stoff). stoff: was davor galt, "Eisenruestung und Werkzeuge" meint beides aus Eisen."""
    treffer = SET.fullmatch(" ".join(SLANG.get(wort_, wort_) for wort_ in worte.split()))
    if not treffer:
        return [], ""
    stoff = treffer["stoff"] or treffer["aus"] or stoff
    art = "armor" if treffer["armor"] else "tools"
    teile = next((SETS.get(f"{name}_{art}", []) for name, deutsch in STOFFE.items() if deutsch == stoff), [])
    return (teile, stoff) if all(teil in katalog for teil in teile) else ([], "")


def _zahl(text: str) -> int | None:
    return int(text) if re.fullmatch(r"-?\d{1,9}", text) else ZAHLEN.get(text)


def _menge(stuecke: list[str]) -> tuple[int | None, list[str]]:
    """(Anzahl, Rest). "2 Stacks Holz", "einen halben Stack Kohle", "64x Holz", "ein Dutzend Eier"."""
    if not stuecke:
        return None, []
    anzahl = _zahl(re.sub(r"(?<=\d)x$", "", stuecke[0]))
    rest = stuecke if anzahl is None else stuecke[1:]
    halb = len(rest) > 1 and re.fullmatch(r"halbe[nrs]?", rest[0]) and rest[1] in EINHEITEN
    rest = rest[1:] if halb else rest
    if rest and rest[0] in EINHEITEN:
        anzahl, rest = (1 if anzahl is None else anzahl) * EINHEITEN[rest[0]] // (2 if halb else 1), rest[1:]
    return anzahl, rest


def _name(text: str) -> str:
    """Ein Ort, wie er im Buch steht: klein, ohne "mein" und "die". Leer, wenn es keiner sein kann."""
    name = ARTIKEL.sub("", text.strip())
    name = "zuhause" if name in HEIM or text.strip() in HEIM else name
    return name if re.fullmatch(r"[\w-]+(?: [\w-]+){0,2}", name) and len(name) <= 30 else ""


def _holen(worte: list[str], spieler: str, katalog: dict, namen: dict) -> Verstanden:
    verben = VERBEN.intersection(worte)
    if not verben:
        return Verstanden("unklar", antwort=KANN)
    fuer = len(worte) > 2 and worte[0] in VERBEN and worte[1] != "mir" and namen.get(worte[1])  # "bring Kai 5 Holz"
    if fuer:
        spieler, worte = fuer, [worte[0], *worte[2:]]
    bringen = bool(fuer or FUER_SPIELER.intersection(worte) or verben & {"bring", "bringe", "bringen", "gib", "geben"})
    rest = [w for w in worte if w not in VERBEN and w not in FUER_SPIELER]
    teile = " ".join(rest).split(" und ")
    holen: list[Etappe] = []
    stoff = ""
    for teil in teile:
        anzahl, stuecke = _menge(teil.split())
        was = " ".join(stuecke)
        if was in ("", "was", "etwas", "irgendwas"):
            return Verstanden("frage", antwort="What exactly, and how much?")
        dinge, stoff = _set(was, stoff, katalog)
        if not dinge and (einer := _gegenstand(was, katalog)):
            dinge = [einer]
        if not dinge:
            return Verstanden("unklar", antwort=KANN)
        name = dinge[0]
        if anzahl is None and EINZELN.fullmatch(name):
            anzahl = 1
        # Die Luecke traegt auch den Empfaenger, sonst landet "bring Kai Holz" bei dem, der die Zahl nennt.
        vorn = f"bring {fuer}" if fuer else ("gib" if "gib" in verben else "hol") + (" mir" if bringen else "")
        luecke = f"{vorn} {{}} {was}" if len(teile) == 1 else ""
        if anzahl is None:
            return Verstanden("frage", antwort=f"How many {wort(name)}?", offen=luecke)
        if not 1 <= anzahl <= HOECHSTENS:
            return Verstanden("frage", antwort=f"{anzahl} at once will not fit. How many, 1 to {HOECHSTENS}?", offen=luecke)
        holen += [Etappe("holen", einer, anzahl, vorhanden=bool(verben & {"gib", "geben"})) for einer in dinge]
    return Verstanden("auftrag", holen + [Etappe("bringen", e.was, e.anzahl, spieler) for e in holen if bringen])


def _besitz(satz: str, spieler: str, katalog: dict, inventar: dict) -> Verstanden | None:
    """Was er schon hat: "gib mir alles", "gib mir dein Eisen", "die Haelfte von deinem Holz"."""
    if ALLES.fullmatch(satz):
        alles = [Etappe("bringen", name, zahl, spieler) for name, zahl in inventar.items() if name in katalog and zahl > 0]
        return Verstanden("auftrag", alles) if alles else Verstanden("antwort", antwort="I don't have anything with me.")
    treffer = BESITZ.fullmatch(satz)
    name = treffer and _gegenstand(treffer["was"], katalog)
    if not name:
        return None
    zahl = bestand(name, katalog, inventar)
    zahl = -(-zahl // 2) if treffer["halb"] else zahl
    return (Verstanden("auftrag", [Etappe("bringen", name, zahl, spieler)]) if zahl else
            Verstanden("antwort", antwort=f"I don't have any of that: no {wort(name)}."))


def _ablegen(worte: str, katalog: dict, inventar: dict, geholt: list[Etappe]) -> Verstanden:
    """B20.3: was in die Truhe soll. geholt: was er in diesem Satz schon holt, das hat er dann."""
    def lege(*etappen: Etappe) -> Verstanden:
        return Verstanden("auftrag", list(etappen))

    if worte in ES and geholt:
        return lege(*(Etappe("ablegen", e.was, e.anzahl) for e in geholt))
    if worte == "alles":
        mengen: dict[str, int] = {}
        for ding, zahl in inventar.items():
            name = ding if ding in katalog else next((name for name, dinge in katalog.items() if ding in dinge), None)
            if name and zahl > 0 and not (EINZELN.fullmatch(name) or PROVIANT.fullmatch(name)):  # sonst jagt er erst wieder
                mengen[name] = mengen.get(name, 0) + zahl
        return lege(*(Etappe("ablegen", name, zahl) for name, zahl in mengen.items())) if mengen else \
            Verstanden("antwort", antwort="I don't have anything to put away. I keep my tools, armor and food.")
    alles = ALLES_DAVON.fullmatch(worte)
    anzahl, stuecke = (None, alles["was"].split()) if alles else _menge(worte.split())
    name = _gegenstand(" ".join(stuecke), katalog)
    if not name:
        return Verstanden("unklar", antwort="Put what in the chest? For example: \"put 10 wood in the chest\".")
    if any(e.was == name for e in geholt):
        return lege(Etappe("ablegen", name, anzahl or sum(e.anzahl for e in geholt if e.was == name)))
    da = bestand(name, katalog, inventar)
    if not da:
        return Verstanden("antwort", antwort=f"I don't have any {wort(name)}.")
    if anzahl is not None and not 1 <= anzahl <= da:
        return Verstanden("antwort", antwort=f"I only have {da} {wort(name)}.")
    return lege(Etappe("ablegen", name, anzahl or da))


def bestand(name: str, katalog: dict, inventar: dict) -> int:
    return sum(inventar.get(einer, 0) for einer in katalog.get(name, []))


def _frage(roh: str, katalog: dict, namen: dict, orte: dict) -> Verstanden | None:
    """Fragen an ihn selbst, sie aendern nichts."""
    for art, muster in (("inventar", INVENTAR), ("befinden", BEFINDEN), ("hilfe", HILFE), ("orte", ORTE),
                        ("uhrzeit", UHRZEIT), ("online", ONLINE), ("truhe_inhalt", TRUHE_INHALT),
                        ("truhe_sortieren", TRUHE_SORTIEREN)):
        if muster.fullmatch(roh):
            return Verstanden(art)
    if treffer := WIE_VIEL.fullmatch(roh):
        if name := _gegenstand(treffer[1] or treffer[2], katalog):
            return Verstanden("wie_viel", was=name)
    if treffer := WO.fullmatch(roh):
        wer = "mir" if treffer[2] else treffer[1]
        if wer in namen or _name(wer) in orte:
            return Verstanden("wo", was=namen.get(wer) or _name(wer))
    return None


def _ort(roh: str, orte: dict) -> Verstanden | None:
    """Einen Ort merken oder vergessen."""
    if treffer := MERKEN.fullmatch(roh):
        name = _name(treffer["name"] or treffer["ist"] or "")
        if not name:
            return Verstanden("antwort", antwort="Under what name? For example: \"remember this as base\".")
        zahlen = [int(zahl) for zahl in re.findall(r"-?\d+", treffer["ort"] or "")]
        return Verstanden("merken", was=name, ort=zahlen or None)
    if (treffer := VERGISS.fullmatch(roh)) and (name := _name(treffer[1])) in orte:
        return Verstanden("vergessen", was=name)
    return None


def _gehen(roh: str, namen: dict, orte: dict) -> Verstanden | None:
    def los(**was) -> Verstanden:
        return Verstanden("auftrag", [Etappe("gehen", **was)])

    if treffer := IN_DIMENSION.fullmatch(roh):
        return los(ziel=[], dim=WELT[treffer[1]])
    if treffer := HOEHE.fullmatch(roh):
        hoehe = int(treffer[1])
        return los(ziel=[hoehe]) if -64 <= hoehe <= 320 else Verstanden("antwort", antwort="Height goes from -64 to 320.")
    if treffer := RICHTUNG.fullmatch(roh):
        x, z = RICHTUNGEN[treffer[2]]
        return los(ziel=[x * int(treffer[1]), z * int(treffer[1])], relativ=True) if int(treffer[1]) else None
    im = IM.search(roh)
    kern, dim = (roh[:im.start()], WELT[im[1]]) if im else (roh, "")
    if ort := ORT_XZ.fullmatch(kern) or ORT.fullmatch(kern):
        return los(ziel=[int(zahl) for zahl in ort.groups() if zahl], dim=dim)
    if (treffer := ZUM_ORT.fullmatch(roh)) and treffer[1] not in namen:
        name = _name(treffer[1])
        if name in orte:
            *ziel, dim = orte[name]
            return los(ziel=ziel, dim=dim, was=name)
        if name == "zuhause":
            return Verstanden("antwort", antwort=KEIN_ZUHAUSE)
    return None


def _baustoff(inventar: dict[str, int], art: str) -> str:
    """Welcher Block im Inventar eignet sich fuer Mauer oder Bruecke?"""
    if art == "bridge":
        for name, zahl in sorted(inventar.items()):
            if zahl > 0 and (name.endswith("_planks") or name == "planks"):
                return name
    for name in ("cobblestone", "stone_bricks", "stone", "oak_planks", "dirt", "sand"):
        if inventar.get(name, 0) > 0:
            return name
    for name, zahl in sorted(inventar.items()):
        if zahl > 0 and name.endswith("_planks"):
            return name
    return ""


def _am_koerper(inventar: dict[str, int], katalog: dict[str, list[str]], endung: str) -> str:
    """Welcher Gegenstand mit dieser Endung ist im Inventar, sonst im Katalog?"""
    for name, zahl in inventar.items():
        if zahl > 0 and name.endswith(endung):
            return name
    for name in katalog:
        if name.endswith(endung):
            return name
    return ""


def verstehe(satz: str, spieler: str, katalog: dict[str, list[str]], bekannte: Iterable[str] = (),
             inventar: dict[str, int] | None = None, orte: dict[str, list] | None = None) -> Verstanden:
    """spieler: wer spricht. katalog: was der Koerper besorgen kann, aus /gegenstaend. bekannte: Spieler, die es gibt.
    orte: Name -> [x, y, z, Dimension]."""
    roh = re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", " ".join(satz.lower().split())).strip(" !?.\"„“")
    if GREETING.fullmatch(roh):
        return Verstanden("antwort", antwort=GREETING_ANTWORT)
    if EN_HINT.search(roh):
        roh = _english_to_german(roh)
    roh = re.sub(r"\broter? farbe\b|\broter? farbstoff\b", "rotfarbstoff", roh)
    if WARTEN.fullmatch(roh):
        return Verstanden("auftrag", [Etappe("warten")], ersetzt=True)
    if STOPP.match(roh):
        return Verstanden("stopp")
    if STATUS.match(roh):
        return Verstanden("status")
    namen = {name.lower(): name for name in bekannte} | {"mir": spieler}
    orte = orte or {}
    kurz = " ".join(w for w in roh.split() if w.strip(",") not in FUELLWOERTER)
    if DANKE.fullmatch(roh):
        return Verstanden("antwort", antwort="You're welcome.")
    if ESSEN.fullmatch(roh):
        return Verstanden("hunger")
    if SCHLAFEN.fullmatch(roh):
        return Verstanden("auftrag", [Etappe("schlafen")])
    if SPRINGEN.fullmatch(kurz):
        return Verstanden("auftrag", [Etappe("springen")])
    if ANZIEHEN.fullmatch(kurz):
        return Verstanden("auftrag", [Etappe("anziehen")])
    if treffer := AUSZIEHEN.fullmatch(kurz):
        return Verstanden("auftrag", [Etappe("ausziehen", was=RUESTUNGSTEILE[treffer[1]])])
    if treffer := HALTEN.fullmatch(kurz):
        ding = _am_koerper(inventar or {}, katalog, "_" + WERKZEUG_ENDUNG[treffer[1]])
        if not ding:
            return Verstanden("antwort", antwort=f"I don't have a {treffer[1]} with me.")
        return Verstanden("auftrag", [Etappe("halten", was=ding)])
    if BAUM.fullmatch(kurz):
        return Verstanden("auftrag", [Etappe("holen", was="log", anzahl=8)])
    if treffer := ZU_TIER.fullmatch(kurz):
        if mob := MOB_WOERTER.get(treffer["was"]):
            return Verstanden("auftrag", [Etappe("hintier", was=mob)])
    if MELKEN.fullmatch(kurz):
        return Verstanden("auftrag", [Etappe("holen", was="milk", anzahl=1)])
    if PFLANZEN.fullmatch(kurz):
        sapling = _am_koerper(inventar or {}, katalog, "_sapling")
        if not sapling:
            return Verstanden("antwort", antwort="I don't have a sapling with me.")
        return Verstanden("auftrag", [Etappe("platzieren", was=sapling)])
    if ERNTE.fullmatch(kurz):
        return Verstanden("auftrag", [Etappe("ernten", was="wheat", anzahl=1)])
    if SAEN.fullmatch(kurz):
        seeds = next((name for name, zahl in (inventar or {}).items() if zahl > 0 and name.endswith("_seeds")), "")
        if not seeds:
            return Verstanden("antwort", antwort="I don't have seeds with me.")
        return Verstanden("auftrag", [Etappe("saen", was=seeds, anzahl=1)])
    if treffer := LOCH.fullmatch(kurz):
        n = int(treffer[1])
        if 1 <= n <= 8:
            return Verstanden("auftrag", [Etappe("loch", anzahl=n)])
    if WEGRAEUMEN.fullmatch(kurz):
        return Verstanden("auftrag", [Etappe("wegraeumen", was="stone", anzahl=1)])
    if FUELLEN.fullmatch(kurz):
        filler = next((name for name in ("dirt", "cobblestone", "stone", "sand", "gravel", "oak_planks")
                       if (inventar or {}).get(name, 0) > 0), "")
        if not filler:
            return Verstanden("antwort", antwort="I don't have any blocks to fill it with.")
        return Verstanden("auftrag", [Etappe("fuellen", was=filler, anzahl=1)])
    if treffer := MAUER.fullmatch(kurz):
        filler = _baustoff(inventar or {}, "wall")
        if not filler:
            return Verstanden("antwort", antwort="I don't have blocks to build a wall.")
        laenge, hoehe = int(treffer[1]), int(treffer[2])
        if not 1 <= laenge <= 12 or not 1 <= hoehe <= 6:
            return Verstanden("antwort", antwort="A wall can be 1 to 12 long and 1 to 6 high.")
        return Verstanden("auftrag", [Etappe("mauer", was=filler, anzahl=laenge * hoehe, ziel=[laenge, hoehe])])
    if BRUECKE.fullmatch(kurz):
        filler = _baustoff(inventar or {}, "bridge")
        if not filler:
            return Verstanden("antwort", antwort="I don't have blocks to build a bridge.")
        return Verstanden("auftrag", [Etappe("bruecke", was=filler, anzahl=1)])
    if PORTAL.fullmatch(kurz):
        return Verstanden("auftrag", [Etappe("portal", anzahl=1)])
    if TUER.fullmatch(kurz):
        return Verstanden("auftrag", [Etappe("benutzen", was="door")])
    if HEBEL.fullmatch(kurz):
        return Verstanden("auftrag", [Etappe("benutzen", was="lever")])
    if DORF.fullmatch(kurz):
        return Verstanden("auftrag", [Etappe("dorf", anzahl=1)])
    if ERKUNDEN.fullmatch(kurz):
        return Verstanden("auftrag", [Etappe("erkunden", anzahl=1)])
    if treffer := ZUECHTEN.fullmatch(kurz):
        mob = MOB_WOERTER.get(treffer["was"] or treffer["de"])
        if mob in ("cow", "sheep", "pig", "chicken", "rabbit"):
            return Verstanden("auftrag", [Etappe("zuechten", was=mob, anzahl=1)])
    if treffer := FUETTERN.fullmatch(kurz):
        mob = MOB_WOERTER.get(treffer["was"] or treffer["de"])
        if mob in ("cow", "sheep", "pig", "chicken"):
            return Verstanden("auftrag", [Etappe("fuettern", was=mob, anzahl=1)])
    if treffer := ZAHMEN.fullmatch(kurz):
        if (treffer["was"] or treffer["de"]) in ("wolf", "wolves", "wölfe", "woelfe"):
            return Verstanden("auftrag", [Etappe("zahmen", was="wolf", anzahl=1)])
    if ANGLEN.fullmatch(kurz):
        return Verstanden("auftrag", [Etappe("angeln", was="cod", anzahl=1)])
    if HANDELN.fullmatch(kurz):
        return Verstanden("auftrag", [Etappe("handeln", anzahl=1)])
    if BRAUEN.fullmatch(kurz):
        return Verstanden("auftrag", [Etappe("brauen", was="healing_potion", anzahl=1)])
    if treffer := VERZAUBERN.fullmatch(kurz):
        endung = "_" + VERZAUBERN_ENDUNG[treffer["was"]]
        ding = next((name for name, zahl in (inventar or {}).items() if zahl > 0 and name.endswith(endung)), "")
        if not ding:
            return Verstanden("antwort", antwort=f"I don't have a {treffer['was']} with me.")
        return Verstanden("auftrag", [Etappe("verzaubern", was=ding, anzahl=1)])
    if LICHT.fullmatch(kurz):
        return Verstanden("auftrag", [Etappe("licht", anzahl=16)])
    if treffer := PLATZIEREN.fullmatch(kurz):
        if was := _gegenstand(treffer["was"], katalog):
            return Verstanden("auftrag", [Etappe("platzieren", was=was)])
    if treffer := TOETEN.fullmatch(kurz):
        mob = MOB_WOERTER.get(treffer["was"])
        if not mob:
            return Verstanden("unklar", antwort=KANN)
        zahl = int(treffer["zahl"]) if treffer["zahl"] else 1
        if not 1 <= zahl <= 100:
            return Verstanden("frage", antwort="How many, 1 to 100?")
        return Verstanden("auftrag", [Etappe("toeten", was=mob, anzahl=zahl)])
    if JA.fullmatch(roh):
        return Verstanden("ja")
    if NEIN.fullmatch(roh):
        return Verstanden("nein")
    if (bau := BAUEN.fullmatch(roh)) and (bau["verb"] or bau["ende"]):
        return _bauen(bau)
    if truhe := AUS_TRUHE.fullmatch(roh):
        return _truhe(verstehe(truhe["rest"], spieler, katalog, bekannte, inventar, orte), spieler)
    if NOCHMAL.fullmatch(roh):
        return Verstanden("nochmal")
    if WEITER.fullmatch(kurz):
        return Verstanden("weiter")
    if sofort := _frage(roh, katalog, namen, orte) or _ort(roh, orte):
        return sofort
    ohne = re.sub(r"^(?:nein|ne|ach)[, ]+|\b(?:lieber|stattdessen)\b", " ", kurz)
    if ersetzt := bool(re.search(r"\b(?:lieber|stattdessen)\b", kurz)):
        roh = " ".join(ohne.split()).strip(" ,")
        if (zahl := _zahl(roh)) is not None:
            return Verstanden("menge", anzahl=zahl, ersetzt=True)
        if roh and not VERBEN.intersection(roh.split()) and _menge(roh.split())[0]:  # "lieber 5 Eisen"
            roh = "hol mir " + roh
    verstanden = _kette(roh, spieler, katalog, namen, inventar or {}, orte)
    if verstanden.art == "unklar" and (eins := EINES.sub("1 ", roh)) != roh:  # "make me a door": genau eine
        versuch = _kette(eins, spieler, katalog, namen, inventar or {}, orte)
        if versuch.art == "auftrag":
            verstanden = versuch
    verstanden.ersetzt = ersetzt and verstanden.art == "auftrag"
    return verstanden


def _truhe(innen: Verstanden, spieler: str) -> Verstanden:
    """B20: "hol mir 3 Eisen aus der Truhe". Welche Truhe, entscheidet das Gehirn: die neben dem Spieler."""
    arten = [etappe.art for etappe in innen.etappen]
    if innen.art != "auftrag" or arten != ["holen", "bringen"] or innen.etappen[1].ziel != spieler:
        return Verstanden("unklar", antwort="Tell me what to get from the chest, e.g. \"get me 3 iron from the chest\".")
    holen, bringen = innen.etappen
    return Verstanden("truhe", etappen=[Etappe("truhe", was=holen.was, anzahl=holen.anzahl), bringen])


def _bauen(bau: re.Match) -> Verstanden:
    """ "bau ein Haus fuer 2 Personen aus Fichte" """
    was = bau["was"]
    anfang = f"bau {'eine' if was in ('hütte', 'huette', 'unterkunft') else 'ein'} {was}"
    holz_text = EN_WOOD.get((bau["holz"] or "").strip(), (bau["holz"] or "").strip())
    holz = HOLZ.get(holz_text, "") if holz_text else ""
    zahl_text = bau["zahl"] or bau["zahl2"]
    if zahl_text:
        personen = _zahl(zahl_text)
    elif bau["wen"]:
        personen = 1 if bau["wen"] == "mich" else 2
    elif was in ("hütte", "huette"):
        personen = 1
    else:
        personen = None
    hat_angabe = bool(zahl_text or bau["wen"] or was in ("hütte", "huette"))
    gueltig = personen is not None and 1 <= personen <= PERSONEN
    if holz_text and not holz:
        ziel = f"{anfang} für {personen}" if gueltig else anfang
        return Verstanden("unklar", antwort="Which wood? Oak, Spruce, Birch, Jungle, Acacia, Dark Oak, "
                                             "Mangrove or Cherry.", offen=f"{ziel} aus {{}}")
    if not hat_angabe:
        return Verstanden("unklar", antwort="For how many people? Say e.g. \"build a house for 2 people\".",
                          offen=f"{anfang} für {{}}" + (f" aus {holz_text}" if holz_text else ""))
    if not gueltig:
        return Verstanden("unklar", antwort=f"I build houses for 1 to {PERSONEN} people. How many?",
                          offen=f"{anfang} für {{}}" + (f" aus {holz_text}" if holz_text else ""))
    return Verstanden("bauen", was=f"for_{personen}", anzahl=personen, holz=holz)


def _kette(roh: str, spieler: str, katalog: dict, namen: dict, inventar: dict, orte: dict) -> Verstanden:
    """Mehrere Auftraege in einem Satz. Ist ein Teil unklar, ist es der ganze."""
    roh = re.sub(r"\b(?:zu)?erst(?:mal)?\b ?", "", re.sub(r"\b(\w+) (?:dann|danach) (?=her\b|zu\b|mit\b|zurück\b)", r"\1 ", roh))
    teile = [teil.strip(" ,;.") for teil in TEILE.split(roh) if teil and teil.strip(" ,;.")]
    etappen: list[Etappe] = []
    for teil in teile:
        if all(wort_ in FUELLWOERTER for wort_ in teil.split()):  # "danke, hol ..."
            continue
        if (es := BRING_ES.fullmatch(teil)) and (es[1] is None or es[1] in namen):
            geholt = [e for e in etappen if e.art == "holen"]
            schon = {e.was for e in etappen if e.art == "bringen"}
            if not geholt or schon:
                return Verstanden("unklar", antwort=KANN)
            etappen += [Etappe("bringen", e.was, e.anzahl, namen[es[1] or "mir"]) for e in geholt]
            continue
        ohne_fuell = " ".join(wort_ for wort_ in teil.split() if wort_ not in FUELLWOERTER)
        if ablegen := ABLEGEN.fullmatch(ohne_fuell):
            eins = _ablegen(ablegen["was"], katalog, inventar, [e for e in etappen if e.art == "holen"])
        else:
            eins = _einzeln(teil, spieler, katalog, namen, inventar, orte)
        if eins.art != "auftrag":
            eins.offen = eins.offen if len(teile) == 1 else ""
            return eins
        etappen += eins.etappen
    if not etappen or any(e.art in ENDLOS for e in etappen[:-1]):
        return Verstanden("unklar", antwort=KANN)
    return Verstanden("auftrag", etappen)


def _einzeln(roh: str, spieler: str, katalog: dict, namen: dict, inventar: dict, orte: dict) -> Verstanden:
    worte = [w for w in re.sub(r"[,;]", " und ", re.sub(r"[!?.:\"„“]", " ", roh)).split() if w not in FUELLWOERTER]
    kurz = " ".join(worte)
    if weg := _gehen(" ".join(w for w in roh.split() if w not in FUELLWOERTER), namen, orte):
        return weg
    if re.fullmatch(r"komm(?: zurück| wieder)*(?: her| hierher| zu mir)?", kurz):
        return Verstanden("auftrag", [Etappe("kommen", ziel=spieler)])
    if re.fullmatch(r"komm mit(?: mir)?|folge?(?: mir)?|lauf mir nach|begleite mich", kurz):
        return Verstanden("auftrag", [Etappe("folgen", ziel=spieler)])
    if re.fullmatch(r"(?:beschütze?|beschuetze?) mich|pass auf mich auf", kurz):
        return Verstanden("auftrag", [Etappe("schuetzen", ziel=spieler)])
    for art, muster in (("kommen", ZU_SPIELER), ("folgen", FOLGE_SPIELER), ("schuetzen", SCHUETZE)):
        if (treffer := muster.fullmatch(kurz)) and treffer[1] in namen:
            return Verstanden("auftrag", [Etappe(art, ziel=namen[treffer[1]])])
    if re.fullmatch(r"(?:hole?|besorge?|samm(?:el|le)) (?:(?:et)?was zu )?essen", kurz):
        return Verstanden("auftrag", [Etappe("essen", anzahl=20)])
    if len(worte) > 2 and worte[1] != "mir" and worte[1] in namen:  # "gib Gurkentruppe dein Eisen"
        if besitz := _besitz(" ".join([worte[0], *worte[2:]]), namen[worte[1]], katalog, inventar):
            return besitz
    return _besitz(kurz, spieler, katalog, inventar) or _holen(worte, spieler, katalog, namen)
