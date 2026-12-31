"""Resume one trusted, approved RunState after a simulated worker crash. No API key."""

import asyncio
import json
import multiprocessing as mp
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from agents import Agent, Runner, RunState, function_tool, set_tracing_disabled
from agents.testing import ModelStep, ScriptedModel, assistant_message, function_call

CRASH = 73
ORDER = "order-7"  # Assigned by the application before approval, stable across retries.


def make_agent(path: Path | None = None, policy: str = "", cut: str = "") -> Agent:
    @function_tool(needs_approval=True, failure_error_function=None)
    def reserve() -> str:
        """Reserve this order."""
        if path is None:
            raise RuntimeError("The tool must wait for approval")
        with closing(sqlite3.connect(path)) as db:
            with db:
                db.execute("INSERT INTO attempts VALUES (?)", (ORDER,))
            if policy == "mark_first":
                with db:
                    if not db.execute(
                        "INSERT OR IGNORE INTO claimed VALUES (?)", (ORDER,)
                    ).rowcount:
                        return "already claimed"
            if cut == "before":
                os._exit(CRASH)

            # The order row itself is the effect. Only the atomic case enforces uniqueness.
            with db:
                db.execute(
                    "INSERT INTO orders VALUES (?) ON CONFLICT DO NOTHING", (ORDER,)
                )
                receipt = db.execute(
                    "SELECT rowid FROM orders WHERE id = ? ORDER BY rowid LIMIT 1",
                    (ORDER,),
                ).fetchone()[0]
            if cut == "after":
                os._exit(CRASH)
            return str(receipt)

    step = (
        function_call("reserve", "{}", call_id="call-1")
        if path is None
        else assistant_message("finished")
    )
    return Agent(
        name="orders", tools=[reserve], model=ScriptedModel([ModelStep(output=[step])])
    )


async def prepare() -> str:
    result = await Runner.run(make_agent(), "Reserve the order")
    (approval,) = result.interruptions
    state = result.to_state()
    state.approve(approval)  # Simulate one authorized decision.
    return json.dumps(state.to_json())


async def resume(path: Path, snapshot: str, policy: str, cut: str) -> None:
    agent = make_agent(path, policy, cut)
    state = await RunState.from_json(agent, json.loads(snapshot))
    result = await Runner.run(agent, state)
    if result.interruptions or result.final_output != "finished":
        raise RuntimeError("The approved run did not finish")


def worker(path: Path, snapshot: str, policy: str, cut: str) -> None:
    set_tracing_disabled(True)
    asyncio.run(resume(path, snapshot, policy, cut))


def trial(snapshot: str, policy: str, cut: str) -> tuple[int, int]:
    if policy not in ("retry", "mark_first", "atomic") or cut not in (
        "none",
        "before",
        "after",
    ):
        raise ValueError("Unknown recovery policy or crash point")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "destination.db"
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE attempts (id TEXT)")
            db.execute("CREATE TABLE claimed (id TEXT PRIMARY KEY)")
            db.execute("CREATE TABLE orders (id TEXT)")
            if policy == "atomic":
                db.execute("CREATE UNIQUE INDEX operation ON orders(id)")

        for phase in [cut, "none"] if cut != "none" else ["none"]:
            # Only a spawned child exits abruptly. The parent retains the approved snapshot.
            child = mp.get_context("spawn").Process(
                target=worker, args=(path, snapshot, policy, phase)
            )
            child.start()
            child.join(30)
            if child.is_alive():
                child.kill()
                child.join()
                raise TimeoutError("worker stalled")
            if child.exitcode != (0 if phase == "none" else CRASH):
                raise RuntimeError(f"Unexpected worker exit {child.exitcode}")
            child.close()

        with closing(sqlite3.connect(path)) as db:
            attempts = db.execute("SELECT count(*) FROM attempts").fetchone()[0]
            orders = db.execute("SELECT count(*) FROM orders").fetchone()[0]
            return attempts, orders


def main() -> None:
    set_tracing_disabled(True)
    approved = asyncio.run(prepare())
    print("policy cut attempts orders")
    for strategy in ("retry", "mark_first", "atomic"):
        for boundary in ("none", "before", "after"):
            print(strategy, boundary, *trial(approved, strategy, boundary), flush=True)


if __name__ == "__main__":
    main()
