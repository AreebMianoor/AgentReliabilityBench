# Recovery conformance pilot

Run from the repository root with Python 3.11 or later:

    python3 -m unittest discover -s conformance -v
    python3 conformance/suite.py > observations.jsonl

This reads 215 observations from the existing studies. Each output links to a source line. Unmeasured dimensions are null. The tests pass when the observed behavior matches the recorded baseline, including expected violations. A violation means the selected invariant did not hold in this scenario. It does not assign responsibility to a framework.

* OpenAI Agents SDK and Pydantic AI, 30 combined. The caller cancels, waits for cleanup and explicitly runs again. A process-local set deduplicates one key. Count attempts separately from set size.
* LangGraph, 30. Count effects of the fast tool after recovery across two cancellation points and three durability modes. No durable receipt is inferred.
* Pipecat, 30. Count full phrase copies in the normal and two disconnect cases. Omit intentional silence and interruption because one complete phrase is the wrong requirement there.
* PostgreSQL, 125. The schedule supplies ownership at commit. An old epoch alone cannot establish a stale write. This is a reference fixture, not an agent framework.

Use the original study verifiers for full event, audio and database checks. The pilot does not rerun the SDKs, measure costs or rank implementations. The SDK datasets have no independent repeat IDs, so the matrix checks cell counts only. Scope and raw data are in [wave2](../wave2/README.md) and [delivery](../DELIVERY.md).
