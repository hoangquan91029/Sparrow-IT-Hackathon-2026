"""Prepare K1–K3 and assemble a layout after all search threads exit."""

import json
import sys
from itertools import product
from pathlib import Path
from time import monotonic

from adaptive_plans import span
from schedule_geometry import Geometry
from tiling import read_tile


class DuplicateGeometry(Geometry):
    def handle(self, request):
        if request["op"] == "prepare":
            return self.prepare(request)
        if request["op"] != "duplicate":
            raise ValueError("unknown operation")
        return self.duplicate(request["deadline"])

    def duplicate(self, deadline):
        candidates = []
        tiles = []
        for k in (1, 2, 3):
            path = self.out / f"job-{k}" / "feasible.json"
            try:
                record = json.loads(path.read_text())
                tile = read_tile(self.data, k, record["solution"])
            except (OSError, ValueError, TypeError, KeyError, IndexError) as error:
                candidates.append({"k": k, "error": str(error)[:200]})
                continue
            tiles.append(tile)
            candidates.append({"k": k, "width": tile.width, "width_per_set": tile.width / k})
        if not tiles:
            raise ValueError(f"no valid Sparrow blocks: {candidates}")

        selected = min(tiles, key=lambda tile: (tile.width / tile.k, tile.k))
        entry, _ = self.archive.offer(selected, None, selected.k)
        # Archive.step caches each directed join. Repetition uses only these offsets.
        plans = sorted(self.archive.repeat(entry), key=lambda pair: (-pair[0], span(pair[1])))
        for _, plan in plans:
            if self.consider_if_valid(plan, "duplicate", deadline):
                break
        if not self.plan:
            raise ValueError("could not validate a layout from the selected block")

        plan = self.plan
        copies = len(plan)
        n = self.score["n"]
        tail_attempts = 0
        if (
            n < self.archive.upper
            and monotonic() < deadline
            and not self.try_tail_substitution(plan, tiles, deadline)
            and monotonic() < deadline
        ):
            tail_attempts = 1
            self.try_tail_append(plan, tiles, deadline)

        return {
            "score": self.score,
            "length": self.length,
            "upper": self.archive.upper,
            "candidates": candidates,
            "selected_k": selected.k,
            "copies": copies,
            "orientations": [0 if tile is selected else 180 for tile, _ in plan],
            "offsets": [x for _, x in plan],
            "tail_attempts": tail_attempts,
            "native_stats": dict(self.archive.counters),
        }

    def try_tail_substitution(self, plan, tiles, deadline):
        last_k = plan[-1][0].k
        if last_k not in (2, 3):
            return False
        replacement = next((tile for tile in tiles if tile.k == 5 - last_k), None)
        if replacement is None:
            return False

        orientations = (replacement, self.archive.reverse(replacement))
        count = 1 if last_k == 2 else 2
        reason = "substitute-2-to-3" if last_k == 2 else "substitute-3-to-2-2"
        return self.try_tail_options(plan[:-1], product(orientations, repeat=count), reason, deadline)

    def try_tail_append(self, plan, tiles, deadline):
        remaining = self.archive.upper - self.score["n"]
        for tile in sorted(tiles, key=lambda tile: -tile.k):
            if monotonic() >= deadline:
                return
            if tile.k > min(2, remaining):
                continue
            suffixes = [(tile,), (self.archive.reverse(tile),)]
            if self.try_tail_options(plan, suffixes, f"append-k{tile.k}", deadline):
                return

    def try_tail_options(self, prefix, suffixes, reason, deadline):
        candidates = []
        for suffix in suffixes:
            if monotonic() >= deadline:
                return False
            candidate = prefix.copy()
            try:
                for tile in suffix:
                    start = 0.0
                    if candidate:
                        prev, offset = candidate[-1]
                        start = offset + self.archive.step(prev, tile)
                    candidate.append((tile, start))
            except ValueError:
                continue
            if span(candidate) <= self.data["L"]:
                candidates.append(candidate)

        for candidate in sorted(candidates, key=span):
            if self.consider_if_valid(candidate, reason, deadline):
                return True
        return False

    def consider_if_valid(self, plan, reason, deadline):
        if monotonic() >= deadline:
            return False
        try:
            self.consider(plan, reason)
        except ValueError:
            return False
        return self.plan is plan


def main():
    geometry = DuplicateGeometry(Path(sys.argv[1]), Path(sys.argv[2]))
    for line in sys.stdin:
        request = json.loads(line)
        geometry.updates = []
        try:
            reply = geometry.handle(request)
        except (OSError, ValueError, TypeError, KeyError, IndexError) as error:
            reply = {"error": str(error)[:500]}
        reply["updates"] = geometry.updates
        print(json.dumps(reply, allow_nan=False), flush=True)
        if request["op"] == "duplicate":
            break


if __name__ == "__main__":
    main()
