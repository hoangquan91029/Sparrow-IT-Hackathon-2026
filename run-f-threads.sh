#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")" && pwd)
run="$root/work/f-threads-build/current/run-sparrow.sh"
if [[ ! -f "$run" ]]; then
    bash "$root/f_threads/build.sh" >&2
fi
exec bash "$run" "$@"
