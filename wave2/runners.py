"""Model-free cancellation checks for two real agent runners."""

import asyncio
import json

from agents import (
    Agent,
    Model,
    ModelResponse,
    Runner,
    Usage,
    function_tool,
    set_tracing_disabled,
)
from openai.types.responses import (
    ResponseFunctionToolCall,
    ResponseOutputMessage,
    ResponseOutputText,
)
from pydantic_ai import Agent as PydanticAgent
from pydantic_ai.messages import ModelResponse as Reply
from pydantic_ai.messages import TextPart, ToolCallPart
from pydantic_ai.models.function import FunctionModel


class Scripted(Model):
    def __init__(self):
        self.step = 0

    async def get_response(self, *args, **kwargs):
        self.step += 1
        if self.step == 1:
            out = ResponseFunctionToolCall(
                name="record", arguments="{}", call_id="fixture", type="function_call"
            )
        else:
            out = ResponseOutputMessage(
                id="m",
                role="assistant",
                type="message",
                status="completed",
                content=[
                    ResponseOutputText(text="done", annotations=[], type="output_text")
                ],
            )
        return ModelResponse(output=[out], usage=Usage(), response_id=None)

    def stream_response(self, *a, **kw):
        raise NotImplementedError


async def trial(framework, phase):
    entered, release = asyncio.Event(), asyncio.Event()
    events = []
    ledger = set()

    async def record() -> str:
        """Apply one synthetic operation with a stable business key."""
        events.append("start")
        try:
            if phase == "before":
                entered.set()
                await release.wait()
            events.append("attempt")
            ledger.add("order-1")
            entered.set()
            await release.wait()
            return "ok"
        finally:
            events.append("cleanup")

    async def run():
        if framework == "openai":
            a = Agent(name="test", model=Scripted(), tools=[function_tool(record)])
            return (await Runner.run(a, "go")).final_output

        async def reply(messages, info):
            return Reply(
                parts=[
                    ToolCallPart("record", {}, tool_call_id="fixture")
                    if len(messages) == 1
                    else TextPart("done")
                ]
            )

        a = PydanticAgent(FunctionModel(reply), tools=[record], retries=0)
        return (await a.run("go")).output

    if phase != "control":
        task = asyncio.create_task(run())
        try:
            await asyncio.wait_for(entered.wait(), 5)
        finally:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                events.append("cancelled")
            else:
                raise AssertionError("cancellation swallowed")
        assert events[-2:] == ["cleanup", "cancelled"], events
    release.set()
    assert await run() == "done"
    assert len(ledger) == 1 and events.count("attempt") == 1 + (phase == "after")
    print(
        json.dumps(
            {
                "framework": framework,
                "phase": phase,
                "events": events,
                "committed": len(ledger),
            }
        )
    )


async def main():
    set_tracing_disabled(True)
    for _ in range(5):
        for framework in ("openai", "pydantic"):
            for phase in ("control", "before", "after"):
                await asyncio.wait_for(trial(framework, phase), 12)


if __name__ == "__main__":
    asyncio.run(main())
