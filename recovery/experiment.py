"""Kill only a disposable worker. The parent owns the synthetic destination."""
import json
import multiprocessing as mp
import signal
import sqlite3
from contextlib import closing
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

CUTS = ("before_send", "in_flight", "after_commit", "after_reply", "after_save", "control")
POLICIES = ("retry", "lookup", "atomic")
CTX = mp.get_context("spawn")


def setup(root):
    with closing(sqlite3.connect(root / "caller.db")) as db, db:
        db.execute("CREATE TABLE intent (operation TEXT PRIMARY KEY, payload TEXT, receipt INTEGER)")
        db.execute("INSERT INTO intent VALUES ('order-7', 'blue', NULL)")
    with closing(sqlite3.connect(root / "service.db")) as db:
        db.executescript("""
            CREATE TABLE effect (id INTEGER PRIMARY KEY, tenant TEXT, operation TEXT, payload TEXT);
            CREATE TABLE dedup (tenant TEXT, operation TEXT, payload TEXT, receipt INTEGER,
                                PRIMARY KEY (tenant, operation));
        """)


def apply(root, atomic, tenant="store", operation="order-7", payload="blue", fail=False):
    with closing(sqlite3.connect(root / "service.db", timeout=10)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if atomic:
            prior = db.execute(
                "SELECT payload, receipt FROM dedup WHERE tenant=? AND operation=?",
                (tenant, operation),
            ).fetchone()
            if prior:
                if prior[0] != payload:
                    raise ValueError("operation reused with changed payload")
                return prior[1]
        receipt = db.execute(
            "INSERT INTO effect(tenant, operation, payload) VALUES (?, ?, ?)",
            (tenant, operation, payload),
        ).lastrowid
        if fail:
            raise RuntimeError("rollback between effect and receipt")
        if atomic:
            db.execute("INSERT INTO dedup VALUES (?, ?, ?, ?)", (tenant, operation, payload, receipt))
        return receipt


def worker(root, pipe):
    with closing(sqlite3.connect(root / "caller.db")) as db, pipe:
        operation, payload, receipt = db.execute("SELECT * FROM intent").fetchone()
        if receipt is not None:
            pipe.send(("restored", receipt))
            return
        pipe.send(("ready", operation, payload))
        pipe.recv()
        pipe.send(("request", operation, payload))
        receipt = pipe.recv()
        pipe.send(("received", receipt))
        pipe.recv()
        with db:
            db.execute("UPDATE intent SET receipt=? WHERE operation=?", (receipt, operation))
        pipe.send(("saved", receipt))
        pipe.recv()


def receive(pipe, expected):
    if not pipe.poll(10):
        raise TimeoutError(expected)
    message = pipe.recv()
    if message[0] != expected:
        raise RuntimeError((expected, message))
    return message[1:]


def run(root, cut, policy, events, recovery=False):
    parent, child = CTX.Pipe()
    proc = CTX.Process(target=worker, args=(root, child))
    proc.start()
    child.close()
    prefix = "retry." if recovery else "first."

    def stop(point):
        if not recovery and point == cut:
            proc.kill()
            proc.join(10)
            if proc.exitcode != -signal.SIGKILL:
                raise RuntimeError("worker did not exit by SIGKILL")
            events.append("killed")
            return True
        return False

    try:
        if recovery:
            with closing(sqlite3.connect(root / "caller.db")) as db:
                saved = db.execute("SELECT receipt FROM intent").fetchone()[0]
            if saved is not None:
                if receive(parent, "restored") != (saved,):
                    raise RuntimeError("wrong saved receipt")
                events.append("restored")
                return None
        intent = receive(parent, "ready")
        events.append(prefix + "ready")
        if stop("before_send"):
            return None
        parent.send("go")
        request = receive(parent, "request")
        if request != intent:
            raise RuntimeError("intent mismatch")
        events.append(prefix + "sent")
        if stop("in_flight"):
            return request
        receipt = None
        if recovery and policy == "lookup":
            with closing(sqlite3.connect(root / "service.db")) as db:
                found = db.execute(
                    "SELECT id FROM effect WHERE tenant=? AND operation=? AND payload=?",
                    ("store", *request),
                ).fetchone()
            events.append("lookup.hit" if found else "lookup.miss")
            if found:
                receipt = found[0]
        if receipt is None:
            receipt = apply(root, policy == "atomic", "store", *request)
            events.append(prefix + "receipt." + str(receipt))
        if stop("after_commit"):
            return None
        parent.send(receipt)
        if receive(parent, "received") != (receipt,):
            raise RuntimeError("wrong reply")
        events.append(prefix + "received")
        if stop("after_reply"):
            return None
        parent.send("save")
        if receive(parent, "saved") != (receipt,):
            raise RuntimeError("wrong checkpoint")
        events.append(prefix + "saved")
        if not stop("after_save"):
            parent.send("exit")
    finally:
        parent.close()
        proc.join(10)
        if proc.is_alive():
            proc.kill()
            proc.join()
            raise TimeoutError("worker exit")
        if proc.exitcode != (0 if recovery or cut == "control" else -signal.SIGKILL):
            raise RuntimeError(proc.exitcode)
        proc.close()


def trial(cut, policy, repeat):
    with TemporaryDirectory() as directory:
        root = Path(directory)
        setup(root)
        events = []
        delayed = run(root, cut, policy, events)
        if cut != "control":
            run(root, cut, policy, events, recovery=True)
        if delayed:
            receipt = apply(root, policy == "atomic", "store", *delayed)
            events.append("late.receipt." + str(receipt))
        with closing(sqlite3.connect(root / "service.db")) as db:
            effects = db.execute("SELECT id FROM effect ORDER BY id").fetchall()
        with closing(sqlite3.connect(root / "caller.db")) as db:
            saved = db.execute("SELECT receipt FROM intent").fetchone()[0]
        return dict(cut=cut, policy=policy, repeat=repeat, events=events,
                    effects=[x[0] for x in effects], saved=saved)


if __name__ == "__main__":
    for args in product(CUTS, POLICIES, range(1, 6)):
        print(json.dumps(trial(*args)), flush=True)
