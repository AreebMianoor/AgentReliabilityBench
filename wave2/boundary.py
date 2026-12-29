"""Compare tool-body acknowledgement with a graph-emitted tool update."""

import asyncio
import json

from graph import (
    AIMessage,
    InMemorySaver,
    ToolMessage,
    Validator,
    create_agent,
    missing,
    tool,
)


async def check(mode, barrier):
    ready, entered, release = [asyncio.Event() for _ in range(3)]
    effects = []

    @tool
    async def fast() -> str:
        """Apply a synthetic effect."""
        effects.append("fast")
        if barrier == "body":
            ready.set()
        return "ok"

    @tool
    async def slow() -> str:
        """Hold a second task."""
        entered.set()
        await release.wait()
        return "ok"

    model = Validator(
        messages=iter(
            [
                AIMessage(
                    content="",
                    tool_calls=[
                        {"name": n, "id": n, "args": {}} for n in ("fast", "slow")
                    ],
                ),
                AIMessage(content="done"),
            ]
        )
    )
    g = create_agent(model, tools=[fast, slow], checkpointer=InMemorySaver())
    cfg = {"configurable": {"thread_id": "one"}}

    async def consume():
        async for update in g.astream(
            {"messages": [("user", "start")]},
            cfg,
            durability=mode,
            stream_mode="updates",
        ):
            for m in update.get("tools", {}).get("messages", []):
                if isinstance(m, ToolMessage) and m.tool_call_id == "fast":
                    ready.set()

    task = asyncio.create_task(consume())
    try:
        await asyncio.wait_for(asyncio.gather(entered.wait(), ready.wait()), 5)
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        else:
            raise AssertionError("expected cancellation")
    pending = missing((await g.aget_state(cfg)).values["messages"])
    release.set()
    result = await g.ainvoke(None, cfg, durability=mode)
    assert result["messages"][-1].content == "done" and not missing(result["messages"])
    assert len(effects) == 1 + ("fast" in pending)
    if barrier == "update":
        assert pending == ["slow"]
    print(
        json.dumps(
            {
                "mode": mode,
                "barrier": barrier,
                "pending": pending,
                "effects": len(effects),
            }
        )
    )


async def main():
    for _ in range(5):
        for mode in ("sync", "async", "exit"):
            for barrier in ("body", "update"):
                await asyncio.wait_for(check(mode, barrier), 10)


if __name__ == "__main__":
    asyncio.run(main())
