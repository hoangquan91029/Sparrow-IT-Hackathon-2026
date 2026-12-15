import unittest, json, tempfile, copy
from pathlib import Path
from unittest.mock import patch
import numpy as np
import solve
from geometry import validate, feature, instance, hints
from tiling import Tile, emit, plans
from bench import sample

V = [[0, 0], [60, 0], [60, 80], [0, 80]]
D = dict(
    L=6000,
    W=1500,
    pieces=[dict(id="R", quantity=2, vertices=V), dict(id="C", quantity=1, radius=50)],
)
O = dict(
    placements=[
        dict(set_id=1, piece_id="R", vertices=V),
        dict(
            set_id=1, piece_id="R", vertices=[[180, 0], [180, 60], [100, 60], [100, 0]]
        ),
        dict(set_id=1, piece_id="C", center=[260, 50]),
    ]
)


class Checker(unittest.TestCase):
    def test_example_empty(self):
        self.assertEqual(validate(D, O)["n"], 1)
        self.assertEqual(validate(D, dict(placements=[]))["WA"], 9e6)

    def test_circle_gap(self):
        x = copy.deepcopy(O)
        x["placements"][2]["center"] = [231, 50]
        self.assertAlmostEqual(validate(D, x)["gap"], 1.0)
        for c in [[230.999, 50], [200, 50], [231, 49], [5951, 50]]:
            x["placements"][2]["center"] = c
            with self.assertRaises(ValueError):
                validate(D, x)

    def test_circle_circle(self):
        d = dict(L=200, W=100, pieces=[dict(id="c", quantity=2, radius=40)])
        out = dict(
            placements=[dict(set_id=1, piece_id="c", center=[x, 40]) for x in [40, 121]]
        )
        self.assertEqual(validate(d, out)["gap"], 1)
        out["placements"][1]["center"] = [120, 40]
        with self.assertRaises(ValueError):
            validate(d, out)

    def test_reject(self):
        for vertices in [
            V[::-1],
            V[1:],
            V[1:] + V[:1],
            [[0, 0], [59, 0], [60, 80], [0, 80]],
            [[-1, 0], [59, 0], [59, 80], [-1, 80]],
        ]:
            x = copy.deepcopy(O)
            x["placements"][0]["vertices"] = vertices
            with self.assertRaises(ValueError):
                validate(D, x)
        for row in [O["placements"][:-1], O["placements"] + [O["placements"][0]]]:
            with self.assertRaises(ValueError):
                validate(D, dict(placements=row))

    def test_concavity(self):
        v = [[0, 0], [10, 0], [10, 2], [2, 2], [2, 10], [0, 10]]
        d = dict(
            L=10,
            W=10,
            pieces=[
                dict(id="L", quantity=1, vertices=v),
                dict(id="r", quantity=1, radius=2),
            ],
        )
        out = dict(
            placements=[
                dict(set_id=1, piece_id="L", vertices=v),
                dict(set_id=1, piece_id="r", center=[5, 5]),
            ]
        )
        self.assertAlmostEqual(validate(d, out)["gap"], 1)
        out["placements"][1]["center"] = [4.9, 5]
        with self.assertRaises(ValueError):
            validate(d, out)

    def test_schema(self):
        for z in ({}, {"placements": {}}, {"placements": None}):
            with self.assertRaises(ValueError):
                validate(D, z)
        x = copy.deepcopy(O)
        x["placements"][0]["center"] = [0, 0]
        with self.assertRaises(ValueError):
            validate(D, x)

    def test_support(self):
        f = feature({"vertices": [[0, 0], [5, 0], [10, 0], [10, 3], [5, 2], [0, 3]]})
        self.assertEqual(f["support"][0][0], 10)
        self.assertEqual(len(f["angles"]), 4)
        self.assertEqual(len(hints(D)["items"]), 2)
        self.assertEqual(instance(D, 3)["items"][0]["demand"], 6)

    def test_pitch(self):
        d = dict(L=600, W=80, pieces=[dict(id="R", quantity=1, vertices=V)])
        tile = Tile(1, [("R", 1, 0, np.array(V))])
        for n, plan, info in plans([tile], d):
            self.assertEqual(n, 9)
            self.assertEqual(validate(d, emit(plan))["n"], 9)

    def test_both_contacts(self):
        # Alternating asymmetric tiles need two different junction checks.
        v = [[0, 0], [65, 0], [12, 40], [0, 40]]
        d = dict(L=650, W=40, pieces=[dict(id="V", quantity=1, vertices=v)])
        tile = Tile(1, [("V", 1, 0, np.array(v))])
        for n, plan, meta in plans([tile], d):
            score = validate(d, emit(plan))
            self.assertEqual(n, score["n"])
            self.assertGreaterEqual(score["gap"], 1)

    def test_tails(self):
        d = dict(L=187, W=80, pieces=[dict(id="R", quantity=1, vertices=V)])
        single = Tile(1, [("R", 1, 0, np.array(V))])
        double = Tile(2, [("R", 1, 0, np.array(V)), ("R", 2, 0, np.array(V) + [62, 0])])
        options = list(plans([single, double], d))
        self.assertTrue(any(n == 3 and meta["tail"] == 1 for n, plan, meta in options))
        for n, plan, meta in options:
            self.assertEqual(validate(d, emit(plan))["n"], n)

    def test_concave_junction_regression(self):
        from tiling import read_tile

        d = json.loads(Path("data/train/set_000231.json").read_text())
        tile = read_tile(d, 1, json.loads(Path("fixtures/block-231.json").read_text()))
        for n, plan, info in plans([tile], d):
            self.assertEqual(validate(d, emit(plan))["n"], n)

    def test_dataset(self):
        self.assertEqual(len(set(sample(1000, 2026))), 1000)


class Integration(unittest.TestCase):
    def test_all(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "example.json"
            f.write_text(json.dumps(D))
            for m in "ABCD":
                od = Path(td) / m
                s = solve.solve(f, od, m, scale=0.002, adaptive=True)
                self.assertGreater(s["n"], 0, s)
                self.assertEqual(
                    validate(D, json.loads((od / "result.json").read_text()))["n"],
                    s["n"],
                )
                self.assertEqual(
                    s["workers"], min(3, solve.capacity()) if m in "CD" else 1
                )

    def test_fallback(self):
        with (
            tempfile.TemporaryDirectory() as td,
            patch("solve.capacity", return_value=1),
        ):
            x = solve.solve("data/train/set_000000.json", td, "D", scale=0.002)
            self.assertEqual(x["workers"], 1)
            self.assertGreater(x["n"], 0)

    def test_worker_crash(self):
        with tempfile.TemporaryDirectory() as td:
            shim = Path(td) / "worker"
            shim.write_text(
                '#!/bin/sh\nif [ "$2" = "2028" ]; then exit 5; fi\nexec "'
                + str(solve.ENGINE)
                + '" "$@"\n'
            )
            shim.chmod(0o755)
            with patch("solve.ENGINE", shim):
                x = solve.solve("data/train/set_000000.json", td, "D", scale=0.002)
            self.assertGreater(x["n"], 0)
            self.assertEqual(x["blocks"][2]["status"], "crash")

    def test_deadline(self):
        with tempfile.TemporaryDirectory() as td:
            x = solve.solve("data/train/set_000000.json", td, "D", limit=0.8)
            self.assertLess(x["seconds"], 0.8)
            self.assertTrue((Path(td) / "result.json").exists())


if __name__ == "__main__":
    unittest.main()
