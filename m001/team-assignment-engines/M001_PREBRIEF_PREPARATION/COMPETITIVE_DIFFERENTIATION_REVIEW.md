# Competitive Differentiation Review

**Mission:** M001 pre-brief preparation  
**Access date:** 2026-11-29  
**Evidence:** `analysis/competitive_track_research.md` and repository `docs/competitive-landscape.md`

## What competitors publicly solve

| Product | Publicly claimed capability | Overlap with our differentiators |
|---|---|---|
| Kinnow | Contract-promise vs PO/goods-receipt comparison; shows reasons and confidence; only alerts when unsure; nothing filed/paid/posted until a person approves; records approvals/corrections | Overlaps differentiators 3, 5, 6 |
| TextMine | Evidence packs from invoices/POs/contracts/delivery/correspondence; source-aware outputs tied to evidence and review state | Overlaps differentiators 3, 4 |
| Kendraa | Ordered WhatsApp conversation reconstruction with provenance, ingestion hash and per-message states | Overlaps differentiators 1, 4, 5 |
| Riffit | Quote → acceptance → contract → invoice lineage with v2 revisions, Hinglish/voice AI and status tracking | Overlaps differentiators 1, 3, 5 |

Superlinked cookbook supplies reference recipes for source-for-every-line extraction, delivery-vs-PO checks and guarded agents — further eroding "we invented this" claims.

## Six proposed differentiators — verdict

Four of six (3 cross-artifact reconciliation, 4 field-level provenance, 5 explicit uncertainty, 6 bounded human-gated agent) are substantially described publicly. Two (negotiation event ledger; silence/generic ack ≠ acceptance) are comparatively less described but remain [UNCONFIRMED], not proven unique.

## Remaining differentiation hypothesis

The only comparatively open combination is:
1. reconstruct the temporal negotiation-event sequence from original mixed-channel evidence;
2. apply a deterministic rule that silence or generic acknowledgement never becomes acceptance;
3. reconcile that derived state against later PO/delivery/invoice artifacts.

We have **not** established this combination is unserved; we failed to find it in a targeted scan. It must be presented as a differentiation hypothesis, never as a market gap.

## Evidence that would disprove

Hands-on testing showing Kinnow/TextMine/Riffit/Kendraa already implement the exact combination (D6); a plain LLM + document-comparison baseline matching our pipeline on a labelled set (D3); reconstruction collapse on realistic Hinglish/voice/missing-message packets (D5); or a 5 December brief/rubric that does not reward negotiation-lineage reconstruction (D2).

## Conclusion

No uniqueness or unserved-market claim is made. Competitive risk is real but secondary to evidentiary risk (no operator validation, no labelled evaluation, no measured SIE benefit, blocked local inference).
