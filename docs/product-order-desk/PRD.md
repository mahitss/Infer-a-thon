# Product Requirements â€” Multilingual B2B Order Desk (approved MVP)

## Problem
Small Indian distributors receive orders as WhatsApp-style text, voice notes and
photographs. Operators manually guess SKUs, check stock and credit, then write
replies. Wrong guesses create wrong fulfilment and disputed commitments.

## Users
Primary: order-desk operator at a small Indian distributor. Secondary: reviewer
who approves financial commitments.

## Scope
- Inputs: text, voice, photograph (plus PDF purchase order as an additional format).
- Languages: English, Hindi, Hinglish. Reply in the customer's language.
- Extraction of amounts, dates and item references with source spans.
- Messy-reference catalogue matching with calibrated confidence and abstention.
- Customer identity resolution separate from product matching.
- Deterministic inventory and credit rules; six order outcomes.
- Human approval before any financial commitment.
- SIE Guard on every outgoing message; fail closed.
- Structured transaction JSON and append-only audit trace.
- Synthetic catalogue, customers, ledger and mock order APIs only.

## Out of scope
Live WhatsApp/telephony, real ERP or payment integration, real customer data,
deployment, paid infrastructure, participant research, multi-tenant production
guarantees.

## Acceptance
See `EVALUATION.md` and `tests/`. The five mandatory demo cases are in
`evaluation/datasets/order_desk/raw_inputs/demo_cases.json`.
