"""Cross-check JSONs and actual thread membership. Run after benchmark.py."""

import csv
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from giac_du_bo.geometry import Instance, check

base = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2]).resolve()
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(base / "F"))
import itertools

from geometry import area, validate


def read(f):
    return json.loads(f.read_text())


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def lines(f):
    return list(map(json.loads, f.read_text().splitlines()))


def write(name, d):
    (out / name).write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n")


def csvwrite(name, rows):
    with (out / name).open("w", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)


def at(events, t):
    return max((n for s, n in events if s <= t), default=0)


def mean(xs):
    return statistics.fmean(xs)


def inspect_threads(f, m, sample, pool):
    events = lines(f / "threads.jsonl")
    assert set(m["cpus"]) == set(pool) and m["lanes"] == 3
    assert len({e["tid"] for e in events}) == 3
    assert {e["k"] for e in events} == {1, 2, 3}
    result = []
    for k in (1, 2, 3):
        thread = [e for e in events if e["k"] == k]
        first, last = thread[0], thread[-1]
        assert (
            first["event"] == "launch"
            and last["event"] == "finish"
            and len({e["tid"] for e in thread}) == 1
        )
        assert last["attempts"] == len(thread) - 2 > 0 and last["iterations"] > 0
        attempts = thread[1:-1]
        for i, a in enumerate(attempts):
            assert a["event"] == "attempt" and a["job"] == k + int(a["core"]) * 3
            assert a["seed"] == m["seed"] + k + 10007 * i
        start = first["t"] + m["started_search_s"]
        end = last["t"] + m["started_search_s"]
        assert 0 < last["cpu_s"] <= end - start + 0.1 and end < m["seconds"] + 0.10
        result.append(
            {
                "sample": sample,
                "k": k,
                "tid": first["tid"],
                "start_s": start,
                "end_s": end,
                "window_s": end - start,
                "cpu_s": last["cpu_s"],
                "iterations": last["iterations"],
                "attempts": last["attempts"],
                "published": last["seq"],
                "first_core": attempts[0]["core"],
            }
        )
    overlap = min(r["end_s"] for r in result) - max(r["start_s"] for r in result)
    assert abs(overlap - m["overlap_s"]) < 1e-6 and overlap > 0
    return result


def inspect_f(f, m, trace, sample, tag):
    jobs = []
    starts = [e for e in trace if e["action"] in ("launch", "restart")]
    ends = {e["id"]: e for e in trace if e["action"] == "exit"}
    assert len(starts) == len(ends) == len(m["blocks"])
    for e in starts:
        i = e["id"]
        b = m["blocks"][str(i)]
        assert all(e[k] == b[k] for k in ("seed", "init", "k"))
        assert e["seed"] == 2026 + e["k"] + e["trial"] * 10007
        rec = {
            "sample": sample,
            "version": tag,
            "job": i,
            "k": e["k"],
            "init": e["init"],
            "seed": e["seed"],
            "iters": b["iters"],
            "status": b["status"],
            "start_s": e["t"],
            "end_s": ends[i]["t"],
            "slot": None,
            "pid": None,
            "tid": None,
            "cpu_s": None,
        }
        if tag == "FT":
            info = read(f / f"job-{i}" / "thread.json")
            assert info["error"] is None
            assert all(info[k] == e[k] for k in ("slot", "tid", "seed"))
            assert 0 < info["start_s"] < info["end_s"] <= ends[i]["t"] < 120
            assert 0 < info["cpu_s"] <= info["end_s"] - info["start_s"] + 0.1
            rec.update(
                {
                    k: info[k]
                    for k in ("slot", "pid", "tid", "cpu_s", "start_s", "end_s")
                }
            )
        jobs.append(rec)
    if tag == "FT":
        assert m["execution"] == "threads"
        assert len({j["pid"] for j in jobs}) == 1 and len({j["tid"] for j in jobs}) == 3
        assert {j["slot"] for j in jobs} == {0, 1, 2}
        assert min(j["end_s"] for j in jobs[:3]) > max(j["start_s"] for j in jobs[:3])
        for slot in range(3):
            lane = [j for j in jobs if j["slot"] == slot]
            assert len({j["tid"] for j in lane}) == 1
            assert all(a["end_s"] <= b["start_s"] for a, b in itertools.pairwise(lane))
    return jobs


out.mkdir(exist_ok=True, parents=True)
meta = read(base / "manifest.json")
for path, h in meta["hashes"].items():
    assert sha(base / path) == h, path
stats = []
checks = {}
thread_rows = []
jobs = []
comparison = []
times = [1, 5, 10, 30, 60, 90, 110, 120]
for i, name in enumerate(meta["files"]):
    src = root / "data/train" / name
    assert sha(src) == meta["sources"][name]
    d = read(src)
    instance = Instance.read(d)
    unit = sum(area(p) * p["quantity"] for p in d["pieces"])
    assert (d["L"], d["W"]) == (6000, 1500)
    pool = meta["pools"][i % 4]
    both = {}
    for tag in ("F", "FT", "K123"):
        f = base / "runs" / src.stem / tag
        m = read(f / "metrics.json")
        a = read(f / "audit.json")
        assert not (f / "fallback.json").exists() and a["wall"] < 120
        assert (a["pool"], m["input"], m["hard"]) == (pool, name, 120)
        assert sha(f / "result.json") == a["sha256"]
        trace = lines(f / "events.jsonl")
        if tag in ("F", "FT"):
            jobs.extend(inspect_f(f, m, trace, src.stem, tag))
            assert (
                m["soft"] == 90
                and trace[0]["cpu"] == 3
                and max(e["active"] for e in trace) <= 3
            )
            assert all(b["status"] == "ok" for b in m["blocks"].values()), (
                name,
                m["blocks"],
            )
        else:
            assert m["seed"] == 2026 and trace[0]["cpu"] == sorted(pool)
            thread_rows.extend(inspect_threads(f, m, src.stem, pool))
            for e in trace:
                if e["action"] == "block":
                    assert e["id"] == e["k"] + 3 * int(e["core"])
        gains = [e for e in trace if e["action"] == "validated" and e["gain"]]
        assert (
            [e["n"] for e in gains]
            == [n for t, n in m["events"]]
            == sorted({n for t, n in m["events"]})
        )
        assert m["n"] == a["n"] == m["events"][-1][1] > 0
        assert all(0 < t < 120 for t, n in m["events"])
        records = {}
        for t, n in [*m["events"], (None, m["n"])]:
            path = f / ("result.json" if t is None else f"best-{n}.json")
            doc = read(path)
            v = validate(d, doc)
            w = check(instance, doc)
            assert v["n"] == w["n"] == n and w["valid"] and v["gap"] >= 1 - 1e-6
            assert (
                abs(v["WA"] - w["WA"]) < 0.01 and abs(v["WA"] - (9e6 - n * unit)) < 0.01
            )
            records[path.name] = {
                "sha256": sha(path),
                "placements": len(doc["placements"]),
                "project": v,
                "independent": w,
            }
        assert abs(v["WA"] - m["WA"]) < 0.01 and abs(v["WA"] - a["WA"]) < 0.01
        checks[src.stem + "/" + tag] = {"rejected": m["rejected"], "files": records}
        row = dict(
            sample=src.stem,
            version=tag,
            order=meta["orders"][name].index(tag) + 1,
            pool=",".join(map(str, pool)),
            sets=v["n"],
            WA_m2=v["WA"] / 1e6,
            utilization_pct=v["utilization"] * 100,
            wall_s=a["wall"],
            first_s=m["events"][0][0],
            best_s=m["events"][-1][0],
            last_gain=gains[-1]["reason"],
            gap_mm=v["gap"],
            length_mm=m["length"],
            overlap_s=m.get("overlap_s"),
            rejected=len(m["rejected"]),
            **{"at_" + str(t): at(m["events"], t) for t in times},
        )
        stats.append(row)
        both[tag] = row
    comp = {"sample": src.stem}
    for metric in ("sets", "WA_m2", "wall_s", "best_s"):
        for tag, r in both.items():
            comp[tag if metric == "sets" else tag + "_" + metric] = r[metric]
    for tag in ("F", "K123"):
        comp["gain_vs_" + tag] = comp["FT"] - comp[tag]
        comp["saved_vs_" + tag + "_m2"] = comp[tag + "_WA_m2"] - comp["FT_WA_m2"]
    comp["K123_overlap_s"] = both["K123"]["overlap_s"]
    comparison.append(comp)
    print(src.stem, comp["F"], comp["FT"], comp["K123"], flush=True)
assert len(stats) == 36 and len(comparison) == 12 and len(thread_rows) == 36
summary = {}
for tag in ("F", "FT", "K123"):
    rows = [r for r in stats if r["version"] == tag]
    summary[tag] = {
        "sets": sum(r["sets"] for r in rows),
        "WA_m2": math.fsum(r["WA_m2"] for r in rows),
        "utilization_pct": mean(r["utilization_pct"] for r in rows),
        "mean_wall": mean(r["wall_s"] for r in rows),
        "max_wall": max(r["wall_s"] for r in rows),
        "min_gap": min(r["gap_mm"] for r in rows),
        "mean_best": mean(r["best_s"] for r in rows),
        "rejected": sum(r["rejected"] for r in rows),
        "at": {t: sum(r["at_" + str(t)] for r in rows) for t in times},
    }
    with ZipFile(
        out / (tag + "-results.zip"), "w", compression=ZIP_DEFLATED, compresslevel=4
    ) as z:
        for name in meta["files"]:
            z.write(base / "runs" / Path(name).stem / tag / "result.json", name)
    with ZipFile(out / (tag + "-results.zip")) as z:
        assert z.testzip() is None and z.namelist() == meta["files"]
        for name in z.namelist():
            assert (
                hashlib.sha256(z.read(name)).hexdigest()
                == checks[Path(name).stem + "/" + tag]["files"]["result.json"]["sha256"]
            )
summary["lanes"] = {}
for k in (1, 2, 3):
    rows = [r for r in thread_rows if r["k"] == k]
    summary["lanes"][k] = {
        "mean_window": mean(r["window_s"] for r in rows),
        "mean_cpu": mean(r["cpu_s"] for r in rows),
        "min_window": min(r["window_s"] for r in rows),
        "mean_iters": mean(r["iterations"] for r in rows),
    }
for tag in ("F", "K123"):
    key = "gain_vs_" + tag
    summary["FT_vs_" + tag] = {
        "wins": sum(r[key] > 0 for r in comparison),
        "ties": sum(r[key] == 0 for r in comparison),
        "losses": sum(r[key] < 0 for r in comparison),
        "saved_m2": math.fsum(r["saved_vs_" + tag + "_m2"] for r in comparison),
        "earlier_on_ties": sum(
            r[key] == 0 and r["FT_best_s"] < r[tag + "_best_s"] for r in comparison
        ),
    }
for tag in ("F", "FT"):
    rows = [r for r in jobs if r["version"] == tag]
    summary[tag]["jobs"] = len(rows)
    summary[tag]["iters"] = sum(r["iters"] for r in rows)
    summary[tag]["k"] = sorted({r["k"] for r in rows})
switches = {}
for r in comparison:
    changes = 0
    for slot in range(3):
        lane = [
            j["k"] for j in jobs if j["sample"] == r["sample"] and j["slot"] == slot
        ]
        changes += sum(a != b for a, b in itertools.pairwise(lane))
    switches[r["sample"]] = changes
summary["FT"]["switches"] = switches
summary.update(
    min_overlap=min(r["K123_overlap_s"] for r in comparison),
    mean_overlap=mean(r["K123_overlap_s"] for r in comparison),
    checkpoints=sum(len(c["files"]) - 1 for c in checks.values()),
)
write("manifest.json", meta)
write("checks.json", checks)
write("summary.json", summary)
csvwrite("runs.csv", stats)
csvwrite("jobs.csv", jobs)
csvwrite("threads.csv", thread_rows)
csvwrite("comparison.csv", sorted(comparison, key=lambda r: r["sample"]))
print(json.dumps(summary, indent=2))
