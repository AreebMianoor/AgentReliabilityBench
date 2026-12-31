# Reproduce the handoff experiment

Can both workers appear to succeed while the only durable row came from an obsolete owner? A useful reproduction tests the negative control as well as the happy path. Reports of disagreement are welcome.

## Quick check of the archive

From a clean checkout of v0.5.1 on Linux with Python 3.12, run:

```sh
python3.12 -m unittest discover -s conformance -v
python3.12 -O conformance/verify_live.py
python3.12 verify_delivery.py
```

These commands inspect recorded evidence only. To rerun the SDKs, use a fresh disposable directory. Dependencies require network access during installation. The experiment uses scripted responses and no provider keys.

## Fresh execution

```sh
git clone --branch v0.5.1 --depth 1 https://github.com/AreebMianoor/AgentReliabilityBench.git arb-repro
cd arb-repro
git rev-parse HEAD
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r wave2/agents.txt
python -m pip check
python -c 'import sqlite3,platform; print(platform.python_version(),platform.machine(),sqlite3.sqlite_version)'
python -m conformance.live > fresh.jsonl
python -O conformance/verify_live.py fresh.jsonl
cmp conformance/live.jsonl fresh.jsonl
```

Inspect the rows without importing any benchmark logic:

```sh
python - <<'PY'
import collections, json
rows = [json.loads(line) for line in open("fresh.jsonl")]
print(collections.Counter((r["sdk"],r["policy"],tuple(r["rows"][0]))
                          for r in rows if r["case"] == "inflight"))
PY
```

Each SDK should produce five (1, 2) pairs with uniqueness alone and five (2, 2) pairs with fencing. The pair means writer and owner at commit. The handoff order is forced. This says nothing about how often it occurs in production.

## Negative control

Run this from the same checkout. It changes a temporary copy only.

```sh
scratch=$(mktemp -d)
sed 's/if fenced and current != epoch:/if False:/' conformance/live.py > "$scratch/broken.py"
PYTHONPATH="$PWD" python "$scratch/broken.py" > "$scratch/broken.jsonl"
wc -l "$scratch/broken.jsonl"
python -O conformance/verify_live.py "$scratch/broken.jsonl"
```

Expect 140 records, then a nonzero exit naming a fenced in-flight case. A crash, missing file or short run does not count. [Report your results](https://github.com/AreebMianoor/AgentReliabilityBench/issues/new?template=reproduction.md) using synthetic data only. A report requires your own manual submission.
