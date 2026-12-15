"""Revalidate both archived D and the Rust run before publishing comparisons."""

import argparse
import csv
import json
from pathlib import Path
from statistics import mean
from zipfile import ZIP_DEFLATED, ZipFile

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from geometry import validate
from rust_benchmark import digest, read
from solve import save

DROOT = Path("results/anytime")
COLORS = ("#cf3644", "#00835b")
TIMES = (30, 60, 90, 120)


def count_at(events, t):
    return max((n for s, n in events if s <= t), default=0)


def collect(root, second):
    if second:
        from giac_du_bo.geometry import Instance, check
    manifest = read(root / "manifest.json")
    base = read(DROOT / "manifest.json")
    assert all(base[k] == manifest[k] for k in ("files", "pools", "scale", "seed"))
    assert base["budgets"]["D"] == manifest["budgets"]["E"]
    original = read(DROOT / "checks.json")
    checks = {}
    rows = []
    histories = {"D": [], "E": []}
    for name in manifest["files"]:
        source = Path("data/train") / name
        d = read(source)
        row = {"input": source.stem}
        ref = original["D/" + name]
        assert digest(source) == ref["input_sha256"]
        for mode, folder in [("D", DROOT), ("E", root)]:
            p = folder / source.stem / mode
            m = read(p / "metrics.json")
            v = read(p / "verified.json")
            if mode == "D":
                cpus = v["pool"]
            else:
                assert v["pool"] == cpus and v["rc"] == 0 and v["wall"] < m["hard"]
                assert m["backend"] == "rust"
            assert [m["soft"], m["hard"]] == manifest["budgets"]["E"]
            file = p / "result.json"
            out = read(file)
            score = validate(d, out)
            assert set(out) == {"placements"}
            assert (
                score["n"] == m["n"] == v["n"] == m["events"][-1][1] > 0
                and score["gap"] >= 1 - 1e-6
            )
            assert digest(file) == (ref if mode == "D" else v)["sha256"]
            assert abs(m["WA"] - score["WA"]) < 1e-4 and m["input"] == name
            rec = dict(
                **score,
                sha256=digest(file),
                input_sha256=digest(source),
                placements=len(out["placements"]),
            )
            if second:
                c = check(Instance.read(d), out)
                assert (
                    c["valid"]
                    and c["n"] == score["n"]
                    and abs(c["WA"] - score["WA"]) < 0.01
                )
                rec["second_checker"] = c
            checks[mode + "/" + name] = rec
            valid = [
                e
                for e in map(json.loads, (p / "events.jsonl").read_text().splitlines())
                if e["action"] == "validated"
            ]
            gains = [e for e in valid if e["gain"]]
            assert valid[-1]["n"] == gains[-1]["n"] == score["n"]
            hist = m["events"]
            histories[mode].append(hist)
            stats = dict(
                **score,
                seconds=m["seconds"],
                external_s=v.get("wall"),
                cpu_s=m["cpu_s"],
                first_s=hist[0][0],
                best_s=hist[-1][0],
                length_mm=m["length"],
                first_best_path=gains[-1]["reason"],
                final_path=valid[-1]["reason"],
                tail_attempts=m["tail_attempts"],
                tail_gains=sum(e["reason"] == "tail" for e in gains),
                core_gains=sum(e["reason"].startswith("tail-core") for e in gains),
                rejected=len(m["rejected"]),
            )
            stats.update({f"at_{t}": count_at(hist, t) for t in TIMES})
            row.update({mode + "_" + k: val for k, val in stats.items()})
            if mode == "E":
                for key in [
                    "pitch_calls",
                    "packing_calls",
                    "completed_trials",
                    "completed_cores",
                    "repair_attempts",
                    "probes",
                ]:
                    row[key] = m["native_stats"].get(key, 0)
        row["delta"] = row["E_n"] - row["D_n"]
        same = min(row["D_n"], row["E_n"])
        row["common_n"] = same
        for mode in "DE":
            row[mode + "_common_s"] = next(
                t for t, n in histories[mode][-1] if n >= same
            )
        rows.append(row)
    save(root / ("checks.json" if second else "project-check.json"), checks)
    with (root / "comparison.csv").open("w") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    return rows, histories


def aggregate(rows):
    summary = {}
    for mode in "DE":

        def vals(k, mode=mode):
            return [r[mode + "_" + k] for r in rows]

        a = {
            k: sum(vals(k))
            for k in ["n", "tail_attempts", "tail_gains", "core_gains", "rejected"]
            + [f"at_{t}" for t in TIMES]
        }
        a.update(
            {
                k: mean(vals(k))
                for k in [
                    "seconds",
                    "cpu_s",
                    "first_s",
                    "best_s",
                    "utilization",
                    "common_s",
                ]
            }
        )
        a.update(
            gap=min(vals("gap")),
            waste_m2=sum(vals("WA")) / 1e6,
            max_s=max(vals("seconds")),
            external_max=max(x for x in vals("external_s") if x),
            external_missing=vals("external_s").count(None),
            core_best=sum(x.startswith("tail-core") for x in vals("first_best_path")),
            core_final=sum(x.startswith("tail-core") for x in vals("final_path")),
        )
        summary[mode] = a
    summary.update(
        wins=sum(r["delta"] > 0 for r in rows),
        ties=sum(r["delta"] == 0 for r in rows),
        losses=sum(r["delta"] < 0 for r in rows),
    )
    for k in [
        "completed_cores",
        "completed_trials",
        "packing_calls",
        "repair_attempts",
        "pitch_calls",
        "probes",
    ]:
        summary[k] = sum(r[k] for r in rows)
    return summary


def plot(root, rows, histories, s):
    fig, axes = plt.subplots(2, 1, figsize=(12, 8.1), height_ratios=[1.35, 1])
    fig.subplots_adjust(left=0.071, right=0.97, top=0.846, hspace=0.54, bottom=0.103)
    fig.patch.set_facecolor("#fafbfd")
    fig.text(
        0.07,
        0.939,
        "Sparrow   /   Số bộ hoàn chỉnh trên 12 đầu vào",
        fontsize=19,
        weight="bold",
        color="#112941",
    )
    fig.text(
        0.07,
        0.893,
        "Seed 2026     •     3 CPU mỗi tệp     •     Mốc mềm 90 s     •     Giới hạn 120 s",
        color="#455b72",
        fontsize=11,
    )
    for ax in axes:
        ax.set_facecolor("#fafbfd")
        ax.spines[:].set_visible(False)
        ax.grid(axis="y", color="#d9e1ec")
        ax.tick_params(length=0, pad=7, labelcolor="#42576d")
    ax, counts = axes
    x = list(range(len(rows)))
    for i, m in enumerate("DE"):
        style = {"color": COLORS[i], "lw": [3.8, 2][i], "ls": ["-", "--"][i]}
        ax.plot(
            x,
            [r[m + "_n"] for r in rows],
            label=f"{m}   {'Adaptive Anytime' if i == 0 else 'Rust + Tail Packing'}   ·   {s[m]['n']} bộ",
            marker=["o", "D"][i],
            ms=[9, 5][i],
            **style,
        )
        ts = sorted({5, 120, *[t for h in histories[m] for t, _ in h if t >= 5]})
        counts.step(
            ts,
            [sum(count_at(h, t) for h in histories[m]) for t in ts],
            where="post",
            **style,
        )
    ax.set_xticks(x, [r["input"][-3:] for r in rows])
    ax.set_xlabel("Ba chữ số cuối của tên tệp", labelpad=8)
    ax.set_ylabel("Bộ / tệp")
    ax.set_ylim(0, max(max(r["D_n"], r["E_n"]) for r in rows) + 6)
    ax.legend(
        loc="lower left",
        frameon=False,
        ncol=2,
        bbox_to_anchor=(0, 1.01),
        borderaxespad=0,
    )
    for j, r in enumerate(rows):
        if r["delta"]:
            ax.text(
                j,
                max(r["D_n"], r["E_n"]) + 1.8,
                f"{r['delta']:+d}",
                ha="center",
                color=COLORS[int(r["delta"] > 0)],
                weight="bold",
            )
    counts.set_title(
        "Tổng số bộ đã lưu theo thời gian",
        loc="left",
        weight="bold",
        color="#112941",
        pad=10,
    )
    counts.set_xlim(5, 120)
    counts.set_xticks([5, 15, 30, 45, 60, 75, 90, 105, 120])
    counts.axvline(90, c="#96a3b6", lw=1, ls=":")
    counts.set_xlabel("Thời gian mỗi tệp (giây), từ giây thứ 5", labelpad=8)
    counts.set_ylabel("Tổng số bộ")
    fig.savefig(root / "comparison.png", dpi=160)
    plt.close(fig)


def report(root, rows, s, second):
    d, e = s["D"], s["E"]
    lines = [
        "# Sparrow · Adaptive Anytime D và Rust Tail Packing E",
        "",
        f"**{d['n']} → {e['n']} bộ**. E tăng trên {s['wins']} tệp, bằng trên {s['ties']} tệp và giảm trên {s['losses']} tệp.",
        "",
        "![Số bộ theo tệp và thời gian](comparison.png)",
        "",
        "| Chỉ số | D đã lưu | E chạy mới |",
        "|---|---:|---:|",
    ]
    for label, key, fmt in [
        ("Số bộ cuối", "n", "d"),
        ("Sử dụng vải trung bình", "utilization", ".3%"),
        ("Diện tích thừa tổng (m²)", "waste_m2", ".3f"),
        ("Thời gian trung bình (s)", "seconds", ".2f"),
        ("Thời gian lớn nhất (s)", "max_s", ".2f"),
        ("CPU trung bình (CPU·s)", "cpu_s", ".2f"),
        ("Đạt cùng số bộ (s)", "common_s", ".2f"),
        ("Đạt số bộ cuối của từng bản (s)", "best_s", ".2f"),
        ("Khe hở nhỏ nhất (mm)", "gap", ".6f"),
        *[(f"Số bộ ở giây {t}", f"at_{t}", "d") for t in TIMES],
    ]:
        lines.append(f"| {label} | {d[key]:{fmt}} | {e[key]:{fmt}} |")
    lines += [
        "",
        "Để đo thời gian đạt cùng số bộ, mỗi tệp dùng mức thấp hơn trong hai kết quả cuối. Lấy thời điểm đầu tiên đạt hoặc vượt mức đó, rồi tính trung bình 12 tệp. Các mốc sau khi dừng giữ nguyên nghiệm cuối.",
        "",
        "| Đầu vào | D | E | Δ | D (s) | E (s) | D dùng vải | E dùng vải | E lần đầu đạt mức cuối (s) | Phương pháp lúc đó |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['input']} | {r['D_n']} | {r['E_n']} | {r['delta']:+d} | {r['D_seconds']:.2f} | {r['E_seconds']:.2f} | {r['D_utilization']:.2%} | {r['E_utilization']:.2%} | {r['E_best_s']:.2f} | {r['E_first_best_path']} |"
        )
    lines += [
        "",
        "## Tail Packing",
        "",
        f"- E đã lấp đủ các chi tiết hoãn lại trong {s['completed_cores']} lượt xếp khối. Có {e['core_gains']} lần tăng số bộ dùng các khối này, tính cả lần đầu tìm được nghiệm. Trên {e['core_best']}/12 tệp, lần đầu đạt mức cuối có dùng khối này. Nghiệm cuối sau tối ưu chiều dài có dùng khối này ở {e['core_final']}/12 tệp.",
        f"- Xếp trực tiếp phần dư tạo {e['tail_gains']} lần tăng số bộ trong {e['tail_attempts']} lượt của E. D có {d['tail_gains']} lần tăng trong {d['tail_attempts']} lượt. E đã thử ghép khối rồi xếp lại chi tiết vượt mép {s['repair_attempts']} lần.",
        "- `repeat` nhân khối, `mixed` ghép nhiều khối, tiền tố `tail-core-` đánh dấu khối có lấp chỗ trống. `tail` là xếp trực tiếp phần dư. Số lần tăng trong một lượt không đo được đóng góp riêng của từng thay đổi vào chênh lệch D và E.",
        "",
        "## Điều kiện đo và kiểm tra",
        "",
        "- Một lượt mỗi cấu hình trên cùng 12 tệp, seed gốc 2026, 4 nhóm chạy song song, mỗi nhóm 3 CPU logic cố định. Mốc mềm 90 s và giới hạn 120 s mỗi tệp. D dùng nghiệm và nhật ký đã lưu của Adaptive Anytime. Tệp đầu vào và nghiệm D đã đối chiếu SHA-256. Chưa đo độ dao động qua nhiều seed.",
        f"- Cả hai cột thời gian dùng đồng hồ nội bộ của bộ điều phối. D thiếu đồng hồ ngoài ở {d['external_missing']} tệp. Thời gian ngoài lớn nhất của E là {e['external_max']:.3f} s. CPU·s cộng thời gian xử lý của bộ điều phối và các tiến trình con.",
        "- Đã kiểm tra lại đủ 24 nghiệm bằng `geometry.validate`"
        + (" và `giac_du_bo.geometry.check`." if second else ".")
        + " Đây là kiểm tra cục bộ. Mỗi bộ phải đủ đúng số lượng, các mảnh giữ hình dạng, nằm trong tấm và cách nhau ít nhất 1 mm với dung sai 10⁻⁶ mm.",
        "- GEOS kiểm tra khoảng cách liên tục sau bước dò lưới. Lưới có thể bỏ sót vị trí hẹp. Kết quả là nghiệm tìm được trong giới hạn thời gian.",
    ]
    first = Path("results/rust-tail")
    if root.resolve() != first.resolve() and (first / "summary.json").exists():
        v = read(first / "summary.json")["E"]
        lines.extend(
            [
                "",
                "## Ảnh hưởng của lịch tìm kiếm",
                "",
                f"Lần thử đầu đạt {v['n']} bộ với {v['seconds']:.2f} s/tệp. Lượt cuối đạt {e['n']} bộ với {e['seconds']:.2f} s/tệp. Lượt cuối giới hạn nhánh hoãn chi tiết nhỏ ở khối 2 bộ trên các đầu vào phức tạp và ưu tiên thử lại khối đủ thành phần. Mỗi lượt được đo độc lập từ đầu. Chênh lệch bao gồm cả dao động do thời điểm ngắt từng tiến trình.",
                "",
            ]
        )
        for r in rows:
            name = r["input"]
            t = read(first / name / "E/metrics.json")
            if t["n"] != r["E_n"] or r["delta"]:
                lines.append(
                    f"- `{name}` đạt {r['D_n']} bộ ở D, {t['n']} bộ ở lần thử và {r['E_n']} bộ ở E cuối. E lần đầu đạt mức này ở giây {r['E_best_s']:.2f} qua `{r['E_first_best_path']}`."
                )
                if r["delta"] < 0:
                    for path, m in [(DROOT, "D"), (root, "E")]:
                        jobs = read(path / name / m / "metrics.json")["blocks"].values()
                        desc = ", ".join(
                            f"k={j['k']} với {j['iters']} vòng"
                            for j in jobs
                            if j["init"] == "original"
                        )
                        lines.append(
                            f"  - Lượt thử lại với đủ chi tiết theo khởi tạo gốc của {m} gồm {desc or '0 khối'}."
                        )
    if (root / "pitch.csv").is_file():
        with (root / "pitch.csv").open() as f:
            records = list(csv.DictReader(f))
        n = sum(int(x["pairs"]) for x in records)
        a, b = [sum(float(x[m + "_ms"]) for x in records) / n for m in "DE"]
        err = max(float(x["max_error_mm"]) for x in records)
        s["pitch"] = {"total": n, "D_ms": a, "E_ms": b, "ratio": a / b, "error_mm": err}
        lines += [
            "",
            "## Đo riêng khoảng dịch giữa hai khối",
            "",
            f"Trên {n // 4} cặp khối lấy từ D, đo 4 vòng luân phiên thứ tự trên một CPU. Trung bình {a:.3f} ms/cặp với Python và {b:.3f} ms/cặp với Rust, nhanh gấp {a / b:.2f} lần. Sai lệch tối đa {err:.9g} mm. Đã tính chi phí chuyển dữ liệu qua giao diện Python và Rust. Tỉ lệ này chỉ áp dụng cho bước tính khoảng dịch.",
        ]
    (root / "benchmark.md").write_text("\n".join(lines) + "\n")
    save(root / "summary.json", s)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--second", action="store_true")
    a = p.parse_args()
    rows, h = collect(a.root, a.second)
    s = aggregate(rows)
    plot(a.root, rows, h, s)
    report(a.root, rows, s, a.second)
    with ZipFile(a.root / "Output-E.zip", "w", ZIP_DEFLATED) as z:
        for row in rows:
            z.write(a.root / row["input"] / "E/result.json", row["input"] + ".json")
    print(json.dumps(s, indent=2))


if __name__ == "__main__":
    main()
