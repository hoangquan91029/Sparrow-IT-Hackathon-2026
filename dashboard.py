from pathlib import Path
import csv, json


def build():
    runs = []
    layouts = {}
    for name, title, note in [
        (
            "standard",
            "12 file · Chuẩn",
            "Ngân sách 12 / 18 / 25 giây cho ba block. Chọn một điểm hoặc mã đầu vào để đối chiếu sơ đồ bên dưới.",
        ),
        (
            "train1000",
            "1.000 file · Rút ngắn",
            "Chỉ 24 / 36 / 50 mili giây tìm kiếm cho mỗi block, dùng lại tiến trình Python. Kéo thanh trượt để xem từng đoạn.",
        ),
        (
            "ablation",
            "12 file · 5% ngân sách",
            "Ngân sách 0,60 / 0,90 / 1,25 giây mỗi block. Xem đủ bốn cấu hình A/B/C/D trong báo cáo.",
        ),
    ]:
        root = Path("results") / name
        if not (root / "summary.json").exists():
            continue
        summary = json.loads((root / "summary.json").read_text())
        rows = []
        with (root / "pairs.csv").open(encoding="utf-8-sig") as f:
            for p in csv.DictReader(f):
                k = p["input"][4:10]
                rows.append(
                    [
                        k,
                        int(p["old"]),
                        int(p["new"]),
                        float(p["old_s"]),
                        float(p["new_s"]),
                        float(p["old_WA"]) / 1e6,
                        float(p["new_WA"]) / 1e6,
                    ]
                )
                if name == "standard":
                    layouts[k] = []
                    for mode in "AD":
                        pieces = json.loads(
                            (root / ("set_" + k) / mode / "result.json").read_text()
                        )["placements"]
                        layouts[k].append(
                            [
                                [
                                    z["set_id"],
                                    [round(c, 2) for v in z["vertices"] for c in v],
                                ]
                                for z in pieces
                            ]
                        )
        runs.append(dict(name=title, note=note, s=summary, rows=rows))
    src = Path("dashboard.html.in").read_text()
    Path("results/compare.html").write_text(
        src.replace("__DATA__", json.dumps(runs)).replace(
            "__LAYOUTS__", json.dumps(layouts, separators=(",", ":"))
        )
    )


if __name__ == "__main__":
    build()
