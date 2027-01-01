# Which failures reach customers?

A successful tool response tells you what the caller saw. To check what the customer got, compare that response with the record at the destination.

## Checkout and refunds

A correct ledger can hide a message sent after permission was withdrawn. [Compare four recovery policies](https://areebmianoor.github.io/AgentReliabilityBench/settlement.html) and run the 32-case checker against a synthetic export.

## Booking and dispatch

**Customer question** · “I cancelled. Why is the appointment back?”

A calendar may discard the cancellation when it deletes the row. In our [booking study](https://areebmianoor.github.io/AgentReliabilityBench/booking.html), the calendar that kept the last revision prevented every revival. A stricter check also caught writes made after the customer changed their mind but before the new request arrived.

**Release test** · Replay a delayed update after a cancellation. Check the calendar, then inspect any reminder or dispatch that left the queue. Count unexpected reinstatements separately from outdated messages.

## Fulfilment and refunds

**Customer question** · “Why did I get two replacements when the agent confirmed one?”

A worker died after sending an order. Its replacement checked the destination, found nothing and retried. The original request finished later. In [90 worker recovery trials](https://github.com/AreebMianoor/AgentReliabilityBench/tree/main/recovery), all 20 duplicate outcomes still left the caller with a valid receipt. Looking up the order first failed in all five delayed-commit cases. An atomic receipt prevented duplicates in those five.

**Release test** · Hold the first write, retry, then release the first write. Count destination records per intended replacement. Use the same test structure for a simulated refund. The study did not process money.

## Voice support

**Customer question** · “Did the agent repeat itself or place the request twice?”

In the [Pipecat recordings](https://areebmianoor.github.io/AgentReliabilityBench/./#voice), the receiver got 960 ms of repeated audio after a disconnect. The next turn succeeded in all 60 runs. Monitoring only the next turn would miss the problem. This recording alone says nothing about how many orders were placed.

**Release test** · Pair the audio trace with the order ledger. Count repeated phrases, duplicate effects and interrupted answers separately. [Review the patch](https://github.com/pipecat-ai/pipecat/pull/7754).

## Support answers and cost

**Customer question** · “Why do I have to explain the whole request again?”

In a [separate comparison](https://areebmianoor.github.io/AgentReliabilityBench/paper.html), recovery using a confirmed receipt took 40 scripted model calls across 20 trials. Repeating the full request took 60. Call count alone cannot tell us what a customer paid or how long they waited.

**Release test** · Preserve confirmed receipts. Measure repeated tool calls, completion time and billable tokens per resolved request. For answers based on updated documents, check whether the retriever sees both the edited document and an unchanged sibling. [LlamaIndex contribution](https://github.com/run-llama/llama_index/pull/25241).

## What is a fix worth?

Suppose a team manually confirms 30 revived bookings each month. If each takes 12 minutes to correct, that is six hours of rework. Avoiding half would free three hours. These inputs are illustrative. Use your own audited counts and a measured change from a rollout. No benchmark percentage is a production incident rate.

<form id="estimate" hidden>
<label>Confirmed incidents per month <input id="incidents" type="number" min="0" max="100000000" value="30" required></label>
<label>Minutes of rework per incident <input id="minutes" type="number" min="0" max="10080" step="any" value="12" required></label>
<label>Reduction assumed (%) <input id="reduction" type="number" min="0" max="100" step="any" value="50" required></label>
<output id="hours" aria-live="polite"></output>
</form>
<script defer src="estimate.js"></script>

This estimates staff time only. Subtract implementation and operating effort before making a business case. Inputs stay on this page.

[Browse all datasets](https://areebmianoor.github.io/AgentReliabilityBench/data.html) · [Review the contribution record](https://github.com/AreebMianoor/AgentReliabilityBench/blob/main/UPSTREAM.md)
