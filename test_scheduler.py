"""End-to-end regression tests for the Rust time controller and geometry pipe."""

import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from geometry import validate
from schedule_geometry import Geometry
from rust_benchmark import read
from schedule_benchmark import BINARY
from tiling import Tile

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "data/train/set_000870.json"


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.out = self.path / "out"

    def substitution_case(self, length, order, expired=False):
        self.out.mkdir()
        source = self.path / "input.json"
        piece = dict(id="p", quantity=1, vertices=[[0, 0], [10, 0], [10, 10], [0, 10]])
        source.write_text(json.dumps(dict(L=length, W=11, pieces=[piece])))
        geom = Geometry(source, self.out)
        geom.updates = []
        for k in order:
            job = self.out / f"job-{k}"
            job.mkdir()
            spacing = 11.4 if k == 2 else 11.1
            items = [
                dict(item_id=0, transformation=dict(rotation=0, translation=[i * spacing, 0]))
                for i in range(k)
            ]
            record = dict(seq=1, solution=dict(layout=dict(placed_items=items)))
            (job / "feasible.json").write_text(json.dumps(record))
            deadline = 0 if expired else time.monotonic() + 2
            geom.handle(dict(op="receive", id=k, k=k, core=False, deadline=deadline))
        saved = validate(geom.data, read(self.out / "result.json"))
        self.assertEqual(saved["n"], geom.score["n"])
        return geom

    def test_substitute_late_double(self):
        geom = self.substitution_case(78, [3, 2])
        self.assertEqual([tile.k for tile, _ in geom.plan], [3, 2, 2])
        self.assertEqual(geom.updates[-1]["reason"], "substitute-3-to-2-2")
        for n in (6, 7):
            self.assertEqual(validate(geom.data, read(self.out / f"best-{n}.json"))["n"], n)

    def test_substitute_late_triple(self):
        geom = self.substitution_case(78, [2, 3])
        self.assertEqual(geom.score["n"], 7)
        self.assertEqual(geom.updates[-1]["reason"], "substitute-3-to-2-2")

    def test_substitution_does_not_fit(self):
        geom = self.substitution_case(77, [3, 2])
        self.assertEqual([tile.k for tile, _ in geom.plan], [3, 3])
        self.assertFalse((self.out / "best-7.json").exists())

    def test_substitution_retry_after_timeout(self):
        geom = self.substitution_case(78, [3, 2], expired=True)
        self.assertEqual(geom.score["n"], 6)
        geom.handle(dict(op="mixed", deadline=time.monotonic() + 2))
        self.assertEqual(geom.score["n"], 7)
        self.assertIn("substitute-3-to-2-2", [u["reason"] for u in geom.updates])

    def test_final_substitution_rejects_collision(self):
        geom = self.substitution_case(78, [3, 2], expired=True)
        original = (self.out / "result.json").read_bytes()
        step = geom.archive.step
        geom.archive.step = lambda first, second: 0.0
        geom.handle(dict(op="substitute", deadline=time.monotonic() + 2))
        self.assertEqual((self.out / "result.json").read_bytes(), original)
        geom.archive.step = step
        geom.handle(dict(op="substitute", deadline=time.monotonic() + 2))
        self.assertEqual(geom.score["n"], 7)

    def test_substitution_without_prefix(self):
        geom = self.substitution_case(44, [3])
        triple = geom.plan[0][0]
        double = Tile(2, triple.rows[:2])
        geom.archive.offer(double, {}, 2)
        suffixes = geom.archive.substitute_last_block(geom.plan, time.monotonic() + 2)
        self.assertEqual(len(suffixes), 4)
        self.assertTrue(all(pair[0][1] == 0 for pair in suffixes))
        geom.handle(dict(op="substitute", deadline=time.monotonic() + 2))
        self.assertEqual(geom.score["n"], 4)

    def launch(self, *args, source=SOURCE, check=True):
        return subprocess.run(
            [BINARY, source, self.out, *args],
            check=check,
            capture_output=True,
            timeout=8,
        )

    def test_invalid_limits(self):
        for opt, value in [
            ("--workers", "0"),
            ("--hard", "121"),
            ("--soft", "0"),
            ("--hard", "NaN"),
        ]:
            with self.subTest(option=opt, value=value):
                self.assertNotEqual(self.launch(opt, value, check=False).returncode, 0)
        self.assertFalse(self.out.exists())

    def test_existing_result(self):
        self.out.mkdir()
        p = self.out / "result.json"
        p.write_text('{"placements":[]}')
        self.assertNotEqual(self.launch(check=False).returncode, 0)
        self.assertEqual(p.read_text(), '{"placements":[]}')

    def test_watchdog(self):
        fifo = self.path / "pipe"
        os.mkfifo(fifo)
        start = time.monotonic()
        self.launch("--hard", "2.5", source=fifo)
        self.assertLess(time.monotonic() - start, 2.5)
        self.assertEqual(read(self.out / "fallback.json")["reason"], "watchdog")
        self.assertEqual(validate(read(SOURCE), read(self.out / "result.json"))["n"], 0)

    def test_failure_preserves_valid_layout(self):
        # Inject a broken status update after a stub worker has produced a checkpoint.
        root = self.path / "stub"
        binpath = root / "sparrow/target/release/anytime"
        binpath.parent.mkdir(parents=True)
        (root / "schedule_geometry.py").symlink_to(ROOT / "schedule_geometry.py")
        binpath.write_text("""#!/bin/sh
until test -e ../best-1.json; do
  printf '{"age":0.1,"iters":1,"seq":1,"phase":1}' > status.part
  printf '{"seq":1,"solution":{"layout":{"placed_items":[{"item_id":0,"transformation":{"rotation":0,"translation":[0,0]}}]}}}' > feasible.part
  mv feasible.part feasible.json
  mv status.part status.json
  sleep 0.08
done
printf 'broken' > status.part
mv status.part status.json
sleep 7
""")
        binpath.chmod(0o755)
        data = {
            "L": 16,
            "W": 14,
            "pieces": [
                {
                    "quantity": 1,
                    "id": "a",
                    "vertices": [[0, 0], [10, 0], [10, 10], [0, 10]],
                }
            ],
        }
        source = self.path / "input.json"
        source.write_text(json.dumps(data))
        result = self.launch(
            "--workers", "1", "--root", root, "--hard", "4", source=source, check=False
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(read(self.out / "fallback.json")["reason"], "crash")
        self.assertEqual(validate(data, read(self.out / "result.json"))["n"], 1)

    def test_real_worker_on_one_lane(self):
        start = time.monotonic()
        subprocess.run(
            [
                "taskset",
                "-c",
                str(min(os.sched_getaffinity(0))),
                BINARY,
                SOURCE,
                self.out,
                "--workers",
                "3",
                "--soft",
                "2.4",
                "--hard",
                "4.5",
            ],
            check=True,
            timeout=6,
        )
        self.assertLess(time.monotonic() - start, 4.5)
        d = read(SOURCE)
        score = validate(d, read(self.out / "result.json"))
        m = read(self.out / "metrics.json")
        self.assertEqual(m["scheduler"], "rust")
        self.assertEqual(score["n"], m["n"])
        self.assertGreater(m["n"], 0)
        self.assertFalse(m["rejected"])
        self.assertTrue(m["cpu_s"] >= m["scheduler_cpu_s"] > 0)
        log = list(
            map(json.loads, (self.out / "events.jsonl").read_text().splitlines())
        )
        self.assertTrue(all(e["active"] <= 1 for e in log))
        self.assertTrue(
            all(e["t"] < 2.5 for e in log if e["action"] in ("launch", "restart"))
        )
        self.assertTrue(any(e["action"] == "compress" for e in log))
        self.assertEqual([e["best"] for e in log], sorted(e["best"] for e in log))
        for t, n in m["events"]:
            self.assertTrue(0 < t < m["seconds"])
            self.assertEqual(validate(d, read(self.out / f"best-{n}.json"))["n"], n)
