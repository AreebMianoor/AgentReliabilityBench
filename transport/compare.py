"""Replay scheduled frames through a hypothetical progress deadline, in virtual ms."""
import json
from pathlib import Path


def replay(row, first=150, idle=100):
    if min(first, idle) <= 0:
        raise ValueError("Deadlines must be positive")
    if row["sends"] == 0:
        return row["result"], row["elapsed"]
    deadline, phase = first, "first-output"
    for ms, event in row["plan"]:
        if ms >= deadline:  # explicit policy for a tie
            break
        if event == "done":
            return "ok", ms
        if event in ("text", "tool"):
            deadline, phase = ms + idle, "progress"
        elif event not in ("ack", "ping"):
            raise ValueError(event)
    return phase, deadline


BASELINE = Path(__file__).with_name("observed.jsonl")


def read_cases(path):
    cases = {}
    for line in path.read_text().splitlines():
        row = json.loads(line)
        name = row["name"]
        if name in cases:
            raise ValueError(f"Duplicate case {name}")
        cases[name] = row
    if len(cases) != 12:
        raise ValueError("Expected 12 distinct cases")
    return cases


def verify(path):
    baseline = read_cases(BASELINE)
    cases = read_cases(path)
    if cases.keys() != baseline.keys():
        raise ValueError("Scenario names differ from baseline")
    for name, row in cases.items():
        observed = []
        result, elapsed, sends = "idle-timeout", 100, 1
        if name == "connect":
            result, elapsed, sends = "connect-timeout", 40, 0
        else:
            for ms, event in row["plan"]:
                if ms >= elapsed:
                    break
                observed.append(event)
                if event == "done":
                    result, elapsed = "ok", ms
                    break
                elapsed = ms + 100
        expected = dict(name=name, plan=baseline[name]["plan"], observed=observed,
                        result=result, elapsed=elapsed, sends=sends)
        for source in (row, baseline[name]):
            if json.dumps(source, sort_keys=True) != json.dumps(expected, sort_keys=True):
                raise ValueError(f"{name}: expected {expected}, got {source}")
    return cases.values()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path, nargs="?", default=BASELINE)
    for row in verify(parser.parse_args().records):
        print(row["name"], row["result"], row["elapsed"], "=>", *replay(row))
