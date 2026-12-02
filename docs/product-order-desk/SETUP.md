# Setup and reproducible run

Requires Python 3.12+ (tested on 3.13). No third-party packages.

```
git checkout feat/agentic-b2b-order-desk
python -m unittest discover -s tests -v
python evaluation/run_evaluation.py
python evaluation/demo/run_demo.py
python -m apps.b2b_order_desk.server           # http://127.0.0.1:8765
```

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
set ORDER_DESK_OPERATOR_TOKEN=<at least 32 random characters>
set ORDER_DESK_ALLOWED_ORIGIN=http://127.0.0.1:8765
python -m apps.b2b_order_desk.server
```

Sign in through the operator UI, or `POST /api/v1/auth/login` with
`{"token": "..."}` and send the returned session id as
`Authorization: Bearer <session-id>`. Tokens are never returned by the API.

Security regression tests:
```
python -m unittest tests.test_api_auth -v
python -m unittest tests.test_receipt_replay -v
python -m unittest tests.test_guard_security -v
```

Data: `var/` is gitignored; delete it to reset the prototype state.
