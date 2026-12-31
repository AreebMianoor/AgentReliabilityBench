"""Offline checks for the published snapshot. No SDKs or credentials required."""
import json
import os
import runpy
from collections import Counter
from itertools import product
from pathlib import Path

if not __debug__:
    raise SystemExit("Run without -O so assertions remain active.")
os.chdir(Path(__file__).resolve().parent)
runpy.run_path("verify.py")


def read(name, size):
    rows = [json.loads(line) for line in Path(name + ".jsonl").read_text().splitlines()]
    assert len(rows) == size, name
    return rows


def matrix(rows, fields, axes, repeats=1):
    actual = Counter(tuple(r[k] for k in fields.split()) for r in rows)
    expected = Counter({key: repeats for key in product(*axes)})
    assert actual == expected, (fields, expected - actual, actual - expected)


flags = [False, True]
cost = read("cost", 6)
matrix(cost, "kind reverse", [["control", "retry", "summary"], flags])
for r in cost:
    assert len(r["events"]) == {"control": 2, "retry": 6, "summary": 7 + r["reverse"]}[r["kind"]]

router = read("router", 3)
matrix(router, "retries", [range(3)])
for r in router:
    assert r["hits"] == ["primary"] * (1 + r["retries"]) + ["backup"]

history = read("integrity", 13)
assert history[0]["initial"] == [["source", "original", 1]]
for r, rev in zip(history[1:4], [2, 3, 3]):
    assert not r["existing"] and r["rebuilt"][0][2] == rev
matrix(history[4:], "completed keep", [range(3), range(1, 4)])
for r in history[4:]:
    assert r["missing_before"] == r["missing_after"] and not r["orphan_replies"]

boundary = read("wave2/boundary", 30)
matrix(boundary, "mode barrier", [["sync", "async", "exit"], ["body", "update"]], 5)
for r in boundary:
    replay = r["mode"] == "exit" and r["barrier"] == "body"
    assert r["effects"] == 1 + replay
    assert r["pending"] == (["fast", "slow"] if replay else ["slow"])

budget = read("wave2/budget", 17)
assert budget.pop() == {"contenders": 64, "admitted": 7, "denied": 57}
matrix(budget, "kind reverse cap async_mode", [["retry", "summary"], flags, [2, 20], flags])
for r in budget:
    blocked = r["cap"] == 2
    full = 4 if r["kind"] == "retry" else 7 + r["reverse"]
    assert len(r["attempts"]) == min(full, r["cap"])
    assert r["denied"] == int(blocked)
    assert r["status"] == ("blocked" if blocked else "returned")

coord = read("wave2/coordinator", 10)
matrix(coord, "late", [flags], 5)
for r in coord:
    e = r["events"]
    assert e.index("ack") < e.index("settled")
    assert e.count("enter") == e.count("settled") == r["calls"] == 1 + r["late"]
    if r["late"]:
        assert e.index("enter", 1) > e.index("settled")

gateway = read("wave2/gateway", 3)
matrix(gateway, "delay", [[10, 14000, 24000]])
for r in gateway:
    events = r["events"]
    t = {x["event"]: x["ms"] for x in events}
    assert Counter(x["id"] for x in events if x["event"] == "lease+") == Counter(
        x["id"] for x in events if x["event"] == "lease-"
    )
    if r["delay"] == 10:
        assert t["tool-finished"] < t["arb_second"] < t["runner-"]
    else:
        assert "arb_second" not in t
        assert t["deadline"] <= t["tool-abort"] < t["runner-"] < t["reload-applied"] < t["tool-finished"]
        drained = next(x["id"][1] for x in events if x["event"] == "drain")
        assert drained == (r["delay"] == 14000) == (t["drain"] > t["tool-finished"])

docs = read("wave2/membership", 10)
matrix(docs, "mode stage", [["sync", "async"], ["no_change", "metadata", "content", "insert", "filtered"]])
for r in docs:
    assert not r["foreign_in_index"]
    assert ["stable", 1] in r["new"]
    if r["stage"] == "metadata":
        assert r["old"] == [["stable", 1]] and ["main", 2] in r["new"]

runs = read("wave2/runners", 30)
matrix(runs, "framework phase", [["openai", "pydantic"], ["control", "before", "after"]], 5)
for r in runs:
    assert r["events"].count("attempt") == 1 + (r["phase"] == "after")
    assert r["committed"] == 1
    if r["phase"] != "control":
        assert r["events"].index("cleanup") < r["events"].index("cancelled")
print("Checked coverage and key observations across 182 records in 11 datasets.")
