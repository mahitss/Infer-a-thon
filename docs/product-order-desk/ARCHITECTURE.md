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
`prepare_outbound()` runs deterministic policy validation, then SIE Guard, then
checks the approval requirement. Any failure raises `OutboundBlocked`. Guard PASS
is not approval. Live transport is disabled unless explicitly enabled.

## Data flow
evidence -> extraction -> identity -> matching -> ledger facts -> deterministic
rules -> reply -> Guard -> approval -> mock execution -> transaction JSON -> audit.

## Persistence
SQLite at `var/order_desk.sqlite3`; immutable evidence under `var/evidence/`.
Both are gitignored.
