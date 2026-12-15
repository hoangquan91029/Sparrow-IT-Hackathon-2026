"""Exercise the production FFI on exact, failed, and recovered placements."""

import unittest
from time import monotonic

import numpy as np

from geometry import hints, validate
from native_geometry import NativeArchive, document, flatten, transform
from tiling import Tile, emit, pitch


def rect(w, h):
    return np.array([[0.0, 0.0], [w, 0.0], [w, h], [0.0, h]])


class NativeTests(unittest.TestCase):
    def test_transforms(self):
        v = rect(7, 12)
        rows = [("a", 1, 0, v), ("b", 1, 3, np.array([[0.0, 0.0]]))]
        a, b = transform(rows, [(0, 1, 15, 5), (1, 0, 19, 30)])
        np.testing.assert_array_equal(a[3], v @ [[0, 1], [-1, 0]] + [15, 5])
        np.testing.assert_array_equal(b[3], [[19, 30]])
        plan = [(Tile(1, rows), 0), (Tile(1, rows), 50)]
        self.assertEqual(document(flatten(plan)), emit(plan))
        with self.assertRaises(ValueError):
            transform(rows, [(1, 0, 0, 0)])

    def test_pitch_both_ways(self):
        v = np.array([[0.0, 0.0], [25, 0], [25, 7], [9, 7], [9, 23], [0, 23]])
        t = Tile(1, [("a", 1, 0, v), ("b", 1, 4, np.array([[18.0, 16.0]]))])
        arc = NativeArchive({"W": 25}, 5)
        for a in [t, arc.reverse(t)]:
            for b in [t, arc.reverse(t)]:
                self.assertEqual(arc.step(a, b), pitch(a, b))
                self.assertTrue(pitch(a, b, clearance_only=True)(arc.step(a, b)))

    def test_deferred_with_circles_and_rotation(self):
        v = rect(50, 20)
        d = {
            "L": 50,
            "W": 31,
            "pieces": [
                {"id": "main", "quantity": 1, "vertices": v.tolist()},
                {"id": "strip", "quantity": 1, "vertices": rect(8, 25).tolist()},
                {"id": "disk", "quantity": 2, "radius": 3},
            ],
        }
        arc = NativeArchive(d, 3)
        core = Tile(1, [("main", 1, 0, v)])
        t = arc.complete_core(core, 1, [1, 2], hints(d), 123, monotonic() + 1)
        self.assertIsNotNone(t)
        self.assertEqual(validate(d, document(t.rows))["n"], 1)
        self.assertEqual(len(core.rows), 1)
        self.assertEqual(arc.counters["completed_cores"], 1)

    def test_crop_then_reinsert(self):
        v = rect(10, 10)
        d = {
            "L": 47,
            "W": 11,
            "pieces": [{"id": "a", "quantity": 2, "vertices": v.tolist()}],
        }
        arc = NativeArchive(d, 2)
        t = Tile(1, [("a", 1, 0, v), ("a", 1, 0, v + [25, 0])])
        arc.offer(t, None, 1)
        res = arc.repair([(t, 0.0)], 1, hints(d), 2, monotonic() + 1)
        self.assertEqual(arc.counters["repair_attempts"], 1)
        self.assertEqual(arc.counters["pieces_placed_in_trials"], 1)
        self.assertEqual(validate(d, document(res.rows))["n"], 2)
        self.assertEqual(len(t.rows), 2)

    def test_partial_and_timeout(self):
        d = {
            "L": 15,
            "W": 15,
            "pieces": [{"id": "a", "quantity": 2, "vertices": rect(10, 10).tolist()}],
        }
        arc = NativeArchive(d, 1)
        for deadline in [monotonic() - 1, monotonic() + 1]:
            self.assertIsNone(arc.fill([], [(0, 1), (0, 1)], hints(d), 3, deadline, 15))
        self.assertEqual(arc.counters["packing_calls"], 1)
        self.assertEqual(arc.counters["pieces_placed_in_trials"], 1)
        self.assertEqual(arc.counters["completed_trials"], 0)

    def test_schedule_and_legacy(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace

        from anytime import Controller

        with TemporaryDirectory() as tmp:
            for backend, name, todo, core in [
                ("python", "253", [1, 2, 3], []),
                ("rust", "253", [1, 2, 3, 1, 3], [2]),
                ("rust", "870", [1, 2, 3, 4, 5], [2, 3]),
                ("rust", "222", [1, 2, 1, 3], [2]),
            ]:
                with self.subTest(backend=backend, name=name):
                    args = SimpleNamespace(
                        input=Path(__file__).resolve().parent
                        / f"data/train/set_000{name}.json",
                        out=Path(tmp),
                        workers=3,
                        start=monotonic(),
                        hard=120,
                        soft=90,
                        seed=2026,
                        backend=backend,
                    )
                    controller = Controller(args)
                    with controller.trace:
                        self.assertEqual(controller.todo, todo)
                        self.assertEqual(controller.core_k, core)
                        if core:
                            selected = controller.core_d["pieces"]
                            self.assertEqual(
                                len(selected), len(controller.core_features["items"])
                            )
                            self.assertEqual(
                                len(selected) + len(controller.omitted),
                                len(controller.d["pieces"]),
                            )

    def test_interior_cavity(self):
        # The only space for the disk is inside the opening of this U.
        v = np.array(
            [
                [0.0, 0.0],
                [40, 0],
                [40, 40],
                [28, 40],
                [28, 10],
                [12, 10],
                [12, 40],
                [0, 40],
            ]
        )
        d = {
            "L": 40,
            "W": 40,
            "pieces": [
                {"id": "U", "quantity": 1, "vertices": v.tolist()},
                {"id": "disk", "quantity": 1, "radius": 6},
            ],
        }
        arc = NativeArchive(d, 2)
        t = arc.complete_core(
            Tile(1, [("U", 1, 0, v)]), 1, [1], hints(d), 7, monotonic() + 1
        )
        self.assertIsNotNone(t)
        self.assertEqual(validate(d, document(t.rows))["n"], 1)
        self.assertTrue(19 <= t.rows[-1][3][0, 0] <= 21)
