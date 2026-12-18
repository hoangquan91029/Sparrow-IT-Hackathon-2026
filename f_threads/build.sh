#!/usr/bin/env bash
# Reconstruct the threaded solver from the exact F commit without editing the checkout.
set -euo pipefail
cd "$(dirname "$0")/.."
source env.sh
ref=8b1da6518f9b286300e8c53c6ea05bb3a9cece93
build_home=$PWD/work/f-threads-build
if (( $# )); then
    dst=$(realpath -m "$1")
    mkdir -p "$(dirname "$dst")"
    mkdir "$dst"
else
    mkdir -p "$build_home"
    dst=$(mktemp -d "$build_home/build.XXXXXXXX")
fi
git archive "$ref" ':(top,glob)*.py' env.sh scheduler run-sparrow.sh fixtures \
    sparrow/{Cargo.toml,Cargo.lock,cli,src} | tar -x -C "$dst"
ln -s "$PWD/.tools" "$dst/.tools"
ln -s "$PWD/data" "$dst/data"
bin=$dst/sparrow/src/bin/ft
mkdir -p "$bin" "$dst/sparrow/target/release" "$dst/scheduler/target/release"
cp "$dst/scheduler/src/"{main,policy,run}.rs "$bin/"
cp "$dst/sparrow/src/bin/anytime.rs" "$bin/search.rs"
cp f_threads/pool.rs "$bin/"
patch --batch --fuzz=0 -s -p1 -d "$dst" < f_threads/threads.patch
cmp "$dst/scheduler/src/policy.rs" "$bin/policy.rs"
if [[ ! -f sparrow/target/release/libnesting.so ]]; then
    python3 build_native.py
fi
cp sparrow/target/release/libnesting.so "$dst/sparrow/target/release/"
cargo_options=()
if [[ "${FT_OFFLINE:-0}" == 1 ]]; then cargo_options+=(--offline); fi
cargo build --release --locked "${cargo_options[@]}" --manifest-path "$dst/sparrow/Cargo.toml" \
    --target-dir "$dst/sparrow/target" -p sparrow --bin ft
ln -s ../../../sparrow/target/release/ft "$dst/scheduler/target/release/sparrow-schedule"
if (( $# == 0 )); then
    ln -sfnT "$dst" "$build_home/current"
fi
echo "$dst"
