"""Regression and fault injection tests for the adaptive controller."""

import os, sys, time, subprocess, tempfile, unittest, json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from anytime import Controller, depth, block_order, ENGINE
from adaptive_plans import Archive, loose_tail, span
from tiling import Tile, emit
from geometry import validate, hints
from solve import save

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "data/train/set_000870.json"
V = np.array([[0.0, 0.0], [15.0, 0.0], [15.0, 12.0], [0.0, 12.0]])
D = dict(L=48, W=14, pieces=[dict(id="p", quantity=1, vertices=V.tolist())])
T = Tile(1, [("p", 1, 0, V)])


class Scheduler(unittest.TestCase):
    def test_depth(self):
        self.assertEqual(depth(0.002, 12, 4), 2000)
        self.assertEqual(depth(0.01, 1, 4), 100)
        self.assertEqual(depth(0.01, -1, 4), 0)
        self.assertGreater(depth(0.001, 2, 2), depth(0.005, 2, 2))

    def test_complexity_and_upper(self):
        self.assertEqual(block_order(200, 6000, 4), [1, 1, 2])
        self.assertEqual(block_order(15, 500, 5), [1, 2, 3, 4, 5])
        self.assertTrue(all(k <= 2 for k in block_order(14, 420, 2)))
        self.assertEqual(block_order(22, 500, 0), [])

    def test_directed_join_mixed(self):
        a = Archive(D, 3)
        a.offer(T, {}, 1)
        double = Tile(2, [("p", 1, 0, V), ("p", 2, 0, V + [16.1, 0])])
        a.offer(double, {}, 2)
        plans = a.mixed(2, time.monotonic() + 1)
        self.assertEqual(plans[0][0], 3)
        for n, plan in plans:
            self.assertLessEqual(span(plan), D["L"])
            self.assertEqual(validate(D, emit(plan))["n"], n)
        self.assertEqual(a.mixed(4, time.monotonic() + 0.1), [])
        self.assertEqual(a.mixed(1, time.monotonic() - 1), [])

    def test_complete_tail(self):
        plan = [(T, 0.0)]
        out = loose_tail(D, plan, hints(D), 100, time.monotonic() + 1)
        self.assertEqual(validate(D, out)["n"], 2)
        self.assertIsNone(loose_tail(D, plan, hints(D), 200, time.monotonic() - 1))
        self.assertIsNone(
            loose_tail(dict(D, L=16), plan, hints(D), 100, time.monotonic() + 1)
        )


class Faults(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.inp = self.path / "in.json"
        save(self.inp, D)
        self.out = self.path / "run"
        self.engine = self.path / "bad"

    def controller(self, seconds=2):
        self.out.mkdir()
        save(self.out / "result.json", dict(placements=[]))
        self.engine.chmod(0o700)
        c = Controller(
            SimpleNamespace(
                input=self.inp,
                out=self.out,
                workers=1,
                start=time.monotonic(),
                hard=seconds,
                soft=seconds,
                seed=2026,
            ),
            self.engine,
        )
        c.consider(1, 15, "repeat", [(T, 0.0)])
        # Isolate the faulty worker. Otherwise tail packing can legitimately
        # improve the injected one-set checkpoint to two while the worker fails.
        c.tail_at = float("inf")
        self.addCleanup(c.trace.close)
        return c

    def check(self):
        self.assertEqual(
            validate(D, json.loads((self.out / "result.json").read_text()))["n"], 1
        )
        self.assertEqual(
            (self.out / "best-1.json").read_bytes(),
            (self.out / "result.json").read_bytes(),
        )

    def test_crash_preserves_checkpoint(self):
        self.engine.write_text("#!/bin/sh\nexit 5\n")
        c = self.controller()
        c.run()
        self.assertTrue(all(j.status == "crash" for j in c.jobs))
        self.check()

    def test_malformed_preserves_checkpoint(self):
        self.engine.write_text("#!/bin/sh\necho '{' >status.json\n")
        c = self.controller()
        c.run()
        self.assertTrue(c.errors)
        self.check()

    def test_invalid_candidate_and_tie(self):
        self.engine.write_text("#!/bin/sh\nexit 0\n")
        c = self.controller()
        c.consider(2, 30, "tail", candidate=emit([(T, 0.0), (T, 0.0)]))
        self.assertTrue(c.errors)
        c.consider(1, 16, "repeat", [(T, 1.0)])
        self.assertEqual(c.length, 15)
        self.check()

    def test_hung_worker_reaped(self):
        self.engine.write_text("#!/bin/sh\nexec sleep 45\n")
        c = self.controller(1.6)
        c.run()
        self.assertTrue(c.jobs and c.jobs[0].status == "timeout")
        self.assertIsNotNone(c.jobs[0].proc.poll())
        self.check()

    def test_pipeline_watchdog(self):
        # Block controller inside input read. Parent must keep an atomic fallback.
        fifo = self.path / "pipe"
        os.mkfifo(fifo)
        start = time.monotonic()
        subprocess.run(
            [sys.executable, "anytime.py", fifo, self.out, "--hard", "2.4"],
            timeout=3,
            check=True,
        )
        self.assertLess(time.monotonic() - start, 2.4)
        self.assertEqual(
            json.loads((self.out / "fallback.json").read_text())["reason"], "watchdog"
        )
        self.assertEqual(
            validate(D, json.loads((self.out / "result.json").read_text()))["n"], 0
        )

    @unittest.skipUnless(ENGINE.exists(), "build anytime first")
    def test_real_engine(self):
        core = str(min(os.sched_getaffinity(0)))
        start = time.monotonic()
        subprocess.run(
            [
                "taskset",
                "-c",
                core,
                sys.executable,
                "anytime.py",
                SRC,
                self.out,
                "--hard",
                "4",
                "--soft",
                "2.5",
            ],
            timeout=5,
            check=True,
        )
        self.assertLess(time.monotonic() - start, 4)
        score = validate(
            json.loads(SRC.read_text()),
            json.loads((self.out / "result.json").read_text()),
        )
        self.assertGreater(score["n"], 0)
        rows = list(
            map(json.loads, (self.out / "events.jsonl").read_text().splitlines())
        )
        self.assertTrue(all(e["active"] <= 1 for e in rows))
        self.assertTrue(any(e.get("iters", 0) > 0 for e in rows))
        self.assertTrue(any(e["action"] == "compress" for e in rows))
        self.assertEqual(rows[-1]["best"], score["n"])
        self.assertEqual([e["best"] for e in rows], sorted(e["best"] for e in rows))
        for e in rows:
            if e.get("gain"):
                layout = json.loads((self.out / ("best-%d.json" % e["n"])).read_text())
                self.assertEqual(
                    validate(json.loads(SRC.read_text()), layout)["n"], e["n"]
                )
