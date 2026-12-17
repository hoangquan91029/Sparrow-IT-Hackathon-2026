"""Make a standalone local report. The drawing uses a rounded copy of final coordinates."""

import csv
import json
import sys
from pathlib import Path

trial = Path(sys.argv[1])
out = Path(sys.argv[2])
root = Path(__file__).resolve().parents[1]


def read(f):
    return json.loads(f.read_text())


def get_rows(f):
    with f.open() as stream:
        return list(csv.DictReader(stream))


def load_case(name):
    data = read(root / "data/train" / (name + ".json"))
    radii = {p["id"]: p.get("radius") for p in data["pieces"]}
    case = {"id": name[-3:]}
    for tag in ["F", "FT", "K123"]:
        path = trial / "runs" / name / tag
        m = read(path / "metrics.json")
        parts = []
        for r in read(path / "result.json")["placements"]:
            points = r["vertices"] if "vertices" in r else [r["center"]]
            coords = [round(v, 2) for pt in points for v in pt]
            if "center" in r:
                coords += [radii[r["piece_id"]]]
            parts.append([r["set_id"], *coords])
        case[tag] = {
            "parts": parts,
            "n": m["n"],
            "wa": m["WA"] / 1e6,
            "util": m["utilization"] * 100,
            "wall": read(path / "audit.json")["wall"],
            "events": m["events"],
        }
    case["jobs"] = [r for r in jobs if r["sample"] == name and r["version"] == "FT"]
    case["threads"] = [r for r in threads if r["sample"] == name]
    return case


jobs = get_rows(out / "jobs.csv")
threads = get_rows(out / "threads.csv")
payload = {
    "summary": read(out / "summary.json"),
    "cases": [load_case(row["sample"]) for row in get_rows(out / "comparison.csv")],
}
template = Path(__file__).with_name("comparison.html.in").read_text()
(out / "benchmark.html").write_text(
    template.replace("__PAYLOAD__", json.dumps(payload, separators=(",", ":")))
)
