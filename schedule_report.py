"""Validate the complete E/F benchmark and publish its offline replay."""

import argparse
import csv
import json
from pathlib import Path
from statistics import mean
from zipfile import ZIP_DEFLATED, ZipFile

import matplotlib

matplotlib.use("Agg")
import itertools

from matplotlib import pyplot as plt
from matplotlib.ticker import MaxNLocator

from geometry import validate
from rust_benchmark import digest, read
from rust_dashboard import snapshots
from schedule_benchmark import BASE
from solve import save

TIMES = (30, 60, 90, 120)


def timeline(log, metrics):
    jobs = {}
    for e in log:
        if "id" not in e:
            continue
        i = str(e["id"])
        if e["action"] in {"launch", "restart"}:
            jobs[i] = {
                "start": e["t"],
                "k": e["k"],
                "init": e["init"],
                "iters": metrics["blocks"][i]["iters"],
                "end": metrics["seconds"],
            }
        if e["action"] == "compress":
            jobs[i]["compress"] = e["t"]
        if e["action"] == "exit":
            jobs[i]["end"] = e["t"]
    assert set(jobs) == set(metrics["blocks"])
    return list(jobs.values())


def at(events, t):
    return max((n for stamp, n in events if stamp <= t), default=0)


def verify(root, second):
    if second:
        from giac_du_bo.geometry import Instance, check
    manifest = read(root / "manifest.json")
    ref = read(BASE / "manifest.json")
    assert manifest["scheduler"] == "rust"
    assert all(manifest[k] == ref[k] for k in ["files", "pools", "seed", "scale"])
    assert (
        len(manifest["files"]) == 12 and manifest["budgets"]["F"] == ref["budgets"]["E"]
    )
    for path, h in manifest["baseline_hashes"].items():
        assert digest(path) == h, path
    reference = read(BASE / "checks.json")
    cases = []
    rows = []
    checks = {}
    histories = {"E": [], "F": []}
    for i, name in enumerate(manifest["files"]):
        source = Path("data/train") / name
        key = source.stem
        data = read(source)
        assert digest(source) == reference["E/" + name]["input_sha256"]
        row = {"input": key}
        runs = []
        for m, base in [("E", BASE), ("F", root)]:
            folder = base / key / m
            v = read(folder / "verified.json")
            meta = read(folder / "metrics.json")
            assert v["pool"] == manifest["pools"][i % len(manifest["pools"])]
            assert v["rc"] == 0 and v["wall"] < meta["hard"]
            assert (
                meta["input"] == name
                and [meta["soft"], meta["hard"]] == manifest["budgets"]["F"]
            )
            assert not (folder / "fallback.json").exists()
            if m == "F":
                assert meta["scheduler"] == "rust"
            path = folder / "result.json"
            assert digest(path) == v["sha256"]
            out = read(path)
            assert set(out) == {"placements"}
            score = validate(data, out)
            assert score["n"] == v["n"] == meta["n"] == meta["events"][-1][1] > 0
            assert abs(meta["WA"] - score["WA"]) < 1e-4 and score["gap"] >= 1 - 1e-6
            rec = dict(
                **score,
                sha256=digest(path),
                input_sha256=digest(source),
                placements=len(out["placements"]),
            )
            if second:
                independent = check(Instance.read(data), out)
                assert (
                    independent["valid"]
                    and independent["n"] == score["n"]
                    and abs(independent["WA"] - score["WA"]) < 0.01
                )
                rec["second_checker"] = independent
            checks[m + "/" + name] = rec
            log = list(
                map(json.loads, (folder / "events.jsonl").read_text().splitlines())
            )
            assert log[-1]["action"] == "finish" and all(e["active"] <= 3 for e in log)
            assert all(a["best"] <= b["best"] for a, b in itertools.pairwise(log))
            gains = [e for e in log if e.get("gain")]
            hist = meta["events"]
            assert [n for t, n in hist] == [e["n"] for e in gains]
            histories[m].append(hist)
            jobs = timeline(log, meta)
            run = snapshots(folder, data)
            run.update(jobs=jobs, wall=v["wall"])
            runs.append(run)
            fields = dict(
                **score,
                wall=v["wall"],
                seconds=meta["seconds"],
                cpu_s=meta["cpu_s"],
                first_s=hist[0][0],
                best_s=hist[-1][0],
                path=gains[-1]["reason"],
                workers=len(jobs),
                tail_attempts=meta["tail_attempts"],
                compressed=sum("compress" in j for j in jobs),
                restarts=sum(j["init"] in ("original", "warm") for j in jobs),
                rejected=len(meta["rejected"]),
                abnormal=sum(j["status"] != "ok" for j in meta["blocks"].values()),
            )
            fields.update({f"at_{t}": at(hist, t) for t in TIMES})
            row.update({m + "_" + k: v for k, v in fields.items()})
        row["delta"] = row["F_n"] - row["E_n"]
        row["common_n"] = min(row["F_n"], row["E_n"])
        for m in "EF":
            row[m + "_common_s"] = next(
                t for t, n in histories[m][-1] if n >= row["common_n"]
            )
        cases.append({"key": key, "sheet": data, "runs": runs})
        rows.append(row)
    save(root / ("checks.json" if second else "project-check.json"), checks)
    with (root / "comparison.csv").open("w") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    return rows, cases, histories


def summarize(rows):
    s = {
        "wins": sum(r["delta"] > 0 for r in rows),
        "ties": sum(r["delta"] == 0 for r in rows),
        "losses": sum(r["delta"] < 0 for r in rows),
    }
    for m in "EF":

        def series(k, m=m):
            return [r[m + "_" + k] for r in rows]

        a = {
            k: sum(series(k))
            for k in [
                "n",
                "tail_attempts",
                "workers",
                "compressed",
                "restarts",
                "rejected",
                "abnormal",
                *[f"at_{t}" for t in TIMES],
            ]
        }
        a.update(
            {
                k: mean(series(k))
                for k in [
                    "seconds",
                    "wall",
                    "cpu_s",
                    "best_s",
                    "first_s",
                    "utilization",
                    "common_s",
                ]
            }
        )
        a.update(
            waste_m2=sum(series("WA")) / 1e6,
            minimum_gap=min(series("gap")),
            max_wall=max(series("wall")),
        )
        s[m] = a
    return s


def chart(root, rows, h, s):
    fig, (a, b) = plt.subplots(2, 1, figsize=(11.4, 7.7), height_ratios=[1.23, 1])
    fig.subplots_adjust(left=0.078, right=0.966, top=0.835, hspace=0.67, bottom=0.10)
    bgcolor = "#fafcfe"
    ink = "#19344c"
    fig.patch.set_facecolor(bgcolor)
    fig.text(
        0.075,
        0.937,
        "Sparrow    /    Điều phối thời gian trên 12 đầu vào",
        weight="bold",
        color=ink,
        fontsize=19,
    )
    fig.text(
        0.075,
        0.892,
        "Seed 2026    •    3 CPU logic mỗi tệp    •    Mốc mềm 90 giây    •    Giới hạn 120 giây",
        color="#536778",
        fontsize=11,
    )
    for axis in (a, b):
        axis.set_facecolor(bgcolor)
        axis.spines[:].set_visible(False)
        axis.tick_params(length=0, pad=7, labelcolor="#48637a")
        axis.grid(axis="y", color="#dae5ec")
        axis.yaxis.set_major_locator(MaxNLocator(integer=True, nbins=6))
    colors = ["#c72d3c", "#008559"]
    x = list(range(len(rows)))
    for i, m in enumerate("EF"):
        style = {"color": colors[i], "ls": ["-", "--"][i], "lw": [3.4, 2.2][i]}
        label = ["E · Điều phối Python", "F · Điều phối Rust"][i]
        a.plot(
            x,
            [r[m + "_n"] for r in rows],
            marker=["o", "D"][i],
            ms=[9, 5][i],
            label=f"{label}    {s[m]['n']} bộ",
            **style,
        )
        stamps = sorted({5, 120, *[t for hist in h[m] for t, n in hist if t >= 5]})
        b.step(
            stamps,
            [sum(at(hist, t) for hist in h[m]) for t in stamps],
            where="post",
            **style,
        )
    for i, r in enumerate(rows):
        if r["delta"]:
            a.text(
                i,
                max(r["E_n"], r["F_n"]) + 1.6,
                f"{r['delta']:+d}",
                color=colors[int(r["delta"] > 0)],
                weight="bold",
                fontsize=12,
                ha="center",
            )
    a.set_xticks(x, [r["input"][-3:] for r in rows])
    a.set_ylim(0, max(max(r["E_n"], r["F_n"]) for r in rows) + 6)
    a.set_ylabel("Số bộ hoàn chỉnh")
    a.set_xlabel("Ba chữ số cuối của tên tệp", labelpad=9)
    a.legend(
        ncol=2,
        frameon=False,
        loc="lower left",
        bbox_to_anchor=(0, 1.01),
        borderaxespad=0,
    )
    b.set_title(
        "Tổng số bộ đã lưu theo thời gian", loc="left", color=ink, weight="bold", pad=12
    )
    b.axvline(90, c="#778ea1", lw=1.1, ls=":")
    b.set_xlim(5, 120)
    b.set_xticks([5, 15, 30, 45, 60, 75, 90, 105, 120])
    b.set_xlabel("Thời gian mỗi tệp (giây), từ giây thứ 5", labelpad=8)
    b.set_ylabel("Tổng số bộ")
    fig.savefig(root / "comparison.png", dpi=150)
    plt.close(fig)


def markdown(root, rows, s, second):
    e, f = s["E"], s["F"]
    lines = [
        "# Sparrow · Điều phối thời gian bằng Rust",
        "",
        f"**{e['n']} → {f['n']} bộ**. F tăng ở {s['wins']} tệp, bằng ở {s['ties']} tệp và giảm ở {s['losses']} tệp.",
        "",
        "[Phát lại lịch tìm kiếm](benchmark.html) · [CSV](comparison.csv) · [12 nghiệm F](Output-F.zip)",
        "",
        "![Kết quả theo tệp và thời gian](comparison.png)",
        "",
        "| Chỉ số | E · Python | F · Rust |",
        "|---|---:|---:|",
    ]
    for label, key, fmt in [
        ("Tổng số bộ", "n", "d"),
        ("Dùng vải trung bình", "utilization", ".3%"),
        ("Vải thừa tổng (m²)", "waste_m2", ".3f"),
        ("Thời gian ngoài trung bình (s)", "wall", ".2f"),
        ("Thời gian ngoài tối đa (s)", "max_wall", ".2f"),
        ("Thời gian nội bộ trung bình (s)", "seconds", ".2f"),
        ("CPU trung bình (CPU·s)", "cpu_s", ".2f"),
        ("Thời gian đạt cùng số bộ (s)", "common_s", ".2f"),
        ("Lần đầu đạt mức cuối của mỗi bản (s)", "best_s", ".2f"),
        ("Khe hở nhỏ nhất (mm)", "minimum_gap", ".6f"),
        ("Lượt tìm kiếm", "workers", "d"),
        ("Lượt thử lại với khởi tạo gốc hoặc từ nghiệm cũ", "restarts", "d"),
        ("Lượt chuyển sang nén", "compressed", "d"),
        ("Lượt thử xếp phần dư", "tail_attempts", "d"),
        *[(f"Tổng số bộ ở giây {t}", f"at_{t}", "d") for t in TIMES],
    ]:
        lines.append(f"| {label} | {e[key]:{fmt}} | {f[key]:{fmt}} |")
    lines.extend(
        [
            "",
            "Thời gian đạt cùng số bộ dùng mức thấp hơn trong hai kết quả cuối trên từng tệp. Lấy thời điểm đầu tiên đạt hoặc vượt mức đó rồi tính trung bình 12 tệp. Khi một lượt kết thúc sớm, các mốc sau giữ nguyên số bộ cuối.",
            "",
            "## Theo đầu vào",
            "",
            "| Tệp | E | F | Δ | E (s) | F (s) | E dùng vải | F dùng vải | F đạt mức cuối (s) | Cách đạt |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
    )
    for r in rows:
        lines.append(
            f"| {r['input']} | {r['E_n']} | {r['F_n']} | {r['delta']:+d} | {r['E_wall']:.2f} | {r['F_wall']:.2f} | {r['E_utilization']:.2%} | {r['F_utilization']:.2%} | {r['F_best_s']:.2f} | {r['F_path']} |"
        )
    lines += ["", "## Những lần thay đổi số bộ so với E", ""]
    labels = {
        "repeat": "nhân một loại khối",
        "mixed": "ghép nhiều loại khối",
        "tail": "xếp phần dư",
        "tail-core-repeat": "nhân khối đã lấp chi tiết nhỏ",
        "tail-core-mixed": "ghép các khối có lấp chi tiết nhỏ",
    }
    for r in rows:
        if r["delta"]:
            path = r["F_path"]
            lines.append(
                f"- `{r['input']}` từ {r['E_n']} lên {r['F_n']} bộ. F đạt mức cuối ở giây {r['F_best_s']:.2f} bằng cách {labels.get(path, path)}.".replace(
                    " lên ", " xuống " if r["delta"] < 0 else " lên "
                )
            )
    if s["ties"] == len(rows):
        lines.append("Hai bản đạt cùng số bộ trên từng tệp.")
    same = read(root / "manifest.json")["shared_binaries_identical"]
    lines += [
        "",
        "## Cách điều phối và giới hạn phép đo",
        "",
        "- E là Adaptive Anytime với Tail Packing và hình học Rust, bộ điều phối Python. F chuyển vòng lặp điều phối, cấp vòng lặp, theo dõi tiến độ, lựa chọn tiến trình, chia CPU, chuyển sang nén và giám sát hạn cứng sang Rust. Python giữ kho hình học, ghép khối, xác minh nghiệm và ghi kết quả.",
        "- Lịch mới ưu tiên thử lại khối nhỏ khi đầu vào phức tạp. Mỗi tiến trình được đánh giá theo khoảng cách đến số bộ kế tiếp, tốc độ cải thiện, chi phí mỗi vòng và khả năng chia hết số bộ mục tiêu. Các lượt đang tiến gần mục tiêu có thêm thời gian nén. Sau 90 giây không khởi chạy thêm worker.",
        "- E dùng kết quả đã lưu. F chạy mới một lần trên 12 tệp tương ứng, seed gốc 2026, bốn nhóm chạy song song với ba CPU logic cố định mỗi tệp. Mỗi tệp tối đa 120 giây. Thời gian ngoài đo từ lúc gọi chương trình đến lúc thoát. Các mốc tăng số bộ dùng thời gian nội bộ. CPU·s cộng thời gian CPU của bộ điều phối, tiến trình hình học và worker.",
        "- Đã đối chiếu SHA-256 của dữ liệu, nhật ký và nghiệm E. "
        + (
            "Hai bản dùng đúng cùng tệp thực thi Sparrow và cùng thư viện hình học."
            if same
            else "Các tệp nhị phân đã được biên dịch lại."
        ),
        "- Đã kiểm tra 24 nghiệm cuối bằng `geometry.validate`"
        + (" và `giac_du_bo.geometry.check`" if second else "")
        + ". Đây là kiểm tra cục bộ. Các mốc được phát lại từ nghiệm hợp lệ đã lưu, không nội suy các thao tác di chuyển bên trong worker.",
        "- Cả chính sách và ngôn ngữ điều phối cùng thay đổi. Một lượt mỗi cấu hình chưa đủ tách tác động từng yếu tố hoặc kết luận trên các seed và đầu vào khác.",
    ]
    (root / "benchmark.md").write_text("\n".join(lines) + "\n")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--second", action="store_true")
    args = p.parse_args()
    root = args.root
    rows, cases, h = verify(root, args.second)
    s = summarize(rows)
    s["frames"] = sum(len(run["frames"]) for obj in cases for run in obj["runs"])
    save(root / "summary.json", s)
    chart(root, rows, h, s)
    markdown(root, rows, s, args.second)
    payload = json.dumps(
        {"cases": cases, "summary": s}, separators=(",", ":"), allow_nan=False
    ).replace("<", "\\u003c")
    page = Path("schedule_dashboard.html.in").read_text().replace("/*DATA*/", payload)
    (root / "benchmark.html").write_text(page)
    with ZipFile(root / "Output-F.zip", "w", ZIP_DEFLATED) as z:
        for r in rows:
            z.write(root / r["input"] / "F/result.json", r["input"] + ".json")
    print(json.dumps(s, indent=2))


if __name__ == "__main__":
    main()
