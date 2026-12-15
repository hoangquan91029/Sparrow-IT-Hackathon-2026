#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
source env.sh
mkdir -p .tools
if [[ ! -e .tools/venv/bin/python3 ]]; then python3 -m venv .tools/venv; fi
hash -r
python3 -m pip install --no-cache-dir -r requirements.txt
if [[ ! -x "$CARGO_HOME/bin/rustup" ]] && ! command -v cargo >/dev/null; then
    curl --fail --silent --show-error --location https://sh.rustup.rs -o .tools/rustup-init.sh
    sh .tools/rustup-init.sh -y --no-modify-path --profile minimal --default-toolchain 1.100.1
fi
if [[ ! -e data ]]; then
    git clone https://github.com/miqua2308/ITHackathon.git data
    git -C data checkout --detach 74dc598ba24ae50e4b483cc6d452a932927db66c
fi
if [[ ! -e sparrow ]]; then
    git clone https://github.com/JeroenGar/sparrow.git sparrow
    git -C sparrow checkout --detach 6186a79ecc33ba74a4b559b74eb68910c830e073
    git -C sparrow apply ../sparrow.patch
    cp Cargo.lock sparrow/
fi
if [[ -e sparrow/.git ]]; then
    test "$(git -C sparrow rev-parse HEAD)" = 6186a79ecc33ba74a4b559b74eb68910c830e073
fi
if [[ -e data/.git ]]; then
    test "$(git -C data rev-parse HEAD)" = 74dc598ba24ae50e4b483cc6d452a932927db66c
fi
test -f sparrow/src/bin/anytime.rs
test -f sparrow/src/bin/block.rs
test "$(find data/train -name 'set_*.json' | wc -l)" -eq 1000
cargo build --locked --manifest-path sparrow/Cargo.toml --release -p sparrow --bin block --bin anytime
python3 build_native.py
cargo build --locked --manifest-path scheduler/Cargo.toml --release
cargo test --locked --manifest-path scheduler/Cargo.toml --release
python3 -m unittest -v test_project test_anytime test_native test_scheduler
