# AgentReliabilityBench

**What happens to a tool call when the caller stops waiting?**

A reproducible cancellation study across OpenClaw and LangGraph. The first release contains 12 cases, five independent process runs per case and 60 raw traces. All tool effects are synthetic. The two harnesses test different boundaries, so there is no combined framework score.

## Follow-up study

[Read the second study](wave2/README.md) for upstream test patches, live isolated gateway traces, attempt accounting and coverage of OpenAI Agents SDK, Pydantic AI and OpenCode.

**Clarification on replay.** The first study cancels when a tool records its effect. The graph may still be processing its result. In the [paired follow-up](wave2/boundary.jsonl), waiting for the emitted tool update reduced exit-mode replay from 5/5 to 0/5. An effect and a saved graph result are separate events.

## First study results

| OpenClaw 2026.12.21 | Second handler entered | First tool finished after scheduler result |
|---|---:|---:|
| Normal completion | 5/5 | 0/5 |
| Timeout with signal connected | 0/5 | 5/5 |
| Timeout with signal deliberately removed | 5/5 | 5/5 |

[Scheduler traces](claw.jsonl) · [Probe](probe.mjs) · [OpenClaw #235659](https://github.com/openclaw/openclaw/issues/235659)

The harness exposes the packaged scheduler function through a Node load hook. It supplies a fake isolated runner and a mock cleanup callback. A first tool ignores cancellation until 40 ms after the one-second deadline fires. The runner then attempts B through the packaged abort wrapper. Events use elapsed milliseconds. The introduced delay is a test condition. It does not measure typical shutdown latency.

The connected wrapper rejected B with AbortError. The disconnected case is a deliberate positive control. This leaves the original gateway incident unresolved. Signal propagation through the full runner, registered-run drain status and overlapping retry admission remain untested.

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
