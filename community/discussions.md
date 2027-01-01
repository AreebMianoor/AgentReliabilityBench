# Discussion drafts

These are proposed opening posts. Check existing threads before publishing.

## Show and tell · Can you reproduce the ten changed handoffs?

From a clean checkout run `sh repro/run.sh`. Which platform did you use? Did the normal run match the archive and did disabling fencing change exactly ten rows? Share a [sanitized report](https://github.com/AreebMianoor/AgentReliabilityBench/issues/new?template=reproduction.md). If setup failed, the first failing step and platform are useful too.

## RFC · What should a receipt prove when ownership changes?

[Draft 0.1](../spec/README.md) compares the writer with the owner at commit. Some destinations assign authority at dispatch instead. Can you give a synthetic example where those rules disagree and explain which authorization model the destination promises? Include a minimal trace and the verdict you would expect. Please omit real customer and provider data.

## Adapter design · What should count as cancellation?

A caller may stop waiting while a child still runs. Which events can your SDK expose separately for caller cancellation, child termination and committed work? Pick [one adapter brief](README.md), name the public hooks you would use and describe the smallest control that could disprove your interpretation. Check for work already in progress before starting an implementation.
