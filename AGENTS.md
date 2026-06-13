# HIL Trading Partner Agent Notes

This repository is a local, read-only human-in-the-loop trading analysis cockpit.

Non-negotiables for future agents:

- Do not implement live trade execution in v1.
- Do not connect to unofficial/private Robinhood endpoints.
- Do not use browser automation for brokerage login or authenticated scraping.
- Do not store credentials, API keys, account numbers, `.env`, or personal financial data.
- Keep deterministic calculations in Python. LLMs may summarize only already-calculated data.
- Every generated idea must remain a review ticket requiring human approval.
- If data is missing or stale, say so plainly. Do not infer prices, positions, or risk.
- Default mode is `READ_ONLY`; any future execution module must be stubbed and disabled by default.

