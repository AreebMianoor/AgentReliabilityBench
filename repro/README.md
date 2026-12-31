# Rerun the SDK handoff study

From a trusted checkout of current main, with Git, a POSIX shell and Docker running Linux containers, run one command.

```sh
sh repro/run.sh
```

The command uses committed HEAD for the experiment, ignores local edits to the experiment and prints the revision and image ID. Use a clean checkout. This runner was added after v0.5.1 and tests the same archived traces. For a manual run at the release tag see [REPRODUCE.md](../REPRODUCE.md).

The build downloads Python 3.12 slim and pinned dependencies. The image tag can change. The experiment runs offline as an unprivileged user with a read-only root, disposable temporary storage, no host mounts and a 1 GiB memory limit. No credentials are required. Docker retains its build cache and image.

## Read the result

Expect 140 fresh records matching the archive byte for byte. In each SDK, the five unique-key handoffs should report writer 1 under owner 2. All five fenced handoffs should report writer 2 under owner 2. A second run temporarily disables fencing. Exactly ten records must change and the verifier must reject them. A missing record, timeout or installation error is not a successful negative control.

Record the exit code immediately with `echo $?`. Success ends with `PASS: 140 exact matches. Disabling fencing changed exactly 10 handoffs.` The digest covers the normal JSONL file. These are scripted SDK calls. The command does not execute Bun, voice or PostgreSQL experiments.

If Docker cannot connect, start your local Linux container engine. For a build failure record the failing dependency and architecture. For a mismatch use the manual run to retain fresh records and isolate the first difference. [Report a match or discrepancy](https://github.com/AreebMianoor/AgentReliabilityBench/issues/new?template=reproduction.md) after removing private details.
