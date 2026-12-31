#!/bin/sh
set -eu
base=$(cd "$1" && pwd)
rev=d9c98b12ecf2957d9ad763b4478c4e7e7ec4d828
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git -C "$base" archive "$rev" packages/ai/src packages/ai/test/lib packages/ai/package.json > "$tmp/source.tar"
tar -xf "$tmp/source.tar" -C "$tmp"
ln -s "$base/packages/ai/node_modules" "$tmp/packages/ai/node_modules"
ln -s "$base/node_modules" "$tmp/node_modules"
cp "$(dirname "$0")/deadlines.test.ts" "$tmp/packages/ai/test/"
cd "$tmp/packages/ai"
if [ "${TYPECHECK:-0}" = 1 ]; then
  node_modules/.bin/tsc --ignoreConfig --noEmit --strict --skipLibCheck --target esnext --module nodenext --types bun test/deadlines.test.ts
fi
ARB_CAPTURE=1 bun test test/deadlines.test.ts --timeout 10000 >&2
cat records.jsonl
