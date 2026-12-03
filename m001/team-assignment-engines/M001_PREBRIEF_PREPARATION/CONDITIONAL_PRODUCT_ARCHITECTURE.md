# Conditional Product Architecture

**Mission:** M001 pre-brief preparation  
**Status:** conditional; stack not locked

## A. Useful regardless of the final brief

| Component | Purpose |
|---|---|
| Core domain model | Deal, DealTermVersion, NegotiationEvent, Assertion, EvidenceAsset/Fragment, EvidenceLink, Discrepancy, AuditEvent, HumanReview |
| Evidence ingestion boundary | Upload bounded packet, preserve originals, SHA-256, MIME/size validation, immutable storage key |
| Provenance controls | Source span on every claim, derivative hashes, append-only audit, no fabrication |
| Deterministic state engine | Versioned reducer; silence/generic ack never acceptance; contradictions preserved; rules independent of model |
| Human-review subsystem | Confirm/reject/correct with reason; model suggestion stored separately; approval before consequential action |
| Reconciliation subsystem | Accepted terms vs PO/delivery/invoice; MATCH/CONFLICT/MISSING/AMBIGUOUS; deterministic |
| Evaluation framework | Labelled synthetic packets; exact-match, false-acceptance, false-conflict; baseline comparison; SIE ablation |
| Security and provenance | No live integrations by default; synthetic/mock data; no paid services; consent/ToS review gate |

## B. Required only if the brief demands them

| Component | Trigger |
|---|---|
| Retrieval subsystem + reranking | Brief rewards retrieval or dataset is large enough to need selection |
| Agent orchestration boundary | Brief rewards agentic action; D-PO-16 resolved to include bounded loop |
| Document classification / extraction adapters | Brief names document/multilingual understanding; evidence types confirmed |
| SIE adapter (Encode/Score/Extract/Generate) | Track 2 selection, or Track 1 explicit requirement, plus authorized infrastructure |
| OCR / speech-to-text | Brief requires voice/image evidence and GPU/model resources are available |
| Multilingual Hindi/Hinglish support | Brief specifies languages and model support verified |

## C. Should not be implemented yet

- WhatsApp API, ERP write-back, autonomous sending, payment initiation, legal filing
- Blockchain, custom model training, paid API dependencies
- Full ERP or collections automation
- Any M002 implementation or field validation with real participants

## Boundaries

Evidence ingestion, deterministic state, provenance and human review are stable across briefs. Retrieval, agents and SIE are adapters around that core, so the engine can be re-pointed at a different December 5 problem without a rewrite. No technology stack is committed: Python/standard library and local files are the current safe baseline; Next.js/FastAPI/PostgreSQL/pgvector remain provisional proposals pending Product Owner decisions and the brief.
