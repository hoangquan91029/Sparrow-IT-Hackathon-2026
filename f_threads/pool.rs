// A slot can process any number of successive F attempts. Job owns the
// control flags, so an old pause or cancellation never reaches the next job.
use super::*;
use std::sync::{
    Arc,
    atomic::{AtomicBool, Ordering},
    mpsc,
};

#[derive(Default)]
pub struct Control {
    paused: AtomicBool,
    cancel: AtomicBool,
}
impl Control {
    pub fn interrupted(&self, hard: jagua_rs::Instant) -> bool {
        while self.paused.load(Ordering::Acquire) {
            if self.cancel.load(Ordering::Acquire) || jagua_rs::Instant::now() >= hard {
                return true;
            }
            thread::park_timeout(Duration::from_millis(2));
        }
        self.cancel.load(Ordering::Acquire)
    }
}

struct Task {
    dir: PathBuf,
    seed: u64,
    limit: Duration,
    origin: f64,
    control: Arc<Control>,
    done: mpsc::Sender<bool>,
}

pub struct Worker {
    pub slot: usize,
    pub tid: i32,
    control: Arc<Control>,
    done: mpsc::Receiver<bool>,
    thread: thread::Thread,
}
impl Worker {
    pub fn pause(&self, paused: bool) {
        self.control.paused.store(paused, Ordering::Release);
        if !paused {
            self.thread.unpark();
        }
    }
    pub fn poll(&self) -> Result<Option<bool>> {
        match self.done.try_recv() {
            Ok(success) => Ok(Some(success)),
            Err(mpsc::TryRecvError::Empty) => Ok(None),
            Err(mpsc::TryRecvError::Disconnected) => bail!("search thread disconnected"),
        }
    }
    pub fn cancel(&self) -> Result<()> {
        self.control.cancel.store(true, Ordering::Release);
        self.pause(false);
        // Never dispatch more work to an unresponsive slot. The supervisor
        // bounds the whole driver even if a library call cannot be interrupted.
        self.done
            .recv_timeout(Duration::from_millis(60))
            .context("thread did not stop, retaining validated checkpoint")?;
        Ok(())
    }
}

pub struct Lane {
    tx: mpsc::Sender<Task>,
    handle: thread::JoinHandle<()>,
    tid: i32,
}
impl Lane {
    pub fn new(index: usize) -> Result<Self> {
        let (tx, rx) = mpsc::channel::<Task>();
        let (ready, started) = mpsc::sync_channel(1);
        let handle = thread::Builder::new()
            .name(format!("f-search-{}", index + 1))
            .spawn(move || {
                let tid = unsafe { libc::gettid() };
                if ready.send(tid).is_err() {
                    return;
                }
                for task in rx {
                    let t = clock();
                    let before = cpu(libc::RUSAGE_THREAD);
                    let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
                        search::solve(&task.dir, task.seed, task.limit, &task.control)
                    }));
                    let error = match result {
                        Ok(Ok(())) => None,
                        Ok(Err(err)) => Some(format!("{err:#}")),
                        Err(_) => Some("panic in search thread".to_owned()),
                    };
                    if let Some(ref msg) = error {
                        let _ = fs::write(task.dir.join("log"), msg);
                    }
                    let info = json!({"pid":std::process::id(),"tid":tid,"slot":index,
                        "start_s":t-task.origin,"end_s":clock()-task.origin,
                        "cpu_s":cpu(libc::RUSAGE_THREAD)-before,"seed":task.seed,"error":error});
                    let recorded = publish(&task.dir.join("thread.json"), &info).is_ok();
                    if task.done.send(error.is_none() && recorded).is_err() {
                        break;
                    }
                }
            })?;
        let tid = started.recv()?;
        Ok(Self { tx, handle, tid })
    }
    pub fn submit(
        &self,
        slot: usize,
        dir: &Path,
        seed: u64,
        seconds: f64,
        origin: f64,
    ) -> Result<Worker> {
        let (tx, done) = mpsc::channel();
        let control = Arc::new(Control::default());
        self.tx
            .send(Task {
                dir: dir.to_owned(),
                seed,
                limit: Duration::from_secs_f64(seconds.max(0.)),
                origin,
                control: control.clone(),
                done: tx,
            })
            .map_err(|_| anyhow::anyhow!("search thread exited"))?;
        Ok(Worker {
            slot,
            tid: self.tid,
            control,
            done,
            thread: self.handle.thread().clone(),
        })
    }
    pub fn close(self) -> Result<()> {
        drop(self.tx);
        self.handle
            .join()
            .map_err(|_| anyhow::anyhow!("worker panicked during shutdown"))
    }
}
