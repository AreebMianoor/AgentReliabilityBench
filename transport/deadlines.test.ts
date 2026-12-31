import { appendFileSync } from "node:fs"
import { expect } from "bun:test"
import { Clock, Effect, Fiber, Queue, Stream } from "effect"
import { Headers } from "effect/http"
import { WebSocketPool } from "../src/route/transport/websocket-pool.js"
import { it } from "./lib/effect.js"
import { TestClock } from "effect/testing"

// Timestamps are virtual milliseconds since send. The driver treats only "done" as terminal.
const plans = [
  ["connect", [], 40, "connect-timeout"],
  ["no-frame", [], 100, "idle-timeout"],
  ["ack-only", [[30, "ack"]], 130, "idle-timeout"],
  ["partial", [[30, "ack"], [80, "text"]], 180, "idle-timeout"],
  ["heartbeats", [[30, "ack"], [110, "ping"], [190, "ping"], [270, "ping"]], 370, "idle-timeout"],
  ["slow-success", [[30, "ack"], [110, "ping"], [190, "text"], [250, "done"]], 250, "ok"],
  ["normal", [[20, "ack"], [40, "text"], [50, "done"]], 50, "ok"],
  ["ack-stall", [[30,"ack"], [131,"text"]], 130, "idle-timeout"],
  ["mid-stall", [[30,"ack"], [80,"text"], [181,"done"]], 180, "idle-timeout"],
  ["tool", [[30,"ack"], [80,"tool"], [160,"done"]], 160, "ok"],
  ["heartbeat-after-text", [[20,"text"], [100,"ping"], [180,"ping"]], 280, "idle-timeout"],
  ["late", [[101, "done"]], 100, "idle-timeout"],
] as const

for (const [name, plan, end, expected] of plans) {
  it.effect(name, () => Effect.gen(function* () {
    const queue = yield* Queue.unbounded<string>()
    const observed: string[] = []
    let sends = 0
    const pool = yield* WebSocketPool.make({
      fallback: "never", connectTimeout: 40,
      connector: {
        connect: () => name === "connect" ? Effect.never : Effect.succeed({
          send: () => Effect.sync(() => { sends++ }),
          receive: Stream.fromQueue(queue),
          close: Queue.shutdown(queue),
        }),
      },
    })
    const start = yield* Clock.currentTimeMillis
    const call = Effect.gen(function* () {
      const execution = yield* WebSocketPool.executor(pool, {session: name, idleTimeout: 100}).execute({
        connect: {url: "wss://fixture.invalid", headers: Headers.empty},
        fallback: () => Stream.die("unexpected fallback"),
        driver: {
          create: () => Effect.succeed({message: "synthetic", mode: "full" as const}),
          observe: (_, frame) => Effect.sync(() => {
            observed.push(frame)
            return {type: frame === "done" ? "completed" as const : "frame" as const, frame}
          }),
        },
      })
      yield* Stream.runDrain(execution.frames.pipe(Stream.onEnd(execution.complete)))
      return "ok"
    }).pipe(Effect.scoped, Effect.catch(e => Effect.succeed(e.reason._tag === "Network" ? e.reason.code : "other")))
    const fiber = yield* Effect.gen(function* () {
      const result = yield* call
      return {result, elapsed: (yield* Clock.currentTimeMillis) - start}
    }).pipe(Effect.forkChild({startImmediately:true}))
    let last = 0
    for (const [ms, frame] of plan) {
      yield* TestClock.adjust(ms - last)
      yield* Queue.offer(queue, frame)
      yield* TestClock.adjust(0)
      if (ms < end) expect(observed.at(-1)).toBe(frame)
      last = ms
    }
    yield* TestClock.adjust(500)
    const outcome = yield* Fiber.join(fiber)
    expect(outcome).toEqual({result:expected, elapsed:end})
    expect(sends).toBe(name === "connect" ? 0 : 1)
    expect(observed).toEqual(plan.filter(([ms]) => ms <= end).map(([,frame]) => frame))
    const line = JSON.stringify({name, plan, ...outcome, sends, observed})
    if (process.env.ARB_CAPTURE === "1") appendFileSync("records.jsonl", line + "\n")
    else console.log(line)
  }))
}
