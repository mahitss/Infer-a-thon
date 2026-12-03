# Product Hypothesis Review — B2B Deal Reconstruction

**Mission:** M001 pre-brief preparation  
**Status:** hypothesis only; not validated

## Actual hypothesis (from repository at HEAD `5e8c477`)

Reconstruct the negotiated state of **one Indian B2B transaction** from original communication evidence (chat exports, voice notes, quotations, documents), then reconcile that state against downstream POs, delivery records and invoices. Guiding rule: "No accepted term without evidence. No conclusion without provenance. No external action without human approval." Silence and generic acknowledgements never equal acceptance.

H1–H4 (`docs/m001-product-owner-review.md:43`) are explicitly unvalidated: distinct workflow exists; users will assemble a bounded evidence packet; explicit uncertainty plus human review increases trust; field-level provenance is judge-visible.

## What is actually built

Nothing that tests the hypothesis. The repository contains documentation plus two diagnostic toolkits:
- SIE feasibility harness (mocked SDK tests; local inference BLOCKED)
- deterministic team-assignment governance validator (M001 process tooling)

No reducer, reconciliation engine, evidence ingestion, agent loop or product code exists. All architecture components are PROPOSED; ADR-001 is PROPOSED with Product Owner approval pending; D-PO-01…17 are PROPOSED.

## Contradictions and unresolved tensions

1. PRD's recommended MVP is text-first and defers the agent loop, while the competition rewards agents that act — the largest strategic tension (A7/D8).
2. Two different meanings of "evidence model" across docs.
3. RAM figure discrepancy between M001 documents (~1.0–1.6 GB vs ~2.23–2.83 GB available).
4. PRD vs recommended MVP scope mismatch.
5. Working-name collisions (`saudasetu.com` and a TechIndium Sauda Setu product) — trademark not cleared.
6. Consent/ToS for WhatsApp exports not cleared (A2/D7).
7. No labelled corpus, baseline comparison, false-acceptance/false-conflict rates or SIE measurement (A3/A4/A5/A6).
8. Governance gates open: M001 OPEN, M002 UNAUTHORIZED, only Research Owner accepted in conversation.

## Recommendation

Keep the hypothesis for pre-brief preparation only. Do not declare it validated, do not start M002, and do not commit to a build until the 5 December brief and Product Owner decisions resolve the tensions above. Re-run falsifiers D1–D10 after the brief.
