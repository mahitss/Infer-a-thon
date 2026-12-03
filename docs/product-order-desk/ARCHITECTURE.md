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
`ToolGateway`, which rejects tools outside `ALLOWED_TOOLS`, enforces strict
lifecycle preconditions, blocks terminal state overwrites via explicit
`BEGIN IMMEDIATE` checks plus SQLite triggers, and commits mock execution +
`idempotency_ledger` + `orders` + `order_version` + `audit_event` atomically.
`generate_order_receipt` is restricted to `guarded_send()` verification on
approved/completed canonical orders and cannot write raw unguarded envelopes.

## Authoritative lifecycle & idempotency
`packages/domain/lifecycle.py` is the single lifecycle source of truth (`STATES`,
`TRANSITIONS`, `outcome_to_lifecycle_state`, `transition_order`). `rules.ALLOWED_TRANSITIONS`
is a read-only `MappingProxyType` derived directly from `lifecycle.TRANSITIONS`.
`MockOrderAPI.execute` and `ToolGateway.write_mock_transaction_once` bind each
`idempotency_key` globally via `idempotency_ledger` to `(order_id, order_hash)`:
cross-order reuse or payload changes fail with conflict (`409` / `PermissionError`),
while same-order retries serialize to the single committed transaction.

## Agent tool safety & confidence semantics
`ToolRegistry` reserves the 24-call budget and 32-step budget before invoking
tools (including nested calls), records failed/error attempts inside `agent_trace`
with redacted error text, uses deterministic SHA-256 argument hashes, and wraps
top-level tool calls in bounded thread timeouts (`tool_timeout_s`).
Catalogue matching separates confidence ranking categories (`EXACT_MATCH`,
`HIGH_CONFIDENCE_CANDIDATE`, `REVIEW_REQUIRED`, `AMBIGUOUS`, `NO_MATCH`) from
commercial approval: generic pack/unit fragments abstain safely and mandatory
clarifications/negations/discontinued SKUs override confidence ranking.

## Guard boundary
`prepare_outbound()` freezes exact outgoing bytes into immutable
`OutboundPayload`, verifies complete value parity (`order_id`, `sku`, `price`,
`quantity`, `unit`), calls SIE Guard, and creates a SHA-256 message-bound
`GuardReceipt`. `guarded_send()` atomically consumes the receipt in SQLite before
`MockMessaging.send()` writes to `outbox`. During HTTP order execution, valid
orders consume their `ISSUED` Guard receipt when passing through `GUARDED ->
EXECUTED_MOCK -> COMPLETED`. Live mode requires `SIE_MODE=LIVE`, `SIE_LIVE_ENABLED=1`
and a valid key; any missing prerequisite fails closed.

## Data flow
evidence (immutable SHA-256) -> derived text provenance -> format validation ->
extraction -> identity -> token-boundary matching -> ledger & ACTIVE SKU checks ->
deterministic rules (`units_per_carton`, negation, price parity) -> reply -> Guard ->
human approval (bound to outer + canonical digest) -> single-use Guard receipt
consumption -> idempotent mock execution -> COMPLETED atomic commit & audit.

## Persistence
SQLite at `var/order_desk.sqlite3`; immutable evidence under `var/evidence/`.
Both are gitignored.
