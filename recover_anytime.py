"""Verify controller-complete outputs whose external benchmark process was interrupted."""

import json
from pathlib import Path
from geometry import validate
from solve import save


def recover(root):
    manifest = json.loads((root / "manifest.json").read_text())
    for idx, name in enumerate(manifest["files"]):
        for mode in "CD":
            path = root / Path(name).stem / mode
            if (path / "verified.json").exists() or not (
                path / "metrics.json"
            ).exists():
                continue
            m = json.loads((path / "metrics.json").read_text())
            events = list(
                map(json.loads, (path / "events.jsonl").read_text().splitlines())
            )
            assert events[-1]["action"] == "finish" and events[-1]["active"] == 0
            assert not (path / "fallback.json").exists()
            assert (
                m["input"] == name
                and [m["soft"], m["hard"]] == manifest["budgets"][mode]
                and m["seconds"] < m["hard"]
            )
            result = validate(
                json.loads((Path("data/train") / name).read_text()),
                json.loads((path / "result.json").read_text()),
            )
            assert result["n"] == m["n"] == events[-1]["best"] == m["events"][-1][1]
            save(
                path / "verified.json",
                dict(
                    **result,
                    wall=None,
                    rc=None,
                    controller_wall=m["seconds"],
                    recovered=True,
                    pool=manifest["pools"][idx % len(manifest["pools"])],
                ),
            )
            print(path, m["seconds"], result)


if __name__ == "__main__":
    recover(Path("results/anytime"))
