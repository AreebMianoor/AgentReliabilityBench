"""Simultaneous release of two processes against one local ledger."""
import json
import multiprocessing as mp
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from .study import worker, POLICIES


def race():
    ctx=mp.get_context("spawn")
    with tempfile.TemporaryDirectory() as tmp, closing(sqlite3.connect(Path(tmp)/"race.db")) as db:
        db.executescript("""CREATE TABLE authority(epoch INTEGER);
        INSERT INTO authority VALUES(2);
        CREATE TABLE ledger(writer INTEGER,owner INTEGER,cents INTEGER);""")
        pairs=[ctx.Pipe() for _ in range(2)]
        barrier=ctx.Barrier(3,timeout=10)
        agents=[ctx.Process(target=worker,args=(str(Path(tmp)/"race.db"),child,i+1,barrier))
                for i,(_,child) in enumerate(pairs)]
        for agent in agents:
            agent.start()
        try:
            for policy in POLICIES:
                for attempt in range(20):
                    with db:
                        db.execute("DELETE FROM ledger")
                    for parent,_ in pairs:
                        parent.send((policy,"refund",False))
                    barrier.wait()
                    for parent,_ in pairs:
                        if not parent.poll(10):
                            raise TimeoutError
                        parent.recv()
                    rows=[list(r) for r in db.execute("SELECT * FROM ledger ORDER BY rowid")]
                    if policy=="blind":
                        valid=sorted(rows)==[[1,2,-2500],[2,2,-2500]]
                    elif policy=="unique":
                        valid=rows in ([[1,2,-2500]],[[2,2,-2500]])
                    else:
                        valid=rows==[[2,2,-2500]]
                    if not valid:
                        raise ValueError(policy)
                    yield dict(policy=policy,attempt=attempt,ledger=rows)
        finally:
            for (parent,child),agent in zip(pairs,agents):
                parent.send(None)
                agent.join(3)
                if agent.is_alive():
                    agent.terminate()
                    agent.join()
                parent.close()
                child.close()


if __name__=="__main__":
    for row in race():
        print(json.dumps(row))
