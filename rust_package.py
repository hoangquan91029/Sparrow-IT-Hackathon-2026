"""Reproducible file selection for the D, E trial and E final delivery."""

import json
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from rust_benchmark import digest, read


def main():
    base = Path("results/anytime")
    trial = Path("results/rust-tail")
    final = Path("results/rust-adaptive")
    for root in (trial, final):
        manifest = read(root / "manifest.json")
        for name, h in manifest["source_hashes"].items():
            archived = root / "first-source" / name
            actual = archived if archived.exists() else Path(name)
            assert digest(actual) == h, (name, h)
        checks = read(root / "checks.json")
        with ZipFile(root / "Output-E.zip") as results:
            assert results.testzip() is None and sorted(results.namelist()) == sorted(
                manifest["files"]
            )
            for name in manifest["files"]:
                for mode, folder in [("D", base), ("E", root)]:
                    score = checks[mode + "/" + name]
                    path = folder / Path(name).stem / mode / "result.json"
                    assert digest(path) == score["sha256"]
                    assert score["second_checker"]["valid"]
                    if mode == "E":
                        assert results.read(name) == path.read_bytes()
                        assert set(json.loads(results.read(name))) == {"placements"}
    paths = set()
    for mask in [
        "*.py",
        "*.sh",
        "*.html.in",
        "*.patch",
        "*.md",
        "SPARROW-LICENSE",
        "Cargo.lock",
        "requirements.txt",
        "native/*.rs",
        "fixtures/*.json",
        "tracing/anytime_data.py",
        "tracing/check_rust.py",
        "rollback/pre-rust-tail.tar.gz",
    ]:
        paths.update(Path().glob(mask))
    paths.update(
        map(
            Path,
            subprocess.check_output(
                ["git", "ls-files", "sparrow", "data"], text=True
            ).splitlines(),
        )
    )
    # Upstream animation and unrelated historical experiments aren't build inputs.
    paths = {
        p
        for p in paths
        if p != Path("sparrow/data/demo.gif")
        and not p.is_relative_to("sparrow/data/experiments")
    }
    for root, mode in [(base, "D"), (trial, "E"), (final, "E")]:
        paths.update(
            p
            for p in root.iterdir()
            if p.is_file()
            and (root != base or p.name in ("manifest.json", "checks.json"))
        )
        paths.update((root / "first-source").glob("*.py"))
        for name in manifest["files"]:
            folder = root / Path(name).stem / mode
            paths.update(
                p
                for p in folder.glob("*")
                if p.is_file() and p.suffix in (".json", ".jsonl")
            )
            if mode == "D":
                paths.update(folder.glob("job-*/feasible.json"))
    target = Path("Sparrow-Rust-Tail.zip")
    with ZipFile(target.with_suffix(".tmp"), "w", ZIP_DEFLATED, compresslevel=5) as out:
        for path in sorted(paths):
            out.write(path)
    with ZipFile(target.with_suffix(".tmp")) as out:
        assert out.testzip() is None
        assert len(paths) == len(out.namelist())
    target.with_suffix(".tmp").replace(target)
    print(target, len(paths), target.stat().st_size, digest(target))


if __name__ == "__main__":
    main()
