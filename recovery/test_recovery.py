import sqlite3
import unittest
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from check import read, validate
from experiment import CTX, apply, setup


def compete(root, barrier, atomic):
    barrier.wait(timeout=20)
    return apply(root, atomic)


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        setup(self.root)

    def count(self):
        with closing(sqlite3.connect(self.root / "service.db")) as db:
            return db.execute("SELECT count(*) FROM effect").fetchone()[0]

    def race(self, atomic):
        with CTX.Manager() as manager, ProcessPoolExecutor(8, mp_context=CTX) as pool:
            barrier = manager.Barrier(8)
            futures = [pool.submit(compete, self.root, barrier, atomic) for _ in range(8)]
            return [f.result(timeout=30) for f in futures]

    def test_concurrent_unprotected_control(self):
        self.assertEqual(sorted(self.race(False)), list(range(1, 9)))
        self.assertEqual(self.count(), 8)

    def test_concurrent_atomic(self):
        self.assertEqual(self.race(True), [1] * 8)
        self.assertEqual(self.count(), 1)

    def test_payload_conflict(self):
        apply(self.root, True)
        with self.assertRaises(ValueError):
            apply(self.root, True, payload="green")
        self.assertEqual(self.count(), 1)

    def test_tenant_isolation(self):
        self.assertEqual(apply(self.root, True), 1)
        self.assertEqual(apply(self.root, True, tenant="other"), 2)
        self.assertEqual(apply(self.root, True), 1)

    def test_new_operation_same_payload(self):
        self.assertEqual(apply(self.root, True), 1)
        self.assertEqual(apply(self.root, True, operation="order-8"), 2)

    def test_rollback(self):
        with self.assertRaises(RuntimeError):
            apply(self.root, True, fail=True)
        self.assertEqual(self.count(), 0)
        self.assertEqual(apply(self.root, True), 1)
        self.assertEqual(self.count(), 1)

    def test_retention_boundary(self):
        apply(self.root, True)
        with closing(sqlite3.connect(self.root / "service.db")) as db, db:
            db.execute("DELETE FROM dedup")
        self.assertEqual(apply(self.root, True), 2)
        self.assertEqual(self.count(), 2)

    def test_archive(self):
        validate(read())

    def test_mutations(self):
        for key, value in [("saved", None), ("effects", []), ("events", []), ("repeat", 2)]:
            rows = read()
            rows[0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate(rows)


class Model(unittest.TestCase):
    def test_outstanding_commit(self):
        from interleavings import schedules

        for policy, expected in [("retry", [2, 2, 2]), ("lookup", [1, 2, 2, 2]), ("atomic", [1, 1, 1])]:
            outcomes = list(schedules(policy))
            self.assertEqual(sorted(effects for _, effects, _ in outcomes), expected)
            self.assertEqual(len(set(order for order, _, _ in outcomes)), len(expected))
