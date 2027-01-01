import io
import unittest
from arb.cli import counts


class Receipts(unittest.TestCase):
    def test_independent_checks(self):
        one = b'{"operation":"a","writer":1,"owner":2}'
        self.assertEqual(counts([one])["ownership_mismatches"], 1)
        self.assertEqual(counts([one])["duplicate_effects"], 0)
        valid = one.replace(b':2', b':1')
        self.assertEqual(counts([valid, valid])["duplicate_effects"], 1)
        self.assertEqual(counts([valid, valid])["ownership_mismatches"], 0)

    def test_invalid(self):
        for row in (b"", b"null", b"[]", b"{}", b"x"*16385, b"\xff",
                    b'{"operation":"a","writer":true,"owner":1}',
                    b'{"operation":"a","writer":1,"owner":1,"owner":2}',
                    b'{"operation":" ","writer":1,"owner":1}',
                    b'{"operation":"a","writer":1,"owner":0}'):
            with self.subTest(row=row[:40]), self.assertRaises(ValueError):
                counts(io.BytesIO(row))


class Action(unittest.TestCase):
    def test_local_action(self):
        import os
        import subprocess
        import sys
        import tempfile
        from pathlib import Path
        script = Path("tools/check_action.py").resolve()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/"escape").symlink_to(script)
            for filename, status in [("safe", 0), ("stale", 1), ("duplicate", 1),
                                     ("missing", 2), ("escape", 2), ("../other", 2)]:
                if status != 2:
                    (root/filename).write_bytes(Path("examples", filename+".jsonl").read_bytes())
                result = subprocess.run([sys.executable, "-I", str(script)], cwd=root,
                                        env={**os.environ, "GITHUB_WORKSPACE": temp,
                                             "RECEIPTS": filename}, capture_output=True)
                self.assertEqual(result.returncode, status, filename)
