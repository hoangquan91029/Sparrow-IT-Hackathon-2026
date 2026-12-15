from collections import Counter, defaultdict
from math import pi, cos, sin, atan2, hypot
import numpy as np
import shapely as sh

SEP = 1.08


def proxy(p):
    if "vertices" in p:
        return p["vertices"]
    r = p["radius"] / cos(pi / 48)
    return [(r * cos(i * pi / 24), r * sin(i * pi / 24)) for i in range(48)]


def instance(d, k):
    return dict(
        name=f"block{k}",
        strip_height=d["W"] + 2 * SEP - 0.12,
        min_item_separation=SEP,
        items=[
            dict(
                id=i,
                demand=k * p["quantity"],
                orientation={"rotation": {"mode": "continuous"}},
                shape=dict(type="simple_polygon", data=proxy(p)),
            )
            for i, p in enumerate(d["pieces"])
        ],
    )


def feature(p):
    v = np.array(proxy(p), float)
    poly = sh.Polygon(v)
    hull = poly.convex_hull
    box = np.array(poly.minimum_rotated_rectangle.exterior.coords)
    dims = np.linalg.norm(np.diff(box, axis=0), axis=1)
    ar = float(dims.max() / dims.min())
    conv = poly.area / hull.area
    n = len(v)
    runs = []
    for i in range(n):
        x, y = v[i]
        dx, dy = v[(i + 1) % n] - v[i]
        # Reject concave edges, merge straight chains, recheck final support.
        dist = ((v[:, 1] - y) * dx - (v[:, 0] - x) * dy) / hypot(dx, dy)
        if dist.min() < -0.15:
            continue
        for j in range(2, n):
            if abs(dist[(i + j) % n]) > 0.15:
                break
            dx, dy = v[(i + j) % n] - v[i]
        length = hypot(dx, dy)
        if (
            length
            and (((v[:, 1] - y) * dx - (v[:, 0] - x) * dy) / length).min() >= -0.15
        ):
            runs.append((length, atan2(dy, dx)))
    runs.sort(reverse=True)
    straight = 2 * runs[0][0] / poly.length if runs and "radius" not in p else 0
    angles = []
    if straight:
        for length, a in runs[:3]:
            if length < 0.04 * poly.length:
                break
            for j in range(4):
                r = (j * pi / 2 - a) % (2 * pi)
                if all(abs((r - q + pi) % (2 * pi) - pi) > 0.007 for q in angles):
                    angles.append(r)
    return dict(
        area=poly.area,
        perimeter=poly.length,
        bbox=poly.bounds,
        obb=box.tolist(),
        hull=list(hull.exterior.coords),
        convexity=conv,
        aspect=ar,
        longest=float(np.linalg.norm(v - np.roll(v, 1, axis=0), axis=1).max()),
        support=runs[:3],
        straightness=straight,
        angles=angles,
        priority=1 + 0.5 * (1 - conv) + 0.12 * min(ar - 1, 4) + 0.35 * straight,
    )


def hints(d, contact=0.23, growth=0.25, sliver=0.06):
    return dict(
        items=[feature(p) for p in d["pieces"]],
        contact=contact,
        growth=growth,
        sliver=sliver,
    )


def area(p):
    return pi * p["radius"] ** 2 if "radius" in p else sh.Polygon(p["vertices"]).area


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def validate(d, out):
    """Rigid fit from ordered complex coordinates. GEOS distances on refitted rings."""
    require(
        isinstance(out, dict) and isinstance(out.get("placements"), list),
        "placements must be a list",
    )
    pieces = {p["id"]: p for p in d["pieces"]}
    demand = Counter({k: p["quantity"] for k, p in pieces.items()})
    groups = defaultdict(Counter)
    geom = []
    radii = []
    tol = 1e-6
    for z in out["placements"]:
        s = z["set_id"]
        i = z["piece_id"]
        require(type(s) is int and i in pieces, "id")
        groups[s][i] += 1
        p = pieces[i]
        r = p.get("radius", 0)
        if r:
            require("vertices" not in z and "center" in z, "circle needs center")
            q = np.asarray(z["center"], float)
            require(q.shape == (2,) and np.isfinite(q).all(), "center")
            geom.append(sh.Point(q))
        else:
            require("center" not in z and "vertices" in z, "polygon needs vertices")
            v = np.array(p["vertices"], float)
            u = np.array(z["vertices"], float)
            require(v.shape == u.shape and np.isfinite(u).all(), "vertices")
            a = v[:, 0] + 1j * v[:, 1]
            b = u[:, 0] + 1j * u[:, 1]
            a -= a.mean()
            t = b.mean()
            unit = np.vdot(a, b - t)
            require(abs(unit) > 0, "degenerate")
            fit = t + a * (unit / abs(unit))
            require(np.max(np.abs(b - fit)) <= tol, "non-rigid or reordered")
            geom.append(sh.Polygon(np.column_stack((fit.real, fit.imag))))
        radii.append(r)
    require(all(v == demand for v in groups.values()), "partial set")
    minimum = None
    if geom:
        g = np.asarray(geom)
        r = np.array(radii)
        x, y, X, Y = sh.bounds(g).T
        require(
            np.all(
                (x - r >= -tol)
                & (y - r >= -tol)
                & (X + r <= d["L"] + tol)
                & (Y + r <= d["W"] + tol)
            ),
            "boundary",
        )
        if len(g) > 1:
            margin = 1.25
            tree = sh.STRtree(g)
            while True:
                pad = r + r.max() + margin
                i, j = tree.query(sh.box(x - pad, y - pad, X + pad, Y + pad))
                keep = i < j
                i = i[keep]
                j = j[keep]
                if len(i):
                    minimum = float((sh.distance(g[i], g[j]) - r[i] - r[j]).min())
                    if minimum <= margin:
                        break
                margin *= 2
            require(minimum >= 1 - tol, f"gap {minimum}")
    n = len(groups)
    used = n * sum(area(p) * p["quantity"] for p in pieces.values())
    return dict(
        n=n,
        WA=d["L"] * d["W"] - used,
        utilization=used / (d["L"] * d["W"]),
        gap=minimum,
    )


if __name__ == "__main__":
    import sys, json

    print(validate(*(json.load(open(f)) for f in sys.argv[1:])))
