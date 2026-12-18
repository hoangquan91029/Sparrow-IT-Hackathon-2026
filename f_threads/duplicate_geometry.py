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
        remaining = self.archive.upper - self.score["n"]
        tail_attempts = int(remaining > 0 and monotonic() < deadline)
        if tail_attempts:
            self.try_tail(plan, tiles, remaining, deadline)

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

    def tail_orientations(self, prefix, tile, count):
        orientations = (tile, self.archive.reverse(tile))
        for suffix in product(orientations, repeat=count):
            yield prefix, suffix

        if prefix:
            # Refit the adjacent block as well so its join to the prefix is checked.
            head = prefix[:-1]
            adjacent = self.archive.reverse(prefix[-1][0])
            for suffix in product(orientations, repeat=count):
                yield head, (adjacent, *suffix)

    def tail_options(self, plan, tiles, remaining):
        # Stable sorting keeps whole-block appends first when both scores tie.
        for tile in tiles:
            if tile.k <= remaining:
                for prefix, suffix in self.tail_orientations(plan, tile, 1):
                    yield prefix, suffix, tile.k, f"append-k{tile.k}"

        last_k = plan[-1][0].k
        if last_k in (2, 3):
            replacement = next((tile for tile in tiles if tile.k == 5 - last_k), None)
            if replacement is not None:
                count = 1 if last_k == 2 else 2
                reason = "substitute-2-to-3" if last_k == 2 else "substitute-3-to-2-2"
                for prefix, suffix in self.tail_orientations(plan[:-1], replacement, count):
                    yield prefix, suffix, 1, reason

    def try_tail(self, plan, tiles, remaining, deadline):
        candidates = []
        for prefix, suffix, gain, reason in self.tail_options(plan, tiles, remaining):
            if monotonic() >= deadline:
                return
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
            length = span(candidate)
            if length <= self.data["L"]:
                # Less length leaves more free area across the fixed fabric width.
                candidates.append((-gain, length, candidate, reason))

        for _, _, candidate, reason in sorted(candidates, key=lambda option: option[:2]):
            if self.consider_if_valid(candidate, reason, deadline):
                return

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
