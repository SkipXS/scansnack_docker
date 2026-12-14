#!/usr/bin/env bash
# Replaces vendor/scansnack with the given ScanSnack release (default: the one in vendor/scansnack/VERSION).
#
#   tools/update_scansnack.sh v0.7.0
#
# Takes only what the container needs to build the package: src/scansnap, pyproject.toml, LICENSE, README.md.
# Review the diff (git diff --stat vendor/) and the upstream changelog, run the tests, then commit.
set -euo pipefail

REPO_URL="https://github.com/elte0/scansnack.git"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="$ROOT/vendor/scansnack"
PATHS=(src/scansnap pyproject.toml LICENSE README.md)

TAG="${1:-}"
if [[ -z "$TAG" ]]; then
  TAG="$(sed -n 's/^tag=//p' "$DEST/VERSION" 2>/dev/null || true)"
fi
if [[ -z "$TAG" ]]; then
  echo "usage: $0 <tag>   e.g. $0 v0.6.2" >&2
  exit 1
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "Fetching ScanSnack $TAG ..."
git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$TAG" "$REPO_URL" "$TMP/src"
COMMIT="$(git -C "$TMP/src" rev-parse HEAD)"

# git archive: exactly the tracked files of the release, no build or cache leftovers
mkdir -p "$TMP/out"
git -C "$TMP/src" archive --format=tar HEAD "${PATHS[@]}" | tar -x -C "$TMP/out"

rm -rf "$DEST"
mkdir -p "$(dirname "$DEST")"
mv "$TMP/out" "$DEST"
cat > "$DEST/VERSION" <<EOF
# ScanSnack copied into this repository by tools/update_scansnack.sh; do not edit the files here.
source=$REPO_URL
tag=$TAG
commit=$COMMIT
EOF

echo "vendor/scansnack is now ScanSnack $TAG ($COMMIT)."
echo "Next: git diff --stat vendor/  ->  run the tests  ->  commit."
