"""Freeze the E reference and run the Rust scheduler on identical CPU pools."""

import argparse
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from geometry import validate
from rust_benchmark import digest, read
from solve import capacity, save

BASE = Path("results/rust-adaptive")
BINARY = Path("scheduler/target/release/sparrow-schedule")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    root = p.parse_args().out
    root.mkdir(parents=True, exist_ok=True)
    ref = read(BASE / "manifest.json")
    checks = read(BASE / "checks.json")
    files, pools = ref["files"], ref["pools"]
    soft, hard = ref["budgets"]["E"]
    cpus = [n for pool in pools for n in pool]
    if (
        len(set(cpus)) != len(cpus)
        or len(cpus) > capacity()
        or not set(cpus) <= os.sched_getaffinity(0)
    ):
        raise RuntimeError("Reference CPU pools unavailable")
    assert len(files) == 12 and ref["scale"] == 1 and (soft, hard) == (90, 120)
    hashes = {name: digest(name) for name in ref["source_hashes"]}
    for filename, h in ref["source_hashes"].items():
        if not filename.startswith("sparrow/target/"):
            assert hashes[filename] == h, filename
    for name in [
        BINARY,
        Path("scheduler/Cargo.lock"),
        Path("scheduler/Cargo.toml"),
        Path("schedule_geometry.py"),
        Path("geometry.py"),
        Path("tiling.py"),
        *sorted(Path("scheduler/src").glob("*.rs")),
    ]:
        hashes[str(name)] = digest(name)
    frozen = {}
    for i, name in enumerate(files):
        source = Path("data/train") / name
        base = BASE / source.stem / "E"
        assert digest(source) == checks["E/" + name]["input_sha256"]
        assert read(base / "verified.json")["pool"] == pools[i % len(pools)]
        assert digest(base / "result.json") == checks["E/" + name]["sha256"]
        for key in ("metrics.json", "events.jsonl", "result.json", "verified.json"):
            frozen[str(base / key)] = digest(base / key)
    manifest = {
        "files": files,
        "pools": pools,
        "seed": ref["seed"],
        "scale": ref["scale"],
        "baseline": str(BASE),
        "scheduler": "rust",
        "backend": "rust",
        "budgets": {"F": [soft, hard]},
        "source_hashes": hashes,
        "baseline_hashes": frozen,
        "shared_binaries_identical": all(
            hashes[f] == h
            for f, h in ref["source_hashes"].items()
            if f.startswith("sparrow/target/")
        ),
    }
    if (root / "manifest.json").exists() and manifest != read(root / "manifest.json"):
        raise RuntimeError("Source or reference changed. Use a fresh directory.")
    save(root / "manifest.json", manifest)

    def lane(i):
        pool = pools[i]
        for name in files[i :: len(pools)]:
            source = Path("data/train") / name
            out = root / source.stem / "F"
            if (out / "verified.json").exists():
                assert (
                    digest(out / "result.json") == read(out / "verified.json")["sha256"]
                )
                continue
            if out.exists():
                raise RuntimeError(f"Incomplete run in {out}")
            start = time.monotonic()
            result = subprocess.run(
                [
                    "taskset",
                    "-c",
                    ",".join(map(str, pool)),
                    BINARY,
                    source,
                    out,
                    "--soft",
                    str(soft),
                    "--hard",
                    str(hard),
                    "--workers",
                    str(len(pool)),
                    "--seed",
                    str(ref["seed"]),
                ],
                check=True,
            )
            elapsed = time.monotonic() - start
            m = read(out / "metrics.json")
            v = validate(read(source), read(out / "result.json"))
            assert m["n"] == v["n"] > 0 and m["scheduler"] == "rust" and elapsed < hard
            save(
                out / "verified.json",
                dict(
                    **v,
                    wall=elapsed,
                    pool=pool,
                    rc=result.returncode,
                    sha256=digest(out / "result.json"),
                ),
            )
            print(
                time.strftime("%T"),
                name,
                "E",
                checks["E/" + name]["n"],
                "F",
                m["n"],
                "wall",
                round(elapsed, 3),
                "CPU",
                round(m["cpu_s"], 2),
                "errors",
                m["rejected"],
                flush=True,
            )

    with ThreadPoolExecutor(len(pools)) as executor:
        list(executor.map(lane, range(len(pools))))
    assert all(digest(f) == h for f, h in (hashes | frozen).items())
    print("12 verified. All source and reference hashes unchanged.", flush=True)


if __name__ == "__main__":
    main()
