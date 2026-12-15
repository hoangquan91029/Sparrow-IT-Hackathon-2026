#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
cp sparrow/Cargo.lock Cargo.lock
cp sparrow/LICENSE SPARROW-LICENSE
if [[ -e sparrow/.git ]]; then
(
 cd sparrow
 git diff -- src
 for f in src/boundary.rs src/bin/block.rs src/bin/anytime.rs; do
    git diff --no-index -- /dev/null "$f" || test "$?" = 1
 done
) > sparrow.patch
else
    # This checkout vendors the Rust source. Preserve its upstream patch.
    git apply --no-index --directory=sparrow --reverse --check sparrow.patch
fi
zip -q -9 Sparrow-source.zip scheduler/Cargo.toml scheduler/Cargo.lock scheduler/src/*.rs native/*.rs *.py *.html.in *.sh fixtures/block-231.json junction.patch sparrow.patch Cargo.lock requirements.txt README.md SPARROW-LICENSE
zip -q -9 Sparrow-results.zip results/*.{html,md} results/crosscheck.json results/replay.json results/tests.txt results/*/{*.csv,manifest.json,summary.json,*.svg,*.png} results/standard/set*/*/{result,metrics,verified}.json
