#!/usr/bin/env bash
# Runs benches in one tree, one after another. Saves each printed output to
# results/<tag>-<bench>.txt and the exact results (`mops bench --save`) to
# results/<tag>/<Bench>.bench.json, which cmp.py compares.
# Usage: bench.sh <tag> <tree-name> <bench>...   (tree from tree.sh)
#
# PocketIC keeps canister state in TMPDIR; a tmpfs /tmp that parallel heavy
# runs fill wedges PocketIC (dfinity/pocketic#76, caffeinelabs/mops#934), so
# state goes to disk here. Run at most 2 of these at once. A bench that hits
# the timeout (PERF_TIMEOUT, default 900 s) is a tool problem, not a result.
set -uo pipefail
. "$(dirname "$0")/env.sh"
W=$PERF_WORK
tag=${1:?tag}; tree=${2:?tree name}; shift 2
dir="$W/trees/$tree"
[ -d "$dir" ] || { echo "no tree $dir: build it with tree.sh"; exit 1; }
export TMPDIR=$W/tmp; mkdir -p "$TMPDIR" "$W/results/$tag"
cd "$dir" || exit 1
for b in "$@"; do
  marker="$TMPDIR/.marker-$tag-$b"; touch "$marker"
  timeout "${PERF_TIMEOUT:-900}" mops bench "$b" --save > "$W/results/$tag-$b.txt" 2>&1
  # A filter can run several bench files (SortInputs also runs ArraySortInputs).
  saved=$(find .bench -name '*.json' -newer "$marker" 2>/dev/null)
  [ -n "$saved" ] && cp $saved "$W/results/$tag/" || echo "NO RESULT: $tag-$b"
  rm -f "$marker"
done
