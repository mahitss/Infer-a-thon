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
- `POST /api/v1/auth/login` exchanges a token for an in-memory session (`Authorization: Bearer <session-id>`), deriving a non-secret pseudonymous `actor_id` (e.g., `local-operator-<hash>`). Bearer `session_id` tokens are never written to `approval_record`, `audit_event`, logs, or error payloads (`AuthManager.redact`). Sessions expire after 30 minutes and UI keeps tokens purely in memory.
- All sensitive API routes require a session; all mutating routes require the operator role. `/api/v1/healthz` and `/api/v1/auth/status` are the only public API routes.
- `Origin` headers must match `ORDER_DESK_ALLOWED_ORIGIN` (default localhost). Security headers include `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, and restrictive `Content-Security-Policy` (`default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'`).
- Login attempts are rate-limited per client address (5 failures / 60 s). Route parsing uses exact regexes and converts malformed JSON/Base64/file types into HTTP 400 errors cleanly.
- **File & provenance hardening (M002.7.1):** Uploads validate magic bytes against claimed extensions/channels, reject `.html`/`.exe`/script files, preserve raw SHA-256 bytes immutable on disk (storing derived/transcribed text separately linked to `parent_evidence_id`), reject conflicting `text_override` on text uploads, enforce streaming bounded PDF `zlib` decompression (stream/total size and 100x ratio caps), and validate image/audio bounds.
- `SIE_API_KEY` is never used as the operator token.

## Approval, execution & Guard receipt integrity (M002.7.1)

- **Central approval validation (`validate_approval_record`):** Enforced consistently across HTTP `/approvals` and direct `MockOrderAPI.execute()` calls: verifies `status == 'APPROVED'`, `revoked_at is None`, valid UTC `expires_at > now`, non-agent human `actor_id`, `authority_epoch` restart continuity, and strict canonical digest parity across both top-level `order` fields and `approval_requirement.bound_order`.
- **Restart & terminal-state semantics:** `ApprovalService` stores in-memory session authority bound per boot `authority_epoch`. Server restart invalidates stale pre-restart approvals fail-closed (HTTP `409` / `PermissionError`) across both HTTP and `MockOrderAPI`. Terminal orders (`COMPLETED`, `FAILED`, `REJECTED`) cannot be approved, executed again, or mutated to `REJECTED`; all human approve/reject/execute attempts record persistent `audit_event` rows.
- **Cross-order idempotency:** `idempotency_key` binds atomically in SQLite (`idempotency_ledger` + `mock_transaction`) to `(order_id, order_hash)`. Reusing a key across orders or payloads fails with HTTP `409` / `PermissionError`.
- **Guard receipt lifecycle:** Issued receipts persist in `guard_receipt` with fixed-width UTC timestamps and `TEST_ONLY_PASS` (`authoritative: false`) when offline. During HTTP mock execution (`APPROVED -> GUARDED -> EXECUTED_MOCK -> COMPLETED`), `guarded_send()` atomically marks the order's receipt `CONSUMED`, logs `security_event`, and writes the simulated receipt to `outbox`. Consumed/expired/revoked receipts fail closed and cannot authorize live sends.

## Known unresolved limitations before external pilot

- Single shared local operator token (`ORDER_DESK_OPERATOR_TOKEN`) lacks per-user SSO/RBAC and two-person maker-checker separation (`F-18`: same operator token can create, approve, and execute locally).
- Approval authority relies on in-memory `ApprovalService` state rather than signed HSM/KMS durable credentials.
- Live multimodal/Guard inference (`Whisper`, `GLM-OCR`, `Docling`, `Qwen3Guard`) remains unconfigured/offline (`authoritative: false`).
- SQLite single-node persistence and localhost HTTP server are prototype-only; do not expose to untrusted networks without production authentication and TLS.
