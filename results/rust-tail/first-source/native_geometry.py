"""Batch boundary for Rust pitch, transforms and exact-checked tail completion."""

import ctypes as ct
from pathlib import Path
from collections import Counter
from functools import lru_cache
from time import monotonic
import math
import numpy as np
import shapely as sh
from tiling import Tile, read_tile
from adaptive_plans import Archive, span
from geometry import area

P, N, D = ct.c_void_p, ct.c_size_t, ct.c_double


@lru_cache(maxsize=1)
def library():
    lib = ct.CDLL(
        str(Path(__file__).resolve().parent / "sparrow/target/release/libnesting.so")
    )
    lib.batch.argtypes = [N, P, P, P, N, P, P, N, P, P]
    lib.pack_tail.argtypes = [N, N, N, P, P, P, P, P, P, D, D, ct.c_uint64, D, P, P]
    lib.transform.argtypes = [N, N, P, P, P, P]
    for func in (lib.batch, lib.pack_tail, lib.transform):
        func.restype = ct.c_int
    return lib


def encoded(g):
    blobs = sh.to_wkb(g).tolist()
    return (ct.c_char_p * len(blobs))(*blobs), np.array(
        [len(b) for b in blobs], dtype=np.uintp
    )


def packed_rows(rows):
    values = [r[3] for r in rows]
    offsets = np.array([0] + [len(v) for v in values], dtype=np.uintp).cumsum()
    xy = np.ascontiguousarray(np.concatenate(values), dtype=np.float64)
    if xy.shape != (int(offsets[-1]), 2) or not np.isfinite(xy).all():
        raise ValueError("non-finite or malformed vertices")
    return offsets, xy


def transform(rows, poses):
    off, v = packed_rows(rows)
    p = np.ascontiguousarray(poses, dtype=np.float64)
    if p.shape != (len(rows), 4):
        raise ValueError("invalid pose count")
    out = np.empty_like(v)
    if (
        library().transform(
            len(rows),
            len(v),
            off.ctypes.data,
            v.ctypes.data,
            p.ctypes.data,
            out.ctypes.data,
        )
        != 1
    ):
        raise ValueError("transform failed")
    return [(a, b, r, out[off[i] : off[i + 1]]) for i, (a, b, r, _) in enumerate(rows)]


def flatten(plan):
    rows = []
    poses = []
    base = 0
    for t, x in plan:
        rows.extend((a, b + base, r, v) for a, b, r, v in t.rows)
        poses.extend([(1, 0, x, 0)] * len(t.rows))
        base += t.k
    return transform(rows, poses) if rows else []


def document(rows):
    return {
        "placements": [
            dict(
                piece_id=i,
                set_id=s,
                **({"center": v[0].tolist()} if r else {"vertices": v.tolist()}),
            )
            for i, s, r, v in rows
        ]
    }


class NativeArchive(Archive):
    def __init__(self, d, upper):
        super().__init__(d, upper)
        library()
        self.counters = Counter()
        self.step = lru_cache(maxsize=450)(self._pitch)

    def _pitch(self, a, b):
        # Each tile's immutable WKB and bounds are shared by all its neighbours.
        for t in (a, b):
            if not hasattr(t, "_packed"):
                t._packed = (
                    sh.to_wkb(t.g).tolist(),
                    np.column_stack([t.x, t.y, t.X, t.Y, t.r]),
                )
        blobs = a._packed[0] + b._packed[0]
        wkb = (ct.c_char_p * len(blobs))(*blobs)
        lengths = np.array([len(x) for x in blobs], dtype=np.uintp)
        boxes = np.ascontiguousarray(
            np.concatenate([a._packed[1], b._packed[1]]), dtype=np.float64
        )
        off = (N * 3)(0, len(a.g), len(blobs))
        widths = (D * 2)(a.width, b.width)
        ids = (N * 2)(0, 1)
        out = D()
        if (
            library().batch(
                len(blobs),
                wkb,
                lengths.ctypes.data,
                boxes.ctypes.data,
                2,
                off,
                widths,
                1,
                ids,
                ct.byref(out),
            )
            != 1
        ):
            raise ValueError("GEOS pitch failed")
        self.counters["pitch_calls"] += 1
        return out.value

    def reverse(self, tile):
        return Tile(
            tile.k,
            transform(tile.rows, [(-1, 0, tile.width, self.d["W"])] * len(tile.rows)),
        )

    def fill(self, rows, missing, features, seed, deadline, width):
        if not missing:
            return rows
        if monotonic() >= deadline:
            return None
        # Reinsert the hardest pieces first. Alternate seeds vary near-equal ranks.
        rng = np.random.default_rng(seed)
        missing = sorted(
            missing,
            key=lambda v: -area(self.d["pieces"][v[0]]) * rng.uniform(0.93, 1.07),
        )
        allrows = rows.copy()
        angles = []
        for idx, s in missing:
            p = self.d["pieces"][idx]
            allrows.append(
                (
                    p["id"],
                    s,
                    p.get("radius", 0),
                    np.array(p.get("vertices", [[0.0, 0.0]]), float),
                )
            )
            angles.append(
                (
                    features["items"][idx]["angles"]
                    + [j * math.pi / 4 for j in range(8)]
                )[:8]
            )
        off, xy = packed_rows(allrows)
        radii = np.array([r for _, _, r, _ in allrows], float)
        geom = [sh.Point(v[0]) if r else sh.Polygon(v) for _, _, r, v in allrows]
        blobs, lens = encoded(geom)
        ang = np.ascontiguousarray(angles, dtype=np.float64)
        out = np.empty_like(xy)
        stats = (ct.c_uint64 * 2)()
        remaining = deadline - monotonic()
        if remaining <= 0:
            return None
        rc = library().pack_tail(
            len(allrows),
            len(rows),
            len(xy),
            off.ctypes.data,
            xy.ctypes.data,
            radii.ctypes.data,
            blobs,
            lens.ctypes.data,
            ang.ctypes.data,
            width,
            self.d["W"],
            seed,
            min(remaining, 120.0),
            out.ctypes.data,
            stats,
        )
        self.counters["packing_calls"] += 1
        self.counters["probes"] += stats[1]
        self.counters["pieces_placed_in_trials"] += stats[0]
        if rc < 0:
            raise ValueError("invalid tail input")
        if not rc:
            return None
        self.counters["completed_trials"] += 1
        return rows + [
            (a, s, r, out[off[i] : off[i + 1]])
            for i, (a, s, r, _) in enumerate(allrows)
            if i >= len(rows)
        ]

    def complete_core(self, core, k, omitted, features, seed, deadline):
        missing = [
            (i, s)
            for i in omitted
            for s in range(1, k + 1)
            for _ in range(self.d["pieces"][i]["quantity"])
        ]
        rows = self.fill(core.rows, missing, features, seed, deadline, core.width)
        if rows is not None:
            self.counters["completed_cores"] += 1
            return Tile(k, rows)
        return None

    def repair(self, plan, best, features, seed, deadline):
        # Try fitting another complete block. Cut it at the sheet boundary,
        # then search for the displaced pieces without losing their set IDs.
        n = sum(t.k for t, _ in plan)
        target = best + 1
        rows = flatten(plan)
        index = {p["id"]: i for i, p in enumerate(self.d["pieces"])}
        missing = []
        entries = self.entries.get(target - n, [])
        if entries and seed % 3:
            e = entries[seed % len(entries)]
            tile = e.reverse if seed % 2 else e.tile
            last, x = plan[-1]
            start = x + self.step(last, tile)
            for i, s, r, v in transform(tile.rows, [(1, 0, start, 0)] * len(tile.rows)):
                if v[:, 0].max() + r <= self.d["L"]:
                    rows.append((i, n + s, r, v))
                else:
                    missing.append((index[i], n + s))
            self.counters["repair_attempts"] += 1
        else:
            missing = [
                (i, s)
                for s in range(n + 1, target + 1)
                for i, p in enumerate(self.d["pieces"])
                for _ in range(p["quantity"])
            ]
        packed = self.fill(rows, missing, features, seed, deadline, self.d["L"])
        if packed is None:
            return None
        return Tile(target, packed)
