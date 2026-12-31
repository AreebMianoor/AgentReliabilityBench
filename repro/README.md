# Reproduce the SDK handoff study

Run `sh repro/run.sh` in a trusted local checkout with Git and Docker. The build uses the committed tree at HEAD and downloads Python 3.12 slim and pinned Python dependencies. The base image tag can change. Run time is offline and unprivileged. No credentials or host mounts are needed. A local image remains in Docker's cache.

A successful run checks the recorded fixtures, runs the two scripted SDK adapters, verifies 140 fresh trials, compares their bytes and prints a SHA-256 digest. This does not rerun Bun, PostgreSQL or the voice samples. For an independent report record the commit, image ID, runtime versions, architecture, digest and any mismatch. Review logs for sensitive paths before sharing.
