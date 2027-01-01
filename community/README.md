# Choose a contribution

These are issue drafts. Search GitHub for the brief ID before starting. For a substantial change, propose a plan in an issue first. [How to contribute](../CONTRIBUTING.md) · [Dashboard](https://areebmianoor.github.io/AgentReliabilityBench/community.html)

See [discussion drafts](discussions.md) and [adoption and citation monitoring](monitoring.md).

## Maintaining the dashboard

Check merged PRs and public reproduction reports. Review evidence manually before editing ledger.json and update as_of. Count only external merged PRs in contributions. Add a report only after verifying a fresh independent execution and reviewing its control, revision, environment, conflicts of interest and disclosed affiliations. Do not count setup attempts, project reruns or paid work as independent. A confirmed discrepancy qualifies. Use an issue number once and update that entry if corrected.

Use records shaped like `{"number":123,"credit":null}` for PRs and `{"number":124,"credit":null,"result":"match","independent":true}` for reports. The other result is `discrepancy`. Supply a handle without @ only with explicit permission. Null hides the name on the dashboard, though linked GitHub pages remain public. Remove an entry entirely if its author declines linking. Run `python3 community/build.py` and `python3 -m unittest discover -s community`. Commit the generated page and index with their sources.

## Eight briefs

- [ARB-01 · Reproduce 140 SDK trials on a second machine](briefs/01.md) — Git and Docker
- [ARB-02 · Check native macOS or Windows compatibility](briefs/02.md) — Python 3.12
- [ARB-03 · Run one CrewAI handoff with a scripted model](briefs/03.md) — CrewAI and Python
- [ARB-04 · Trace Google ADK cancellation across a tool boundary](briefs/04.md) — Google ADK and Python
- [ARB-05 · Measure redundant model work after recovery](briefs/05.md) — Python and metrics
- [ARB-06 · Test Redis ownership after lease expiry](briefs/06.md) — Redis and Python
- [ARB-07 · Recover a Temporal activity after a worker exits](briefs/07.md) — Temporal and Python
- [ARB-08 · Repeat the ownership test across two machines](briefs/08.md) — Distributed systems
