"""B22.2: imported palette plans (two-storey house and farm) are built and every block is checked."""
from __future__ import annotations

import build

HOUSE = {"imported two-storey house": build.build("imported_house", "oak", 20)}
FARM = {"imported farm": build.build("imported_farm", "oak", 10)}
SCENES = {**HOUSE, **FARM}
