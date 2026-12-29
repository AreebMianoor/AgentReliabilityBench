#!/bin/sh
# Run from wave2 after setting up the two Python environments in README.md.
set -eu
: "${BASE_PY:=../../.venv/bin/python}"
: "${AGENTS_PY:=.agents/bin/python}"
out=$(mktemp -d)
echo "Outputs in $out"
export PYTHONPATH=..
for script in budget membership boundary; do
  "$BASE_PY" "$script.py" > "$out/$script.jsonl"
done
"$AGENTS_PY" runners.py > "$out/runners.jsonl"
# Use the real coordinator module without starting a server or creating a session.
mkdir -p .upstream
source=.upstream/run-coordinator.ts
if [ ! -f "$source" ]; then
  curl -fsSL https://raw.githubusercontent.com/anomalyco/opencode/fedc6f208aa2bd54c1019227214568083f6380ad/packages/core/src/session/run-coordinator.ts -o "$source"
fi
echo "2073edef2f14be91fd19246c409d50b399af1bc551e517bb1cd07552440d0269  $source" | sha256sum -c -
node_modules/.bin/tsx coordinator.ts > "$out/coordinator.jsonl"
for name in boundary membership budget runners; do
  diff -u "$name.jsonl" "$out/$name.jsonl"
done
# Ack and finalizer entry may race. The probe checks ownership and ordering itself.
test "$(wc -l < "$out/coordinator.jsonl")" -eq 10
if [ "${GATEWAY:-0}" = 1 ]; then
  export PATH="$PWD/../node_modules/.bin:$PATH"
  for ms in 10 14000 24000; do
    ARB_DELAY=$ms "$BASE_PY" gateway.py > "$out/gateway-$ms.log"
    sed -n 's/^RESULT //p' "$out/gateway-$ms.log" >> "$out/gateway.jsonl"
  done
  test "$(wc -l < "$out/gateway.jsonl")" -eq 3
fi
