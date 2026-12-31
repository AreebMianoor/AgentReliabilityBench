# One approval, zero or two orders

A scripted agent requests one order. We approve the tool once, serialize the approved RunState, and use that same snapshot in nine independent SQLite databases. Each column changes only when the worker stops. Each row changes how the destination recognizes the operation.

| Orders in the destination | No crash | Crash before write | Crash after commit |
|---|---:|---:|---:|
| Retry without a unique key | 1 | 1 | **2** |
| Save a separate claim first | 1 | **0** | 1 |
| Enforce uniqueness on the order | 1 | 1 | 1 |

The middle row is the easy one to miss. A worker commits a claim, then exits before inserting the order. The next worker sees the claim and skips the write. The run finishes with no order. The model's scripted final text is identical in all nine cases. The test checks the destination directly.

## Reproduce

Tested on Linux, CPython 3.14.10 with openai-agents 0.30.0 and SDK source 66f3ca382d1bcb97850aaf7fbb8ecd7627d01a87. Run from the extracted folder.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install openai-agents==0.30.0
.venv/bin/python replay.py
.venv/bin/python test_replay.py
```

Installation needs package access. Execution uses ScriptedModel, disables tracing and requires no model credentials. It creates temporary databases and deliberately exits disposable child processes with code 73. Each crash case starts a fresh worker that restores the approved JSON. The parent stays alive. Each case has one simulated order with fixed arguments. The script never accepts serialized state from outside the process tree.

## What the test establishes

All six crash cases invoked the tool twice. The unique index allowed a single committed row in each protected case. As a negative control, replacing CREATE UNIQUE INDEX with CREATE INDEX in a disposable copy makes the test fail on the protected after-commit case.

This illustrates the SDK's [documented recovery contract](https://github.com/openai/openai-agents-python/blob/66f3ca382d1bcb97850aaf7fbb8ecd7627d01a87/docs/human_in_the_loop.md#recovering-after-a-crash) and complements [#5409](https://github.com/openai/openai-agents-python/issues/5409). It makes no claim of an SDK defect. Replaying the snapshot here is deliberate fault injection.

In this example the database row *is* the effect. A local claim or unique row cannot protect a separate payment, email or booking service. For an external action, bind a stable operation ID to the intended tenant and parameters, enforce it where the action commits, and respect retention limits. If a prior request can still commit and no reliable protection exists, hold the operation for reconciliation.

AI-assisted implementation and testing. All data is synthetic.
