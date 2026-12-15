"""Linux supervisor. Run one instance with a single monotonic wall deadline."""

import time

START = time.monotonic()
import os, json, resource, tempfile, subprocess, argparse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import psutil
from geometry import hints, instance, validate
from tiling import plans, read_tile, emit

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT / "sparrow/target/release/block"


def capacity():
    n = len(os.sched_getaffinity(0))
    cg = Path("/sys/fs/cgroup")
    group = cg / Path("/proc/self/cgroup").read_text().split("::")[-1].strip().lstrip(
        "/"
    )
    while group.is_relative_to(cg):
        if (group / "cpu.max").exists():
            q, t = (group / "cpu.max").read_text().split()
            if q != "max":
                n = min(n, max(1, int(q) // int(t)))
        group = group.parent
    return n


def save(f, x):
    f = Path(f)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(x, allow_nan=False, separators=(",", ":")))
    tmp.replace(f)


def solve(
    path,
    out,
    mode="D",
    scale=1.0,
    seed=2026,
    workers=3,
    limit=120.0,
    adaptive=False,
    weights=(0.23, 0.25, 0.06),
    start=None,
    target=None,
):
    start = start or time.monotonic()
    deadline = start + min(limit, 120.0)
    now = time.monotonic
    cpu0 = time.process_time()

    def childcpu():
        t = resource.getrusage(resource.RUSAGE_CHILDREN)
        return t.ru_utime + t.ru_stime

    children0 = childcpu()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    path = Path(path)
    d = json.loads(path.read_text())
    best = dict(placements=[])
    metrics = validate(d, best)
    save(out / "result.json", best)
    hit = 0 if target == 0 else None
    features = hints(d, *weights) if mode in "BD" else None
    jobs = min(3, capacity(), max(1, workers)) if mode in "CD" else 1
    stats = {}
    tiles = []
    selected = {}
    events = []
    rejects = []
    peak = 0

    # Worker outputs live in unique directories. Never accept stale checkpoints.
    def block(k):
        folder = Path(tempfile.mkdtemp(prefix=f"b{k}-", dir=out))
        budget = [0, 12, 18, 25][k] * scale
        save(folder / "input.json", instance(d, k))
        if features:
            save(folder / "hints.json", features)
        begin = now()
        end = min(deadline - max(0.3, min(3.0, limit * 0.08)), begin + budget + 3.0)
        rec = dict(folder=folder.name, budget=budget, seed=seed + k)
        if begin >= end:
            return k, dict(rec, status="deadline"), None
        with (folder / "log.txt").open("w") as log:
            proc = subprocess.Popen(
                [
                    ENGINE,
                    str(budget),
                    str(seed + k),
                    "adaptive" if adaptive else "fixed",
                ],
                cwd=folder,
                stdout=log,
                stderr=log,
                env=dict(os.environ, RAYON_NUM_THREADS="1"),
            )
            try:
                proc.wait(timeout=max(0, end - now()))
                rec["status"] = "ok" if proc.returncode == 0 else "crash"
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                rec["status"] = "timeout"
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
        rec.update(seconds=now() - begin, exit=proc.returncode)
        for name in ("solution", "initial"):
            f = folder / (name + ".json")
            if not f.exists():
                continue
            try:
                tile = read_tile(d, k, json.loads(f.read_text()))
                rec.update(
                    source=name,
                    width=tile.width,
                    density=k * unit_area / (tile.width * d["W"]),
                )
                return k, rec, tile
            except (ValueError, KeyError, IndexError) as e:
                rec[name + "_error"] = str(e)
        return k, rec, None

    from geometry import area

    unit_area = sum(area(p) * p["quantity"] for p in d["pieces"])

    def consider(candidates):
        nonlocal metrics, best, selected, hit
        for n, plan, meta in sorted(candidates, key=lambda v: -v[0]):
            if n <= metrics["n"] or now() > deadline - 0.25:
                break
            proposed = emit(plan)
            try:
                new = validate(d, proposed)
            except ValueError as exc:
                rejects.append(str(exc))
                continue
            if now() > deadline - 0.15:
                break
            save(out / "result.json", proposed)
            best = proposed
            metrics = new
            selected = meta
            events.append([now() - start, n])
            if target is not None and n >= target and hit is None:
                hit = now() - start
            break

    block_start = now()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futs = {pool.submit(block, k): k for k in (1, 2, 3)}
        parent = psutil.Process()
        while futs:
            rss = parent.memory_info().rss
            for p in parent.children():
                try:
                    rss += p.memory_info().rss
                except psutil.NoSuchProcess:
                    pass
            peak = max(peak, rss)
            done = [f for f in futs if f.done()]
            if not done:
                time.sleep(0.015)
                continue
            for f in done:
                k = futs.pop(f)
                try:
                    _, stats[k], tile = f.result()
                except Exception as exc:
                    stats[k] = dict(status="error", error=str(exc))
                    continue
                if tile:
                    tiles.append(tile)
                    if futs and now() < deadline - 0.5:
                        consider(plans([tile], d))
    block_s = now() - block_start
    if tiles and now() < deadline - 0.5:
        consider(plans(sorted(tiles, key=lambda t: t.k), d))
    metrics.update(
        input=path.name,
        mode=mode,
        scale=scale,
        seed=seed,
        workers=jobs,
        limit=limit,
        adaptive=adaptive,
        weights=weights,
        blocks=stats,
        choice=selected,
        events=events,
        rejected=rejects,
        block_s=block_s,
        peak_mib=peak / 2**20,
        target=target,
        hit_s=hit,
        cpu_s=time.process_time() - cpu0 + childcpu() - children0,
        seconds=now() - start,
    )
    save(out / "metrics.json", metrics)
    return metrics


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("path")
    p.add_argument("out")
    p.add_argument("--mode", choices=list("ABCD"), default="D")
    p.add_argument("--scale", type=float, default=1.0)
    p.add_argument("--seed", type=int, default=2026)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--limit", type=float, default=120.0)
    p.add_argument("--target", type=int)
    p.add_argument("--adaptive", action="store_true")
    p.add_argument("--weights", nargs=3, type=float, default=(0.23, 0.25, 0.06))
    args = p.parse_args()
    if min(args.scale, args.limit) <= 0:
        p.error("positive time required")
    print(json.dumps(solve(**vars(args), start=START)))
