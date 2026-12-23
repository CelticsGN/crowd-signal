# Crowd Signal

Crowd Signal helps you explore how different trader groups might react to earnings and other market catalysts. Start with the guided NSE earnings replay or bring your own scenario to the simulator.

![Crowd Signal homepage with the earnings entry point and three-step workflow](docs/images/earnings-home.png)

## Infosys earnings notebook

Open `/earnings/infosys` to compare the latest verified Infosys figures with the previous quarter. The FastAPI service checks the issuer’s quarter archive and corresponding SEC 6-K exhibits at startup and every six hours while the service is running. It refreshes the cached brief only when both copies agree on the dates, figures and guidance. The SEC exhibit is a filing copy of the same issuer release. Verification here means agreement between those copies.

The page checks the backend with a 30-minute cache and can serve the bundled verified version during an outage. A mismatch or changed document layout preserves the last verified report in the running backend. GitHub Actions tests the verifier offline because hosted runners received 403 responses from the sources. Set the optional backend environment variable `SEC_USER_AGENT` to your organization and SEC contact if required.

For a local check, install the existing Python requirements and run:

```bash
python -m unittest discover -s tests -p 'test_infosys_earnings.py'
python -m scripts.dev.refresh_infosys_brief
```

## Explore the earnings replay

Open **Earnings → Open the Infosys replay** to read the pre-release brief, compare simulated trader reactions, and see the measured 60-minute result. The announcement and prices are synthetic. The example runs without credentials or a backend, and its URL can be shared.

![Synthetic Infosys earnings replay showing the brief, trader stances, and 60-minute outcome](docs/images/earnings-replay.png)

- **Earnings replay** at `/earnings/infosys-example` uses a frozen simulation and a reproducible outcome from timestamped fixture candles.
- **Simulator** at `/simulate` lets you choose a ticker, catalyst, and time window. A prefilled link waits for you to press **Run Simulation**. The detailed analysis is stored in the browser tab for that run.
- **Legacy track record** at `/track-record` uses the original scoring method. It is separate from the earnings replay.

## Run locally

With Python 3.11+ and the repository's pinned pnpm version, install and start the frontend from `web/`:

```bash
pnpm install --frozen-lockfile
pnpm dev
```

Open `http://localhost:3000/earnings/infosys-example`. For custom simulations, also start FastAPI from the repository root in a separate terminal:

```bash
python -m pip install -r requirements.txt
python -m uvicorn api.main:app --port 8000
```

To rebuild the offline example and run the replay tests from the repository root:

```bash
python -m scripts.dev.build_earnings_demo
python -m unittest discover -s tests
```

## Real-data requirements

For the first private 60-minute run, pair a timestamped [NSE financial result](https://www.nseindia.com/companies-listing/corporate-filings-financial-results) or original issuer disclosure with one-minute candles from a feed that permits your research use. Save the original source link and the time it became available. Supply the trading session and matching stock and benchmark candles. The validator needs the exact entry and outcome boundaries, including the next eligible session for an after-hours release.

The [NSE MCP](https://www.nseindia.in/nse-mcp) documents historical end-of-day data and delayed intraday access. It is unsuitable as a source of commercial historical minute bars under its published terms. Broker data can carry separate restrictions. For example, [Upstox's usage policy](https://upstox.com/developer/api-documentation/api-usage-policy/) permits account-holder backtesting for private use and restricts redistribution. Verify entitlement before importing the file and verify publication rights before exposing the data or derived results.

No verified real-market 60-minute accuracy is published. The legacy accuracy endpoints remain available for compatibility and use a separate method.

## Architecture

![Two Crowd Signal paths: synthetic earnings replay to a static Next.js page, and interactive simulation through FastAPI to the live results](docs/images/architecture.svg)

The offline replay and the interactive simulator share the crowd engine. The offline generator freezes a simulated stance before scoring the fixture’s 60-minute price move and exports JSON for the static page. The interactive simulator uses WebSocket streaming, with a REST fallback, and can use external context when configured. Postgres stores legacy history.

The original replay checks one fictional event against two timestamped prices. The five-stock batch uses the same scorer to evaluate frozen directions on a larger synthetic dataset.

## NSE batch backtest

Open `/earnings/backtest` for the offline demo. It compares the crowd simulation with a keyword-based catalyst model and an always-flat baseline on the same scored cases. The later dates have a separate holdout count. The example uses fictional events, prices, and a synthetic market benchmark.

```bash
python -m scripts.dev.run_nse_backtest
python -m scripts.dev.run_nse_backtest --publish-demo
python -m unittest discover -s tests
```

For private research, supply an explicitly authorized, normalized local JSON snapshot using the shape of [the synthetic fixture](data/fixtures/nse-earnings-batch.json). Use a unique dataset version, `kind: authorized-local`, a source and use-rights reference, exchange sessions, and one-minute candle **start** timestamps with offsets. Each event needs a stable ID, source, catalyst, and separate availability and forecast times. The benchmark must have its own candles for the same sessions. Keep authorized datasets and outputs outside the checkout.

```bash
python -m scripts.dev.run_nse_backtest --dataset /path/to/dataset.json --freeze > /path/to/forecasts.json
python -m scripts.dev.run_nse_backtest --dataset /path/to/dataset.json --score-frozen /path/to/forecasts.json --holdout-start YYYY-MM-DD
```

The evaluator uses a next-minute open and an exact 60-minute close. A missing boundary candle leaves the event unscored. A missing benchmark leaves only the relative return unavailable. The tool does not fetch data or establish whether a dataset is licensed. The public-demo command only accepts the bundled synthetic fixture.

## Private next-session replay

The daily scorer measures a separate open-to-close window. Supply a complete NSE session calendar around the release and use prices you have permission to use for private replay. The tool reads one local JSON file and prints the results to standard output. It does not fetch or publish prices.

```bash
python -m scripts.dev.run_daily_replay /path/to/private-snapshot.json
```

The input contains `kind` (`authorized-local` or `synthetic`), `source`, `use_reference`, `ticker`, `benchmark`, `filing_url`, and a timezone-aware `cutoff`. Supply `sessions` with `opens_at` and `closes_at` timestamps, and `stock_bars` and `benchmark_bars` with rows containing `date`, `open`, and `close`. A missing bar for the exact session leaves the relevant outcome unavailable. Keep private exports and results outside the checkout.

## Repository Layout

| Path | Purpose |
|---|---|
| `api/` | FastAPI app, REST routes, and WebSocket route |
| `engine/sim/` | Core simulation, streaming runner, narrator, catalyst parser |
| `engine/data/` | Market/news/yfinance connectors + context aggregation |
| `engine/memory/` | Postgres-backed simulation memory and retrieval |
| `engine/backtesting/` | Offline earnings replay, legacy scoring, and scheduler jobs |
| `engine/scanner/` | Daily catalyst scanning and report population |
| `web/` | Next.js frontend (simulate page, live feed, analysis UI) |
| `render.yaml` | Render backend deployment config |

## Environment Variables

### Backend (`.env`)

Required for full behavior:

| Variable | Why It Matters |
|---|---|
| `DATABASE_URL` | Stores simulation memory + report rows + scoring data |
| `ADMIN_KEY` | Protects `POST /api/v1/daily-report/trigger` |
| `GROQ_API_KEY` or `OPENROUTER_API_KEY` | Enables catalyst extraction and narration |

Recommended / feature-enabling:

| Variable | Purpose |
|---|---|
| `GNEWS_API_KEY` | News enrichment |
| `FINNHUB_API_KEY` | News enrichment |
| `ALPHA_VANTAGE_API_KEY` | News enrichment |
| `GROQ_BASE_URL` | Optional Groq API URL for both extraction and narration |
| `GROQ_MODEL` | Optional chat model override (defaults to `openai/gpt-oss-20b` and must support JSON mode for extraction) |
| `LLM_PROVIDER` | `auto` tries Groq first, then OpenRouter when configured. Use `groq` or `openrouter` to pin a provider. |
| `OPENROUTER_MODEL` | Optional model override. The default `openrouter/free` routes to available free models. For repeatable comparisons, pin a model that supports JSON mode. |
| `QSTASH_CURRENT_SIGNING_KEY` and `QSTASH_NEXT_SIGNING_KEY` | Verify incoming QStash webhooks for scoring and daily reports |

Paste inference API keys into backend environment settings or the local backend
`.env` file. In `auto` mode, an OpenRouter key enables fallback on rate limits,
provider unavailability or a missing model. Catalyst text and the context needed
for inference are sent to the selected provider. Free models and quotas can change.
Without working credentials, the simulator uses keyword extraction and can finish
without AI narration. Enable INFO logging for `engine.sim.llm_client` to record
provider, model and token counts for successful requests.

### Frontend (`web/.env.local`)

| Variable | Example |
|---|---|
| `BACKEND_URL` | `https://your-render-url.onrender.com` |
| `NEXT_PUBLIC_WS_URL` | `wss://your-render-url.onrender.com` |

## API and WebSocket Reference

### REST Endpoints

| Method | Route | Description |
|---|---|---|
| `GET` | `/health` | Liveness probe |
| `POST` | `/api/v1/simulate` | Run one simulation request |
| `GET` | `/api/v1/tickers` | Supported US/IN ticker catalogs |
| `GET` | `/api/v1/accuracy` | Global + per-ticker directional accuracy |
| `GET` | `/api/v1/accuracy/{ticker}` | Ticker-specific accuracy detail |
| `GET` | `/api/v1/daily-report` | Daily catalyst report (`ready` or `generating`) |
| `POST` | `/api/v1/daily-report/trigger` | Manual report scan trigger (requires `X-Admin-Key`) |

### WebSocket Endpoint

| Route | Purpose |
|---|---|
| `/ws/simulate` | Stream simulation lifecycle and conversation turns live |
| `/ws/chat` | Real-time multi-user chat channel for live collaboration |

Common stream event types:

- `init`
- `catalyst_parsed`
- `agents_spawned`
- `tick`
- `agent_thought`
- `herd_detected`
- `narrator` or `narrator_error`
- `complete`

## Example Simulation Request

```bash
curl -X POST http://localhost:8000/api/v1/simulate \
  -H "Content-Type: application/json" \
  -d "{\"ticker\":\"NVDA\",\"catalyst\":\"Earnings beat and guidance raise\",\"horizon_minutes\":120}"
```

## Scheduling and Daily Reports

QStash can send signed POST requests to `/api/v1/admin/score-now` and
`/api/v1/daily-report/trigger`. Set both signing keys from the QStash
project that sends the requests. Crowd Signal receives webhooks and uses the
signing keys locally. The QStash URL and API token are only needed by a client
that creates schedules or publishes messages.

On backend startup, APScheduler jobs are registered for:

- Hourly backtesting scorer job.
- Weekday India daily scan job.
- Weekday US daily scan job.

Manual trigger endpoint is also available:

```bash
curl -X POST https://your-api-host/api/v1/daily-report/trigger \
  -H "X-Admin-Key: your-admin-key"
```

## Deploy Notes

### Backend (Render)

- `render.yaml` is configured for `uvicorn api.main:app`.
- Set all runtime env vars in Render dashboard.

### Frontend (Vercel)

- Uses `pnpm` lockfile (`web/pnpm-lock.yaml`).
- Set `BACKEND_URL` and `NEXT_PUBLIC_WS_URL`.
- Vercel Analytics is integrated in app layout.

## Troubleshooting

### `ws_disconnected` after `Progress 24/24`

Expected behavior. The stream closes after `complete` is emitted.

### `status: generating` on `/api/v1/daily-report`

The report is unavailable until a scan succeeds. If it remains unavailable, check backend logs and database migrations. A fresh database created from the checked-in schema is missing the legacy report tables.

### YFinance `Too Many Requests`

The market-data connector retries once, then enters a cooldown.

## License and Usage Rights

This project is intentionally **not open source**.

- Copyright (c) 2026 Crowd Signal Team.
- All rights reserved.
- No permission is granted to use, copy, modify, distribute, sublicense, or sell this software without prior written authorization.

See [LICENSE](LICENSE) for full terms.

## Important Disclaimer

Crowd Signal provides simulations for research and education. It does not execute trades or give investment advice.
