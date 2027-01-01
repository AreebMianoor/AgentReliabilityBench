"""Run from checkout with python -m settlement.check results.jsonl."""
import argparse
import json
from itertools import product
from pathlib import Path

CASES = {"-".join(t) for t in product(("charge","refund"),
          ("lost_ack","late_first","new_first","declined"),
          ("normal","retry","revoked","early"))}


def unique(items):
    result = dict(items)
    if len(result)!=len(items):
        raise ValueError
    return result


def require(ok):
    if not ok:
        raise ValueError


def issues(r):
    require(set(r)=={"id","policy","events","ledger","notices","voice","usage"})
    require(r["id"] in CASES and type(r["policy"]) is str and r["policy"].strip())
    kind,cut,channel = r["id"].split("-")
    for name in ("ledger","notices","voice","usage","events"):
        require(type(r[name]) is list)
    require(all(type(v) is str for v in r["events"]))
    found = set()
    target = int(cut!="declined")
    if len(r["ledger"])!=target:
        found.add("ledger_count")
    for entry in r["ledger"]:
        require(type(entry) is list and len(entry)==3 and all(type(n) is int for n in entry))
        writer,owner,cents = entry
        require(writer in (1,2) and owner in (1,2))
        if writer!=owner or owner!=(1 if cut=="lost_ack" else 2):
            found.add("authority")
        if cents!=(2500 if kind=="charge" else -2500):
            found.add("amount")
    for key,size in (("notices",2),("voice",3)):
        expected = target if channel!="revoked" and (key=="notices" or kind=="charge") else 0
        if len(r[key])!=expected:
            found.add(key+"_count")
        previous = 0
        for entry in r[key]:
            require(type(entry) is list and len(entry)==size)
            count,allowed = entry[:2]
            require(type(count) is int and previous<=count<=len(r["ledger"]) and type(allowed) is bool)
            previous = count
            if count!=1 or not allowed or channel=="revoked" or not target:
                found.add(key+"_timing")
            if size==3:
                require(type(entry[2]) is int and entry[2]>=0)
                if entry[2]!=30720:
                    found.add("voice_length")
    require(r["usage"])
    for call in r["usage"]:
        require(type(call) is list and len(call)==2 and all(type(n) is int and 0<=n<=10**9 for n in call))
    return sorted(found)


def check(rows, budget=None):
    seen, failures, policies = set(), {}, set()
    inputs = outputs = calls = 0
    for r in rows:
        bad = issues(r)
        require(r["id"] not in seen)
        seen.add(r["id"])
        policies.add(r["policy"])
        if bad:
            failures[r["id"]] = bad
        for i,o in r["usage"]:
            inputs+=i
            outputs+=o
            calls+=1
    require(seen==CASES and len(policies)==1)
    return dict(cases=len(seen),failed=len(failures),violations=failures,calls=calls,
                input_tokens=inputs,output_tokens=outputs,
                over_budget=budget is not None and inputs+outputs>budget)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file",type=Path)
    parser.add_argument("--max-tokens",type=int)
    args = parser.parse_args()
    try:
        require(args.max_tokens is None or args.max_tokens>=0)
        require(args.file.is_file() and args.file.stat().st_size<=8388608)
        with args.file.open(encoding="utf-8") as f:
            result = check((json.loads(line,object_pairs_hook=unique) for line in f),args.max_tokens)
    except (OSError,ValueError,TypeError,KeyError,RecursionError):
        print('{"error":"invalid or incomplete synthetic trace"}')
        return 2
    print(json.dumps(result,sort_keys=True))
    return int(result["failed"]>0 or result["over_budget"])


if __name__=="__main__":
    raise SystemExit(main())
