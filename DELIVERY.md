# Repeated speech and stale workers

Companion to [Exactly Once, Wrong Worker](research/exactly-once-wrong-worker.md). Run `python3 verify_delivery.py` from the repository root to check the saved results offline. The two experiments have different denominators. No shared reliability score is implied.

## Pipecat delivery

[Before](https://github.com/pipecat-ai/pipecat/commit/7d96b511273d93a84ba1a1c762a89ea3a70477e1) · [PR head](https://github.com/pipecat-ai/pipecat/pull/7754/commits/1154a636bcbd31b4efe2528e8edbacbab29ee385) · [Pipeline](voice/delivery.py)

Six scenarios × two revisions × five repetitions. The same scripted Responses WebSocket answers by user input. A TTSService adapter maps each completed sentence to prerecorded eSpeak NG speech. BaseOutputTransport delivers 40 ms chunks over TCP loopback. We compare receiver bytes against reference PCM. For the partial-text disconnect, 7d96b51 delivers the first phrase twice in 5/5 trials and 1154a63 delivers it once in 5/5, reducing received audio by 30,720 bytes (960 ms). The new code surfaces a recoverable error. Both revisions successfully retry when disconnected before text.

After three delivered chunks the interruption fixture holds the fourth write until Pipecat processes an InterruptionFrame. That write finishes and the remaining queued speech is discarded. With simultaneous reconnect the original code issues a redundant request but interruption masks the duplicate at the receiver. In all 60 trials the next answer arrives once. A zero-PCM first turn shows why byte totals cannot certify audible speech. This is a content test with pacing disabled and no live phone or cloud provider. The repeated phrase is a full sentence within an unfinished model response.

Use CPython 3.12 with Pipecat and its test dependencies installed per checkout. Run in voice/ using the indicated checkout's src and test helpers. The committed PCM files are the reference. To generate new inputs in a separate directory, install espeakng-loader==0.2.4 and run speech.py on Linux. Voice engine versions can change sample bytes.

```sh
PYTHONPATH="$BASE/src:$BASE" python delivery.py before 5 > /tmp/voice-before.jsonl
PYTHONPATH="$PR/src:$PR" python delivery.py patched 5 > /tmp/voice-patched.jsonl
```

Run in a scratch copy because the first repetition writes WAVs. Compare each JSONL with the corresponding saved file. Tests require Python assertions enabled.

## Competing workers

[Experiment](workers/workers.py) · [Results](workers/workers.jsonl)

Five policies × five schedules × five repetitions. Eight independent client processes synchronize before the race. In the reassignment case an old worker pauses, ownership advances from epoch 1 to 2, and the old worker continues first. Other cases force an exit before commit or immediately after commit but before acknowledgement. Epoch 1 is valid in the latter case. Only the reassignment case makes an epoch 1 effect stale.

| Policy | Race rows | After reassignment | Lost acknowledgement |
|---|---:|---|---:|
| Blind | 8 | Both owners wrote | 2 |
| Check ownership before the pause | 8 | Both owners wrote | 2 |
| Lock and check inside transaction | 8 | New owner only | 2 |
| Unique tenant and operation | 1 | Stale owner only | 1 |
| Transactional check plus uniqueness | 1 | New owner only | 1 |

All cases with an uncommitted crash and all controls produced one effect. The combined policy also rejects a changed payload and allows another tenant to use the same operation ID. These are checks against a dedicated database on one Linux host. A remote side effect outside that transaction requires separate destination support. The model uses deterministic reassignment and does not simulate clock drift, partitions, replicas or host failover.

Use a non-root Linux account and CPython 3.12. Install pgserver==0.1.4 and psycopg[binary]==3.3.11 into a clean virtual environment. Run `python workers/workers.py > /tmp/worker-results.jsonl` and compare with workers/workers.jsonl. The script creates a disposable PostgreSQL 16.2 cluster under a private temporary directory, restricts the local socket to the owner, disables TCP and stops its own cluster on exit. No existing DSN is needed.

A separate lock contention probe checks that a second session cannot acquire the lease row during a protected write. This probe is outside the 125 trial records. Both full suites reproduced identical JSONL on a second execution. AI-assisted implementation and verification.
