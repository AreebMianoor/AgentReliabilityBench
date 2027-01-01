# Contribute to AgentReliabilityBench

Can a cancelled worker still write after its replacement takes over? Help us find where the answer changes. A reproducible counterexample is as valuable as a match.

[Browse eight starter briefs](community/README.md) · [See the evidence dashboard](https://areebmianoor.github.io/AgentReliabilityBench/community.html) · [Report a run](https://github.com/AreebMianoor/AgentReliabilityBench/issues/new?template=reproduction.md)

## Your first contribution

| If you have… | Start here | Deliverable |
|---|---|---|
| Python 3.12 and a few minutes | `python3 -O conformance/verify_live.py` | Check the saved evidence. Flag an unclear error or missing instruction. |
| Git and Docker | [Rerun both SDKs](repro/README.md) | A match, discrepancy or setup failure with the exact revision |
| A framework you maintain | [Adapter briefs](community/README.md) | One scripted tool call, a control and a forced handoff |
| Distributed systems experience | [Ownership and recovery briefs](community/README.md) | A schedule that breaks or bounds an existing claim |

Reading the archive alone does not qualify as independent reproduction. You can report a fresh run without a PR. No API keys, paid models or production access are needed.

## Before coding

1. Search [issues](https://github.com/AreebMianoor/AgentReliabilityBench/issues) and [PRs](https://github.com/AreebMianoor/AgentReliabilityBench/pulls), including closed work, for the brief ID and framework.
2. For a new adapter or substantial change, describe the smallest schedule, expected failure and control in the existing thread or a new issue. Wait for scope feedback before investing heavily. Briefs are proposals. They do not reserve work.
3. Fork, clone your fork and branch from current main. Record `git rev-parse HEAD`. Keep unrelated formatting and generated output out of the patch.

## Make the failure inspectable

Start with one synthetic order. Record when a tool starts, ownership changes, the effect commits and the answer returns. These are different events. An accepted request alone cannot establish a durable write.

- Use a barrier or virtual clock. Bound every wait and clean up child processes and temporary state even on timeout.
- Pin runtime and SDK versions. Keep optional dependencies isolated. Use scripted responses and disposable local stores.
- Include a normal control, the smallest adverse schedule and an assertion that fails when the safeguard is removed. Repeat schedules and report discrepancies, including failed trials.
- Count model entries, tool attempts and committed effects separately. Mark unobserved fields as unknown. Describe how you measured each value.
- Preserve archived baselines. Write new traces outside the checkout first. Include only reviewed, minimal synthetic fixtures with a regeneration command.

## Check your change

From the repository root with Python 3.12 run the following offline checks.

```sh
python3 -m unittest discover -s conformance
python3 -m unittest discover -s repro
python3 -m unittest discover -s community
python3 -O conformance/verify_live.py
git diff --check
```

For SDK changes, commit locally and run `sh repro/run.sh`. It reads committed files only. If behavior changes intentionally, explain the mismatch and propose a separately versioned baseline. For transport changes follow [the Bun instructions](transport/README.md). For dashboard and research page changes follow the [build instructions](community/monitoring.md) and inspect the generated diff.

## Submit and get credit

Open a focused PR with the [review checklist](.github/PULL_REQUEST_TEMPLATE.md). Include what you ran, what remained untested, and any assistance or relevant affiliation. Contributions are under the [MIT license](LICENSE). Submit only material you can share under it.

Reviewers check the source revision, schedule, control and evidence before adding a public report to the [ledger](community/ledger.json). A confirmed discrepancy earns the same credit as a confirmed match. A second run by the same person adds evidence without increasing the contributor count. Credit uses a public GitHub handle only with permission. You can decline listing or request removal. Disclose funding or project affiliation so we can classify independent runs accurately.

## Keep reports safe

Review every line before sharing. Remove credentials, paths, machine names, customer data, prompts and private URLs. Do not attach raw environment dumps or provider logs. For suspected security problems use GitHub private vulnerability reporting if available and keep sensitive details out of public issues. Discuss the evidence respectfully, especially when results disagree.
