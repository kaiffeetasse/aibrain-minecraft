"""Aus einem Satz werden Etappen, eine Rueckfrage oder "unklar". Regeln, kein Modell, 0 Tokens.

Ein Satz gilt nur als verstanden, wenn jedes Wort verstanden ist. "Hol 10 Holz aus der roten Kiste" ist sonst
ein falscher Auftrag, weil die Kiste unter den Tisch faellt.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

HOECHSTENS = 1000  # mehr passt mit Werkzeug und Beifang nicht sicher ins Inventar
WOERTER = {
    "log": "holz baumstamm baumstämme stamm stämme", "planks": "bretter brett holzbretter", "stick": "stock stöcke",
    "cobblestone": "bruchstein bruchsteine cobble pflasterstein", "stone": "stein steine", "dirt": "erde",
    "sand": "sand", "gravel": "kies", "clay_ball": "ton", "glass": "glas", "coal": "kohle", "charcoal": "holzkohle",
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
SET = re.compile(r"(?:(?:full|volle?|komplette?s?|ganze?s?|alle)\s+)*(?:(?P<stoff>" + "|".join(STOFFE.values()) + r")\s?)?"
                 r"(?:(?P<armor>rüstung(?:en)?)|(?P<tools>werkzeuge?))(?:\s+aus\s+(?P<aus>" + "|".join(STOFFE.values()) + "))?")
NAME = {wort: name for name, woerter in WOERTER.items() for wort in woerter.split()}
EINZELN = re.compile(r".*_(?:pickaxe|axe|shovel|sword|hoe|helmet|chestplate|leggings|boots)|crafting_table|furnace|bed|"
                     r"shield|bow|boat|shears|flint_and_steel|(?:water_|lava_)?bucket")
ZAHLEN = {wort: zahl for zahl, woerter in enumerate(
    ("null", "ein eine einen eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn", "elf",
     "zwölf")) for wort in woerter.split()} | {"zwanzig": 20, "dreißig": 30, "fünfzig": 50, "hundert": 100, "tausend": 1000}
VERBEN = set("hol hole holen bring bringe bringen besorg besorge besorgen sammel sammle sammeln gib geben craft crafte "
             "craften mach mache machen farm farme farmen brauche brauch".split())
FUELLWOERTER = set("bitte mal eben schnell kannst könntest du gerade jetzt doch dir stück stücke".split())
FUER_SPIELER = {"mir", "uns", "ich", "wir"}
STOPP = re.compile(r"(?:stopp?|halt|warte|hör auf|hoer auf|abbrechen|abbruch|brich ab|bleib(?: hier)?(?: stehen)?)\b")
STATUS = re.compile(r"(?:was (?:machst|tust) du|status|wie weit bist du|wo bist du|was hast du)\b")
ORT = re.compile(r"(?:geh|gehe|lauf|laufe|reise)\s+(?:zu|nach)?\s*(?:x\s*=\s*)?(-?\d{1,7})[\s,/]+(?:y\s*=\s*)?(-?\d{1,7})"
                 r"(?:[\s,/]+(?:z\s*=\s*)?(-?\d{1,7}))?")
ORT_XZ = re.compile(r"(?:geh|gehe|lauf|laufe|reise)\s+(?:zu|nach)?\s*x\s*=?\s*(-?\d{1,7})[\s,/]+z\s*=?\s*(-?\d{1,7})")
ZU_SPIELER = re.compile(r"(?:geh|gehe|lauf|laufe|reise|komm)\s+(?:zu|nach)\s+(\w{1,16})")
FOLGE_SPIELER = re.compile(r"(?:folge?|begleite)\s+(\w{1,16})")
KANN = "Ich kann zum Beispiel: „hol mir 64 Holz“, „komm her“, „folge mir“, „geh zu 100 64 -20“, „was machst du?“, „stopp“."


@dataclass
class Etappe:
    art: str  # holen, bringen, gehen, kommen, folgen, essen
    was: str = ""
    anzahl: int = 0
    ziel: str | list[int] | None = None
    vorhanden: bool = False  # "gib mir 3 Eisen": was er schon hat, zaehlt mit

    def text(self) -> str:
        was = f"{self.anzahl} {wort(self.was)}"
        return {"holen": f"{was} holen", "bringen": f"{was} zu {self.ziel} bringen", "kommen": f"zu {self.ziel} kommen",
                "folgen": f"{self.ziel} folgen", "essen": "Essen besorgen",
                "gehen": "zu " + " ".join(map(str, self.ziel if isinstance(self.ziel, list) else [])) + " gehen"}[self.art]


@dataclass
class Verstanden:
    art: str  # auftrag, stopp, status, frage, unklar
    etappen: list[Etappe] = field(default_factory=list)
    antwort: str = ""
    offen: str = ""  # bei einer Rueckfrage: der Satz mit einer Luecke {} fuer die Zahl


def wort(name: str) -> str:
    """Der Gegenstand, wie ein Mensch ihn nennt."""
    return WOERTER[name].split()[0].capitalize() if name in WOERTER else name.replace("_", " ")


def _gegenstand(worte: str, katalog: dict) -> str | None:
    roh = worte.replace(" ", "_")
    for name in (NAME.get(worte), roh, roh.removesuffix("s"), NAME.get(worte.removesuffix("n"))):
        if name in katalog:
            return name
    return None


def _set(worte: str, stoff: str, katalog: dict) -> tuple[list[str], str]:
    """(Teile, Stoff). stoff: was davor galt, "Eisenruestung und Werkzeuge" meint beides aus Eisen."""
    treffer = SET.fullmatch(worte)
    if not treffer:
        return [], ""
    stoff = treffer["stoff"] or treffer["aus"] or stoff
    art = "armor" if treffer["armor"] else "tools"
    teile = next((SETS.get(f"{name}_{art}", []) for name, deutsch in STOFFE.items() if deutsch == stoff), [])
    return (teile, stoff) if all(teil in katalog for teil in teile) else ([], "")


def _zahl(text: str) -> int | None:
    return int(text) if re.fullmatch(r"\d{1,6}", text) else ZAHLEN.get(text)


def _holen(worte: list[str], spieler: str, katalog: dict) -> Verstanden:
    verben = VERBEN.intersection(worte)
    if not verben:
        return Verstanden("unklar", antwort=KANN)
    bringen = bool(FUER_SPIELER.intersection(worte) or verben & {"bring", "bringe", "bringen", "gib", "geben"})
    rest = [w for w in worte if w not in VERBEN and w not in FUER_SPIELER]
    teile = " ".join(rest).split(" und ")
    holen: list[Etappe] = []
    stoff = ""
    for teil in teile:
        stuecke = teil.split()
        anzahl = _zahl(stuecke[0]) if stuecke else None
        if anzahl is not None:
            stuecke = stuecke[1:]
            if stuecke and stuecke[0] in ("stack", "stacks"):
                anzahl, stuecke = anzahl * 64, stuecke[1:]
        was = " ".join(stuecke)
        if was in ("", "was", "etwas", "irgendwas"):
            return Verstanden("frage", antwort="Was genau, und wie viel davon?")
        namen, stoff = _set(was, stoff, katalog)
        if not namen and (einer := _gegenstand(was, katalog)):
            namen = [einer]
        if not namen:
            return Verstanden("unklar", antwort=KANN)
        name = namen[0]
        if anzahl is None and EINZELN.fullmatch(name):
            anzahl = 1
        if anzahl is None:
            luecke = f"{'gib' if 'gib' in verben else 'hol'} {'mir ' if bringen else ''}{{}} {was}" if len(teile) == 1 else ""
            return Verstanden("frage", antwort=f"Wie viel {wort(name)}?", offen=luecke)
        if not 1 <= anzahl <= HOECHSTENS:
            return Verstanden("frage", antwort=f"{anzahl} geht nicht auf einmal. Wie viel, 1 bis {HOECHSTENS}?",
                              offen=f"hol {'mir ' if bringen else ''}{{}} {was}" if len(teile) == 1 else "")
        holen += [Etappe("holen", einer, anzahl, vorhanden=bool(verben & {"gib", "geben"})) for einer in namen]
    return Verstanden("auftrag", holen + [Etappe("bringen", e.was, e.anzahl, spieler) for e in holen if bringen])


def verstehe(satz: str, spieler: str, katalog: dict[str, list[str]], bekannte: Iterable[str] = ()) -> Verstanden:
    """spieler: wer spricht. katalog: was der Koerper besorgen kann, aus /gegenstaende. bekannte: Spieler, die es gibt."""
    roh = " ".join(satz.lower().split()).strip(" !?.\"„“")
    if STOPP.match(roh):
        return Verstanden("stopp")
    if STATUS.match(roh):
        return Verstanden("status")
    if ort := ORT_XZ.fullmatch(roh) or ORT.fullmatch(roh):
        return Verstanden("auftrag", [Etappe("gehen", ziel=[int(zahl) for zahl in ort.groups() if zahl])])
    worte = [w for w in re.sub(r"[,;]", " und ", re.sub(r"[!?.:\"„“]", " ", roh)).split() if w not in FUELLWOERTER]
    kurz = " ".join(worte)
    if re.fullmatch(r"komm(?: her| hierher| zu mir)?", kurz):
        return Verstanden("auftrag", [Etappe("kommen", ziel=spieler)])
    if re.fullmatch(r"komm mit(?: mir)?|folge?(?: mir)?|lauf mir nach|begleite mich", kurz):
        return Verstanden("auftrag", [Etappe("folgen", ziel=spieler)])
    namen = {name.lower(): name for name in bekannte} | {"mir": spieler}
    for art, muster in (("kommen", ZU_SPIELER), ("folgen", FOLGE_SPIELER)):
        if (treffer := muster.fullmatch(kurz)) and treffer[1] in namen:
            return Verstanden("auftrag", [Etappe(art, ziel=namen[treffer[1]])])
    if re.fullmatch(r"(?:hole?|besorge?|samm(?:el|le)) (?:(?:et)?was zu )?essen", kurz):
        return Verstanden("auftrag", [Etappe("essen", anzahl=20)])
    return _holen(worte, spieler, katalog)
