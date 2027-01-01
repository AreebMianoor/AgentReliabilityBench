"""Check every stored step against a pure history model, independently of SQLite."""
import json
from collections import Counter
from itertools import permutations, product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "docs/bookings.jsonl"
TOTALS = {"arrival":(370,672,665), "dedupe":(287,614,0), "delete":(344,553,0),
          "watermark":(0,344,0), "authority":(0,0,0)}


def histories():
    # Generate by permutation instead of the runner's prefix expansion.
    for mask in product((0,1), repeat=3):
        extra = "".join(c for i,c in enumerate("abc") if mask[i])
        for p in set(permutations("ABCabc"+extra)):
            if p.index("A") < p.index("B") < p.index("C") and all(
                    p.index(c) < p.index(c.lower()) for c in "ABC"):
                yield "".join(p)


def predict(path, policy, ending):
    slots = {0:"absent",1:"09:00",2:"11:00",3:"cancelled" if ending=="cancel" else "15:00"}
    current = visible = 0
    events, writes, done = [], [], set()
    for i, symbol in enumerate(path):
        rev = ord(symbol.lower())-96
        if symbol.isupper():
            current = rev
            decision = "issued"
        elif policy != "arrival" and rev in done:
            decision = "duplicate"
        elif policy in {"delete","watermark"} and rev < visible:
            decision = "older"
        elif policy == "authority" and rev < current:
            decision = "revoked"
        else:
            done.add(rev)
            writes.append([rev,current])
            decision = "applied"
            visible = 0 if policy=="delete" and slots[rev]=="cancelled" else rev
        events.append([symbol,decision,slots[visible],symbol.islower() and path.rindex(symbol)>i])
    return dict(path=path, ending=ending, policy=policy, events=events, writes=writes,
                final=slots[visible], wrong=visible in (1,2), stale=sum(a!=b for a,b in writes),
                repeats=len(writes)-len(done))


def check(rows):
    paths = set(histories())
    if len(paths)!=680:
        raise ValueError("schedule coverage")
    remaining = set(product(paths, TOTALS, ("cancel","move")))
    counts = Counter()
    for row in rows:
        key = row["path"],row["policy"],row["ending"]
        if key not in remaining or json.dumps(row,sort_keys=True)!=json.dumps(predict(*key),sort_keys=True):
            raise ValueError(key)
        remaining.remove(key)
        for field in ("wrong","stale","repeats"):
            counts[(key[2],key[1]),field] += bool(row[field])
    if remaining:
        raise ValueError("missing rows")
    for end, policy in product(("cancel","move"),TOTALS):
        expected = (0,344,0) if policy=="delete" and end=="move" else TOTALS[policy]
        if tuple(counts[(end,policy),k] for k in ("wrong","stale","repeats"))!=expected:
            raise ValueError((end,policy))


if __name__ == "__main__":
    with ARCHIVE.open() as f:
        check(map(json.loads,f))
    print("Verified 680 schedules × 2 final requests × 5 policies including intermediate states.")
