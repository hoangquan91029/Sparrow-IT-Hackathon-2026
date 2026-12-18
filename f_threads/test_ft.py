"""FT integration tests. Run under env.sh after build.sh."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
BUILD = (ROOT / "work/f-threads-build/current").resolve()
sys.path.insert(0, str(BUILD))
from duplicate_geometry import DuplicateGeometry
from geometry import validate
from tiling import read_tile


def read(path):
    return json.loads(path.read_text())


class Threads(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)
        self.src = ROOT / "data/train/set_000359.json"
        self.out = self.tmp / "run"

    def test_crash_preserves_valid_layout(self):
        script = self.tmp / "duplicate_geometry.py"
        script.write_text(f"""import sys
sys.path.insert(0,{str(BUILD)!r})
import duplicate_geometry as service
original = service.DuplicateGeometry.duplicate
def crash(self, deadline):
    original(self, deadline)
    raise RuntimeError("test checkpoint recovery")
service.DuplicateGeometry.duplicate = crash
service.main()
""")
        r = subprocess.run(
            [
                BUILD / "sparrow/target/release/ft",
                self.src,
                self.out,
                "--root",
                self.tmp,
                "--soft",
                "2",
                "--hard",
                "8",
            ],
            cwd=self.tmp,
            capture_output=True,
            check=False,
            timeout=9,
        )
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(b"test checkpoint recovery", r.stderr)
        self.assertEqual(read(self.out / "fallback.json")["reason"], "crash")
        score = validate(read(self.src), read(self.out / "result.json"))
        self.assertGreater(score["n"], 0)
        self.assertTrue((self.out / f"best-{score['n']}.json").exists())

    def check_tail_substitution(
        self, length, pair_spacing, triple_spacing, selected_k, initial_count, final_count,
        reason,
    ):
        self.out.mkdir()
        source = self.tmp / "input.json"
        piece = dict(id="p", quantity=1, vertices=[[0, 0], [10, 0], [10, 10], [0, 10]])
        source.write_text(json.dumps(dict(L=length, W=11, pieces=[piece])))
        for k, spacing in ((2, pair_spacing), (3, triple_spacing)):
            job = self.out / f"job-{k}"
            job.mkdir()
            items = [
                dict(item_id=0, transformation=dict(rotation=0, translation=[i * spacing, 0]))
                for i in range(k)
            ]
            record = dict(solution=dict(layout=dict(placed_items=items)))
            (job / "feasible.json").write_text(json.dumps(record))

        geom = DuplicateGeometry(source, self.out)
        geom.updates = []
        reply = geom.handle(dict(op="duplicate", deadline=monotonic() + 2))
        self.assertEqual(reply["selected_k"], selected_k)
        self.assertEqual(reply["score"]["n"], final_count)
        result = read(self.out / "result.json")
        self.assertEqual(validate(geom.data, result)["n"], final_count)
        original = read(self.out / f"best-{initial_count}.json")
        self.assertEqual(validate(geom.data, original)["n"], initial_count)
        if reason:
            self.assertEqual(geom.updates[-1]["reason"], reason)
            self.assertEqual(reply["tail_attempts"], 0)
            prefix_count = initial_count - selected_k
            self.assertEqual(
                [piece for piece in result["placements"] if piece["set_id"] <= prefix_count],
                [piece for piece in original["placements"] if piece["set_id"] <= prefix_count],
            )
        else:
            self.assertEqual([update["reason"] for update in geom.updates], ["duplicate"])
            self.assertEqual(result, original)
            self.assertEqual(reply["tail_attempts"], 1)

    def test_replace_pair_with_triple(self):
        self.check_tail_substitution(56, 11.1, 11.5, 2, 4, 5, "substitute-2-to-3")

    def test_replace_triple_with_two_pairs(self):
        self.check_tail_substitution(86, 15.5, 11.1, 3, 6, 7, "substitute-3-to-2-2")

    def test_preserve_layout_when_tail_does_not_fit(self):
        self.check_tail_substitution(72, 15.5, 11.1, 3, 6, 6, None)

    def make_tail_append_case(self, length):
        self.out.mkdir()
        source = self.tmp / "input.json"
        piece = dict(id="p", quantity=1, vertices=[[0, 0], [10, 0], [10, 6], [0, 6]])
        source.write_text(json.dumps(dict(L=length, W=11, pieces=[piece])))
        tiles = []
        geom = DuplicateGeometry(source, self.out)
        geom.updates = []
        for k, angle, start, spacing in ((1, 0, 0, 0), (2, 0, 0, 11.1), (3, 90, 6, 7.1)):
            job = self.out / f"job-{k}"
            job.mkdir()
            items = [
                dict(item_id=0, transformation=dict(rotation=angle, translation=[start + i * spacing, 0]))
                for i in range(k)
            ]
            solution = dict(layout=dict(placed_items=items))
            (job / "feasible.json").write_text(json.dumps(dict(solution=solution)))
            tiles.append(read_tile(geom.data, k, solution))
        return geom, tiles

    def test_append_k1_after_failed_substitution(self):
        geom, _ = self.make_tail_append_case(54)
        reply = geom.handle(dict(op="duplicate", deadline=monotonic() + 2))
        self.assertEqual(reply["selected_k"], 3)
        self.assertEqual(reply["tail_attempts"], 1)
        self.assertEqual([update["reason"] for update in geom.updates], ["duplicate", "append-k1"])
        self.assertEqual([tile.k for tile, _ in geom.plan], [3, 3, 1])
        self.assertEqual(validate(geom.data, read(self.out / "result.json"))["n"], 7)

    def test_append_k2_when_both_tail_blocks_fit(self):
        geom, tiles = self.make_tail_append_case(65)
        single = tiles[0]
        triple = tiles[-1]
        plan = [(triple, 0), (triple, geom.archive.step(triple, triple))]
        self.assertLessEqual(
            plan[-1][1] + geom.archive.step(triple, single) + single.width,
            geom.data["L"],
        )
        geom.consider(plan, "duplicate")
        geom.try_tail_append(plan, tiles, monotonic() + 2)
        self.assertEqual(geom.updates[-1]["reason"], "append-k2")
        self.assertEqual([tile.k for tile, _ in geom.plan], [3, 3, 2])
        self.assertEqual(validate(geom.data, read(self.out / "result.json"))["n"], 8)

    def test_leave_tail_empty_when_neither_block_fits(self):
        geom, _ = self.make_tail_append_case(50)
        reply = geom.handle(dict(op="duplicate", deadline=monotonic() + 2))
        self.assertEqual(reply["tail_attempts"], 1)
        self.assertEqual([update["reason"] for update in geom.updates], ["duplicate"])
        self.assertEqual(read(self.out / "result.json"), read(self.out / "best-6.json"))

    def test_launcher_rejects_other_search_windows(self):
        for budget in ("90", "114", "116"):
            with self.subTest(budget=budget):
                run = subprocess.run(
                    [ROOT / "run-f-threads.sh", self.src, self.out, "--soft", budget],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                self.assertEqual(run.returncode, 2)
                self.assertIn("115-second search window", run.stderr)
                self.assertFalse(self.out.exists())

    @unittest.skipIf(len(os.sched_getaffinity(0)) < 3, "requires three logical CPUs")
    def test_parallel_search(self):
        subprocess.run(
            [
                BUILD / "run-sparrow.sh",
                self.src,
                self.out,
                "--workers",
                "3",
                "--seed",
                "2026",
                "--soft",
                "6",
                "--hard",
                "10",
            ],
            check=True,
            cwd=self.tmp,
            timeout=11,
        )
        info = read(self.out / "metrics.json")
        score = validate(read(self.src), read(self.out / "result.json"))
        self.assertEqual(info["n"], score["n"])
        self.assertGreater(score["n"], 0)
        self.assertEqual(info["execution"], "threads")
        self.assertGreaterEqual(info["search_joined_s"] - info["search_start_s"], 6)
        candidates = info["candidates"]
        self.assertEqual([c["k"] for c in candidates], [1, 2, 3])
        for c in candidates:
            self.assertAlmostEqual(c["width_per_set"], c["width"] / c["k"])
        expected = min(candidates, key=lambda c: (c["width_per_set"], c["k"]))
        self.assertEqual(info["selected_k"], expected["k"])
        self.assertGreaterEqual(info["native_stats"]["pitch_calls"], 3)
        self.assertIn(info["tail_attempts"], (0, 1))
        self.assertIn(score["n"] - info["copies"] * info["selected_k"], (0, 1, 2))
        self.assertEqual(len(info["offsets"]), info["copies"])
        self.assertTrue(all(angle in (0, 180) for angle in info["orientations"]))
        events = [
            json.loads(line)
            for line in (self.out / "events.jsonl").read_text().splitlines()
        ]
        self.assertEqual(events[1]["action"], "search-joined")
        self.assertTrue(all(e["t"] >= events[1]["t"] for e in events[2:]))
        jobs = [read(self.out / f"job-{i}/thread.json") for i in (1, 2, 3)]
        self.assertEqual(len({r["pid"] for r in jobs}), 1)
        self.assertEqual(len({r["tid"] for r in jobs}), 3)
        self.assertLess(max(r["start_s"] for r in jobs), min(r["end_s"] for r in jobs))
        self.assertEqual({j["k"] for j in jobs}, {1, 2, 3})
        self.assertLessEqual(max(j["end_s"] for j in jobs), info["search_joined_s"])
        for j in jobs:
            self.assertIsNone(j["error"])
            self.assertGreater(j["cpu_s"], 0)


if __name__ == "__main__":
    unittest.main()
