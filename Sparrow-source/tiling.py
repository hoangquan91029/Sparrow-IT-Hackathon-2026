"""Tiling complete blocks and fitting smaller blocks into the remaining strip."""

import math
from collections import Counter
import numpy as np
import shapely as sh
from geometry import require, validate


class Tile:
    def __init__(self, k, rows):
        self.k = k
        self.rows = rows
        self.g = np.array(
            [sh.Point(v[0]) if r else sh.Polygon(v) for i, s, r, v in rows]
        )
        self.r = np.array([r for i, s, r, v in rows])
        x, y, X, Y = sh.bounds(self.g).T
        self.x = x - self.r
        self.X = X + self.r
        self.y = y - self.r
        self.Y = Y + self.r
        self.width = float(self.X.max())

    def flip(self, W):
        return Tile(
            self.k, [(i, s, r, [self.width, W] - v) for i, s, r, v in self.rows]
        )


def read_tile(d, k, solution):
    rows = []
    counts = Counter()
    for z in solution["layout"]["placed_items"]:
        p = d["pieces"][z["item_id"]]
        t = z["transformation"]
        require(not t.get("reflected"), "reflection")
        a = math.radians(t["rotation"])
        c = math.cos(a)
        b = math.sin(a)
        v = (
            np.asarray(p.get("vertices", [[0, 0]])) @ np.array([[c, b], [-b, c]])
            + t["translation"]
        )
        i = p["id"]
        s = counts[i] // p["quantity"] + 1
        counts[i] += 1
        rows.append((i, s, p.get("radius", 0), v))
    tmp = Tile(k, rows)
    offset = np.array([tmp.x.min(), tmp.y.min()])
    res = Tile(k, [(i, s, r, v - offset) for i, s, r, v in rows])
    require(validate(d, emit([(res, 0)]))["n"] == k, "block count")
    return res


def emit(plan):
    out = []
    start = 0
    for tile, dx in plan:
        for i, s, r, v in tile.rows:
            points = (v + [dx, 0]).tolist()
            out.append(
                dict(
                    set_id=start + s,
                    piece_id=i,
                    **({"center": points[0]} if r else {"vertices": points}),
                )
            )
        start += tile.k
    return dict(placements=out)


def pitch(a, b, *, clearance_only=False):
    # Restrict penetration to half of each span. Non-neighbour blocks then
    # clear each other by construction. Binary search keeps only tested safe offsets.
    gap = 1.025
    hi = a.width + gap
    lo = hi - min(a.width, b.width) * 0.5
    i, j = np.where(
        (a.X[:, None] + gap > b.x + lo)
        & (a.Y[:, None] + gap > b.y)
        & (a.y[:, None] < b.Y + gap)
    )

    def clear(dx):
        use = a.X[i] + gap > b.x[j] + dx
        if not use.any():
            return True
        m, n = i[use], j[use]
        moved = sh.transform(b.g[n], lambda pts: pts + [dx, 0])
        return bool(np.all(sh.distance(a.g[m], moved) >= gap + a.r[m] + b.r[n]))

    if clearance_only:
        return clear
    for _ in range(14):
        mid = (lo + hi) * 0.5
        if clear(mid):
            hi = mid
        else:
            lo = mid
    return hi


def checked_alternating_pitch(a, f, candidate):
    # Concave contours can interlock at an isolated safe offset. Increasing
    # that offset for the opposite junction can make the first one collide.
    left = pitch(a, f, clearance_only=True)
    right = pitch(f, a, clearance_only=True)
    if left(candidate) and right(candidate):
        return candidate
    lo, hi = candidate, a.width + 1.025
    for _ in range(14):
        mid = (lo + hi) / 2
        if left(mid) and right(mid):
            hi = mid
        else:
            lo = mid
    return hi


def plans(tiles, d):
    cache = {}

    def step(a, b):
        if (a, b) not in cache:
            cache[a, b] = pitch(a, b)
        return cache[a, b]

    allpairs = [(a, a.flip(d["W"])) for a in tiles]
    L = d["L"]
    for a, f in allpairs:
        for alt in (False, True):
            p = max(step(a, f), step(f, a)) if alt else step(a, a)
            if alt:
                p = checked_alternating_pitch(a, f, p)
            copies = 1 + math.floor((L - a.width) / p)
            plan = [(f if alt and i % 2 else a, i * p) for i in range(copies)]
            n = copies * a.k
            while True:
                prev, x = plan[-1]
                opts = []
                for pair in allpairs:
                    for b in pair:
                        if x + prev.width + 0.5 * b.width > L:
                            continue
                        off = x + step(prev, b)
                        if off + b.width <= L:
                            opts.append((b, off))
                if not opts:
                    break
                b, y = max(opts, key=lambda t: (t[0].k, -t[1] - t[0].width))
                plan.append((b, y))
                n += b.k
            yield (
                n,
                plan,
                dict(
                    k=a.k, alternate=alt, pitch=p, copies=copies, tail=n - copies * a.k
                ),
            )
