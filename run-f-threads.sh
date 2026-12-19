#!/usr/bin/env bash
set -euo pipefail
if (( $# == 0 )); then
    echo "Usage: $0 INPUT.json [OUTPUT_DIR] [FT options]" >&2
    exit 2
fi

input=$1
root=$(cd "$(dirname "$0")" && pwd)
output_file=
option_start=3
if (( $# == 1 )) || [[ $2 == --* ]]; then
    if [[ ! -f "$input" || "$input" != *.json ]]; then
        echo "Expected an input JSON file: $input" >&2
        exit 2
    fi
    output_file="$root/results/output/${input##*/}"
    if [[ "$input" -ef "$output_file" ]]; then
        echo "Input and output must be different files: $input" >&2
        exit 2
    fi
    option_start=2
fi

options=("${@:$option_start}")
for ((i = 0; i < ${#options[@]}; i += 2)); do
    if [[ "${options[i]}" == --soft && ! "${options[i+1]-}" =~ ^115(\.0+)?$ ]]; then
        echo "FT uses a 115-second search window. Omit --soft or use --soft 115." >&2
        exit 2
    fi
done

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
if [[ -z "$output_file" ]]; then
    exec bash "$run" "$@"
fi

# Stage in the destination directory so publishing the result is a single rename.
output_dir=${output_file%/*}
mkdir -p -- "$output_dir"
run_dir=$(mktemp -d "$output_dir/.ft-run.XXXXXXXX")
trap 'rm -rf -- "$run_dir"' EXIT
bash "$run" "$input" "$run_dir" "${options[@]}"
mv -fT -- "$run_dir/result.json" "$output_file"
printf '%s\n' "$output_file"
