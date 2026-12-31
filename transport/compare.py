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


if __name__ == "__main__":
    for line in Path(__file__).with_name("observed.jsonl").read_text().splitlines():
        row = json.loads(line)
        print(row["name"], row["result"], row["elapsed"], "=>", *replay(row))
