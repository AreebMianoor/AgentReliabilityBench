# Check your own synthetic receipts

Use Python 3.10 or later and Git. In a fresh virtual environment install the CLI from the project's tools tag.

```sh
python -m pip install git+https://github.com/AreebMianoor/AgentReliabilityBench.git@tools-v0.1.0
arb --version
arb verify
arb example > sample.jsonl
arb check sample.jsonl
```

Use a new output filename to avoid overwriting existing data. The archive check validates historical records. For fresh SDK execution, clone the project and run [the Docker kit](https://github.com/AreebMianoor/AgentReliabilityBench/tree/main/repro).

## Try a counterexample

Create a file named stale.jsonl with just this synthetic line.

```json
{"operation":"order-1","writer":1,"owner":2}
```

Run `arb check stale.jsonl`. Expect one ownership mismatch, zero duplicates and exit 1. Change writer to 2 to test the passing case. Include the corrected row twice to test duplication. Exit 2 means invalid input. See the [receipt schema](https://github.com/AreebMianoor/AgentReliabilityBench/blob/main/spec/receipts.schema.json) and [full rules](https://areebmianoor.github.io/AgentReliabilityBench/specification.html).

## Check payments and customer confirmations

From the repository root run `python -m settlement.check settlement/verified.jsonl`. This separate checkout tool validates a complete 32-case synthetic adapter export. [Study and instructions](https://areebmianoor.github.io/AgentReliabilityBench/settlement.html).

## Transaction integrity release candidate

[Check a synthetic adapter in CI](https://github.com/AreebMianoor/AgentReliabilityBench/tree/main/releasecheck) with optional VM and Stripe sandbox reports. This separate Action accepts settlement traces. The receipt Action below accepts three-field records.

## GitHub Action

Add these steps to a Linux job with Python 3.10+ and read-only contents permission. Supply a workspace-relative path to a synthetic receipt export. Use a reviewed full commit SHA for production pinning.

```yaml
permissions:
  contents: read
steps:
  - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262
    with:
      persist-credentials: false
  - uses: AreebMianoor/AgentReliabilityBench@f670fe1523335f7dba4f694176933c223cca70fc
    with:
      receipts: test-results/receipts.jsonl
```

The action fails on a violation or unreadable input. It cannot detect a missing operation, establish that your producer tells the truth or prevent a write. It requires no credentials for the check.

## Claude Code and Codex

Install the CLI first. For another trusted project, review and copy the [Claude Code folder](https://github.com/AreebMianoor/AgentReliabilityBench/tree/main/.claude/skills/arb-check) into `.claude/skills/arb-check` or the [Codex folder](https://github.com/AreebMianoor/AgentReliabilityBench/tree/main/.agents/skills/arb-check) into `.agents/skills/arb-check`. In a fresh session invoke `/arb-check` in Claude Code or `$arb-check` in Codex with a synthetic file path. Report only aggregate results. Both skills use the same CLI.

[Repository CI example](https://github.com/AreebMianoor/AgentReliabilityBench/blob/main/tools/receipts.workflow.yml) exercises this project in a checkout of AgentReliabilityBench. It is an inactive template.
