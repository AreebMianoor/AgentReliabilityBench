"""Reference attempt gate at the model adapter, independent of step middleware."""

import asyncio
import json
import threading
from concurrent.futures import ThreadPoolExecutor

from langchain.agents import create_agent
from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    ModelRetryMiddleware,
    SummarizationMiddleware,
)
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver


class Exhausted(Exception):
    pass


class Budget:
    def __init__(self, cap):
        self.cap = cap
        self.lock = threading.Lock()
        self.events = []
        self.denied = 0

    def reserve(self, purpose):
        with self.lock:
            if len(self.events) >= self.cap:
                self.denied += 1
                raise Exhausted()
            self.events.append(purpose)
            return len(self.events)


@tool
def tick() -> str:
    """Record a synthetic step."""
    return "ok"


class Metered(BaseChatModel):
    budget: Budget
    purpose: str = "step"
    fail_first: int = 0

    @property
    def _llm_type(self):
        return "probe"

    def bind_tools(self, *a, **kw):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kw):
        n = self.budget.reserve(self.purpose)
        if n <= self.fail_first:
            raise ConnectionError("simulated")
        msg = (
            AIMessage(content="summary")
            if self.purpose == "summary"
            else AIMessage(
                content="", tool_calls=[{"name": "tick", "args": {}, "id": str(n)}]
            )
        )
        return ChatResult(generations=[ChatGeneration(message=msg)])


async def test(kind, reverse, cap, use_async):
    b = Budget(cap)
    retry = kind == "retry"
    limit = 2 if retry else 4
    hooks = [ModelCallLimitMiddleware(run_limit=limit)]
    if retry:
        hooks.append(
            ModelRetryMiddleware(
                max_retries=2,
                initial_delay=0,
                jitter=False,
                retry_on=(ConnectionError,),
            )
        )
    else:
        hooks.append(
            SummarizationMiddleware(
                model=Metered(budget=b, purpose="summary"),
                trigger=("messages", 3),
                keep=("messages", 2),
            )
        )
    if reverse:
        hooks.reverse()
    agent = create_agent(
        Metered(budget=b, fail_first=2 if retry else 0),
        tools=[tick],
        middleware=hooks,
        checkpointer=InMemorySaver(),
    )
    cfg = {"configurable": {"thread_id": "fixture"}}
    inp = {"messages": [("user", "go")]}
    status = "returned"
    try:
        if use_async:
            await agent.ainvoke(inp, cfg)
        else:
            agent.invoke(inp, cfg)
    except Exhausted:
        status = "blocked"
    state = await agent.aget_state(cfg)
    count = state.values.get("thread_model_call_count", 0)
    assert len(b.events) <= cap
    if cap == 2:
        assert b.denied >= 1 and len(b.events) == 2
    else:
        assert count == limit
        assert not b.denied and len(b.events) == (4 if retry else 7 + reverse)
    print(
        json.dumps(
            {
                "kind": kind,
                "reverse": reverse,
                "cap": cap,
                "async_mode": use_async,
                "attempts": b.events,
                "denied": b.denied,
                "status": status,
                "logical": count,
            }
        )
    )


async def main():
    for kind in ["retry", "summary"]:
        for reverse in [False, True]:
            for cap in [20, 2]:
                for mode in [False, True]:
                    await test(kind, reverse, cap, mode)
    b = Budget(7)

    def call(i):
        try:
            return b.reserve("step")
        except Exhausted:
            return 0

    with ThreadPoolExecutor(max_workers=16) as pool:
        assert sorted(filter(bool, pool.map(call, range(64)))) == list(range(1, 8))
    assert b.denied == 57
    print(json.dumps({"contenders": 64, "admitted": len(b.events), "denied": b.denied}))


if __name__ == "__main__":
    asyncio.run(main())
