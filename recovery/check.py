"""Independent expectations for the crash matrix. Reads JSON only."""
import json
from collections import Counter
from itertools import product
from pathlib import Path

# Prefix observed before the worker is killed, or before normal exit.
PREFIX = {
    "before_send": ["first.ready"],
    "in_flight": ["first.ready", "first.sent"],
    "after_commit": ["first.ready", "first.sent", "first.receipt.1"],
    "after_reply": ["first.ready", "first.sent", "first.receipt.1", "first.received"],
}
PREFIX["after_save"] = PREFIX["after_reply"] + ["first.saved"]
PREFIX["control"] = PREFIX["after_save"]
POLICIES = ("retry", "lookup", "atomic")


def validate(rows):
    actual = Counter((r["cut"], r["policy"], r["repeat"]) for r in rows)
    if actual != Counter(product(PREFIX, POLICIES, range(1, 6))):
        raise ValueError("missing, duplicate or unexpected case")
    counts = Counter()
    for r in rows:
        cut, policy = r["cut"], r["policy"]
        events = list(PREFIX[cut])
        if cut != "control":
            events.append("killed")
        saved = 1
        effects = [1]
        if cut == "after_save":
            events.append("restored")
        elif cut != "control":
            events.extend(["retry.ready", "retry.sent"])
            committed = cut in ("after_commit", "after_reply")
            if policy == "lookup":
                events.append("lookup.hit" if committed else "lookup.miss")
            if policy == "retry" and committed:
                effects.append(2)
                saved = 2
            if policy != "lookup" or not committed:
                events.append(f"retry.receipt.{saved}")
            events.extend(["retry.received", "retry.saved"])
            if cut == "in_flight":
                if policy != "atomic":
                    effects.append(2)
                events.append(f"late.receipt.{effects[-1]}")
        if (r["events"], r["effects"], r["saved"]) != (events, effects, saved):
            raise ValueError((cut, policy, r["repeat"]))
        counts[cut, policy] += len(r["effects"]) - 1
    return counts


def read():
    return [json.loads(line) for line in Path(__file__).with_name("trials.jsonl").read_text().splitlines()]


if __name__ == "__main__":
    totals = validate(read())
    print("Extra effects per five trials")
    print("cut", *POLICIES, sep="\t")
    for name in PREFIX:
        print(name, *(totals[name, p] for p in POLICIES), sep="\t")
