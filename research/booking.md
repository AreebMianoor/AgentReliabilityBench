# Can a cancelled booking come back?

Yes. A calendar can delete a booking and forget that the customer cancelled it. A delayed request can then recreate it. In our test, retaining the cancellation revision and rejecting older updates prevented that outcome across all 680 delivery schedules.

Areeb Mianoor · January 2027 · Synthetic systems study

## A customer moves an appointment, then cancels

A customer books 09:00, switches to 11:00 and cancels. The calendar receives 09:00, then the cancellation, then the delayed 11:00 update. Each message has its own unique ID. There is no duplicate for a retry filter to catch.

| Calendar receives | Delete the row | Keep a cancellation record |
|---|---|---|
| Book 09:00 (v1) | 09:00 | 09:00 |
| Cancel (v3) | Empty | Cancelled at v3 |
| Move to 11:00 (v2) | **11:00** | **Still cancelled** |

An unexpected reminder, a blocked slot and a support call are plausible consequences. We measured only the saved booking and its write history. No reminders went out.

## Which controls worked?

Each row covers the same 680 schedules for a cancellation. A second set replaces cancellation with a final move to 15:00. Counts are schedules with at least one failure of the indicated kind.

| Calendar policy | Wrong after cancellation | Wrong after final move | Outdated write during cancellation history |
|---|---:|---:|---:|
| Apply every arrival | 370 | 370 | 672 |
| Ignore duplicate revisions | 287 | 287 | 614 |
| Reject older versions but delete on cancellation | 344 | 0 | 553 |
| Keep the highest delivered revision, including cancellation | 0 | 0 | 344 |
| Check the latest issued revision in the write transaction | 0 | 0 | 0 |

**Why did deleting the row do worse than deduplication alone?** Suppose v2 arrives, then v1, then cancellation, then a retry of v1. The deduplication-only policy applies v1 on its first arrival and saves a receipt. After cancellation it ignores the retry, leaving the appointment cancelled. The delete policy initially rejects v1 because v2 is newer. That rejection creates no receipt. Cancellation removes the row and its version, so the retry of v1 now succeeds and brings back 09:00. Inspect schedule `ABCbaca`.

**Why can a correct calendar still send the wrong signal?** In 344 cancellation histories, keeping the highest delivered version allowed an outdated change before a newer request reached the calendar. A downstream consumer reacting to every accepted change would see it. A final snapshot hides that exposure. We counted writes, not messages delivered to customers.

## Explore a history

Choose an event order, a final request and a calendar policy. The table reads saved SQLite results. A lost reply means the client will retry that revision. A write decision comes from the destination log.

<div id="explorer" hidden>
<label>Event order <select id="path"></select></label>
<label>Final request <select id="ending"><option value="cancel">Cancel</option><option value="move">Move to 15:00</option></select></label>
<label>Calendar policy <select id="policy"><option value="delete">Delete on cancellation</option><option value="dedupe">Ignore duplicates</option><option value="arrival">Apply every arrival</option><option value="watermark">Keep highest revision</option><option value="authority">Check latest request</option></select></label>
<p id="verdict" aria-live="polite"></p>
<div class="scroll" role="region" aria-label="Recorded steps" tabindex="0"><table><thead><tr><th>Step</th><th>Decision</th><th>Calendar</th></tr></thead><tbody id="steps"></tbody></table></div>
</div>
<p id="load">The full history explorer needs JavaScript. The downloadable files include every step.</p>
<script defer src="explore.js"></script>

## What should a team change?

For a calendar replica, retain the last accepted version even when the appointment disappears. Keep it through the full replay window and prevent revision reuse. For a reminder or dispatch that must respect a customer's latest request, check the authoritative revision where the effect is committed. If that authority is remote, a read followed by a separate write leaves a race. This experiment assumes one transaction can cover both.

A release test should deliver the cancellation first, retry the old update after restart and inspect the queue as well as the calendar. Track revived bookings per confirmed cancellation and obsolete notifications per delivery separately. Preserving a version cannot recall an email already sent.

## Method and scope

We enumerated all legal sequences of three ordered requests A, B, C. Each request has one delivery after issue and optionally one retry after the first delivery loses its response. Lowercase a, b, c are deliveries. For example, `AaBCcb` is the opening example. No request is permanently lost. Retries always carry the original payload.

There are 15 schedules without retries and 665 with retries. Every schedule runs against five policies and two endings. This produces **6,800 SQLite histories**. These are distinct test cases with deliberately uneven retry coverage. Dividing failures by 680 does not estimate customer risk.

The exhaustive run serializes transactions in memory. A separate file-backed loopback HTTP test repeats five histories per ending and policy, deliberately closing connections after commit. Its 50 cases overlap the larger study. A second implementation enumerates permutations and checks every decision against an in-memory model.

The experiment uses a single synthetic booking, trusted increasing revisions and a complete intent ledger. No live agent, provider, clock, network partition, competing customer, capacity rule or notification service is involved. A rejected write is recorded in the trace but gets no successful receipt. A cancellation counts as a write even if no row exists. A stale write applies a revision lower than the one issued at that step. An absent row counts as cancelled.

## Data and reproduction

[All SQLite histories](https://areebmianoor.github.io/AgentReliabilityBench/bookings.jsonl) · [HTTP controls](https://areebmianoor.github.io/AgentReliabilityBench/http-controls.jsonl) · [Summary CSV](https://areebmianoor.github.io/AgentReliabilityBench/booking-summary.csv) · [Code and data dictionary](https://github.com/AreebMianoor/AgentReliabilityBench/tree/main/booking)

From the repository root, using Python 3.12 with SQLite, run the following. The last command uses a local loopback port.

```sh
python -m booking.verify
python -m booking.study | cmp - docs/bookings.jsonl
python -m booking.http_probe | cmp - docs/http-controls.jsonl
```

AI assistance was used in implementation and writing. Independent reproduction is welcome.
