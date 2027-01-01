"""Synthetic single-booking histories. All events serialized at transaction boundaries."""
import json
import sqlite3
from contextlib import closing
from itertools import product

POLICIES = ("arrival", "dedupe", "delete", "watermark", "authority")
ENDINGS = ("cancel", "move")


def schedules(prefix="", issued=0, sent="", retried=""):
    if issued == 3 and len(sent) == 3:
        yield prefix
    if issued < 3:
        yield from schedules(prefix + "ABC"[issued], issued+1, sent, retried)
    for token in "abc"[:issued]:
        if token not in sent:
            yield from schedules(prefix+token, issued, sent+token, retried)
        elif token not in retried:
            yield from schedules(prefix+token, issued, sent, retried+token)


def setup(db):
    db.executescript("""
        CREATE TABLE intent(rev INTEGER PRIMARY KEY, slot TEXT NOT NULL);
        CREATE TABLE booking(id INTEGER PRIMARY KEY CHECK(id=1), rev INTEGER, slot TEXT);
        CREATE TABLE receipts(seq INTEGER PRIMARY KEY, rev INTEGER, owner INTEGER, slot TEXT);
    """)


def step(db, policy, ending, token):
    rev = "ABC".index(token.upper())+1
    with db:
        db.execute("BEGIN IMMEDIATE")
        if token.isupper():
            db.execute("INSERT INTO intent VALUES(?,?)",
                       (rev, ("09:00","11:00","cancelled" if ending=="cancel" else "15:00")[rev-1]))
            return "issued"
        slot, = db.execute("SELECT slot FROM intent WHERE rev=?", (rev,)).fetchone()
        owner, = db.execute("SELECT max(rev) FROM intent").fetchone()
        if policy != "arrival" and db.execute(
                "SELECT 1 FROM receipts WHERE rev=?", (rev,)).fetchone():
            return "duplicate"
        if policy in ("delete","watermark") and db.execute(
                "SELECT 1 FROM booking WHERE rev>=?", (rev,)).fetchone():
            return "older"
        if policy == "authority" and owner != rev:
            return "revoked"
        if policy == "delete" and slot == "cancelled":
            db.execute("DELETE FROM booking")
        else:
            db.execute("INSERT OR REPLACE INTO booking VALUES(1,?,?)", (rev, slot))
        db.execute("INSERT INTO receipts(rev,owner,slot) VALUES(?,?,?)", (rev,owner,slot))
        return "applied"


def run(db, path, policy, ending, deliver=None):
    with db:
        for table in ("booking","intent","receipts"):
            db.execute("DELETE FROM "+table)
    events = []
    for i, token in enumerate(path):
        lost = token.islower() and token in path[i+1:]
        if deliver and token.islower():
            outcome = deliver(token, lost)
        else:
            outcome = step(db, policy, ending, token)
        row = db.execute("SELECT slot FROM booking").fetchone()
        events.append([token, outcome, row[0] if row else "absent", lost])
    writes = [list(r) for r in db.execute("SELECT rev,owner FROM receipts ORDER BY seq")]
    final = events[-1][2]
    expected = "cancelled" if ending=="cancel" else "15:00"
    return dict(path=path, policy=policy, ending=ending, events=events, writes=writes,
                final=final, wrong=("cancelled" if final=="absent" else final)!=expected,
                stale=sum(r < o for r,o in writes), repeats=len(writes)-len(set(r for r,o in writes)))


def records():
    with closing(sqlite3.connect(":memory:")) as db:
        setup(db)
        for path, ending, policy in product(sorted(schedules()), ENDINGS, POLICIES):
            yield run(db, path, policy, ending)


if __name__ == "__main__":
    for row in records():
        print(json.dumps(row, separators=(",",":")))
