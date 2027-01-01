# Is a retry safe after the connection drops?

A missing reply leaves the outcome uncertain. In our two-machine test, the destination had already saved an order. Retrying after reconnect created a second order. Remembering the operation key prevented that duplicate in this test.

AgentReliabilityBench 1.0.0-rc.1 · Areeb Mianoor · January 2027

## What happened across the network?

Two Linux virtual machines ran on one physical host. The first accepted an order over TCP. We held the acknowledgement, took its network interface down and checked that the second guest could no longer reach it. We killed the waiting client process, restored the link and retried.

| Destination rule | Orders saved | Retry received confirmation |
|---|---:|---|
| Append on every request | 2 | Yes |
| Remember the operation key | 1 | Yes |

Both clients saw success on retry. Only the destination records revealed the difference. We ran both cases twice with identical results. The key and record lived in guest memory. This test did not kill the destination or exercise independent physical hosts.

## What did the agent frameworks do?

We ran OpenAI Agents SDK 0.30.0 and Pydantic AI Slim 2.85.0 with scripted models. Each invoked a tool that contacted Stripe’s local mock. The counts below are per SDK across an initial request and a recovery run.

| Scenario | Tool requests | Scripted model calls |
|---|---:|---:|
| Replay the same operation | 2 | 4 |
| Start a different operation | 2 | 4 |
| Supply a known receipt | 1 | 3 |

The caller supplied the recovery policy. The SDKs did not independently decide whether to retry. The mock cannot verify provider idempotency. An optional hosted sandbox adapter checks payment intent identity. That live sandbox run is still pending.

## How can a team use this?

Run the [offline deployment gate](https://github.com/AreebMianoor/AgentReliabilityBench/tree/main/releasecheck) against your own synthetic adapter export. It checks the [32 settlement cases](https://areebmianoor.github.io/AgentReliabilityBench/settlement.html), flags failures by scenario and can enforce a token ceiling. Require the VM and hosted reports explicitly when those checks matter.

The network experiment, SDK probes and adapter gate are separate tests. Passing them does not certify an end-to-end payment system. The next test is to run the hosted sandbox identity check with isolated test credentials and reproduce these results outside the author’s environment.

[Network records](https://areebmianoor.github.io/AgentReliabilityBench/guest-failures.jsonl) · [SDK mock records](https://areebmianoor.github.io/AgentReliabilityBench/provider.jsonl) · [Test methodology](https://github.com/AreebMianoor/AgentReliabilityBench/tree/main/releasecheck)

Only synthetic data was used. AI assistance supported implementation and writing.
