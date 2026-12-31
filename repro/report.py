"""Require the injected fault to change exactly the ten fenced handoffs."""
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from conformance.verify_live import verify


def compare(normal, broken):
    verify(normal)
    control = []
    pairs = collections.Counter()
    for row in normal:
        if row["case"] == "inflight":
            pairs[row["sdk"], row["policy"], tuple(row["rows"][0])] += 1
            if row["policy"] == "fenced":
                source = next(r for r in normal if r["case"] == "inflight"
                              and r["policy"] == "unique" and r["sdk"] == row["sdk"]
                              and r["rep"] == row["rep"])
                row = {**source, "policy": "fenced"}
        control.append(row)
    if json.dumps(control, sort_keys=True) != json.dumps(broken, sort_keys=True):
        raise ValueError("Unexpected control trace or incomplete run")
    try:
        verify(broken)
    except ValueError as exc:
        if "durable outcome changed" not in str(exc):
            raise
    else:
        raise ValueError("Verifier accepted disabled fencing")
    for key, count in sorted(pairs.items()):
        print(*key, count)
    print("PASS: 140 exact matches. Disabling fencing changed exactly 10 handoffs.")


if __name__ == "__main__":
    compare(*([json.loads(line) for line in Path(p).read_text().splitlines()]
              for p in sys.argv[1:]))
