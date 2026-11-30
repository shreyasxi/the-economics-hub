# Monetaria — Macro Dashboard & RBI Sentiment Tracker

Monetaria provides weekly charts and analysis on global markets, the world economy, India and the RBI.

An automated Python pipeline tracking global equities, forex, sovereign bonds, commodities and Indian markets, published via [The Economics Hub on Substack](https://economicshub.substack.com/).

<p align="center">
  <a href="https://monetaria.streamlit.app/">
    <img src="https://img.shields.io/badge/Launch%20Monetaria-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" alt="Launch Monetaria">
  </a>
</p>

---

## Featured research: RBI Sentinel

A tone index for Indian monetary policy, built from **285 Reserve Bank documents across 61 policy
cycles since 2016** (159 of them scored: 61 MPC Resolutions, 61 sets of Minutes and 37 Governor's Statements), with a pre-registered live test running from October 2026 on whether it
predicts the bond market's reaction to a decision.

It reports its negative results as prominently as its positive one: tone does **not** predict the
rate decision once the RBI's stated stance is known, and shows no reliable relationship with
equities or the rupee. What it does track is the 10-year government security's move on decision day.

**→ [Read the write-up](https://shreyasxi.github.io/economics-hub/#sentinel)** · [see it live](https://monetaria.streamlit.app/rbi-sentinel)

---

## Sample Charts

| **Market Snapshot** | **World: Shiller CAPE and Excess CAPE Yield** |
|:---:|:---:|
| <img src="assets/readme_showcase/weekly_summary_table.png" width="100%"> | <img src="assets/readme_showcase/macro_cape.png" width="100%"> |
| **The Crude Oil Futures Curve** | **Interest Burden** |
| <img src="assets/readme_showcase/weekly_crude_curve.png" width="100%"> | <img src="assets/readme_showcase/india_interest_revenue.png" width="100%"> |
| **Expenditure Quality** | **World: OECD Composite Leading Indicators** |
| <img src="assets/readme_showcase/india_expenditure_quality.png" width="100%"> | <img src="assets/readme_showcase/macro_oecd_cli.png" width="100%"> |

*Charts update automatically after each pipeline run — images always reflect the latest data.*

---

## Reproducibility Guide

### Prerequisites

Python 3.11+ (3.11 is used for the full CI suite) and a free FRED API key from [fred.stlouisfed.org](https://fred.stlouisfed.org/docs/api/api_key.html).

### Installation

```bash
git clone https://github.com/shreyasxi/the-economics-hub.git
cd the-economics-hub
pip install -r requirements.txt
```

### API Key Configuration

**Windows (PowerShell — permanent):**
```powershell
[System.Environment]::SetEnvironmentVariable("FRED_API_KEY", "your_key_here", "User")
# Restart terminal to take effect
```

**macOS / Linux:**
```bash
echo 'export FRED_API_KEY="your_key_here"' >> ~/.bashrc
source ~/.bashrc
```

---

## Project Structure

```
economics_hub/
├── app.py                       # Streamlit dashboard: 6 tabs, ending with Portfolio Lab and Research & About
├── generate_weekly.py           # Weekly global dashboard (41 charts, every Saturday via CI)
├── generate_news.py             # Weekly page: The Week in Headlines (collects every 4 hours, ranks with the weekly charts)
├── generate_macro.py            # World page: central banks, six-economy scoreboard, 22 charts (Saturdays via CI)
├── generate_india.py            # India charts, Saturdays via CI + manual
├── generate_soe.py              # India page: RBI's State of the Economy (briefing + rate transmission history)
├── generate_rbi_sentinel.py     # RBI MPC sentiment pipeline (automated via CI)
├── generate_signals.py          # Research & About: Signal or noise, 52 markets' weekly moves against their typical week
│
├── charts/
│   ├── make_chart.py            # CLI tool for ad-hoc charts from CSV/Excel
│   ├── style.py                 # EconStyle — all visual constants and chart methods
│   ├── loader.py                # Finds the latest published charts for the dashboard
│   ├── templates/               # Reusable chart template classes
│   └── india_charts/            # India-specific renderers and dashboard helpers
│                               # Called by generate_india.py; monetary module also has a daily CLI
├── config/
│   ├── settings.py              # Weekly indicators (Yahoo Finance + FRED tickers)
│   ├── macro_settings.py        # World page: US and emerging-market series (FRED)
│   ├── world_settings.py        # World page: countries, sources, central bank calendars
│   ├── news_settings.py         # Headline feeds, themes and filters
│   ├── analysis.py              # Analysis page: What I'm watching threads and pinned essays (edited by hand)
│   ├── signals_settings.py      # Analysis page: the 52 series on the Signal or noise board
│   └── insights.py              # Chart explanations shown under each chart
├── data/
│   ├── paths.py                 # Shared data locations used by Python and workflows
│   ├── fetchers/                # Source collectors
│   ├── processors/              # Loading, validation, calculations and manual-entry tools
│   ├── stores/
│   │   ├── india/               # India DB, official datasets and source archives
│   │   ├── world/               # World manual series, GDP weights and PBoC ledger
│   │   └── rbi_sentinel/        # Sentinel DB, live log and market observations
│   ├── inputs/
│   │   ├── cag/                 # Fiscal workbook and manual monthly accounts
│   │   ├── rbi/                 # Bi-monthly survey workbooks
│   │   ├── mospi/               # Supplied CPI workbooks
│   │   └── nse/                 # Local NIFTY bootstrap exports (git-ignored)
│   ├── cache/                   # Replaceable downloads (git-ignored)
│   ├── 50 Macroeconomic Indicators.xlsx # Owner-facing DBIE input; keep here
│   └── india_manual.csv         # Owner-facing manual input; keep here
├── rbi_sentinel/                # RBI Sentinel package (fetch, score, charts)
│   ├── research/                # Research charts drawn outside the pipeline
│   └── seed_rates.py            # Repo-rate history corrections
├── tests/                       # Guards against silently wrong numbers (units, staleness, date alignment)
├── assets/                      # Git-tracked PNGs served by Streamlit Cloud
│   ├── weekly/YYYY-MM-DD/       # Newest 4 editions kept (monthly folders too)
│   ├── macro/YYYY-MM/
│   ├── india/YYYY-MM/
│   ├── rbi_sentinel/YYYY-MM/
│   ├── rbi_research/
│   ├── analysis/                # Charts saved by hand for the Analysis page's threads
│   ├── brand/                   # Dashboard logo
│   └── readme_showcase/         # Static-named flagship charts (always current)
├── output/                      # Local generation output (git-ignored)
└── .github/                     # GitHub Actions workflows and helper scripts
```

---

## Usage

### 1. Weekly Global Dashboard
Generates 41 charts (Equities, Commodities, Yields, FX, Cross-Asset, Crypto) — runs automatically every Saturday via GitHub Actions. Commodities covers the WTI futures curve (contango vs backwardation), a trailing-12-month agricultural futures trend, gold against real interest rates and a 13-market breadth measure.

The same run adds **The Week in Headlines**: the week's top World and India stories from publisher RSS feeds, one per theme (central banks, inflation, trade, energy, growth, markets, public finances), ranked by how many outlets covered each, then by how many days each stayed in the news. Headlines are the publishers' own and link to the original. Some feeds hold only hours of stories, so a separate workflow collects every feed every 4 hours into a pool of the week's headlines. The pool lives in GitHub's Actions cache, never in the repository, and keeps 8 days at most. If the feeds fail, the charts still publish without the strip; if the pool is missing, the feeds are read once instead.
```bash
python generate_weekly.py
python generate_news.py --collect   # add the feeds' current headlines to the week's pool
python generate_news.py             # rank the week for the newest weekly edition
```

### 2. World
Global Inflation adds one large grid of monthly country charts: headline CPI and
excluding-food-and-energy inflation where available, with observation dates and
a common-month count of countries easing or accelerating over three months.
Coverage is discovered from the official OECD COICOP 1999 and 2018 datasets;
stale countries are omitted and missing months remain gaps. The same-edition
JSON records rates, source classifications and checksums, and the normal World
generator embeds this audit and a vector SVG in its published snapshot. The
dashboard renders individual native Altair country charts from the audited JSON,
with monthly hover values and five columns that stack on small screens.
SVG and PNG remain available for exports; the PNG also supports asset discovery. Refresh this chart alone
locally with `python -m data.fetchers.world_inflation`; it writes into the current
`output/macro/YYYY-MM/` edition. Localhost uses that edition when present.

Country and Supply Chain Risks also includes the New York Fed's monthly Global
Supply Chain Pressure Index. It uses the standard EconHub chart styling with a fixed ten-year history,
a zero reference and labelled latest reading. The
ratings-versus-markets chart sits on the left and supply chain pressure on the right of a shared row.
The official workbook is archived by checksum; the audited observations are embedded
in `world_snapshot.json` for deployment. Refresh this chart alone with
`python -m data.fetchers.supply_chain`.

Central bank rates and meeting dates, a six-economy scoreboard (US, euro area, UK, Japan, China, India), the global rate cycle, a five-week calendar, and US, equity valuation, country risk, emerging-market and global growth charts — runs every Saturday via GitHub Actions, with central bank rates rechecked twice every weekday from the banks' own announcements. The rate cycle renders natively with monthly hover details: unweighted counts of hiking/cutting central banks by default, and a **GDP weighted** switch for GDP (PPP)-weighted basis-point moves. Japan CPI refreshes automatically from monthly OECD national CPI data. Figures still entered manually (manufacturing PMIs, China unemployment and 10-year yield) are entered with a CLI.
```bash
python -m data.processors.world_manual_entry status
python generate_macro.py
```

### 3. India
Generates India charts covering FPI, institutional cash flows, NIFTY downside skew, options risk premium, sector valuations and rotation, investment, GVA growth contributions, GST, fiscal accounts, credit and trade — runs every Saturday via GitHub Actions. The options risk-premium chart compares daily India VIX with annualized NIFTY 50 realized volatility over the trailing 30 calendar days, with the index's trailing 252-session drawdown below. The weekly NIFTY downside-skew chart shows 30-day constant-maturity 25-delta put implied volatility minus call implied volatility, with NIFTY 50's trailing 252-session drawdown below; its rolling 36-month history is collected from NSE legacy and UDiFF F&O bhavcopies. Monthly figures without an API (PMI, GST, CPI, IIP) are entered with the manual-entry CLI.

The RBI State of the Economy reader prefers HTML and falls back to the PDF
linked alongside the article in the Bulletin contents. PDF dates and transmission
table columns are validated before use. If RBI returns a CAPTCHA instead of the
PDF, download it in your browser and run
`python generate_soe.py --month YYYY-MM --pdf-file /path/to/report.pdf`.
The official source URL is still discovered from the Bulletin contents page.
Unrecognised PDF layouts require review; no figures are inferred from them.
The PDF request uses the Bulletin page as its referrer. Regression tests include
RBI's September 2026 PDF and verify the conclusion across pages and columns,
plus the distinction between fresh-loan interest-rate effects and outstanding
loan rates. Existing loans use the final table column; HTML merged headers and
PDF column boundaries determine the mapping.
```bash
python -m data.processors.india_manual_entry status
python generate_india.py
python generate_soe.py              # RBI's State of the Economy: briefing + transmission history
python generate_soe.py --history    # read any editions missing from data/stores/india/rbi_transmission.csv
```

### India data refresh and publication

The India Equity Markets page includes **Foreign Investment by Sector**, covering the 22 named
NSDL equity sectors. A ranked horizontal chart compares net equity investment over the latest
fortnight, latest complete calendar month, or six/twelve fortnights (three/six months), with exact
dates shown. An optional comparison divides investment by opening FPI equity holdings; this is
not an investment return. A selected-sector chart shows the saved fortnightly history.
The local sector-directory prototype adds a searchable list of verified NSE index members for
the selected sector, with index coverage noted and a link to NSE's industry classification
drilldown. Its Market Lens handoff includes direct sector browsing, a custom-screen builder,
and copyable starter queries. The published list carries only broad sector labels, so
company-level sub-industry mapping is not inferred. Company ownership rankings and the AI
theme remain out of this section.

The existing weekly collector and audited publication command remain available:
`python -m data.fetchers.emerging_opportunity --refresh --latest-flows --sector all`, then
`python -m data.processors.emerging_publication`. Legacy company archives remain preserved;
see [collection and coverage notes](docs/emerging_opportunity.md).

Run these commands from the repository root after installing `requirements.txt`:

```bash
python -m data.fetchers.nse_risk_appetite
python -m data.fetchers.nse_options_risk_premium
python -m data.fetchers.nse_nifty_downside_skew
python -m data.fetchers.nse_institutional_flows --bootstrap
python -m data.fetchers.nse_valuations.collector --update
python -m data.fetchers.nse_valuations.collector --verify
python -m unittest discover -s tests -p "test_nse*.py" -v
python generate_india.py --mode dashboard
```

The committed NSE stores provide the starting history for a fresh checkout; normal
updates do not need the original annual export folders. For a new risk-appetite
store, place official annual price-index exports in `data/inputs/nse/NIFTY 50/` and
`data/inputs/nse/NIFTY Small Cap 250/` (local, gitignored), then run
`python -m data.fetchers.nse_risk_appetite --bootstrap --seed-only`.
The options risk-premium collector retains a rolling two-year audit of official NSE daily index-close reports, enough for the one-year chart, 30-calendar-day realized-volatility window and trailing 252-session drawdown. Missing report dates are left unfilled. The historical Smallcap 250 / NIFTY 50 ratio store remains available for its source history.

The NIFTY downside-skew collector retains one official NSE F&O snapshot for each week's final trading session, filtering the archive to NIFTY index options 7–60 calendar days from expiry. It handles the legacy bhavcopy format before 8 July 2024 and the UDiFF format from that date onward. It solves Black–Scholes implied volatility from traded option closes, interpolates 25-delta put and call total variance to a constant 30-day tenor, and keeps a rolling 36-month history. The chart's drawdown panel uses official daily NIFTY 50 closes and the same trailing 252-session high definition as the options risk-premium chart.

The India dashboard includes a six-month weekly FPI/DII cash-flow chart. Its initial daily history is retained with an archive checksum and checked against NSE's current daily endpoint; new daily observations are captured after market close on weekdays in the India workflow. The chart aggregates sessions into Friday-ending weeks and compares them with NIFTY 50 weekly returns. NSE's FII/FPI and DII figures are provisional.

NSE valuation code lives in `data/fetchers/nse_valuations/`; its default store
remains `data/stores/india/nse_valuations/`. Keep raw `sources/`, source manifests, normalized
tables and current/readiness snapshots tracked: the loader validates their
checksums and exact source values. Run logs under both NSE stores are local only.
Valuation refreshes catch up missing months and revalidate the latest archive.
P/E reference history starts April 2021; P/B uses up to 120 completed months
(Oil & Gas starts January 2020). The current source month is excluded, at least
60 valid observations are required, and percentile is the percentage of valid
historical values at or below the current multiple. Failed refreshes omit the
optional valuation chart rather than publish stale values.

Refresh the saved investment-rate snapshot explicitly with
`python -m data.fetchers.gmd_investment`; keep both its CSV and JSON provenance.
MoSPI GVA refreshes through the India fetcher's append step, or independently
with `python -m data.fetchers.mospi_gva`; `--dry-run` validates without writing.
The chart reads the validated quarterly series in `data/stores/india/india_macro.db`.
If the MoSPI API reports `UNSAFE_LEGACY_RENEGOTIATION_DISABLED`, its client
retries once with legacy-server TLS compatibility restricted to
`api.mospi.gov.in`; certificate and hostname verification remain enabled.

Pushing code updates the application, but does not run the India generator.
To publish fresh charts immediately, open GitHub Actions → **India Dashboard
Generator** → **Run workflow**, choose `main`, and leave `skip_fetch` as `false`
for the full refresh. The workflow generates charts, copies them from ignored
`output/` to tracked `assets/india/`, and commits the published data and assets.
It also runs automatically on Saturdays at 13:30 IST.

### 4. Reserve Bank of India Policy Related Charts
Scores the tone of RBI Monetary Policy Committee documents and charts it against rate decisions — runs automatically via GitHub Actions (needs an `ANTHROPIC_API_KEY`).
```bash
python generate_rbi_sentinel.py
```

### 5. Ad-Hoc Chart Tool
Quickly generate a styled chart from any CSV without modifying the codebase.
```bash
python charts/make_chart.py
```

---

## Data Sources

| Source | Type | Access | Used by |
|--------|------|--------|---------|
| Yahoo Finance | Equities, FX, commodities, ETFs, VIX, NIFTY IT | Free, no key | `generate_weekly.py`, `generate_india.py` |
| NSE (nseindia.com) | NIFTY sector index levels and their 1-week and 1-year changes; official price-index archives and sector valuation histories | Free, no key | `generate_weekly.py`, `generate_india.py` |
| Coin Metrics Community API | Bitcoin MVRV, price and market value, daily since 2010 | Free, no key | `generate_weekly.py` |
| OECD Data Explorer (SDMX) | Monthly broad money of the US, China, euro area, Japan, UK, Canada and Australia, summed in dollars as global M2 | Free, no key | `generate_weekly.py` |
| FRED | US yields, CPI, PCE, unemployment, credit spreads (ICE BofA, latest three years only since April 2026), EM corporate bond yields, EM dollar index, exchange rates, US recession dates, Fed and ECB rates, US release calendar | Free API key | `generate_weekly.py`, `generate_macro.py` |
| OECD · BIS · Eurostat · Bundesbank · Bank of England · Federal Reserve · MoF Japan | CPI, unemployment, leading indicators, policy rates, 10-year yields | Free, no key | `generate_macro.py` |
| Robert J. Shiller (shillerdata.com) · Aswath Damodaran (NYU Stern) | CAPE and excess CAPE yield; implied equity risk premium; country and regional equity risk premiums | Free spreadsheets, downloaded each run | `generate_macro.py` |
| RBI DBIE workbook | India credit, M3, FPI flows, forex reserves, trade | Free, refreshed monthly | `generate_india.py` |
| Manual entry + CAG workbook | India PMI, GST, CPI, IIP, FPI (NSDL); CAG fiscal accounts | Hand-entered monthly | `generate_india.py` |
| rbi.org.in | RBI MPC documents (HTML, cached locally) | Free | `generate_rbi_sentinel.py` |
| Publisher RSS feeds: BBC News, The Guardian, CNBC, Financial Times, Bloomberg, Mint, Business Standard, BusinessLine, The Indian Express | Headlines and links only | Free, no key | `generate_news.py` |

\* **A note on the scored RBI database.** `data/stores/rbi_sentinel/rbi_sentinel.db` holds ten years of MPC Resolutions, Minutes and
Governor's Statements scored by a large language model. It ships with this repository so the pipeline and dashboard are
fully reproducible, but it was expensive to build and is not something you can recreate for free. Under CC BY-NC 4.0 it
is available for personal and research use with credit to **The Economics Hub**, and not for commercial use.
*If you would like to use this dataset in your own work, please get in touch first at
[shreyasurgunde20@gmail.com](mailto:shreyasurgunde20@gmail.com) — I am glad to share it, I would just like to know where it goes.*

---

## License

Licensed under **CC BY-NC 4.0** — free for personal and research use with credit to **The Economics Hub**.  
See the [LICENSE](LICENSE) file for details.

## Release workflow and Portfolio Lab deployment

See [RELEASE.md](RELEASE.md) for integration checks and the initial GitHub Actions run order.
Portfolio Lab ships validated public Global, macro and India datasets in
`data/published/portfolio_lab/`. Follow [the deployment guide](portfolio_lab/DEPLOYMENT.md)
for refresh and validation commands. No snapshot URL or data-storage secrets are required.

Foreign Investment by Sector compares official NSDL equity net investment across 22 sectors.
It shows sector rankings and fortnightly history, with common comparison dates and explicit
missing-data handling. A local prototype adds a searchable, index-scoped company directory and
links to NSE's interactive industry classification. See [collection and coverage notes](docs/emerging_opportunity.md).
