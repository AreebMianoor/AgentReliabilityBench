# Settlement conformance profile 0.1

Run from the project root on Linux with Python 3.12. All inputs must be synthetic and local. Do not point this harness at a payment service. No network credentials or dependencies are needed.

```sh
python -m unittest settlement.test_contract
python -m settlement.study | cmp - docs/settlement.jsonl
python -m settlement.race
python -m settlement.check settlement/verified.jsonl --max-tokens 71680
python -m settlement.check settlement/blind.jsonl
```

The race checks invariants and prints a fresh distribution. It need not reproduce the archived winner order. The last command intentionally fails with 26 failing cases. Exit 0 means the supplied observations meet this profile. Exit 1 reports a violation or aggregate token budget overrun. Exit 2 indicates invalid input. The CLI reports case IDs and reasons without echoing raw events.

## Adapter contract

Use [verified.jsonl](verified.jsonl) as the list of case IDs, never as observed evidence. In an isolated sandbox, reset state before each case. Capture every commit including late arrivals and every delivery through quiescence. Do not supply real transactions, prompts or customer data. Keep a separate source revision and collection log. A single file contains exactly 32 unique IDs and one policy identifier. UTF-8 JSON Lines, up to 8 MiB.

- id combines charge or refund, one of lost_ack, late_first, new_first, declined, and one of normal, retry, revoked, early, separated by hyphens.
- policy is a nonempty string. events is an array of synthetic diagnostic labels. It is informational. The checker trusts the scenario labels and does not reconstruct the fault injection.
- ledger is an ordered array of [writer epoch, owner at commit, signed minor units]. Expect one +2500 charge or −2500 refund except zero for decline. The refund assumes a previous eligible charge outside the fixture.
- notices is an array of [committed row count at delivery, permission boolean]. Expect one successful confirmation after commit unless declined or revoked.
- voice adds a third field, received PCM byte count. Only charges use voice. Play the [reference](../voice/first.pcm) as 16 kHz signed 16-bit mono. Compare bytes at the receiver before exporting. The checker verifies length (30,720 bytes), not semantic content or byte equality. The reference runner checks equality.
- usage is a nonempty array of [input tokens, output tokens] per scripted or measured model call. Counts are nonnegative integers. Keep price assumptions outside the trace. The budget is the sum of both columns across all cases.

## Fault injection

For lost_ack, commit as worker 1 and withhold its successful result from recovery. The harness observes the decision for synchronization. Transfer authority to worker 2. In late_first and new_first, transfer before either commit and schedule the named worker first. Declined rejects both attempts. Normal delivers once after success. Retry attempts a second delivery after success. Revoked withdraws delivery permission before dispatch. Early attempts delivery before either worker acts, then follows the normal path.

The blind policy writes twice on approvals. Unique checks for an existing row. Fenced also compares the writer with the latest epoch under the same lock. Verified additionally reads existing receipts before repeating work and checks permission, settlement and prior delivery in one serialized caller. Each test has one operation, so uniqueness is scoped by reset. The notification list is volatile. No exactly-once guarantee across crashes is implied.

## Extensions worth contributing

- Kill the dispatcher after receiver acceptance but before the local acknowledgement. Compare a plain outbox with a receiver that deduplicates by operation and channel.
- Port the barrier to separate PostgreSQL clients and include a reconnect during ownership transfer. Preserve the valid earlier-commit control.
- Capture real tokenizer counts for a pinned offline model using synthetic inputs. Publish prompts, tokenizer revision and cache accounting separately.

[Study and results](https://areebmianoor.github.io/AgentReliabilityBench/settlement.html)
