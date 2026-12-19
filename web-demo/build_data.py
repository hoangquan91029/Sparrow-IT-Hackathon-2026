"""Build the historical benchmark table and charts without bundling layouts."""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = Path(__file__).resolve().with_name("catalog.js")
SOURCES = {"E": "rust-adaptive", "F": "rust-scheduler"}


def main():
    benchmark = ROOT / "results/rust-scheduler"
    manifest = json.loads((benchmark / "manifest.json").read_bytes())
    checks = json.loads((benchmark / "checks.json").read_bytes())
    rows = []
    with (benchmark / "comparison.csv").open() as source:
        for row in csv.DictReader(source):
            case = row["input"]
            for variant, folder in SOURCES.items():
                path = ROOT / "results" / folder / case / variant / "metrics.json"
                metrics = json.loads(path.read_bytes())
                check = checks[f"{variant}/{case}.json"]
                rows.append(dict(
                    case=case, variant=variant, count=int(row[f"{variant}_n"]),
                    waste=float(row[f"{variant}_WA"]), utilization=float(row[f"{variant}_utilization"]),
                    wall=float(row[f"{variant}_wall"]), gap=float(row[f"{variant}_gap"]),
                    local=True, independent=bool(check.get("second_checker", {}).get("valid")),
                    steps=metrics["events"], duration=metrics["seconds"], seed=manifest["seed"],
                ))
    payload = json.dumps({"rows": rows}, separators=(",", ":"))
    DEST.write_text(f"window.sparrowCatalog = {payload};\n", encoding="utf-8")


if __name__ == "__main__":
    main()
