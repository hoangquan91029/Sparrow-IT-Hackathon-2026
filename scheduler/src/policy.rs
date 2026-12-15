// Each attempt is a complete worker run. Core jobs defer small pieces until the
// geometry service can put them back. No estimates count as actual solutions.
use std::collections::VecDeque;

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Attempt {
    pub k: usize,
    pub trial: usize,
    pub core: bool,
}
impl Attempt {
    pub fn init(self) -> &'static str {
        match (self.core, self.trial) {
            (true, _) => "core",
            (_, 0) => "boundary",
            (_, 1) => "original",
            _ => "warm",
        }
    }
    pub fn seed(self, base: u64) -> u64 {
        base.wrapping_add((self.k + self.trial * 10007) as u64)
    }
}

pub fn portfolio(count: usize, vertices: usize, upper: usize, core: bool) -> VecDeque<Attempt> {
    // Protect a second initial placement for each small block on expensive
    // sheets. Larger batches and hole filling pay off earlier for light ones.
    let order: &[(usize, usize, bool)] = if count > 85 {
        &[
            (1, 0, false),
            (1, 1, false),
            (2, 0, false),
            (2, 1, false),
            (1, 0, true),
        ]
    } else if count > 32 || vertices > 1450 {
        &[
            (1, 0, false),
            (2, 0, false),
            (1, 1, false),
            (3, 0, false),
            (2, 1, false),
            (2, 0, true),
        ]
    } else if count <= 24 && vertices < 900 {
        &[
            (1, 0, false),
            (2, 0, false),
            (3, 0, false),
            (2, 0, true),
            (3, 0, true),
            (5, 0, false),
            (1, 1, false),
            (4, 0, false),
            (2, 1, false),
        ]
    } else {
        &[
            (1, 0, false),
            (2, 0, false),
            (3, 0, false),
            (2, 1, false),
            (1, 1, false),
            (3, 1, false),
            (2, 0, true),
        ]
    };
    order
        .iter()
        .filter(|&&(k, _, c)| k <= upper && (!c || core))
        .map(|&(k, trial, core)| Attempt { k, trial, core })
        .collect()
}

#[derive(Default, Debug)]
pub struct Progress {
    pub pitch: f64,
    pub width: f64,
    pub speed: f64,
    pub cost: f64,
    pub changed: f64,
    pub compress: Option<f64>,
}

impl Progress {
    pub fn improve(&mut self, t: f64, pitch: f64, width: f64) {
        if self.pitch == 0. || pitch < self.pitch - 0.01 || width < self.width - 0.01 {
            if self.pitch > 0. {
                self.speed = 0.55 * self.speed
                    + 0.45 * (self.pitch - pitch).max(0.) / (t - self.changed).max(0.15);
            }
            self.changed = t;
        }
        if self.pitch == 0. || pitch < self.pitch {
            self.pitch = pitch;
        }
        if self.width == 0. || width < self.width {
            self.width = width;
        }
    }
    pub fn priority(&self, k: usize, t: f64, length: f64, best: usize) -> f64 {
        if self.pitch <= 0. {
            return 0.15;
        }
        let target = length * k as f64 / (best + 1) as f64;
        let deficit = (self.pitch - target).max(0.);
        let rate = self.speed * (-(t - self.changed).max(0.) / 5.).exp();
        let potential = target * 0.014 + rate * 5.;
        let fit = potential / (potential + deficit);
        let divisible = if (best + 1).is_multiple_of(k) {
            1.18
        } else {
            1.
        };
        fit * divisible / (1. + self.cost * 28.)
    }
}

#[derive(Debug, PartialEq)]
pub enum Action {
    Hold,
    Compress,
    Stop,
}

pub struct Budget {
    pub soft: f64,
    pub hard: f64,
    pub reserve: f64,
    pub complexity: f64,
}
impl Budget {
    pub fn left(&self, t: f64) -> f64 {
        (self.hard - self.reserve - t).max(0.)
    }
    pub fn can_launch(&self, t: f64) -> bool {
        t < self.soft && self.left(t) > 0.22
    }
    pub fn allowance(&self, t: f64, cost: f64, k: usize, priority: f64) -> u64 {
        let window = (3.8 + self.complexity * k as f64 + 4. * priority).min(13.);
        (window.min(self.left(t)) / cost.max(1e-6)) as u64
    }
    pub fn action(
        &self,
        t: f64,
        age: f64,
        k: usize,
        p: &Progress,
        score: f64,
        queued: bool,
    ) -> Action {
        let stale = t - p.changed;
        let patience =
            (3.8 + 1.8 * self.complexity * k as f64 + (140. * p.cost).min(4.) + p.speed.min(2.))
                .min(17.);
        // Near the next integer keep squeezing even after the soft deadline.
        // Avoid locking a lane for small gains in a poorly ranked block.
        let close = score >= 0.40;
        if t >= self.soft && (p.pitch == 0. || stale > patience * if close { 1.25 } else { 0.62 }) {
            return Action::Stop;
        }
        if let Some(switched) = p.compress {
            let quiet = t - p.changed.max(switched);
            if quiet > patience * if close { 1.18 } else { 0.78 }
                || (queued && !close && age > self.soft * 0.58 && quiet > 3.5)
            {
                return Action::Stop;
            }
        } else if stale >= patience
            || self.soft - t < patience
            || self.left(t) < patience
            || (queued && age > self.soft * 0.43 && !close && stale > 2.)
        {
            return Action::Compress;
        }
        Action::Hold
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn budget() -> Budget {
        Budget {
            soft: 90.,
            hard: 120.,
            reserve: 1.6,
            complexity: 1.,
        }
    }
    #[test]
    fn respects_area_and_core() {
        for n in [12, 25, 40, 100] {
            for u in 0..6 {
                let queue = portfolio(n, 600, u, false);
                assert!(queue.iter().all(|p| p.k <= u && !p.core));
                if u >= 2 {
                    assert!(queue.iter().any(|p| p.k == 2 && p.trial == 1));
                }
            }
        }
    }
    #[test]
    fn protects_restarts() {
        let q = portfolio(21, 980, 28, true);
        assert_eq!(q[3].init(), "original");
        assert_eq!(q[3].k, 2);
        assert_eq!(q[3].seed(2026), 12035);
        assert!(q[6].core);
    }
    #[test]
    fn budgets() {
        let b = budget();
        assert!(b.can_launch(89.));
        assert!(!b.can_launch(90.));
        assert_eq!(b.allowance(119., 0.001, 2, 1.), 0);
        assert!(b.allowance(118., 0.01, 1, 1.) <= 41);
        assert!(b.allowance(50., 0.002, 2, 0.8) > b.allowance(50., 0.01, 2, 0.8));
    }
    #[test]
    fn smooth_stalls() {
        let mut p = Progress {
            cost: 0.005,
            ..Progress::default()
        };
        p.improve(84., 522., 520.);
        let close = p.priority(2, 90., 6000., 22);
        assert!(close > 0.4);
        assert_eq!(
            budget().action(91., 44., 2, &p, close, false),
            Action::Compress
        );
        assert_eq!(budget().action(91., 44., 2, &p, 0.1, false), Action::Stop);
        p.compress = Some(91.);
        assert_eq!(budget().action(93., 46., 2, &p, close, false), Action::Hold);
        assert_eq!(
            budget().action(109., 62., 2, &p, close, false),
            Action::Stop
        );
    }
}
