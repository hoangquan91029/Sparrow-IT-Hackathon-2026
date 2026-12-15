"""Summarise paired complete runs, using solver monotonic wall time for all four modes."""

import argparse, csv, json, statistics, itertools
from pathlib import Path
from collections import Counter
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
from check_outputs import read, directory, digest

MODES = "ABCD"
LABELS = ["Tuần tự", "Hình học + song song", "Anytime 90 s", "Anytime 90 / 120 s"]
COLORS = ["#d43142", "#d88913", "#7456c5", "#087e67"]


def num(v, k=2):
    return f"{v:.{k}f}".replace(".", ",")


def csvwrite(p, rows):
    with p.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def at(events, sec):
    return max((n for t, n in events if t <= sec), default=0)


def metrics(root, files, checks):
    records = []
    paths = {}
    for name in files:
        for m in MODES:
            folder = directory(root, Path(name).stem, m)
            a = read(folder / "metrics.json")
            b = read(folder / "verified.json")
            check = checks[m + "/" + name]
            assert (
                check["sha256"] == digest(folder / "result.json")
                and check["second_checker"]["valid"]
            )
            assert check["n"] == a["n"] == b["n"] and a["input"] == name
            times = a["events"]
            assert all(t <= u and n < k for (t, n), (u, k) in zip(times, times[1:]))
            assert times[-1][0] <= a["seconds"]
            paths[name, m] = times
            status = Counter(job["status"] for job in a["blocks"].values())
            deadline = a.get("hard", a.get("limit", 120))
            row = dict(
                input=name,
                mode=m,
                sets=a["n"],
                utilization_pct=100 * a["utilization"],
                waste_m2=a["WA"] / 1e6,
                wall_s=a["seconds"],
                cpu_s=a["cpu_s"],
                first_valid_s=times[0][0],
                best_count_s=times[-1][0],
                initial_sets=times[0][1],
                min_gap_mm=a["gap"],
                placements=check["placements"],
                worker_crash=status["crash"],
                worker_timeout=status["timeout"],
                worker_error=status["error"],
                rejected=len(a["rejected"]),
                invalid=int(not check["second_checker"]["valid"]),
                global_timeout=int(
                    a["seconds"] >= deadline
                    or (b["wall"] is not None and b["wall"] >= deadline)
                    or (folder / "fallback.json").exists()
                ),
                hard_s=deadline,
                external_wall_s=b["wall"],
                recovered=int(b.get("recovered", False)),
                stop_reason=a.get("reason", "legacy"),
                sha256=check["sha256"],
            )
            for sec in (30, 60, 90):
                row[f"sets_at_{sec}s"] = at(times, sec)
                row[f"gain_after_{sec}s"] = a["n"] - at(times, sec)
            records.append(row)
    return records, paths


def summarize(rows):
    totals = {}
    for m in MODES:
        group = [r for r in rows if r["mode"] == m]

        def values(k):
            return [r[k] for r in group]

        total = {
            k: sum(values(k))
            for k in (
                "sets",
                "waste_m2",
                "worker_crash",
                "worker_timeout",
                "worker_error",
                "rejected",
                "global_timeout",
                "invalid",
                "recovered",
                "placements",
                "cpu_s",
                "wall_s",
                "gain_after_30s",
                "gain_after_60s",
                "gain_after_90s",
                "sets_at_30s",
                "sets_at_60s",
                "sets_at_90s",
            )
        }
        total.update(
            {
                "mean_" + k: statistics.mean(values(k))
                for k in (
                    "wall_s",
                    "cpu_s",
                    "first_valid_s",
                    "best_count_s",
                    "utilization_pct",
                )
            }
        )
        total.update(
            p95_s=float(np.percentile(values("wall_s"), 95)),
            max_s=max(values("wall_s")),
            min_gap_mm=min(values("min_gap_mm")),
            files=len(group),
        )
        totals[m] = total
    return totals


def pairs(files, rows):
    index = {(r["input"], r["mode"]): r for r in rows}
    result = []
    for name in files:
        obj = dict(input=name)
        for m in MODES:
            obj[m] = index[name, m]["sets"]
        for m in "ABC":
            obj["D_minus_" + m] = obj["D"] - obj[m]
        for m in MODES:
            obj[m + "_wall_s"] = index[name, m]["wall_s"]
        result.append(obj)
    return result


def compare(pair_rows):
    result = []
    for a, b in itertools.combinations(MODES, 2):
        diff = [r[b] - r[a] for r in pair_rows]
        result.append(
            dict(
                pair=b + "−" + a,
                delta=sum(diff),
                wins=sum(v > 0 for v in diff),
                ties=diff.count(0),
                losses=sum(v < 0 for v in diff),
            )
        )
    return result


def chart(out, files, pair_rows, paths, summary):
    fg = "#122e44"
    plt.rcParams.update(
        {
            "font.size": 10,
            "text.color": fg,
            "axes.labelcolor": fg,
            "xtick.color": "#405e70",
            "ytick.color": "#405e70",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.edgecolor": "#bdccd5",
        }
    )
    fig, axes = plt.subplots(
        3, 1, figsize=(12.2, 10.4), gridspec_kw={"height_ratios": [1.04, 1, 1]}
    )
    fig.subplots_adjust(left=0.08, right=0.96, top=0.83, bottom=0.075, hspace=0.52)
    fig.text(
        0.052,
        0.949,
        "Sparrow   /   Chất lượng và thời gian",
        fontsize=21,
        weight="bold",
    )
    fig.text(
        0.052,
        0.916,
        f"{len(files)} tệp theo độ phức tạp tăng dần   •   Ngân sách chuẩn   •   IT Hackathon 2026",
        color="#597386",
        fontsize=11,
    )
    for ax, title in zip(
        axes,
        [
            "Tổng số bộ đã xác nhận theo thời gian",
            "Số bộ tăng hoặc giảm trên từng tệp so với B",
            "Thời gian chạy trên từng tệp (giây)",
        ],
    ):
        ax.set_title(title, loc="left", weight="bold", fontsize=12, pad=11)
        ax.grid(True, axis="y", color="#e2e9ee")
        ax.set_axisbelow(True)
        ax.tick_params(length=0, pad=7)
    lo = min(summary[m]["sets_at_30s"] for m in MODES)
    hi = max(summary[m]["sets"] for m in MODES)
    for j, m in enumerate(MODES):
        ts = sorted({0.0, 120.0} | {t for key in files for t, n in paths[key, m]})
        ys = [sum(at(paths[key, m], t) for key in files) for t in ts]
        style = dict(color=COLORS[j], lw=2.1, ls=["-", "--", ":", "-"][j])
        axes[0].step(
            ts,
            ys,
            where="post",
            **style,
            label=f"{m}   {LABELS[j]}   ·   {summary[m]['sets']} bộ",
        )
        markers = dict(marker="os^D"[j], ms=6.8 - j * 0.8, mfc="white", mew=1.55)
        axes[1].plot([r[m] - r["B"] for r in pair_rows], **style, **markers)
        axes[2].plot([r[m + "_wall_s"] for r in pair_rows], **style, **markers)
    fig.legend(
        ncol=4,
        loc="upper left",
        bbox_to_anchor=(0.043, 0.904),
        frameon=False,
        fontsize=10,
        columnspacing=1.85,
    )
    axes[0].set_xlim(0, 120)
    axes[0].set_xticks(range(0, 121, 15), [str(t) + " s" for t in range(0, 121, 15)])
    axes[0].set_ylim(max(0, lo - 4), hi + 2)
    axes[0].yaxis.set_major_locator(MaxNLocator(integer=True, nbins=6))
    for t in (30, 60, 90):
        axes[0].axvline(t, color="#a8bac3", lw=0.85, ls="--", zorder=0)
    axes[1].yaxis.set_major_locator(MaxNLocator(integer=True, nbins=5))
    axes[1].margins(y=0.2)
    axes[2].set_ylim(0, 126)
    axes[2].set_yticks(range(0, 121, 30))
    for ax in axes[1:]:
        ax.set_xticks(range(len(files)), [Path(f).stem[4:] for f in files])
    fig.text(
        0.079,
        0.018,
        "Đồ thị đầu phóng to vùng gần kết quả cuối. Khi một lượt dừng, số bộ được giữ nguyên đến giây 120.",
        color="#536f84",
        fontsize=10,
    )
    fig.savefig(out / "comparison.png", dpi=155)
    plt.close(fig)


def table(headers, lines):
    return "\n".join(
        ["| " + " | ".join(headers) + " |", "|" + "".join("---|" for _ in headers)]
        + ["| " + " | ".join(map(str, row)) + " |" for row in lines]
    )


def report(out, summary, comparisons, by_file, rows):
    a, b, c, d = summary.values()
    v = next(z for z in comparisons if z["pair"] == "D−B")
    late = [r for r in rows if r["mode"] == "D" and r["gain_after_90s"]]
    late_files = (
        ", ".join(
            r["input"][:-5]
            + " (+"
            + str(r["gain_after_90s"])
            + " bộ, "
            + num(r["best_count_s"])
            + " s)"
            for r in late
        )
        or "không có"
    )
    parts = [
        "# Sparrow · Benchmark Adaptive Anytime",
        f"**{len(by_file)} tệp, {len(rows)} output đã kiểm tra.** D đạt {d['sets']} bộ, chênh {v['delta']:+d} so với B. D tăng trên {v['wins']} tệp, bằng trên {v['ties']} và giảm trên {v['losses']}. Thời gian trung bình của D gấp {num(d['mean_wall_s'] / b['mean_wall_s'])} lần B.",
        "## Kết quả chính",
        table(
            [
                "Cấu hình",
                "Bộ",
                "Dùng vải",
                "Thừa (m²)",
                "TB (s)",
                "P95 (s)",
                "Max (s)",
                "Hợp lệ đầu (s)",
                "Đạt số bộ cuối (s)",
            ],
            [
                [
                    m + " · " + label,
                    s["sets"],
                    num(s["mean_utilization_pct"]) + "%",
                    num(s["waste_m2"], 3),
                    num(s["mean_wall_s"]),
                    num(s["p95_s"]),
                    num(s["max_s"]),
                    num(s["mean_first_valid_s"]),
                    num(s["mean_best_count_s"]),
                ]
                for (m, s), label in zip(summary.items(), LABELS)
            ],
        ),
        "![Biểu đồ so sánh](comparison.png)",
        "## Khi nào có thêm bộ?",
        table(
            [
                "Bản",
                "30 s",
                "60 s",
                "90 s",
                "Cuối",
                "Thêm sau 30 s",
                "Thêm sau 60 s",
                "Thêm sau 90 s",
            ],
            [
                [m]
                + [
                    s[k]
                    for k in (
                        "sets_at_30s",
                        "sets_at_60s",
                        "sets_at_90s",
                        "sets",
                        "gain_after_30s",
                        "gain_after_60s",
                        "gain_after_90s",
                    )
                ]
                for m, s in summary.items()
            ],
        ),
        "Mỗi cột “thêm sau” lấy số bộ cuối trừ số đã lưu ở mốc tương ứng trên từng tệp rồi cộng lại. Các khoảng này chồng lấn nhau. Không cộng ba cột. Kết quả được giữ nguyên sau khi dừng.",
        f"D có thêm {d['gain_after_90s']} bộ trong phần thời gian sau 90 giây. Các tệp tăng ở giai đoạn này gồm {late_files}. Chênh lệch D và C còn chịu ảnh hưởng của quỹ đạo tìm kiếm khác nhau.",
        "## Từng tệp",
        table(
            ["Tệp", "A", "B", "C", "D", "D − B", "D (s)"],
            [
                [
                    z["input"][:-5],
                    z["A"],
                    z["B"],
                    z["C"],
                    z["D"],
                    f"{z['D_minus_B']:+d}",
                    num(z["D_wall_s"]),
                ]
                for z in by_file
            ],
        ),
        table(
            ["So sánh", "Chênh bộ", "Tăng", "Bằng", "Giảm"],
            [list(z.values()) for z in comparisons],
        ),
        "## Tài nguyên và tính hợp lệ",
        table(
            [
                "Bản",
                "Tổng wall (s)",
                "CPU TB (s)",
                "Tổng CPU (s)",
                "Gap min (mm)",
                "Worker lỗi",
                "Worker quá giờ",
                "Quá hạn chung",
                "Sai hình học",
            ],
            [
                [
                    m,
                    num(s["wall_s"]),
                    num(s["mean_cpu_s"]),
                    num(s["cpu_s"]),
                    num(s["min_gap_mm"], 6),
                    s["worker_crash"] + s["worker_error"],
                    s["worker_timeout"],
                    s["global_timeout"],
                    s["invalid"],
                ]
                for m, s in summary.items()
            ],
        ),
        "Hai bộ kiểm tra cục bộ kiểm lại số mảnh, phép biến đổi cứng, biên vải và khe hở tối thiểu 1 mm. Chưa chấm bằng hệ thống chính thức của ban tổ chức. Xem [mã băm và kết quả kiểm tra](checks.json).",
        "## Cách đo và giới hạn",
        "- A dùng bản tuần tự dựng lại. B dùng bản hình học song song (cờ D của chương trình cũ). A và B giữ ngân sách block 12/18/25 giây. C có hạn cứng 90 giây. D có mốc mềm 90 và hạn cứng 120 giây cho cả pipeline.\n- Cùng seed 2026, cùng 12 tệp phân tầng theo độ phức tạp hình học, 4 nhóm CPU gồm 3 CPU logic mỗi nhóm. Mỗi cặp tệp và cấu hình chạy một lần. Thời gian thực và lịch CPU có thể làm thay đổi kết quả giữa các lần chạy.\n- Wall là thời gian đồng hồ đơn điệu từ khi bắt đầu chương trình giải đến lúc có kết quả, gồm khởi tạo và ghi checkpoint. Tổng wall là tổng từng lượt, các lượt có chạy song song. CPU gồm thời gian CPU của tiến trình giải và worker. Đại lượng này không bao gồm bộ kiểm tra chạy lại sau benchmark.\n- Những lượt có recovered = 1 đã ghi đầy đủ sự kiện kết thúc và metrics. Nhật ký ngoài thiếu thời gian và mã thoát của các lượt đó. Trường external_wall_s của các lượt đó được để trống. Bảng sử dụng wall_s nội bộ thống nhất cho cả bốn cấu hình.\n- P95 nội suy tuyến tính. Thời gian hợp lệ đầu tiên tính từ lúc bắt đầu đến khi lưu nghiệm có ít nhất một bộ. Thời gian đạt số bộ cuối là lần đầu lưu được số bộ cao nhất, không tính các lần chỉ giảm chiều dài.\n- Tỉ lệ sử dụng vải là trung bình trên các tấm cùng kích thước. Với cùng đầu vào và số bộ, giảm chiều dài chỉ giúp phần dư liền mạch hơn. Mẫu 12 tệp chưa đủ để kết luận về mốc 17.943 bộ trên 1.000 tệp.",
        "[Dữ liệu từng lượt](metrics.csv) · [So sánh theo tệp](pairs.csv) · [Lịch sử tăng bộ](milestones.csv) · [Tổng hợp JSON](summary.json)",
    ]
    issues = [
        r["mode"] + " / " + r["input"]
        for r in rows
        if r["worker_timeout"] or r["worker_crash"] or r["worker_error"]
    ]
    if issues:
        parts.insert(
            -3,
            "Các lượt có worker gặp lỗi hoặc quá giờ gồm "
            + ", ".join(issues)
            + ". Kết quả cuối của các lượt này vẫn qua kiểm tra.",
        )
    (out / "benchmark.md").write_text("\n\n".join(parts) + "\n")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--preview", type=Path)
    a = p.parse_args()
    root = a.root
    out = a.preview or root
    out.mkdir(exist_ok=True, parents=True)
    checks = read(root / ("checks-partial.json" if a.preview else "checks.json"))
    files = read(root / "manifest.json")["files"]
    if a.preview:
        files = [f for f in files if all(m + "/" + f in checks for m in MODES)]
    assert files and (a.preview or len(checks) == 4 * len(files))
    rows, paths = metrics(root, files, checks)
    summary = summarize(rows)
    pairs_data = pairs(files, rows)
    comparisons = compare(pairs_data)
    csvwrite(out / "metrics.csv", rows)
    csvwrite(out / "pairs.csv", pairs_data)
    csvwrite(out / "summary.csv", [dict(mode=m, **s) for m, s in summary.items()])
    csvwrite(
        out / "milestones.csv",
        [
            dict(input=f, mode=m, elapsed_s=t, sets=n)
            for (f, m), events in paths.items()
            for t, n in events
        ],
    )
    (out / "summary.json").write_text(
        json.dumps(
            dict(summary=summary, comparisons=comparisons), indent=2, ensure_ascii=False
        )
    )
    chart(out, files, pairs_data, paths, summary)
    report(out, summary, comparisons, pairs_data, rows)
    print(
        out,
        len(rows),
        "runs",
        [(m, s["sets"], s["mean_wall_s"]) for m, s in summary.items()],
    )


if __name__ == "__main__":
    main()
