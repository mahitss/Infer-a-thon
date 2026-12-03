# December 5 Brief-Intake Checklist

**Mission:** M001 pre-brief preparation  
**Execute:** immediately when official problem statements are released on 2026-12-05

## Extraction checklist

1. **Exact problem statement(s)** — quote verbatim for each track; record track names and identifiers.
2. **User and business context** — who the user is, what decision they make, what data they have, and what "done" means.
3. **Mandatory agent capabilities** — retrieval, reasoning, action, tool use, autonomy bounds, human approval; exact wording.
4. **Superlinked/SIE requirement** — required or optional; which capabilities; Track 1 vs Track 2; minimum use; allowed deployment mode.
5. **Available models and resources** — named models, datasets, APIs, credits, compute, documentation, SDK versions.
6. **Data requirements** — provided datasets, permitted synthetic data, live integrations, privacy constraints, language coverage.
7. **Security and privacy requirements** — PII, consent, storage, retention, access control, prohibited data uses.
8. **Restrictions and prohibited approaches** — paid services, pre-trained solutions, copied cookbook projects, external APIs, autonomous actions.
9. **Evaluation rubric** — scores, weights, rubric language, what "agentic" means to judges, originality criteria.
10. **Deliverable format** — code, demo, video, write-up, submission portal, file naming, page limits.
11. **Deadlines and submission rules** — build end, mentoring/evaluation, finalist announcement, final presentation, team lead and team-name rules.
12. **Subsequently published requirements** — FAQ updates, WhatsApp community announcements, cookbook changes after 5 Dec.

## Comparison and decision procedure

| Question | Continue existing concept | Adapt concept | Switch product direction | Select other track |
|---|---|---|---|---|
| Does the brief reward reconstructing negotiation state from mixed-channel evidence? | Yes, with explicit term-status and provenance language | Partially — same domain, different output | No — brief targets another business workflow | Track 2 brief matches our strengths better than Track 1 |
| Is agentic action mandatory and beyond our bounded loop? | Bounded loop accepted | Need more tool use but core valid | Need a different agentic product | — |
| Is SIE mandatory and feasible within ₹0/local constraints? | Yes and feasible, or optional | Mandatory but only partial capability feasible | Mandatory and infeasible for our concept | Track 2 requires SIE we can satisfy |
| Does rubric reward human-gated uncertainty over confident answers? | Strongly | Mixed | Not rewarded | — |
| Does data/language requirement exceed verified capability? | Within scope | Add adapter | Out of reach in 7 days | — |

## Decision rule

- **Continue** only if at least the core workflow, agentic framing and evaluation criteria align without rewrites.
- **Adapt** if domain aligns but output, language or SIE requirements differ; re-scope the MVP before coding.
- **Switch** if the brief targets another problem and our domain research has no transferable value.
- **Other track** only if the Track 2 brief is demonstrably a better fit than any Track 1 option — do not relabel the existing product.

Re-run `TRACK_1_ALIGNMENT_ASSESSMENT.md`, `COMPETITIVE_DIFFERENTIATION_REVIEW.md` and falsifiers D1–D10 with the official text. Record the decision, rationale and Product Owner approval before implementation. Do not treat this pre-brief preparation as authorization for M002.
