"""Compare original F, threaded F and K123 on the 12 reference inputs."""

import concurrent.futures
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

root = Path(__file__).resolve().parents[1]
trial = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(trial / "F"))
from geometry import validate


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


ref = read(root / "results/rust-scheduler/manifest.json")
verified = read(root / "results/rust-scheduler/checks.json")
files = ref["files"]
pools = ref["pools"]
assert len(files) == 12 and ref["seed"] == 2026 and len(pools) == 4
cpus = [cpu for pool in pools for cpu in pool]
assert len(cpus) == len(set(cpus)) == 12 and set(cpus) <= os.sched_getaffinity(0)
assert all(len(pool) == 3 for pool in pools)
sources = {}
for name in files:
    source = root / "data/train" / name
    sources[name] = sha(source)
    assert sources[name] == verified["F/" + name]["input_sha256"]
tags = ["F", "FT", "K123"]
hashes = {}
for tag in tags:
    common = [
        "geometry.py",
        "schedule_geometry.py",
        "adaptive_plans.py",
        "native_geometry.py",
        "tiling.py",
        "solve.py",
        "sparrow/target/release/libnesting.so",
    ]
    extra = (
        [
            "scheduler/src/main.rs",
            "scheduler/src/policy.rs",
            "scheduler/src/run.rs",
            "scheduler/target/release/sparrow-schedule",
            "sparrow/target/release/anytime",
            "run-sparrow.sh",
        ]
        if tag == "F"
        else [
            "work/fixed-lanes-1217/target/release/lanes",
            "fixed_lanes/lanes.rs",
            "fixed_lanes/run.py",
            "fixed_lanes/inline.patch",
            "run-fixed-lanes.sh",
        ]
    )
    if tag == "FT":
        extra = [
            "sparrow/target/release/ft",
            "run-sparrow.sh",
            "sparrow/src/boundary.rs",
            "sparrow/src/optimizer/separator.rs",
            "sparrow/Cargo.toml",
            "sparrow/Cargo.lock",
            *[
                "sparrow/src/bin/ft/" + s + ".rs"
                for s in ("main", "policy", "run", "search", "pool")
            ],
        ]
    for path in common + extra:
        h = sha(trial / tag / path)
        hashes[tag + "/" + path] = h
        if path.startswith("sparrow/target/") and not path.endswith("/ft"):
            assert h == ref["source_hashes"][path]
assert hashes["F/scheduler/src/policy.rs"] == hashes["FT/sparrow/src/bin/ft/policy.rs"]
for path in common + ["run-sparrow.sh"]:
    assert hashes["F/" + path] == hashes["FT/" + path]
orders = {}
for i in range(4):
    perm = tags if i % 2 == 0 else tags[::-1]
    for j, name in enumerate(files[i::4]):
        pos = (i // 2 + j) % 3
        orders[name] = perm[pos:] + perm[:pos]
assert len({tuple(v) for v in orders.values()}) == 6
m = {
    "files": files,
    "pools": pools,
    "orders": orders,
    "seed": 2026,
    "workers": 3,
    "hard": 120,
    "F_soft": 90,
    "FT_soft": 90,
    "K123_reserve_s": 1.65,
    "baseline": "8b1da6518f9b286300e8c53c6ea05bb3a9cece93",
    "geometry_K123": "9bc604e0521527cf1656723ab92649a8747d5c94",
    "sources": sources,
    "hashes": hashes,
}
mp = trial / "manifest.json"
if mp.exists():
    assert read(mp) == m
else:
    mp.write_text(json.dumps(m, indent=2))
lock = threading.Lock()


def log(*args):
    with lock:
        print(time.strftime("%X"), *args, flush=True)


def lane(i):
    pool = ",".join(map(str, pools[i]))
    for j in [1, 0, 2]:
        name = files[i + 4 * j]
        src = root / "data/train" / name
        for tag in orders[name]:
            out = trial / "runs" / src.stem / tag
            out.parent.mkdir(parents=True, exist_ok=True)
            if (out / "audit.json").exists():
                assert sha(out / "result.json") == read(out / "audit.json")["sha256"]
                continue
            assert not out.exists(), out
            entry = "run-sparrow.sh" if tag != "K123" else "run-fixed-lanes.sh"
            cmd = [
                "taskset",
                "-c",
                pool,
                "bash",
                trial / tag / entry,
                src,
                out,
                "--seed",
                "2026",
                "--hard",
                "120",
            ]
            if tag != "K123":
                cmd += ["--workers", "3", "--soft", "90"]
            log("START", pool, tag, name)
            start = time.monotonic()
            run = subprocess.run(
                cmd, check=False, capture_output=True, text=True, timeout=126
            )
            elapsed = time.monotonic() - start
            (out.parent / (tag + ".log")).write_text(run.stdout + run.stderr)
            if run.returncode or not (out / "metrics.json").exists():
                log("FAIL", tag, name, elapsed, run.stderr[-500:])
                continue
            metric = read(out / "metrics.json")
            result = validate(read(src), read(out / "result.json"))
            assert (
                metric["n"] == result["n"] and abs(metric["WA"] - result["WA"]) < 0.01
            )
            info = dict(
                wall=elapsed, sha256=sha(out / "result.json"), pool=pools[i], **result
            )
            (out / "audit.json").write_text(json.dumps(info))
            log(
                "OK",
                pool,
                tag,
                name,
                result["n"],
                round(elapsed, 3),
                round(metric.get("overlap_s", 0), 3),
            )


with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
    list(ex.map(lane, range(4)))
assert len(list((trial / "runs").glob("*/*/audit.json"))) == 36
