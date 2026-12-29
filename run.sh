#!/bin/sh
set -eu
out=$(mktemp -d)
echo "$out"
for n in 1 2 3 4 5; do
    HOME="$out/home" node probe.mjs >> "$out/claw.jsonl"
    .venv/bin/python graph.py >> "$out/repeated.jsonl"
done
cp verify.py "$out"
(cd "$out" && python3 verify.py)
