"""Geometry service for the Rust scheduler. One JSON response per request.

Only the Rust process chooses work, time allowances, workers and stop conditions.
The service owns the in-memory geometry archive and writes validated checkpoints.
"""

import json
import math
import os
import sys
from pathlib import Path
from time import monotonic

from adaptive_plans import span
from geometry import area, hints, instance, validate
from native_geometry import NativeArchive, document, flatten
from solve import save
from tiling import read_tile


class Geometry:
    def __init__(self, source, out):
        self.out = out
        self.data = d = json.loads(source.read_text())
        pieces = d["pieces"]
        self.features = hints(d)
        features = self.features["items"]
        threshold = min(2800.0, max(map(area, pieces)) * 0.05)
        self.omitted = [
            i
            for i, p in enumerate(pieces)
            if area(p) < threshold and features[i]["longest"] < 115
        ]
        keep = [i for i in range(len(pieces)) if i not in self.omitted]
        self.core = dict(d, pieces=[pieces[i] for i in keep])
        self.core_features = dict(self.features, items=[features[i] for i in keep])
        count = sum(p["quantity"] for p in pieces)
        vertices = sum(p["quantity"] * len(p.get("vertices", [0] * 48)) for p in pieces)
        concavity = (
            sum((1 - h["convexity"]) * p["quantity"] for h, p in zip(features, pieces))
            / count
        )
        self.area = sum(area(p) * p["quantity"] for p in pieces)
        upper = math.floor((d["L"] * d["W"] + 1e-6) / self.area)
        self.info = {
            "upper": upper,
            "length": d["L"],
            "polygons": count,
            "vertices": vertices,
            "concavity": concavity,
            "core": bool(keep and self.omitted),
        }
        self.archive = NativeArchive(d, upper)
        self.score = validate(d, {"placements": []})
        self.length = d["L"]
        self.plan = []

    def consider(self, plan, why, *, deadline=None):
        length = span(plan)
        n = sum(t.k for t, _ in plan)
        if n < self.score["n"] or (
            n == self.score["n"] and length >= self.length - 1e-6
        ):
            return
        out = document(flatten(plan))
        score = validate(self.data, out)
        if score["n"] != n:
            raise ValueError("incomplete plan")
        if deadline is not None and monotonic() >= deadline:
            return
        gain = n > self.score["n"]
        path = self.out / "result.json"
        save(path, out)
        if gain:
            os.link(path, self.out / f"best-{n}.json")
        self.plan, self.length, self.score = plan, length, score
        if any(getattr(t, "completed_core", False) for t, _ in plan):
            why = "tail-core-" + why
        self.updates.append(
            {
                "reason": why,
                "n": n,
                "gain": gain,
                "length": length,
                "gap": score["gap"],
                "stamp": monotonic(),
            }
        )

    def try_substitution(self, deadline):
        if self.score["n"] >= self.archive.upper:
            return
        for suffix in self.archive.substitute_last_block(self.plan, deadline):
            if monotonic() >= deadline:
                return
            try:
                self.consider(
                    self.plan[:-1] + suffix, "substitute-3-to-2-2", deadline=deadline
                )
            except ValueError:
                # A rejected geometric fit leaves the validated checkpoint intact.
                continue
            return

    def prepare(self, req):
        folder = self.out / f"job-{req['id']}"
        folder.mkdir()
        k = req["k"]
        init = req["init"]
        core = init == "core"
        save(folder / "input.json", instance(self.core if core else self.data, k))
        if init != "original":
            save(folder / "hints.json", self.core_features if core else self.features)
        if init == "warm":
            sol = next(
                (e.solution for e in self.archive.entries.get(k, []) if e.solution),
                None,
            )
            if sol:
                save(folder / "warm.json", sol)
            else:
                init = "boundary"
        return {"init": init}

    def receive(self, req):
        i, k = req["id"], req["k"]
        record = json.loads((self.out / f"job-{i}/feasible.json").read_text())
        sol = record["solution"]
        core = req["core"]
        tile = read_tile(self.core if core else self.data, k, sol)
        if core:
            tile = self.archive.complete_core(
                tile,
                k,
                self.omitted,
                self.features,
                req["seed"] + record["seq"],
                req["deadline"],
            )
            if tile is None:
                return {"seq": record["seq"], "miss": True}
            if validate(self.data, document(tile.rows))["n"] != k:
                raise ValueError("incomplete core")
            sol = None
        entry, admitted = self.archive.offer(tile, sol, i)
        if core:
            entry.tile.completed_core = entry.reverse.completed_core = True
        for _, plan in sorted(
            self.archive.repeat(entry), key=lambda x: (-x[0], span(x[1]))
        ):
            self.consider(plan, "repeat")
        if k == 3 or (k == 2 and admitted):
            self.try_substitution(req["deadline"])
        return {
            "seq": record["seq"],
            "pitch": entry.eff * k,
            "width": tile.width,
            "admitted": admitted,
        }

    def handle(self, r):
        op = r["op"]
        if op == "init":
            return self.info
        if op == "prepare":
            return self.prepare(r)
        if op == "receive":
            return self.receive(r)
        if op == "substitute":
            self.try_substitution(r["deadline"])
            return {}
        if op == "mixed":
            # Retry before DP if the shorter receive budget expired.
            self.try_substitution(r["deadline"])
            for _, plan in self.archive.mixed(self.score["n"], r["deadline"]):
                self.consider(plan, "mixed")
            return {"states": self.archive.checked}
        if op == "tail":
            plan = self.plan
            if r["trim"] and len(plan) > 1:
                plan = plan[:-1]
            if plan:
                tile = self.archive.repair(
                    plan, self.score["n"], self.features, r["seed"], r["deadline"]
                )
                if tile is not None:
                    self.consider([(tile, 0.0)], "tail")
            return {"prefix": sum(t.k for t, _ in plan)}
        if op == "finish":
            return {
                "score": self.score,
                "length": self.length,
                "native_stats": dict(self.archive.counters),
            }
        raise ValueError("unknown operation")


def main():
    geom = Geometry(Path(sys.argv[1]), Path(sys.argv[2]))
    for line in sys.stdin:
        request = json.loads(line)
        geom.updates = []
        try:
            reply = geom.handle(request)
        except (OSError, ValueError, TypeError, KeyError, IndexError) as e:
            reply = {"error": str(e)[:200]}
        reply["updates"] = geom.updates
        print(json.dumps(reply, separators=(",", ":"), allow_nan=False), flush=True)
        if request["op"] == "finish":
            break


if __name__ == "__main__":
    main()
