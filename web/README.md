# Monetaria web edition (prototype)

A static, interactive edition of Monetaria, with four pages: Global, India, RBI
Sentinel and About, built beside the Streamlit app rather than in place of it. Nothing in `app.py`, the generators or the other workflows
reads from this folder, and the live dashboard is unchanged.

Preview: <https://shreyasxi.github.io/the-economics-hub/>, built from the
`redesign/monetaria-site` branch.

The charts are drawn in the browser from data, not from PNG files. Readers can
hover for exact values, change the time range and the lines rebase, re-rank bars
by horizon, pick markets to compare, scrub a yield curve to any past date, and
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

`.github/workflows/web_edition.yml` builds the pages and publishes `web/dist/` to
GitHub Pages. It runs this branch's code on `main`'s data: before exporting, it
copies `assets/` and `data/stores/` from `main`, which the weekly, India and RBI
workflows keep current, then refreshes the NSE stores behind the India market
charts in the runner (never committed). A failed export stops the run, and the
last good version stays up.

It runs on every push to `redesign/monetaria-site`, and on a schedule through
`.github/workflows/web_edition_daily.yml` on `main`: weekdays at 22:30 UTC, after
the US close, and Saturdays at 13:00 UTC, after the weekly, India and World
runs. GitHub runs schedules only from `main`, so that file lives there and calls
this branch's build. **Run workflow** on Web Edition (daily), under Actions,
rebuilds by hand. The `github-pages` environment must allow this branch to
deploy (Settings → Environments → github-pages → Deployment branches and tags).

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
| `export_weekly.py` | Reads the JSON the workflows already publish (`assets/weekly/<date>/market_matrix.json` and `signals.json`, and `assets/macro/<month>/world_snapshot.json`). Fetches the daily series the charts need through the project's own Yahoo Finance and FRED fetchers. Every series stops at the edition's Friday. |
| `export_world.py` | The World dashboard's data, from `assets/macro/<month>/world_snapshot.json` (six-economy scoreboard, inflation in 45 economies, global ten-year yields, supply-chain pressure, European sectors, ECB CISS, NFCI) and from the fetchers behind `generate_macro.py` (US CPI contributions, jobs, the Fed balance sheet, bank liquidity, CFNAI, EM borrowing costs and currencies, CAPE, equity and country risk premiums, OECD leading indicators). |
| `export_india.py` | Reads the India dashboard's own stores and loaders: `india_macro.db`, the RBI money-market store, NSE flows, valuations and volatility, CPI contributions, RBI surveys, GST, CAG accounts and the JSON in `assets/india/<month>/`. |
| `export_rbi.py` | Opens the RBI Sentinel database read-only and exports every MPC meeting with its decision, vote, document scores, document-weighted sub-dimensions, stated facts, stored executive summary, and the live test log. |
| `export_about.py` | The About page: the opening, methods and data sources from `config/resources.py` and the pinned essays from `config/analysis.py`, which the Streamlit Research & About page also reads, with the essays' titles and covers read from Substack. If Substack cannot be reached, the page builds without essay cards. |
| `build.py` | Renders `src/page.html` with Jinja once for each page and writes the colour variables from `design/tokens.json`, the same file the matplotlib house style reads. |
| `src/css/monetaria.css` | Layout and type: Newsreader for headlines, figures and notes, and Inter for charts, tables and controls. Light and dark themes. |
| `src/js/charts.js` | The chart kit: line charts (panels, crosshair, ranges, rebasing, end labels, events, dots, bands), column charts (stacked or grouped, sign colours, overlays, legend), ranked bars, sparklines and CSV export. No dependencies. |
| `src/js/page.js` | What the pages share: sections, figures, chips, key-figure tiles, notes, navigation and the theme switch. |
| `src/js/world.js` | The World figures, called from `weekly.js` inside its sections and as three sections of their own. |
| `src/js/about.js` | The About page: the project in the author's words, the newsletter, methods and resources. |
| `src/js/weekly.js`, `india.js`, `rbi.js` | The three data pages. Every title and note that quotes a number is computed from the same data the chart draws. |
| `content/weekly.json` | The editor's headline for one edition. It is used only when its `edition` matches the data; otherwise the page falls back to a generic headline. |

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
  panels that share one crosshair.
- Charts sit in pairs, side by side, rather than stretched across the page.
  Only tables, card grids and the meeting archive run full width.
- Data lines use the categorical colours, drawn bold with a thin darker edge
  and a paper halo. Dashed grey or ink lines are reserved for reference levels
  such as the repo rate or the policy corridor.
- A figure shows its number, title and chart. Its description sits behind the
  (i) button beside the title: hover to read it on a desktop, click or tap to
  keep it open (`figure()` in `page.js`, the `sub` option).
- Axis labels are drawn above the data lines, with a paper halo, so a line never
  hides one.
