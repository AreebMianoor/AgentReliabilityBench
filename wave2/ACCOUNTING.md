# Decision proposal · LangChain model accounting

[Issue 42603](https://github.com/langchain-ai/langchain/issues/42603) · [Executable prototype](budget.py) · [Raw trials](budget.jsonl)

A request may be retried after an ambiguous failure. A conversation summary can also become part of a saved thread even when the agent has no more steps. An operator deciding whether to retry needs two answers. How far did the workflow progress? How many calls did we authorize? A single step counter cannot answer both.

## Decision

Keep existing run and thread limits backward compatible. Introduce an opt-in attempt budget bound to one invocation, shared by the main model, framework retries, nested model calls and summarizers. Meter inside the model adapter immediately before issuing work, after cache lookup and before a retry can repeat the request. The adapter must report its coverage. A provider SDK that retries internally needs a transport observer or disabled hidden retries before a strict wire-request ceiling can be promised.

| Event | Logical counter | Attempt budget | Spend evidence |
|---|---|---|---|
| Failed model request before a usable result | Existing middleware semantics | One admission | Unknown until reconciled |
| Successful retry | Existing after-model increment | One more admission | Provider usage when present |
| Summary call | No main-step increment | One admission tagged summary | Retain purpose even if later discarded |
| Cached response | Preserve existing semantics | Zero dispatches | Record cache hit |
| Cancellation after dispatch | No synthetic success | No refund | Mark outcome unknown |
| Rejected admission | Unchanged | No debit | Emit denial once |

## Contract and failure policy

- Allocate a run budget from trusted configuration. Keep the counter outside message history. A continuation must explicitly join the same budget or start a new one. For a distributed cap use durable compare-and-increment with a unique admission ID. A Python lock covers only one process.
- Emit a run identifier, logical operation ID, distinct attempt ID, parent attempt, purpose, adapter coverage, result class and usage provenance. Avoid prompts, arguments and raw errors. Replayed telemetry deduplicates on attempt ID. A genuine retry gets a new ID.
- Exhaustion must bypass retry policies. Preserve the last valid checkpoint and pending calls. An optional summary may be deferred only if the original context still fits. Otherwise stop with a resumable budget error. Never silently truncate the conversation.
- Default to observation. Compare both counters, unknown-usage rate, denied operations, completion rate, p95 latency and summary frequency by adapter. Enable enforcement only on measured adapters. Roll back by turning off the attempt cap without changing checkpoint state.
- Before release require sync and async parity, streaming cancellation, cache hits, child agents, persisted summary ordering, internal transport retry coverage, distributed restart and bounded telemetry overhead. Restrict hard-cap claims to verified paths.

## What the prototype establishes

Sixteen runs cross sync and async, both middleware orders, two workloads and two caps. Two initial simulated failures plus two successful steps produce four adapter attempts. At four logical steps, summarization yields seven or eight attempts depending on order. The original [six-attempt case](../cost.jsonl) fails twice **per successful step**. These fixtures intentionally differ.

With two admissions the third attempt is blocked. A separate 64-contender test admits exactly seven and denies 57. The logical field reads the saved thread counter on a fresh thread, since the run field is untracked. The prototype instruments scripted models only. It measures neither invoice totals nor SDK-internal HTTP retries. No change to existing middleware defaults is proposed.
