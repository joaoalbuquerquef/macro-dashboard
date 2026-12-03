# Macro Dashboard

🇺🇸 **English** · 🇧🇷 [Português](README.pt-BR.md)

**A live macroeconomic dashboard covering U.S. and Brazilian indicators — with AI-generated commentary written in the style of a sell-side macro strategist.**

![Python](https://img.shields.io/badge/Python-3.11+-informational?style=flat-square)
![Flask](https://img.shields.io/badge/Flask-3.x-lightgrey?style=flat-square)
![Plotly](https://img.shields.io/badge/Plotly-5.x-3F4F75?style=flat-square)

---

## What it does

- **Pulls live macro data** from three public APIs — the Federal Reserve (FRED), the Bureau of Labor Statistics (BLS), and the Banco Central do Brasil (BCB) — and merges them into a single master dataset on demand.
- **Renders five interactive charts**: Fed Funds Rate vs Unemployment, CPI inflation (YoY), Nonfarm Payrolls level and MoM momentum, private employment by sector (goods vs services stacked area), and Selic Rate vs Brazilian IPCA inflation.
- **Displays seven real-time stat cards** — Fed Funds Rate, Unemployment, CPI, Total and Private Payrolls (US), Selic Rate, and Brazil CPI — each with a color-coded month-over-month delta indicating whether the reading is improving or deteriorating relative to the prior period.
- **Generates structured AI commentary** via the Anthropic API (Claude): a three-section client-note paragraph covering the U.S. macro backdrop, the Brazilian policy cycle, and cross-asset positioning implications.

---

## Why it matters for portfolio managers

The indicators tracked here are the exact data points that drive fixed income and equity allocation decisions at Brazilian asset managers active in both domestic and international markets:

**Federal Funds Rate and CPI (US)** determine the real rate environment in the world's largest bond market. When U.S. real rates are deeply positive, they pull capital away from EM assets and put pressure on the BRL — directly relevant for any fund with cross-border exposure.

**Nonfarm Payrolls and Unemployment (US)** are the Fed's second mandate. A labor market that refuses to cool forces the FOMC to hold rates higher for longer, compressing risk appetite globally and tightening financial conditions for emerging economies.

**Selic Rate and IPCA (Brazil)** set the domestic risk-free rate and define the real yield that Brazilian fixed income offers relative to the U.S. The spread between Selic and Fed Funds — and its direction of travel — is a key input for duration positioning in local-currency bonds and for BRL carry trades.

For a portfolio manager at a Brazilian asset manager, being able to read all seven figures simultaneously — and understand their interplay — is the starting point for every allocation discussion.

---

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11, Flask |
| Data pipeline | Pandas, Requests |
| Visualisation | Plotly (graph_objects, make_subplots) |
| AI commentary | Anthropic Python SDK (Claude, model set by `ANTHROPIC_MODEL`) |
| Frontend | Vanilla JS, HTML/CSS (no framework) |
| Serving | Gunicorn (production), Flask dev server (local) |
| Environment | python-dotenv |

---

## Data sources

| Source | What it provides | API |
|---|---|---|
| [FRED](https://fred.stlouisfed.org) — Federal Reserve Bank of St. Louis | Federal Funds Rate (`FEDFUNDS`), Unemployment Rate (`UNRATE`), CPI (`CPIAUCSL`) | [FRED API](https://fred.stlouisfed.org/docs/api/fred/) |
| [BLS](https://www.bls.gov) — Bureau of Labor Statistics | Total nonfarm payrolls, private sector payrolls, goods-producing and private services employment | [BLS Public Data API](https://www.bls.gov/developers/) |
| [BCB](https://www.bcb.gov.br) — Banco Central do Brasil | Selic target rate (series 432), IPCA 12-month accumulated inflation (series 13522) | [BCB SGS API](https://www.bcb.gov.br/content/config/docs/APISeries_en.pdf) |

All three APIs are free and require no authentication key for the series used here (a BLS registered key unlocks higher rate limits but is optional).

---

## How the AI commentary works

When you click **Generate Commentary**, the dashboard:

1. Reads the latest row from the merged master dataset and formats a concise data block — Fed Funds Rate, Unemployment, CPI YoY, Payrolls MoM, Selic Rate, and IPCA YoY.
2. Sends that block to Claude via the Anthropic API with a carefully engineered system prompt that instructs it to write three distinct sections:
   - **United States** — 4–5 sentences covering the real rate level, the inflation trajectory and what it implies for the easing timeline, labor market momentum, and near-term risks.
   - **Brazil** — 4–5 sentences covering the real Selic rate, IPCA convergence pace, fiscal constraints on the easing cycle, and a direct comparison of the BCB and Fed policy cycles with the BRL implication.
   - **Asset Management Implications** — exactly three sentences, one per asset class: a duration call for fixed income, a cyclicals-vs-defensives view for equities, and a risk-on/risk-off stance for EM assets.
3. Caches the result for 12 hours (configurable) to avoid redundant API calls on each page load. The cache is invalidated automatically on data refresh.

The prompt uses `cache_control: ephemeral` on the system prompt, which pins it to Anthropic's prompt cache and reduces latency and cost on repeated calls with the same instructions.

---

## How to run locally

**Prerequisites:** Python 3.11+, a FRED API key (free), and an Anthropic API key (for AI commentary).

```bash
# 1. Clone the repo
git clone https://github.com/joaoalbuquerquef/macro-dashboard.git
cd macro-dashboard

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set environment variables
cp .env.example .env
# Edit .env and fill in:
#   FRED_API_KEY=your_fred_key
#   ANTHROPIC_API_KEY=your_anthropic_key
#   BLS_API_KEY=your_bls_key   # optional — public tier works without it

# 5. Fetch data and build the master dataset
python -m pipeline              # fetches FRED, BLS and BCB, validates and writes data/master.csv
                                # if BCB fails, the last Brazil data is kept

# 6. Start the Flask development server
python app.py
```

Open [http://localhost:5000](http://localhost:5000). Use the **Atualizar dados** button (admins only) in the header to re-run the full pipeline in the background and reload automatically when complete.

---

## Environment variables

| Variable | Required | Purpose |
|---|---|---|
| `FRED_API_KEY` | yes | FRED API key |
| `ANTHROPIC_API_KEY` | for commentary | Anthropic API key |
| `APP_USERS` | on Railway | Individual users (`user:role:hash`, one per line or separated by `;`). Roles: `admin` (can refresh data) and `viewer` (read-only) |
| `APP_PASSWORD` | no | Legacy mode: one shared password, treated as admin. Ignored when `APP_USERS` is set |
| `SECRET_KEY` | with login or on Railway | Signs the session cookie. The app refuses to start without it. Generate with `python -c "import secrets; print(secrets.token_hex(32))"` |
| `BLS_API_KEY` | no | Raises the BLS rate limit |
| `ANTHROPIC_MODEL` | no | Commentary model (default `claude-sonnet-4-6`) |
| `STALE_AFTER_DAYS` | no | Days before the page warns that data is stale (default 80) |
| `LOG_LEVEL` | no | Log level (default `INFO`) |
| `AI_PROVIDER` | no | `anthropic` (default) or `foundry` (Claude on Microsoft Foundry/Azure, with `ANTHROPIC_FOUNDRY_RESOURCE` and `ANTHROPIC_FOUNDRY_API_KEY`) |
| `COMMENTARY_CACHE_HOURS` | no | Commentary cache lifetime in hours (default 12) |
| `DATA_START_YEAR` | no | First year fetched from the sources (default 2021) |
| `DATA_DIR` | no | Folder for the tables (default `data`) |
| `LOGIN_RATE_LIMIT` | no | Login attempts per IP (default `5 per minute;30 per hour`) |
| `COMMENTARY_RATE_LIMIT` | no | Commentaries generated per user; cached responses don't count (default `10 per hour`) |
| `REFRESH_RATE_LIMIT` | no | Data refreshes per user (default `6 per hour`) |

**Create a user:** run `python manage_users.py joao admin`, type the password and copy the printed line into `APP_USERS`. Forms and `POST` calls require a CSRF token.

The `/health` route needs no login and can be used as the Railway health check.

---

## Standalone HTML report

Builds the dashboard as a single `.html` file with the same cards, data-freshness strip and interactive charts (zoom, hover, legend). It opens in any browser with no server and can be shared by email, Teams or OneDrive. It has no login, refresh button or AI commentary: it is a snapshot of the data at the time it was generated.

```bash
python -m pipeline                      # refresh data/master.csv (optional)
python -m services.report               # writes data/painel_macro.html
python -m services.report --out report.html --cdn
python -m services.report --comentario  # + AI commentary, needs ANTHROPIC_API_KEY
```

By default Plotly.js is embedded in the file (about 5 MB), so it works on networks that block CDNs. With `--cdn` the file is under 1 MB but needs internet to draw the charts. From code: `services.report.write_html(df, path)`.

The AI commentary is off by default. With `--comentario` the report makes one Claude call when the file is built (about 600 input tokens and up to 800 output tokens, around US$0.01) and embeds the text with the AI disclaimer. If the key is missing or the call fails, the file is written without it.

---

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

They cover derived columns, validation, the indicator cards and the Lakehouse reader (against a simulated Lakehouse in a temp folder).

---

## Running on Microsoft Fabric

When another team's pipelines already land the data in a Lakehouse, the dashboard does not need to call the APIs: `pipeline/sources/lakehouse.py` reads the series from there and the same `run_pipeline` builds, validates and saves the master as a Delta table (`DeltaStore`).

1. Copy `fabric/lakehouse_sources.example.json` to `lakehouse_sources.json` and match paths and formats to what the pipelines land. Supported: raw API responses (`bcb_json`, `fred_json`, `bls_json`), a `delta` table or `csv`. Daily series become monthly by last value or mean (`monthly`). A series marked `"optional": true` is skipped (with a log warning) until it reaches the Lakehouse.
2. Upload the `pipeline/` folder and the JSON to the notebook Resources (or an Environment).
3. Use `fabric/notebook_macro.py` as a Python (non-Spark) notebook, run right after the copy activities in the same pipeline.

BCB stays optional: if missing, the last Brazil data is kept. If FRED or BLS is missing, or validation fails, the notebook fails and the previous master is kept.

---

## Project structure

```
macro-dashboard/
├── app.py                 # Flask entry point (create_app)
├── auth.py                # Login, roles, CSRF and rate limits
├── manage_users.py        # Generates a user line for APP_USERS
├── pipeline/              # Data collection, no Flask dependency
│   ├── sources/           # fred.py, bls.py, bcb.py (APIs) and lakehouse.py (Fabric) — fetch() -> DataFrame
│   ├── transform.py       # Merges sources and computes derived columns
│   ├── validate.py        # Checks before the master table is replaced
│   ├── storage.py         # CsvStore (local) and DeltaStore (Lakehouse)
│   └── run.py             # Orchestrates: fetch → build → validate → save
├── services/              # Indicators, charts, AI commentary, background refresh and HTML report (report.py)
├── prompts/               # Commentary prompt (commentary_system.md)
├── routes/                # Routes: pages (dashboard.py) and JSON API (api.py)
├── fabric/                # Example config and notebook for Fabric
├── tests/                 # pytest
├── templates/             # index.html (Flask page), report.html (standalone file), partials/panel.html (shared)
├── static/                # css/dashboard.css, js/charts.js (charts) and js/dashboard.js (buttons)
├── data/                  # Generated CSVs (only master.csv is committed)
├── requirements.txt
└── .env.example
```

---

## Author

Built as part of a quantitative finance portfolio while studying at Sciences Po Paris and preparing for a career in asset management in Brazil.

The project is intentionally end-to-end — data pipeline, visualisation, and AI integration — to reflect the kind of work that sits at the intersection of macro research, technology, and client communication in a modern asset management context.
