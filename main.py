import json
import subprocess
import sys
from pathlib import Path
from time import monotonic


ROOT = Path(__file__).resolve().parent
OUTPUT = Path("results/output")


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


def run_file(source):
    output = OUTPUT / source.name
    started = monotonic()
    interactive = sys.stdout.isatty()
    try:
        with subprocess.Popen(
            ["bash", "run-f-threads.sh", source],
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

    try:
        with (ROOT / output).open(encoding="utf-8") as result:
            # FT publishes placements in complete sets, each with its own set_id.
            sets = {piece["set_id"] for piece in json.load(result)["placements"]}
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Không đọc được kết quả {output}: {error}", file=sys.stderr)
        return 1

    print(f"Thời gian chạy: {elapsed:.2f} giây")
    print(f"Số bộ: {len(sets)}")
    print(f"File output: {output}")
    return 0


def has_valid_result(source):
    output = ROOT / OUTPUT / source.name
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


def run_train():
    folder = ROOT / "data/train"
    files = sorted(p.relative_to(ROOT) for p in folder.glob("*.json") if p.is_file())
    if not files:
        print("Không tìm thấy file JSON trong data/train/.", file=sys.stderr)
        return 2

    started = monotonic()
    completed = skipped = 0
    failed = []
    print(f"Tìm thấy {len(files)} file trong data/train/.")
    for index, source in enumerate(files, 1):
        print(f"[{index}/{len(files)}] {source.name}", flush=True)
        if has_valid_result(source):
            skipped += 1
            print("Bỏ qua vì đã có kết quả hợp lệ.")
        elif run_file(source) == 0:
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
    print("2. Chạy toàn bộ file trong data/train/")
    while True:
        choice = input("Nhập lựa chọn (1/2): ").strip()
        if choice == "1":
            return run_single()
        if choice == "2":
            return run_train()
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
