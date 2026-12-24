#!/usr/bin/env bash
# Copy the fixture target into a fresh git repository the reader can be pointed at.
# The answer key stays here. Prints the sandbox path.
#
#   ./make-sandbox.sh [dir] [target]     default: a new temporary directory, and target/
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)/${2:-target}"
DST="${1:-$(mktemp -d -t falsify-fixture-XXXXXX)}"
mkdir -p "$DST"
cp -R "$SRC"/. "$DST"/
find "$DST" -name __pycache__ -type d -prune -exec rm -rf {} +
( cd "$DST" && git init -q && git add -A && git -c user.name=fixture -c user.email=fixture@example.invalid commit -q -m "import" )
echo "$DST"
