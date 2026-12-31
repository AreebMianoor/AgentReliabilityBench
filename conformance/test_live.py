import json
import unittest
from pathlib import Path

from verify_live import verify


class LiveContract(unittest.TestCase):
    def setUp(self):
        self.rows = [
            json.loads(s)
            for s in Path(__file__).with_name("live.jsonl").read_text().splitlines()
        ]

    def test_corpus(self):
        verify(self.rows)

    def test_duplicate_trial(self):
        self.rows[-1] = self.rows[0]
        with self.assertRaises(ValueError):
            verify(self.rows)

    def test_misleading_receipt(self):
        row = next(
            r for r in self.rows if r["case"] == "inflight" and r["policy"] == "fenced"
        )
        row["rows"] = [[1, 2]]
        with self.assertRaises(ValueError):
            verify(self.rows)

    def test_missing_cleanup(self):
        row = next(r for r in self.rows if r["case"] == "model")
        row["events"].remove("model-cleanup")
        with self.assertRaises(ValueError):
            verify(self.rows)

    def test_underreporting(self):
        row = next(r for r in self.rows if r["case"] == "after")
        row["model_calls"] -= 1
        with self.assertRaises(ValueError):
            verify(self.rows)

    def test_observed_pairs(self):
        pairs = {}
        for row in self.rows:
            key = row["sdk"], row["policy"], row["rep"]
            pairs.setdefault(key, {})[row["case"]] = row
        self.assertEqual(len(pairs), 20)
        for pair in pairs.values():
            a, b = pair["after"], pair["resume"]
            self.assertEqual(a["rows"], b["rows"])
            self.assertEqual(a["model_calls"] - b["model_calls"], 1)
            self.assertNotIn("tool2", b["events"])
