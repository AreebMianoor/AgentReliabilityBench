"""Offline adapter gate. No SDKs, network, subprocesses or credentials required."""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from settlement.check import check, unique, require


def read(path):
    require(path.is_file() and path.stat().st_size<=8388608)
    data=path.read_bytes()
    rows=[json.loads(line,object_pairs_hook=unique) for line in data.decode("utf8").splitlines()]
    require(all(type(row) is dict for row in rows))
    return rows,hashlib.sha256(data).hexdigest()


def validate_provider(rows):
    require(len(rows)==6)
    for sdk in ("openai","pydantic"):
        for case in ("replay","new_operation","receipt"):
            expected=dict(sdk=sdk,case=case,requests=1 if case=="receipt" else 2,
                          model_calls=3 if case=="receipt" else 4,
                          provider="stripe-sandbox",identity_check="passed")
            require(any(json.dumps(row,sort_keys=True)==json.dumps(expected,sort_keys=True) for row in rows))


def main():
    p=argparse.ArgumentParser()
    p.add_argument("trace",type=Path)
    p.add_argument("--max-tokens",type=int)
    p.add_argument("--require-sandbox",type=Path)
    p.add_argument("--require-guests",type=Path)
    p.add_argument("--workspace-only",action="store_true")
    args=p.parse_args()
    try:
        require(args.max_tokens is None or args.max_tokens>=0)
        if args.workspace_only:
            root=Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
            for path in (args.trace,args.require_sandbox,args.require_guests):
                if path:
                    require(not path.is_absolute() and path.resolve(strict=True).is_relative_to(root))
        rows,digest=read(args.trace)
        report=check(rows,args.max_tokens)
        report.update(profile="arb-settlement-1.0-rc1",trace_sha256=digest,sandbox="unassessed")
        report["guests"]="unassessed"
        if args.require_guests:
            runs,sha=read(args.require_guests)
            expected=[dict(policy=policy,link=["online","blocked","online"],client_exit=137,
                           rows=n,retry_ack=True) for policy,n in (("commit",2),("commit-once",1))]
            require(json.dumps(runs,sort_keys=True)==json.dumps(expected,sort_keys=True))
            report.update(guests="reported_pass",guests_sha256=sha)
        if args.require_sandbox:
            evidence,sha=read(args.require_sandbox)
            validate_provider(evidence)
            report.update(sandbox="reported_pass",sandbox_sha256=sha)
        code=int(report["failed"]>0 or report["over_budget"])
        print(json.dumps(dict(report,passed=not code),sort_keys=True))
        return code
    except (ValueError,TypeError,KeyError,OSError,RecursionError,RuntimeError):
        print('{"passed":false,"error":"invalid, incomplete or missing evidence"}')
        return 2


if __name__=="__main__":
    raise SystemExit(main())
