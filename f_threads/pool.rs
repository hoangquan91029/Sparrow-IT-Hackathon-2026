// Each search thread runs one complete Sparrow job and then exits.
use super::*;
use std::sync::mpsc;
use jagua_rs::Instant;

type SearchWindow = (Instant, Duration);

pub struct Worker {
    pub start: mpsc::Sender<SearchWindow>,
    pub handle: thread::JoinHandle<Result<Value>>,
}

impl Worker {
    pub fn spawn(k: usize, dir: PathBuf, seed: u64, origin: f64) -> Result<Self> {
        let (start, ready) = mpsc::channel::<SearchWindow>();
        let handle = thread::Builder::new()
            .name(format!("f-search-{k}"))
            .spawn(move || {
                let (origin_instant, limit) = ready.recv()?;
                let started = clock();
                let before = cpu(libc::RUSAGE_THREAD);
                let result = std::panic::catch_unwind(|| {
                    search::solve(&dir, seed, origin_instant, limit)
                });
                let error = match result {
                    Ok(Ok(())) => None,
                    Ok(Err(err)) => Some(format!("{err:#}")),
                    Err(_) => Some("panic in search thread".to_owned()),
                };
                let info = json!({
                    "pid": std::process::id(), "tid": unsafe { libc::gettid() },
                    "slot": k - 1, "k": k, "seed": seed, "error": error,
                    "start_s": started - origin, "end_s": clock() - origin,
                    "cpu_s": cpu(libc::RUSAGE_THREAD) - before,
                });
                publish(&dir.join("thread.json"), &info)?;
                Ok(info)
            })?;
        Ok(Self { start, handle })
    }
}
