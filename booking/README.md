# Booking revision study

Run from the project root with Python 3.12, SQLite and a POSIX shell. No installed packages or API keys. The HTTP control uses a temporary file and loopback port.

```sh
python -m booking.study | cmp - docs/bookings.jsonl
python -m booking.verify
python -m booking.http_probe | cmp - docs/http-controls.jsonl
python -m unittest booking.test_study
python -m booking.catalog
```

[Study](https://areebmianoor.github.io/AgentReliabilityBench/booking.html) · [Rows](../docs/bookings.jsonl) · [HTTP](../docs/http-controls.jsonl) · [Aggregates](../docs/booking-summary.csv)

## Contract

One immutable payload per revision. A issues 09:00, B issues 11:00 and C issues cancellation or 15:00. Lowercase letters deliver their uppercase request, with at most one identical retry. Each uppercase issue must precede its own deliveries. Order A before B before C. Every request eventually arrives. Revisions come from the authority, never the client clock.

A row key combines path, policy and ending. Each event contains symbol, server decision, stored slot and whether the first reply was lost. In the exhaustive model the loss flag schedules a retry. In HTTP controls the server commits and closes the connection before returning a response. The test observes the server log separately. HTTP cases are selected examples and overlap the primary data.

Writes are pairs of applied revision and latest issued revision at commit. Stale counts pairs where the first is smaller. Repeats counts additional applications of an already applied revision. Final is the stored slot, cancelled marker or absent row. Wrong compares the final customer state against revision 3, equating absence with cancellation. Summary columns count histories, including histories with both stale and repeated writes.

Arrival applies every delivery. Dedupe remembers applied revisions. Delete also rejects versions behind the visible row but removes the row on cancellation. Watermark retains a cancellation marker. Authority compares the latest issued revision in the transaction. Only successful operations enter the receipt log. The delete example is deliberately lossy. Rebuilding the highest accepted revision from receipts would also preserve the cancellation.

The verifier constructs legal schedules using permutations separately from the runner, checks every intermediate state and enforces the complete matrix. It shares the study assumptions. This is an internal cross-check, not independent replication by another team.

## Contribute a counterexample

1. Implement a separate PostgreSQL adapter with a commit barrier. Test AaBCcb and ABCbaca first. Compare the complete history, including rejected requests. Record isolation level and transaction boundaries.
2. Add a finite retention policy. Deliver the stale revision immediately before and after expiry. Keep this extension separate from the baseline.
3. Attach a synthetic notification outbox. Record enqueued, revoked and delivered messages independently. Show whether a correct final booking still produces an obsolete delivery.

Include the source revision, reproduction command, expected and observed trace, and one control that should stay unchanged. Use synthetic data only.
