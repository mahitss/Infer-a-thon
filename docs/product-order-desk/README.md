# B2B Order Desk â€” implementation package

This is the M002 vertical slice. It is additive: all M001 governance artifacts,
ADR-001, D-PO records, PREBUILD evidence and the SIE feasibility experiments are
preserved unchanged.

- [Product requirements](PRD.md)
- [Architecture](ARCHITECTURE.md)
- [ADR-002](ADR-002.md)
- [Security](SECURITY.md)
- [Evaluation](EVALUATION.md)
- [Setup and run](SETUP.md)

Everything runs off-line by default. Live SIE Guard is used only when
`SIE_LIVE_ENABLED=1` and `SIE_API_KEY` are set by the operator.
