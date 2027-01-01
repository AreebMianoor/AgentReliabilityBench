# One order, wrong worker

**Measuring execution integrity after AI agent cancellation**

Areeb Mianoor · Independent technical report · January 1, 2027

[Source and data at v0.5.1](https://github.com/AreebMianoor/AgentReliabilityBench/tree/v0.5.1) · [Proposed evaluation rules](https://areebmianoor.github.io/AgentReliabilityBench/specification.html)

## Abstract

An agent dispatches an order. Its caller cancels, a replacement takes over, and the application finds one receipt. That receipt can conceal a stale write. In 10 forced handoffs using only a unique operation key, a worker that had lost ownership created the only receipt every time. Checking ownership inside the write transaction rejected the stale attempt in all 10 matched handoffs. Both policies ended with one row. We describe a test that distinguishes these outcomes and report how the recovery path changes model use.

## 1 · Question and related work

Does a duplicate check tell us whether an authorized worker completed a tool action? The distinction matters when reassignment revokes the previous worker's authority. Some applications deliberately allow an already dispatched request to finish. Our ownership rule applies to systems promising revocation at handoff.

[Fencing tokens in distributed locking](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html) address stale writers at the storage boundary. Li's [LIMBO study](https://arxiv.org/abs/2609.29095) examines duplicate effects under uncertain tool outcomes. Our narrower contribution is a repeatable schedule that records the writer and the authorized owner together across two SDK adapters. We do not claim to have invented fencing or to compare model intelligence.

## 2 · Experimental design

The [runner](https://github.com/AreebMianoor/AgentReliabilityBench/blob/v0.5.1/conformance/live.py) uses OpenAI Agents SDK 0.30.0 and Pydantic AI Slim 2.85.0. Both execute real orchestration with scripted model responses. A synthetic order uses one immutable key. Each trial starts with fresh SQLite state and two processes using separate connections.

The design crosses two SDKs, two destination policies, seven schedules and five repetitions. The schedules are uninterrupted completion, cancellation inside the model, cancellation before dispatch, accepted work awaiting commit, committed work awaiting return, receipt lookup and receipt-directed answer recovery. The resulting 140 records are repeated executions of 28 conditions. Repeats measure consistency under a fixed schedule.

In the decisive schedule the original worker acknowledges dispatch. The caller cancels, the tool cleans up, and ownership advances from 1 to 2. We let worker 1 reach the destination first. Both policies take the same SQLite write lock. One enforces uniqueness alone. The other also checks the current epoch before inserting. Each receipt records the attempt epoch and the owner in that transaction. The application explicitly starts recovery.

## 3 · What the receipt shows

| In-flight policy | Trials | One row | Writer and owner | Stale writes |
|---|---:|---:|---|---:|
| Unique key | 10 | 10 | 1 and 2 | 10 |
| Unique key plus owner check | 10 | 10 | 2 and 2 | 0 |

All 140 trials ended with one row. The 20 in-flight trials isolate the policy difference. When the first worker committed before transfer, its receipt recorded 1 and 1. That valid receipt would be misclassified if a verifier compared the writer to the later owner. An audit therefore needs ownership at commit.

A separate [PostgreSQL experiment](https://github.com/AreebMianoor/AgentReliabilityBench/blob/v0.5.1/DELIVERY.md) crossed five policies and five schedules with five repetitions each. In the lost-acknowledgment schedule an ownership check alone allowed two rows. Combining it with uniqueness left one. This is a separate experiment with a different workload.

## 4 · Recovery cost and a downstream control

Across 20 matched pairs, repeating the request after commit entered the scripted model 60 times. Verifying the receipt and starting a fresh answer step entered it 40 times. Both produced the same scripted answer. The second path skipped 20 tool invocations. It assumes a trusted matching receipt and a final answer that needs no additional tools. These counts include interrupted callbacks and cannot estimate token charges or latency.

A separate [Pipecat loopback study](https://github.com/AreebMianoor/AgentReliabilityBench/blob/v0.5.1/DELIVERY.md) illustrates why the observation point matters. In the partial disconnect case, the original revision delivered a phrase twice in five of five trials. The candidate revision delivered it once in five of five and surfaced a recoverable error. The difference was 960 ms of reference audio. No live call or listener assessment was involved.

## 5 · Threats to validity and falsification

These schedules deliberately let the old worker try first. They do not estimate how often that happens in production. Both adapters share a coordinator and storage implementation. The causal intervention is at the destination. The results do not establish a defect in either SDK. SQLite serializes writes and the experiment excludes network partitions, remote providers, clock drift and multi-host failover.

The control matters. If disabling the ownership check leaves all fenced outcomes intact, the test has failed to exercise the intended boundary. If the original worker is allowed to commit before transfer, the expected verdict reverses. A new implementation should report both schedules, including failed or missing trials.

## 6 · Reproducibility and disclosure

Inspect [140 records](https://github.com/AreebMianoor/AgentReliabilityBench/blob/v0.5.1/conformance/live.jsonl) and the [offline verifier](https://github.com/AreebMianoor/AgentReliabilityBench/blob/v0.5.1/conformance/verify_live.py). From a clean checkout of current main, run `sh repro/run.sh` with Linux containers. The runner was added after v0.5.1. It compares fresh traces byte for byte and requires exactly ten changes in a second run with fencing disabled. [Report a mismatch](https://github.com/AreebMianoor/AgentReliabilityBench/issues/new?template=reproduction.md).

All inputs were synthetic. AI assistance was used for engineering, analysis and writing. This is a project technical report. External reproduction and peer review remain pending.
