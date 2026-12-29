import assert from "node:assert/strict";
import { Deferred, Effect } from "effect";
import { make } from "./.upstream/run-coordinator.ts";

const trial = (late: boolean) =>
  Effect.scoped(
    Effect.gen(function* () {
      const started = yield* Deferred.make<void>();
      const closing = yield* Deferred.make<void>();
      const gate = yield* Deferred.make<void>();
      const events: string[] = [];
      let calls = 0;
      const c = yield* make<string, never>({
        drain: () =>
          Effect.gen(function* () {
            events.push("enter");
            if (++calls === 1) {
              yield* Deferred.succeed(started, undefined);
              yield* Effect.never;
            }
          }),
        settled: () =>
          Effect.gen(function* () {
            events.push("settling");
            yield* Deferred.succeed(closing, undefined);
            yield* Deferred.await(gate);
            events.push("settled");
          }),
      });
      yield* c.wake("a");
      yield* Deferred.await(started);
      yield* c.wake("a");
      assert.equal(yield* c.interrupt("a"), true);
      events.push("ack");
      yield* Deferred.await(closing);
      assert.equal(yield* c.isActive("a"), true);
      assert.equal(yield* c.interrupt("a"), false);
      if (late) yield* c.wake("a");
      assert.equal(calls, 1);
      yield* Deferred.succeed(gate, undefined);
      yield* c.awaitIdle("a");
      assert.equal(yield* c.isActive("a"), false);
      assert.equal(calls, late ? 2 : 1);
      if (late) assert(events.lastIndexOf("enter") > events.indexOf("settled"));
      console.log(JSON.stringify({ late, calls, events }));
    }),
  );
async function main() {
  for (let i = 0; i < 5; i++)
    for (const late of [false, true])
      await Effect.runPromise(trial(late).pipe(Effect.timeout("5 seconds")));
}
main().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
