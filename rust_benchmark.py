"""Run E against the existing frozen D inputs. A new output tree never overwrites D."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from geometry import validate
from solve import capacity, save


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    a = p.parse_args()
    root = a.out
    root.mkdir(exist_ok=True, parents=True)
    baseline = Path("results/anytime")
    manifest = read(baseline / "manifest.json")
    files = manifest["files"]
    pools = manifest["pools"]
    assert len(files) == 12 and manifest["scale"] == 1.0
    cpus = [v for pool in pools for v in pool]
    assert len(set(cpus)) == len(cpus) <= capacity() and set(
        cpus
    ) <= os.sched_getaffinity(0)
    soft, hard = manifest["budgets"]["D"]
    manifest.update(
        modes="E",
        budgets={"E": [soft, hard]},
        baseline="results/anytime/*/D",
        backend="rust",
        source_hashes={
            str(f): digest(f)
            for f in [
                "anytime.py",
                "adaptive_plans.py",
                "native_geometry.py",
                "native/lib.rs",
                "native/tail.rs",
                "sparrow/target/release/anytime",
                "sparrow/target/release/libnesting.so",
            ]
        },
    )
    if (root / "manifest.json").exists():
        assert read(root / "manifest.json") == manifest
    save(root / "manifest.json", manifest)
    checks = read(baseline / "checks.json")

    def run(j):
        pool = pools[j]
        for name in files[j :: len(pools)]:
            inp = Path("data/train") / name
            old = baseline / inp.stem / "D"
            assert digest(inp) == checks["D/" + name]["input_sha256"]
            assert read(old / "verified.json")["pool"] == pool
            assert digest(old / "result.json") == checks["D/" + name]["sha256"]
            out = root / inp.stem / "E"
            if (out / "verified.json").exists():
                continue
            if out.exists():
                raise RuntimeError(f"Incomplete run in {out}. Inspect before resuming.")
            start = time.monotonic()
            proc = subprocess.run(
                [
                    "taskset",
                    "-c",
                    ",".join(map(str, pool)),
                    sys.executable,
                    "anytime.py",
                    inp,
                    out,
                    "--backend",
                    "rust",
                    "--soft",
                    str(soft),
                    "--hard",
                    str(hard),
                    "--seed",
                    str(manifest["seed"]),
                ],
                check=True,
            )
            wall = time.monotonic() - start
            m = read(out / "metrics.json")
            result = validate(read(inp), read(out / "result.json"))
            assert (
                m["n"] == result["n"]
                and m["backend"] == "rust"
                and proc.returncode == 0
                and wall < hard
            )
            save(
                out / "verified.json",
                dict(
                    **result,
                    wall=wall,
                    pool=pool,
                    rc=proc.returncode,
                    sha256=digest(out / "result.json"),
                ),
            )
            print(
                time.strftime("%T"),
                name,
                "D",
                read(old / "metrics.json")["n"],
                "E",
                result["n"],
                round(wall, 3),
                m["native_stats"],
                flush=True,
            )

    with ThreadPoolExecutor(len(pools)) as pool:
        list(pool.map(run, range(len(pools))))


if __name__ == "__main__":
    main()
