# SPDX-License-Identifier: GPL-3.0-or-later
import csv
from pathlib import Path
from statistics import mean, stdev, median

here = Path(__file__).resolve().parent
with (here / "engine.csv").open() as f:
    pairs = list(csv.DictReader(f))

for label, rows in [("A", pairs[:50]), ("B", pairs[50:]), ("All", pairs)]:
    baseline = [int(r["base_nps"]) for r in rows]
    patch = [int(r["test_nps"]) for r in rows]
    diff = [b - a for a, b in zip(baseline, patch)]
    margin = 1.96 * stdev(diff) / len(diff) ** 0.5
    print(f"{label:3s} {len(diff):3d} pairs  {mean(baseline):9.1f} -> {mean(patch):9.1f} NPS  "
          f"{100 * mean(diff) / mean(baseline):+.4f}% +/- {100 * margin / mean(baseline):.4f}%")

for mode in ("mask", "lists"):
    rows = [line.split() for line in (here / "replay.txt").read_text().splitlines()
            if line.startswith(mode)]
    ratios = [float(row[-1]) for row in rows]
    print(f"{mode:5s} {len(rows):3d} pairs  median ratio {median(ratios):.4f}x  "
          f"candidate faster in {sum(x > 1 for x in ratios)} pairs")
