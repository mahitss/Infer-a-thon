# M001 V2.4 — Independent Security and Governance Verification

**Mission:** M001-TEAM-014  
**Date:** 2026-11-29  
**Verdict:** CONDITIONAL PASS— TECHNICAL FIXES VERIFIED, HUMAN DECISIONS REMAIN

## Independence

Baselines were captured for twelve preserved workspaces and the repository before any test. V2.3 validator `07D6F4A3…D962D`; V2.4 validator `8D9B74D1…55C31BA`. CLI and real state are byte-identical to V2.3; schema and policy changed as documented. All prior workspaces and Git (HEAD `5e8c477…`, clean tree) remain unchanged. No commit or push was made. Local usernames and personal paths are redacted in all reports.

## Six-finding verification

All six canonical V2.4 reproductions behave as published: EVID-03 source-digest verification, EVID-06 chronology model, ID-02 normalization-collision detection, ID-07 explicit alias registry, D-04 Hangul filler exclusion and D-05 source-identity clone detection all block the published attacks and preserve legitimate content.

Auditor-authored probes (74 cases: 61 secure, 10 defect, 3 not-applicable) found six new residuals: **NEW-D05-01 MEDIUM** — identical source bytes under a new `source_id` evade clone detection and can be re-attributed to another candidate; plus five LOW defects (cyclic `derived_from`, combination-review alias inconsistency, surrogate handling, dangling `source_ref`, string-equality instant comparison). All inputs were immutable and all completed cases deterministic. The MEDIUM residual was independently reproduced here.

## Regression evidence

110/110 regression, 24/24 adversarial, 27/27 finding-specific, 50-case corpus 47 secure / 3 expectation artifacts, 14 refined cases inconclusive (not counted as passes), mutation 6 introduced / 6 detected / 0 survived, canary 7/7, CLI exits 1/0/1/2/2/2/2 with empty stderr, determinism PASS. 241 executed cases: 224 passed, 3 failed expectation artifacts, 14 inconclusive, 0 skipped.

## Decision boundary

N-10 (freshness windows), N-13 (confusable-character identity policy) and N-14 (revocation/history) are **UNDECIDED Product Owner decisions** with documented options and consequences; no policy was invented and no numeric window or revocation rule selected.

## Stage B reconciliation

The reported six-of-nine technical progress is substantiated as code changes with passing tests, not as governance closure. Nine register rows were individually reconciled; remaining blockers include the three UNDECIDED decisions plus topology approval, human appointments and operational safeguards. Stage B remains **NOT READY**.

## Current governance state

Research Owner `ACCEPTED_IN_CONVERSATION` and not formally appointed; five roles `UNASSIGNED`; topology `PROPOSED`; zero candidates, sources, aliases, evidence, appointments and approvals; M001 OPEN; M002 UNAUTHORIZED; recruitment UNAUTHORIZED; field validation NOT STARTED; both authorization flags NO. 20/20 auditor state checks pass; state hash unchanged.

## Final verdict

CONDITIONAL PASS— TECHNICAL FIXES VERIFIED, HUMAN DECISIONS REMAIN

Engineering readiness is not operational authorization. A PASS here would not complete Stage B, recruitment or field validation.
