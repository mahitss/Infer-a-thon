# M001 V2.5 — Immutable Source Identity and Clone-Integrity Remediation

**Mission:** M001-TEAM-015  
**Date:** 2026-11-29  
**Verdict:** NEW-D05-01 REMEDIATED— READY FOR INDEPENDENT VERIFICATION

## Objective and scope

Remediate the single independently discovered defect NEW-D05-01: identical source bytes registered under a new `source_id` allowed cloned evidence to evade detection and be re-attributed to another candidate. No rewrite, no new policy permission, no governance-state change.

## Reproduction before patch

Against a disposable V2.4 copy, a second source id with identical bytes and matching digest plus relabelled evidence returned `stage_b_role_ready=true`, zero issues. Root cause: clone detection keyed on the mutable `source_id` rather than immutable content. See `M001_NEW_D05_01_ROOT_CAUSE.md`.

## Correction

1. Immutable content identity = internally recomputed SHA-256 of actual bytes; caller digests never trusted.
2. Duplicate-content detection across source ids: `E-SOURCE-CONTENT-DUPLICATE`; differing provenance additionally `E-SOURCE-REUSE-REQUIRES-REVIEW` (unresolved PO decision, not permission).
3. Source-attribution enforcement: one content digest bound to one candidate/role unless an explicit `derived_from` association exists; otherwise `E-SOURCE-ATTRIBUTION-MISMATCH`.
4. Derived lineage: unverified parents and cycles blocked; explicit derived associations still allowed.
5. Surrogate-containing source content now yields a structured `E-SOURCE-CONTENT` issue rather than an exception.

## Verification

24/24 adversarial, 129/129 regression (110 V2.4 + 19 new), 50-case corpus 47 secure / 3 unchanged expectation artifacts, 14 refined cases still inconclusive, canary 4/4, mutations 2 introduced / 2 detected / 0 survived, CLI exits 1/0/1/2/2/2/2 with empty stderr, determinism PASS, manifest 0 problems, all preserved workspaces and Git unchanged.

## Residuals

All unrelated findings retain original IDs and severities: five LOW residuals, N-10/N-13/N-14 UNDECIDED, three corpus artifacts and 14 inconclusive refined cases. No severity downgraded or unrelated finding closed.

## Final verdict

NEW-D05-01 REMEDIATED— READY FOR INDEPENDENT VERIFICATION
