# Transaction integrity · 1.0.0-rc.1

Run from the repository root. The gate needs Python 3.12 only. The optional SDK and VM probes run separately. Keep provider keys out of CI jobs that run untrusted code.

## Gate one synthetic adapter export

```sh
python -I releasecheck/gate.py settlement/verified.jsonl --max-tokens 71680
python -I releasecheck/gate.py settlement/blind.jsonl
```

The first command passes the reference cases. The second exits 1 with 26 failures. Replace the sample with your own [32-case adapter export](../settlement/README.md). Exit 1 blocks on a bad observation or aggregate budget overrun. Exit 2 means invalid or missing required evidence. Standard output contains JSON with per-case violations and input hashes. Optional reports default to unassessed. A passing local result never implies hosted verification.

Add this step after your existing pipeline has checked out the repository and generated the three synthetic files below. Use Ubuntu, Python 3.12 and read-only contents permission. The action uses no provider credential.

```yaml
- uses: AreebMianoor/AgentReliabilityBench/releasecheck@87f6a665debd3fc2c342ba6da51091c62e280bae
  with:
    trace: results/adapter.jsonl
    max-tokens: "71680"
    guests: results/guests.jsonl
    sandbox: results/sandbox.jsonl
```

Both optional paths above are required when specified. Omit them for a local-only profile. Use artifacts from a trusted run tied to the revision under test. Hashes identify input bytes. The checker cannot authenticate producers, prove freshness, or detect a fabricated report that conforms to the schema. The VM and provider checks exercise the reference probes, not your adapter.

## Real SDKs and Stripe

Install the pinned dependencies in an isolated Python 3.12 environment. The Linux amd64 mock binary used here is Stripe's v0.208.0 release.

```sh
python -m pip install -r wave2/agents.txt
python -m unittest releasecheck.test_gate
curl -fsSL https://github.com/stripe/stripe-mock/releases/download/v0.208.0/stripe-mock_0.208.0_linux_amd64.tar.gz -o mock.tgz
echo '5a0a707655d5e87ef37ca1ba3865a57d9d5eeb39978639751263fc9f62e249b2  mock.tgz' | sha256sum -c -
tar -xzf mock.tgz stripe-mock
python -m releasecheck.provider --mock ./stripe-mock > mock.jsonl
cmp mock.jsonl docs/provider.jsonl
```

The mock uses a local Unix socket. It checks request shape and fixture fields. Identity is deliberately unassessed.

**Optional hosted probe.** Only use an isolated Stripe sandbox you control. The command writes unconfirmed USD 25 PaymentIntents without payment methods. It makes ten POST requests across two SDKs. It does not confirm, capture or refund funds. Successful runs leave eight test objects. Sandbox webhooks may fire. Disable downstream integrations first. Never use live credentials.

Inject ARB_STRIPE_SANDBOX_KEY through an isolated secret manager using a test-only key. Do not place it in source, command arguments or output files. The client requires the test prefix and rejects live responses. Run only on trusted code.

```sh
python -m releasecheck.provider --stripe-sandbox > sandbox.jsonl
python -I releasecheck/gate.py settlement/verified.jsonl --require-sandbox sandbox.jsonl
```

For each SDK, a repeated key must produce the same ID. Two fresh keys must produce different IDs. Receipt recovery skips the second tool invocation. Exported reports omit client secrets, object IDs and keys. The hosted path has only been tested with doubles here. See [Stripe PaymentIntents](https://docs.stripe.com/api/payment_intents/create).

## Two virtual machines

Use a disposable Linux x86-64 environment with Python, cpio and trusted Alpine 3.24 package repositories. No KVM, privileged container or host network changes required. In a fresh directory under the checkout, extract the packages locally. Guest module names and package layouts are Alpine-specific.

```sh
mkdir -p lab/pkgs lab/root
(cd lab/pkgs && apk fetch -R qemu-system-x86_64 linux-virt busybox-static seabios)
for file in lab/pkgs/*.apk; do tar -xzf "$file" -C lab/root; done
python releasecheck/guests.py lab/root > guests.jsonl
cmp guests.jsonl docs/guest-failures.jsonl
python -I releasecheck/gate.py settlement/verified.jsonl --require-guests guests.jsonl
```

Reference environment used QEMU 11.0.5, Linux virt 6.18.71 and BusyBox 1.37.0. Packages can change. Two 192 MiB guests share a host, with separate kernels, volatile filesystems and an isolated Ethernet link over a loopback QEMU socket. Only run on a trusted local machine.

The destination appends a synthetic order and withholds the reply. The harness disables its virtual NIC, observes failed reachability from the client, kills the waiting client process and stops the listener. After healing, a new process retries the same order. A directory records the operation key in the guarded case. Key creation and append are separate. A destination crash between them could lose work. The probe does not cover durable storage, lost packets in a live provider connection or independent physical host failure.
