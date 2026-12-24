"""Factory paints: how many each car has, and seeded random picks for the randomizers."""
from __future__ import annotations

import json
import random
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def paint_counts() -> dict[str, int]:
    """Factory paint count per car (length of its VARIATION_CARLIST list, 1.73; cars with one
    paint are left out)."""
    return json.loads((Path(__file__).parent / "data" / "gt7_paint_counts_173.json").read_text())


def random_paint(seed: str, where: str, car: str) -> int:
    """A random factory paint index for this car. It has its own random stream, so it never changes
    which cars a seed picks. where: any text naming the prize slot or the dealer week."""
    return random.Random(f"gt4-paint:{seed}:{where}:{car}").randrange(paint_counts().get(car, 1))
