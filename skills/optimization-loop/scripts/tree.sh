#!/usr/bin/env bash
# Builds a bench tree: the repository's mops setup and current bench files,
# with `src` taken from a git ref, or from the working tree with `-`.
# Usage: tree.sh <name> <git-ref|->
# Example: tree.sh main origin/main; tree.sh pr25 7d4d6d1c; tree.sh wip -
set -euo pipefail
. "$(dirname "$0")/env.sh"
REPO=$PERF_REPO; W=$PERF_WORK
name=${1:?name}; ref=${2:?git ref}
dest="$W/trees/$name"
mkdir -p "$dest"
rsync -a --delete --exclude=.git --exclude=node_modules --exclude=docs --exclude=src --exclude=.mops "$REPO/" "$dest/"
mkdir -p "$dest/src"
if [ "$ref" = - ]; then
  rsync -a --delete "$REPO/src/" "$dest/src/"
else
  # Extract to a fresh dir first, so files the ref doesn't have are removed.
  x=$(mktemp -d "$W/tmp/src.XXXXXX")
  git -C "$REPO" archive "$ref" src | tar -x -C "$x"
  rsync -a --delete "$x/src/" "$dest/src/"
  rm -r -- "${x:?}"
fi
(cd "$dest" && mops install >/dev/null)
if [ "$ref" = - ]; then echo "$dest: src from the working tree"; else echo "$dest: src from $(git -C "$REPO" rev-parse --short "$ref")"; fi
