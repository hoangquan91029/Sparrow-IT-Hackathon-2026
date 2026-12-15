"""Build the offline report and verbatim competition output archives."""

from pathlib import Path
import csv, argparse, shutil, json, zipfile, hashlib
from anytime_report import LABELS, COLORS, MODES
from check_outputs import read, directory, digest
from tracing.anytime_data import compact


def build(root, out):
    obj = read(out / "summary.json")
    rows = list(csv.DictReader((out / "metrics.csv").open(encoding="utf-8-sig")))
    frames = {}
    history = {}
    for r in rows:
        for k in ("sets", "placements"):
            r[k] = int(r[k])
        for k in (
            "min_gap_mm",
            "wall_s",
            "utilization_pct",
            "best_count_s",
            "gain_after_90s",
        ):
            r[k] = float(r[k])
        name = r["input"]
        mode = r["mode"]
        f = Path("data/train") / name
        folder = directory(root, f.stem, mode)
        target = out / "output" / mode / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(folder / "result.json", target)
        assert digest(target) == r["sha256"]
        if name not in frames:
            frames[name] = dict(d=read(f), poses={})
            history[name] = {}
        history[name][mode] = read(folder / "metrics.json")["events"]
        frames[name]["poses"][mode] = compact(frames[name]["d"], read(target))
    data = dict(
        summary=obj["summary"],
        rows=rows,
        historyByFile=history,
        frames=frames,
        names=LABELS,
        colors=COLORS,
    )
    template = Path("anytime_dashboard.html.in").read_text()
    (out / "benchmark.html").write_text(
        template.replace(
            "__BENCHMARK__",
            json.dumps(
                data, ensure_ascii=False, separators=(",", ":"), allow_nan=False
            ).replace("</", "<\\/"),
        )
    )
    names = list(frames)
    with zipfile.ZipFile(
        out / "Output-D.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=5
    ) as z:
        for name in names:
            z.write(out / "output/D" / name, name)
    with zipfile.ZipFile(out / "Output-D.zip") as z:
        assert z.testzip() is None and sorted(z.namelist()) == sorted(names)
        for n in names:
            assert z.read(n) == (out / "output/D" / n).read_bytes()
    if out != root:
        return
    assert len(names) == 12 and len(rows) == 48
    dest = out / "Sparrow-Benchmark-ABCD.zip"
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as z:
        for n in [
            "benchmark.html",
            "benchmark.md",
            "comparison.png",
            "summary.json",
            "checks.json",
            "manifest.json",
            "baseline/manifest.json",
            "summary.csv",
            "metrics.csv",
            "pairs.csv",
            "milestones.csv",
            "Output-D.zip",
            "tests.txt",
            "baseline.log",
            "run.log",
        ]:
            if n in {"tests.txt", "baseline.log", "run.log"} and not (out / n).exists():
                continue
            z.write(out / n, n)
        for name in names:
            z.write(Path("data/train") / name, "input/" + name)
            for mode in MODES:
                z.write(out / "output" / mode / name, "output/" + mode + "/" + name)
                folder = directory(root, Path(name).stem, mode)
                for fn in ["metrics.json", "verified.json", "events.jsonl"]:
                    if (folder / fn).exists():
                        z.write(
                            folder / fn,
                            "logs/" + mode + "/" + Path(name).stem + "/" + fn,
                        )
        for fn in ["geometry.py", "requirements.txt"]:
            z.write(fn, "verify/" + fn)
        z.writestr(
            "README.txt",
            """Giải nén toàn bộ rồi mở benchmark.html trong trình duyệt.
Mỗi file trong output/A, B, C và D chứa đối tượng placements gốc dùng để chấm.
Output-D.zip chứa riêng 12 file kết quả D, không trộn kết quả từ cấu hình khác.
input/ chứa đề tương ứng. logs/ chứa metrics và dấu thời gian của từng lượt.
A tuần tự, B hình học song song (D trong baseline cũ), C Anytime 90 giây, D Anytime 90/120 giây.
Nếu có baseline.log, nhãn D cũ trong nhật ký này tương ứng với B.
Các lượt có recovered=1 đã ghi đủ metrics và output nhưng thiếu thời gian đo ngoài chương trình.
Kiểm tra một file bằng Python có numpy và shapely từ thư mục giải nén
python3 verify/geometry.py input/set_000272.json output/D/set_000272.json
Xem benchmark.md để đọc cách đo và giới hạn kết luận.
""",
        )
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None and len(z.namelist()) == len(set(z.namelist()))
        for r in rows:
            key = "output/" + r["mode"] + "/" + r["input"]
            assert hashlib.sha256(z.read(key)).hexdigest() == r["sha256"]
    print("Verified archives", dest, len(rows), "outputs")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--preview", type=Path)
    a = p.parse_args()
    build(a.root, a.preview or a.root)
