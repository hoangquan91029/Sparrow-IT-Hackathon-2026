// Horizontal scanlines accelerate cavity search. The raster only proposes poses.
// Every accepted pose must also pass an exact GEOS distance test.
use super::*;
use std::f64::consts::{FRAC_PI_2, TAU};
use std::time::{Duration, Instant};
type Point = [f64; 2];
const GAP: f64 = 1.025;
struct Rand(u64);
impl Rand {
    fn next(&mut self) -> f64 {
        self.0 = self
            .0
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        (self.0 >> 11) as f64 / (1u64 << 53) as f64
    }
}
#[derive(Clone, Copy)]
struct Pose {
    c: f64,
    s: f64,
    x: f64,
    y: f64,
}
impl Pose {
    fn map(self, [x, y]: Point) -> Point {
        [
            self.c * x - self.s * y + self.x,
            self.s * x + self.c * y + self.y,
        ]
    }
}
extern "C" fn apply_pose(x: *mut f64, y: *mut f64, data: Ptr) -> i32 {
    unsafe {
        let p = *(data as *const Pose);
        [*x, *y] = p.map([*x, *y]);
    }
    1
}
fn bbox(v: &[Point], r: f64) -> [f64; 4] {
    let mut b = [
        f64::INFINITY,
        f64::INFINITY,
        f64::NEG_INFINITY,
        f64::NEG_INFINITY,
    ];
    for &[x, y] in v {
        b = [
            b[0].min(x - r),
            b[1].min(y - r),
            b[2].max(x + r),
            b[3].max(y + r),
        ];
    }
    b
}
struct Fixed {
    g: Shape,
    b: [f64; 4],
    r: f64,
}
struct Grid {
    w: usize,
    h: usize,
    cell: f64,
    end: Vec<u32>,
}
// Half-open horizontal spans. Keep separate spans for concavities.
fn scan(v: &[Point], r: f64, cell: f64, mut emit: impl FnMut(usize, usize, usize)) {
    let [_, y0, _, y1] = bbox(v, r);
    let mut hits = Vec::with_capacity(v.len());
    for j in (y0 / cell) as usize..(y1 / cell).ceil() as usize {
        let y = (j as f64 + 0.5) * cell;
        hits.clear();
        if r > 0. {
            let s = r * r - (y - v[0][1]).powi(2);
            if s <= 0. {
                continue;
            }
            hits.extend([v[0][0] - s.sqrt(), v[0][0] + s.sqrt()]);
        } else {
            let mut a = v[v.len() - 1];
            for &b in v {
                if (a[1] > y) != (b[1] > y) {
                    hits.push(a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]));
                }
                a = b;
            }
            hits.sort_unstable_by(f64::total_cmp);
        }
        for pair in hits.chunks_exact(2) {
            let lo = (pair[0] / cell - 0.5).ceil() as usize;
            let hi = (pair[1] / cell - 0.5).ceil() as usize;
            if hi > lo {
                emit(j, lo, hi)
            }
        }
    }
}
impl Grid {
    fn paint(&mut self, v: &[Point], r: f64) {
        scan(v, r, self.cell, |y, a, b| {
            if y >= self.h {
                return;
            }
            let end = b.min(self.w);
            for x in a..end {
                let i = y * self.w + x;
                self.end[i] = self.end[i].max(end as u32);
            }
        });
    }
    fn skip(&self, spans: &[(usize, usize, usize)], x: usize, y: usize) -> usize {
        for &(j, a, b) in spans {
            if y + j >= self.h {
                continue;
            }
            let row = (y + j) * self.w;
            // Any occupied cell in the span gives a lower bound on the next x.
            for i in (x + a..(x + b).min(self.w)).rev() {
                let right = self.end[row + i];
                if right != 0 {
                    return right as usize - a - x;
                }
            }
        }
        0
    }
}
unsafe fn clear(
    h: Ptr,
    src: Ptr,
    mut pose: Pose,
    b: [f64; 4],
    r: f64,
    board: &[Fixed],
) -> Option<Shape> {
    let moved = GEOSGeom_transformXY_r(h, src, apply_pose, &mut pose as *mut Pose as Ptr);
    if moved.is_null() {
        return None;
    }
    let moved = Shape(h, moved);
    for f in board.iter().rev() {
        let a = f.b;
        if a[2] + GAP <= b[0] || b[2] + GAP <= a[0] || a[3] + GAP <= b[1] || b[3] + GAP <= a[1] {
            continue;
        }
        let mut dist = 0.;
        if GEOSDistance_r(h, f.g.1, moved.1, &mut dist) != 1 || dist < GAP + r + f.r {
            return None;
        }
    }
    Some(moved)
}
// Contiguous shapes [fixed..., missing...] with original vertices and WKB.
// Output is valid only on return 1. Return 0 for incomplete, -1 for malformed input.
#[no_mangle]
pub unsafe extern "C" fn pack_tail(
    n: usize,
    fixed: usize,
    pts: usize,
    offsets: *const usize,
    xy: *const Point,
    radii: *const f64,
    wkb: *const *const u8,
    lengths: *const usize,
    angles: *const f64,
    length: f64,
    height: f64,
    seed: u64,
    budget: f64,
    output: *mut Point,
    stats: *mut u64,
) -> i32 {
    if fixed > n || !(budget > 0. && budget <= 120.) || !(length > 0. && height > 0.) {
        return -1;
    }
    let stop = Instant::now() + Duration::from_secs_f64(budget);
    let mut rng = Rand(seed);
    let ctx = Context(GEOS_init_r());
    let h = ctx.0;
    if h.is_null() {
        return -1;
    }
    let mut board = Vec::with_capacity(n);
    let cell = (length.max(height) / 1400.)
        .max((height.min(length) / 200.).min(5.))
        .max(0.5);
    let w = (length / cell).ceil() as usize + 1;
    let rows = (height / cell).ceil() as usize + 1;
    let mut grid = Grid {
        w,
        h: rows,
        cell,
        end: vec![0; w * rows],
    };
    for i in 0..n {
        if Instant::now() >= stop {
            return 0;
        }
        let (a, b) = (*offsets.add(i), *offsets.add(i + 1));
        if b > pts || a >= b {
            return -1;
        }
        let v = std::slice::from_raw_parts(xy.add(a), b - a);
        let r = *radii.add(i);
        let g = GEOSGeomFromWKB_buf_r(h, *wkb.add(i), *lengths.add(i));
        if g.is_null() {
            return -1;
        }
        let src = Shape(h, g);
        if i < fixed {
            board.push(Fixed {
                g: src,
                b: bbox(v, r),
                r,
            });
            grid.paint(v, r);
            continue;
        }
        let mut best = None;
        let mut best_score = f64::INFINITY;
        let base = (rng.next() * 4.) as usize;
        let mut probes = 0usize;
        // Search orthogonal, long-edge-aligned, then arbitrary rotations.
        for rot in 0..if r > 0. { 1 } else { 20 } {
            if Instant::now() >= stop {
                break;
            }
            let angle = match rot {
                0..4 => ((base + rot) % 4) as f64 * FRAC_PI_2,
                4..12 => *angles.add((i - fixed) * 8 + rot - 4),
                _ => rng.next() * TAU,
            };
            let (s, c) = angle.sin_cos();
            let mut pose = Pose { c, s, x: 0., y: 0. };
            let mut temp: Vec<_> = v.iter().map(|&q| pose.map(q)).collect();
            let [x0, y0, x1, y1] = bbox(&temp, r);
            let (dx, dy) = (x1 - x0, y1 - y0);
            let (mx, my) = (length - dx, height - dy);
            if mx < 0. || my < 0. || dx >= best_score {
                continue;
            }
            for q in &mut temp {
                q[0] -= x0;
                q[1] -= y0;
            }
            let mut spans = Vec::new();
            scan(&temp, r, cell, |y, a, b| spans.push((y, a, b)));
            spans.sort_unstable_by_key(|&(y, _, _)| y.abs_diff((dy / (2. * cell)) as usize));
            let ny = (my / cell).ceil() as usize;
            let nx = (mx / cell).ceil() as usize;
            let reverse = rng.next() < 0.5;
            let mut hits = 0;
            for jj in 0..=ny {
                if jj % 8 == 0 && Instant::now() >= stop {
                    break;
                }
                let j = if reverse { ny - jj } else { jj };
                let y = (j as f64 * cell).min(my);
                let mut x = 0usize;
                while x <= nx {
                    let xx = (x as f64 * cell).min(mx);
                    if xx + dx >= best_score {
                        break;
                    }
                    let skip = grid.skip(&spans, x, j);
                    if skip != 0 {
                        x += skip;
                        continue;
                    }
                    probes += 1;
                    if probes % 64 == 0 && Instant::now() >= stop {
                        break;
                    }
                    pose.x = xx - x0;
                    pose.y = y - y0;
                    let bounds = [xx, y, xx + dx, y + dy];
                    if let Some(g) = clear(h, src.1, pose, bounds, r, &board) {
                        let score = xx + dx + 0.003 * y.min(my - y);
                        if score < best_score {
                            best_score = score;
                            best = Some((pose, Fixed { g, b: bounds, r }));
                        }
                        hits += 1;
                        break;
                    }
                    x += 1;
                }
                if hits >= 4 {
                    break;
                }
            }
            if best.is_some() && rot >= 3 {
                break;
            }
        }
        *stats.add(1) += probes as u64;
        let Some((p, placed)) = best else { return 0 };
        let points = std::slice::from_raw_parts_mut(output.add(a), b - a);
        for (q, &src) in points.iter_mut().zip(v) {
            *q = p.map(src)
        }
        grid.paint(points, r);
        board.push(placed);
        *stats += 1;
    }
    1
}
