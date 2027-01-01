"""Build the public data index from an explicit allowlist of synthetic study files."""
import csv
import hashlib
import json
from pathlib import Path
from .verify import ARCHIVE, ROOT, check, predict, TOTALS

FILES = {
    "docs/guest-failures.jsonl":"Linux guest partition and client termination",
    "docs/provider.jsonl":"OpenAI Agents and Pydantic AI against Stripe mock",
    "docs/settlement.jsonl":"Charge and refund recovery with voice and notification evidence",
    "docs/settlement-races.jsonl":"Two-process refund races",
    "docs/bookings.jsonl":"Booking changes and cancellations",
    "docs/http-controls.jsonl":"Booking HTTP controls",
    "conformance/live.jsonl":"Two SDKs and seven recovery schedules",
    "recovery/trials.jsonl":"Worker termination and duplicate orders",
    "workers/workers.jsonl":"PostgreSQL worker races",
    "voice/before.jsonl":"Pipecat receiver before patch",
    "voice/patched.jsonl":"Pipecat receiver with patch",
    "transport/observed.jsonl":"OpenCode transport deadlines",
    "wave2/boundary.jsonl":"LangGraph cancellation timing",
    "wave2/budget.jsonl":"LangChain attempt limits",
    "wave2/coordinator.jsonl":"OpenClaw settlement order",
    "wave2/gateway.jsonl":"OpenClaw gateway timing",
    "wave2/membership.jsonl":"LlamaIndex document membership",
    "wave2/runners.jsonl":"Framework cancellation controls",
    "claw.jsonl":"Abort signal propagation",
    "cost.jsonl":"Model call limits",
    "integrity.jsonl":"Document refresh and retrieval",
    "repeated.jsonl":"Graph checkpoint recovery",
    "router.jsonl":"Provider fallback attempts",
}


def build():
    docs = ARCHIVE.parent
    catalog = []
    for path, label in FILES.items():
        raw = (ROOT/path).read_bytes()
        rows = [json.loads(line) for line in raw.splitlines()]
        catalog.append(dict(name=label, path=path, records=len(rows), bytes=len(raw),
                            sha256=hashlib.sha256(raw).hexdigest(),
                            fields=sorted(set().union(*(row.keys() for row in rows)))))
        if path=="docs/bookings.jsonl":
            check(rows)
            study = rows
        if path=="docs/http-controls.jsonl":
            keys = {(r["path"],r["policy"],r["ending"]) for r in rows}
            if len(keys)!=50 or len(rows)!=50 or any(r!=predict(r["path"],r["policy"],r["ending"]) for r in rows):
                raise ValueError("HTTP control mismatch")
    with (docs/"booking-summary.csv").open("w", newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow(["ending","policy","schedules","wrong_final","any_stale","any_repeat","correct_final_with_stale"])
        for end in ("cancel","move"):
            for policy in TOTALS:
                group = [r for r in study if r["policy"]==policy and r["ending"]==end]
                w.writerow([end,policy,len(group),sum(r["wrong"] for r in group),
                            sum(bool(r["stale"]) for r in group),sum(bool(r["repeats"]) for r in group),
                            sum(not r["wrong"] and bool(r["stale"]) for r in group)])
    (docs/"catalog.json").write_text(json.dumps(catalog,indent=2)+"\n")
    return catalog


if __name__=="__main__":
    build()
