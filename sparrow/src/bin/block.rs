// A single independent small-block run. Only publish feasible milestones.
use jagua_rs::{
    Instant,
    io::import::Importer,
    probs::spp::{
        entities::SPSolution,
        io::{export, import_instance},
    },
};
use rand::{SeedableRng, rngs::Xoshiro256PlusPlus};
use sparrow::{
    config::DEFAULT_SPARROW_CONFIG,
    optimizer::optimize,
    util::{
        listener::{ReportType, SolutionListener},
        terminator::BasicTerminator,
    },
};
use std::{fs, time::Duration};

struct Checkpoint {
    start: Instant,
    last: Option<Instant>,
}
impl SolutionListener for Checkpoint {
    fn report(&mut self, event: ReportType, s: &SPSolution) {
        if !matches!(
            event,
            ReportType::ExplFeas | ReportType::CmprFeas | ReportType::Final
        ) {
            return;
        }
        if event != ReportType::Final && self.last.is_some_and(|t| t.elapsed().as_millis() < 300) {
            return;
        }
        let ext = export(s, self.start);
        eprintln!(
            "{:.5} {:?} {:.4} {:.5}",
            self.start.elapsed().as_secs_f64(),
            event,
            ext.strip_width,
            ext.density
        );
        let name = if self.last.is_none() {
            "initial.json"
        } else {
            "solution.json"
        };
        fs::write("checkpoint.tmp", serde_json::to_vec(&ext).unwrap()).unwrap();
        fs::rename("checkpoint.tmp", name).unwrap();
        self.last = Some(Instant::now());
    }
}
fn main() -> anyhow::Result<()> {
    let mut checkpoint = Checkpoint {
        start: Instant::now(),
        last: None,
    };
    let args: Vec<_> = std::env::args().collect();
    let t: f64 = args[1].parse()?;
    let mut cfg = DEFAULT_SPARROW_CONFIG;
    cfg.expl_cfg.separator_config.n_workers = 1;
    cfg.cmpr_cfg.separator_config.n_workers = 1;
    cfg.expl_cfg.time_limit = Duration::from_secs_f64(t * 0.8);
    cfg.cmpr_cfg.time_limit = Duration::from_secs_f64(t * 0.2);
    if args.get(3).is_some_and(|a| a == "adaptive") {
        cfg.expl_cfg.max_conseq_failed_attempts = Some(4);
        cfg.cmpr_cfg.shrink_decay = sparrow::config::ShrinkDecayStrategy::FailureBased(0.75);
    }
    let importer = Importer::new(
        cfg.cde_config,
        cfg.poly_simpl_tolerance,
        cfg.narrow_concavity_cutoff_ratio,
    );
    let ext = serde_json::from_slice(&fs::read("input.json")?)?;
    let inst = import_instance(&importer, &ext)?;
    if std::path::Path::new("hints.json").exists() {
        sparrow::boundary::load(&fs::read("hints.json")?)?;
    }
    optimize(
        inst,
        Xoshiro256PlusPlus::seed_from_u64(args[2].parse()?),
        &mut checkpoint,
        &mut BasicTerminator::new(),
        &cfg.expl_cfg,
        &cfg.cmpr_cfg,
        None,
    )?;
    Ok(())
}
