// Linux supervisor and adaptive worker controller. The separate supervisor
// enforces the wall limit even during a blocked read or geometry operation.
mod policy;
mod run;
use anyhow::{Context, Result, bail, ensure};
use serde_json::{Value, json};
use std::{
    env, fs,
    io::{BufRead, BufReader, Write},
    os::unix::process::CommandExt,
    path::{Path, PathBuf},
    process::{Child, ChildStdin, ChildStdout, Command, Stdio},
    thread,
    time::Duration,
};

fn clock() -> f64 {
    // CPython time.monotonic and CLOCK_MONOTONIC share this origin on Linux.
    unsafe {
        let mut ts = std::mem::zeroed();
        assert_eq!(libc::clock_gettime(libc::CLOCK_MONOTONIC, &mut ts), 0);
        ts.tv_sec as f64 + ts.tv_nsec as f64 * 1e-9
    }
}
fn cpu(who: i32) -> f64 {
    unsafe {
        let mut r = std::mem::zeroed();
        assert_eq!(libc::getrusage(who, &mut r), 0);
        (r.ru_utime.tv_sec + r.ru_stime.tv_sec) as f64
            + (r.ru_utime.tv_usec + r.ru_stime.tv_usec) as f64 * 1e-6
    }
}
fn sleep(seconds: f64) {
    thread::sleep(Duration::from_secs_f64(seconds.max(0.)))
}
fn read(path: &Path) -> Result<Value> {
    Ok(serde_json::from_slice(&fs::read(path)?)?)
}
fn publish(path: &Path, obj: &Value) -> Result<()> {
    let tmp = path.with_extension("part");
    fs::write(&tmp, serde_json::to_vec(obj)?)?;
    fs::rename(tmp, path)?;
    Ok(())
}
struct Config {
    input: PathBuf,
    out: PathBuf,
    root: PathBuf,
    workers: usize,
    soft: f64,
    hard: f64,
    seed: u64,
    start: f64,
}
impl Config {
    fn parse(start: f64) -> Result<Self> {
        let mut args = env::args().skip(1);
        let mut a = Self {
            input: args.next().context("Expected input JSON")?.into(),
            out: args.next().context("Expected output directory")?.into(),
            root: PathBuf::from(env!("CARGO_MANIFEST_DIR"))
                .parent()
                .unwrap()
                .to_owned(),
            workers: 3,
            soft: 90.,
            hard: 120.,
            seed: 2026,
            start,
        };
        while let Some(flag) = args.next() {
            let value = args.next().context("Expected argument value")?;
            match flag.as_str() {
                "--workers" => a.workers = value.parse()?,
                "--soft" => a.soft = value.parse()?,
                "--hard" => a.hard = value.parse()?,
                "--seed" => a.seed = value.parse()?,
                "--root" => a.root = fs::canonicalize(value)?,
                _ => bail!("Unknown option {flag}"),
            }
        }
        ensure!(
            a.workers > 0 && a.hard > 0. && a.hard <= 120. && a.soft > 0. && a.soft.is_finite(),
            "invalid worker count or budget"
        );
        a.soft = a.soft.min(a.hard);
        Ok(a)
    }
    fn time(&self) -> f64 {
        clock() - self.start
    }
    fn capacity(&self) -> usize {
        self.workers
            .min(thread::available_parallelism().map_or(1, usize::from))
    }
    fn engine(&self) -> PathBuf {
        self.root.join("sparrow/target/release/anytime")
    }
}

struct Service {
    child: Child,
    tx: ChildStdin,
    rx: BufReader<ChildStdout>,
}
impl Service {
    fn spawn(a: &Config) -> Result<Self> {
        let mut child = Command::new("python3")
            .arg(a.root.join("schedule_geometry.py"))
            .arg(&a.input)
            .arg(&a.out)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()?;
        Ok(Self {
            tx: child.stdin.take().unwrap(),
            rx: BufReader::new(child.stdout.take().unwrap()),
            child,
        })
    }
    fn call(&mut self, r: Value) -> Result<Value> {
        writeln!(self.tx, "{r}")?;
        let mut s = String::new();
        ensure!(self.rx.read_line(&mut s)? > 0, "geometry process exited");
        Ok(serde_json::from_str(&s)?)
    }
}

fn supervise(a: Config) -> Result<()> {
    ensure!(
        a.engine().is_file() && a.root.join("schedule_geometry.py").is_file(),
        "missing anytime worker or geometry service"
    );
    fs::create_dir_all(&a.out)?;
    ensure!(
        fs::read_dir(&a.out)?.next().is_none(),
        "use an empty output directory to preserve existing results"
    );
    publish(&a.out.join("result.json"), &json!({"placements":[]}))?;
    let mut driver = Command::new(env::current_exe()?)
        .args(env::args_os().skip(1))
        .process_group(0)
        .env("SPARROW_INTERNAL_PARENT", std::process::id().to_string())
        .env("SPARROW_CLOCK_ORIGIN", a.start.to_string())
        .env("OPENBLAS_NUM_THREADS", "1")
        .env("OMP_NUM_THREADS", "1")
        .env("RAYON_NUM_THREADS", "1")
        .spawn()?;
    let pgid = driver.id() as i32;
    let limit = a.hard - (a.hard * 0.10).min(0.42);
    let status = loop {
        if let Some(s) = driver.try_wait()? {
            break Some(s);
        }
        if a.time() >= limit {
            break None;
        }
        sleep(0.012_f64.min(limit - a.time()));
    };
    // The child is the leader of its own group. This also reaps stalled workers.
    unsafe {
        libc::kill(-pgid, libc::SIGKILL);
    }
    if status.is_none() {
        driver.wait()?;
    }
    if !status.is_some_and(|s| s.success()) {
        let why = if status.is_none() {
            "watchdog"
        } else {
            "crash"
        };
        publish(
            &a.out.join("fallback.json"),
            &json!({"reason":why,"t":a.time()}),
        )?;
        ensure!(
            status.is_none(),
            "scheduler failed, last validated result preserved"
        );
    }
    Ok(())
}
fn main() -> Result<()> {
    let start = clock();
    let mut a = Config::parse(start)?;
    if env::var("SPARROW_INTERNAL_PARENT")
        .ok()
        .and_then(|s| s.parse::<i32>().ok())
        == Some(unsafe { libc::getppid() })
        && unsafe { libc::getpgrp() } == std::process::id() as i32
    {
        a.start = env::var("SPARROW_CLOCK_ORIGIN")?.parse()?;
        run::execute(a)
    } else {
        supervise(a)
    }
}
