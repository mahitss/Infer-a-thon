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
set SIE_LIVE_ENABLED=1
set SIE_API_KEY=<private value>
python -m apps.b2b_order_desk.server
```

If the key is absent or the flag is unset, the app remains in `OFFLINE_STUB`
mode and labels every Guard result accordingly. No credits are used by default.

Data: `var/` is gitignored; delete it to reset the prototype state.
