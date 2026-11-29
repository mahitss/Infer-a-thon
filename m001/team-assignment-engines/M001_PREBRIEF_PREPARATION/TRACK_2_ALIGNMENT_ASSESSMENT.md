# Track 2 — Agentic Engineering: Alignment Assessment

**Mission:** M001 pre-brief preparation  
**Status:** [EARLY PREVIEW] mapping

## Official preview (source S-02)

"Build agents that do real engineering work, including coding, testing, SRE, migrations, and other software engineering workflows. Combine frontier LLMs for planning and reasoning with Superlinked's SIE for supporting capabilities such as retrieval, reranking, classification, information extraction, and guardrails."

## Honest fit assessment

- Our concept is a **business-workflow** product operating on negotiation evidence. There is no truthful mapping from "reconstruct deal terms" to coding, testing, SRE or migrations.
- Writing Python, rules and a state machine to build our agent is **not** Track 2 fit — the track concerns agents *performing* software engineering work, not engineering techniques used to build an agent.
- Cookbook recipes such as `sre/match_alerts_to_runbooks`, `sre/route_alerts_to_owners`, `sre/draft_postmortem_from_incident_data` and `agentic/route_coding_tasks_to_open_models_first` are different projects, not adjacent variants of ours.
- The Track 2 SIE minimum ("at least one supporting capability", not a single embeddings call) is technically satisfiable by our planned SIE use, so SIE is not the blocker — **domain mismatch is**.

## Verdict

**LOW fit. Do not force the project into Track 2.** Re-skinning the B2B negotiation concept as "engineering" would be dishonest and would discard the domain research. If the team wants Track 2, it must be a separate deliberately chosen project, not a relabel of this one. Track selection remains D-PO-17, to be revisited on 5 December when the official brief arrives.
