# AgentReliabilityBench

[Read the technical paper](https://areebmianoor.github.io/AgentReliabilityBench/paper.html) · [Execution integrity draft 0.1](spec/README.md) · [Install the CLI and GitHub Action](tools/guide.md) · [Discussion drafts](community/discussions.md)

[Contribute](CONTRIBUTING.md) · [Choose a starter brief](community/README.md) · [Reproduce in Docker](repro/README.md) · [Community dashboard](https://areebmianoor.github.io/AgentReliabilityBench/community.html)

## Transaction integrity for AI agents · 1.0.0-rc.1

[Network failure study](https://areebmianoor.github.io/AgentReliabilityBench/retry.html) · [Deployment gate and SDK adapters](releasecheck/README.md)

Two isolated Linux VMs tested a broken link and a killed client. Both SDKs ran against Stripe’s local mock. Hosted identity verification remains pending.

## Can a correct payment still produce a false confirmation?

[Study](https://areebmianoor.github.io/AgentReliabilityBench/settlement.html) · [Test your own synthetic adapter](settlement/README.md) · [128 traces](docs/settlement.jsonl) · [80 races](docs/settlement-races.jsonl)

The ownership check protected the ledger. Twenty of 32 cases still failed once we examined delivery timing, permission and retries.

## Can a cancelled appointment come back?

Across 680 synthetic cancellation histories, deleting a booking and its version allowed 344 revivals. Keeping the cancellation revision prevented all of them, but 344 histories still contained an outdated write. Checking the latest issued revision at commit prevented those too.

[Explore 6,800 histories](https://areebmianoor.github.io/AgentReliabilityBench/booking.html) · [Run the controls](booking/README.md) · [Search datasets](https://areebmianoor.github.io/AgentReliabilityBench/data.html) · [Customer impact](https://areebmianoor.github.io/AgentReliabilityBench/impact.html)

## Agent Recovery Conformance · v0.5.1

After a cancelled tool cleaned up, a worker it had already dispatched could still write. Both SDKs propagated cancellation. In all 10 forced handoffs with a unique key alone, the obsolete worker created the only receipt. Checking ownership inside the transaction rejected every stale attempt.

[Interactive study](https://areebmianoor.github.io/AgentReliabilityBench/) · [Run the adapters](conformance/README.md) · [Inspect 140 trials](conformance/live.jsonl) · [Compare OpenCode transport deadlines](transport/README.md)

## [Exactly Once, Wrong Worker](research/exactly-once-wrong-worker.md)

Two workers, one order, one receipt. Did the worker still own the job when the database accepted the write? In five forced handoffs, a unique key prevented duplicates every time while the old worker created every order. Checking ownership under lock and enforcing uniqueness together let only the replacement write.

A separate Pipecat study captured 960 ms of repeated speech after a disconnect. The next turn sounded correct on both revisions.

[Study design and results](DELIVERY.md) · [Before](voice/before-partial.wav) · [After](voice/patched-partial.wav) · [Verify 185 trials and 12 recordings](verify_delivery.py)

## When an agent times out, what is safe to repeat?

In one isolated gateway run, a tool finished **17.638 seconds after the runner returned**. In a separate graph experiment, moving cancellation from the first recorded effect to the first emitted update changed replay from **5/5 to 0/5** in exit mode.

[**Read the field report →**](research/when-an-agent-stops-waiting.md) · [Study design and replays](wave2/README.md) · [Upstream contributions](UPSTREAM.md) · [Author](https://github.com/AreebMianoor)

## Recovery · [The retry that finished first](recovery/README.md)

A worker dies. A lookup returns no order. Recovery creates one and saves a receipt. Then the original request commits a second order. In **90 controlled trials**, all 20 duplicate outcomes left the caller with a valid receipt. The destination was the only place the duplicate was visible.

[Compare three recovery policies](recovery/README.md) · [Inspect the 90 traces](recovery/trials.jsonl) · [Explore ten event orderings](recovery/interleavings.py)

## OpenAI Agents SDK · [One approval, zero or two orders](approved-recovery/README.md)

Replay one approved RunState after a worker exits. Nine offline cases show how an early claim can lose an order and an unprotected retry can duplicate it. The regression test checks committed rows independently of the model’s response.

[Run the example](approved-recovery/replay.py) · [Regression test](approved-recovery/test_replay.py) · [Observed results](approved-recovery/observed.txt)

## Framework experiments

| Question | What the experiment found | Records | Inspect |
|---|---|---:|---|
| Can a timed-out tool dispatch more work? | A connected abort guard blocked the second handler in all five forced attempts. | 15 | [OpenClaw scheduler](probe.mjs) · [data](claw.jsonl) |
| When does a handler finish? | Both timed-out tools outlived runner return. One outlived the drain check. | 3 | [OpenClaw gateway](wave2/gateway.py) · [data](wave2/gateway.jsonl) |
| Can a thread continue? | A strict model rejected all 15 fresh turns after cancellation. Resuming first recovered all 15 paired cases. | 45 | [LangGraph](graph.py) · [data](repeated.jsonl) |
| Can recovery repeat an effect? | Changing the cancellation barrier changed replay in exit mode. | 30 | [LangGraph barriers](wave2/boundary.py) · [data](wave2/boundary.jsonl) |
| Who initiated the second attempt? | Explicit caller retries after an effect made two attempts against one operation key. | 30 | [OpenAI Agents SDK and Pydantic AI](wave2/runners.py) · [data](wave2/runners.jsonl) |
| Does acknowledgement imply idle? | A new wake during cleanup ran after settlement in all five late-wake cases. | 10 | [OpenCode](wave2/coordinator.ts) · [data](wave2/coordinator.jsonl) |
| How much work is a step? | Two logical steps took six attempts with two failures per step. | 6 | [LangChain](cost.py) · [data](cost.jsonl) |
| Can a shared cap hold under contention? | Seven admissions and 57 denials in one process. | 17 | [Attempt gate](wave2/budget.py) · [data](wave2/budget.jsonl) |
| How many HTTP requests reach fallback? | Zero to two retries yielded two to four requests including fallback. | 3 | [LiteLLM](router.py) · [data](router.jsonl) |
| What survives a history cut or refresh? | All nine partitions preserved pending IDs. A separate retriever lost its only source. | 13 | [Deep Agents and LlamaIndex](integrity.py) · [data](integrity.jsonl) |
| Can retrieval look healthy with missing evidence? | The stable sibling remained visible while a refreshed source disappeared. | 10 | [LlamaIndex](wave2/membership.py) · [data](wave2/membership.jsonl) |

**182 framework JSONL records across 11 datasets and nine projects.** Records include controls, repeated trials, individual stages and a concurrency summary. They have different denominators. The 90 worker recovery trials above are a separate dataset. The archive supports comparisons within a fixture. It cannot rank frameworks or estimate production failure rates.

## Check the evidence

From a checkout, run the offline audit with Python 3.12. It reads the committed records, checks coverage and tests key event orderings without installing the frameworks.

```sh
python3 audit.py
python3 recovery/check.py
```

To generate new observations, use the [original setup](#reproduce) and [follow-up instructions](wave2/README.md). The gateway needs its own opt-in run. Keep new traces separate from the published observations. Exact timings vary.

## Suggest a counterexample

Open an [issue](https://github.com/AreebMianoor/AgentReliabilityBench/issues) with the pinned revision, smallest synthetic fixture, event that triggers cancellation, expected outcome and observed event sequence. Include a control. Remove credentials, real prompts, customer data and local paths.

## First study results

| OpenClaw 2026.12.21 | Second handler entered | First tool finished after scheduler result |
|---|---:|---:|
| Normal completion | 5/5 | 0/5 |
| Timeout with signal connected | 0/5 | 5/5 |
| Timeout with signal deliberately removed | 5/5 | 5/5 |

[Scheduler traces](claw.jsonl) · [Probe](probe.mjs) · [OpenClaw #235659](https://github.com/openclaw/openclaw/issues/235659)

The harness exposes the packaged scheduler function through a Node load hook. It supplies a fake isolated runner and a mock cleanup callback. A first tool ignores cancellation until 40 ms after the one-second deadline fires. The runner then attempts B through the packaged abort wrapper. Events use elapsed milliseconds. The introduced delay is a test condition. It does not measure typical shutdown latency.

The connected wrapper rejected B with AbortError. The disconnected case is a deliberate positive control. This leaves the original gateway incident unresolved. The [follow-up gateway experiment](wave2/README.md) covers drain timing. Overlapping retry admission remains untested.

For [OpenClaw #234224](https://github.com/openclaw/openclaw/issues/234224), the harness explicitly retains a prepared generation without a live plugin registry. It remains referenced at cleanup and clears on explicit release in the runner's finally block. This tests reference lifetime only. A plugin reload stall or leaked production lease would require independent gateway instrumentation.

| LangGraph 1.3.6 | Unanswered calls after cancellation | Fresh turn rejected | Resume then new turn succeeded | Fast effect repeated on resume |
|---|---|---:|---:|---:|
| sync | slow | 5/5 | 5/5 | 0/5 |
| async | slow | 5/5 | 5/5 | 0/5 |
| exit | fast and slow | 5/5 | 5/5 | 5/5 |

[Graph traces](repeated.jsonl) · [Probe](graph.py) · [LangGraph #10358](https://github.com/langchain-ai/langgraph/issues/10358)

Each mode also has five successful uninterrupted controls. A fresh in-memory saver is used for every case. Two parallel calls run until the fast action records its effect and the slow action reaches a barrier. The outer task is then cancelled. A strict fake model checks tool-call ordering. Rejection describes this validation path, not a live provider response. Resume uses ainvoke(None) on the same thread before sending a new user message. A successful recovery can repeat an external effect. Use a stable operation ID and deduplicate at the destination before retrying.

## Reproduce

Tested on Linux with Python 3.12.3 and Node 24.22.2. Run in a clean checkout without provider credentials or tracing. Dependency installation needs package registry access. The tests require no model accounts.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm ci --ignore-scripts --no-audit --no-fund
sh run.sh
```

The runner writes to a new temporary directory and prints its path. The verifier checks the recorded behavior, including the adverse cases. A mismatch calls for investigation. Timing values may vary. Bundle names and private interfaces are version-specific. The main environment uses langchain-core 1.9.8. A separate check with 1.9.6 produced identical graph and middleware logs.

## Additional experiments

These are separate exploratory probes outside the 60 cancellation trials. Run each with the virtual environment's Python interpreter.

| Probe | Observed result | Scope |
|---|---|---|
| [cost.py](cost.py) · [data](cost.jsonl) | Two logical steps produced six model attempts with retries. Four steps produced seven or eight attempts with summarization, depending on middleware order. | [LangChain #42603](https://github.com/langchain-ai/langchain/issues/42603), scripted model, no inference billing measured |
| [router.py](router.py) · [data](router.jsonl) | Zero, one and two configured retries produced two, three and four HTTP requests including successful fallback. | LiteLLM loopback HTTP server, primary always returns 503 |
| [integrity.py](integrity.py) · [data](integrity.jsonl) | Nine Deep Agents partition tests preserved pending IDs and created zero orphan replies. | Synthetic interrupted histories at the summary cutoff, no generated summary |
| [integrity.py](integrity.py) · [data](integrity.jsonl) | A pre-existing LlamaIndex retriever returned no evidence after metadata refresh. A rebuilt retriever returned the updated revision. | Single in-memory document, mock embedding, default retriever settings |

These results identify regression-test candidates. They do not establish behavior under every backend or version.

## Reproduction and citation

[Run an independent reproduction](REPRODUCE.md) · [Cite this version](CITATION.cff) · [License](LICENSE)

The MIT license covers original project code, documentation and synthetic fixtures. Upstream context in patches and third-party dependencies retain their respective licenses. No endorsement by the projects under test is implied.
