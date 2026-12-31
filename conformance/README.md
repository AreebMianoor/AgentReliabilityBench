# Agent Recovery Conformance

The caller can observe cancellation and tool cleanup while a separate process still owns unfinished work. Which worker may commit that work? How many model calls does recovery add?

## Run the experiment

Use CPython 3.12 with a clean virtual environment. From the repository root:

    python -m pip install -r wave2/agents.txt
    python -m conformance.live > fresh.jsonl
    python conformance/verify_live.py fresh.jsonl
    cmp fresh.jsonl conformance/live.jsonl
    python -m unittest discover -s conformance -v

Without installing SDKs, run the last command and `python conformance/verify_live.py` to check the saved records. [Runner](live.py) · [Oracle](verify_live.py) · [Full traces](live.jsonl)

The adapters execute OpenAI Agents SDK 0.30.0 and Pydantic AI Slim 2.85.0. A scripted model requests a tool and returns a fixed answer. Each trial starts with a fresh temporary SQLite database. Two independent worker processes use separate connections. Every operation uses one immutable synthetic order key. The coordinator advances ownership only after observing cancellation. No cloud inference or credentials are required.

## What changed after cancellation?

Each row represents 20 trials across two SDKs, two destination policies and five repetitions. The caller explicitly initiates recovery. The cases force particular schedules using events and worker acknowledgements.

| Case | Where execution paused | Outcome | Model entries per trial |
|---|---|---|---:|
| control | Uninterrupted | Original worker commits | 2 |
| model | Inside first model call | Model cleanup, replacement commits | 3 |
| before | Tool entered, dispatch pending | Tool cleanup, replacement commits | 3 |
| inflight | Worker accepted, write pending | Destination policy determines writer | 3 |
| after | Commit complete, tool has yet to return | Replacement reuses original receipt | 3 |
| lookup | Same commit boundary | Caller retrieves receipt and stops | 1 |
| resume | Same commit boundary | After checking the receipt, the caller starts a fresh scripted step with `order already confirmed: order` | 2 |

### Ownership at commit

In the in-flight cases, the child accepts the order before cancellation. After handoff, the coordinator releases that child first. Each receipt stores the writer and the current lease owner read inside the same immediate write transaction. Uniqueness alone produced [1, 2] in 10/10 cases. Adding the ownership check produced [2, 2] in 10/10. In the after-commit controls [1, 1] remains valid after handoff. All 140 trials ended with one row.

This is a local, two-process ownership experiment with a single serialized destination. The two policies both acquire the same write lock. SQLite serializes writes across keys. The experiment does not cover network partitions, multi-host failover, throughput at scale or remote side effects. See the [separate PostgreSQL study](../DELIVERY.md) for contention and crashes.

### Measuring avoidable calls

Compare **after** and **resume** within each SDK, policy and repetition. Both return the same scripted final answer and retain the same receipt. Repeating the full request entered the model 60 times across 20 trials. Routing from the receipt entered it 40 times. The latter skipped 20 redundant tool invocations as well. This is application-directed recovery. It assumes a trustworthy matching receipt and an answer step that needs no more tools. A missing receipt would require separate handling.

The counter increments on model callback entry, including interrupted calls. It does not estimate generated tokens, inference time or money. The lookup-only path stops early and is excluded from the answer comparison.

## Evidence and limitations

Two complete runs produced byte-identical traces on Linux, CPython 3.12.16, SQLite 3.55.0. For a negative control, replace the worker condition `if fenced and current != epoch:` with `if False:` in a temporary copy. Rerun in isolation. The oracle rejected the first fenced handoff. Exactly the ten fenced in-flight records changed. Tests also alter trial identity, cleanup, ownership evidence and model accounting.

The verifier checks this fixture's event sequences, including expected adverse outcomes. Automated review covered saved traces and tests. Independent human review and external reproduction remain pending. AI assistance was used for implementation, testing and documentation.

## Earlier recorded observations


Run from the repository root with Python 3.11 or later:

    python3 -m unittest discover -s conformance -v
    python3 conformance/suite.py > observations.jsonl

This reads 215 observations from the existing studies. Each output links to a source line. Unmeasured dimensions are null. The tests pass when the observed behavior matches the recorded baseline, including expected violations. A violation means the selected invariant did not hold in this scenario. It does not assign responsibility to a framework.

* OpenAI Agents SDK and Pydantic AI, 30 combined. The caller cancels, waits for cleanup and explicitly runs again. A process-local set deduplicates one key. Count attempts separately from set size.
* LangGraph, 30. Count effects of the fast tool after recovery across two cancellation points and three durability modes. No durable receipt is inferred.
* Pipecat, 30. Count full phrase copies in the normal and two disconnect cases. Omit intentional silence and interruption because one complete phrase is the wrong requirement there.
* PostgreSQL, 125. The schedule supplies ownership at commit. An old epoch alone cannot establish a stale write. This is a reference fixture, not an agent framework.

Use the original study verifiers for full event, audio and database checks. The pilot does not rerun the SDKs, measure costs or rank implementations. The SDK datasets have no independent repeat IDs, so the matrix checks cell counts only. Scope and raw data are in [wave2](../wave2/README.md) and [delivery](../DELIVERY.md).
