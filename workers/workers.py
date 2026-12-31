"""Competing processes and a disposable PostgreSQL destination. No external DSN."""

import json
import multiprocessing as mp
import os
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import pgserver
import psycopg

CTX = mp.get_context("spawn")
N = 8
POLICIES = ("blind", "check", "fence", "unique", "both")
CASES = ("race", "stale", "lost_ack", "uncommitted", "normal")


@contextmanager
def database():
    binary = Path(pgserver.__file__).parent / "pginstall/bin"
    with tempfile.TemporaryDirectory(dir="/tmp") as temp:
        data = Path(temp) / "pg"

        def pg(*args):
            subprocess.run(
                [binary / args[0], *args[1:]],
                check=True,
                stdout=subprocess.DEVNULL,
                timeout=40,
            )

        pg(
            "initdb",
            "-D",
            data,
            "--no-locale",
            "-E",
            "UTF8",
            "-A",
            "trust",
            "-U",
            "fixture",
        )
        pg(
            "pg_ctl",
            "-D",
            data,
            "-l",
            data / "log",
            "-o",
            f"-k {temp} -c listen_addresses='' -c unix_socket_permissions=0700",
            "-w",
            "start",
        )
        try:
            yield f"host={temp} user=fixture dbname=postgres connect_timeout=5 options='-c statement_timeout=8000'"
        finally:
            pg("pg_ctl", "-D", data, "-m", "fast", "-w", "stop")


def attempt(
    dsn,
    policy,
    epoch,
    gate=None,
    crash=None,
    tenant="shop",
    payload="blue",
    on_locked=None,
):
    # A lease read is only a snapshot. A fence holds the ownership row until commit.
    with psycopg.connect(dsn, autocommit=True) as db:
        if policy == "check":
            current = db.execute(
                "SELECT epoch FROM leases WHERE tenant=%s", (tenant,)
            ).fetchone()[0]
            if epoch != current:
                return "stale", None
            if gate is not None:
                gate("checked")
        elif gate is not None:
            gate("ready")
        with db.transaction():
            if policy in ("fence", "both"):
                current = db.execute(
                    "SELECT epoch FROM leases WHERE tenant=%s FOR UPDATE", (tenant,)
                ).fetchone()[0]
                if epoch != current:
                    return "stale", None
                if on_locked is not None:
                    on_locked()
            row = db.execute(
                "INSERT INTO orders(tenant, operation, payload, epoch) VALUES (%s,'order-7',%s,%s) "
                "ON CONFLICT DO NOTHING RETURNING id",
                (tenant, payload, epoch),
            ).fetchone()
            if row is None:
                saved, original = db.execute(
                    "SELECT id, payload FROM orders WHERE tenant=%s AND operation='order-7'",
                    (tenant,),
                ).fetchone()
                if payload != original:
                    return "conflict", None
                return "reused", saved
            if crash == "uncommitted":
                os._exit(71)
        if crash == "lost_ack":
            os._exit(72)
        return "created", row[0]


def contender(dsn, policy, barrier):
    return attempt(dsn, policy, 1, gate=lambda _: barrier.wait(timeout=20))


def previous(dsn, policy, case, conn):
    def pause(stage):
        conn.send(stage)
        if not conn.poll(15) or conn.recv() != "continue":
            raise TimeoutError("handoff")

    result = attempt(
        dsn, policy, 1, gate=pause if case == "stale" else None, crash=case
    )
    conn.send(result)


def reset(db, policy):
    db.execute("TRUNCATE orders RESTART IDENTITY")
    db.execute("UPDATE leases SET epoch=1")
    db.execute("DROP INDEX IF EXISTS one_effect")
    if policy in ("unique", "both"):
        db.execute("CREATE UNIQUE INDEX one_effect ON orders(tenant,operation)")


def handoff(db, dsn, policy, case):
    parent, child = CTX.Pipe()
    proc = CTX.Process(target=previous, args=(dsn, policy, case, child))
    proc.start()
    child.close()
    try:
        if case == "stale":
            assert parent.poll(15)
            stage = parent.recv()
            assert stage == ("checked" if policy == "check" else "ready")
        else:
            proc.join(15)
            assert proc.exitcode == (71 if case == "uncommitted" else 72)
        db.execute("UPDATE leases SET epoch=2 WHERE tenant='shop'")
        if case == "stale":
            parent.send("continue")
            assert parent.poll(15)
            old = parent.recv()[0]
            proc.join(15)
            assert proc.exitcode == 0
        else:
            old = case
        return old, attempt(dsn, policy, 2)[0]
    finally:
        parent.close()
        if proc.is_alive():
            proc.kill()
            proc.join()
        proc.close()


def run(db, dsn, pool, manager, case, policy, rep):
    reset(db, policy)
    if case == "race":
        barrier = manager.Barrier(N)
        futures = [pool.submit(contender, dsn, policy, barrier) for _ in range(N)]
        results = [f.result(timeout=30) for f in futures]
        statuses = sorted(r[0] for r in results)
        assert len(set(r[1] for r in results)) == statuses.count("created")
    elif case == "normal":
        statuses = [attempt(dsn, policy, 1)[0]]
    else:
        statuses = list(handoff(db, dsn, policy, case))
    epochs = [r[0] for r in db.execute("SELECT epoch FROM orders ORDER BY id")]
    return dict(
        case=case, policy=policy, repeat=rep, outcomes=statuses, committed_epochs=epochs
    )


def check_handoff_lock(db, dsn):
    """Try to take the same row from a second session during the protected write."""
    reset(db, "both")
    blocked = []

    def contend():
        try:
            with db.transaction():
                db.execute(
                    "SELECT epoch FROM leases WHERE tenant='shop' FOR UPDATE NOWAIT"
                )
        except psycopg.errors.LockNotAvailable:
            blocked.append(True)

    result = attempt(dsn, "both", 1, on_locked=contend)
    assert result == ("created", 1) and blocked == [True]
    db.execute("UPDATE leases SET epoch=2 WHERE tenant='shop'")
    assert attempt(dsn, "both", 1) == ("stale", None)
    assert attempt(dsn, "both", 2) == ("reused", 1)
    assert db.execute("SELECT epoch FROM orders").fetchall() == [(1,)]


def main():
    if not __debug__:
        raise SystemExit("Use normal Python mode")
    # Never inherit libpq service files, host overrides, or client options.
    for name in list(os.environ):
        if name.startswith("PG"):
            del os.environ[name]
    with database() as dsn, psycopg.connect(dsn, autocommit=True) as db:
        assert db.execute("SELECT inet_server_addr() IS NULL").fetchone()[0]
        assert db.execute("SHOW data_directory").fetchone()[0] == str(
            Path(db.info.host) / "pg"
        )
        assert db.execute("SHOW listen_addresses").fetchone()[0] == ""
        db.execute("CREATE TABLE leases(tenant TEXT PRIMARY KEY, epoch INT NOT NULL)")
        db.execute("INSERT INTO leases VALUES ('shop',1),('other',1)")
        db.execute(
            "CREATE TABLE orders(id SERIAL PRIMARY KEY, tenant TEXT NOT NULL, operation TEXT NOT NULL, payload TEXT NOT NULL, epoch INT NOT NULL)"
        )
        check_handoff_lock(db, dsn)
        with CTX.Manager() as manager, ProcessPoolExecutor(N, mp_context=CTX) as pool:
            for case in CASES:
                for policy in POLICIES:
                    for rep in range(5):
                        print(
                            json.dumps(run(db, dsn, pool, manager, case, policy, rep)),
                            flush=True,
                        )
        reset(db, "both")
        assert attempt(dsn, "both", 1) == ("created", 1)
        assert attempt(dsn, "both", 1, payload="green") == ("conflict", None)
        assert attempt(dsn, "both", 1, tenant="other")[0] == "created"
        assert attempt(dsn, "both", 1) == ("reused", 1)
        assert db.execute("SELECT count(*) FROM orders").fetchone()[0] == 2


if __name__ == "__main__":
    main()
