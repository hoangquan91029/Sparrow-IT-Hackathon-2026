"""Build offline replay data from actual verified milestones, with rigid poses for display."""

from pathlib import Path
import json, math, sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from geometry import validate


def read(path):
    return json.loads(path.read_text())


def compact(d, layout):
    ids = {p["id"]: i for i, p in enumerate(d["pieces"])}
    result = []
    for x in layout["placements"]:
        i = ids[x["piece_id"]]
        p = d["pieces"][i]
        if "radius" in p:
            tx, ty = x["center"]
            angle = 0
        else:
            a, b = p["vertices"][:2]
            c, e = x["vertices"][:2]
            angle = math.atan2(e[1] - c[1], e[0] - c[0]) - math.atan2(
                b[1] - a[1], b[0] - a[0]
            )
            tx, ty = c
        result.append([i, x["set_id"], round(tx, 5), round(ty, 5), round(angle, 9)])
    return result


def write(path, name, data):
    path.write_text(
        name + "=" + json.dumps(data, separators=(",", ":"), allow_nan=False) + ";\n"
    )


def export():
    root = ROOT / "results/anytime"
    out = ROOT / "web-trace/anytime-data"
    out.mkdir(exist_ok=True)
    keys = []
    for name in read(root / "manifest.json")["files"]:
        key = Path(name).stem
        d = read(ROOT / "data/train" / name)
        if not all((root / key / m / "verified.json").exists() for m in "CD"):
            continue
        keys.append(key)
        for mode in "CD":
            run = root / key / mode
            rows = list(
                map(json.loads, (run / "events.jsonl").read_text().splitlines())
            )
            frames = {}
            for row in rows:
                if row.get("gain"):
                    n = row["n"]
                    layout = read(run / f"best-{n}.json")
                    assert validate(d, layout)["n"] == n
                    frames[str(n)] = compact(d, layout)
                for k, v in row.items():
                    if isinstance(v, float):
                        row[k] = round(v, 8)
            layout = read(run / "result.json")
            assert (
                validate(d, layout)["n"]
                == read(run / "verified.json")["n"]
                == rows[-1]["best"]
            )
            frames["final"] = compact(d, layout)
            write(
                out / f"{key}-{mode}.js",
                'window.runs["' + key + "-" + mode + '"]',
                dict(events=rows, frames=frames, d=d),
            )
    write(out / "list.js", "window.files", keys)
    print("Exported", len(keys) * 2, "verified runs")


if __name__ == "__main__":
    export()
