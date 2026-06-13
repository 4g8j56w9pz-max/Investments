# HIL Trading Partner

HIL Trading Partner is a local, read-only human-in-the-loop trading analysis cockpit.
It imports holdings and market prices, calculates portfolio value and risk, generates
review tickets, and publishes a mobile-friendly dashboard plus simple API endpoints for
iOS Shortcuts.

## What This Is

- A deterministic local analyzer for holdings, prices, risk rules, watchlists, reports,
  and review tickets.
- A FastAPI dashboard designed for home LAN use on a Windows AtomMan desktop.
- A paper-only decision journal. Human approval can be recorded, but no trade is placed.

## What This Is Not

- Not an autonomous trading bot.
- Not financial advice.
- Not a live brokerage execution system.
- Not a Robinhood scraper or unofficial Robinhood client.
- Not an options, margin, leverage, shorting, futures, or derivatives system.

## Safety Constraints

- Default mode is `READ_ONLY`.
- No live trade execution exists in v1.
- Review tickets are labeled as human approval required.
- Missing or stale data is reported plainly.
- Python owns all financial math and risk checks.
- LLM integrations are stubbed only and cannot decide trades.
- Credentials, account numbers, API keys, `.env` files, and personal financial data should
  never be committed.

## Quickstart On Windows AtomMan

From this directory:

```powershell
cd C:\Users\skeet\OneDrive\Investments\hil-trading-partner
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m hil_trading_partner init
python -m hil_trading_partner load-sample
python -m hil_trading_partner analyze
$env:APP_AUTH_TOKEN="use-a-long-random-local-token"
python -m hil_trading_partner serve
```

If `py` is unavailable, install Python 3.12+ from python.org and use `python` instead.

## Opening The Dashboard

Set a LAN token before serving:

```powershell
$env:APP_AUTH_TOKEN="use-a-long-random-local-token"
python -m hil_trading_partner serve
```

Open the dashboard on the AtomMan desktop:

```text
http://127.0.0.1:8787
```

For LAN browser access, visit:

```text
http://<ATOMMAN_LOCAL_IP>:8787
```

Use the login form with your `APP_AUTH_TOKEN`. Do not use the example token for LAN access.

Do not expose this app to the public internet. Use local Wi-Fi only, or use Tailscale,
a VPN, or another private network if remote access is needed.

## How To Open From iPhone On Home Wi-Fi

1. On the AtomMan desktop, find the local IP:

   ```powershell
   ipconfig
   ```

2. Start the server on all local interfaces:

   ```powershell
   $env:APP_AUTH_TOKEN="use-a-long-random-local-token"
   python -m hil_trading_partner serve
   ```

3. On the iPhone, while connected to the same Wi-Fi, open:

   ```text
   http://<ip>:8787
   ```

4. Log in with your local auth token. Do not port-forward this app publicly.

## File Import Format

Holdings CSV columns:

```text
symbol,asset_name,asset_class,quantity,cost_basis_total,source,as_of
```

Market prices CSV columns:

```text
symbol,price,currency,provider,as_of
```

Symbols are normalized to uppercase. Money and quantities are parsed as `Decimal`.
Invalid rows are rejected with explicit row-level errors and are logged in the audit log.

## Configuring Watchlist

Copy `config/watchlist.example.json` to `config/watchlist.json` and edit thresholds:

```json
{
  "items": [
    {
      "symbol": "ADA",
      "asset_class": "crypto",
      "target_review_below": "0.50",
      "target_review_above": "1.20",
      "max_allocation_pct": 35,
      "notes": "Review only. No automatic trade."
    }
  ]
}
```

## Configuring Risk Rules

Copy `config/risk_rules.example.json` to `config/risk_rules.json` and edit limits.
Execution must remain disabled in v1:

```json
{
  "allow_execution": false,
  "require_human_approval": true,
  "no_options": true,
  "no_margin": true,
  "no_leverage": true
}
```

## Running Analysis

```powershell
python -m hil_trading_partner import-holdings data/raw/holdings.csv
python -m hil_trading_partner import-prices data/raw/prices.csv
python -m hil_trading_partner analyze
```

Generated reports are written to `reports/latest.md`, `reports/latest.html`,
`reports/latest.json`, and `reports/latest.txt`.

## Dashboard Routes

- `GET /` - mobile dashboard and today's brief
- `GET /portfolio` - position table
- `GET /proposals` - open review tickets and decision forms
- `GET /reports/latest` - latest HTML report
- `POST /run-analysis` - deterministic analysis and report generation

## iOS Shortcuts Endpoint

Use an Authorization header:

```text
Authorization: Bearer use-a-long-random-local-token
```

Plain text brief:

```text
GET http://<ip>:8787/api/brief/latest?format=text
```

JSON brief:

```text
GET http://<ip>:8787/api/brief/latest?format=json
```

## Why v1 Does Not Execute Trades

The first win is reliable analysis, clear risk flags, disciplined human approval, and an
audit trail. Execution adds operational, financial, and security risk. v1 records only
human decisions for manual execution in a brokerage app.

## Future Roadmap

Phase 1:

- Local read-only analyzer
- CSV imports
- Mobile dashboard
- Review tickets
- Audit logs

Phase 2:

- Official read-only broker integrations where supported
- Scheduled morning brief
- Richer market data
- Price history database
- iOS Shortcut notification

Phase 3:

- Paper trading ledger
- Manual execution reconciliation
- Scenario simulator

Phase 4:

- Carefully gated official API execution only if explicitly enabled
- Multiple confirmations
- Limited budget
- Kill switch
- No options, margin, or leverage
