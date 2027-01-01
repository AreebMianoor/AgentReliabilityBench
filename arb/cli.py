"""Offline receipt checker. Never run user code or print input values."""
import argparse
import json
import sys
from pathlib import Path


def unique(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError("duplicate field")
    return row


def counts(stream):
    seen = set()
    stale = duplicate = total = 0
    for line in stream:
        total += len(line)
        if total > 8388608 or len(line) > 16384:
            raise ValueError("size")
        row = json.loads(line.decode("utf-8"), object_pairs_hook=unique)
        if not isinstance(row, dict) or set(row) != {"operation", "writer", "owner"}:
            raise ValueError("fields")
        op = row["operation"]
        if type(op) is not str or not op.strip() or len(op) > 128 or not op.encode("utf-8"):
            raise ValueError("operation")
        if any(type(row[k]) is not int or row[k] < 1 for k in ("writer", "owner")):
            raise ValueError("epoch")
        stale += row["writer"] != row["owner"]
        duplicate += op in seen
        seen.add(op)
    if not seen:
        raise ValueError("empty")
    return dict(operations=len(seen), effects=len(seen)+duplicate,
                duplicate_effects=duplicate, ownership_mismatches=stale)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="arb", description=__doc__)
    parser.add_argument("--version", action="version", version="0.1.0")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("example", help="print two synthetic valid receipts")
    sub.add_parser("verify", help="check the bundled 140-trial archive")
    sub.add_parser("check", help="audit observed commits in JSONL").add_argument("path")
    args = parser.parse_args(argv)
    if args.cmd == "example":
        for i in (1, 2):
            print(json.dumps(dict(operation=f"order-{i}", writer=i, owner=i)))
        return 0
    try:
        if args.cmd == "verify":
            if __package__:
                try:
                    from .verify_live import verify
                except ImportError:
                    from conformance.verify_live import verify
            else:
                raise ValueError("install CLI")
            data = Path(__file__).with_name("live.jsonl")
            if not data.exists():
                data = data.parent.parent / "conformance/live.jsonl"
            rows = [json.loads(x, object_pairs_hook=unique) for x in data.read_bytes().splitlines()]
            verify(rows)
            print(json.dumps(dict(archive="verified", trials=len(rows), live_execution=False)))
            return 0
        path = Path(args.path)
        if not path.is_file() or path.stat().st_size > 8388608:
            raise ValueError("input")
        with path.open("rb") as stream:
            result = counts(stream)
        failed = bool(result["duplicate_effects"] or result["ownership_mismatches"])
        print(json.dumps(dict(profile="AEI-0.1-receipts", passed=not failed, **result)))
        return int(failed)
    except (ValueError, TypeError, KeyError, OSError, RecursionError):
        print("Invalid or unreadable input. Check the profile, encoding and size.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
