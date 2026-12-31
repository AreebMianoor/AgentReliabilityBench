"""Run in a Pipecat checkout with its test helpers on PYTHONPATH."""

import asyncio
import json
import sys
import wave
from pathlib import Path

from pipecat.frames.frames import (
    InterruptionFrame,
    OutputAudioRawFrame,
    TTSAudioRawFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.services.settings import TTSSettings
from pipecat.services.tts_service import TTSService
from pipecat.tests.utils import WaitUntilFrame, run_test
from pipecat.transports.base_output import BaseOutputTransport
from pipecat.transports.base_transport import TransportParams
from tests.test_openai_responses_websocket import (
    ConnectionClosedError,
    FakeResponsesWebsocket,
    _answer,
    _assistant,
    _delta,
    _service,
    _turn,
    _user,
    errors,
    fake_responses_websocket,
)

FIRST = "Your order is ready."
NEXT = "Please come to the front desk."
A = Path("first.pcm").read_bytes()
B = Path("next.pcm").read_bytes()
BLOCK = 1280  # 40 ms at 16 kHz, signed 16-bit mono


class ReplySocket(FakeResponsesWebsocket):
    async def send(self, message):
        request = json.loads(message)
        if request.get("type") == "response.create":
            next_turn = '"where"' in json.dumps(request["input"])
            self.replies.append(
                _answer("r2" if next_turn else "retry", NEXT if next_turn else FIRST)
            )
        await super().send(message)


class Speech(TTSService):
    def __init__(self, silent):
        self.silent = silent
        super().__init__(
            settings=TTSSettings(model=None, voice=None, language=None),
            push_start_frame=True,
            push_stop_frames=True,
            stop_frame_timeout_s=0.05,
            sample_rate=16000,
        )
        self.spoken = []

    async def run_tts(self, text, context_id):
        self.spoken.append(text.strip())
        data = {FIRST: bytes(len(A)) if self.silent else A, NEXT: B}[text.strip()]
        yield TTSAudioRawFrame(
            audio=data, sample_rate=16000, num_channels=1, context_id=context_id
        )


class Output(BaseOutputTransport):
    def __init__(self, writer, interrupt):
        super().__init__(
            TransportParams(
                audio_out_enabled=True,
                audio_out_sample_rate=16000,
                audio_out_end_silence_secs=0,
                audio_out_skip_pacing=True,
            )
        )
        self.writer = writer
        self.interrupt = interrupt
        self.blocked = False
        self.interrupted = asyncio.Event()
        self.count = 0

    async def start(self, frame):
        await super().start(frame)
        await self.set_transport_ready(frame)

    async def process_frame(self, frame, direction):
        await super().process_frame(frame, direction)
        if isinstance(frame, InterruptionFrame):
            self.interrupted.set()

    async def write_frame(self, frame):
        if isinstance(frame, OutputAudioRawFrame):
            if self.interrupt and self.count == 3 and not self.blocked:
                self.blocked = True
                await asyncio.wait_for(self.interrupted.wait(), 4)
            self.writer.write(frame.audio)
            await self.writer.drain()
            self.count += 1
        return True


async def trial(case, version, repeat):
    received = bytearray()
    done = asyncio.Event()

    async def collect(reader, writer):
        try:
            while data := await reader.read(4096):
                received.extend(data)
        finally:
            writer.close()
            await writer.wait_closed()
            done.set()

    server = await asyncio.start_server(collect, "127.0.0.1", 0)
    async with server:
        _, writer = await asyncio.open_connection(
            "127.0.0.1", server.sockets[0].getsockname()[1]
        )
        try:
            speech = Speech(case == "silence")
            transport = Output(writer, case in ("interrupt", "combined"))
            error = ConnectionClosedError(None, None)
            later = _answer("r2", NEXT)
            if case in ("partial", "before", "combined"):
                first = FakeResponsesWebsocket(
                    [_delta(FIRST), error] if case != "before" else [error]
                )
                second = ReplySocket()
                sockets = [first, second]
            else:
                sockets = [FakeResponsesWebsocket(_answer("r1", FIRST), later)]
            frames = [_turn(_user("status"))]
            if case in ("interrupt", "combined"):
                frames += [
                    WaitUntilFrame(
                        lambda: transport.blocked and len(received) == 3 * BLOCK, 3
                    ),
                    InterruptionFrame(),
                    WaitUntilFrame(lambda: transport.interrupted.is_set(), 3),
                ]
            else:
                frames += [WaitUntilFrame(lambda: len(received) >= len(A), 3)]
            frames.append(_turn(_user("status"), _assistant(FIRST), _user("where")))
            with fake_responses_websocket(*sockets):
                _, upstream = await run_test(
                    Pipeline([_service(), speech, transport]), frames_to_send=frames
                )
        finally:
            writer.close()
            await writer.wait_closed()
            await asyncio.wait_for(done.wait(), 3)
    prefix = A[: 4 * BLOCK] if case in ("interrupt", "combined") else A
    if case == "silence":
        prefix = bytes(len(A))
    duplicated = case == "partial" and version == "before"
    expected = prefix + (A if duplicated else b"") + B
    print(
        case,
        speech.spoken,
        [len(s.requests) for s in sockets],
        len(received),
        len(expected),
        errors(upstream),
        file=sys.stderr,
    )
    assert received == expected
    assert received.count(B) == 1
    if case in ("partial", "combined"):
        assert len(sockets[1].requests) == (1 if version == "patched" else 2)
        assert any("partial response text" in e for e in errors(upstream)) == (
            version == "patched"
        )
    else:
        assert not errors(upstream)
    assert transport.interrupted.is_set() == (case in ("interrupt", "combined"))
    if repeat == 0:
        with wave.open(f"{version}-{case}.wav", "wb") as out:
            out.setparams((1, 2, 16000, 0, "NONE", ""))
            out.writeframes(received)
    return dict(
        case=case,
        version=version,
        repeat=repeat,
        bytes=len(received),
        copies=received.count(A),
        followups=received.count(B),
        writes=transport.count,
        interrupted=transport.interrupted.is_set(),
        requests=[len(s.requests) for s in sockets],
        errors=len(errors(upstream)),
    )


async def main():
    if not __debug__:
        raise SystemExit("Run without -O")
    if (
        len(sys.argv) != 3
        or sys.argv[1] not in ("before", "patched")
        or not sys.argv[2].isdecimal()
        or int(sys.argv[2]) < 1
    ):
        raise SystemExit("Usage: delivery.py {before|patched} POSITIVE_REPEAT_COUNT")
    version = sys.argv[1]
    for repeat in range(int(sys.argv[2])):
        for case in ("normal", "before", "partial", "interrupt", "combined", "silence"):
            row = await asyncio.wait_for(trial(case, version, repeat), 10)
            print(json.dumps(row), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
