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

## Operator authentication (M002.5)

- `ORDER_DESK_OPERATOR_TOKEN` is required for operator login; no default token exists. Use at least 32 random bytes. It is never returned by any API and is compared with `hmac.compare_digest`.
- Optional `ORDER_DESK_VIEWER_TOKEN` grants read-only access. Viewers cannot create orders, approve, reject or execute.
- `POST /api/v1/auth/login` exchanges a token for an in-memory session id (`Authorization: Bearer <session-id>`). Sessions expire after 30 minutes. The UI keeps the session id only in a JavaScript variable; it never writes tokens to local/session storage, IndexedDB, URL parameters or history.
- All sensitive API routes require a session; all mutating routes require the operator role. `/api/v1/healthz` and `/api/v1/auth/status` are the only public API routes.
- `Origin` headers must match `ORDER_DESK_ALLOWED_ORIGIN` (default localhost). No wildcard CORS. Security headers: `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`.
- Login attempts are rate-limited per client address (5 failures / 60 s). Errors never include token values.
- `SIE_API_KEY` is never used as the operator token.

## Guard receipt lifecycle (M002.5)

Receipts are server-issued, persisted in SQLite with states `ISSUED`, `CONSUMED`, `EXPIRED`, `REVOKED`, and carry a context digest binding recipient, channel, order id, order version, language, mode and model in addition to the exact-byte payload digest. `ReceiptStore.consume()` uses `BEGIN IMMEDIATE` and a conditional `UPDATE ... WHERE state='ISSUED' AND payload_digest=? AND context_digest=? AND expires_at > now`; exactly one row must change. A consumed receipt is never reset. `MockMessaging.send()` verifies the receipt is CONSUMED with matching digests before queuing a mock send, so direct adapter calls cannot bypass the pipeline. If a send fails after consumption, a fresh Guard call and new receipt are required. Test-only receipts are rejected by production send paths.

Local prototype only: no external identity provider, no production multi-tenant isolation, localhost bind by default. Do not expose to a network interface without a production auth review.
