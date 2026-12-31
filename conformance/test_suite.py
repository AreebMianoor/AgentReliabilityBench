import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from suite import ROOT, Observation, count, load, matrix
from transport.compare import replay


class Conformance(unittest.TestCase):
    def test_invalid_counts(self):
        for value in (None, True, -1, "1"):
            with self.assertRaises(ValueError):
                count(value)

    def test_profiles(self):
        rows = list(load())
        self.assertEqual(len(rows), 215)
        for r in rows:
            with self.subTest(source=r.source):
                expected = []
                if r.system in ("openai", "pydantic"):
                    self.assertEqual(r.effects, 1)
                    self.assertEqual(r.attempts, 2 if r.scenario == "after" else 1)
                    if r.scenario == "after":
                        expected.append("one_attempt")
                elif r.system == "langgraph" and r.scenario == "exit/body":
                    expected.append("one_effect")
                elif r.system == "pipecat" and r.scenario == "before/partial":
                    expected.append("one_phrase")
                elif r.system == "postgres":
                    policy, case = r.scenario.split("/")
                    if case in ("race", "stale", "lost_ack") and policy in ("blind", "check", "fence"):
                        if (case, policy) != ("stale", "fence"):
                            expected.append("one_effect")
                    if case == "stale" and policy in ("blind", "check", "unique"):
                        expected.append("current_owner")
                self.assertEqual(r.violations(), expected)

    def test_unknown_is_distinct_from_zero(self):
        self.assertIsNone(Observation("x", "y", "z").effects)
        self.assertEqual(Observation("x", "y", "z", effects=0).violations(), ["one_effect"])

    def test_count_alone_misses_handoff(self):
        rows = {r.scenario: r for r in load() if r.system == "postgres"}
        a, b = rows["unique/lost_ack"], rows["unique/stale"]
        self.assertEqual(a.effects, b.effects)
        self.assertEqual(a.violations(), [])
        self.assertEqual(b.violations(), ["current_owner"])

    def test_duplicate_cannot_replace_missing_cell(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "bad"
            p.write_text('{"n":0}\n' * 2)
            with self.assertRaises(ValueError):
                list(matrix(p, n=[0, 1]))

    def test_deadlines(self):
        rows = [json.loads(s) for s in (ROOT / "transport/observed.jsonl").read_text().splitlines()]
        self.assertEqual(len(rows), 12)
        by_name = {r["name"]: r for r in rows}
        self.assertEqual(len(by_name), 12)
        for name, expected in {"heartbeats": ("first-output", 150),
                               "slow-success": ("first-output", 150),
                               "heartbeat-after-text": ("progress", 120),
                               "tool": ("ok", 160), "late": ("ok", 101)}.items():
            self.assertEqual(replay(by_name[name]), expected)
        self.assertEqual(replay(by_name["slow-success"], first=200), ("ok", 250))
        self.assertEqual(replay(by_name["late"], first=101), ("first-output", 101))
        with self.assertRaises(ValueError):
            replay(by_name["normal"], idle=0)
