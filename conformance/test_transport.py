import json
import tempfile
import unittest
from pathlib import Path

from transport.compare import BASELINE, verify


class TransportVerification(unittest.TestCase):
    def test_archive(self):
        self.assertEqual(len(verify(BASELINE)), 12)

    def test_reject_changes(self):
        lines = BASELINE.read_text().splitlines()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "run.jsonl"
            for index, line in enumerate(lines):
                for field, value in dict(result="wrong", elapsed=-1, sends=True,
                                         observed=["wrong"], plan=[[1, "done"]]).items():
                    with self.subTest(index=index, field=field):
                        changed = lines.copy()
                        changed[index] = json.dumps({**json.loads(line), field: value})
                        path.write_text("\n".join(changed))
                        with self.assertRaises(ValueError):
                            verify(path)
            for changed in (lines[:-1], lines + lines[:1], lines[1:] + lines[1:2],
                            lines[:-1] + ["{invalid"]):
                path.write_text("\n".join(changed))
                with self.assertRaises(ValueError):
                    verify(path)

    def test_schema_errors_identify_bad_record(self):
        lines = BASELINE.read_text().splitlines()
        invalid = ["null", "[]", "{}", '{"name":[]}', '{"name":"a","name":"b","plan":[]}']
        for plan in (None, 1, [None], [[False, "text"]], [[0, "unknown"]],
                     [[2, "text"], [1, "done"]], [[0, []]]):
            invalid.append(json.dumps({"name": "no-frame", "plan": plan}))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "records"
            for line in invalid:
                with self.subTest(line=line):
                    path.write_text("\n".join([lines[0], line, *lines[2:]]))
                    with self.assertRaisesRegex(ValueError, "line 2:"):
                        verify(path)
