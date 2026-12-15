"""Recompute every published score from disk before plotting paired results."""

import csv, json, statistics as st, sys
from pathlib import Path
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import numpy as np
from geometry import validate
from solve import save

RED, BLUE, INK = "#d5313c", "#1263c2", "#162d46"


def writecsv(path, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)


def check_file(args):
    src, sol = args
    d = json.loads(src.read_text())
    return str(sol), validate(d, json.loads(sol.read_text()))


def collect(root):
    manifest = json.loads((root / "manifest.json").read_text())
    rows = []
    pairs = []
    modes = manifest["modes"]
    paths = [
        (Path("data/train") / f, root / Path(f).stem / m / "result.json")
        for f in manifest["files"]
        for m in modes
    ]
    if len(paths) > 100:
        import multiprocessing
        from solve import capacity

        with multiprocessing.get_context("spawn").Pool(min(6, capacity())) as pool:
            validated = dict(pool.map(check_file, paths, chunksize=10))
    else:
        validated = dict(map(check_file, paths))
    for file in sorted(manifest["files"]):
        d = json.loads((Path("data/train") / file).read_text())
        sub = {}
        events = {}
        for mode in modes:
            od = root / Path(file).stem / mode
            m = json.loads((od / "metrics.json").read_text())
            rec = json.loads((od / "verified.json").read_text())
            test = validated[str(od / "result.json")]
            assert all(rec[k] == m[k] == v for k, v in test.items())
            assert (
                m["input"] == file
                and m["mode"] == mode
                and m["scale"] == manifest["scale"]
            )
            assert rec["wall"] <= 120 and len(m["blocks"]) == 3
            events[mode] = m["events"]
            blocks = list(m["blocks"].values())
            row = dict(
                input=file,
                mode=mode,
                **test,
                wall=rec["wall"],
                cpu_s=m["cpu_s"],
                peak_mib=m["peak_mib"],
                block_s=m["block_s"],
                workers=m["workers"],
                seed=m["seed"],
                scale=m["scale"],
                pool=",".join(map(str, rec["pool"])),
                pieces=sum(p["quantity"] for p in d["pieces"]),
                vertices=sum(
                    len(p.get("vertices", [])) * p["quantity"] for p in d["pieces"]
                ),
                timeout=sum(b["status"] in ("deadline", "timeout") for b in blocks),
                errors=sum(b["status"] in ("error", "crash") for b in blocks),
                fallback=sum(b.get("source") != "solution" for b in blocks),
                rejects=len(m["rejected"]),
                block=m["choice"].get("k"),
                tail=m["choice"].get("tail"),
                alternate=m["choice"].get("alternate"),
                pitch=m["choice"].get("pitch"),
                **{
                    f"density_{k}": m["blocks"][str(k)].get("density")
                    for k in [1, 2, 3]
                },
            )
            rows.append(row)
            sub[mode] = row
        a, b = sub["A"], sub["D"]

        def hit(mode):
            return next((t for t, n in events[mode] if n >= a["n"]), None)

        pairs.append(
            dict(
                input=file,
                old=a["n"],
                new=b["n"],
                delta=b["n"] - a["n"],
                old_s=a["wall"],
                new_s=b["wall"],
                old_WA=a["WA"],
                new_WA=b["WA"],
                A_reach_A_s=hit("A"),
                D_reach_A_s=hit("D"),
            )
        )
    summary = {}
    for mode in modes:
        ss = [r for r in rows if r["mode"] == mode]

        def mean(key):
            return st.mean(r[key] for r in ss)

        summary[mode] = dict(
            files=len(ss),
            sets=sum(r["n"] for r in ss),
            avg_n=mean("n"),
            waste_m2=sum(r["WA"] for r in ss) / 1e6,
            utilization=100 * mean("utilization"),
            wall=mean("wall"),
            median=st.median(r["wall"] for r in ss),
            max_wall=max(r["wall"] for r in ss),
            block_s=mean("block_s"),
            cpu_s=mean("cpu_s"),
            peak_mib=max(r["peak_mib"] for r in ss),
            minimum_gap=min(
                (r["gap"] for r in ss if r["gap"] is not None), default=None
            ),
            **{
                k: sum(r[k] for r in ss)
                for k in ["timeout", "errors", "fallback", "rejects"]
            },
        )
    common = [
        r
        for r in pairs
        if r["D_reach_A_s"] is not None and r["A_reach_A_s"] is not None
    ]
    summary["paired"] = dict(
        wins=sum(r["delta"] > 0 for r in pairs),
        ties=sum(r["delta"] == 0 for r in pairs),
        losses=sum(r["delta"] < 0 for r in pairs),
        speedup=summary["A"]["wall"] / summary["D"]["wall"],
        saving_pct=100 * (1 - summary["D"]["wall"] / summary["A"]["wall"]),
        reached=len(common),
        **{
            m + "_reach_s": st.mean(r[m + "_reach_A_s"] for r in common)
            if common
            else None
            for m in "AD"
        },
    )
    writecsv(root / "metrics.csv", rows)
    writecsv(root / "pairs.csv", pairs)
    save(root / "summary.json", summary)
    print(json.dumps(summary, indent=2))
    return pairs, summary, manifest


def draw(root, pairs, s, meta, group=1):
    count = len(pairs)
    total = count
    if group > 1:
        avg = []
        for i in range(0, len(pairs), group):
            chunk = pairs[i : i + group]
            row = {
                k: st.mean(v[k] for v in chunk)
                for k in ("old", "new", "old_s", "new_s")
            }
            avg.append(dict(row, input=chunk[0]["input"]))
        pairs = avg
        count = len(pairs)
    dense = count > 50
    fig = plt.figure(figsize=(13, 8.3), facecolor="#f6f9fc")

    def label(x, y, txt, size, weight="normal", color=INK, **kw):
        fig.text(x, y, txt, fontsize=size, weight=weight, color=color, **kw)

    label(0.065, 0.941, "SPARROW    /    IT HACKATHON 2026", 11, "bold", "#397188")
    label(0.065, 0.876, "Số bộ hoàn chỉnh và thời gian xử lý", 23, "bold")
    scale = meta["scale"]
    budgets = " / ".join(f"{v * scale:g}".replace(".", ",") for v in [12, 18, 25])
    caption = "Ngân sách chuẩn" if scale == 1 else "Thử nghiệm rút ngắn"
    label(
        0.066,
        0.833,
        f"{total:,} đầu vào   •   {caption}  {budgets} giây/block   •   Seed {meta['seed']}   •   1 luồng/block".replace(
            "1,000", "1.000"
        ),
        11,
    )
    for x, c, t in [
        (0.066, RED, "●   A    Cũ dựng lại · tuần tự"),
        (0.388, BLUE, "◆   D    Mới · hình học + song song"),
    ]:
        label(x, 0.779, t, 12, "bold", c)
    if group > 1:
        label(0.738, 0.779, f"Trung bình mỗi {group} file", 11, "bold", "#397188")
    x = np.arange(count)
    axes = [
        fig.add_axes([0.084, 0.477, 0.87, 0.23]),
        fig.add_axes([0.084, 0.166, 0.87, 0.212]),
    ]
    for j, (ax, keys, title) in enumerate(
        zip(
            axes,
            [("old", "new"), ("old_s", "new_s")],
            ["Bộ hợp lệ", "Thời gian toàn trình (giây)"],
        )
    ):
        ax.set_facecolor("#f6f9fc")
        ax.set_title(title, loc="left", color=INK, fontweight="bold", size=13, pad=11)
        for i, (key, color) in enumerate(zip(keys, [RED, BLUE])):
            y = np.array([p[key] for p in pairs])
            ax.plot(
                x,
                y,
                c=color,
                lw=(0.7 if dense else [3.3, 2.1][i]),
                linestyle="-" if not i or dense else "--",
                marker=None if dense else ["o", "D"][i],
                markersize=[9, 4.6][i],
                alpha=0.76 if dense else 1,
            )
        ax.grid(axis="y", color="#d9e3ee", lw=0.9)
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=7, colors="#405873", labelsize=10)
        ticks = np.unique(np.linspace(0, count - 1, min(count, 12), dtype=int))
        ax.set_xticks(ticks, [pairs[t]["input"][4:10] for t in ticks] if j else [])
        ax.margins(x=0.018, y=0.16)
        ax.yaxis.set_major_locator(MaxNLocator(5, integer=not j and group == 1))
        if j:
            ax.set_ylim(bottom=0)
            ax.set_xlabel(
                "Mã đầu vào (6 chữ số cuối tên file)"
                if group == 1
                else "Mã đầu tiên của từng nhóm liên tiếp",
                color="#405873",
                labelpad=9,
            )
    q = s["paired"]
    label(
        0.065,
        0.047,
        f"Tổng số bộ    {s['A']['sets']:,} → {s['D']['sets']:,}      •      Tăng {q['wins']}   /   Bằng {q['ties']}   /   Giảm {q['losses']}      •      Thời gian TB    {s['A']['wall']:.2f} → {s['D']['wall']:.2f} giây".replace(
            ",", "_"
        )
        .replace(".", ",")
        .replace("_", "."),
        12 if total < 100 else 10.6,
        "bold",
    )
    name = "comparison" if group == 1 else "mean-" + str(group)
    fig.savefig(root / (name + ".png"), dpi=160)
    fig.savefig(root / (name + ".svg"))
    plt.close(fig)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    data = collect(root)
    draw(root, *data)
    if len(data[0]) >= 100:
        draw(root, *data, group=25)
