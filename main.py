import json
import subprocess
import sys
from pathlib import Path
from time import monotonic


def main():
    root = Path(__file__).resolve().parent
    try:
        name = input("Nhập tên file trong data/input/: ").strip()
    except EOFError:
        print("Chưa nhập tên file.", file=sys.stderr)
        return 2

    if not name or Path(name).name != name or name == "..":
        print("Hãy nhập tên file, ví dụ mau-01.json.", file=sys.stderr)
        return 2
    if not name.endswith(".json"):
        name += ".json"

    source = Path("data/input") / name
    output = Path("results/output") / name
    if not (root / source).is_file():
        print(f"Không tìm thấy file {source}", file=sys.stderr)
        return 2

    started = monotonic()
    interactive = sys.stdout.isatty()
    try:
        with subprocess.Popen(
            ["bash", "run-f-threads.sh", source],
            cwd=root,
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
        with (root / output).open(encoding="utf-8") as result:
            # FT publishes placements in complete sets, each with its own set_id.
            sets = {piece["set_id"] for piece in json.load(result)["placements"]}
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Không đọc được kết quả {output}: {error}", file=sys.stderr)
        return 1

    print(f"Thời gian chạy: {elapsed:.2f} giây")
    print(f"Số bộ: {len(sets)}")
    print(f"File output: {output}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nĐã dừng.", file=sys.stderr)
        raise SystemExit(130)
