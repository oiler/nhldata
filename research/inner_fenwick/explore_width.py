"""Exploratory, after the pre-registered result: inner narrowed by width.

oiler asked on 2026-12-28 to leave out attempts wider than the faceoff circles. Chosen after
seeing the primary result, so it can only suggest; the 2026-27 run confirms (report, "Next").

- circles: |x| >= 54 and |y| <= 37, the circles' outer edge (centers at |y| = 22, radius 15)
- dots:    |x| >= 54 and |y| <= 22, between the faceoff dots

Usage: python research/inner_fenwick/explore_width.py
Writes data/generated/inner_fenwick/explore_width.json.
"""

import json

import numpy as np
import pandas as pd

from pipeline.paths import data_dir
from research.inner_fenwick.analyze import SEED, run
from research.inner_fenwick.build_attempts import INNER_LINE

WIDTHS = {"circles": 37, "dots": 22}


def main() -> None:
    target = data_dir() / "generated" / "inner_fenwick"
    attempts = pd.read_csv(target / "attempts.csv")
    unblocked_o = (~attempts["blocked"]) & (attempts["zone"] == "O")
    deep = attempts["x"].abs() >= INNER_LINE
    rng = np.random.default_rng(SEED)
    results = {}
    for name, width in WIDTHS.items():
        inner = unblocked_o & deep & (attempts["y"].abs() <= width)
        results[name] = {"width": width,
                         "share_of_unblocked": round(float(inner.sum() / (~attempts["blocked"]).sum()), 4),
                         **run(attempts, inner, rng)}
    (target / "explore_width.json").write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
