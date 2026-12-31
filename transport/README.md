# How long can a responsive socket hide a stalled answer?

[OpenCode #77397](https://github.com/anomalyco/opencode/issues/77397) asks for separate initial and streaming deadlines. [PR #71875](https://github.com/anomalyco/opencode/pull/71875) addresses progress-based timeouts. This study runs the [TypeScript pool at d9c98b12](https://github.com/anomalyco/opencode/blob/d9c98b12ecf2957d9ad763b4478c4e7e7ec4d828/packages/ai/src/route/transport/websocket-pool.ts#L347-L369), with a synthetic connector and driver. No provider, fallback, Rust implementation or proposed patch is exercised.

With Bun 1.4.4 and Effect 4.1.0, supply a trusted OpenCode checkout with the pinned revision available and dependencies installed from its lockfile. From the benchmark root run:

    TYPECHECK=1 sh transport/run.sh /path/to/opencode > fresh.jsonl
    python3 transport/compare.py fresh.jsonl

The comparison validates all 12 fresh records against the archived records and the inactivity rule before replay. Omitting the path replays archived records only. A ping here is synthetic application data, not a WebSocket control frame.

The script extracts source to a temporary directory and uses installed dependencies from the checkout. The pool has 40 virtual ms to connect and 100 ms of frame inactivity. Each scenario gets a fresh pool. A zero-time clock adjustment drains queued work after injection. Advancing immediately produced artificial delays in early experiments. Five consecutive runs produced identical [records](observed.jsonl). All times are virtual. The test asserts classification, elapsed time, send count and observed frames.

| Scheduled data after request | Pool outcome | Hypothetical policy |
|---|---|---|
| Ack 30, heartbeats 110, 190, 270 | Idle at 370 | First output timeout at 150 |
| Text 20, heartbeats 100, 180 | Idle at 280 | Progress timeout at 120 |
| Ack 30, heartbeat 110, text 190, done 250 | Success at 250 | First output timeout at 150 |
| Ack 30, tool 80, done 160 | Success at 160 | Success at 160 |

The Python comparison replays **scheduled** events, including frames that would arrive after the pool stopped. It gives text or tool output 150 ms from send, then 100 ms between progress events. Completion counts as success before expiry. A tie goes to expiry. Acknowledgement alone never extends this budget. Raising the first budget to 200 saves the slow success. The numbers separate behaviors and cannot calibrate production defaults. A timeout after send leaves the provider outcome uncertain. There is no automatic retry in this fixture.

Next validation would use a real provider decoder with synthetic protocol events, including reasoning, fragmented tool arguments and cancellation. No upstream behavior changes here.
