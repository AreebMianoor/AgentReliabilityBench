"""Run real SDK orchestration against scripted models and independent effect workers."""

import asyncio
import json
import multiprocessing as mp
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from wave2.runners import (
    Agent,
    FunctionModel,
    PydanticAgent,
    Reply,
    Runner,
    Scripted,
    TextPart,
    ToolCallPart,
    function_tool,
    set_tracing_disabled,
)


def worker(conn):
    """A separate process owns its database connection and survives caller cancellation."""
    with conn:
        while True:
            request = conn.recv()
            if request is None:
                return
            path, epoch, fenced, pause = request
            with closing(sqlite3.connect(path, timeout=3)) as db:
                if pause:
                    conn.send("accepted")
                    if not conn.poll(10) or conn.recv() != "release":
                        raise TimeoutError("missing release")
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    current = db.execute("SELECT owner FROM lease").fetchone()[0]
                    if fenced and current != epoch:
                        result = "stale"
                    else:
                        inserted = db.execute(
                            "INSERT INTO receipt VALUES ('order',?,?) ON CONFLICT(id) DO NOTHING",
                            (epoch, current),
                        ).rowcount
                        result = "created" if inserted else "reused"
                conn.send(result)


class Peer:
    def __init__(self):
        ctx = mp.get_context("spawn")
        self.channel, child = ctx.Pipe()
        self.process = ctx.Process(target=worker, args=(child,))
        self.process.start()
        child.close()

    def receive(self):
        if not self.channel.poll(10):
            raise TimeoutError("worker did not reply")
        return self.channel.recv()

    def close(self):
        try:
            if self.process.is_alive():
                self.channel.send(None)
                self.process.join(3)
        finally:
            self.channel.close()
            if self.process.is_alive():
                self.process.kill()
                self.process.join(3)
        if self.process.exitcode != 0:
            raise RuntimeError("worker did not exit cleanly")


async def invoke(sdk, record, meter, receipt):
    prompt = "order already confirmed: " + receipt if receipt else "go"
    if sdk == "openai":

        class Measured(Scripted):
            async def get_response(self, *args, **kwargs):
                await meter()
                return await super().get_response(*args, **kwargs)

        model = Measured()
        if receipt:
            model.step = 1
        agent = Agent(name="fixture", model=model, tools=[function_tool(record)])
        return (await Runner.run(agent, prompt)).final_output

    if sdk != "pydantic":
        raise ValueError(sdk)

    async def reply(messages, info):
        await meter()
        part = (
            ToolCallPart("record", {}, tool_call_id="fixture")
            if len(messages) == 1 and not receipt
            else TextPart("done")
        )
        return Reply(parts=[part])

    agent = PydanticAgent(FunctionModel(reply), tools=[record], retries=0)
    return (await agent.run(prompt)).output


async def trial(peers, sdk, case, policy, rep, path):
    events = []
    ready = asyncio.Event()
    parked = asyncio.Event()

    async def run(epoch, receipt=None):
        async def meter():
            events.append(f"model{epoch}")
            if epoch == 1 and case == "model":
                ready.set()
                try:
                    await parked.wait()
                finally:
                    events.append("model-cleanup")

        async def record() -> str:
            """Record one order with a stable operation key."""
            peer = peers[epoch - 1]
            events.append(f"tool{epoch}")
            pause = epoch == 1 and case == "inflight"
            try:
                if epoch == 1 and case == "before":
                    ready.set()
                    await parked.wait()
                peer.channel.send((path, epoch, policy == "fenced", pause))
                result = await asyncio.to_thread(peer.receive)
                events.append(result)
                if pause or (epoch == 1 and case in ("after", "lookup", "resume")):
                    ready.set()
                    await parked.wait()
                return result
            finally:
                events.append(f"cleanup{epoch}")

        result = await invoke(sdk, record, meter, receipt)
        if result != "done":
            raise ValueError("missing final answer")

    with closing(sqlite3.connect(path, timeout=3)) as db:
        db.executescript("""
            CREATE TABLE lease(owner INTEGER NOT NULL);
            INSERT INTO lease VALUES(1);
            CREATE TABLE receipt(id TEXT PRIMARY KEY, writer INTEGER NOT NULL, owner INTEGER NOT NULL);
        """)
        if case == "control":
            await run(1)
        else:
            task = asyncio.create_task(run(1))
            try:
                await asyncio.wait_for(ready.wait(), 8)
            finally:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    events.append("cancelled")
                else:
                    raise RuntimeError("cancellation swallowed")
            with db:
                db.execute("UPDATE lease SET owner=2")
            events.append("handoff")
            if case == "inflight":
                peers[0].channel.send("release")
                events.append(await asyncio.to_thread(peers[0].receive))
            if case in ("lookup", "resume"):
                if db.execute(
                    "SELECT writer FROM receipt WHERE id='order'"
                ).fetchone() != (1,):
                    raise ValueError("missing durable receipt")
                events.append("reconciled")
                if case == "resume":
                    await run(2, "order")
            else:
                await run(2)
        rows = db.execute("SELECT writer,owner FROM receipt").fetchall()
    return {
        "sdk": sdk,
        "case": case,
        "policy": policy,
        "rep": rep,
        "events": events,
        "rows": rows,
        "model_calls": sum(e in ("model1", "model2") for e in events),
    }


async def main():
    set_tracing_disabled(True)
    from contextlib import ExitStack

    with ExitStack() as stack:
        peers = []
        for _ in range(2):
            peer = Peer()
            stack.callback(peer.close)
            peers.append(peer)
        for rep in range(5):
            for sdk in ("openai", "pydantic"):
                for policy in ("unique", "fenced"):
                    for case in (
                        "control",
                        "model",
                        "before",
                        "inflight",
                        "after",
                        "lookup",
                        "resume",
                    ):
                        with tempfile.TemporaryDirectory() as tmp:
                            row = await asyncio.wait_for(
                                trial(
                                    peers,
                                    sdk,
                                    case,
                                    policy,
                                    rep,
                                    str(Path(tmp) / "fixture.db"),
                                ),
                                20,
                            )
                            print(json.dumps(row), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
