# Architecture â€” additive modular monolith

```
apps/b2b-order-desk/   HTTP API + operator UI (stdlib only)
packages/domain/       money, envelopes, catalogue, identity, ledger, rules, approvals
packages/ingestion/    evidence vault, hashes, format detection
packages/matching/     deterministic matching with abstention
packages/sie/          provider-neutral adapter + strict Guard parser
packages/messaging/    bilingual templates + fail-closed outbound pipeline
packages/agent/        bounded orchestrator + 18-tool registry
packages/integrations/ mock order + messaging APIs
packages/storage/      SQLite schema + the only write gateway
evaluation/            54 scenarios, isolated gold labels, runner, demo
```

## Write boundary
The orchestrator never receives a database connection. All writes go through
`ToolGateway`, which rejects tools outside `ALLOWED_TOOLS`. Mock APIs validate
approval and Guard PASS before writing a transaction.

## Guard boundary
`prepare_outbound()` freezes the exact outgoing bytes into an immutable
`OutboundPayload`, calls SIE Guard, and creates a SHA-256 message-bound
`GuardReceipt`. `guarded_send()` re-verifies the receipt against those exact
bytes immediately before the mock sender writes to the outbox. `TEST_ONLY_PASS`
from OFFLINE_TEST mode is rejected by production send paths. Guard PASS is not
approval. Live mode requires explicit `SIE_MODE=LIVE`, `SIE_LIVE_ENABLED=1` and
a valid key; any missing prerequisite fails closed.

## Data flow
evidence -> extraction -> identity -> matching -> ledger facts -> deterministic
rules -> reply -> Guard -> approval -> mock execution -> transaction JSON -> audit.

## Persistence
SQLite at `var/order_desk.sqlite3`; immutable evidence under `var/evidence/`.
Both are gitignored.
