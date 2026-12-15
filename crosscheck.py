"""Optional second local implementation, supplied through PYTHONPATH."""

from pathlib import Path
import json
from giac_du_bo.geometry import Instance, check


def main():
    scores = {}
    for root in ("standard", "ablation"):
        for f in sorted(Path("results", root).glob("set_*/*/result.json")):
            d = json.loads(
                Path("data/train", f.parent.parent.name + ".json").read_text()
            )
            score = check(Instance.read(d), json.loads(f.read_text()))
            original = json.loads((f.parent / "verified.json").read_text())
            assert (
                score["valid"]
                and original["n"] == score["n"]
                and abs(score["WA"] - original["WA"]) < 0.01
            ), (f, score)
            scores[str(f)] = score
    print(
        "Validated",
        len(scores),
        "files. Maximum vertex error",
        max(x["rigid_error_max"] for x in scores.values()),
    )
    Path("results/crosscheck.json").write_text(json.dumps(scores, indent=2))


if __name__ == "__main__":
    main()
