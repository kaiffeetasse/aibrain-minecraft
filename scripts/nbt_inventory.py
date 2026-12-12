"""Parse the reply of `data get entity <player> Inventory` into item counts."""
from __future__ import annotations

import re


def parse_inventory(raw: str) -> dict[str, int]:
    """Sum counts per item id over the top-level entries of the NBT list.

    Damaged tools carry a nested compound ({components: {"minecraft:damage": 12},
    ...}); a flat brace regex matches only that inner compound and silently
    drops the item, so entries are split by brace depth instead.
    """
    items: dict[str, int] = {}
    start = raw.find("[")
    end = raw.rfind("]")
    if start < 0 or end <= start:
        return items
    depth = 0
    entry: list[str] = []
    for char in raw[start + 1:end]:
        if char == "{":
            depth += 1
        if depth > 0:
            entry.append(char)
        if char == "}":
            depth -= 1
            if depth == 0:
                _add(items, "".join(entry))
                entry = []
    return items


def parse_items(raw: str) -> list[dict]:
    """Wie ``parse_inventory``, aber je Eintrag ``{id, count, damage}``.

    ``damage`` fehlt bei unbeschaedigten Items (dann ``0``); in dieser
    MC-Version steht er als ``minecraft:damage`` in den ``components``
    (aeltere Formate: ``Damage``). Fuer die Werkzeug-Rechnung (F-098) wird
    der **Schaden je Stueck** gebraucht, nicht nur die Stueckzahl.
    """
    items: list[dict] = []
    start = raw.find("[")
    end = raw.rfind("]")
    if start < 0 or end <= start:
        return items
    depth = 0
    entry: list[str] = []
    for char in raw[start + 1:end]:
        if char == "{":
            depth += 1
        if depth > 0:
            entry.append(char)
        if char == "}":
            depth -= 1
            if depth == 0:
                found = _item("".join(entry))
                if found:
                    items.append(found)
                entry = []
    return items


def _top_level(fragment: str) -> str:
    top = fragment[1:-1] if fragment.startswith("{") else fragment
    while True:
        stripped = re.sub(r"\{[^{}]*\}", "", top)
        if stripped == top:
            return top
        top = stripped


def _item(fragment: str) -> dict | None:
    match = re.search(r'\bid: "([^"]+)"', _top_level(fragment))
    if not match:
        return None
    count = re.search(r"\bcount: (\d+)", _top_level(fragment))
    damage = re.search(r'minecraft:damage"\s*:\s*(\d+)', fragment) or re.search(
        r"\bDamage: (\d+)", fragment)
    return {
        "id": match.group(1),
        "count": int(count.group(1)) if count else 1,
        "damage": int(damage.group(1)) if damage else 0,
    }


def _add(items: dict[str, int], fragment: str) -> None:
    # The item id is the last top-level `id:`; ids inside components belong
    # to nested data, so strip nested compounds before searching.
    top = fragment[1:-1]
    while True:
        stripped = re.sub(r"\{[^{}]*\}", "", top)
        if stripped == top:
            break
        top = stripped
    match = re.search(r'\bid: "([^"]+)"', top)
    if not match:
        return
    count = re.search(r"\bcount: (\d+)", top)
    items[match.group(1)] = items.get(match.group(1), 0) + (int(count.group(1)) if count else 1)
