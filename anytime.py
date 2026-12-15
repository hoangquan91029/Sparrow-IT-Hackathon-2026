"""Adaptive Sparrow. A separate process supervises the entire optimiser group."""

import time

START = time.monotonic()
import argparse, sys, os, json, subprocess, signal, math, resource
from pathlib import Path
from dataclasses import dataclass
from contextlib import contextmanager

SOFT_DEADLINE = 90
HARD_DEADLINE = 120
ADAPTIVE_SEARCH_DEPTH = ANYTIME_OPTIMIZATION = DYNAMIC_RESOURCE_ALLOCATION = True
now = time.monotonic
ENGINE = Path(__file__).resolve().parent / "sparrow/target/release/anytime"


def args():
    p = argparse.ArgumentParser()
    p.add_argument("input", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--hard", type=float, default=HARD_DEADLINE)
    p.add_argument("--soft", type=float, default=SOFT_DEADLINE)
    p.add_argument("--backend", choices=["rust", "python"], default="rust")
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--seed", type=int, default=2026)
    p.add_argument("--start", type=float, help=argparse.SUPPRESS)
    a = p.parse_args()
    if not 0 < a.hard <= 120 or not a.soft > 0 or a.workers < 1:
        p.error("Invalid budget or worker count")
    a.soft = min(a.hard, a.soft)
    return a


def supervise(a):
    a.out.mkdir(exist_ok=True, parents=True)
    result = a.out / "result.json"
    if result.exists():
        raise FileExistsError(
            "Use a new run directory to preserve existing checkpoints"
        )
    tmp = result.with_suffix(".part")
    tmp.write_text('{"placements":[]}')
    tmp.replace(result)
    end = START + a.hard - min(0.42, a.hard * 0.1)
    if now() >= end:
        return 0
    proc = subprocess.Popen(
        [sys.executable, __file__, *sys.argv[1:], "--start", str(START)],
        start_new_session=True,
        env=dict(
            os.environ,
            OPENBLAS_NUM_THREADS="1",
            OMP_NUM_THREADS="1",
            RAYON_NUM_THREADS="1",
        ),
    )
    try:
        rc = proc.wait(timeout=max(0, end - now()))
        reason = "crash" if rc else None
    except subprocess.TimeoutExpired:
        reason = "watchdog"
    finally:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if reason:
        (a.out / "fallback.json").write_text(
            json.dumps(dict(reason=reason, t=now() - START))
        )
        return 1 if reason == "crash" else 0
    return 0


if __name__ == "__main__":
    cli = args()
    if cli.start is None:
        sys.exit(supervise(cli))

from solve import save, capacity
from geometry import area, hints, validate, instance
from tiling import read_tile, emit
from adaptive_plans import Archive, span, loose_tail


@dataclass
class Job:
    id: int
    k: int
    trial: int
    seed: int
    init: str
    path: Path
    proc: object
    birth: float
    cost: float
    last: float
    heartbeat: float
    width: float = 0
    pitch: float = 0
    rate: float = 0
    iters: int = 0
    age: float = 0
    depth: int = 0
    seq: int = 0
    cmd: int = 0
    phase: int = 0
    base: int = 0
    decision: float = 0
    stopping: float = 0
    switched: float = 0
    status: str = "running"


def depth(cost, remaining, window):
    return max(0, int(min(remaining, window) / max(cost, 0.000001)))


def block_order(polys, vertices, upper):
    sizes = [1, 2, 1, 3] if polys > 32 or vertices > 1450 else [1, 2, 3]
    if polys <= 24 and vertices < 900:
        sizes.extend([4, 5])
    if polys > 85:
        sizes = [1, 1, 2]
    return [k for k in sizes if k <= upper]


class Controller:
    def __init__(self, a, engine=ENGINE):
        self.a = a
        self.engine = engine
        self.start = a.start
        self.out = a.out
        self.hard = a.start + a.hard
        self.soft = a.start + a.soft
        self.d = d = json.loads(a.input.read_text())
        self.best = validate(d, dict(placements=[]))
        self.length = d["L"]
        self.area = sum(area(p) * p["quantity"] for p in d["pieces"])
        self.upper = math.floor((d["L"] * d["W"] + 1e-6) / self.area)
        self.native = getattr(a, "backend", "python") == "rust"
        self.core_jobs = set()
        self.core_k = []
        if self.native:
            from native_geometry import NativeArchive

            self.archive = NativeArchive(d, self.upper)
        else:
            self.archive = Archive(d, self.upper)
        self.features = hints(d)
        self.polys = sum(p["quantity"] for p in d["pieces"])
        self.vertices = sum(
            len(p.get("vertices", [0] * 48)) * p["quantity"] for p in d["pieces"]
        )
        concavity = (
            sum(
                (1 - h["convexity"]) * p["quantity"]
                for h, p in zip(self.features["items"], d["pieces"])
            )
            / self.polys
        )
        self.complexity = (self.vertices / 1000 + self.polys / 28) * (1 + concavity) / 2
        self.order = block_order(self.polys, self.vertices, self.upper)
        self.todo = list(self.order)
        if self.native:
            # Defer only small, compact pieces. Keep long thin components in GLS.
            threshold = min(2800.0, max(area(p) for p in d["pieces"]) * 0.05)
            self.omitted = [
                i
                for i, p in enumerate(d["pieces"])
                if area(p) < threshold and self.features["items"][i]["longest"] < 115
            ]
            if self.omitted and len(self.omitted) < len(d["pieces"]):
                self.core_d = dict(
                    d,
                    pieces=[
                        p for i, p in enumerate(d["pieces"]) if i not in self.omitted
                    ],
                )
                self.core_features = dict(
                    self.features,
                    items=[
                        h
                        for i, h in enumerate(self.features["items"])
                        if i not in self.omitted
                    ],
                )
                self.core_k = [k for k in (2, 3) if k in self.order]
                # Large blocks are expensive on high-vertex inputs. Reserve a
                # full-set restart before spending a worker on deferred pieces.
                if 4 not in self.order:
                    self.core_k = [k for k in self.core_k if k == 2]
                    if self.order.count(1) == 1:
                        self.todo.append(1)
                        if 3 in self.order:
                            self.todo.append(3)

        self.attempts = {}
        self.running = []
        self.jobs = []
        self.history = []
        self.errors = []
        self.cpu = min(a.workers, capacity())
        self.reserve = min(1.55, a.hard * 0.14)
        self.peak = 0
        self.dirty = False
        self.mixed_at = self.tail_at = 0
        self.tails = 0
        self.plan = []
        self.trace = (a.out / "events.jsonl").open("w", buffering=1)
        self.event(
            "start",
            "global",
            upper=self.upper,
            soft=a.soft,
            hard=a.hard,
            polygons=self.polys,
            vertices=self.vertices,
            convexity=1 - concavity,
        )

    def left(self):
        return max(0.0, self.hard - now() - self.reserve)

    def event(self, action, reason, j=None, **detail):
        row = dict(
            t=round(now() - self.start, 4),
            left=round(self.left(), 3),
            reserve=round(self.reserve, 3),
            cpu=self.cpu,
            active=len(self.running),
            best=self.best["n"],
            action=action,
            reason=reason,
            **detail,
        )
        if j:
            row.update(
                id=j.id,
                k=j.k,
                trial=j.trial,
                init=j.init,
                seed=j.seed,
                phase=j.phase,
                iters=j.iters,
                depth=j.depth,
                cost=j.cost,
                width=j.width,
                pitch=j.pitch,
                rate=j.rate,
                stale=now() - j.last,
                density=self.area * j.k / (j.width * self.d["W"]) if j.width else 0,
                estimate=min(self.upper, self.d["L"] * j.k / j.pitch)
                if j.pitch
                else None,
            )
        self.trace.write(json.dumps(row, allow_nan=False, separators=(",", ":")) + "\n")

    def reject(self, err, j=None):
        self.errors.append(str(err)[:160])
        self.event("reject", self.errors[-1], j)

    def consider(self, n, length, reason, plan=None, candidate=None):
        if (
            n < self.best["n"]
            or n == self.best["n"]
            and length >= self.length - 1e-6
            or self.left() <= 0
        ):
            return
        before = now()
        if self.native and candidate is None:
            from native_geometry import document, flatten

            obj = document(flatten(plan))
            if any(getattr(t, "completed_core", False) for t, x in plan):
                reason = "tail-core-" + reason
        else:
            obj = emit(plan) if candidate is None else candidate
        try:
            score = validate(self.d, obj)
            if score["n"] != n:
                raise ValueError("set count")
        except (ValueError, KeyError, TypeError) as err:
            self.reject(err)
            return
        gain = n > self.best["n"]
        save(self.out / "result.json", obj)
        stamp = now() - self.start
        if gain:
            self.history.append([stamp, n])
            # Preserve this first attainment even when the output is replaced.
            os.link(self.out / "result.json", self.out / f"best-{n}.json")
        self.best = score
        self.length = length
        if plan:
            self.plan = plan
        self.event("validated", reason, n=n, length=length, gap=score["gap"], gain=gain)
        self.peak = max(self.peak, now() - before)
        self.reserve = max(self.reserve, 0.6 + 3 * self.peak)

    @contextmanager
    def cpu_slot(self):
        # Borrow one slot for CPU-intensive Python geometry when saturated.
        jobs = [j for j in self.running if j.proc.poll() is None]
        paused = (
            min(jobs, key=lambda j: self.priority(j.k))
            if len(jobs) >= self.cpu
            else None
        )
        if paused:
            paused.proc.send_signal(signal.SIGSTOP)
        try:
            yield
        finally:
            if paused:
                paused.proc.send_signal(signal.SIGCONT)

    def receive(self, j, sol):
        core = j.id in self.core_jobs
        tile = read_tile(self.core_d if core else self.d, j.k, sol)
        raw = sol
        if core:
            filled = self.archive.complete_core(
                tile,
                j.k,
                self.omitted,
                self.features,
                j.seed + j.seq,
                now() + min(0.15, self.left()),
            )
            if filled is None:
                self.event("tail-miss", "deferred", j)
                return
            from native_geometry import document

            if validate(self.d, document(filled.rows))["n"] != j.k:
                raise ValueError("incomplete core")
            tile = filled
            raw = None  # partial Sparrow solutions cannot warm-start full instances
        entry, admitted = self.archive.offer(tile, raw, j.id)
        if core:
            entry.tile.completed_core = True
            entry.reverse.completed_core = True
        t = now()
        new = entry.eff * j.k
        if not j.width or new < j.pitch - 0.01 or tile.width < j.width - 0.01:
            if j.pitch:
                j.rate = 0.4 * j.rate + 0.6 * max(0, j.pitch - new) / max(
                    0.1, t - j.last
                )
            j.last = t
        j.pitch = min(j.pitch or new, new)
        j.width = min(j.width or tile.width, tile.width)
        self.event("feasible", "block", j, admitted=admitted)
        self.dirty |= admitted
        for n, plan in sorted(
            self.archive.repeat(entry), key=lambda x: (-x[0], span(x[1]))
        ):
            self.consider(n, span(plan), "repeat", plan)

    def cost_for(self, k):
        observed = [j.cost for j in self.jobs if j.k == k and j.iters]
        return observed[-1] if observed else 0.0025 * (0.2 + self.complexity) * k**1.25

    def priority(self, k):
        # Rank by estimated fractional gain near the next integer crossing.
        entries = self.archive.entries.get(k)
        best = self.best["n"]
        eff = entries[0].eff if entries else self.d["L"] / max(1, best)
        copies = max(1, self.d["L"] / eff / k)
        rate = max([j.rate for j in self.jobs if j.k == k] + [0.0])
        cost = 0.45 + self.cost_for(k) * 350
        margin = max(0, (best + 1) * eff - self.d["L"])
        reduction = copies * (eff * k * 0.018 + rate * cost)
        chance = min(1, reduction / (margin + 1))
        return (
            min(max(0, self.upper - best), reduction / eff)
            * chance
            / cost
            / (1 + self.attempts.get(k, 0))
        )

    def launch(self):
        core = False
        if self.todo and (len(self.jobs) < 3 or not self.core_k or 4 not in self.order):
            k = self.todo.pop(0)
        elif self.core_k:
            k = self.core_k.pop(0)
            core = True
        else:
            choices = [
                k
                for k in set(self.order)
                if self.attempts.get(k, 0) < (3 if k <= 2 else 2)
                and not any(j.k == k for j in self.running)
            ]
            if not choices:
                return False
            k = max(choices, key=self.priority)
            if self.left() < 0.6 + self.cost_for(k) * 90 or self.priority(k) < 0.0002:
                return False
        trial = self.attempts.get(k, 0)
        if not core:
            self.attempts[k] = trial + 1
        else:
            trial = 0
        seed = self.a.seed + k + trial * 10007
        i = len(self.jobs) + 1
        path = self.out / f"job-{i}"
        path.mkdir()
        if core:
            self.core_jobs.add(i)
        save(path / "input.json", instance(self.core_d if core else self.d, k))
        init = "original" if trial == 1 else "boundary"
        if trial != 1:
            save(path / "hints.json", self.core_features if core else self.features)
            if core:
                init = "core"
        if (
            trial >= 2
            and self.archive.entries.get(k)
            and self.archive.entries[k][0].solution
        ):
            save(path / "warm.json", self.archive.entries[k][0].solution)
            init = "warm"
        if self.left() < 0.1:
            return False
        t = now()
        with (path / "log").open("w") as log:
            proc = subprocess.Popen(
                [self.engine, str(self.left()), str(seed)],
                cwd=path,
                stdout=log,
                stderr=log,
                env=dict(os.environ, RAYON_NUM_THREADS="1"),
            )
        j = Job(i, k, trial, seed, init, path, proc, t, self.cost_for(k), t, t)
        self.jobs.append(j)
        self.running.append(j)
        self.command(
            j, 0, "restart" if trial else "launch", "ranking" if trial else "complexity"
        )
        return True

    def command(self, j, cmd, action, why):
        t = now()
        j.cmd = cmd
        j.decision = t
        j.base = j.iters
        if cmd == 2:
            j.stopping = t
        if cmd == 1 and not j.switched:
            j.switched = t
        window = 4 + min(9, self.complexity * j.k + 2 * j.rate)
        j.depth = depth(j.cost, self.left(), window) if cmd != 2 else 0
        save(j.path / "control.json", [cmd, j.iters + j.depth])
        self.event(action, why, j, score=self.priority(j.k), work_s=j.depth * j.cost)

    def poll(self, j):
        done = j.proc.poll() is not None
        path = j.path / "status.json"
        if path.exists() and (not j.stopping or done and self.left() > 0.2):
            try:
                s = json.loads(path.read_text())
                if s["age"] > j.age:
                    j.heartbeat = now()
                    if s["iters"] > j.iters:
                        cost = (s["age"] - j.age) / (s["iters"] - j.iters)
                        j.cost = (
                            0.6 * cost + 0.4 * j.cost
                            if j.iters
                            else max(0.000001, cost)
                        )
                    j.age, j.iters, j.phase = s["age"], s["iters"], s["phase"]
                if s["seq"] > j.seq:
                    j.seq = s["seq"]
                    saved = json.loads((j.path / "feasible.json").read_text())
                    j.seq = saved["seq"]
                    with self.cpu_slot():
                        self.receive(j, saved["solution"])
            except Exception as err:
                self.reject(err, j)
                if len(self.errors) > 20:
                    self.command(j, 2, "stop", "errors")
        t = now()
        if done:
            if j.status == "running":
                j.status = "crash" if j.proc.returncode else "ok"
            self.running.remove(j)
            self.event("exit", j.status, j)
            return
        if j.stopping:
            if t - j.stopping > 0.48:
                j.proc.kill()
                j.status = "timeout"
            return
        if t - j.heartbeat > max(6, 3 * self.complexity * j.k):
            j.status = "timeout"
            self.command(j, 2, "stop", "heartbeat")
            return
        patience = min(
            17,
            3.8 + 1.8 * self.complexity * j.k + min(4, 140 * j.cost) + min(2, j.rate),
        )
        stale = t - j.last
        chance = self.priority(j.k)
        if t >= self.soft and (
            not j.pitch or stale > patience * 0.55 or chance < 0.001
        ):
            self.command(j, 2, "stop", "soft")
        elif not j.cmd and (
            stale >= patience or self.left() < patience or self.soft - t < patience
        ):
            self.command(j, 1, "compress", "plateau" if stale >= patience else "budget")
        elif j.cmd and t - max(j.last, j.switched) > patience * 0.85:
            self.command(j, 2, "stop", "stale")
        elif (
            t - j.decision > 0.9
            or j.iters - j.base >= j.depth * 0.6
            and t - j.decision > 0.42
        ):
            self.command(
                j, j.cmd, "extend", "progress" if stale < patience * 0.5 else "sample"
            )

    def tiling(self):
        t = now()
        if self.dirty and t >= self.mixed_at and self.left() > 0.1:
            self.dirty = False
            self.mixed_at = t + 1.8
            plans = self.archive.mixed(self.best["n"], t + min(0.55, self.left()))
            self.event("mixed", "prefix", states=self.archive.checked)
            for n, plan in plans:
                self.consider(n, span(plan), "mixed", plan)
        if (
            self.plan
            and t >= self.tail_at
            and self.left() > 0.25
            and self.best["n"] < self.upper
        ):
            self.tails += 1
            self.tail_at = t + 4 + self.complexity
            plan = self.plan
            if self.tails % 3 == 0 and len(plan) > 1:
                plan = plan[:-1]
            n = sum(b.k for b, _ in plan)
            target = min(
                self.upper, self.best["n"] + 1 + (0 if self.native else self.tails % 2)
            )
            seed = self.a.seed + 997 * self.tails
            self.event("tail", "holes", seed=seed, target=target, prefix=n)
            limit = now() + min(0.34, self.left())
            if self.native:
                result = self.archive.repair(
                    plan, self.best["n"], self.features, seed, limit
                )
                if result is not None:
                    self.consider(result.k, result.width, "tail", [(result, 0.0)])
                return
            while n < target and now() < limit:
                cand = loose_tail(self.d, plan, self.features, seed + n, limit)
                if not cand:
                    break
                n += 1
                length = max(v[0] for p in cand["placements"] for v in p["vertices"])
                self.consider(n, length, "tail", candidate=cand)
                if n < target:
                    from tiling import Tile
                    import numpy as np

                    plan = [
                        (
                            Tile(
                                n,
                                [
                                    (
                                        p["piece_id"],
                                        p["set_id"],
                                        0,
                                        np.asarray(p["vertices"]),
                                    )
                                    for p in cand["placements"]
                                ],
                            ),
                            0.0,
                        )
                    ]

    def run(self):
        reason = "budget"
        try:
            while self.left() > 0.04:
                self.cpu = min(capacity(), self.a.workers)
                for j in self.running[:]:
                    if not self.left():
                        break
                    self.poll(j)
                if self.best["n"] >= self.upper:
                    reason = "area"
                    break
                if (
                    self.dirty
                    and now() >= self.mixed_at
                    or self.plan
                    and now() >= self.tail_at
                ):
                    with self.cpu_slot():
                        self.tiling()
                live = sorted(
                    (j for j in self.running if not j.stopping),
                    key=lambda j: self.priority(j.k),
                )
                for j in live[: max(0, len(live) - self.cpu)]:
                    self.command(j, 2, "stop", "quota")
                while (
                    len(self.running) < self.cpu
                    and now() < self.soft
                    and self.left() > 0.22
                ):
                    if not self.launch():
                        break
                if not self.running:
                    self.mixed_at = 0
                    self.tiling()
                    reason = "soft" if now() >= self.soft else "exhausted"
                    break
                time.sleep(min(0.095, self.left()))
        finally:
            for j in self.running:
                if not j.stopping:
                    self.command(j, 2, "stop", reason)
            grace = min(self.hard - 0.55, now() + 0.36)
            for j in self.running[:]:
                try:
                    j.proc.wait(timeout=max(0, grace - now()))
                except subprocess.TimeoutExpired:
                    j.proc.kill()
                    j.proc.wait()
                    j.status = "timeout"
                self.poll(j)
            self.event("finish", reason)
            self.trace.close()
            usage = resource.getrusage(resource.RUSAGE_CHILDREN)
            save(
                self.out / "metrics.json",
                dict(
                    **self.best,
                    input=self.a.input.name,
                    seconds=now() - self.start,
                    events=self.history,
                    upper=self.upper,
                    cpu_s=time.process_time() + usage.ru_utime + usage.ru_stime,
                    soft=self.a.soft,
                    hard=self.a.hard,
                    reason=reason,
                    rejected=self.errors,
                    tail_attempts=self.tails,
                    backend="rust" if self.native else "python",
                    native_stats=dict(self.archive.counters) if self.native else {},
                    controller_cpu_s=time.process_time(),
                    length=self.length,
                    blocks={
                        j.id: dict(
                            k=j.k,
                            seed=j.seed,
                            status=j.status,
                            iters=j.iters,
                            init=j.init,
                        )
                        for j in self.jobs
                    },
                ),
            )


if __name__ == "__main__":
    Controller(cli).run()
