"""Check recorded outcomes. An absent observation remains unknown."""
from collections import Counter
from dataclasses import asdict, dataclass
from itertools import product
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Observation:
    system: str
    scenario: str
    source: str
    attempts: int | None = None
    effects: int | None = None
    stale: bool | None = None
    copies: int | None = None

    def violations(self):
        values = {"one_attempt": self.attempts, "one_effect": self.effects,
                  "one_phrase": self.copies}
        failed = [k for k, v in values.items() if v is not None and v != 1]
        if self.stale:
            failed.append("current_owner")
        return failed


def matrix(path, **axes):
    rows = [json.loads(line) for line in (ROOT / path).read_text().splitlines()]
    expected = Counter(product(*axes.values()))
    actual = Counter(tuple(r[k] for k in axes) for r in rows)
    if actual != expected:
        raise ValueError(f"{path}: missing or unexpected cells {expected-actual} {actual-expected}")
    for i, row in enumerate(rows, 1):
        yield f"{path}#L{i}", row


def count(value):
    if type(value) is not int or value < 0:
        raise ValueError("Expected a nonnegative count")
    return value


def load():
    for src, r in matrix("wave2/runners.jsonl", framework=["openai", "pydantic"],
                         phase=["control", "before", "after"] * 5):
        yield Observation(r["framework"], r["phase"], src,
                          attempts=r["events"].count("attempt"), effects=count(r["committed"]))
    for src, r in matrix("wave2/boundary.jsonl", mode=["sync", "async", "exit"],
                         barrier=["body", "update"] * 5):
        yield Observation("langgraph", r["mode"] + "/" + r["barrier"], src,
                          effects=count(r["effects"]))
    for version in ("before", "patched"):
        for src, r in matrix(f"voice/{version}.jsonl", version=[version],
                             case=["normal", "before", "partial", "interrupt", "combined", "silence"],
                             repeat=range(5)):
            if r["case"] in ("normal", "before", "partial"):
                yield Observation("pipecat", version + "/" + r["case"], src, copies=count(r["copies"]))
    for src, r in matrix("workers/workers.jsonl", policy=["blind", "check", "fence", "unique", "both"],
                         case=["race", "stale", "lost_ack", "uncommitted", "normal"], repeat=range(5)):
        epochs = r["committed_epochs"]
        yield Observation("postgres", r["policy"] + "/" + r["case"], src,
                          effects=len(epochs), stale=r["case"] == "stale" and 1 in epochs)


if __name__ == "__main__":
    for item in load():
        print(json.dumps(dict(asdict(item), violations=item.violations())))
