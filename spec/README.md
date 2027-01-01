# Agent Execution Integrity · Draft 0.1

**Community proposal · January 1, 2027**
Editor · Areeb Mianoor

A replacement worker can find exactly one completed order and still be looking at a write by an obsolete owner. This draft separates two questions. How many effects committed? Who held permission at commit time?

## Scope and terms

An **operation** is one intended business effect, identified before dispatch. Retries share its identity. An **attempt** is one execution, including an attempt rejected before commit. A **receipt** records one committed effect at its destination. An **epoch** is a positive integer that increases on each ownership transfer for an operation. Different operations may use the same epoch.

The words MUST and SHOULD distinguish requirements from recommendations for this draft. A result names its profile, version, source revision and evidence. No external standards body has endorsed this draft.

## Receipt profile

The producer MUST record one JSON object per committed effect in UTF-8 JSONL. Each object has exactly three fields and no repeated keys. Use one isolated experiment per file. Combine tenant and operation into one collision-free synthetic identifier before export. Identifiers are case-sensitive with no normalization.

| Field | Meaning |
|---|---|
| operation | Nonblank string, 1–128 characters. Stable across retries. |
| writer | Positive integer epoch of the attempt that wrote. |
| owner | Positive integer epoch authorized at the commit point. |

A producer MUST capture owner and writer atomically with the effect or derive both from an authoritative ordered log. Reading the owner after handoff would wrongly condemn a valid earlier commit. A retry returning a prior receipt does not add a row. Rejected attempts belong in a separate trace. A destination lacking authoritative ownership evidence is **unassessed**.

### AEI-01 · Effect count

For each observed operation, at most one row may exist. Each additional row is a duplicate, even if both epochs match. Distinct operations MUST remain distinct. This profile cannot detect a missing operation without a manifest of intended work.

### AEI-02 · Ownership

For every row, writer MUST equal owner. An owner change after commit has no bearing on this check. This equality assumes the producer authenticates epochs and records every effect. The checker cannot attest to either property.

### Decision and error handling

The checker evaluates both rules independently. It returns 0 when both pass, 1 when either fails and 2 for unusable input. Empty files, blank records, extra fields, booleans as epochs and malformed JSON are unusable. The reference reader limits input to 8 MiB and each line to 16 KiB including its terminator. An invalid file yields no partial verdict. The summary counts excess rows and mismatched rows separately. One row may contribute to both totals.

| Fixture | Duplicates | Mismatches | Exit |
|---|---:|---:|---:|
| [Two valid operations](https://github.com/AreebMianoor/AgentReliabilityBench/blob/main/examples/safe.jsonl) | 0 | 0 | 0 |
| [One obsolete writer](https://github.com/AreebMianoor/AgentReliabilityBench/blob/main/examples/stale.jsonl) | 0 | 1 | 1 |
| [Two valid owners over time](https://github.com/AreebMianoor/AgentReliabilityBench/blob/main/examples/duplicate.jsonl) | 1 | 0 | 1 |

## Experimental protocol for implementers

A report claiming handoff coverage MUST exercise normal completion, cancellation before dispatch, transfer after dispatch but before commit, and transfer after commit but before acknowledgment. Force order with barriers and bound every wait. Include an intentionally unsafe control, record the number of repetitions and retain failed schedules. Prevent real effects. A missing control is insufficient evidence for a handoff claim.

Investigators SHOULD separately record approval identity and expiry, caller cancellation, worker termination, receipt reconciliation, model entries, token usage and receiver delivery. Mark unknown observations explicitly. These dimensions are outside the receipt checker. A passing receipt file cannot certify a framework, guarantee progress or establish exactly-once behavior across a crash.

## Propose a change

[Check the discussions and issues](https://github.com/AreebMianoor/AgentReliabilityBench/issues) and include a minimal synthetic counterexample, expected verdict and compatibility impact. A changed verdict requires a versioned profile and migration example. Existing evidence remains immutable.
