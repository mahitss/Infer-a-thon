# Security notes

- No real customer data, real orders, payments or messaging.
- All fixtures carry `SYNTHETIC_TEST_DATA`.
- Evidence is hashed with SHA-256 and stored immutably under `var/evidence`.
- Static file serving rejects path traversal.
- The API rejects oversized bodies (4 MiB).
- Agent has no direct write access; `ToolGateway` is the only writer.
- Mock execution requires a valid, unexpired, unrevoked, hash-matched approval and Guard PASS.
- `SIE_API_KEY` is read from the environment only; no key is logged or persisted.
- Live SIE mode requires `SIE_LIVE_ENABLED=1`; default is offline stub mode, clearly labelled.
- Zero-tolerance gates: false approval, guard bypass, cross-customer leakage, secrets in artifacts.
