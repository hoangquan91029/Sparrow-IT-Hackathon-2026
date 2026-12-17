use super::*;
use policy::{Action, Attempt, Budget, Progress, portfolio};
use std::collections::VecDeque;

struct Job {
    id: usize,
    attempt: Attempt,
    init: String,
    seed: u64,
    dir: PathBuf,
    proc: Child,
    born: f64,
    heartbeat: f64,
    age: f64,
    phase: u64,
    iters: u64,
    seq: u64,
    progress: Progress,
    decision: f64,
    base: u64,
    depth: u64,
    stopping: Option<f64>,
    status: &'static str,
}
impl Job {
    fn active(&self) -> bool {
        self.status == "running"
    }
    fn signal(&self, signal: i32) {
        unsafe {
            libc::kill(self.proc.id() as i32, signal);
        }
    }
    fn observe(&mut self, t: f64, s: &Value) {
        let age = s["age"].as_f64().unwrap_or(0.);
        if age <= self.age {
            return;
        }
        let iters = s["iters"].as_u64().unwrap_or(0);
        if iters > self.iters {
            let cost = ((age - self.age) / (iters - self.iters) as f64).max(1e-6);
            self.progress.cost = if self.iters == 0 {
                cost
            } else {
                0.6 * cost + 0.4 * self.progress.cost
            };
        }
        self.iters = iters;
        self.age = age;
        self.heartbeat = t;
        self.phase = s["phase"].as_u64().unwrap_or(0);
    }
}
struct Scheduler {
    a: Config,
    service: Service,
    trace: fs::File,
    limit: Budget,
    upper: usize,
    length: f64,
    quota: usize,
    queue: VecDeque<Attempt>,
    jobs: Vec<Job>,
    best: usize,
    used: f64,
    history: Vec<(f64, usize)>,
    dirty: bool,
    mixed_at: f64,
    tail_at: f64,
    tails: usize,
    errors: Vec<String>,
}
impl Scheduler {
    fn t(&self) -> f64 {
        self.a.time()
    }
    fn left(&self) -> f64 {
        self.limit.left(self.t())
    }
    fn active(&self) -> usize {
        self.jobs.iter().filter(|j| j.active()).count()
    }
    fn score(&self, i: usize) -> f64 {
        let j = &self.jobs[i];
        j.progress
            .priority(j.attempt.k, self.t(), self.length, self.best)
    }
    fn event(&self, action: &str, reason: &str, idx: Option<usize>, mut data: Value) -> Result<()> {
        let row = data.as_object_mut().unwrap();
        row.extend(json!({"action":action,"reason":reason,"t":self.t(),"left":self.left(),"reserve":self.limit.reserve,"active":self.active(),"cpu":self.quota,"best":self.best}).as_object().unwrap().clone());
        if let Some(i) = idx {
            let j = &self.jobs[i];
            let p = &j.progress;
            row.extend(json!({"id":j.id,"k":j.attempt.k,"trial":j.attempt.trial,"seed":j.seed,"init":j.init,"phase":j.phase,"iters":j.iters,"depth":j.depth,"pitch":p.pitch,"width":p.width,"stale":self.t()-p.changed,"cost":p.cost,"score":self.score(i),"work_s":p.cost*j.depth as f64}).as_object().unwrap().clone());
        }
        writeln!(&self.trace, "{data}")?;
        Ok(())
    }

    // A geometric operation borrows the least promising live lane. Resume it
    // before propagating any IPC error, so cleanup never blocks on SIGSTOP.
    fn geometry(&mut self, req: Value) -> Result<Value> {
        let paused = if self.active() >= self.quota {
            (0..self.jobs.len())
                .filter(|&i| self.jobs[i].active() && self.jobs[i].stopping.is_none())
                .min_by(|&i, &j| self.score(i).total_cmp(&self.score(j)))
        } else {
            None
        };
        if let Some(i) = paused {
            self.jobs[i].signal(libc::SIGSTOP);
        }
        let t = self.t();
        let answer = self.service.call(req);
        if let Some(i) = paused {
            self.jobs[i].signal(libc::SIGCONT);
        }
        let mut response = answer?;
        for update in response["updates"]
            .as_array_mut()
            .context("missing geometry updates")?
        {
            let n = update["n"].as_u64().context("missing set count")? as usize;
            self.used = update["length"].as_f64().unwrap();
            ensure!(n >= self.best && n <= self.upper, "inconsistent set count");
            if n > self.best {
                self.best = n;
                self.history
                    .push((update["stamp"].as_f64().unwrap() - self.a.start, n));
                self.tail_at = self.tail_at.min(self.t() + 1.5);
            }
            let reason = update["reason"].as_str().unwrap().to_owned();
            self.event("validated", &reason, None, update.take())?;
            self.limit.reserve = self
                .limit
                .reserve
                .max((0.6 + 2.5 * (self.t() - t)).min(self.a.hard * 0.2));
        }
        if let Some(err) = response["error"].as_str() {
            self.event("reject", err, None, json!({}))?;
            self.errors.push(err.to_owned());
            ensure!(self.errors.len() < 20, "too many rejected candidates");
        }
        Ok(response)
    }
    fn command(&mut self, i: usize, cmd: u8, action: &str, why: &str) -> Result<()> {
        let t = self.t();
        let score = self.score(i);
        let j = &mut self.jobs[i];
        j.decision = t;
        j.base = j.iters;
        if cmd == 2 {
            j.stopping = Some(t);
        }
        if cmd == 1 {
            j.progress.compress.get_or_insert(t);
        }
        j.depth = if cmd == 2 {
            0
        } else {
            self.limit.allowance(t, j.progress.cost, j.attempt.k, score)
        };
        publish(
            &j.dir.join("control.json"),
            &json!([cmd, j.iters + j.depth]),
        )?;
        self.event(action, why, Some(i), json!({}))
    }
    fn next(&mut self) -> Option<Attempt> {
        if let Some(a) = self.queue.pop_front() {
            return Some(a);
        }
        // Once diverse restarts have run, spend spare lanes on the blocks
        // closest to fitting the next full set. Limit repeat warm starts.
        let i = (0..self.jobs.len())
            .filter(|&i| {
                let j = &self.jobs[i];
                !j.attempt.core
                    && j.progress.pitch > 0.
                    && !self
                        .jobs
                        .iter()
                        .any(|b| b.attempt.k == j.attempt.k && (b.active() || b.attempt.trial >= 2))
                    && self.left() > self.jobs[i].progress.cost * 300. + 1.
            })
            .max_by(|&i, &j| self.score(i).total_cmp(&self.score(j)))?;
        Some(Attempt {
            k: self.jobs[i].attempt.k,
            trial: 2,
            core: false,
        })
    }
    fn launch(&mut self, a: Attempt) -> Result<()> {
        let id = self.jobs.len() + 1;
        let seed = a.seed(self.a.seed);
        let prep = self
            .service
            .call(json!({"op":"prepare","id":id,"init":a.init(),"k":a.k}))?;
        let init = prep["init"]
            .as_str()
            .with_context(|| format!("job setup failed: {prep}"))?
            .to_owned();
        if !self.limit.can_launch(self.t()) {
            return Ok(());
        }
        let dir = self.a.out.join(format!("job-{id}"));
        let log = fs::File::create(dir.join("log"))?;
        let proc = Command::new(self.a.engine())
            .arg(self.left().to_string())
            .arg(seed.to_string())
            .current_dir(&dir)
            .stdout(log.try_clone()?)
            .stderr(log)
            .stdin(Stdio::null())
            .spawn()?;
        let t = self.t();
        let cost = self
            .jobs
            .iter()
            .rev()
            .find(|j| j.attempt.k == a.k && j.iters > 0)
            .map_or(
                0.0025 * (0.2 + self.limit.complexity) * (a.k as f64).powf(1.25),
                |j| j.progress.cost,
            );
        self.jobs.push(Job {
            id,
            attempt: a,
            init,
            seed,
            dir,
            proc,
            born: t,
            heartbeat: t,
            age: 0.,
            phase: 0,
            iters: 0,
            seq: 0,
            decision: 0.,
            base: 0,
            depth: 0,
            stopping: None,
            status: "running",
            progress: Progress {
                cost,
                changed: t,
                ..Progress::default()
            },
        });
        self.command(
            id - 1,
            0,
            if a.trial == 0 { "launch" } else { "restart" },
            if a.core {
                "defer"
            } else if a.trial == 2 {
                "near-target"
            } else {
                "portfolio"
            },
        )
    }

    fn poll(&mut self, i: usize) -> Result<()> {
        let done = self.jobs[i].proc.try_wait()?;
        let t = self.t();
        if let Some(s) = done {
            self.jobs[i].status = if s.success() { "ok" } else { "crash" };
        }
        if self.left() > 0.09 && (done.is_some() || self.jobs[i].stopping.is_none()) {
            let path = self.jobs[i].dir.join("status.json");
            if path.exists() {
                let status = read(&path)?;
                let j = &mut self.jobs[i];
                j.observe(t, &status);
                let seq = status["seq"].as_u64().unwrap_or(0);
                if seq > j.seq {
                    j.seq = seq;
                    let req = json!({"op":"receive","id":j.id,"k":j.attempt.k,"core":j.attempt.core,"seed":j.seed,"deadline":clock()+self.left().min(0.18)});
                    let resp = self.geometry(req)?;
                    let now = self.t();
                    let j = &mut self.jobs[i];
                    j.seq = resp["seq"].as_u64().unwrap_or(seq);
                    if let (Some(p), Some(w)) = (resp["pitch"].as_f64(), resp["width"].as_f64()) {
                        j.progress.improve(now, p, w);
                        let admitted = resp["admitted"] == true;
                        self.dirty |= admitted;
                        self.event("feasible", "block", Some(i), json!({"admitted":admitted}))?;
                    } else if resp["miss"] == true {
                        self.event("tail-miss", "deferred", Some(i), json!({}))?;
                    }
                }
            }
        }
        let j = &self.jobs[i];
        let t = self.t();
        if done.is_some() {
            return self.event("exit", j.status, Some(i), json!({}));
        }
        if let Some(stop) = j.stopping {
            if t - stop > 0.48 {
                self.kill(i)?;
            }
            return Ok(());
        }
        if t - j.heartbeat > 6_f64.max(3. * self.limit.complexity * j.attempt.k as f64) {
            return self.command(i, 2, "stop", "heartbeat");
        }
        let score = self.score(i);
        match self.limit.action(
            t,
            t - j.born,
            j.attempt.k,
            &j.progress,
            score,
            !self.queue.is_empty(),
        ) {
            Action::Stop => self.command(
                i,
                2,
                "stop",
                if t >= self.limit.soft {
                    "soft"
                } else {
                    "stale"
                },
            ),
            Action::Compress => self.command(
                i,
                1,
                "compress",
                if t + 10. >= self.limit.soft {
                    "budget"
                } else {
                    "plateau"
                },
            ),
            Action::Hold => {
                let elapsed = t - j.decision;
                if elapsed > 0.9
                    || (elapsed > 0.4 && j.iters.saturating_sub(j.base) * 5 >= j.depth * 3)
                {
                    self.command(
                        i,
                        u8::from(j.progress.compress.is_some()),
                        "extend",
                        if score >= 0.4 {
                            "near-target"
                        } else {
                            "sample"
                        },
                    )?;
                }
                Ok(())
            }
        }
    }
    fn kill(&mut self, i: usize) -> Result<()> {
        let j = &mut self.jobs[i];
        j.proc.kill()?;
        j.proc.wait()?;
        j.status = "timeout";
        self.event("exit", "timeout", Some(i), json!({}))
    }
    fn tile(&mut self, force: bool) -> Result<()> {
        if self.dirty && (force || self.t() >= self.mixed_at) && self.left() > 0.13 {
            self.dirty = false;
            self.mixed_at = self.t()
                + if self.best > 0 && self.used / self.length > 0.975 {
                    1.6
                } else {
                    0.95
                };
            let r =
                self.geometry(json!({"op":"mixed","deadline":clock()+self.left().min(0.55)}))?;
            self.event("mixed", "prefix", None, json!({"states":r["states"]}))?;
        }
        if self.best > 0 && self.best < self.upper && self.t() >= self.tail_at && self.left() > 0.29
        {
            // Spend more probes on boards where the residual strip already
            // covers a substantial fraction of an additional set.
            let slack = (self.length - self.used) * self.best as f64 / self.length;
            let close = slack >= 0.46;
            self.tails += 1;
            self.tail_at = self.t() + self.limit.complexity + if close { 2.4 } else { 5.5 };
            let seed = self.a.seed.wrapping_add(997 * self.tails as u64);
            let target = self.best + 1;
            self.event(
                "tail",
                "holes",
                None,
                json!({"target":target,"seed":seed,"slack":slack}),
            )?;
            self.geometry(
                json!({"op":"tail","trim":self.tails.is_multiple_of(3),"seed":seed,
                "deadline":clock()+self.left().min(if close{0.44}else{0.26})}),
            )?;
        }
        Ok(())
    }
    fn run(&mut self) -> Result<&'static str> {
        while self.left() > 0.05 {
            self.quota = self.a.capacity();
            for i in 0..self.jobs.len() {
                if self.jobs[i].active() && self.left() > 0.04 {
                    self.poll(i)?;
                }
            }
            if self.best >= self.upper {
                return Ok("area");
            }
            self.tile(false)?;
            let mut live: Vec<_> = (0..self.jobs.len())
                .filter(|&i| self.jobs[i].active() && self.jobs[i].stopping.is_none())
                .collect();
            live.sort_by(|&i, &j| self.score(i).total_cmp(&self.score(j)));
            for &i in live.iter().take(live.len().saturating_sub(self.quota)) {
                self.command(i, 2, "stop", "quota")?;
            }
            while self.active() < self.quota && self.limit.can_launch(self.t()) {
                let Some(a) = self.next() else { break };
                self.launch(a)?;
            }
            if self.active() == 0 {
                self.tile(true)?;
                return Ok(if self.t() >= self.limit.soft {
                    "soft"
                } else {
                    "exhausted"
                });
            }
            sleep(self.left().min(0.085));
        }
        Ok("budget")
    }
    fn finish(mut self, reason: &str) -> Result<()> {
        for i in 0..self.jobs.len() {
            if self.jobs[i].active() && self.jobs[i].stopping.is_none() {
                self.command(i, 2, "stop", reason)?;
            }
        }
        let grace = (self.t() + 0.36).min(self.a.hard - 0.55);
        while self.active() > 0 && self.t() < grace {
            for i in 0..self.jobs.len() {
                if self.jobs[i].active() {
                    self.poll(i)?;
                }
            }
            if self.active() > 0 {
                sleep(0.008);
            }
        }
        for i in 0..self.jobs.len() {
            if self.jobs[i].active() {
                self.kill(i)?;
            }
        }
        // A final worker checkpoint may have arrived after the last mixed pass.
        if self.dirty && self.best < self.upper && self.left() > 0.09 {
            self.geometry(json!({"op":"substitute","deadline":clock()+self.left().min(0.18)}))?;
        }
        self.event("finish", reason, None, json!({}))?;
        let mut reply = self.service.call(json!({"op":"finish"}))?;
        ensure!(
            self.service.child.wait()?.success(),
            "geometry service failed"
        );
        let mut blocks = json!({});
        for j in &self.jobs {
            blocks[j.id.to_string()] = json!({"k":j.attempt.k,"seed":j.seed,"status":j.status,"iters":j.iters,"init":j.init});
        }
        let mut m = reply["score"].take();
        ensure!(m["n"] == self.best, "mismatched geometry count");
        let own = cpu(libc::RUSAGE_SELF);
        m.as_object_mut().unwrap().extend(json!({"input":self.a.input.file_name().unwrap().to_string_lossy(),
          "events":self.history,"seconds":self.t(),"upper":self.upper,"cpu_s":own+cpu(libc::RUSAGE_CHILDREN),
          "scheduler_cpu_s":own,"soft":self.limit.soft,"hard":self.limit.hard,"reason":reason,"rejected":self.errors,
          "tail_attempts":self.tails,"backend":"rust","scheduler":"rust","native_stats":reply["native_stats"],
          "blocks":blocks,"length":reply["length"]}).as_object().unwrap().clone());
        publish(&self.a.out.join("metrics.json"), &m)
    }
}

pub fn execute(a: Config) -> Result<()> {
    let mut service = Service::spawn(&a)?;
    let info = service.call(json!({"op":"init"}))?;
    let count = info["polygons"].as_u64().context("missing polygon count")? as usize;
    let vertices = info["vertices"].as_u64().context("missing vertex count")? as usize;
    let upper = info["upper"].as_u64().context("missing area bound")? as usize;
    let length = info["length"].as_f64().context("missing sheet length")?;
    let complexity = (vertices as f64 / 1000. + count as f64 / 28.)
        * (1. + info["concavity"].as_f64().unwrap_or(0.))
        / 2.;
    let budget = Budget {
        soft: a.soft,
        hard: a.hard,
        reserve: 1.55_f64.min(0.14 * a.hard),
        complexity,
    };
    let queue = portfolio(count, vertices, upper, info["core"] == true);
    let mut s = Scheduler {
        trace: fs::File::create(a.out.join("events.jsonl"))?,
        quota: a.capacity(),
        a,
        service,
        limit: budget,
        upper,
        length,
        queue,
        jobs: vec![],
        best: 0,
        used: length,
        history: vec![],
        dirty: false,
        mixed_at: 0.,
        tail_at: 0.,
        tails: 0,
        errors: vec![],
    };
    s.event("start", "global", None, info)?;
    let reason = s.run()?;
    s.finish(reason)
}
