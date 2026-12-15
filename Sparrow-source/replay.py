"""Replay saved block transforms after changing the junction safety check."""

import json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from tiling import read_tile, plans, validate, emit
from solve import capacity


def check(path):
    root = path.parent
    m = json.loads(path.read_text())
    d = json.loads((Path("data/train") / m["input"]).read_text())
    tiles = [
        read_tile(
            d,
            int(k),
            json.loads((root / b["folder"] / (b["source"] + ".json")).read_text()),
        )
        for k, b in m["blocks"].items()
        if "source" in b
    ]
    candidates = sorted(plans(tiles, d), key=lambda v: -v[0])
    invalid = 0
    for n, plan, meta in candidates:
        try:
            score = validate(d, emit(plan))
        except ValueError:
            invalid += 1
            continue
        assert score["n"] == n
        return dict(file=str(path), before=m["n"], after=n, invalid=invalid)
    raise ValueError(str(path))


if __name__ == "__main__":
    paths = sorted(Path("results").glob("*/set_*/*/metrics.json"))
    with ProcessPoolExecutor(max_workers=min(capacity(), 8)) as pool:
        records = list(pool.map(check, paths, chunksize=4))
    changed = [r for r in records if r["before"] != r["after"]]
    print(len(records), len(changed), sum(r["invalid"] for r in records))
    Path("results/replay.json").write_text(
        json.dumps(
            dict(
                verified=len(records),
                changed=changed,
                rejected=sum(r["invalid"] for r in records),
            ),
            indent=2,
        )
    )
