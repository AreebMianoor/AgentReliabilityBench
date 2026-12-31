# The retry that finished first

**Areeb Mianoor** · AgentReliabilityBench / Research note 02 · [Previous study](../research/when-an-agent-stops-waiting.md)

A worker asks a service to create a replacement order. The worker dies. Its successor checks the service, finds nothing and retries. The retry succeeds, saves receipt 1 and exits. Then the original request creates order 2.

Every read in that sequence can be accurate. The problem is that a read tells you what has already committed. It cannot rule out a future commit from a request you already sent.

[Inspect that exact trial](trials.jsonl#L21) · [Compare the protected trial](trials.jsonl#L26) · [Run the experiment](#reproduce)

## What changed when the worker died?

I used a separate Python process for each worker and killed it at five controlled points. A surviving parent plays the destination. Two SQLite files keep the caller's checkpoint separate from the destination's effects. One uninterrupted control per policy rounds out the matrix.

Each cell shows **how many of five trials ended with two effects** for one intended order. Every run ended with a saved receipt, including all 20 duplicate cases.

| Worker stopped | Retry directly | Look up first | Atomic receipt |
|---|---:|---:|---:|
| Before sending | 0 | 0 | 0 |
| Request accepted, commit delayed until after recovery | **5** | **5** | 0 |
| Destination committed, reply withheld | **5** | 0 | 0 |
| Reply received, checkpoint missing | **5** | 0 | 0 |
| Checkpoint committed | 0 | 0 | 0 |
| Uninterrupted control | 0 | 0 | 0 |

[All 90 records](trials.jsonl) · [Worker and destination code](experiment.py) · [Expected event sequences](check.py)

The lookup uses the destination's own database. There is no stale replica. In the delayed case, the original request is held deliberately until the retry has finished. The missing row is real. The first request still has permission to write.

The two policies below even leave the caller with the **same receipt**. Only the destination can see the difference.

| Event | Look up first | Atomic receipt |
|---|---|---|
| Original request reaches service | Held | Held |
| Worker dies | No local receipt | No local receipt |
| Recovery request | Lookup misses, creates effect 1 | Creates effect 1 and records its key in one transaction |
| Replacement worker exits | Saved 1 | Saved 1 |
| Original request resumes | Creates effect 2 | Returns receipt 1 |
| Destination audit | Two effects | One effect |

## Does the original have to finish last?

No. I also [enumerated the possible positions](interleavings.py) of the original commit while preserving the order of recovery operations. With lookup, the original can commit before the read, between the read and the write, between the write and the save, or after the save. Only the first placement avoids duplication. Even a system that always finishes outstanding requests before the recovery checkpoint can duplicate an order.

This is a small sequential model. It treats each destination transaction as indivisible. The ten schedules across the three policies are separate from the 90 process trials and carry no probability weights.

## Where the protection ends

The protected destination starts a SQLite write transaction, finds or creates a receipt keyed by tenant and operation, and commits the effect and receipt together. It rejects a changed payload under an existing key. Every recovery uses the operation ID saved before the first dispatch.

I checked three ways to break that reasoning.

1. **Race the writers.** Eight processes wait at a barrier before writing. With the transaction and key, all eight received receipt 1. With the key check disabled, the same writers created eight effects.
2. **Fail between inserts.** An injected exception after the effect insert rolled back the transaction. Retrying created one effect. This is a rollback test. Only the caller workers in the main matrix receive SIGKILL.
3. **Forget the key.** Deleting the receipt while retaining the effect allowed the same operation to create a second effect. The protection lasts only as long as the destination remembers the operation.

The [tests](test_recovery.py) also check tenant isolation, changed arguments, two intentional orders with identical payloads, and corrupted evidence.

## How I would review a retry design

Ask the team to show where an old request loses the ability to create a second effect. If the answer is “the worker died,” ask which process owns the write. If the answer is “we check first,” hold the original request until the check has returned. If the answer is “we use a key,” replay it after the retention period.

A practical recovery policy can use the following decision table.

| Evidence available | Recovery action |
|---|---|
| Existing matching receipt | Restore it and continue. |
| Original request may still commit, destination enforces the same key | Retry with the original operation ID and identical payload inside the retention window. |
| Destination has fenced the original request and confirms no effect | Start a new attempt for the same operation. |
| Outcome uncertain and no enforceable protection | Hold for reconciliation. Expose that state to the caller. |

A local database transaction cannot cover an independent provider that sends a message or moves money. For those operations the provider must participate or the system needs a reconciliation path.

## Reproduce

Tested on Linux with Python 3.14.10. The fixture requires POSIX SIGKILL and uses only the standard library. Run from this directory. The experiment creates disposable workers and temporary databases. It makes no network requests.

```sh
python3 check.py
python3 interleavings.py
python3 -m unittest -v
out=$(mktemp)
python3 experiment.py > "$out" && cmp trials.jsonl "$out"
```

The study has 75 worker deaths and 15 uninterrupted controls. Repetition tests reproducibility under a fixed ordering. These counts do not estimate incident frequency or prove exactly-once execution in a distributed system. The destination survives throughout. There is no network partition, host crash, external API or agent SDK in this fixture. Events are logical observations recorded by the controller. A second full run matched the archive byte for byte.

[Benchmark index](../README.md) · [Upstream work](../UPSTREAM.md) · AI-assisted implementation, analysis and editing.
