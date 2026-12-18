#!/usr/bin/env bash
set -euo pipefail
options=("${@:3}")
for ((i = 0; i < ${#options[@]}; i += 2)); do
    if [[ "${options[i]}" == --soft && ! "${options[i+1]-}" =~ ^115(\.0+)?$ ]]; then
        echo "FT uses a 115-second search window. Omit --soft or use --soft 115." >&2
        exit 2
    fi
done

root=$(cd "$(dirname "$0")" && pwd)
build="$root/work/f-threads-build/current"
run="$build/run-sparrow.sh"
if [[ ! -x "$build/sparrow/target/release/ft" ]] ||
    ! cmp -s "$root/f_threads/threads.patch" "$build/threads.patch" ||
    ! cmp -s "$root/f_threads/duplicate_geometry.py" "$build/duplicate_geometry.py" ||
    ! cmp -s "$root/f_threads/run.rs" "$build/sparrow/src/bin/ft/run.rs" ||
    ! cmp -s "$root/f_threads/pool.rs" "$build/sparrow/src/bin/ft/pool.rs" ||
    ! cmp -s "$root/f_threads/search.rs" "$build/sparrow/src/bin/ft/search.rs"; then
    bash "$root/f_threads/build.sh" >&2
fi
exec bash "$run" "$@"
