# Competitive Landscape & Track Fit — Independent Pre-Brief Research

**Access date for every URL below: 2026-11-29.**
**Role:** independent strategy subagent (M001 pre-brief preparation). Read-only web research; no repository modifications, no installs, no paid services, no product testing.
**Output boundary:** this file is the only declared output.

## Confidence labels used throughout

| Label | Meaning |
|---|---|
| **[OFFICIALLY CONFIRMED]** | Stated on the official Geek Room event page, the official Luma event page, or official Superlinked docs/cookbook, fetched 2026-11-29. Not necessarily binding — see preview label. |
| **[EARLY PREVIEW]** | Stated on an official page but explicitly marked provisional ("early track previews, not the final problem statements"). Subject to change on 2026-12-05. |
| **[UNCONFIRMED]** | A vendor marketing claim from a targeted public-web scan, a repository research hypothesis, or an absence in reviewed sources. Not independently tested, not proof of a gap, and not proof of uniqueness. |

**Standing caveat:** No uniqueness claim is made anywhere in this document. Public product-page descriptions are claims, not verified functionality. A targeted scan cannot establish that a workflow is globally unserved.

---

## 1. Evidence base (all fetched 2026-11-29)

| # | Source | What it supports | Confidence |
|---|---|---|---|
| S1 | Geek Room official event page — https://www.geekroom.co.in/event/infer-a-thon | Event identity, format, timeline, track names, SIE framing | [OFFICIALLY CONFIRMED] |
| S2 | Luma official event page — https://luma.com/f7ef30j2 | Full track preview text, participation rules, SIE guidance, cookbook guidance, explicit preview disclaimer | [OFFICIALLY CONFIRMED] (content is [EARLY PREVIEW] where marked) |
| S3 | Superlinked docs — https://superlinked.com/docs | SIE definition and four primitives: Encode, Score, Extract, Generate; 150+ models; self-hostable | [OFFICIALLY CONFIRMED] |
| S4 | Superlinked cookbook — https://github.com/superlinked/cookbook | Recipe catalogue, workflow-vs-agent guidance, agent examples and their dependencies | [OFFICIALLY CONFIRMED] |
| S5 | Kinnow Contract Intelligence — https://kinnow.ai/agents/contract-intelligence.html | Closest adjacency; also related pages referenced there: Commitment Tracker, 3-way match | [UNCONFIRMED] vendor claim (page fetched this session; not tested) |
| S6 | TextMine invoice dispute evidence packs — https://textmine.com/learn/how-to-build-invoice-dispute-evidence-packs | Evidence-pack assembly, issue classification, routing, source-aware outputs, review state | [UNCONFIRMED] vendor claim (page fetched this session; not tested) |
| S7 | Kendraa WhatsApp investigations — https://kendraa.co.in/whatsapp-investigations/ | WhatsApp conversation reconstruction, OCR'd media, voice notes, provenance/integrity states | [UNCONFIRMED] vendor claim (page fetched this session; not tested) |
| S8 | Riffit — https://riffit.in/ (and https://www.riffit.in/) | WhatsApp-native quote → contract → invoice lineage, revisions, acceptance links, Hinglish/voice AI, status tracking | [UNCONFIRMED] vendor claim (page fetched this session; not tested) |
| S9 | Repo docs (read only): `docs/competitive-landscape.md`, `docs/research-sources.md`, `docs/PRD.md`, `docs/m001-product-owner-review.md`, `docs/m001-sie-feasibility.md` | Prior scan, concept definition, validation gates, feasibility blockers | [UNCONFIRMED] internal research, not validated |

Note on Redrawn (https://redrawn.ai/solutions/procurement): the page shell was fetched this session but its procurement detail did not render in the fetch. Its capability description is retained from S9 and remains **[UNCONFIRMED] this session**. The same applies to products listed only in the repo scan (Uttos, Munshi, Tagaada, Marker Invoice, BinaxPay, BrokWin ERP, UdyamNX, the two name-collision sites).

---

## 2. What existing products already solve

### 2.1 Capability clusters covered by public products

| Capability cluster | Products that publicly describe it | Confidence | Implication for us |
|---|---|---|---|
| WhatsApp-first quote/invoice workflows, revision lineage, acceptance links, payment chasing | **Riffit**: quote → accepted link → contract → invoice, "revise and send v2 under the same quote number", statuses sent/viewed/accepted/paid/overdue, Hinglish and voice-note AI on Pro, UPI links, reminder schedules, §65B/§63 audit-trail certificate (S8) | [UNCONFIRMED] vendor claim | Basic WhatsApp quote-to-invoice and *explicit* acceptance lineage is not our differentiator. |
| Quote comparison, counteroffer drafting, voice/photo indents, payment/freight/lead-time extraction | **Redrawn Procurement** (S9) | [UNCONFIRMED] vendor claim, not re-verified this session | Do not differentiate on quote comparison or voice-to-indent. |
| Contract promises vs. actual PO/goods-receipt performance, "who promised what by when", 3-way match | **Kinnow** Contract Intelligence / Commitment Tracker / 3-way match (S5) | [UNCONFIRMED] vendor claim | Strongest adjacency. Kinnow also explicitly claims *uncertainty handling* ("shows its reasons and how sure it is on every draft; when it is not sure, it only brings the item to your attention") and *human approval* ("Nothing is filed, paid or posted until a person approves it") and *recorded approvals/corrections*. |
| Evidence packs from invoices, POs, contracts, delivery proof, approvals, correspondence; issue classification; routing; recovery records | **TextMine** (S6) | [UNCONFIRMED] vendor claim | Generic dispute/evidence dossier assembly and provenance are not unique. TextMine explicitly describes "source-aware outputs" and "keep every answer tied to source evidence and review state". |
| WhatsApp/chat forensic reconstruction with provenance, media OCR, voice notes, deleted-message states, integrity hash, reproducibility | **Kendraa** (S7) | [UNCONFIRMED] vendor claim | Generic mixed-channel conversation reconstruction with provenance is not unique. Note its "every state travels with the message" — explicit state labelling over chat evidence. |
| All-in-one Hindi/English business assistant (billing, GST, stock, purchases, payments, customer records) | **Uttos**, **Munshi** (S9) | [UNCONFIRMED] repo-scan claim | Do not compete on general business assistance or Hindi/English back-office automation. |
| B2B receivables follow-up / collections; voice billing | **Tagaada**, **Marker Invoice** (S9) | [UNCONFIRMED] repo-scan claim | Payment chasing and voice-to-bill are occupied. |
| Trade dispute/claim evidence and resolution workflows; commodity sauda/party-ledger/outstanding ERP | **BinaxPay**, **BrokWin ERP (SoftTrade)**, **UdyamNX** (S9) | [UNCONFIRMED] repo-scan claim | Avoid generic trade-dispute case management and commodity brokerage recordkeeping. |
| Agreement/action-item detection in multiparty dialogue; one-to-many negotiation and agreement extraction | IJCAI 2025 survey, Germesin & Wilson 2009, Purver et al. 2007 (S9) | [UNCONFIRMED] citation-level; full text of one PDF was HTTP 403 in prior scan | "Detect agreement in conversation" is established research, not novel. |

### 2.2 What the Superlinked cookbook already supplies as reference implementations

[OFFICIALLY CONFIRMED] (S4, S3): the cookbook contains ready-made patterns that overlap with our planned components:

- `manufacturing/check_delivery_against_po` — checking a delivery against its PO and certificates (OCR + extraction).
- `legal/review_contract_against_playbook` — contract playbook questions mid-negotiation, with an `agent.py`.
- `insurance/check_invoice_against_claim`, `insurance/match_claimed_items_to_receipts` — invoice/receipt evidence matching.
- `personal/turn_messages_into_actions` — messages → calendar holds, payments, replies, to-dos (speech-to-text + OCR + classification).
- `personal/keep_facts_current_from_notes` — notes, voice memos and scans into a maintained fact sheet.
- "Source for every line" patterns in `legal/check_citations_against_sources`, `finance/summarize_case_with_sources`, `sre/draft_postmortem_from_incident_data`.
- SIE primitives Encode / Score / Extract / Generate; OCR and speech-to-text are model task families, not extra primitives.

Implication: these are *enabling reference architectures*, but S2 explicitly warns "don't simply reproduce an existing project" and S4 warns that most recipes are workflows, not agents. Judges are likely to recognise these patterns; our originality must be in the combination and the state logic, not in OCR/extraction/reranking alone.

---

## 3. Overlapping capabilities vs. genuinely differentiated workflow hypotheses

Assessment of the six proposed differentiators from `docs/PRD.md` and `docs/m001-product-owner-review.md`:

| Proposed differentiator | Overlap evidence | Verdict | Confidence |
|---|---|---|---|
| 1. Negotiation event ledger (proposal / counteroffer / acceptance / rejection / revision as separate events) | Riffit publicly describes quote v2 revisions under one quote number and link-based acceptance; Kendraa reconstructs ordered conversations with per-message states; academic prior art covers negotiation event modelling | **Partially overlapping.** The *artifact-level* version chain exists; a generic *event ledger derived from external mixed-channel conversation* is not evidenced in the reviewed pages — but absence of description is weak evidence. | [UNCONFIRMED] |
| 2. Evidence-first state reducer; silence/generic ack ≠ acceptance | No reviewed vendor page explicitly describes a rule that silence or "okay/seen/noted" must never become acceptance. Riffit's acceptance is explicit link-based, so its model is compatible with our rule rather than a substitute for it. | **Plausibly differentiated, unvalidated.** This is the sharpest remaining hypothesis. | [UNCONFIRMED] |
| 3. Cross-artifact reconciliation of reconstructed history against PO/delivery/invoice | Kinnow compares contract promises with PO/goods-receipt performance; TextMine assembles PO/invoice/delivery/correspondence evidence; cookbook `check_delivery_against_po` implements the technical pattern | **Overlapping.** Reconciliation itself is not a differentiator; only reconciliation against a *reconstructed negotiation timeline* is candidate-new. | [UNCONFIRMED] |
| 4. Field-level provenance (message/page/cell/audio time) | Kendraa: provenance travels with every message, hash at ingestion, reproducibility; TextMine: every answer tied to source evidence and review state; cookbook: "source for every line" recipes | **Overlapping.** Useful as judge-visible craft, not as a uniqueness claim. | [UNCONFIRMED] |
| 5. Uncertainty as an explicit state; targeted clarification instead of forced answer | Kinnow: "shows its reasons and how sure it is on every draft. When it is not sure, it only brings the item to your attention"; Kendraa: certified/claimed/absent message states; our PRD: `AMBIGUOUS` / `NEEDS_REVIEW` | **Overlapping.** This differentiator is materially weakened by S5 and S7. | [UNCONFIRMED] |
| 6. Bounded read-only agent; human approval for any external action | Kinnow: "Nothing is filed, paid or posted until a person approves it", approvals/corrections recorded, "it reports; it does not act"; cookbook's guarded-agent pattern | **Overlapping.** Human-in-the-loop read-only behaviour is already publicly claimed. | [UNCONFIRMED] |

**Net finding:** four of the six stated differentiators (3, 4, 5, 6) are substantially described by at least one reviewed public product page. The only comparatively open hypothesis is the combination of **(a) reconstructing the temporal negotiation-event sequence from original mixed-channel evidence**, with **(b) a deterministic rule that silence/generic acknowledgement never becomes acceptance**, then **(c) reconciling that derived state against later artifacts**. We have *not* established that this combination is unserved; we have only failed to find it in a targeted scan. Any submission must phrase it as a differentiation hypothesis, not a gap or uniqueness claim (consistent with S9).

---

## 4. Unvalidated assumptions in the product concept

Each item is an assumption, not a finding. Source of the "open" status is S9 unless noted.

| ID | Assumption | Why unvalidated | Confidence |
|---|---|---|---|
| A1 | Operators really reconstruct deal status manually and would use a tool for it | No customer interviews conducted; planned 5–8 interviews explicitly "not market validation, demand evidence or statistically generalisable"; no access to operators claimed | [UNCONFIRMED] |
| A2 | Needed evidence (WhatsApp exports, voice notes, PDFs, emails) is available and legally usable | Consent, privacy, platform ToS and retention not cleared; PRD MVP uses synthetic/public data only | [UNCONFIRMED] |
| A3 | Mixed-channel evidence contains enough signal to reconstruct event sequence reliably | Code-switching, missing context, deleted/edited messages, image-only quotes and voice quality are untested; 24-record synthetic corpus has no hard negatives or conflicting-evidence examples | [UNCONFIRMED] |
| A4 | Deterministic state reducer beats a basic LLM extraction + document-comparison baseline | No benchmark executed; repo lists this as an explicit validation gate | [UNCONFIRMED] |
| A5 | SIE materially improves extraction/retrieval/reranking here | Local SIE path is [UNCONFIRMED] and **BLOCKED** (Docker Linux engine unavailable; ~2.23–2.83 GB available RAM vs internal 8 GB safety policy; no inference run). Cookbook's own `why_sie` recipes document cases "where SIE doesn't win" | [UNCONFIRMED] |
| A6 | False-acceptance and false-conflict rates are acceptably low | No labelled corpus, no thresholds, no measured rates | [UNCONFIRMED] |
| A7 | A human-approval-gated, read-only tool will read as "agentic" to judges | S2 says agents should "make useful decisions, and help get things done"; S9 §4A explicitly flags an unresolved tension between deterministic core and deferred agent loop | [UNCONFIRMED] |
| A8 | Multilingual (Hindi/Hinglish/English) and voice/OCR capability is achievable within the sprint | Required languages unknown until brief; transcription/OCR untested; CPU-only hardware, no NVIDIA GPU; `bge-m3` (~2.27 GB) vs available RAM; dedicated OCR VLMs and SIE Generate are documented on GPU bundles only | [UNCONFIRMED] |
| A9 | The 2026-12-05 brief will reward this workflow | S2 explicitly says track text is a preview, not the final problem statements; rubric and "detailed technical expectations" are deferred to 2026-12-05 | [EARLY PREVIEW] |
| A10 | SIE use is optional for Track 1 | S2's mandatory line is explicitly scoped to Track 2; S1 frames the whole event around SIE. Track 1's exact requirement is unstated in the preview | [UNCONFIRMED] |
| A11 | The working name is usable | Repo found collisions: `saudasetu.com` (group buying) and a TechIndium "Sauda Setu" commodity brokerage product | [UNCONFIRMED] |
| A12 | The system stays at ₹0 for the full workflow | Self-hosted SIE engine is Apache-2.0 per official `/about` (S9-verified 2026-11-21); serverless is usage-priced after one-time eligibility-dependent credits; cookbook agents require `ANTHROPIC_API_KEY` (S4). No paid service authorized | [UNCONFIRMED] |

Additional concept-level tension [UNCONFIRMED]: S4's cookbook guidance says "If you can write the steps down and the job repeats, build a workflow", while S2 says "Focus on the agent" and "Build beyond basic LLM wrappers". Our deterministic state machine is workflow-shaped; the agentic layer must be justified by the "steps unknown, result checked" shape (S4), not by naming the product "Agent".

---

## 5. What evidence would DISPROVE the proposed product concept

Falsifiers are stated so they can be checked before or during the event:

| ID | Disconfirming evidence | What it would overturn |
|---|---|---|
| D1 | 5–8 task-based operator interviews show reconciliation is done from ERP/Tally records rather than chat/voice reconstruction, or that term mismatch is not a recurring pain | A1, the core problem premise |
| D2 | The 2026-12-05 Track 1 brief defines problems narrowly (e.g. WhatsApp follow-ups/collection only) or its rubric does not reward negotiation-lineage reconstruction | A9, track fit; would require reframing or a different concept |
| D3 | On a labelled corpus, a plain LLM extraction + generic document-comparison baseline matches or beats the evidence-state pipeline on field exact-match, false-acceptance and false-conflict rates | A4 and the value of the deterministic core |
| D4 | Measured SIE contribution to extraction/retrieval/rerank quality or cost is null or negative versus simpler alternatives | A5 and the "use SIE meaningfully" story |
| D5 | Reconstruction quality collapses on realistic mixed-channel packets (Hinglish, voice notes, missing messages, image-only quotes) below any usable threshold | A3 and A8; would force a text-first, English-only, rule-based fallback |
| D6 | Hands-on testing of Kinnow, TextMine, Riffit or Kendraa demonstrates the exact event-ledger + silence-is-not-acceptance + cross-artifact workflow | The remaining differentiation hypothesis in §3 |
| D7 | Consent/ToS review shows exported WhatsApp evidence cannot lawfully be processed for this purpose | A2; concept infeasible regardless of technical merit |
| D8 | Mentor/judge feedback on 2026-12-12 treats human-gated, read-only output as "not agentic" with no acceptable path to bounded autonomy | A7 and competition positioning |
| D9 | Multiple finalist demos derive the same workflow from a modified cookbook recipe | The originality requirement in S2 |
| D10 | Delayed-payment statistics (₹55,244.31 crore across 2,56,892 Samadhaan applications as at 2025-12-31; ~₹8.1 lakh crore estimated locked — S9, cited-by-document) are shown not to translate into deal-stage reconciliation demand | Any claim of practical value; these figures only establish scale of a problem, not demand or causation |

D3, D4, D5 and D6 are the most decision-relevant: none has been run, so the concept remains a hypothesis.

---

## 6. Track 1 — Agentic Businesses in India: fit assessment

**Official preview text** [EARLY PREVIEW, from S2]: "Build AI agents that solve real business workflows in the Indian context. Think beyond generic business automation. Explore challenges around relationship-driven deals, credit terms, WhatsApp and phone-based follow-ups, multilingual documents, and workflows that are often handled manually. The goal is to build agents that understand these business realities, make useful decisions, and help get things done." (Track names and dates are [OFFICIALLY CONFIRMED] from S1/S2.)

| Preview phrase | Our concept's mapping | Fit | Confidence |
|---|---|---|---|
| Relationship-driven deals | Negotiation event lineage (proposal/counteroffer/acceptance/revision) is precisely the history of a relationship-driven deal | **Strong** | [EARLY PREVIEW] mapping; [UNCONFIRMED] product value |
| Credit terms | PRD extracts payment terms/due date and reconciles them against invoice/PO | **Medium** — Redrawn/Kinnow already describe payment-term and commitment tracking | [EARLY PREVIEW] |
| WhatsApp and phone-based follow-ups | WhatsApp text export ingestion + clarification drafting; voice notes are deferred in the recommended MVP | **Medium-strong**, but Riffit/Kendraa cover adjacent ground and our voice path is untested | [EARLY PREVIEW] |
| Multilingual documents | Hindi/Hinglish/English extraction is proposed but explicitly deferred until language needs and model support are verified | **Medium-on-theme / low-on-readiness** | [EARLY PREVIEW]; readiness [UNCONFIRMED] |
| Workflows often handled manually | Manual reconstruction of "what was actually agreed" from scattered artifacts is the stated user job | **Strong if D1 passes; unproven if not** | [UNCONFIRMED] |
| "make useful decisions, and help get things done" | Our agent classifies state, targets clarification and drafts a report; it does not send, file or pay | **Tension** — see A7/D8 | [EARLY PREVIEW] |
| "This is an AI hackathon, not an integration sprint" | PRD MVP already uses file upload, not live WhatsApp integration; mock APIs and sample datasets are explicitly allowed by S2 | **Strong enabler** | [OFFICIALLY CONFIRMED] |

**Practical value:** [UNCONFIRMED] The macro payment-stress figures in S9 establish scale but not that negotiation mismatch is the cause or that operators want this tool. A credible demo can still show practical value using synthetic evidence packets and a field-level discrepancy report, which S2 permits.

**Agentic need:** [EARLY PREVIEW] The event rewards agents that retrieve, reason and act. Our defensible agentic shape, per S4, is "steps unknown, result checked": a bounded loop over allowlisted read-only tools with a deterministic verifier and human confirmation. S9 §4A correctly flags that the currently recommended text-first MVP defers this loop; that is the single largest track-fit risk.

**Feasibility:** [UNCONFIRMED] SIE local is blocked on this machine; dedicated OCR VLMs and SIE Generate require GPU bundles; cookbook agent recipes need `ANTHROPIC_API_KEY` (not authorized). A text-first, rule-based, synthetic-data demo is the only currently defensible ₹0 path, and it must be labelled as such rather than presented as model inference.

**Verdict:** **Track 1 is the correct primary track.** Thematic fit is high; differentiation is narrow and partially eroded; agentic framing and technical readiness are medium-to-low until the brief and feasibility gates resolve. Do not claim we are solving "all B2B deal workflows" — claim one bounded reconstruction workflow.

---

## 7. Track 2 — Agentic Engineering: honest fit assessment

**Official preview text** [EARLY PREVIEW, S2]: "Build agents that do real engineering work, including coding, testing, SRE, migrations, and other software engineering workflows. Combine frontier LLMs for planning and reasoning with Superlinked's SIE for supporting capabilities such as retrieval, reranking, classification, information extraction, and guardrails." S1 paraphrases it as coding, testing, SRE and migrations.

- Our concept is a **business-workflow** product operating on negotiation evidence. There is no truthful mapping from "reconstruct deal terms" to "coding, testing, SRE, migrations". **[EARLY PREVIEW] + [UNCONFIRMED]**
- The fact that we would write Python, rules and a state machine is **not** Track 2 fit: the track concerns agents *performing* software engineering work, not engineering techniques used to build the agent. **[EARLY PREVIEW]**
- The cookbook does contain Track-2-adjacent recipes (S4): `sre/match_alerts_to_runbooks`, `sre/route_alerts_to_owners`, `sre/draft_postmortem_from_incident_data`, `agentic/route_coding_tasks_to_open_models_first`. These are different projects, not adjacent variants of ours. **[OFFICIALLY CONFIRMED]**
- The Track 2 SIE requirement (§9) is satisfiable by our planned SIE use, so SIE is **not** the blocker — domain mismatch is. **[OFFICIALLY CONFIRMED]**

**Verdict: LOW fit. Do not force the project into Track 2.** Re-skinning the concept as "engineering" would be dishonest and would discard the domain research. If the team wants Track 2, it should be a separate project chosen deliberately, not a relabel of this one. Track selection itself remains a decision deferred to the 2026-12-05 brief (S9, D-PO-17).

---

## 8. Official requirements vs. preview-only statements

| Item | Status | Source / label |
|---|---|---|
| Event exists; global, online, 7-day build; two named tracks; ₹1.5 lakh+ prize; one winner per track; teams 1–4; individual Luma registration | Binding event facts | S1/S2 — [OFFICIALLY CONFIRMED] |
| Registration closes 2026-12-05; statements released 2026-12-05; build 12-05→12-11; mentoring/evaluation 12-12; finalists (top 5/track) 12-14→12-15; finals/winners 12-20 | Published schedule | S1/S2 — [OFFICIALLY CONFIRMED] |
| "This is an AI hackathon, not an integration sprint"; mock APIs and sample datasets allowed; no live integration required | General guidance | S2 — [OFFICIALLY CONFIRMED] |
| "Focus on the agent", "Build beyond basic LLM wrappers", "Originality matters", "Build something functional" | General guidance | S2 — [OFFICIALLY CONFIRMED] |
| Cookbook recommended as a starting point; "don't simply reproduce an existing project" | General guidance | S2 — [OFFICIALLY CONFIRMED] |
| Specific Track 1 / Track 2 topic descriptions | **Explicitly provisional** — "early track previews, not the final problem statements" | S2 — [EARLY PREVIEW] |
| Complete problem briefs, expected agent capabilities, detailed requirements, available resources, evaluation criteria; "detailed technical expectations" | To be released 2026-12-05 | S2 — [EARLY PREVIEW] (release date itself [OFFICIALLY CONFIRMED]) |
| Track 1 SIE requirement; exact scoring weights; required deliverables; language requirements; whether HITL counts as agentic | Not stated in preview | [UNCONFIRMED] |
| Track 2 SIE minimum (one supporting capability, not a single embeddings call) | Stated, and explicitly scoped to Track 2 | S2 — [OFFICIALLY CONFIRMED] as preview text; [EARLY PREVIEW] as final requirement |

**Practical rule:** treat only schedule, eligibility, general guidance and track *names* as settled. Everything about the actual problem statement and judging is TBD until 2026-12-05, at which point S9's D-PO-14/D-PO-17 re-evaluation must trigger. Keep the design modular so the evidence engine can be re-pointed at a different problem without a rewrite.

---

## 9. SIE expectations from Luma

**Exact text** [OFFICIALLY CONFIRMED as published preview text, S2]:

> "**Use SIE meaningfully.** For the Agentic Engineering track, every project should use SIE for at least one supporting capability, rather than relying only on a single embeddings call."

Related general bullets [OFFICIALLY CONFIRMED, S2]:

> "**Build beyond basic LLM wrappers.** Think about how retrieval, reranking, classification, extraction, and other capabilities can improve your application."

> "**Focus on the agent.** The quality of your agent, its capabilities, reasoning, and ability to solve the given problem will matter."

Interpretation, with confidence labels:

1. The **explicit mandatory-use sentence is scoped to Track 2**. Track 1 is not explicitly required to use SIE in the preview. [OFFICIALLY CONFIRMED] (the scoping is in the sentence itself)
2. However, S1 frames the *whole hackathon* as "built around agents that can retrieve, reason and take action, using small open models and Superlinked's Inference Engine (SIE)". Treat SIE as central to event identity, and expect Track 1 to reward it even if not yet mandatory. [OFFICIALLY CONFIRMED] framing; Track 1 requirement [UNCONFIRMED]
3. S3 confirms the four primitives — Encode, Score, Extract, Generate — with OCR and speech-to-text as model task families rather than extra primitives. [OFFICIALLY CONFIRMED]
4. S4 shows SIE used as model calls within recipes plus rules in Python/YAML, and that the cookbook measures where SIE does *not* win. [OFFICIALLY CONFIRMED]
5. Implication: Track 1 submissions should plan at least one non-trivial SIE supporting capability (e.g. Extract for term entities from noisy chat text, Score for ordering supporting vs. conflicting evidence, OCR for born-digital document text, speech-to-text for voice notes) and should be ready to show a measured benefit. Do not rely on "we made one embeddings call". But do not claim a Track 1 *requirement* that has not been published. [UNCONFIRMED]
6. Cost/feasibility constraint: self-hosted engine is open source, serverless is usage-priced after one-time eligibility-dependent credits, and cookbook agent recipes need an Anthropic API key. No paid service is authorized; therefore the SIE story must be designed against the local/₹0 path or deferred until feasibility is unblocked. [UNCONFIRMED] operational status; license facts [OFFICIALLY CONFIRMED] per S9's 2026-11-21 verification of https://superlinked.com/about.

---

## 10. Bottom line

1. **Track 1 is the honest primary choice**; Track 2 is a low-fit mismatch and should not be forced. [EARLY PREVIEW] mapping
2. **The concept is not unique as currently framed.** Four of six differentiators are publicly described by competitors; only the negotiation-lineage + silence-is-not-acceptance + cross-artifact combination remains comparatively open, and that is an unvalidated hypothesis. [UNCONFIRMED]
3. **The biggest risks are not competitive but evidentiary**: no operator validation, no labelled evaluation set, no measured SIE benefit, and a blocked local inference path. [UNCONFIRMED]
4. **Do not treat the preview as the brief.** Re-run track fit, differentiator assessment and the falsifiers in §5 on 2026-12-05 when the official problem statements and rubric are released. [OFFICIALLY CONFIRMED] schedule; [EARLY PREVIEW] content

No claim of global uniqueness, market demand, product testing, legal clearance or trademark clearance is made in this document.
