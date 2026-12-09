#!/usr/bin/env bash
# Type-checks files on every moc version the repository must support
# (MOC_VERSIONS, default the [toolchain] pin), with the repo's [moc] args, and
# src/ on the [requirements] floor (MOC_FLOOR, skipped when unset). Versions
# come from the mops cache: `mops toolchain use moc <v>` once fetches one. Prints each diagnostic once,
# prefixed with the moc version, or "clean". Only diagnostics in the given
# files count (other files may already warn). Usage: mocs.sh <file.mo>...
set -uo pipefail
. "$(dirname "$0")/env.sh"
cd "$PERF_REPO" || exit 1
versions=${MOC_VERSIONS:-$(sed -n '/^\[toolchain\]/,/^\[/s/^moc *= *"\(.*\)"/\1/p' mops.toml)}
pkgs=$(bash -ic 'mops sources' 2>/dev/null | tr '\n' ' ')
args=$(sed -n 's/^args = \[ *"\(.*\)" *\]/\1/p' mops.toml | sed 's/", *"/ /g')
status=0
for v in $versions; do
  moc=~/.cache/mops/moc/$v/moc
  [ -x "$moc" ] || { echo "$v: not in the mops cache"; status=1; continue; }
  out=$(for f in "$@"; do $moc $pkgs $args --check "$f" 2>&1; done | grep -E "(warning|error) \[" | grep -F -f <(printf '%s:\n' "$@") | sort -u)
  if [ -n "$out" ]; then echo "$out" | sed "s/^/$v: /"; status=1; else echo "$v: clean"; fi
done
[ -n "${MOC_FLOOR:-}" ] || exit $status
moc=~/.cache/mops/moc/$MOC_FLOOR/moc
out=$(for f in $(find src -name '*.mo'); do $moc --package "${MOC_PACKAGE:-core}" src --check "$f" 2>&1; done | grep -E "error" | sort -u)
if [ -n "$out" ]; then echo "$out" | sed "s/^/$MOC_FLOOR src: /"; status=1; else echo "$MOC_FLOOR src: clean"; fi
exit $status
