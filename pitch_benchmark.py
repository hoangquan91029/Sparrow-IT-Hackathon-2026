"""Measure uncached directed joins through the same two APIs used in D and E."""

import csv
import random
import sys
import time
from pathlib import Path

from adaptive_plans import Archive
from native_geometry import NativeArchive
from rust_benchmark import read
from tiling import read_tile


def main(root):
    base = Path("results/anytime")
    cases = []
    for name in read(base / "manifest.json")["files"]:
        data = read(Path("data/train") / name)
        run = base / Path(name).stem / "D"
        tiles = []
        for i, job in read(run / "metrics.json")["blocks"].items():
            block = read(run / f"job-{i}/feasible.json")["solution"]
            tile = read_tile(data, job["k"], block)
            tiles.extend([tile, tile.flip(data["W"])])
        joins = [
            (a, b)
            for i in range(0, len(tiles), 2)
            for a, b in [(i, i), (i, i + 1), (i + 1, i)]
        ]
        joins += [
            (a, b)
            for a in range(min(6, len(tiles)))
            for b in range(min(6, len(tiles)))
            if a // 2 != b // 2
        ]
        cases.append((name, data, tiles, joins))
    results = []
    for rep in range(4):
        random.Random(2026 + rep).shuffle(cases)
        for name, data, tiles, pairs in cases:
            row = {"input": name, "round": rep + 1, "pairs": len(pairs)}
            scores = []
            for mode, cls in [("D", Archive), ("E", NativeArchive)][
                :: 1 if rep % 2 == 0 else -1
            ]:
                for t in tiles:
                    if hasattr(t, "_packed"):
                        del t._packed
                step = cls(data, 100).step
                start = time.perf_counter()
                scores.append([step(tiles[i], tiles[j]) for i, j in pairs])
                row[mode + "_ms"] = 1000 * (time.perf_counter() - start)
            row["max_error_mm"] = max(abs(a - b) for a, b in zip(*scores))
            assert row["max_error_mm"] < 1e-8
            results.append(row)
    with (root / "pitch.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)
    d, e = [sum(r[m + "_ms"] for r in results) for m in "DE"]
    print(
        "pitch",
        sum(r["pairs"] for r in results),
        d,
        e,
        d / e,
        max(r["max_error_mm"] for r in results),
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
