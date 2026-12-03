# Track 1 — Agentic Businesses in India: Alignment Assessment

**Mission:** M001 pre-brief preparation  
**Status:** [EARLY PREVIEW] mapping; product value [UNCONFIRMED]

## Official preview (source S-02)

"Build AI agents that solve real business workflows in the Indian context. Think beyond generic business automation. Explore challenges around relationship-driven deals, credit terms, WhatsApp and phone-based follow-ups, multilingual documents, and workflows that are often handled manually. The goal is to build agents that understand these business realities, make useful decisions, and help get things done."

## Alignment evidence

| Preview element | Our concept | Fit | Confidence |
|---|---|---|---|
| Relationship-driven deals | Negotiation event lineage (proposal/counteroffer/acceptance/revision) from mixed-channel evidence | Strong | [EARLY PREVIEW] mapping |
| Credit terms | Extracts payment terms/due date; reconciles vs PO/invoice | Medium — adjacent products exist | [EARLY PREVIEW] |
| WhatsApp and phone follow-ups | WhatsApp text export ingestion; clarification drafting; voice notes deferred | Medium-strong | [EARLY PREVIEW] |
| Multilingual documents | Hindi/Hinglish/English extraction proposed but deferred pending language/model verification | Medium on theme, low readiness | [UNCONFIRMED] |
| Manual workflows | "What was actually agreed" reconstructed from scattered artifacts | Strong if operator assumption A1 passes | [UNCONFIRMED] |
| Make useful decisions / get things done | Classifies state, targets clarification, drafts report; does not send/file/pay | Tension (A7/D8) | [EARLY PREVIEW] |
| Not an integration sprint | File upload, mock APIs and synthetic data allowed | Strong enabler | [OFFICIALLY CONFIRMED] |

## Practical value

Unvalidated. Macro payment-stress figures establish scale, not that negotiation mismatch is the cause or that operators want this tool. A synthetic evidence packet plus field-level discrepancy report is a permissible demonstration, not proof of demand.

## Agentic capability requirement

The event rewards agents that retrieve, reason and act. Our defensible shape is a bounded loop over allowlisted read-only tools with deterministic verification and human confirmation — "steps unknown, result checked". The current recommended MVP explicitly defers this loop, which is the single largest track-fit risk.

## Feasibility

Local SIE path is BLOCKED (no Docker engine, no inference, insufficient RAM for models); GPU-only capabilities and cookbook agent recipes requiring a paid API key are not authorized. A text-first, rule-based, synthetic-data demo is the only currently defensible ₹0 path and must be labelled as such.

## Recommendation

**Track 1 is the honest primary track** if the 5 December brief preserves this theme. Scope must be narrowed to one bounded reconstruction workflow, not "all B2B deal workflows". Track selection remains a Product Owner decision (D-PO-17) pending the official brief.
