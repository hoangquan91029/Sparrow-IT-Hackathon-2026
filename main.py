import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic


ROOT = Path(__file__).resolve().parent
OUTPUT = Path("results/output")
TRAIN_OUTPUT = Path("results/output_train")
TRAIN_START = 0
TRAIN_END = None  # None = chạy đến bộ cuối cùng trong data/train/


def run_single():
    while True:
        name = input("Nhập tên file trong data/input/ (có thể bỏ .json): ").strip()
        if not name or Path(name).name != name or name == "..":
            print("Hãy nhập tên file, ví dụ mau-01.")
            continue
        if not name.endswith(".json"):
            name += ".json"
        source = Path("data/input") / name
        if (ROOT / source).is_file():
            print(f"Đang chạy {source.name}")
            return run_file(source)
        print(f"Không tìm thấy file {source}. Vui lòng nhập lại.")


def run_file(source, output_dir=OUTPUT):
    output = output_dir / source.name
    dest_dir = ROOT / output_dir
    dest_dir.mkdir(parents=True, exist_ok=True)
    started = monotonic()
    interactive = sys.stdout.isatty()
    with TemporaryDirectory(prefix=".ft-run-", dir=dest_dir) as run_dir:
        try:
            with subprocess.Popen(
                ["bash", "run-f-threads.sh", source, run_dir],
                cwd=ROOT,
                stdout=subprocess.DEVNULL,
            ) as solver:
                while True:
                    elapsed = int(monotonic() - started)
                    print(
                        f"Đang chạy: {elapsed} giây",
                        end="\r" if interactive else "\n",
                        flush=True,
                    )
                    try:
                        status = solver.wait(timeout=1)
                        break
                    except subprocess.TimeoutExpired:
                        continue
        finally:
            if interactive:
                print()

        elapsed = monotonic() - started
        if status != 0:
            print(f"Lượt chạy thất bại (mã thoát {status}).", file=sys.stderr)
            return 1

        staged = Path(run_dir) / "result.json"
        try:
            with staged.open(encoding="utf-8") as result:
                # FT publishes placements in complete sets, each with its own set_id.
                sets = {piece["set_id"] for piece in json.load(result)["placements"]}
            staged.replace(ROOT / output)
        except (OSError, ValueError, KeyError, TypeError) as error:
            print(f"Không đọc được kết quả {output}: {error}", file=sys.stderr)
            return 1

    print(f"Thời gian chạy: {elapsed:.2f} giây")
    print(f"Số bộ: {len(sets)}")
    print(f"File output: {output}")
    return 0


def has_valid_result(source, output_dir=OUTPUT):
    output = ROOT / output_dir / source.name
    if not output.is_file():
        return False

    from geometry import validate
    from shapely.errors import GEOSException

    try:
        data = json.loads((ROOT / source).read_text(encoding="utf-8"))
        result = json.loads(output.read_text(encoding="utf-8"))
        return validate(data, result)["n"] > 0
    except (OSError, ValueError, TypeError, KeyError, IndexError, OverflowError, GEOSException):
        return False


def _set_index(path):
    """Extract numeric set index from a training filename (e.g. set_000012.json -> 12)."""
    match = re.search(r"(\d+)$", path.stem)
    return int(match.group(1)) if match else None


def _parse_bound(raw, default):
    """Parse an integer set index or set_XXXXXX string; empty input keeps default."""
    text = raw.strip()
    if not text:
        return default
    if text.endswith(".json"):
        text = text[:-5]
    if text.startswith("set_"):
        text = text[4:]
    if not text.isdigit():
        raise ValueError("Chỉ nhập số bộ không âm (ví dụ 0, 10, hoặc set_000010).")
    return int(text)


def prompt_train_range():
    """Ask user for inclusive start and end set indices, defaulting to TRAIN_START/TRAIN_END."""
    end_hint = "hết" if TRAIN_END is None else str(TRAIN_END)
    while True:
        try:
            start = _parse_bound(
                input(f"Nhập bộ bắt đầu start (Enter = {TRAIN_START}): "),
                TRAIN_START,
            )
            end = _parse_bound(
                input(f"Nhập bộ kết thúc end (Enter = {end_hint}): "),
                TRAIN_END,
            )
        except ValueError as error:
            print(error)
            continue
        if end is not None and end < start:
            print(f"Bộ kết thúc ({end}) phải lớn hơn hoặc bằng bộ bắt đầu ({start}).")
            continue
        return start, end


def run_train(start=TRAIN_START, end=TRAIN_END):
    folder = ROOT / "data/train"
    all_files = sorted(p.relative_to(ROOT) for p in folder.glob("*.json") if p.is_file())
    if not all_files:
        print("Không tìm thấy file JSON trong data/train/.", file=sys.stderr)
        return 2

    files = [
        p for p in all_files
        if (idx := _set_index(p)) is not None and idx >= start and (end is None or idx <= end)
    ]
    if not files:
        end_text = "cuối" if end is None else str(end)
        print(f"Không tìm thấy file nào trong khoảng {start}..{end_text} ở data/train/.", file=sys.stderr)
        return 2

    started = monotonic()
    completed = skipped = 0
    failed = []
    range_label = f"{start}..{'cuối' if end is None else end}"
    print(f"Chọn {len(files)} file trong khoảng bộ {range_label} (tổng {len(all_files)} file).")
    for index, source in enumerate(files, 1):
        print(f"[{index}/{len(files)}] {source.name}", flush=True)
        if has_valid_result(source, TRAIN_OUTPUT):
            skipped += 1
            print("Bỏ qua vì đã có kết quả hợp lệ.")
        elif run_file(source, TRAIN_OUTPUT) == 0:
            completed += 1
        else:
            failed.append(source.name)

    hours, remainder = divmod(int(monotonic() - started), 3600)
    minutes, seconds = divmod(remainder, 60)
    print(f"\nTổng số file: {len(files)}")
    print(f"Thành công: {completed} | Bỏ qua: {skipped} | Thất bại: {len(failed)}")
    print(f"Tổng thời gian: {hours:02d}:{minutes:02d}:{seconds:02d}")
    if failed:
        print("Danh sách file lỗi:", *failed, sep="\n")
        return 1
    return 0


def main():
    print("========== SPARROW FT ==========")
    print("1. Chạy một file trong data/input/")
    print("2. Chạy các file trong data/train/ (theo start–end hoặc toàn bộ)")
    while True:
        choice = input("Nhập lựa chọn (1/2): ").strip()
        if choice == "1":
            return run_single()
        if choice == "2":
            start, end = prompt_train_range()
            return run_train(start, end)
        print("Vui lòng chọn 1 hoặc 2.")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except EOFError:
        print("Không có dữ liệu nhập.", file=sys.stderr)
        raise SystemExit(2)
    except KeyboardInterrupt:
        print("\nĐã dừng.", file=sys.stderr)
        raise SystemExit(130)
