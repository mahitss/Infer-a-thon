# Agentic Multilingual B2B Order Desk

- **Workflow:** A small Indian distributor's order-desk operator turns WhatsApp-style orders — messy text, voice notes, photos and PDF purchase orders in mixed languages — into a checked, approved order without retyping.
- **Input:** Text, voice notes, photographs and PDFs in English, Hindi and Hinglish, plus a synthetic catalogue, inventory, credit and customer ledger.
- **Action:** The agent extracts typed fields with provenance, matches references to catalogue entries, abstains when ambiguous, applies deterministic stock/credit rules, requests human approval for money commitments, checks the outgoing message with a Guard model, and submits a mock order with a structured JSON result.
- **Proof:** Five deterministic offline cases across four input formats and three languages, expanded automated unit/regression/adversarial test suites (`tests/`), 84 scenario benchmarks evaluated in isolated temp sandboxes, bounded agent tool execution, single-use Guard receipts, and atomic mock execution with idempotency isolation.

Superlinked has permission to republish this project as an example.

> **Status (M002.7.1 — Local Remediation Hardened Prototype):** Offline competition prototype hardened against M002.7 findings on local branch `fix/order-desk-m0027.1-integrity-remediation`.
> - **Actually working locally:** Deterministic text/clause parsing, negation & price-conflict checks, `units_per_carton` conversion, DISCONTINUED SKU blocking, token-boundary catalogue matching, bounded streaming PDF decompression, file signature verification, authoritative lifecycle state machine, SQLite single-use Guard receipts, cross-order idempotency isolation, atomic order/audit commits, local token UI + CSP headers.
> - **Mock / Simulated (Non-Authoritative):** All Guard verdicts are `TEST_ONLY_PASS` (`authoritative: false`), outbound messages go only to SQLite `outbox` (`MOCK`), financial executions are SQLite `MockOrderAPI` (`EXECUTED_MOCK`), and `ApprovalService` relies on in-memory session authority (explicitly failing closed on server restart).
> - **Not Implemented / Unavailable:** Live Whisper ASR, GLM-OCR, Docling, Live SIE Guard (`SIE_MODE=LIVE` fails closed without credentials), multi-principal maker-checker SoD across separate accounts (single operator token limitation), and external ERP/banking integrations.
> **NOT production-ready:** External pilot and production deployment require real identity/SoD authentication, durable KMS-backed approvals, and validated live multimodal/Guard inference.

## Quickstart

Requires Python 3.12+ and no third-party packages. Live SIE mode is disabled by default.

```
python -m unittest discover -s tests -v
python evaluation/run_evaluation.py
python evaluation/demo/run_demo.py
python evaluation/run_multimodal_evaluation.py
python evaluation/run_e2e_workflow.py
```

To run the operator UI:

```
python -c "import secrets; print(secrets.token_urlsafe(32))"
set ORDER_DESK_OPERATOR_TOKEN=<paste generated value>
python -m apps.b2b_order_desk.server
```

Open http://127.0.0.1:8765 and sign in with the token. See [setup instructions](docs/product-order-desk/SETUP.md) for configuration and troubleshooting.

## Project documents

- [Product requirements](docs/product-order-desk/PRD.md)
- [Architecture](docs/product-order-desk/ARCHITECTURE.md)
- [Security](docs/product-order-desk/SECURITY.md)
- [Evaluation](docs/product-order-desk/EVALUATION.md)
- [Setup and run](docs/product-order-desk/SETUP.md)
- [ADR-002](docs/product-order-desk/ADR-002.md)
- [Historical competitive landscape](docs/competitive-landscape.md)

## Core principle

**No accepted term without evidence. No conclusion without provenance. No external action without human approval.**

AI-derived assertions remain provisional until supported by source references and, where required, human review. Silence, generic acknowledgements and model confidence alone are never proof of acceptance.

## Team

- **Product Owner:** Mahit — vision, priorities, acceptance and final decisions.
- **Principal Architect / Engineering Lead:** ChatGPT — research, specifications, architecture, security, QA and milestone verification.
- **Implementation Engineer:** Codex — repository implementation, tests, debugging and implementation documentation.

## Budget and data constraints

- Target ₹0 development spend unless explicitly approved otherwise.
- SIE Serverless is usage-priced and is not assumed free; no live inference or credits were used in this prototype.
- Use synthetic/public data by default. Do not upload real commercial evidence to hosted inference without explicit data-processing approval.
- Never commit secrets, credentials, customer documents or private transaction data.

---

## Historical M001 baseline (preserved)

The following text is preserved verbatim from the M001 discovery baseline. It describes the original provisional concept, not the current implementation. M001 governance records and ADR-001 are unchanged.

> Provisional project concept for Geek Room × Superlinked Infer-a-Thon. Product branding is undecided.

### Mission (historical)

Reconstruct the negotiated state of one Indian B2B transaction from original communication evidence (chat exports, voice notes, quotations and other artifacts), then reconcile that state against downstream purchase orders, delivery records and invoices.

The system must distinguish proposals from accepted commitments, preserve original evidence, expose uncertainty, and route ambiguous cases to a human. It is not an ERP, legal-advice system, collections bot, or autonomous procurement agent.

### Status (historical)

- **Milestone:** M001 — Product Discovery & Technical Foundation
- **Status:** Documentation package drafted; Product Owner approval and official problem-statement fit pending.
- **Implementation:** Not started.
- **Initial repository inspection (historical, 2026-11-19):** at that time the repository was empty (size 0, no branches; tree and commit-history requests returned HTTP 409). This describes the starting state only, not the current repository.
- **Initial GitHub API write attempt (historical, 2026-11-19):** the GitHub Contents API returned HTTP 403 `Resource not accessible by integration`; no remote files or commits were created by that attempt. This was superseded by the successful local Git import recorded below.
- **Documentation baseline:** the initial documentation package was committed on `main` as `d5e5e18757285a28eb9975afcca599be2be6316f` (`docs: establish Infer-a-Thon M001 discovery baseline`) and pushed to `origin/main` without force. The remote commit SHA was verified with `git ls-remote` and the GitHub API tree.

### Project documents (historical)

- [Product Requirements Document](docs/PRD.md)
- [Competitive Landscape & Prior Art](docs/competitive-landscape.md)
- [Proposed Architecture](docs/architecture.md)
- [ADR-001: Evidence-first Modular Monolith](docs/ADR-001.md)
- [Roadmap & Acceptance Gates](docs/roadmap-and-acceptance.md)
- [Research Sources & Verification Notes](docs/research-sources.md)
- [M001 Verification & Blockers](docs/m001-verification.md)

### Core principle (historical)

**No accepted term without evidence. No conclusion without provenance. No external action without human approval.**

AI-derived assertions remain provisional until supported by source references and, where required, human review. Silence, generic acknowledgements and model confidence alone are never proof of acceptance.

### Competition constraint (historical)

The event announcement supplied by the Product Owner says final briefs and criteria are released on 2026-12-05, followed by a seven-day build period (2026-12-05–2026-12-11). This concept must be checked against the actual brief before implementation begins.

### Research caveat (historical)

The project is not claimed to be globally unprecedented. There are adjacent procurement, commitment-tracking, invoicing, commodity-trade ERP and dispute-evidence products, plus academic prior art in agreement/commitment extraction. The proposed differentiation is end-to-end, source-linked reconstruction of negotiation state across conversational evidence and later transaction artifacts. This remains a hypothesis to validate.
