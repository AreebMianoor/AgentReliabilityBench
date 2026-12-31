# Exactly Once, Wrong Worker

**Areeb Mianoor** · AgentReliabilityBench · [v0.4.0](https://github.com/AreebMianoor/AgentReliabilityBench/releases/tag/v0.4.0) · [Methods and code](../DELIVERY.md)

I would have shipped this bug if my test had ended with `assert order_count == 1`.

A worker paused. A replacement took ownership of the job. The original worker woke up and created the order. When the replacement tried to do its job, the database returned the existing receipt.

One order. One receipt. The worker that created it had already lost permission to act.

I forced that sequence five times in PostgreSQL. A unique key prevented duplicates every time. The old worker won every time, too. I had deliberately let it go first.

The harder part showed up when I compared two traces. In one, the first worker committed **before** the handoff and died before acknowledging it. In the other, it committed **after** the handoff. At the end of both runs, the database contained a single order credited to the first worker. Only one of those histories was valid.

## Two histories, one final row

Each worker carries the ownership number it received when assigned, called an *epoch*. The first worker has epoch 1. Reassignment advances the current epoch to 2. Both workers carry the same operation ID, `order-7`, and the same payload.

| Sequence | [Lost acknowledgement](../workers/workers.jsonl#L66-L70) | [Stale writer](../workers/workers.jsonl#L41-L45) |
|---|---|---|
| 1 | Worker 1 commits the order | Worker 1 pauses before writing |
| 2 | Worker 1 exits without a reply | Ownership advances to 2 |
| 3 | Ownership advances to 2 | Worker 1 resumes and commits |
| 4 | Worker 2 reuses the receipt | Worker 2 reuses the receipt |
| Final order | One row, epoch 1 | One row, epoch 1 |
| Correct outcome? | Yes | **No** |

A query comparing the order's epoch with the current owner would flag both rows. Deleting the older one could erase a valid order. The evidence you need is the writer's authority **when the destination accepted the write**.

This is easy to miss in an agent system. A supervisor can cancel a run, assign a replacement and update its dashboard while the old process still has a request to deliver. The destination decides whether that request can take effect.

## What we changed at the destination

I tested five policies under five schedules, with five repetitions per cell. I used an eight-process barrier for the race. For the handoff, I controlled the order explicitly. The old worker gets the first opportunity to write after reassignment. That makes the failure reproducible even on an idle machine.

| Policy | Eight workers with the same epoch | Old worker resumes after handoff | Commit succeeds, reply lost |
|---|---:|---|---:|
| Blind retry | 8 rows | Both write | 2 rows |
| Read ownership before pausing | 8 rows | Both write | 2 rows |
| Lock and check ownership during the write | 8 rows | Only the replacement writes | 2 rows |
| Unique operation key | 1 row | **Only the old worker writes** | 1 row |
| Lock, check and enforce uniqueness | 1 row | Only the replacement writes | 1 row |

All five repetitions agreed in every cell. The other two schedules, an uninterrupted control and a worker exit before commit, produced one row under every policy. [All 125 records](../workers/workers.jsonl) · [Executable experiment](../workers/workers.py)

Three details explain the table.

**Reading early leaves a gap.** In the check-only case, worker 1 reads the correct epoch. Then it pauses. Reassignment makes that perfectly accurate observation obsolete.

**A lock can serialize eight valid duplicates.** All eight contenders present the same valid epoch, 1. They take the lock one at a time. Each passes the ownership check and creates a row. There is no rule saying that this operation has already happened.

**The operation ID must survive reassignment.** Moving from epoch 1 to epoch 2 gives a different worker permission to complete the same order. Including the epoch in the uniqueness key would turn the replacement's retry into a new order.

## The transaction I wanted to see

The fixture places ownership and the order in one PostgreSQL database. This is the core sequence, abbreviated from [the implementation](../workers/workers.py). The application supplies the authenticated tenant, operation ID, expected epoch and immutable payload.

```sql
-- Install once, independently of the request.
CREATE UNIQUE INDEX one_effect ON orders (tenant, operation);
```

```sql
BEGIN;

SELECT epoch FROM leases WHERE tenant = $1 FOR UPDATE;
-- Application rolls back here if the row is missing or the epoch differs.

INSERT INTO orders (tenant, operation, payload, epoch)
VALUES ($1, $2, $3, $4)
ON CONFLICT (tenant, operation) DO NOTHING
RETURNING id;

-- If the insert returned no row, read the original receipt and payload.
-- Reject a changed payload. Return the matching receipt only after commit.
COMMIT;
```

The comments are application decisions. The SQL alone does not implement those branches. In the fixture, reassignment updates the same lease row, so it must coordinate with the transaction holding that lock. The fixture uses a single lease per tenant to keep the ordering visible. A busy service would need to choose its ownership scope carefully or serialize unrelated work.

### A test that caught a weakness in the test

The first handoff experiment always changed owners before the protected worker checked its epoch. A plain read inside the transaction could pass that test even if it took no lock. What if reassignment arrived a moment later?

I added a [contention control](../workers/workers.py#L188-L207). While the worker holds the row, a second database session tries to lock it with `FOR UPDATE NOWAIT`. The attempt must fail immediately. After the first transaction commits, reassignment succeeds. The old epoch is rejected and the new owner recovers the original receipt.

I removed `FOR UPDATE` from a throwaway copy. The new test failed. That gave me a reason to trust the test beyond the green result. This probe is separate from the 125 trials.

## What the agent can actually promise

If the order row *is* the effect, this transaction covers it. If the row instructs another service to ship a package, the transaction ends one boundary too early. A delayed request might still reach that service after reassignment.

For an external action, I would ask the provider three questions before enabling automatic retry.

1. Can it recognize the same operation across workers and reject a changed payload?
2. Can it reject an obsolete owner at the point where the effect becomes irreversible?
3. How long does it retain the receipt, and what happens if the outcome is still unknown after that?

If the provider only supplies the first guarantee, the stale-writer column still matters. Some systems deliberately allow either worker to finish an identical immutable action. In that contract the stale write may be acceptable. If reassignment revokes authority, the system needs enforcement at the destination or a way to hold the action for reconciliation.

## A second way a receipt can mislead

In a separate Pipecat experiment, a connection dropped after the first sentence had reached the speech service. The next turn arrived intact on both revisions. Looking only at that successful follow-up would have missed the extra **960 milliseconds** of repeated speech in the earlier revision.

[Listen before the patch](../voice/before-partial.wav) · [Listen with the patch](../voice/patched-partial.wav) · [Compare all six scenarios](../DELIVERY.md#pipecat-delivery)

In the partial-text disconnect case, the receiver captured the first sentence twice in all five baseline trials and once in all five patched trials. Under a deliberate interruption the audio queue discarded the redundant speech, so both recordings sounded the same despite different request counts. This was a TCP loopback test with scripted model responses and synthetic speech. It measures what reached the receiver.

The next time I review a recovery test, I want to see three answers side by side. **How many effects committed? Who was allowed to commit them? What reached the recipient?** Each one can be right while another is wrong.

---

*Scope.* One Linux host, independent worker processes, one disposable PostgreSQL 16.2 cluster. The schedules test particular orderings under a stated ownership contract. They do not establish an exactly-once delivery guarantee, multi-host fault tolerance or a production failure rate. The Pipecat cases are independent of the database study. All inputs are synthetic. AI assistance was used for engineering, review and editing.

[Reproduce the experiments](../DELIVERY.md) · [Earlier study on late commits](../recovery/README.md) · [Repository](../README.md)
