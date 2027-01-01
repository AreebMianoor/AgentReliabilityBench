# Can a correct payment still produce a false confirmation?

Yes. In a synthetic checkout test, the database recorded every charge and refund correctly under a policy that checked ownership and prevented duplicates. The same policy failed 20 of 32 cases when we also checked the notification and voice channels.

Areeb Mianoor · January 2027 · Local systems experiment

## What a customer could experience

Imagine a pickup order. In this fixture a successful charge makes the order ready immediately. A rejected charge leaves it unready. The agent plays “Your order is ready” before the destination replies. The charge then fails. The ledger correctly shows zero charges, yet the receiver already has a complete confirmation.

<audio controls preload="none" aria-label="Synthetic order confirmation" src="order-ready.wav"></audio>

The clip is the synthetic reference phrase used in the test. The receiver compares every byte with that reference. We do not measure human comprehension, real calls or live payment processing.

## What the ledger missed

Each policy faces the same 32 cases. A case fails if any expected entry, amount, owner, delivery count, permission or confirmation timing is wrong. The columns overlap.

| Policy | Wrong entry count | Wrong owner | Any failure |
|---|---:|---:|---:|
| Retry every operation | 24 | 24 | 26 |
| One entry per operation | 0 | 8 | 22 |
| Also check ownership | 0 | 0 | 20 |
| Also verify delivery and recover from a receipt | 0 | 0 | 0 |

The third policy failed six retry cases, six permission withdrawals and eight early confirmations. In two early cases the charge or refund was declined. In the other six an eventual success hid the premature message. A final database query would miss both kinds of mistake.

In a separate race, two worker processes competed to refund 25 synthetic units. With uniqueness alone, the former owner won **5 of 20** races in the archived run. Both ownership-aware policies admitted only the new worker in all 20 races each. The winner depends on scheduling. These counts cannot predict incident rates.

## How much recovery work could a receipt avoid?

The fixture assigns every scripted attempt 1,200 input tokens and 80 output tokens. When a committed receipt survived a missing acknowledgement, the verified policy skipped the second attempt in eight cases.

| Across 32 cases | Full retry | Receipt recovery |
|---|---:|---:|
| Scripted model calls | 64 | 56 |
| Input tokens | 76,800 | 67,200 |
| Output tokens | 5,120 | 4,480 |

That saves 9,600 input and 640 output tokens under these assumptions. At illustrative prices of $2 and $8 per million respectively, the difference is $0.02432 per 32-case batch. No model ran or incurred charges. Receipt lookup, storage and engineering costs are excluded. Use your adapter’s own usage records before estimating savings.

## How to test your own system

Export one synthetic record per case. Measure writes at the destination, notifications at the receiving boundary and voice at the audio sink. Run the offline checker from a checkout with Python 3.12.

```sh
python -m settlement.check settlement/verified.jsonl --max-tokens 71680
python -m settlement.check settlement/blind.jsonl
```

Expect exit 0 and then exit 1. Missing or malformed evidence returns 2. [Read the adapter contract](https://github.com/AreebMianoor/AgentReliabilityBench/tree/main/settlement) before substituting your own JSONL.

## What the tests cover

Two local Python processes use separate SQLite connections. A transaction reads the owner and writes the signed amount. The deterministic schedules model a lost acknowledgement, either worker arriving first after reassignment, and a decline. Each crosses charge or refund with normal delivery, retry, permission withdrawal or early confirmation. Eighty additional races release both workers from a barrier.

The same caller handles notification and speech delivery. It records notifications in memory and sends audio through a local socket pair. A delivery retry repeats a complete phrase. This does not cover partial audio, a crash between sending and recording delivery, or distributed consensus. See the [Pipecat interruption experiment](https://areebmianoor.github.io/AgentReliabilityBench/index.html#voice) for partial speech.

The experiment isolates one authorized operation at a time. It does not validate refund eligibility, account balances, external processors or regulatory compliance. A passing export cannot prove its own completeness. The reference policy is a test control, not production payment software.

[128 controlled histories](https://areebmianoor.github.io/AgentReliabilityBench/settlement.jsonl) · [80 race records](https://areebmianoor.github.io/AgentReliabilityBench/settlement-races.jsonl) · [Source and tests](https://github.com/AreebMianoor/AgentReliabilityBench/tree/main/settlement)

Implementation and writing used AI assistance. External replication is pending.
