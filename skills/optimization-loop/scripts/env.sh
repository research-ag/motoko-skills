# Sourced by the shell scripts. Override either variable in the environment.
# PERF_REPO: the Motoko repository under work (default: the git checkout you are in).
# PERF_WORK: where bench trees, results and PocketIC state live. Keep it on disk,
#   outside /tmp (tmpfs on WSL and many Linux setups is wiped on restart and is
#   small: three parallel heavy benches fill it and wedge PocketIC).
PERF_REPO=${PERF_REPO:-$(git rev-parse --show-toplevel 2>/dev/null)}
[ -n "$PERF_REPO" ] || { echo "set PERF_REPO or run inside the repository" >&2; exit 1; }
PERF_WORK=${PERF_WORK:-${XDG_CACHE_HOME:-$HOME/.cache}/motoko-optimization-loop/$(basename "$PERF_REPO")}
mkdir -p "$PERF_WORK/trees" "$PERF_WORK/results" "$PERF_WORK/tmp"
