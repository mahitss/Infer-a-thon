# Agentic Capability Gap Analysis

**Mission:** M001 pre-brief preparation  
**Status:** analysis only; no framework or SIE dependency introduced

## Critical gap

The repository has **zero implemented agentic capability**. The proposed negotiation state engine, human review, evidence model and agent loop are all PROPOSED. The recommended MVP explicitly defers the agent loop; D-PO-15 defers implementation; ADR-001 is unapproved. Meanwhile the competition rewards agents that retrieve, reason and act.

## Which components genuinely need an agent

An agent is justified where **steps are unknown and the result is checkable**:
- **Evidence retrieval:** decide which messages/documents matter for a disputed term across mixed channels; bounded search over an evidence index.
- **Document classification:** classify noisy exports (quote, PO, invoice, delivery note, chat export, voice note) where format varies.
- **Information extraction:** propose candidate term claims from unstructured text with spans; the deterministic reducer decides status.
- **Retrieval/reranking:** order supporting vs conflicting evidence for a term; SIE Score is a candidate supporting capability.
- **Bounded investigation:** follow allowlisted read-only tools to resolve "needs review" items (fetch excerpt, compare values, inspect history, draft clarification).
- **Failure recovery:** when tools fail or evidence is ambiguous, stop and route to human review rather than guessing.

## Which must remain deterministic

- **Commercial-state decisions:** term status (PROPOSED / ACCEPTED_CANDIDATE / CONFLICTED / etc.) computed by a versioned reducer with explicit rules; silence and generic acknowledgement never become acceptance; contradictions stay visible.
- **Evidence identity and provenance:** SHA-256 of originals, source spans, immutable originals, derivative hashes, audit log.
- **Human approval gate:** confirm/reject/correct with reason, stored separately from model suggestions, append-only audit.
- **Reconciliation outcome:** MATCH/CONFLICT/MISSING/AMBIGUOUS computed deterministically from accepted terms vs artifacts.
- **Authorization and external actions:** no sending, filing, payment, ERP write-back.

## Required agent controls

Allowlisted read-only tools; step/time/output budgets; persisted `AgentRun` and `AgentToolCall` traces; model cannot finalize state; human approval before consequential action; action verification; deterministic verifier over agent output; no external messages.

## Traceability and verification

Every agent step must be replayable from persisted traces; every proposed claim must link to a source span; contradictions and uncertainty must remain visible; the deterministic verifier must be able to reject agent proposals.

## SIE position

Do not introduce SIE as a dependency by default. Officially, Track 2 requires SIE for at least one supporting capability; Track 1's requirement is unstated. Local SIE is BLOCKED (no Docker engine, no inference, insufficient RAM). Plan one SIE-shaped capability (e.g., Extract or Score) as a **conditional adapter** behind an interface; exercise it only if infrastructure and Product Owner authorization permit. No claim of tested SIE capability is made.

## Bottom line

The product becomes agentic by adding a bounded, traced investigation loop around a deterministic core — not by replacing the core with an LLM. The agent loop is the single largest capability gap relative to the competition preview and the largest MVP scope decision for 5 December.
