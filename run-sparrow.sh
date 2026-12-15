#!/usr/bin/env bash
# New F entry point. Keep user paths relative to the caller's directory.
set -euo pipefail
start_dir="$PWD"
cd "$(dirname "$0")"
root="$PWD"
source env.sh
cd "$start_dir"
exec "$root/scheduler/target/release/sparrow-schedule" "$@" --root "$root"
