# Choose a contribution

These are issue drafts. Search GitHub for the brief ID before starting. For a substantial change, propose a plan in an issue first. [How to contribute](../CONTRIBUTING.md) · [Dashboard](https://areebmianoor.github.io/AgentReliabilityBench/community.html)

See [discussion drafts](discussions.md) and [adoption and citation monitoring](monitoring.md).

## Maintaining the dashboard

Check merged PRs and public reproduction reports. Review evidence manually before editing ledger.json and update as_of. Count only external merged PRs in contributions. Add a report only after verifying a fresh independent execution and reviewing its control, revision, environment, conflicts of interest and disclosed affiliations. Do not count setup attempts, project reruns or paid work as independent. A confirmed discrepancy qualifies. Use an issue number once and update that entry if corrected.

Use records shaped like `{"number":123,"credit":null}` for PRs and `{"number":124,"credit":null,"result":"match","independent":true}` for reports. The other result is `discrepancy`. Supply a handle without @ only with explicit permission. Null hides the name on the dashboard, though linked GitHub pages remain public. Remove an entry entirely if its author declines linking. Run `python3 community/build.py` and `python3 -m unittest discover -s community`. Commit the generated page and index with their sources.

## Eight briefs
