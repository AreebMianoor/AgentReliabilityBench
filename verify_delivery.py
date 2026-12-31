"""Offline oracle for the recorded transport and ownership results."""

import json
import wave
from collections import Counter
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load(path, fields, axes):
    rows = [json.loads(line) for line in (ROOT / path).read_text().splitlines()]
    assert Counter(tuple(row[k] for k in fields) for row in rows) == Counter(
        product(*axes)
    )
    return rows


def workers():
    policies = ["blind", "check", "fence", "unique", "both"]
    matrix = {
        "race": [[1] * 8, [1] * 8, [1] * 8, [1], [1]],
        "stale": [[1, 2], [1, 2], [2], [1], [2]],
        "lost_ack": [[1, 2], [1, 2], [1, 2], [1], [1]],
        "uncommitted": [[2]] * 5,
        "normal": [[1]] * 5,
    }
    for r in load(
        "workers/workers.jsonl",
        ["case", "policy", "repeat"],
        [matrix, policies, range(5)],
    ):
        case, policy = r["case"], r["policy"]
        expected = matrix[case][policies.index(policy)]
        assert r["committed_epochs"] == expected
        events = r["outcomes"]
        if case == "race":
            assert events == ["created"] * len(expected) + ["reused"] * (
                8 - len(expected)
            )
        elif case == "stale":
            assert events == {
                "fence": ["stale", "created"],
                "both": ["stale", "created"],
                "unique": ["created", "reused"],
            }.get(policy, ["created", "created"])
        elif case == "normal":
            assert events == ["created"]
        else:
            assert events == [case, "created" if 2 in expected else "reused"]


def voice():
    cases = ["normal", "before", "partial", "interrupt", "combined", "silence"]
    first, followup = [
        (ROOT / "voice" / (name + ".pcm")).read_bytes() for name in ("first", "next")
    ]
    assert any(first) and any(followup) and first != followup
    for version in ["before", "patched"]:
        for r in load(
            f"voice/{version}.jsonl",
            ["version", "case", "repeat"],
            [[version], cases, range(5)],
        ):
            case = r["case"]
            interrupted = case in ("combined", "interrupt")
            partial = case in ("partial", "combined")
            prefix = first
            if interrupted:
                prefix = first[:5120]
            elif case == "silence":
                prefix = bytes(len(first))
            elif case == "partial" and version == "before":
                prefix += first
            data = prefix + followup
            assert r["bytes"] == len(data) == r["writes"] * 1280
            assert r["copies"] == data.count(first) and r["followups"] == 1
            assert r["interrupted"] == interrupted
            assert r["errors"] == int(partial and version == "patched")
            expected = [1, 1] if partial and version == "patched" else [1, 2]
            assert r["requests"] == (expected if partial or case == "before" else [2])
            if r["repeat"] == 0:
                with wave.open(str(ROOT / "voice" / f"{version}-{case}.wav")) as stream:
                    assert (
                        stream.getnchannels(),
                        stream.getsampwidth(),
                        stream.getframerate(),
                    ) == (1, 2, 16000)
                    assert stream.readframes(stream.getnframes()) == data


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    workers()
    voice()
    print(
        "Verified 125 PostgreSQL schedules, 60 Pipecat trials and 12 reference recordings"
    )
