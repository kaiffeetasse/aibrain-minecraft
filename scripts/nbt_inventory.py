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
