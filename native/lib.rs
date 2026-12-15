// Single-threaded experiment using the same GEOS shared library as Shapely.
use std::ffi::c_void;
type Ptr = *mut c_void;
extern "C" {
    fn GEOS_init_r() -> Ptr;
    fn GEOS_finish_r(h: Ptr);
    fn GEOSGeomFromWKB_buf_r(h: Ptr, p: *const u8, n: usize) -> Ptr;
    fn GEOSGeom_transformXY_r(
        h: Ptr,
        g: Ptr,
        cb: extern "C" fn(*mut f64, *mut f64, Ptr) -> i32,
        d: Ptr,
    ) -> Ptr;
    fn GEOSDistance_r(h: Ptr, a: Ptr, b: Ptr, d: *mut f64) -> i32;
    fn GEOSGeom_destroy_r(h: Ptr, g: Ptr);
}
extern "C" fn translate(x: *mut f64, _y: *mut f64, d: Ptr) -> i32 {
    unsafe {
        *x += *(d as *const f64);
    }
    1
}
struct Context(Ptr);
impl Drop for Context {
    fn drop(&mut self) {
        unsafe { GEOS_finish_r(self.0) }
    }
}
struct Shape(Ptr, Ptr);
impl Drop for Shape {
    fn drop(&mut self) {
        unsafe { GEOSGeom_destroy_r(self.0, self.1) }
    }
}
#[repr(C)]
pub struct Box2 {
    x: f64,
    y: f64,
    right: f64,
    top: f64,
    r: f64,
}
// offsets indexes tile boundaries in a flat list of bounding boxes and WKB slices.
#[no_mangle]
pub unsafe extern "C" fn batch(
    n: usize,
    wkb: *const *const u8,
    lengths: *const usize,
    bounds: *const Box2,
    nt: usize,
    offsets: *const usize,
    widths: *const f64,
    np: usize,
    pairs: *const usize,
    output: *mut f64,
) -> i32 {
    let ctx = Context(GEOS_init_r());
    let h = ctx.0;
    if h.is_null() {
        return 0;
    }
    let mut shapes = Vec::with_capacity(n);
    for i in 0..n {
        let g = GEOSGeomFromWKB_buf_r(h, *wkb.add(i), *lengths.add(i));
        if g.is_null() {
            return 0;
        }
        shapes.push(Shape(h, g));
    }
    let b = std::slice::from_raw_parts(bounds, n);
    let gap = 1.025;
    for p in 0..np {
        let (a, z) = (*pairs.add(2 * p), *pairs.add(2 * p + 1));
        if a >= nt || z >= nt {
            return 0;
        }
        let wa = *widths.add(a);
        let mut hi = wa + gap;
        let mut lo = hi - wa.min(*widths.add(z)) * 0.5;
        let mut candidates = Vec::new();
        for i in *offsets.add(a)..*offsets.add(a + 1) {
            for j in *offsets.add(z)..*offsets.add(z + 1) {
                if b[i].right + gap > b[j].x + lo
                    && b[i].top + gap > b[j].y
                    && b[i].y < b[j].top + gap
                {
                    candidates.push((i, j));
                }
            }
        }
        for _ in 0..14 {
            let mut dx = (lo + hi) * 0.5;
            let mut ok = true;
            for &(i, j) in &candidates {
                if b[i].right + gap <= b[j].x + dx {
                    continue;
                }
                let moved =
                    GEOSGeom_transformXY_r(h, shapes[j].1, translate, &mut dx as *mut f64 as Ptr);
                if moved.is_null() {
                    return 0;
                }
                let moved = Shape(h, moved);
                let mut dist = 0.;
                if GEOSDistance_r(h, shapes[i].1, moved.1, &mut dist) != 1 {
                    return 0;
                }
                if dist < gap + b[i].r + b[j].r {
                    ok = false;
                    break;
                }
            }
            if ok {
                hi = dx
            } else {
                lo = dx
            }
        }
        *output.add(p) = hi;
    }
    1
}

mod tail;

// Apply one rigid transform per contour, including translations of repeated blocks.
// Callers own the contiguous input and output buffers. Coordinates stay in f64.
#[no_mangle]
pub unsafe extern "C" fn transform(
    n: usize,
    points: usize,
    offsets: *const usize,
    xy: *const f64,
    poses: *const f64,
    out: *mut f64,
) -> i32 {
    for i in 0..n {
        let pose = poses.add(i * 4);
        let (c, s, dx, dy) = (*pose, *pose.add(1), *pose.add(2), *pose.add(3));
        let (a, b) = (*offsets.add(i), *offsets.add(i + 1));
        if b > points || a > b {
            return 0;
        }
        for j in a..b {
            let (x, y) = (*xy.add(2 * j), *xy.add(2 * j + 1));
            *out.add(2 * j) = c * x - s * y + dx;
            *out.add(2 * j + 1) = s * x + c * y + dy;
        }
    }
    1
}
