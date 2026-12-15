"""Paired C/D runs in the same CPU pools and sample as the frozen A/D runs."""

import subprocess, sys, time, json, os, argparse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from geometry import validate
from solve import capacity, save


def main():
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    a = p.parse_args()
    root = a.root
    base = json.loads((root / "baseline/manifest.json").read_text())
    files = base["files"]
    pools = base["pools"]
    scale = base["scale"]
    cpus = [c for g in pools for c in g]
    assert len(cpus) == len(set(cpus)) <= capacity() and set(
        cpus
    ) <= os.sched_getaffinity(0)
    manifest = dict(
        base,
        modes="CD",
        adaptive=True,
        budgets={"C": [90 * scale, 90 * scale], "D": [90 * scale, 120 * scale]},
    )
    old = root / "manifest.json"
    if old.exists() and json.loads(old.read_text()) != manifest:
        raise ValueError("Run mismatch")
    save(old, manifest)

    def lane(j):
        pool = pools[j]
        for turn, name in enumerate(files[j :: len(pools)]):
            f = Path("data/train") / name
            for mode in "CD" if (j + turn) % 2 == 0 else "DC":
                out = root / f.stem / mode
                if (out / "verified.json").exists():
                    continue
                if out.exists():
                    out.rename(out.with_name(mode + "-partial-" + str(time.time_ns())))
                soft, hard = manifest["budgets"][mode]
                cmd = [
                    "taskset",
                    "-c",
                    ",".join(map(str, pool)),
                    sys.executable,
                    "anytime.py",
                    "--backend", "python",
                    str(f),
                    str(out),
                    "--soft",
                    str(soft),
                    "--hard",
                    str(hard),
                    "--seed",
                    str(base["seed"]),
                ]
                start = time.monotonic()
                proc = subprocess.run(cmd)
                wall = time.monotonic() - start
                try:
                    score = validate(
                        json.loads(f.read_text()),
                        json.loads((out / "result.json").read_text()),
                    )
                except Exception as err:
                    score = dict(invalid=str(err), n=None)
                save(
                    out / "verified.json",
                    dict(**score, wall=wall, pool=pool, rc=proc.returncode),
                )
                print(
                    time.strftime("%T"),
                    j,
                    name,
                    mode,
                    score["n"],
                    round(wall, 3),
                    proc.returncode,
                    flush=True,
                )

    with ThreadPoolExecutor(len(pools)) as ex:
        list(ex.map(lane, range(len(pools))))


if __name__ == "__main__":
    main()
