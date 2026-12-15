"""Recheck completed JSONs with the project validator and the separate Giac Du Bo implementation."""

import json, hashlib, argparse
from pathlib import Path
from geometry import validate


def directory(root, key, m):
    if m in "AB":
        return root / "baseline" / key / ("A" if m == "A" else "D")
    return root / key / m


def read(f):
    return json.loads(f.read_text())


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--second", action="store_true")
    parser.add_argument("--partial", action="store_true")
    a = parser.parse_args()
    if a.second:
        from giac_du_bo.geometry import Instance, check
    root = a.root
    scores = {}
    for key in read(root / "manifest.json")["files"]:
        source = Path("data/train") / key
        data = read(source)
        for m in "ABCD":
            p = directory(root, source.stem, m)
            if a.partial and not (p / "verified.json").exists():
                continue
            result = p / "result.json"
            x = read(result)
            score = validate(data, x)
            recorded = read(p / "verified.json")
            metrics = read(p / "metrics.json")
            assert metrics["input"] == key
            assert (
                score["n"] == metrics["n"] == recorded["n"] == metrics["events"][-1][1]
            )
            assert score["n"] > 0 and abs(score["WA"] - metrics["WA"]) < 1e-4
            assert score["gap"] >= 1 - 1e-6
            rec = dict(
                **score,
                placements=len(x["placements"]),
                sha256=digest(result),
                input_sha256=digest(source),
            )
            if a.second:
                check2 = check(Instance.read(data), x)
                assert (
                    check2["valid"]
                    and check2["n"] == score["n"]
                    and abs(check2["WA"] - score["WA"]) < 0.01
                ), (key, m, check2)
                rec["second_checker"] = check2
            scores[m + "/" + key] = rec
    print(
        "Verified",
        len(scores),
        "results, min gap",
        min(r["gap"] for r in scores.values()),
    )
    f = root / (
        "checks-partial.json"
        if a.partial
        else "checks.json"
        if a.second
        else "project-check.json"
    )
    f.write_text(json.dumps(scores, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
