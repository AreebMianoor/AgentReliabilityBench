#!/bin/sh
set -eu
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
python -c 'import platform,sqlite3,importlib.metadata as m;print(platform.python_version(),platform.machine(),sqlite3.sqlite_version,m.version("openai-agents"),m.version("pydantic-ai-slim"))'
python -m unittest discover -s conformance
python -m unittest discover -s repro
python -O conformance/verify_live.py
python -m conformance.live > "$dir/run.jsonl"
python -O conformance/verify_live.py "$dir/run.jsonl"
cmp conformance/live.jsonl "$dir/run.jsonl"
sha256sum "$dir/run.jsonl"
sed 's/if fenced and current != epoch:/if False:/' conformance/live.py > "$dir/broken.py"
PYTHONPATH="$PWD" python "$dir/broken.py" > "$dir/broken.jsonl"
python -O repro/report.py "$dir/run.jsonl" "$dir/broken.jsonl"
