// Single worker. Controller supplies a rolling, cumulative allowance of actual
// GLS iterations and can request compression or stop during a separation.
use jagua_rs::{
    Instant,
    io::import::Importer,
    probs::spp::{
        entities::SPSolution,
        io::{export, import_instance, import_solution},
    },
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
use std::{cell::Cell, fs, time::Duration};

fn publish(path: &str, o: impl serde::Serialize) {
    let tmp = format!("{path}.part");
    fs::write(&tmp, serde_json::to_vec(&o).unwrap()).unwrap();
    fs::rename(&tmp, path).unwrap();
}
struct Work {
    start: Instant,
    iterations: Cell<u64>,
    moves: Cell<usize>,
    evals: Cell<usize>,
    phase: Cell<u8>,
    command: Cell<u8>,
    allowance: Cell<u64>,
    poll: Cell<Instant>,
    stamp: Cell<Instant>,
    pushes: Cell<u64>,
    last: Cell<Option<Instant>>,
    best: Cell<f32>,
}
impl Work {
    fn status(&self) {
        self.stamp.set(Instant::now());
        publish(
            "status.json",
            json!({"age":self.start.elapsed().as_secs_f64(),
            "iters":self.iterations.get(),"moves":self.moves.get(),"evals":self.evals.get(),
            "phase":self.phase.get(),"seq":self.pushes.get(),"width":self.best.get()}),
        );
    }
}
struct Gate<'a> {
    w: &'a Work,
    hard: Instant,
}
impl Terminator for Gate<'_> {
    fn new_timeout(&mut self, _: Duration) {
        self.w.phase.set(self.w.phase.get() + 1);
        self.w.status();
    }
    fn timeout_at(&self) -> Option<Instant> {
        Some(self.hard)
    }
    fn interrupt_iteration(&self) -> bool {
        self.kill()
    }
    fn kill(&self) -> bool {
        let w = self.w;
        let now = Instant::now();
        if now >= self.hard {
            return true;
        }
        if now.duration_since(w.poll.get()).as_millis() >= 45 {
            w.poll.set(now);
            if let Ok(text) = fs::read_to_string("control.json") {
                if let Ok([cmd, limit]) = serde_json::from_str::<[u64; 2]>(&text) {
                    w.allowance.set(limit);
                    w.command.set(cmd as u8);
                }
            }
            if w.stamp.get().elapsed().as_millis() >= 450 {
                w.status()
            }
        }
        w.command.get() >= w.phase.get() || w.iterations.get() >= w.allowance.get()
    }
}
struct Observe<'a>(&'a Work);
impl SolutionListener for Observe<'_> {
    fn report_separation_progress(&mut self, p: SeparationProgress) {
        if p.iteration > 0 {
            self.0.iterations.set(self.0.iterations.get() + 1);
        }
    }
    fn report_separation_result(&mut self, r: SeparationResult) {
        self.0.moves.set(self.0.moves.get() + r.total_moves);
        self.0.evals.set(self.0.evals.get() + r.total_evals);
    }
    fn report(&mut self, event: ReportType, s: &SPSolution) {
        if !matches!(
            event,
            ReportType::ExplFeas | ReportType::CmprFeas | ReportType::Final
        ) {
            return;
        }
        let w = self.0;
        w.best.set(w.best.get().min(s.strip_width()));
        if event != ReportType::Final && w.last.get().is_some_and(|t| t.elapsed().as_millis() < 700)
        {
            return;
        }
        let seq = w.pushes.get() + 1;
        publish(
            "feasible.json",
            json!({"seq":seq,"solution":export(s,w.start)}),
        );
        w.last.set(Some(Instant::now()));
        w.pushes.set(seq);
        w.status();
    }
}
fn main() -> anyhow::Result<()> {
    let now = Instant::now();
    let args: Vec<_> = std::env::args().collect();
    let limit = Duration::from_secs_f64(args[1].parse()?);
    let w = Work {
        start: now,
        iterations: Cell::new(0),
        moves: Cell::new(0),
        evals: Cell::new(0),
        phase: Cell::new(0),
        command: Cell::new(0),
        allowance: Cell::new(u64::MAX),
        poll: Cell::new(now),
        stamp: Cell::new(now),
        pushes: Cell::new(0),
        last: Cell::new(None),
        best: Cell::new(f32::INFINITY),
    };
    let mut cfg = DEFAULT_SPARROW_CONFIG;
    cfg.expl_cfg.separator_config.n_workers = 1;
    cfg.cmpr_cfg.separator_config.n_workers = 1;
    cfg.expl_cfg.time_limit = limit;
    cfg.cmpr_cfg.time_limit = limit;
    let importer = Importer::new(
        cfg.cde_config,
        cfg.poly_simpl_tolerance,
        cfg.narrow_concavity_cutoff_ratio,
    );
    let inst = import_instance(
        &importer,
        &serde_json::from_slice(&fs::read("input.json")?)?,
    )?;
    if let Ok(data) = fs::read("hints.json") {
        sparrow::boundary::load(&data)?
    }
    let warm = if let Ok(data) = fs::read("warm.json") {
        let saved = import_solution(&inst, &serde_json::from_slice(&data)?)?;
        let mut prob = jagua_rs::probs::spp::entities::SPProblem::new(inst.clone())?;
        prob.restore(&saved);
        if prob.item_demand_qtys().iter().all(|&n| n == 0) && prob.layout().is_collision_free() {
            Some(saved)
        } else {
            None
        }
    } else {
        None
    };
    eprintln!("warm={}", warm.is_some());
    optimize(
        inst,
        Xoshiro256PlusPlus::seed_from_u64(args[2].parse()?),
        &mut Observe(&w),
        &mut Gate {
            w: &w,
            hard: now + limit,
        },
        &cfg.expl_cfg,
        &cfg.cmpr_cfg,
        warm.as_ref(),
    )?;
    Ok(())
}
