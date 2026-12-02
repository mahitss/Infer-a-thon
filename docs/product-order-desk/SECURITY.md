# Security notes (M002.2 remediation)

## Execution modes

`SIE_MODE` is explicit and validated at startup and at the outbound boundary:

- `LIVE`: requires `SIE_MODE=LIVE`, `SIE_LIVE_ENABLED=1`, a non-empty `SIE_API_KEY`, the documented model and endpoint. Any missing prerequisite raises `SIEConfigurationError`; there is **no fallback to a stub** and no `PASS` is produced.
- `OFFLINE_TEST`: local synthetic simulation only. Results are `TEST_ONLY_PASS`, explicitly `authoritative: false`, and can never authorize a production send or outward message. No network access occurs.
- Any other value is rejected.

Only a genuine, validated LIVE Guard response can produce an authoritative `PASS`.

## Message-bound Guard receipts

`OutboundPayload` is immutable and holds the exact UTF-8 bytes that will be sent, plus recipient, channel, order id, order version and language. `GuardReceipt` binds a Guard verdict to `SHA-256` over length-prefixed exact fields. No normalization is applied: punctuation, amounts, currency, negation, Unicode and whitespace are preserved byte-for-byte.

`guarded_send()` re-verifies the receipt against the exact payload immediately before the mock sender writes to the outbox. `MockMessaging.send()` accepts only a `GuardedMessage` and verifies the digest again; arbitrary dictionaries with a forged PASS are rejected.

The message must not be mutated after Guard validation. Any mutation requires a new payload and a new Guard call.

## Human approval remains independent

Guard PASS is not approval, and approval is not Guard authorization. Mock order execution still requires a valid, unexpired, unrevoked, hash-matched human approval. In OFFLINE_TEST mode, mock execution is labelled as test-only and requires an explicit test decision flag. No real transaction or external side effect exists.

## Test-only verdicts

`TEST_ONLY_PASS` is a separate decision value. Production send paths reject it. Evaluation and demo reports declare `execution_mode: OFFLINE_TEST` and `guard_authoritative: false`; they never present simulated Guard results as SIE model performance.

## Run security tests

```
python -m unittest tests.test_guard_security -v
python -m unittest discover -s tests -v
```

Local prototype only: no API authn/authz, no CSRF protection, localhost bind by default. Do not expose to multiple operators or a network interface until those controls are added.
