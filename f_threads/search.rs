// One seeded Sparrow optimization per K, under the common search window.
use jagua_rs::{
    Instant,
    io::import::Importer,
    probs::spp::{entities::SPSolution, io::{export, import_instance}},
};
use rand::{SeedableRng, rngs::Xoshiro256PlusPlus};
use serde_json::json;
use sparrow::{
    config::DEFAULT_SPARROW_CONFIG,
    optimizer::optimize,
    util::{
        listener::{ReportType, SeparationProgress, SeparationResult, SolutionListener},
        terminator::Terminator,
    },
};
use std::{fs, path::Path, time::Duration};

struct Gate {
    explore_until: Instant,
    deadline: Instant,
    phase_deadline: Option<Instant>,
}
impl Terminator for Gate {
    fn new_timeout(&mut self, _: Duration) {
        // optimize calls this once on entry to each phase.
        self.phase_deadline = Some(if self.phase_deadline.is_none() {
            self.explore_until
        } else {
            self.deadline
        });
    }
    fn timeout_at(&self) -> Option<Instant> {
        self.phase_deadline
    }
    fn interrupt_iteration(&self) -> bool {
        self.kill()
    }
    fn kill(&self) -> bool {
        Instant::now() >= self.phase_deadline.unwrap_or(self.deadline)
    }
}

struct Observe<'a> {
    dir: &'a Path,
    start: Instant,
    best: f32,
    iterations: u64,
    moves: usize,
    evals: usize,
    seq: u64,
    error: Option<anyhow::Error>,
}
impl SolutionListener for Observe<'_> {
    fn report_separation_progress(&mut self, p: SeparationProgress) {
        if p.iteration > 0 {
            self.iterations += 1;
        }
    }
    fn report_separation_result(&mut self, r: SeparationResult) {
        self.moves += r.total_moves;
        self.evals += r.total_evals;
    }
    fn report(&mut self, event: ReportType, solution: &SPSolution) {
        if self.error.is_some() || solution.strip_width() >= self.best ||
            !matches!(event, ReportType::ExplFeas | ReportType::CmprFeas | ReportType::Final)
        {
            return;
        }
        self.best = solution.strip_width();
        self.seq += 1;
        let payload = json!({"seq":self.seq,"solution":export(solution,self.start)});
        if let Err(error) = super::publish(&self.dir.join("feasible.json"), &payload) {
            self.error = Some(error);
        }
    }
}

pub fn solve(dir: &Path, seed: u64, start: Instant, limit: Duration) -> anyhow::Result<()> {
    let mut cfg = DEFAULT_SPARROW_CONFIG;
    cfg.expl_cfg.separator_config.n_workers = 1;
    cfg.cmpr_cfg.separator_config.n_workers = 1;
    let explore_budget = limit.mul_f64(2.0 / 3.0);
    cfg.expl_cfg.time_limit = explore_budget;
    cfg.cmpr_cfg.time_limit = limit - explore_budget;
    let importer = Importer::new(
        cfg.cde_config,
        cfg.poly_simpl_tolerance,
        cfg.narrow_concavity_cutoff_ratio,
    );
    let instance = import_instance(
        &importer,
        &serde_json::from_slice(&fs::read(dir.join("input.json"))?)?,
    )?;
    sparrow::boundary::load(&fs::read(dir.join("hints.json"))?)?;
    let mut observer = Observe {
        dir, start, best: f32::INFINITY, iterations: 0, moves: 0, evals: 0, seq: 0, error: None,
    };
    let mut gate = Gate {
        explore_until: start + explore_budget,
        deadline: start + limit,
        phase_deadline: None,
    };
    optimize(
        instance,
        Xoshiro256PlusPlus::seed_from_u64(seed),
        &mut observer,
        &mut gate,
        &cfg.expl_cfg,
        &cfg.cmpr_cfg,
        None,
    )?;
    if let Some(error) = observer.error {
        return Err(error);
    }
    super::publish(&dir.join("status.json"), &json!({
        "age":start.elapsed().as_secs_f64(), "iters":observer.iterations,
        "moves":observer.moves, "evals":observer.evals, "seq":observer.seq, "width":observer.best,
    }))
}
