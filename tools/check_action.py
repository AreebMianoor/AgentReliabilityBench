"""Read a workspace file only. Never interpolate workflow input into shell."""
import os
from pathlib import Path
import subprocess
import sys

root = Path(os.environ["GITHUB_WORKSPACE"]).resolve()
source = Path(os.environ["RECEIPTS"])
try:
    path = (root / source).resolve(strict=True)
    if source.is_absolute() or not path.is_relative_to(root) or not path.is_file():
        raise ValueError
except (ValueError, RuntimeError, OSError):
    print("Expected a file within the workspace", file=sys.stderr)
    sys.exit(2)
cli = Path(__file__).resolve().parents[1] / "arb/cli.py"
sys.exit(subprocess.call([sys.executable, "-I", str(cli), "check", "--", str(path)]))
