# Setup and reproducible run

Requires Python 3.12+ (tested on 3.13.5). No third-party packages.

```
git checkout fix/order-desk-m0027.1-integrity-remediation
python -m unittest discover -s tests -v
python evaluation/run_evaluation.py
python evaluation/demo/run_demo.py
python evaluation/run_multimodal_evaluation.py
python evaluation/run_e2e_workflow.py           # isolated temp workspace by default
python -m apps.b2b_order_desk.server           # http://127.0.0.1:8765
```

All evaluation commands write outputs to temporary directories by default (pass `--output <file.json>` or set `ORDER_DESK_E2E_DIR` to store results elsewhere) so source checkouts remain clean.

### Environment Variables
- `ORDER_DESK_OPERATOR_TOKEN` (required for protected mutating routes, >= 32 chars, no built-in default)
- `ORDER_DESK_VIEWER_TOKEN` (optional read-only viewer token)
- `ORDER_DESK_ALLOWED_ORIGIN` (defaults to `http://<host>:<port>`)
- `ORDER_DESK_DB` / `ORDER_DESK_EVIDENCE` (default to `var/order_desk.sqlite3` and `var/evidence/`)
- `ORDER_DESK_E2E_DIR` (optional isolated directory for `run_e2e_workflow.py`)
- `ORDER_DESK_LOG` (`1` enables HTTP request stderr logging; off by default)
- `SIE_MODE` (`OFFLINE_TEST` default; `LIVE` requires `SIE_LIVE_ENABLED=1` and valid `SIE_API_KEY`)

The default is `SIE_MODE=OFFLINE_TEST`. Guard results are `TEST_ONLY_PASS`
with `authoritative: false`; messages are queued to a mock outbox and are
labelled `SIMULATED — NOT SENT TO CUSTOMER`. Nothing is sent externally and no
credits are used. Audio/transcript, image/OCR and PDF fixtures are simulated
unless explicitly marked live-verified.

Optional live Guard (requires an authorized key, never commit it):

```
set SIE_MODE=LIVE
set SIE_LIVE_ENABLED=1
set SIE_API_KEY=<private value>
python -m apps.b2b_order_desk.server
```

`SIE_MODE` is explicit. `LIVE` with a missing, empty or malformed key fails at startup; it never falls back to a stub. Default `SIE_MODE=OFFLINE_TEST` produces `TEST_ONLY_PASS` results that cannot authorize production sends. No credits are used unless live mode is explicitly enabled with a valid key.

Operator authentication (required before protected routes work):

```
Generate a token locally without committing it, for example:

```
python -c "import secrets; print(secrets.token_urlsafe(32))"
set ORDER_DESK_OPERATOR_TOKEN=<paste generated value>
set ORDER_DESK_ALLOWED_ORIGIN=http://127.0.0.1:8765
python -m apps.b2b_order_desk.server
```

There is no built-in default token. The server fails closed on protected
routes when the token is missing. `ORDER_DESK_DB` and `ORDER_DESK_EVIDENCE`
default to `var/` and are created automatically on first start; the catalogue
and ledger are built-in synthetic demo data, so no separate seeding step is
needed.

Sign in through the operator UI, or `POST /api/v1/auth/login` with
`{"token": "..."}` and send the returned session id as
`Authorization: Bearer <session-id>`. Tokens are never returned by the API.

Security regression tests:
```
python -m unittest tests.test_api_auth -v
python -m unittest tests.test_receipt_replay -v
python -m unittest tests.test_guard_security -v
python -m unittest tests.test_workflow -v
python evaluation/run_e2e_workflow.py
```

Troubleshooting:

- `401 AUTH_REQUIRED` — sign in first and send the returned session id as a bearer token.
- `429 LOGIN_RATE_LIMITED` — wait 60 seconds; five failed logins per client are allowed.
- `LIVE mode requires SIE_API_KEY` — live mode is opt-in; remove `SIE_LIVE_ENABLED` to use offline mode.
- Empty extraction / `CLARIFICATION_REQUIRED` — expected for ambiguous descriptions; provide a full SKU or manual rows.
- To reset all prototype state, delete `var/` and restart; evidence and orders are not preserved.

Data: `var/` is gitignored; delete it to reset the prototype state.
