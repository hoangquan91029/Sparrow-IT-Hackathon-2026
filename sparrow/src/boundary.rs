// Optional hints are immutable and scoped to a single block process.
use jagua_rs::{
    entities::{Item, Layout},
    geometry::{DTransformation, geo_traits::TransformableFrom, primitives::SPolygon},
};
use serde::Deserialize;
use std::sync::OnceLock;
#[derive(Deserialize)]
pub struct Hint {
    pub priority: f32,
    angles: Vec<f32>,
}
#[derive(Deserialize)]
struct Hints {
    items: Vec<Hint>,
    contact: f32,
    growth: f32,
    sliver: f32,
}
static HINTS: OnceLock<Hints> = OnceLock::new();
pub fn load(data: &[u8]) -> anyhow::Result<()> {
    HINTS
        .set(serde_json::from_slice(data)?)
        .map_err(|_| anyhow::anyhow!("one instance per process"))
}
pub fn hint(item: &Item) -> Option<&'static Hint> {
    HINTS.get()?.items.get(item.external_id() as usize)
}
pub fn samples(l: &Layout, item: &Item) -> Vec<DTransformation> {
    let Some(h) = hint(item) else { return vec![] };
    let c = l.container().outer_cd().bbox();
    let mut out = vec![];
    let mut s = item.shape_cd().as_ref().clone();
    for &r in &h.angles {
        let pose = DTransformation::new(r, (0., 0.));
        let b = s.transform_from(item.shape_cd(), &pose.compose()).bbox();
        let (x0, x1) = (c.x_min - b.x_min + 0.015, c.x_max - b.x_max - 0.015);
        let (y0, y1) = (c.y_min - b.y_min + 0.015, c.y_max - b.y_max - 0.015);
        if x0 > x1 || y0 > y1 {
            continue;
        }
        for i in 0..=12 {
            let f = i as f32 / 12.;
            let (x, y) = (x0 + f * (x1 - x0), y0 + f * (y1 - y0));
            for p in [(x, y0), (x, y1), (x0, y), (x1, y)] {
                out.push(DTransformation::new(r, p));
            }
        }
    }
    out
}
pub fn frontier(l: &Layout) -> f32 {
    if HINTS.get().is_none() {
        return 0.;
    }
    l.placed_items()
        .values()
        .map(|p| p.shape().bbox().x_max)
        .fold(0., f32::max)
}
// Convert dimensionless costs to the same scale as the stock LBF loss.
pub fn adjustment(l: &Layout, s: &SPolygon, right: f32) -> f32 {
    let Some(w) = HINTS.get() else { return 0. };
    let c = l.container().outer_cd().bbox();
    let b = s.bbox();
    let d = s.diameter().max(0.001);
    let gaps = [
        b.x_min - c.x_min,
        c.x_max - b.x_max,
        b.y_min - c.y_min,
        c.y_max - b.y_max,
    ];
    let mut contact = 0.;
    if gaps.iter().any(|g| *g < 1.5) {
        for i in 0..s.n_vertices() {
            let p = s.vertex(i);
            let q = s.vertex((i + 1) % s.n_vertices());
            let dx = (p.0 - q.0).abs();
            let dy = (p.1 - q.1).abs();
            let gx = (p.0.min(q.0) - c.x_min).min(c.x_max - p.0.max(q.0)) + dx;
            let gy = (p.1.min(q.1) - c.y_min).min(c.y_max - p.1.max(q.1)) + dy;
            contact += dy * (1. - gx / 1.5).max(0.) + dx * (1. - gy / 1.5).max(0.);
        }
    }
    let thin = gaps
        .iter()
        .map(|g| {
            let u = (g / (0.09 * d)).clamp(0., 1.);
            4. * u * (1. - u)
        })
        .sum::<f32>();
    10. * d
        * (w.growth * ((b.x_max - right) / d).max(0.) + w.sliver * thin
            - w.contact * (contact / d).min(2.))
}
