"""Offline contract for the complete schedule matrix. Works under Python -O."""

import json
import sys
from itertools import product
from pathlib import Path

CASES = ["control", "model", "before", "inflight", "after", "lookup", "resume"]
KEYS = set(product(("openai", "pydantic"), ("unique", "fenced"), CASES, range(5)))


def expected(case, policy):
    start = ["model1", "tool1"]
    commit = start + ["created", "cleanup1"]
    if case == "control":
        return commit + ["model1"], [[1, 1]]
    prefix = {
        "model": ["model1", "model-cleanup"],
        "before": start + ["cleanup1"],
        "inflight": start + ["accepted", "cleanup1"],
    }.get(case, commit)
    trace = prefix + ["cancelled", "handoff"]
    if case in ("lookup", "resume"):
        return trace + ["reconciled"] + (["model2"] if case == "resume" else []), [
            [1, 1]
        ]
    if case == "inflight":
        trace.append("stale" if policy == "fenced" else "created")
    stale = case == "inflight" and policy == "unique"
    saved = case == "after" or stale
    trace += ["model2", "tool2", "reused" if saved else "created", "cleanup2", "model2"]
    return trace, [[1 if saved else 2, 1 if case == "after" else 2]]


def verify(rows):
    seen = set()
    for r in rows:
        key = tuple(r[k] for k in ("sdk", "policy", "case", "rep"))
        if type(r["rep"]) is not int or key not in KEYS or key in seen:
            raise ValueError(f"bad or repeated scenario {key}")
        seen.add(key)
        events, receipt = expected(r["case"], r["policy"])
        if events != r["events"] or json.dumps(receipt) != json.dumps(r["rows"]):
            raise ValueError(f"event order or durable outcome changed: {key}")
        calls = events.count("model1") + events.count("model2")
        if type(r["model_calls"]) is not int or calls != r["model_calls"]:
            raise ValueError(f"model accounting changed: {key}")
    if seen != KEYS:
        raise ValueError(f"missing {len(KEYS - seen)} scenarios")


if __name__ == "__main__":
    path = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(__file__).with_name("live.jsonl")
    )
    verify(json.loads(line) for line in path.read_text().splitlines())
    print(f"Verified {len(KEYS)} adapter trials including expected failures")
