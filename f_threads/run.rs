use super::*;
use jagua_rs::Instant;

pub fn execute(a: Config) -> Result<()> {
    let mut geometry = Service::spawn(&a)?;
    let mut trace = fs::File::create(a.out.join("events.jsonl"))?;
    for k in 1..=3 {
        let reply = geometry.call(json!({"op":"prepare","id":k,"k":k,"init":"boundary"}))?;
        ensure!(reply["init"] == "boundary", "cannot prepare K{k}: {reply}");
    }

    let mut workers = Vec::with_capacity(3);
    for k in 1..=3 {
        workers.push(pool::Worker::spawn(
            k,
            a.out.join(format!("job-{k}")),
            a.seed.wrapping_add(k as u64),
            a.start,
        )?);
    }
    // Leave room for the supervisor and for the sequential geometry stage.
    let finish_by = a.start + a.hard - (a.hard * 0.10).min(0.42) - 0.08;
    let now = clock();
    ensure!(finish_by - now > a.soft, "preparation consumed the geometry budget");
    let started = Instant::now();
    let limit = Duration::from_secs_f64(a.soft);
    writeln!(trace, "{}", json!({"action":"search-start","t":now-a.start,"budget_s":a.soft}))?;
    for worker in &workers {
        worker.start.send((started, limit))?;
    }

    let mut jobs = Vec::with_capacity(3);
    for worker in workers {
        let info = worker.handle.join().map_err(|_| anyhow::anyhow!("search thread join failed"))??;
        jobs.push(info);
    }
    // Sparrow may converge before the deadline. Keep the phase boundary fixed.
    thread::sleep((started + limit).saturating_duration_since(Instant::now()));
    let joined = a.time();
    writeln!(trace, "{}", json!({"action":"search-joined","t":joined,"workers":jobs}))?;
    let mut reply = geometry.call(json!({
        "op":"duplicate","deadline":finish_by,
    }))?;
    ensure!(reply["error"].is_null(), "geometry failed: {}", reply["error"]);
    ensure!(geometry.child.wait()?.success(), "geometry service exited with an error");
    let updates = reply["updates"].take();
    let mut history = Vec::new();
    for update in updates.as_array().context("missing geometry updates")? {
        let t = update["stamp"].as_f64().context("missing update time")? - a.start;
        let n = update["n"].as_u64().context("missing set count")?;
        writeln!(trace, "{}", json!({"action":"validated","t":t,"n":n,"reason":update["reason"]}))?;
        if update["gain"] == true {
            history.push((t, n));
        }
    }
    let mut metrics = reply["score"].take();
    let fields = metrics.as_object_mut().context("missing final score")?;
    fields.extend(json!({
        "input":a.input.file_name(), "execution":"threads", "backend":"rust", "scheduler":"rust",
        "events":history, "seconds":a.time(), "soft":a.soft, "hard":a.hard,
        "search_start_s":now-a.start, "search_joined_s":joined, "workers":jobs,
        "candidates":reply["candidates"], "selected_k":reply["selected_k"],
        "copies":reply["copies"], "orientations":reply["orientations"], "offsets":reply["offsets"],
        "tail_attempts":reply["tail_attempts"], "length":reply["length"],
        "upper":reply["upper"], "native_stats":reply["native_stats"],
        "cpu_s":cpu(libc::RUSAGE_SELF)+cpu(libc::RUSAGE_CHILDREN),
        "scheduler_cpu_s":cpu(libc::RUSAGE_THREAD),
    }).as_object().unwrap().clone());
    publish(&a.out.join("metrics.json"), &metrics)
}
