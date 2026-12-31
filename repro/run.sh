#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
rev=$(git rev-parse HEAD)
echo "Reproducing committed tree $rev"
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
git archive "$rev" repro conformance wave2/agents.txt wave2/runners.py wave2/runners.jsonl wave2/boundary.jsonl transport/compare.py transport/observed.jsonl voice/before.jsonl voice/patched.jsonl workers/workers.jsonl > "$dir/source.tar"
docker build --iidfile "$dir/image" -f repro/Dockerfile - < "$dir/source.tar"
printf "Image %s\n" "$(cat "$dir/image")"
docker run --rm --network none --read-only --tmpfs /tmp:rw,nosuid,nodev,size=256m --cap-drop ALL --security-opt no-new-privileges --pids-limit 128 --memory 1g "$(cat "$dir/image")"
