# Cancellation, recovery and evidence freshness

A tool can record a business action before a framework records the result. A scheduler can return before the tool stops. A retriever can keep returning plausible answers while silently excluding refreshed evidence. These experiments separate those events so operators can decide when to retry, reconcile or rebuild.

All inputs are synthetic. Counts describe the pinned fixtures. The scenarios exercise different contracts and cannot be combined into a framework ranking.

## 1 · LangGraph — when is replay possible?

[Upstream test patch](langgraph.patch) · [Agent test](boundary.py) · [30 traces](boundary.jsonl) · [Issue 10358](https://github.com/langchain-ai/langgraph/issues/10358)

| Signal used to cancel a two-call agent run | sync replays | async replays | exit replays |
|---|---:|---:|---:|
| Fast tool recorded its action, second tool blocked | 0/5 | 0/5 | 5/5 |
| Graph emitted fast ToolMessage, second tool blocked | 0/5 | 0/5 | 0/5 |

The first row is timing sensitive. The only change between rows is the barrier used by the caller. The original effect marker precedes tool return. It proves an effect occurred, without proving its result was checkpointed. Waiting for an update narrowed the window in this fixture. An update alone is not a general durable-commit guarantee.

The upstream patch isolates the runtime using two parallel Send tasks and no model. Holding a task **inside** the node after the effect but before return produces replay in all three modes. Cancelling after the completed update preserves the sibling in all three. The tests inspect pending tasks, invocation counts, final state and absence of remaining work. They cover cooperative cancellation and in-memory recovery, excluding process death and external persistence.

Apply from [LangGraph 5069018](https://github.com/langchain-ai/langgraph/commit/5069018864d5f07dd862dce5deceed63de5523da) with `git apply /path/to/langgraph.patch`. In libs/langgraph run `make format`, `make lint` and `NO_DOCKER=true TEST="tests -q --disable-warnings" make test`. Observed 3,534 passed, 75 skipped, 58 snapshots passed. Six new cases passed. Docker integrations were outside this run.

**Operational decision.** Persist a business operation ID before starting a side effect. On resume, reconcile any ambiguous outcome against that ID. Use a destination uniqueness constraint or atomic idempotency mechanism. Never use a new execution ID as the deduplication key for the same operation.

## 2 · LlamaIndex — an incomplete result can look healthy

[Documentation and regression patch](llama-index.patch) · [Membership probe](membership.py) · [10 traces](membership.jsonl)

[VectorStoreIndex.as_retriever](https://github.com/run-llama/llama_index/blob/84453fa82764fb8053e4ab9e32d68be486f1230d/llama-index-core/llama_index/core/indices/vector_store/base.py#L112-L124) materializes node IDs at construction. VectorIndexRetriever retains the list and passes it to each query. SimpleVectorStore intersects candidate IDs with that list. A metadata-only replacement can retire the old ID.

The old retriever still returned the stable sibling while excluding the refreshed document. In both sync and async probes, changing only the ID list on a private fixture restored parity with a rebuilt retriever. Tests cover unchanged input, metadata, content, insertion, filtered documents, deletion and another index in the same store. Mock embeddings and a high top-k keep ranking out of the comparison.

**Contract assessment.** Snapshot behavior follows the implementation. The inspected method offers no explicit live-refresh guarantee. Classify this as an undocumented freshness limitation pending maintainer confirmation. The patch documents rebuilding and tests the refreshed result without locking in stale behavior. Eight tests passed in tests/indices/vector_store/test_retrievers.py on the linked revision with runtime warnings treated as errors.

**Operational decision.** Build the next retriever with identical filters and options after successful ingestion. Verify revision coverage and exclusion of out-of-scope documents before swapping it into service. A shared store can invalidate the old view during refresh. For atomic cutovers, stage an independent index version and retain the previous version through rollback. Do not remove the ID restriction or mutate a shared private field.

## 3 · LangChain — cost control

[Decision proposal](ACCOUNTING.md) · [Attempt gate](budget.py) · [16 agent traces and one concurrency check](budget.jsonl)

Preserve step limits and enforce an optional separate admission budget at the adapter. The fixture uses real middleware and scripted models. A process-local lock admits seven of 64 contenders for seven slots. This is a reference implementation for discussion, with no distributed or billing guarantee.

## 4 · OpenClaw — execution after timeout

[Gateway fixture](gateway.py) · [Version-checked instrumentation](observe.mjs) · [Gateway traces](gateway.jsonl) · [Timeout report](https://github.com/openclaw/openclaw/issues/235659) · [Lease report](https://github.com/openclaw/openclaw/issues/234224)

A real 2026.12.21 gateway runs one isolated scheduled agent job per temporary home. A loopback model sends a structured dispatch to a synthetic plugin. The first tool records abort but deliberately finishes its timer. A subsequent model turn would request the second tool. The harness disables the plugin after the isolated runner returns and observes replacement plus hot reload. Node load hooks instrument in memory. No installed source is changed.

Times are elapsed ms relative to runner entry. Drain fields are aborted, drained and forceCleared in order. Lease IDs are process-local correlation IDs. The observer covers prepared model runtime leases created through the instrumented factory. It cannot inventory every reference from an external plugin.

| Tool delay | Deadline | Runner returned | Reload applied | Tool finished | Last release | Drain outcome |
|---|---:|---:|---:|---:|---:|---|
| 10 ms | — | 7,058 | 9,150 | 6,323 | 7,058 | — |
| 14 s | 9,991 | 10,452 | 16,838 | 17,608 | 17,614 | false / true / false |
| 24 s | 9,989 | 10,390 | 16,570 | 28,028 | 28,065 | false / false / false |

The normal control enters both tools. Neither timeout enters the second handler. The model never receives a second turn in the timeout cases, so the earlier [forced-dispatch probe](../probe.mjs) remains a separate guard test. Reload applied and every observed lease released. Neither a permanent leak nor the reported six-minute delay was reproduced. A log indicating reload applied does not establish that prior work has ended. Correlate tool settlement, runner completion, drain and lease release before retrying. Log hooks add overhead. These timings are observations, not performance thresholds.

## 5 · New framework coverage

| Subject | Cases | Finding |
|---|---:|---|
| [OpenAI Agents SDK 0.30.0 and Pydantic AI 2.85.0](runners.py) | 30 | Each runner completed cleanup before cancellation propagated. Explicit caller retry after an effect produced two attempts and one unique key in all 10 post-effect cases. |
| [OpenCode v2.2.7](coordinator.ts) | 10 | Interrupt acknowledgement preceded idle. Prior queued wakes were discarded. A new wake during settlement ran once after cleanup in 5/5 trials. |

[Agent traces](runners.jsonl) · [Coordinator traces](coordinator.jsonl)

The agent fixtures use scripted models and a set as a simulated destination. Retry is caller-initiated. No automatic retry or durable exactly-once claim follows. OpenCode uses the [actual coordinator source](https://github.com/anomalyco/opencode/blob/fedc6f208aa2bd54c1019227214568083f6380ad/packages/core/src/session/run-coordinator.ts) with Effect 4.1.0. It runs the module in isolation, without creating a user session or testing the UI, server transport or restart recovery.

## Replay on Linux

Use Python 3.12 and Node 24.24.0. Start at the repository root. Use a clean host with no provider keys. Allow package installation and the pinned source download. The gateway requires loopback sockets, temporary storage and sufficient memory. The default replay skips the heavier gateway. Never run with Python assertions disabled.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm ci --ignore-scripts --no-audit --no-fund
cd wave2
python3 -m venv .agents
.agents/bin/python -m pip install -r agents.txt
npm ci --ignore-scripts --no-audit --no-fund
sh replay.sh
# Include the gateway in a separate run
GATEWAY=1 sh replay.sh
```

The two Python environments isolate SDK dependency versions. The replay checks deterministic logs, validates the upstream OpenCode file digest and runs ordering assertions for concurrent events. Gateway timings and resource counts can vary. Inspect mismatches before updating expected traces. A failed gateway run retains its temporary diagnostic directory, which may contain local credentials. Share only normalized results.
