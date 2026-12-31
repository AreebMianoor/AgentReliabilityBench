# What Happens When an AI Agent Stops Waiting?

**Areeb Mianoor** · December 30, 2026 · [AgentReliabilityBench](../README.md) / Research note 01

At 10.390 seconds, the runner returned. At 16.570 seconds, the gateway reported that a plugin reload had applied. At 28.028 seconds, a tool from the old run finished.

Where would you put the Retry button?

I set up that run with an intentionally uncooperative tool. It saw the abort signal within two milliseconds of the deadline and let its timer finish anyway. The model ran on loopback. The gateway was real. The tool couldn't charge a card or send a message. That's precisely why I could afford to let it run to the end.

The interesting interval is the **17.638 seconds** between the runner returning and the tool finishing. A user could reasonably believe the first attempt was over throughout that interval. An operator looking at the reload log could reach the same conclusion. Both would be making a decision about work they could no longer see.

## A timeout has several witnesses

Here are two runs of the same [OpenClaw gateway fixture](../wave2/gateway.py). Times are seconds since runner entry. I changed the synthetic tool delay.

| Observed event | 14 s tool | 24 s tool |
|---|---:|---:|
| Tool entered | 3.608 | 4.027 |
| Deadline fired | 9.991 | 9.989 |
| Tool observed abort | 9.995 | 9.991 |
| Runner returned | 10.452 | 10.390 |
| Reload applied | 16.838 | 16.570 |
| Drain reported | 17.615 · true | 24.996 · false |
| Tool finished | 17.608 | 28.028 |
| Last observed lease released | 17.614 | 28.065 |

[Raw event sequences, including the uninterrupted control](../wave2/gateway.jsonl)

In the shorter run, the tool finished seven milliseconds before drain reported success. In the longer one, drain reported failure while the tool was still running. Neither run reproduced a successful drain followed by a late write. Neither started a second tool. These are two instrumented examples, too few to estimate a latency distribution or explain the [original six-minute report](https://github.com/openclaw/openclaw/issues/235659#issuecomment-8238765072).

The first version of my experiment had a weaker design. A mock runner tried to dispatch a second tool after the first finished. With the abort signal connected, the wrapper rejected that dispatch in five out of five trials. With the signal deliberately disconnected, the second tool ran in all five. The real gateway never requested a second model turn on timeout. The [forced dispatch](../claw.jsonl) tested a guard that the gateway runs never reached. Keeping both experiments makes that distinction visible.

## Move the cancellation point by one event

Now imagine that the first tool finished its write. The process that called it still needs to learn what happened and save enough information to continue.

I gave a LangGraph agent two parallel tools. The fast one recorded a synthetic effect. The slow one waited at a barrier. In the first experiment I cancelled as soon as the effect was visible and the sibling was blocked. In the second I waited until the graph emitted the fast tool's update. Then I resumed the same thread.

| When cancellation began | sync | async | exit |
|---|---:|---:|---:|
| Fast tool recorded the effect | 0/5 | 0/5 | **5/5** |
| Graph emitted the update | 0/5 | 0/5 | **0/5** |

Each cell counts resumes that repeated the fast effect. [Probe](../wave2/boundary.py) · [30 observations](../wave2/boundary.jsonl)

It would be easy to read the top row as a recommendation to switch durability modes. A smaller [runtime test](../wave2/langgraph.patch) changed my interpretation. I held the fast task *inside the node* after its effect and before it could return. Now all three modes repeated the effect on resume. When I let the task finish and observed its update, all three skipped it.

The first experiment contains a race. The second controls which side of the return boundary the task is on. Neither simulates a machine losing power. An emitted update is a useful experimental marker and offers no general guarantee about a remote store surviving a crash.

## What exactly ran twice?

A second copy of a tool result in model input is easy to mistake for a second execution. I tested that distinction separately in the [OpenAI Agents SDK](https://github.com/openai/openai-agents-python/issues/7096#issuecomment-8195550113). A counted tool ran once. Its output reappeared in the next model input in eight of eight immediate cancellations, including after a JSON round trip. It reappeared in zero of eight after-turn cancellations and zero of four uninterrupted controls. This measures the SDK request boundary. A remote service could handle repeated input differently.

In another experiment I made the caller explicitly retry after cancellation in both the OpenAI Agents SDK and Pydantic AI. Across ten post-effect cases, the tool made two attempts against one synthetic operation key. The fixture retained one unique key. The caller initiated the retry and the fixture supplied deduplication. [Runner code](../wave2/runners.py) · [Event logs](../wave2/runners.jsonl)

The distinction matters in a voice pipeline too. If a connection drops after text has already reached speech synthesis, replaying the answer can repeat words even when no business operation runs twice. The [Pipecat regression](https://github.com/pipecat-ai/pipecat/pull/7754) checks emitted text and reconnect requests. It stops short of measuring audible playback.

## A recovery contract I would ship

Suppose a support agent submits a replacement order. Before dispatch, save the operation ID alongside the order, the requested action and a digest of its arguments. Give each execution attempt its own ID. If the customer later asks for another replacement, that is a new operation, even if every other field matches.

| What the destination can establish | What the agent should do |
|---|---|
| A matching operation committed | Attach the receipt to the pending call and continue. |
| Work is still running | Show “Checking previous request” and wait for its outcome. |
| No effect occurred and the first attempt can no longer commit | Retry under the same operation ID with a fresh attempt ID. |
| Outcome unknown, destination enforces atomic idempotency | Resubmit the same payload under the same key within its retention window. |
| Outcome unknown, no reliable deduplication | Hold the action for reconciliation. Preserve the history. |

A lookup returning “not found” can race a late commit. A local record written after the external call can also be lost in exactly the gap it was intended to eliminate. The strongest place to enforce uniqueness is the system that owns the effect. When the system cannot do that, the product needs a visible unresolved state.

I would log the operation ID, attempt ID, dispatch, observed abort, runner return, handler completion and destination receipt. Keep raw prompts and tool arguments out of this event stream. With those events, an operator can ask which handlers were still active when a retry was admitted.

## The same measurement problem turns up in cost

A workflow may advance two steps while making six model attempts. In the [first LangChain fixture](../cost.jsonl), each successful step followed two simulated failures. In a [second fixture](../wave2/budget.jsonl), two failures occurred across the entire run, so the same two successful steps took four attempts. The different failure schedules explain the different totals.

An adapter can reserve capacity before dispatch. It cannot infer what a provider billed after a lost response. I would keep a workflow limit, an attempt budget and a usage ledger separately. The [prototype](../wave2/ACCOUNTING.md) admitted seven of 64 concurrent contenders for seven slots in one process. A distributed deployment would need atomic coordination and visibility into SDK retries.

## The test I would add first

Block a tool immediately after it records an effect. Cancel the caller. Resume the thread. Count external effects, model inputs and attempts independently. Then move the barrier past the recorded result and run it again.

If those two tests produce different answers, you have found a decision your retry policy already makes, whether anyone wrote it down or not.

---

[Reproduce the experiments](../wave2/README.md) · [Browse all datasets](../README.md) · [Upstream work](../UPSTREAM.md)

These experiments use synthetic inputs and version-specific implementations. The SDK checkpoint and Pipecat results are separate from the benchmark's 182 records. AI assistance was used for implementation, analysis and editing.
