"""Stratified paired, resumable benchmark. No fixture or filename logic in solver."""

import argparse, subprocess, sys, os, json, time, random
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from geometry import validate
from solve import capacity, save, solve


def sample(count, seed):
    files = sorted(Path("data/train").glob("set_*.json"))
    assert len(files) == 1000 and 1 <= count <= 1000

    def complexity(f):
        ps = json.loads(f.read_text())["pieces"]
        return sum(p["quantity"] * len(p.get("vertices", [0])) for p in ps)

    files.sort(key=lambda f: (complexity(f), f.name))
    rng = random.Random(seed)
    return [
        rng.choice(files[i * 1000 // count : (i + 1) * 1000 // count])
        for i in range(count)
    ]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--count", type=int, default=12)
    p.add_argument("--scale", type=float, default=1.0)
    p.add_argument("--modes", default="AD")
    p.add_argument("--seed", type=int, default=2026)
    p.add_argument("--lanes", type=int, default=1)
    p.add_argument("--adaptive", action="store_true")
    p.add_argument(
        "--warm", action="store_true", help="Reuse an interpreter per CPU pool"
    )
    args = p.parse_args()
    files = sample(args.count, args.seed)
    out = args.out
    out.mkdir(exist_ok=True, parents=True)
    cpus = sorted(os.sched_getaffinity(0))[: capacity()]
    lanes = min(args.lanes, max(1, len(cpus) // 3))
    pools = [cpus[j::lanes][:3] for j in range(lanes)]
    info = dict(
        files=[f.name for f in files],
        pools=pools,
        scale=args.scale,
        seed=args.seed,
        adaptive=args.adaptive,
        modes=args.modes,
    )
    if args.warm:
        info["warm"] = True
    manifest = out / "manifest.json"
    if manifest.exists() and json.loads(manifest.read_text()) != info:
        raise ValueError("Use a separate run folder")
    save(manifest, info)

    def run(j):
        pool = pools[j]
        if args.warm:
            os.sched_setaffinity(0, pool)
        for turn, f in enumerate(files[j::lanes]):
            for mode in args.modes if (turn + j) % 2 == 0 else args.modes[::-1]:
                od = out / f.stem / mode
                if (od / "verified.json").exists():
                    continue
                cmd = [
                    "taskset",
                    "-c",
                    ",".join(map(str, pool)),
                    sys.executable,
                    "solve.py",
                    str(f),
                    str(od),
                    "--mode",
                    mode,
                    "--seed",
                    str(args.seed),
                    "--scale",
                    str(args.scale),
                ]
                if args.adaptive:
                    cmd += ["--adaptive"]
                start = time.monotonic()
                if args.warm:
                    solve(
                        f,
                        od,
                        mode=mode,
                        scale=args.scale,
                        adaptive=args.adaptive,
                        seed=args.seed,
                    )
                else:
                    subprocess.run(
                        cmd, check=True, timeout=120, stdout=subprocess.DEVNULL
                    )
                wall = time.monotonic() - start
                m = json.loads((od / "metrics.json").read_text())
                test = validate(
                    json.loads(f.read_text()),
                    json.loads((od / "result.json").read_text()),
                )
                assert test["n"] == m["n"] and wall < 120
                save(od / "verified.json", dict(**test, wall=wall, pool=pool))
                print(
                    time.strftime("%H:%M:%S"),
                    j,
                    f.stem,
                    mode,
                    test["n"],
                    round(wall, 3),
                    [b["status"] for b in m["blocks"].values()],
                    flush=True,
                )

    if args.warm:
        import multiprocessing as mp

        procs = [
            mp.get_context("fork").Process(target=run, args=(j,)) for j in range(lanes)
        ]
        for proc in procs:
            proc.start()
        for proc in procs:
            proc.join()
        if any(proc.exitcode for proc in procs):
            raise RuntimeError("lane failed")
        return
    with ThreadPoolExecutor(lanes) as ex:
        list(ex.map(run, range(lanes)))


if __name__ == "__main__":
    main()
