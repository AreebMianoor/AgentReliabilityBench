"""Check the committed destination rows, independently of the model's answer."""

import subprocess
import sys
import unittest
from pathlib import Path

EXPECTED = """policy cut attempts orders
retry none 1 1
retry before 2 1
retry after 2 2
mark_first none 1 1
mark_first before 2 0
mark_first after 2 1
atomic none 1 1
atomic before 2 1
atomic after 2 1
"""


class ApprovalRecovery(unittest.TestCase):
    def test_replay_matrix(self) -> None:
        result = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("replay.py"))],
            check=True,
            capture_output=True,
            text=True,
            timeout=180,
        )
        self.assertEqual(result.stdout, EXPECTED)


if __name__ == "__main__":
    unittest.main()
