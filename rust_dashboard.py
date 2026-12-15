"""Offline comparison with recorded first-attainment and final layouts."""

import argparse
import json
from pathlib import Path

from geometry import validate
from rust_benchmark import read
from tracing.anytime_data import compact


def snapshots(folder, d):
    m = read(folder / "metrics.json")
    trace = [
        e
        for e in map(json.loads, (folder / "events.jsonl").read_text().splitlines())
        if e["action"] == "validated"
    ]
    gains = [e for e in trace if e["gain"]]
    assert len(gains) == len(m["events"])
    frames = []
    steps = [
        (t, n, folder / f"best-{n}.json", e) for (t, n), e in zip(m["events"], gains)
    ]
    steps.append((m["seconds"], m["n"], folder / "result.json", trace[-1]))
    for t, n, path, event in steps:
        out = read(path)
        score = validate(d, out)
        assert n == score["n"] == event["n"]
        frames.append([t, n, score["utilization"], event["reason"], compact(d, out)])
    return {"frames": frames, "cpu": m["cpu_s"], "seconds": m["seconds"]}


def export(root, first):
    data = []
    for name in read(root / "manifest.json")["files"]:
        source = Path("data/train") / name
        key = source.stem
        d = read(source)
        runs = [
            snapshots(path / key / m, d)
            for path, m in [(Path("results/anytime"), "D"), (root, "E")]
        ]
        data.append(
            {
                "key": key,
                "sheet": d,
                "runs": runs,
                "trial": read(first / key / "E/metrics.json")["n"],
            }
        )
    payload = {
        "cases": data,
        "summary": read(root / "summary.json"),
        "initial": read(first / "summary.json")["E"],
    }
    page = (
        Path("rust_dashboard.html.in")
        .read_text()
        .replace(
            "/*DATA*/",
            json.dumps(payload, separators=(",", ":"), allow_nan=False).replace(
                "<", "\\u003c"
            ),
        )
    )
    (root / "benchmark.html").write_text(page)
    print(
        len(data),
        "files,",
        sum(len(v["frames"]) for item in data for v in item["runs"]),
        "layouts checked",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--first", default=Path("results/rust-tail"), type=Path)
    a = p.parse_args()
    export(a.root, a.first)
