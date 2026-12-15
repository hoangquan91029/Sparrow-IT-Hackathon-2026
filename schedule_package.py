"""Bundle F and the frozen E comparison. Exclude build caches and older experiments."""

import argparse
import json
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from rust_benchmark import digest, read
from schedule_benchmark import BASE


def package(root):
    ref = read(root / "manifest.json")
    for name, h in (ref["source_hashes"] | ref["baseline_hashes"]).items():
        assert digest(name) == h, name
    checks = read(root / "checks.json")
    with ZipFile(root / "Output-F.zip") as z:
        assert z.testzip() is None
        assert sorted(z.namelist()) == sorted(ref["files"])
        for name in ref["files"]:
            key = Path(name).stem
            assert z.read(name) == (root / key / "F/result.json").read_bytes()
            assert set(json.loads(z.read(name))) == {"placements"}
            for base, m in [(BASE, "E"), (root, "F")]:
                entry = checks[m + "/" + name]
                assert (
                    entry["second_checker"]["valid"]
                    and digest(base / key / m / "result.json") == entry["sha256"]
                )
    sources = set()
    for pattern in (
        "*.py",
        "*.sh",
        "*.html.in",
        "*.patch",
        "*.md",
        "SPARROW-LICENSE",
        "Cargo.lock",
        "requirements.txt",
        "native/*.rs",
        "scheduler/src/*.rs",
        "scheduler/Cargo.*",
        "fixtures/*.json",
        "tracing/anytime_data.py",
        "tracing/check_schedule.py",
    ):
        sources.update(Path().glob(pattern))
    for name in subprocess.check_output(
        ["git", "ls-files", "data", "sparrow"], text=True
    ).splitlines():
        if name != "sparrow/data/demo.gif" and not name.startswith(
            "sparrow/data/experiments/"
        ):
            sources.add(Path(name))
    for base, m in [(BASE, "E"), (root, "F")]:
        sources.update(
            f
            for f in base.iterdir()
            if f.is_file()
            and (
                m == "F"
                or f.name
                in ("checks.json", "summary.json", "manifest.json", "Output-E.zip")
            )
        )
        for name in ref["files"]:
            folder = base / Path(name).stem / m
            sources.update(
                f
                for f in folder.iterdir()
                if f.is_file() and f.suffix in (".json", ".jsonl")
            )
    target = Path("Sparrow-Rust-Scheduler.zip")
    tmp = target.with_suffix(".tmp")
    with ZipFile(tmp, "w", ZIP_DEFLATED, compresslevel=5) as z:
        for path in sorted(sources):
            z.write(path)
    with ZipFile(tmp) as z:
        assert z.testzip() is None and len(z.namelist()) == len(sources)
        assert len([p for p in z.namelist() if p.startswith("data/train/set_")]) == 1000
    tmp.replace(target)
    print(target, len(sources), target.stat().st_size, digest(target))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "root", type=Path, default=Path("results/rust-scheduler"), nargs="?"
    )
    package(parser.parse_args().root)
