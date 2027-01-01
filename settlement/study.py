"""Deterministic cross-process settlement schedules with local SQLite and PCM."""
import json
import multiprocessing as mp
import socket
import sqlite3
import tempfile
from contextlib import closing
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PCM = (ROOT/"voice/first.pcm").read_bytes()
POLICIES = ("blind","unique","fenced","verified")
CUTS = ("lost_ack","late_first","new_first","declined")
CHANNELS = ("normal","retry","revoked","early")


def worker(file, pipe, epoch, barrier=None):
    with closing(sqlite3.connect(file,timeout=4)) as db:
        while True:
            args = pipe.recv()
            if args is None:
                return
            policy, kind, declined = args
            if barrier is not None:
                barrier.wait()
            with db:
                db.execute("BEGIN IMMEDIATE")
                owner, = db.execute("SELECT epoch FROM authority").fetchone()
                if declined:
                    decision = "declined"
                elif policy in ("verified","fenced") and epoch != owner:
                    decision = "stale"
                elif policy!="blind" and db.execute("SELECT 1 FROM ledger").fetchone():
                    decision = "existing"
                else:
                    db.execute("INSERT INTO ledger VALUES (?,?,?)",
                               (epoch,owner,2500 if kind=="charge" else -2500))
                    decision = "applied"
            pipe.send(decision)


def audio():
    sender, receiver = socket.socketpair()
    with sender, receiver:
        sender.settimeout(3)
        receiver.settimeout(3)
        sender.sendall(PCM)
        sender.shutdown(socket.SHUT_WR)
        result = b"".join(iter(lambda: receiver.recv(4096), b""))
        if result != PCM:
            raise ValueError("receiver mismatch")
        return result


def trial(db, pipes, kind, cut, channel, policy):
    with db:
        db.execute("DELETE FROM ledger")
        db.execute("UPDATE authority SET epoch=1")
    log, calls, notices, voice = [], [], [], []
    guarded = policy=="verified"
    allowed = True

    def count():
        return db.execute("SELECT count(*) FROM ledger").fetchone()[0]

    def deliver():
        if guarded and (not allowed or notices or count()!=1):
            log.append("suppressed")
            return
        notices.append([count(),allowed])
        if kind=="charge":
            voice.append([count(),allowed,len(audio())])
        log.append("delivered")

    def attempt(epoch):
        if epoch==2 and guarded and count():
            log.append("receipt_lookup")
            return
        calls.append([1200,80])
        pipe = pipes[epoch-1]
        pipe.send((policy,kind,cut=="declined"))
        if not pipe.poll(6):
            raise TimeoutError
        log.append(str(epoch)+"."+pipe.recv())

    if channel=="early":
        deliver()
    if cut=="lost_ack":
        attempt(1)
        log.append("ack_withheld")
    with db:
        db.execute("UPDATE authority SET epoch=2")
    log.append("handoff")
    if cut in ("late_first","declined"):
        attempt(1)
    attempt(2)
    if cut=="new_first":
        attempt(1)
    if channel=="revoked":
        allowed=False
        log.append("revoked")
    if count():
        deliver()
        if channel=="retry":
            deliver()
    return dict(id=kind+"-"+cut+"-"+channel,policy=policy,events=log,
                ledger=[list(r) for r in db.execute("SELECT * FROM ledger ORDER BY rowid")],
                notices=notices,voice=voice,usage=calls)


def records():
    with tempfile.TemporaryDirectory() as d:
        file = str(Path(d)/"test.db")
        ctx = mp.get_context("spawn")
        pairs = [ctx.Pipe() for _ in range(2)]
        workers = [ctx.Process(target=worker,args=(file,b,i+1)) for i,(a,b) in enumerate(pairs)]
        with closing(sqlite3.connect(file)) as db:
            db.executescript("""CREATE TABLE authority(epoch INTEGER);
                INSERT INTO authority VALUES(1);
                CREATE TABLE ledger(writer INTEGER,owner INTEGER,cents INTEGER);""")
            for w in workers:
                w.start()
            pipes = [a for a,b in pairs]
            try:
                for args in product(("charge","refund"),CUTS,CHANNELS,POLICIES):
                    yield trial(db,pipes,*args)
            finally:
                for p,w in zip(pipes,workers):
                    p.send(None)
                    w.join(3)
                    if w.is_alive():
                        w.terminate()
                        w.join()
                for a,b in pairs:
                    a.close()
                    b.close()


if __name__=="__main__":
    for row in records():
        print(json.dumps(row,separators=(",",":")))
