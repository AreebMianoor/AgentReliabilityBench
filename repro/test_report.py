import contextlib
import io
import json
import unittest
from pathlib import Path

from report import compare


class Control(unittest.TestCase):
    def test_control(self):
        rows = list(map(json.loads, Path("conformance/live.jsonl").read_text().splitlines()))
        stale = [r for r in rows if r["policy"] == "unique" and r["case"] == "inflight"][0]
        broken = [{**r, "events": stale["events"], "rows": [[1, 2]]}
                  if r["case"] == "inflight" and r["policy"] == "fenced" else r for r in rows]
        with contextlib.redirect_stdout(io.StringIO()):
            compare(rows, broken)
        for invalid in (rows, broken[:-1], broken + broken[:1],
                        [{**broken[0], "model_calls": 99}] + broken[1:]):
            with self.assertRaises(ValueError):
                compare(rows, invalid)
