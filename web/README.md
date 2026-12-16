# Monetaria web edition

Monetaria's public site: a static, interactive edition with four pages, Global,
India, RBI Sentinel and About. It lives on `main` beside the Streamlit app and
reads the same data. Nothing in `app.py`, the generators or the data workflows
reads from this folder.

Site: <https://shreyasxi.github.io/the-economics-hub/>

The charts are drawn in the browser from data, not from PNG files. Readers can
hover for exact values, change the time range and the lines rebase, re-rank bars
by horizon, pick markets to compare over up to five years, see what any market
moves with and how that has changed, scrub a yield curve to any past date, and
download the numbers behind each figure as CSV.

## Build

```bash
PYTHONPATH=. .venv/bin/python web/export_weekly.py   # web/data/weekly.json (also S&P 500 sectors and policy-rate paths)
PYTHONPATH=. .venv/bin/python web/export_world.py    # web/data/world.json (merged into the Global page)
PYTHONPATH=. .venv/bin/python web/export_india.py    # web/data/india.json
PYTHONPATH=. .venv/bin/python web/export_rbi.py      # web/data/rbi.json
PYTHONPATH=. .venv/bin/python web/export_about.py    # web/data/about.json (config/resources.py, Substack)
PYTHONPATH=. .venv/bin/python web/build.py           # web/dist/index.html, india.html, rbi.html, about.html
```

A page whose data file is missing is skipped and left out of the tab bar. The Global
page (`index.html`) is built from `weekly.json`; if `world.json` is there, its
World figures are added to the Global sections and three World sections follow. Each
page is one self-contained file. It holds its stylesheet, scripts, data and
the Economics Hub wordmark, so any static host can serve it, and it also opens
straight from disk. `web/data/` and `web/dist/` are not tracked.

## Publishing

`.github/workflows/web_edition.yml` builds the pages from `main` and publishes
`web/dist/` to GitHub Pages. Before exporting, it refreshes the NSE stores behind
the India market charts in the runner (never committed). A failed export stops the
run, and the last good version stays up.

It runs:

- **when you push to `main`** a change to the site's code (`web/`, `config/`,
  `design/tokens.json`) or to a figure entered by hand: anything in `data/inputs/`,
  the DBIE workbook, `india_macro.db` (PMI and the other series from
  `india_manual_entry`);
- **on a schedule**, through `.github/workflows/web_edition_daily.yml`: weekdays at
  22:30 UTC (04:00 IST), after the US close, again at 01:47 UTC (07:17 IST) in case
  GitHub starts the first run late or drops it, and Saturdays at 13:00 UTC (18:30
  IST), after the weekly, India and World runs;
- **by hand**: Actions → Web Edition (daily) → **Run workflow**. Do this after a data
  workflow you started yourself (India, say) has finished. The data workflows'
  own commits do not start a rebuild.

The site shows the new data about ten minutes after a run starts.

### Headlines

The headlines write themselves from each page's data, by rules: no AI, no API key and
no cost, and the same data always gives the same words.

- **Global** (`lead.py`): a major central bank's move in the week, then what US equities,
  Treasuries and credit did together, or the market that moved furthest against its own
  typical week. It changes with each weekly edition.
- **India** (`lead()` in `india.js`): the latest inflation reading and whether it crossed the
  RBI's 2% to 6% band, then the RBI's decision for two weeks after a meeting, or otherwise
  foreign investors' week when it was an unusually large one, or else the Nifty 50's.
- **RBI Sentinel** (`lead()` in `rbi.js`): the latest decision and how its language compares
  with earlier meetings. It changes with each meeting and when the Minutes are scored.

To use your own words, fill in `content/headlines.json` with a headline and the last day
to show it, and push.

### Daily and weekly

Market series run to the latest completed session (`last_session()` in
`export_weekly.py`; `WEB_AS_OF=YYYY-MM-DD` overrides it). Every ranked chart and
both scoreboards have a day (1D) beside the week, and the unusual-moves board has
a Day view: the latest session against the root mean square of the previous 756
daily moves. The lead, the edition's headline and the unusual moves on the week
stay with the weekly edition's Friday, as the newsletter does. Monthly and
quarterly data change only when they are published.

## Layout

| Path | What it does |
|---|---|
| `export_weekly.py` | Reads the JSON the workflows already publish (`assets/weekly/<date>/market_matrix.json` and `signals.json`, and `assets/macro/<month>/world_snapshot.json`). Fetches the daily series the charts need through the project's own Yahoo Finance and FRED fetchers, and the Federal Reserve Board's excess bond premium (its own CSV). It also builds the commodity extras (agricultural futures, the WTI and Brent futures curves from each live NYMEX contract, commodity breadth, copper/gold), the fed funds futures path against the FOMC's projections, VXEEM, the SPY/TLT stock–bond correlation, and the Crypto section from Coin Metrics and global M2 (`generate_weekly._global_m2_weekly`, so the web and the Weekly edition share one definition). The Liquidity and positioning section adds US net liquidity (FRED WALCL less WTREGEN less RRPONTSYD, Wednesdays from September 2013) with the S&P 500, Fed swap lines (FRED SWPT), the New York Fed's repo operations (its public Markets Data API, `/api/rp/results/search.json`), bank reserves (FRED WRESBAL) against the average day's Fedwire Funds payments (`data/fetchers/fedwire.py`, monthly from January 2015), SOFR and the fed funds rate less IORB (IOER before July 2021), the daily volume of Treasury repo behind SOFR (FRED SOFRVOL), and CFTC Commitments of Traders positioning (the public Socrata API at publicreporting.cftc.gov: Traders in Financial Futures for leveraged funds, Disaggregated for managed money; net long less short as a share of open interest, with a 156-week z-score) plus the Treasury basis trade at face value. None of these needs a key. When it rebuilds the scoreboard it keeps the return series behind it as ten years of weekly closes (plus each window's start day), which drive the five-year comparison chart and the correlations. Every series stops at the latest completed session. |
| `export_world.py` | The World dashboard's data, from `assets/macro/<month>/world_snapshot.json` (inflation in 45 economies, global ten-year yields, supply-chain pressure, European sectors, ECB CISS, NFCI) and from the fetchers behind `generate_macro.py` (US CPI contributions, jobs, the Fed balance sheet, CFNAI, EM borrowing costs and currencies, CAPE, equity and country risk premiums, OECD leading indicators). The real policy rates of 18 economies are the BIS policy rate, carried to today with announced moves, less the latest CPI inflation. Nothing here is entered by hand. |
| `export_india.py` | Reads the India dashboard's own stores and loaders: `india_macro.db`, the RBI money-market store, NSE flows, valuations and volatility, CPI contributions, RBI surveys, GST, CAG accounts and the JSON in `assets/india/<month>/`. Bonds come from the weekly sheet of the hand-refreshed RBI DBIE workbook (`data/50 Macroeconomic Indicators.xlsx`), carried on by the RBI's Weekly Statistical Supplement for the weeks the workbook lacks (`india_weekly_rates` in `india_macro.db`, left out if the two disagree on a shared week), as do bank credit and deposits (`india_bank_business`), with the repo rate stepped on MPC decision dates from the RBI Sentinel archive. The mid/small-cap premium reads the stored NSE daily index files (`data/stores/india/nse_valuations/sources/`); the drawdowns of the Nifty 50, Next 50, Midcap 150 and Smallcap 250 use the stored NSE gross total-return histories (`india_equity_tri.json`, checked as the index table checks them); the downside skew is the dashboard's own weekly NIFTY option skew; the RBI's daily liquidity operations come from the dashboard chart's own loader (Weekly Statistical Supplement, Table 8); short-term funding is the stored CP, CD and Treasury bill issuance by month (from the RBI Bulletin and, until it catches up, the weekly supplement and auction press releases), with the three-month change on a year earlier, counting only months reported in full, comparing CDs per day covered (the RBI reported them by fortnight until November 2025) and dropping the CD fortnight to 12 December 2025, which overlaps the RBI's new half-month to the 15th; the rupee's peer basket uses the Federal Reserve's H.10 rates on FRED; deficit financing reads the checked financing rows of `data/inputs/cag/cag_manual_accounts.csv`. Headline and food CPI keep only months the India database flags as official or checked. The RBI monthly briefing quotes the newest `assets/india/<month>/soe.json` (written by `generate_soe.py` in the India run) and is left out once the article is more than 45 days old. The sector valuations load only after that day's `nse_valuations.collector --update` (CI runs it first); otherwise that figure is left out. |
| `export_rbi.py` | Opens the RBI Sentinel database read-only and exports every MPC meeting with its decision, vote, document scores, document-weighted sub-dimensions, stated facts, stored executive summary, and the live test log. Also reads rbi.org.in for Follow the RBI: the press-release and speech archives for this year and last (one request per year, about 4 MB in all) and the Monetary Policy Report's page. It keeps titles, dates and links only, sorts press releases into four kinds by title and leaves routine operations out. If the site does not answer, the section is left out and the page's notes say so. |
| `export_about.py` | The About page: the opening, methods and data sources from `config/resources.py` and the pinned essays from `config/analysis.py`, which the Streamlit Research & About page also reads, with the essays' titles and covers read from Substack. If Substack cannot be reached, the page builds without essay cards. |
| `build.py` | Renders `src/page.html` with Jinja once for each page and writes the colour variables from `design/tokens.json`, the same file the matplotlib house style reads. |
| `src/css/monetaria.css` | Layout and type: Newsreader for headlines, figures and notes, and Inter for charts, tables and controls. Light and dark themes. |
| `src/js/charts.js` | The chart kit: line charts (panels, crosshair, ranges, rebasing, end labels, events, dots, bands), column charts (stacked or grouped, sign colours, overlays, legend), ranked bars, sparklines and CSV export. No dependencies. |
| `src/js/page.js` | What the pages share: sections, figures, chips, key-figure tiles, notes, navigation and the theme switch. |
| `src/js/world.js` | The World figures, called from `weekly.js` inside its sections and as three sections of their own. |
| `src/js/about.js` | The About page: the project in the author's words, the newsletter, methods and resources. |
| `src/newsletter.json` | The newsletter's posts as last read from Substack. Substack refuses GitHub's servers, so the workflow cannot read them; `export_about.py` saves the list whenever it can (run it on your own machine after publishing an essay, then commit the file), and uses this copy when it cannot. |
| `src/img/social.png` | The card a shared link shows (WhatsApp, LinkedIn, X, Slack), 1200 × 630. `social_card.py` draws it from the site's description, byline and light-theme colours, in Newsreader and Inter; run it by hand when those words change (it fetches Newsreader once into the git-ignored `.fonts/`), then commit the image. `build.py` copies it into `dist/` and points every page's `og:image` at it. |
| `src/img/author.jpg` | The author's photo for the About page. `build.py` crops it to a 4:5 head-and-shoulders portrait, resizes it to 400 × 500 and inlines it, so the page needs no image file. |
| `src/js/weekly.js`, `india.js`, `rbi.js` | The three data pages. Every title and note that quotes a number is computed from the same data the chart draws. |
| `lead.py` | The Global page's headline, written by rules from `weekly.json` (see Headlines). |
| `content/headlines.json` | Your own headline for a page, shown until the date you give. Empty means automatic. |

## Byline and footer

Every page carries the byline "Researched and maintained by Shreyas Urgunde"
under the nameplate, and a footer built from `config/resources.py`
(`FOOTER_TAGLINE`, `FOOTER_COLUMNS`, `FOOTER_LICENCE`, `FOOTER_LEGAL`), the same
settings as the Streamlit footer. Change a link there and both sites follow.
The footer shows the Streamlit footer's email link too; set `SHOW_EMAIL` in
`build.py` to `False` to take it off.

## Rules carried over from the dashboard

- Nothing is estimated or filled in. A series that fails to download is left
  out, and named in the page's notes.
- Indexed lines are labelled at their ends with the % change, and weekly
  changes are shown as ranked blue and red bars.
- There are no dual axes: two measures with different scales go in stacked
  panels that share one crosshair. The one exception, at the owner's request, is
  India's short-term funding: percentage lines over pale bars of the amounts
  behind them (`cfg.lines` in `columns()`), with both scales labelled and sharing
  one zero line and one set of gridlines.
- Two figures meant to be read against each other go in a `.matched` pair: same
  days, height and scale, with their baselines level whatever the length of their
  titles. India's net liquidity and RBI operations are the first.
- Charts sit in pairs, side by side, rather than stretched across the page.
  Only tables, card grids and the meeting archive run full width.
- Data lines use the categorical colours, drawn bold with a thin darker edge
  and a paper halo. Dashed grey or ink lines are reserved for reference levels
  such as the repo rate or the policy corridor. India's short-term funding chart is
  the exception: its banks line is dashed and its government line dotted, in their
  own colours, because the two run close together.
- A figure shows its number, title and chart. Its description sits behind the
  (i) button beside the title: hover to read it on a desktop, click or tap to
  keep it open (`figure()` in `page.js`, the `sub` option).
- Axis labels are drawn above the data lines, with a paper halo, so a line never
  hides one.
