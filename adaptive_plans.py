"""Candidate block archive, directed pitch graph and independent loose-piece tail search."""

import math
import time
from dataclasses import dataclass
from functools import lru_cache
import numpy as np
import shapely as sh
from tiling import pitch, emit


@dataclass
class Entry:
    tile: object
    reverse: object
    eff: float
    solution: dict
    worker: int


def span(plan):
    return plan[-1][1] + plan[-1][0].width if plan else 0.0


class Archive:
    def __init__(self, d, upper):
        self.d = d
        self.upper = upper
        self.entries = {}
        self.step = lru_cache(maxsize=450)(pitch)
        self.checked = 0

    def reverse(self, tile):
        return tile.flip(self.d["W"])

    def offer(self, tile, sol, wid):
        """Keep champions by asymptotic pitch and finite initial width separately."""
        rev = self.reverse(tile)
        pp = self.step(tile, tile)
        alt = (self.step(tile, rev) + self.step(rev, tile)) / 2
        eff = min(pp, alt) / tile.k
        entry = Entry(tile, rev, eff, sol, wid)
        old = self.entries.get(tile.k, [])
        candidates = old + [entry]
        by_cost = min(candidates, key=lambda b: (b.eff, b.tile.width))
        by_width = min(candidates, key=lambda b: (b.tile.width, b.eff))
        self.entries[tile.k] = [by_cost] + (
            [by_width] if by_cost is not by_width else []
        )
        return entry, any(x is entry for x in self.entries[tile.k])

    def repeat(self, e):
        a, f = e.tile, e.reverse
        # Both joins must be feasible. The two directed offsets need not be equal.
        for order in [(a, a), (a, f), (f, a)]:
            plan = [(order[0], 0.0)]
            while len(plan) * a.k + a.k <= self.upper:
                nxt = order[len(plan) % 2]
                prev, x = plan[-1]
                off = x + self.step(prev, nxt)
                if off + nxt.width > self.d["L"]:
                    break
                plan.append((nxt, off))
            yield len(plan) * a.k, plan

    def substitute_last_block(self, plan, deadline):
        """Replace the final three-set tile with two copies of a two-set tile."""
        if not plan or plan[-1][0].k != 3:
            return []
        candidates = []
        for entry in self.entries.get(2, []):
            orientations = (entry.tile, entry.reverse)
            for first in orientations:
                if time.monotonic() >= deadline:
                    return []
                start = 0.0
                if len(plan) > 1:
                    prev, offset = plan[-2]
                    start = offset + self.step(prev, first)
                for second in orientations:
                    if time.monotonic() >= deadline:
                        return []
                    next_start = start + self.step(first, second)
                    if next_start + second.width <= self.d["L"]:
                        candidates.append([(first, start), (second, next_start)])
        return sorted(candidates, key=span)

    def mixed(self, best, deadline):
        """For each (set count,last oriented tile), keep only the leftmost end.
        The half-span penetration cap in tiling.pitch separates non-neighbours.
        Every prefix length is eligible, including one fewer main copy.
        """
        opts = [
            a
            for group in self.entries.values()
            for e in group
            for a in (e.tile, e.reverse)
        ]
        if not opts:
            return []
        L = self.d["L"]
        min_add = min(a.width / (2 * a.k) for a in opts)
        states = {0: {None: (0.0, [])}}
        answers = {}
        # No pixel grid, no discretisation of the pitches.
        for n in range(min(self.upper, math.floor(L / min_add)) + 1):
            if time.monotonic() >= deadline:
                break
            for prev, (end, plan) in states.pop(n, {}).items():
                if n and (n not in answers or end < span(answers[n])):
                    answers[n] = plan
                if n + math.floor((L - end) / min_add) < best:
                    continue
                for nxt in opts:
                    if time.monotonic() >= deadline:
                        break
                    count = n + nxt.k
                    if count > self.upper or end + nxt.width / 2 > L:
                        continue
                    start = (
                        0 if prev is None else end - prev.width + self.step(prev, nxt)
                    )
                    stop = start + nxt.width
                    if stop > L:
                        continue
                    bucket = states.setdefault(count, {})
                    if nxt not in bucket or stop < bucket[nxt][0]:
                        bucket[nxt] = (stop, plan + [(nxt, start)])
                        self.checked += 1
        return [(n, answers[n]) for n in sorted(answers, reverse=True) if n >= best]


def loose_tail(d, plan, features, seed, deadline):
    """Try one complete additional set, using boundary and hole probes.
    Discard the entire partial trial on failure. Final validation is external.
    """
    if not plan or any("radius" in p for p in d["pieces"]):
        return None
    rng = np.random.default_rng(seed)
    placed = emit(plan)["placements"]
    n = sum(b.k for b, _ in plan)
    g = [sh.Polygon(p["vertices"]) for p in placed]
    tree = sh.STRtree(g)
    last = span(plan)
    extra = []
    L, W = d["L"], d["W"]
    pieces = [
        (p, h)
        for p, h in zip(d["pieces"], features["items"])
        for _ in range(p["quantity"])
    ]
    pieces.sort(key=lambda v: -v[1]["area"] * v[1]["priority"] * rng.uniform(0.9, 1.1))
    for p, h in pieces:
        if time.monotonic() >= deadline:
            return None
        raw = np.asarray(p["vertices"])
        angles = np.array(h["angles"] + [0, math.pi / 2, math.pi, 3 * math.pi / 2])
        chosen = None
        for batch in range(5):
            if time.monotonic() >= deadline:
                return None
            m = 128
            a = rng.choice(angles, m)
            a[-32:] = rng.uniform(0, 2 * math.pi, 32)
            c, s = np.cos(a), np.sin(a)
            v = raw @ np.stack([c, s, -s, c], axis=1).reshape(-1, 2, 2)
            v -= v.min(axis=1, keepdims=True)
            dx, dy = ([L - 0.02, W - 0.02] - v.max(axis=1)).T
            x = rng.random(m) * dx
            # End strip plus random probes into cavities throughout the marker.
            x[:96] = dx[:96] - rng.random(96) * np.maximum(0, dx[:96] - last + 35)
            x[::5] = dx[::5]
            y = rng.random(m) * dy
            y[::7] = 0
            y[1::7] = dy[1::7]
            v += np.stack([x + 0.01, y + 0.01], axis=1)[:, None, :]
            poly = sh.polygons(v)
            possible = (dx >= 0) & (dy >= 0) & (x >= 0)
            blocked = tree.query(poly, predicate="dwithin", distance=1.018)[0]
            possible[blocked] = False
            if extra and possible.any():
                possible[
                    sh.STRtree(extra).query(poly, predicate="dwithin", distance=1.018)[
                        0
                    ]
                ] = False
            if possible.any():
                j = min(
                    np.flatnonzero(possible),
                    key=lambda ix: v[ix, :, 0].max() + 0.01 * y[ix],
                )
                chosen = v[j]
                extra.append(poly[j])
                break
        if chosen is None:
            return None
        placed.append(dict(piece_id=p["id"], set_id=n + 1, vertices=chosen.tolist()))
    return dict(placements=placed)
