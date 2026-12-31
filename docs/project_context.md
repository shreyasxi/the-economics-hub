# Monetaria — Project Context

> The single reference for how this project is built, run and changed. It is written so that an assistant
> with **no access to the code** — a future Claude session, or any chatbot the owner uploads this file to —
> can help change a chart, correct a figure or publish a change. Sections 1–12 describe the project as it is;
> section 13 keeps the dated history of decisions. Latest update: 30 Nov 2026; §0.3 records the reviewed trip changes and local sync. The earlier operating sections were refreshed against the working tree on 9 Oct 2026, including the completed local chart/data directory migration, shared path registry, processing modules, dataset/input/cache grouping, Weekly commentary/market matrix, official India activity and external sources, CPI items, monetary charts and the standalone daily workflow. Publication was authorized by the owner; live workflow verification remains pending and must be checked against GitHub history. Older dated history is background; current code and the operating sections below take precedence.
>
> Companion file: `docs/project_reminders.md`, the owner's short monthly checklist (release dates, source
> URLs, the Analysis page how-to). Upload it as well when the task is monthly data entry.

---

## 0. Read this first (for an assistant helping the owner)

**For agents with repository access:** inspect the current source and Git status before editing; this file
provides orientation, while code/workflows establish current behavior. Preserve existing uncommitted work.
**For assistants without code access:** ask the owner for the function or block named in §4 before proposing
an edit. Do not write code against variable names you have not seen.

**The owner's setup.** A Mac (zsh) and VS Code, with the project at `~/Documents/economics_hub` and a virtual
environment in `.venv`. Commands in this file are run from that folder in VS Code's terminal, as
`.venv/bin/python …` (scripts that import the project's packages also need `PYTHONPATH=.` in front). Local
Python is **3.11.18** locally after the 30 Oct upgrade; `.venv` points to `venv/python311`.
The original 3.9.6 environment is preserved at `venv/python39-backup`. Primary GitHub Actions checks
use 3.11 and the Cloud-runtime smoke job uses 3.14. Use `.venv/bin/python` (or activate `.venv`);
plain system `python3` may still be 3.9. Keep changes compatible with Python 3.11, including f-string syntax. API keys live in `.env` (loaded automatically by
`config/settings.py`). The owner also works with Claude Code inside VS Code, which *can* read the repository.

**Rules that are not negotiable** (full list §12):
1. Never invent, mock, estimate or fill in data. A missing source fails the run or leaves a chart out.
2. Never edit `.github/workflows/*.yml` unless the owner explicitly asks for that change.
3. Every chart is styled through `charts/style.py` (`EconStyle`) and saved with `EconStyle.save_chart`.
4. Try it locally first — run the generator, look at the picture, run the tests (§5.6) — then publish (§5.7).
5. Changes to layout, navigation or workflows go on a git branch; the owner approves every commit, merge,
   push and workflow run.

**How a change reaches the live site** (details §5.7): Streamlit Cloud serves the `main` branch of the GitHub
repo. Chart images only change when a workflow redraws them; captions, chart explanations and the words kept
in the `config/` files the app re-reads update on their own a few minutes after a push; a change to `app.py`
needs the app rebooted.

---

## 0.1 Current architecture and India contracts — 9 Oct 2026

Read this before the older detailed sections. This describes the local implementation; deployment is confirmed
only after commit/push and a successful GitHub Actions run. Source code and workflow files are authoritative.

- **Publication:** generators write `output/`; workflows copy validated charts/JSON to tracked `assets/`, prune
  to four editions and commit source stores. Streamlit reads the newest edition, with local output taking precedence
  on equal dates. The separate GitHub Pages link-preview landing page (`site/`) and its deployment workflow
  were removed on 9 Oct 2026; the Streamlit dashboard and chart pipelines do not depend on them.
- **Chart organization:** `charts/` holds shared styling, templates, the asset loader and the ad-hoc chart CLI.
  `charts/india_charts/` holds eight India-specific renderers and dashboard helpers. `generate_india.py` coordinates the
  full edition; the daily workflow runs `python -m charts.india_charts.india_monetary --refresh-current`.
- **Data paths:** `data/paths.py` defines canonical dataset, input and cache locations. Python consumers
  and workflow data publication use this registry; `python -m data.paths --relative NAME` supplies shell paths.
  Paths were centralized before files moved; the registry now points at the final grouped locations. Keep `data/50 Macroeconomic Indicators.xlsx` and
  `data/india_manual.csv` directly in `data/` at the owner's request. Custom database/CSV arguments retain
  their own sibling source archives. `RBI_SENTINEL_DB` still overrides the Sentinel database at runtime.
- **Dataset organization:** canonical stores are grouped under `data/stores/{india,world,rbi_sentinel}/`;
  supplied workbooks/bootstrap exports under `data/inputs/`; replaceable downloads under `data/cache/`.
  Dataset bundles retain internal relative paths and source checksums. `.gitignore` preserves local caches,
  seed exports and diagnostic runs; `.gitattributes` preserves checksum-verified NSE CSV bytes.
- **Processing modules:** `data/processors/` holds all sixteen former top-level processing modules,
  including database access and manual-entry CLIs. Collectors stay in `data/fetchers/`; the registry
  stays in `data/paths.py`. Use `python -m data.processors.india_manual_entry` and
  `python -m data.processors.world_manual_entry` for manual entry. Processors resolve datasets through the registry.
- **Migration verification:** the full project suite passed 529 tests; all five path-contract tests passed
  separately after adding the final layout check. Both relocated SQLite databases passed read-only integrity
  checks. Real CPI, NSE index, MoSPI IIP/PLFS and GMD stores and RBI survey inputs loaded successfully.
  Dataset/input/archive/cache bytes were checked against their pre-move hashes; documentation changed where
  command/path instructions required it. Ignore rules and NSE byte-preservation attributes were checked locally.
  These checks establish local readiness, not successful deployment. Rollout and tracking discussion: §5.7.1–5.7.2.
- **Saturday India job:** 08:00 UTC / 13:30 IST. GVA/IIP contract tests → `india_fetcher.py --append` (including GVA)
  → official IIP industries/monthly PLFS/General IIP → NSE daily VIX/NIFTY checks, options risk premium, rotation and valuations → CPI checks/collector → main
  inflation bridge → CPI items/REER/external vulnerability → dashboard → RBI briefing → copy/prune/persist. Check `india.yml` for exact conditions:
  `skip_fetch` skips the initial India/IIP updates, but does not skip every independent source updater.
- **Daily India monetary job:** standalone `rbi_monetary_conditions.yml`, daily 15:10 UTC / 20:40 IST,
  including weekends. Refresh official RBI MMO with a ten-operations-date overlap → validate canonical CSV →
  regenerate only WACR and banking-system liquidity in the existing published India edition → commit only
  changed data/assets. No LLM, paid API, Sentinel or macro-database update. Saturday naturally reads the latest
  CSV; the two workflows share a branch-specific publication lock. Chart contracts are in §6, automation in §10.
  Implemented and locally tested; included in the authorized migration publication, with its first GitHub Actions run still to be verified.
- **GVA:** dynamically discover newest official NAS history and quarterly constant-price releases, base 2022–23.
  Accept validated newer revisions and recalculate affected growth/contributions. Archive previous observations,
  source bytes and revision differences. Changed methodology text/base/schema/units or inconsistent levels fail
  before observation writes and require review. Do not pin a yearly workbook as the production discovery path.
- **Weekly dashboard:** six dynamic macro-commentary cards, then Market Snapshot, Cross-Asset Market
  Performance Matrix and headlines. Cards reuse stored signals, world snapshot, official India observations
  and Sentinel brief; no hero fetcher or new scoring. The matrix has its own same-edition JSON generator (§6).
- **Additional India sources:** 23-industry IIP breadth/heatmap and monthly urban youth PLFS come from
  validated MoSPI releases; CPI item panels have a separate 358-item store. Forex uses canonical RBI WSS,
  while REER and external vulnerability use official RBI/DEA stores. These are not DBIE substitutes (§6).
  Item CPI, REER and external vulnerability are wired locally into Saturday India with independent failure gates and source publication; deployment requires publication and a verified Actions run.
- **SQLite:** database-manager operations commit/roll back and explicitly close connections. A connection
  context alone does not close SQLite; delayed WAL checkpoints can invalidate dry-run byte checks.
- **IIP:** General, base 2022–23, published `growth_rate` (% YoY), continuous history from Apr 2023. Official
  observations live in `india_iip_monthly`; legacy values remain separately archived and are never spliced.
  `--iip` writes a separate emergency table; rendering needs `IIP_MANUAL_FALLBACK=true`. Despite its name,
  `mospi_iip_audit.py` supplies the production validator and must remain available.
- **CPI:** official All India Combined. Main headline and Food and beverages rates use base 2012 through
  Dec 2025 and base 2024 from Jan 2026; food is not CFPI. Conflicting manual values block the bridge transaction
  unless explicitly accepted with an archived before/after record. Manual chart fallback needs
  `CPI_MANUAL_FALLBACK=true`. The separate six-bucket contribution chart uses verified base-2024 indices,
  weights, immutable responses and run manifests; its validity is independent of a main-CPI manual conflict.
- **NSE:** valuation P/E starts Apr 2021, P/B uses up to ten years, and every sector needs at least 60 valid
  observations. The retained Smallcap 250 / NIFTY 50 price-ratio history is legacy data; the India chart now compares
  India VIX with trailing 30-calendar-day annualized NIFTY 50 realized volatility, its implied-minus-realized gap,
  and the trailing 252-session drawdown. Retained raw seed exports make the original ignored export folders unnecessary for routine updates. Valuations
  use approved per-sector metrics and verified historical CSVs; generated coverage/extracted/metric-detail files
  are checksum dependencies of the production updater. Rotation uses the official snapshot timestamp as its
  observation date; `previousDay` is a previous-close reference. Require all sectors and NIFTY 50, consistent
  references, finite prices and freshness; returns exclude dividends. Retain its provenance JSON with the PNG.
- **MoSPI transport:** verified HTTPS GETs retry transient HTTP 429/500/502/503/504 and connection/timeouts
  up to four attempts with 2/4/8-second backoff. The host-scoped legacy TLS adapter keeps certificate checks
  enabled. Persistent errors still fail validation; retries do not authorize stale or substitute data.
- **Failure behavior:** optional source failures leave independent charts usable, but failed/pending status or
  per-source workflow gates omit affected charts. Never silently publish stale optional images from an earlier
  run; preserve source status, current pointers and raw archives with the code/database changes.
- **Analysis:** `WATCHING` threads are chart-only (dashboard references or saved images), with a consistent
  image frame. Reading-link cards were removed; the Substack essay shelf remains separate.
- **Cleanup:** promoter holdings and money-supply charts are retired. Audit reports and the standalone Saturday
  simulation were removed; current operating contracts live here. Owner reminders and older research reports
  may still contain historical instructions. Keep tests/fixtures and checksum-linked archives; do not blanket
  ignore `data/`, `assets/`, or CPI `runs/`. Secrets, caches, temp/lock files and `output/` stay ignored.

---

## 0.2 RBI bi-monthly survey charts — 6 Oct 2026

Run the normal India workflow from the project root:

```sh
.venv/bin/python generate_india.py
```

Manually replace the official Excel releases in these directories:

- `data/inputs/rbi/rbi_bimonthly_manual/inflation_survey/`: Inflation Expectations Survey of Households.
- `data/inputs/rbi/rbi_bimonthly_manual/consumer_survey/`: both Urban and Rural Consumer Confidence Surveys.

No release filename or survey date is configured in production code. The normal
generator calls `charts.india_charts.india_inflation_surveys.generate` and
`charts.india_charts.india_consumer_surveys.generate`. Both use `data.processors.rbi_surveys` for validated
readers and discovery and `EconStyle.save_chart` for the approved chart designs.

### Outputs and dashboard placement

The generator's normal run-month edition, `output/india/YYYY-MM/`, contains:

| PNG (plus same-stem JSON audit) | India section |
| --- | --- |
| `25_india_inflation_expectations.png` | Inflation |
| `26_india_household_price_categories.png` | Inflation |
| `27_india_consumer_confidence_urban_rural.png` | Consumer Confidence |
| `27b_india_discretionary_spending_sentiment.png` | Consumer Confidence |
| `28_india_consumer_confidence_urban_components.png` | Consumer Confidence |
| `29_india_consumer_confidence_rural_components.png` | Consumer Confidence |

Consumer Confidence follows Equity Markets, at the end of the seven question-led sections. The shared loader discovers these
PNGs; `app.py` uses the existing section and grid: the combined indices and discretionary spending chart share the top row, above the Urban/Rural component tables. Titles also live in
the existing `charts.loader` title mapping. All six Insights entries are in the
existing `config.insights.CHART_INSIGHTS` dictionary and use the normal expander.
The discretionary chart uses canonical `config.insights.get_insight` with the chart
path to read its same-edition JSON audit and produce a dynamic latest-data
takeaway. Other entries retain static guidance. Table 8 non-essential spending
uses the supplied Net Response (increase minus decrease); all common historical
rows are reconciled within 0.151 pp. Missing values/rounds fail without interpolation. Chart labels, dates, endpoint values and deltas are dynamic;
same-stem JSON files record exact values, source cells, paths and SHA-256 hashes.
Existing asset publishing conventions are unchanged; this migration does not
copy or publish a second output edition.

### Discovery and validation

Every `.xlsx` file in each canonical folder is inspected (extension matching is
case-insensitive). Excel lock files beginning `~$` are excluded. Unknown or malformed
workbooks fail explicitly rather than allowing a stale fallback. Keep these
folders dedicated to the corresponding official releases.

Inflation discovery validates the published median table and both product tables.
The latest median observation must match the product tables' latest date and round.
The newest workbook is selected by the survey date in its contents. Equal-newest
files are ambiguous and rejected; remove the duplicate deliberately. The previous
curve is the immediately preceding observation; the year-earlier curve is nearest
the year-earlier target within 100 days. Missing comparison medians are rejected.
Early historical missing medians are preserved. Product response components must
reconcile with the reported price-increase share; SE columns are never estimates.

Consumer geography is identified from visible RBI text: UCCS/Urban coverage notes
versus Rural survey/rural-and-semi-urban notes. A release filename is not evidence
of geography. Both identity signals or neither are errors. Published table titles,
Survey Round, merged horizon headers and statistic labels identify data columns;
hidden sheets are excluded. The newest index date selects each geography's release;
latest index, spending and component dates must align across both workbooks.
The component charts use the latest and immediately preceding common dates across all ten
component tables, and they must match the common index dates.

Net responses are RBI-supplied. Prices already use decreases minus increases;
they are never sign-reversed. Other components use improvement/increase minus
worsening/decrease. Shares and balances are reconciled for both component rounds
within 0.151 pp, and latest component averages reconcile with CSI/FEI within that
tolerance. Missing historical indices remain gaps, with no interpolation.

A missing file, ambiguous identity/edition, changed schema, invalid value or
misaligned round logs a clear omission warning and removes the family’s PNGs and their
JSON audits for the affected survey family from the current output edition.
No older workbook, hard-coded value or previous PNG is substituted. The unaffected
family and other India charts continue, following the existing omission policy.

The current readers deliberately reject material RBI schema changes: automatic
bi-monthly replacement requires the same validated published table definitions.

### Sources

- Inflation: [RBI Inflation Expectations Survey of Households — Bi-monthly](https://www.rbi.org.in/Scripts/BimonthlyPublications.aspx?head=Inflation%20Expectations%20Survey%20of%20Households%20-%20Bi-monthly).
- Urban: [RBI Urban Consumer Confidence Survey — Bi-monthly](https://www.rbi.org.in/Scripts/BimonthlyPublications.aspx?head=Urban%20Consumer%20Confidence%20Survey%20-%20Bi-monthly).
- Rural: [RBI Rural Consumer Confidence Survey — Bi-monthly](https://www.rbi.org.in/Scripts/BimonthlyPublications.aspx?head=Rural%20Consumer%20Confidence%20Survey%20-%20Bi-monthly).
The combined index Insight links to both sources. All survey charts use the compact
`EconStyle.add_editorial_header` treatment from Urban vs Rural. RBI-style component tables
group Current Perception and 1Y Ahead Expectations into previous/latest/Δ columns.
Workbook dates supply both column headings; latest values are bold, previous
values muted, and changes use restrained teal/maroon cues. Neutral group bands
and minimal horizontal rules replace dots, bars and full-cell grids. Output stems
are retained and regenerated in place, so no dot-chart edition remains active. The retired dense consumer matrix is removed from output and filtered by
the loader for older editions.

Methodology belongs in canonical Insights. The current Rural notes describe a
coverage expansion from 26 to 31 states/UTs in July 2024; Urban expanded to 19
centres in March 2021. The headline chart does not contain a coverage marker.

### Tests

```sh
.venv/bin/python -m unittest discover -s tests -p 'test_rbi*.py'
.venv/bin/python -m unittest discover -s tests
```

Focused tests preserve median selection, approved figure semantics, category
ordering, price orientation and reconciliation. Synthetic workbooks in temporary
test directories verify arbitrary/swapped filenames, same-filename replacement,
newest-by-content selection, both comparison dates and deltas, missing/ambiguous
files, schema changes, removal of stale output, normal generator invocation,
canonical Insights and the actual India page's section placement. Synthetic values
never enter production folders. Immutable official regression fixtures under `tests/fixtures/rbi_surveys/` verify
the original exact values and source cells independently of future replacements
in the production source folders.

---

## 0.3 Trip changes and MacBook sync — 30 Oct 2026

Local `main` fast-forwarded from `7d189f6` (14 Oct) to `dcb949a` (latest reviewed commit, 29 Oct UTC).
The 36 incoming commits comprise six owner-authored changes and 30 automated updates. There were no
local-only commits or uncommitted files before the pull. This section supersedes older descriptions
of manual-only FPI, pending monetary publication, and Portfolio Lab refresh behavior.

- **Portfolio Lab:** `portfolio_lab/refresh.py` prepares fresh isolated Global, macro and India bundles,
  checks freshness and non-regressing observation dates, runs Portfolio tests and independent verifiers,
  and publishes the complete candidate only after validation. `.github/workflows/portfolio_refresh.yml`
  schedules Wednesday/Saturday 10:45 UTC (16:15 IST), using `FRED_API_KEY`; commits only the public release.
  The UI reads prepared data and reports analysis cutoff, successful update time and delayed status.
  Source dates differ from retrieval dates; FX and usable weekly India checkpoints have separate cutoffs.
- **NSDL FPI:** `python -m data.fetchers.nsdl_fpi` refreshes three recent completed months and current-month
  daily MTD in INR crore, all segments. Saturday India invokes it unless `skip_fetch=true`. It validates
  report identity, arithmetic, dates and categories, archives response bytes under `data/stores/india/nsdl_fpi/`,
  and adopts database changes transactionally with `india_fpi_audit` records. Retrieval/validation failures
  preserve existing observations. Manual flags remain recovery tools, not routine monthly work. The chart
  excludes future/current-month final observations and displays MTD only for the current month.
- **India publication:** `python -m data.processors.emerging_publication` audits all sector sources and
  publishes immutable releases under `data/published/india_research/`, selected by `CURRENT`. The UI checks
  the manifest and selected sector checksum instead of replaying archives. CPI item publication includes
  `06b_india_cpi_items.display.json`, verified metadata and both PNGs; generation performs the full source audit.
- **Deployment/navigation:** keep-alive now targets `https://monetaria.streamlit.app/`; section jumps wait
  for targets and image layout, and stop on manual input/navigation. CPI rendering reloads an older retained
  processor module when its new API is missing. INR manifests write POSIX paths and read legacy Windows paths.
  SIP contribution dates are clamped to the actual common portfolio window after refreshes.
- **CI maintenance:** primary checks run Python 3.11; an added 3.14 job validates public bundles and renders
  dashboard smoke/regression tests. Expired meeting calendars warn rather than block World publication;
  banking-liquidity fixtures use fixed dates. Calendar warnings still require annual maintenance.
- **Publication evidence:** incoming history includes daily RBI monetary update commits through 29 Oct and
  Portfolio snapshot publication on 28 Oct. This establishes committed updates; Actions logs and live UI
  were not independently inspected in this review.
- **Verification on 30 Oct:** tested a temporary copy of `dcb949a` with this Mac's existing `.venv`:
  78 selected tests passed, six NSDL adoption tests failed at `Path.write_text(..., newline="\n")`.
  That keyword requires Python 3.10+, while the environment used for that initial review was 3.9.6. Public Global/macro/India bundles
  passed `python -m portfolio_lab.deployment --validate`. This was a focused check, not the full suite or
  a live-source collection. The subsequent upgrade below resolves the local runtime mismatch.
- **Python upgrade, 30 Oct:** installed Homebrew Python 3.11.18 and created `venv/python311` from
  `requirements.txt` plus pytest. `pip check` passed; public Portfolio deployment validation passed.
  Full Python suite: **813 passed, 1 skipped, 1 failed; 101 subtests passed**. The remaining failure is
  `test_sector_selector_renders_the_matching_data_and_filters`: published versus raw-store flow values
  differ (₹15,634 versus ₹16,487 for the first checked sector). The same failure was reproduced in 3.9.6,
  so it is pre-existing, not an upgrade regression. All six previously failing NSDL tests now pass.
  `.venv` is a symlink to `venv/python311`; the old environment remains in `venv/python39-backup`.
  To roll back, remove only the `.venv` symlink and rename the backup directory to `.venv`; do not delete
  either environment's contents. Existing terminals must deactivate/reactivate; restart any running app.
  Installed package versions are recorded locally in `venv/python311/validated-dependencies.txt`.
  No live collection, paid scoring, economic-data update or deployment was performed during the upgrade.

---

## 1. What the project is

**Monetaria**, by Shreyas Urgunde: an institutional-style macro and markets dashboard, accompanied by
**The Economics Hub** Substack newsletter. Written for an international audience (UK employers, global readers) as well as Indian ones, so
the World page stays global rather than India-first.

- **Live site:** <https://monetaria.streamlit.app> (Streamlit Community Cloud, deployed from
  `main` of the public repo `shreyasxi/the-economics-hub`)
- **Newsletter:** <https://economicshub.substack.com/> · **Owner's site:** <https://shreyasxi.github.io> ·
  **Architecture write-up:** <https://shreyasxi.github.io/economics-hub/>
- **Look:** Bloomberg/FT-style charts — white background, black rules, bold titles, no decoration, no emoji
  in outputs or logs. The site itself sits on an ivory page (#FFFFF0) with Inter for text.

| Page | URL | Built by | Refreshed | Published files |
|---|---|---|---|---|
| Weekly Markets | `/` (default) | `generate_weekly.py`, `generate_market_matrix.py`, `generate_news.py`, `generate_signals.py` | `weekly.yml`, Saturday 06:00 UTC | 41 charts + `market_matrix.json` + `news.json` + `signals.json`; six cards rendered by app |
| World | `/world` | `generate_macro.py` | `macro.yml`, Saturday 10:00 UTC; rates only: `rates.yml`, weekdays 06:30 and 21:00 UTC; yields retry: `global_yields.yml`, Monday 12:17 UTC | 22 charts + `world_snapshot.json` |
| India | `/india` | `generate_india.py`, `generate_soe.py`; targeted `charts.india_charts.india_monetary` | Saturday 08:00 UTC; monetary-only daily 15:10 UTC (local implementation, deployment pending); manual runs | core + optional charts and provenance sidecars + `soe.json`; daily job replaces only two monetary PNGs |
| RBI Sentinel | `/rbi-sentinel` | `generate_rbi_sentinel.py --auto` | `rbi_sentinel.yml`, weekday evenings + MPC decision days | 5 charts + 1 research chart |
| RBI Sentiment Archive | `/rbi-sentinel-archive` (navy Archive link below Sentinel standfirst) | `rbi_sentinel/archive.py` | reads saved database summaries and Resolution text; no generation | Executive summaries grouped by year and meeting, repo decision, stated stance, rate-decision voting split, sentiment score/tone and policy-document links; reflects the stored composite after minutes updates; current scoring version only; no archived charts |
| Research & About | `/research` (`/analysis` and `/about` redirect here) | `signals.json`, `config/analysis.py`, `config/resources.py` and the Substack archive | live | Signals → Watching → About → Methods → Resources → Essays; Methods documents the published tabs, excluding Portfolio Lab |

Weekly Markets, World, India, RBI Sentinel and (after a hairline) Analysis form the tab row under the
masthead; About is linked from the masthead. Every page ends in the same black footer.

---

## 2. How data becomes a dashboard

```
yfinance · FRED · OECD · BIS · Eurostat · central banks · RBI DBIE workbook · CAG workbook · manual entries · rbi.org.in
        │
        ▼
generate_*.py  (GitHub Actions or local)
        │
        ▼
output/<pipeline>/<date>/*.png      git-ignored, local
        │   workflow copies
        ▼
assets/<pipeline>/<date>/*.png      git-tracked, what Streamlit Cloud serves
        │
        ▼
charts/loader.py  → latest dated folder, natural sort, no hard-coded file lists
        │
        ▼
app.py  → 6 tabs: Weekly, World, India, RBI Sentinel, Portfolio Lab, Research & About; each chart gets a "Chart insights" toggle from config/insights.py
```

Streamlit Cloud never runs a generator. It serves what is committed in `assets/` (and reads
`rbi_sentinel.db` for the RBI page's live text, and the Substack archive for the Analysis page).
A push to `main` is pulled within a few minutes, but the running app is **not** restarted: which
changes need a workflow run or a reboot is in §5.7.

The targeted daily monetary path is an exception to the normal `output/` → copy sequence:
`data/fetchers/rbi_money_market.py` updates its validated canonical CSV, then
`charts.india_charts.india_monetary --refresh-current` renders both charts temporarily and replaces only their two PNGs
in the newest existing `assets/india/YYYY-MM/`. It neither creates an edition nor prunes assets.

---

## 3. Directory map

```
app.py                      the whole website: masthead, navigation, every page, the footer, all custom CSS
generate_weekly.py          Weekly Markets: 41 charts (every chart in one function, generate_with_live_data)
generate_market_matrix.py   Weekly same-edition market_matrix.json; explicit return methods and provenance
generate_news.py            Weekly Markets: "The Week in Headlines" (news.json); --collect feeds the week-long pool
generate_signals.py         Analysis page "Signal or noise" board: writes signals.json into a weekly edition
generate_macro_cards.py     Four overview cards: --publish --only markets/world/india; assets/macro_cards.json
generate_macro.py           World page: 22 charts (including inflation breadth, yields, banking liquidity, CFNAI, NFCI, European stress/sector rotation and supply chains) + world_snapshot.json
generate_india.py           India page: core charts plus optional validated-source charts (chart_* functions)
generate_soe.py             India page: RBI's "State of the Economy" briefing (soe.json)
generate_rbi_sentinel.py    RBI Sentinel (--auto in CI; see §8)

config/
  settings.py               INDICATORS (Weekly tickers and FRED series, by id), US_YIELD_CURVE_TENORS,
                            FRED_API_KEY (from .env), paths
  market_matrix.py           Ordered market universe, explicit source/return methods and missing-data limits
  india_equity_matrix.py     India equity matrix universe and official gross TRI configuration
  weekly_settings.py        WEEKLY_SECTIONS: which Weekly chart sits in which section, in page order
  macro_settings.py         MACRO_INDICATORS: the World page's FRED series (transform, good direction, max age)
  world_settings.py         World page: countries, scoreboard cell sources, freshness limits, manual fields,
                            central bank meeting calendars (CENTRAL_BANKS), OECD CLI countries
  news_settings.py          headline feeds, themes, filters
  soe_settings.py           State of the Economy: URLs, table column map, freshness limits
  insights.py               CHART_INSIGHTS: chart key → the "Chart insights" text under each chart
  resources.py              About page lists and copy; FOOTER_* (the footer's links and lines)
  analysis.py               Analysis page: title, standfirst, WATCHING threads, PINNED essays (edited by hand)
  signals_settings.py       Analysis page: the 52 series on the Signal or noise board, thresholds

charts/
  style.py                  EconStyle — every colour, size, font and chart helper; the wordmark credit
  loader.py                 get_charts() (newest edition folder), chart_key(), group_charts(),
                            clean_title() + _ACRONYMS + _TITLE_OVERRIDES (captions), is_pipeline_admin()
  templates/                change_bars.py, weekly_bar.py (legacy), trend_line.py, yield_curve.py, summary_table.py
  make_chart.py             one-off charts from any CSV/Excel file, into output/custom/ (never published):
                            .venv/bin/python charts/make_chart.py data.csv --title "…" --type line

charts/india_charts/        India-specific renderers/helpers; shared styling remains in charts/style.py
  india_cpi_contributions.py CPI contribution chart; verifies its independent source store
  india_mospi_activity.py    IIP industry heatmap JSON, leaders/TTM metrics and urban youth unemployment PNG
  india_cpi_items.py         CPI item increases/declines PNG panels and edition JSON
  india_external.py          Canonical WSS reserves, REER and external vulnerability charts
  india_monetary.py          WACR spread and banking-system liquidity; targeted current-assets CLI (§6)
  india_inflation_surveys.py RBI inflation expectations and household price categories
  india_consumer_surveys.py  RBI confidence, components and discretionary spending sentiment
  india_equity_matrix.py     HTML table renderer for the prepared India equity matrix

data/
  paths.py                  canonical dataset/input/cache locations; stdlib-only shell CLI
  fetchers/                 market/macro clients; MoSPI GVA, IIP, CPI and inflation bridge;
                            NSE TRI, risk appetite, rotation and valuation collectors; RBI money/external data
  processors/               sixteen processing modules: DB access, manual-entry tools, CPI validation,
                            RBI surveys/SOE, NSE indices, matrices, world snapshots, valuations, news,
                            signals and Substack loading (§0.1)
  stores/india/
    india_macro.db          monthly/weekly projections, official GVA/IIP and manual observation audits
    CPI/                    contribution/item histories and immutable source journals; main CPI bridge
    gva/, IIP/              official source bytes, accepted/bootstrap manifests and revision journals
    nse_indices/            retained sources, manifest and rebased risk-appetite signal
    nse_rotation/           date-validated NSE snapshot, raw bytes and status
    nse_valuations/         monthly history, source CSVs, audit outputs and readiness status
    mospi_iip_industries.csv, mospi_plfs_monthly.csv, mospi_activity_sources/  histories/raw evidence
    gmd_investment.csv/json  saved India investment-rate series and provenance
    india_equity_tri.json    verified official gross TRI equity histories
    india_trade_releases.json verified releases supplementing missing DBIE merchandise months
    rbi_money_market.csv     official daily operations/effective-date policy rates; canonical RBI sign
    rbi_wss_reserves.csv, rbi_reer.csv, india_external_vulnerability.csv  official external stores
  stores/world/
    world_manual.csv        manually entered World figures
    pboc_reverse_repo.csv   sourced 7-day PBoC rate history through 1 Nov 2026
    pboc_overnight_repo.csv sourced overnight PBoC policy rate from 2 Nov 2026; maintained by rates.yml
    gdp_ppp.csv             GDP weights used by the World rate cycle
  stores/rbi_sentinel/
    rbi_sentinel.db         RBI documents, scores, composites and decisions
    rbi_live_market.csv     hand-entered 10-year closes
    rbi_live_log.csv        live-test log
  inputs/cag/               cag_monthly_accounts.xlsx and cag_manual_accounts.csv
  inputs/rbi/               rbi_bimonthly_manual/{inflation_survey,consumer_survey}/ workbooks
  inputs/mospi/             cpi_1814.xlsx and CPI Metadata.xlsx supplied reference workbooks
  inputs/nse/               NIFTY 50/ and NIFTY Small Cap 250/ bootstrap exports (git-ignored)
  cache/                    rbi_sentinel/ and rbi_soe/ downloads; all caches are git-ignored
  50 Macroeconomic Indicators.xlsx   owner-facing DBIE workbook; intentionally stays at data top level
  india_manual.csv          owner-facing fallback/seed CSV; intentionally stays at data top level

rbi_sentinel/               RBI Sentinel package (§8): config.py, fetchers/, cleaners/, sentiment/, db/, charts/,
                            pipeline.py, live_log.py, seed_rates.py, research/tone_vs_10y_chart.py
tests/                      offline regression scripts/unittest suites (§5.6); fixtures/{soe,mospi_gva,
                            cpi,iip,nse_rotation,rbi_money_market,mospi_activity,rbi_external,nse_tri}/ preserve official parser inputs

assets/                     what the live site serves (tracked): weekly/YYYY-MM-DD/, macro/YYYY-MM/,
                            india/YYYY-MM/, rbi_sentinel/YYYY-MM/ — newest 4 editions each;
                            rbi_research/ (chart 07), analysis/ (charts saved by hand for Analysis threads,
                            never pruned), brand/ (sidebar logo), fonts/ (Dancing Script, Playfair Display,
                            used by the chart wordmark), readme_showcase/ (6 fixed-name charts for the README)
output/                     local generator output and logs/ (git-ignored)
docs/                       project_context.md tracked; other owner notes/templates ignored, not served:
                            project_reminders.md,
                            templates/ (cag_fill.xlsx, fpi_nsdl_fill, rbi_sentinel/ price files behind chart 07),
                            "Manual Data Feeding (6th and 23rd).png"

.github/workflows/          weekly.yml, macro.yml, rates.yml, india.yml, rbi_monetary_conditions.yml,
                            rbi_sentinel.yml, headlines.yml, keep_alive.yml
.github/scripts/            prune_assets.py (keeps 4 editions), rbi_should_run.py (RBI gate), keep_alive.py
.streamlit/config.toml      theme; .streamlit/secrets.toml is local only
```

Local only, never committed: `.env`, `.streamlit/secrets.toml`, `output/` and other ignored `docs/` files.
`docs/project_context.md` is retained in Git for future agents.

---

## 4. Chart index — where every chart comes from

Most published charts are PNGs named `NN_<key>.png`. The **key** (the name without its number) is what ties a
chart to its section, its caption and its "Chart insights" text; the number only sets the order within a
World or India section. Captions are the words under each chart on the site (also what the search box finds).

### 4.1 Weekly Markets — `generate_weekly.py`

All 40 are drawn inside one function, `generate_with_live_data()`, one block per chart. **To find a chart's
code, search the file for its file name** (e.g. `23_crude_oil_curve.png`): the block that draws it ends on that
line and starts at the `# ──` heading above. Most titles and subtitles come from `WEEKLY_TITLES` near the top of
the file (key = the chart key, with a `dashboard` and a `newsletter` title); six set theirs in the call that
draws them instead — the snapshot table (00), the trend lines (02, 04, 08) and the sector charts (10, 10b). Instrument ids such as `sp500` are defined in `config/settings.py` `INDICATORS`
(name, ticker, colour). Sections come from `config/weekly_settings.py`.

| File | Caption | Section | What it shows | Data |
|---|---|---|---|---|
| `00_summary_table` | (Market Snapshot table) | top of page | Latest levels and weekly changes across assets, including US IG/HY credit spreads in basis points, plus US real wage growth | Yahoo Finance + FRED (DGS2/10/30; BAMLC0A0CM; BAMLH0A0HYM2; CES0500000003 and CPIAUCSL for real wages) |
| `01_equities_weekly` | Equities Weekly | Equities | Week's % change, nine indices | Yahoo: ^GSPC ^DJI ^IXIC ^FTSE ^STOXX50E ^NSEI 000001.SS ^HSI ^N225 |
| `02_equities_trend` | Equities Trend | Equities | 12 months, indexed to 100 | Yahoo: S&P 500, FTSE 100, Euro Stoxx 50, Nifty 50, Nikkei 225 |
| `10_sector_rotation` | Sector Rotation | Equities | S&P 500 sectors, week's return | Yahoo: SPDR sector ETFs (`SECTOR_ETFS`) |
| `10a_sector_rotation_12m` | S&P 500 Sector Rotation (12 Months) | Equities | Same sectors, trailing 12-month **total** return | Yahoo (dividend-adjusted) |
| `15b_defensives_cyclicals` | Defensive vs Cyclical Sectors | Equities | XLP+XLU+XLV against XLY+XLK+XLI, rebased, 26-week mean | Yahoo |
| `17_market_breadth` | Market Breadth | Equities | RSP/SPY equal-weight vs cap-weight ratio, 20-week average | Yahoo |
| `16_risk_appetite_ratio` | Risk Appetite Ratio | Equities | SPHB/SPLV high beta vs low volatility | Yahoo |
| `07_commodities_weekly` | Commodities Weekly | Commodities | Week's % change | Yahoo: BZ=F CL=F GC=F SI=F HG=F NG=F SRUUF |
| `08_commodities_trend` | Commodities Trend | Commodities | 12 months, indexed | Yahoo: Brent, gold, silver, copper |
| `23_crude_oil_curve` | Crude Oil Curve | Commodities | WTI futures curve today and a month ago; backwardation band | Yahoo: `CL<month><yy>.NYM` contracts, up to 15 |
| `24_agri_weekly` | Agri Weekly | Commodities | Week's % change | Yahoo: ZW=F ZC=F ZS=F KC=F CC=F SB=F |
| `24a_agri_trend_12m` | Agricultural Commodities — Trailing 12 Months | Commodities | Compact six-panel view grouped into grains/oilseeds and soft commodities; each future is independently scaled and indexed to 100 at its first close | Yahoo continuous futures: ZW=F ZC=F ZS=F KC=F SB=F CC=F |
| `23d_commodity_cycle` | Commodity Cycle | Commodities | S&P GSCI deflated by US CPI since 1984, average = 100 | Yahoo ^SPGSCI + FRED CPIAUCSL |
| `23c_commodities_breadth` | Commodities Breadth | Commodities | Share of 13 futures above their 200-day average, since 2008 | Yahoo (13 futures) |
| `23b_gold_real_rates` | Gold vs Real Rates | Commodities | Gold against the 10-year TIPS yield, quarterly path | Yahoo GC=F + FRED DFII10 |
| `06_yield_curve` | Yield Curve | Rates, Inflation & Credit | US Treasury curve now, 4 and 52 weeks ago | FRED DGS1MO…DGS30 (`US_YIELD_CURVE_TENORS`) |
| `09_move_index` | MOVE Index | Rates, Inflation & Credit | Bond-market volatility | Yahoo ^MOVE |
| `13_real_yields` | Real Yields | Rates, Inflation & Credit | 5- and 10-year TIPS yields | FRED DFII5 DFII10 |
| `12_breakeven_inflation` | Breakeven Inflation | Rates, Inflation & Credit | 5- and 10-year breakevens | FRED T5YIE T10YIE |
| `11_credit_spreads` | Credit Spreads | Rates, Inflation & Credit | IG and HY option-adjusted spreads, 2 years | FRED BAMLC0A0CM BAMLH0A0HYM2 |
| `18_bond_etf_returns` | Bond ETF Returns | Rates, Inflation & Credit | Trailing 12-month total returns | Yahoo: TLT, LQD, HYG |
| `03_fx_weekly` | FX Weekly | Currencies | Ranked weekly % change, completed Friday closes | Yahoo: DXY, EUR/USD, GBP/USD, USD/INR, USD/JPY, USD/CNY, GBP/INR, USD/CAD, USD/CHF, NZD/USD |
| `04_fx_trend` | FX TTM | Currencies | Ranked trailing 12-month % change; same ten rates | Yahoo: same set as FX Weekly; `charts/weekly_fx.py`, universe in `config/weekly_settings.py` |
| `21_em_equity_weekly` | EM Equity Weekly | Emerging Markets & India | Week's % change of EM country ETFs | Yahoo: INDA MCHI EWZ EWY EWT EWW EZA |
| `20_em_fx_weekly` | EM FX Weekly | Emerging Markets & India | Week's % change vs USD | Yahoo: INR KRW IDR BRL MXN ZAR TRY |
| `10b_india_sector_rotation` | India Sector Rotation | Emerging Markets & India | NIFTY sector indices, week | NSE `allIndices` |
| `10c_india_sector_rotation_12m` | NIFTY Sector Rotation (12 Months) | Emerging Markets & India | Same, 12 months, price return | NSE `allIndices` |
| `22_india_vs_em_peers` | India vs EM Peers | Emerging Markets & India | 12 months, indexed | Yahoo: INDA, EEM, MCHI, EWY |
| `25_india_vix_vs_us` | India VIX vs US VIX | Emerging Markets & India | 12 months | Yahoo ^INDIAVIX ^VIX |
| `22b_em_stress_monitor` | EM Stress Monitor | Emerging Markets & India | EM corporate spreads against the EM dollar index | FRED BAMLEMCBPIOAS BAMLEMHBHYCRPIOAS DTWEXEMEGS |
| `22c_em_vix` | EM VIX | Emerging Markets & India | CBOE EM ETF volatility | FRED VXEEMCLS |
| `09_vix_trend` | VIX Trend | Cross-Asset Signals | VIX and 3-month VIX, 12 months | Yahoo ^VIX + FRED VXVCLS |
| `15_stock_bond_correlation` | Stock–Bond Correlation | Cross-Asset Signals | 60-day correlation of SPY and TLT returns since 2002 | Yahoo SPY TLT |
| `14_copper_gold_ratio` | Copper / Gold Ratio | Cross-Asset Signals | Copper/gold against the 10-year yield | Yahoo HG=F GC=F + FRED DGS10 |
| `19_gold_spx_ratio` | Gold / S&P 500 Ratio | Cross-Asset Signals | Gold ÷ S&P 500 | Yahoo GC=F ^GSPC |
| `19b_commodities_vs_equities` | Commodities vs Equities | Cross-Asset Signals | GSCI ÷ S&P 500 since 1984, log scale, recessions shaded | Yahoo ^SPGSCI ^GSPC + FRED USREC |
| `26_eth_btc_ratio` | ETH / BTC Ratio | Crypto | Ether priced in bitcoin | Yahoo ETH-USD BTC-USD |
| `27_btc_gold_ratio` | Bitcoin Priced in Gold | Crypto | Ounces of gold per bitcoin, weekly since 2015, log | Coin Metrics (price) + Yahoo GC=F |
| `28_btc_global_m2` | Bitcoin vs US M2 | Crypto | Bitcoin against **US** M2 (the file name says global; it is not) | Yahoo BTC-USD + FRED M2SL |
| `29_btc_mvrv` | Bitcoin MVRV Ratio | Crypto | Market value ÷ realised value since 2011 | Coin Metrics community API (CapMVRVCur, PriceUSD) |

The table at the top of the page (`00`) and the real-wage figure in it are the only Weekly items without a
"Chart insights" text, by design. Also on this page: **Macro Picture at a glance**, the HTML **Cross-Asset Market Performance Matrix**
(`market_matrix.json`, §6) and **The Week in Headlines** (`news.json`, §9).

### 4.2 World — `generate_macro.py`

One function per chart. Titles are in `MACRO_TITLES` near the top of the file. Sections are chosen in `app.py`
`page_world()` by words in the file name (§5.3).

| File | Caption | Section | Function | What it shows | Data |
|---|---|---|---|---|---|
| `10_macro_rate_cycle` | The Global Rate Cycle | top, beside the calendar | `chart_rate_cycle` | Central banks that raised (up) or cut (down) their policy rate each month since 2000, of the 38 in the BIS dataset | the World snapshot's `rate_cycle` (BIS WS_CBPOL daily; Fed, ECB, BoE, BoJ, RBI announcements after BIS's last day) |
| `22_macro_cfnai` | U.S. Economic Activity \| Above or Below Trend? | United States, beside Fed balance sheet | `chart_cfnai` → `charts.world_charts.cfnai` | Monthly CFNAI bars and the separately published CFNAIMA3 curve since January 2022, one shared index-unit axis; −0.70 reference applies only to MA3; missing months remain gaps | FRED CFNAI and CFNAIMA3 (Federal Reserve Bank of Chicago); automatic in the normal World generator |
| `23_macro_nfci` | U.S. Financial Conditions \| What Is Driving the NFCI? | United States | `data.fetchers.nfci.generate` → `charts.world_charts.nfci` | Five-year weekly diverging areas; official workbook contributions grouped once, including dual-classified HH/NFC within Leverage. Published NFCI overlaid unchanged; small source residual disclosed. Validation and source hashes archived in companion JSON. Standalone refresh: `python -m data.fetchers.nfci` | Federal Reserve Bank of Chicago; automatic in the normal World generator |
| `01_macro_inflation` | US Inflation Metrics | United States | `chart_inflation` | Each CPI category's contribution to headline CPI inflation over 12 months (stacked bars: energy, food, core goods, services ex-shelter, shelter), with headline CPI and core PCE lines and the 2% target | FRED CPIAUCNS CPIUFDNS CPIENGNS CUUR0000SACL1E CUUR0000SASLE CUUR0000SAH1 PCEPILFE; BLS December relative importance, typed yearly (`CPI_RELATIVE_IMPORTANCE`) |
| `02_macro_labour` | US Labour Market | United States | `chart_labour` | Unemployment and jobless claims in two panels, payrolls badge | FRED UNRATE ICSA PAYEMS |
| `07_macro_balance_sheet` | Federal Reserve Balance Sheet | United States | `chart_fed_balance_sheet` | Total assets | FRED WALCL |
| `16_macro_cape` | Shiller CAPE and Excess CAPE Yield | US Equity Valuations | `chart_cape` | CAPE and excess CAPE yield, two panels | Shiller `ie_data.xls` (`data/processors/valuations.py`) |
| `17_macro_equity_risk_premium` | US Equity Risk Premium | US Equity Valuations | `chart_equity_risk_premium` | Implied ERP (trailing 12 months) since 2008 | Damodaran `ERPbymonth.xlsx` |
| `18_macro_country_erp` | Equity Risk Premiums Across the G20 | Country and Supply Chain Risks | `chart_country_erp` | Mature-market premium + country risk premium, stacked | Damodaran `ctryprem*.xlsx` |
| `19_macro_regional_erp` | Equity Risk Premiums by Region | Country and Supply Chain Risks | `chart_regional_erp` | Every rated country as a dot on its region's row; GDP-weighted average | Damodaran |
| `20_macro_ratings_vs_markets` | Markets vs the Rating Agencies | Country and Supply Chain Risks | `chart_ratings_vs_markets` | CDS-implied minus rating-implied country risk, diverging bars | Damodaran |
| `21_macro_supply_chain_pressure` | Global Supply Chain Pressure Index | Country and Supply Chain Risks | `data.fetchers.supply_chain.generate` → `charts.world_charts.supply_chain` | Standard EconHub PNG chart, fixed latest ten-year window (120 calendar months), zero reference and latest-value label, full-precision observations and revisions from official workbook. Same-edition JSON and embedded snapshot; archived workbook checksum. Standalone refresh: `python -m data.fetchers.supply_chain` | Federal Reserve Bank of New York GSCPI |
| `14_macro_em_borrowing` | EM Dollar Borrowing Costs | Emerging Markets | `chart_em_borrowing` | EM corporate HY and IG yields against the 10-year Treasury | FRED BAMLEMHBHYCRPIEY BAMLEMIBHGCRPIEY DGS10 |
| `15_macro_em_dollar` | The Dollar vs EM Currencies | Emerging Markets | `chart_em_dollar` | Fed EM dollar index, the rupee and the two most extreme movers of nine EM currencies | FRED DTWEXEMEGS DEXINUS + `DEX*US` (`EM_FX_PEERS`) |
| `11_macro_oecd_cli` | OECD Composite Leading Indicators | Global Growth | `chart_oecd_cli` | 17 countries ranked by distance from 100, with each one's phase | OECD SDMX (`OECD_CLI_COUNTRIES`) |
| `12_macro_global_inflation_breadth` | Global Inflation Breadth | After scoreboard (chart title only) | `data.fetchers.world_inflation.generate` → `charts.world_charts.world_inflation.draw`; native UI: `charts.world_charts.world_inflation_dashboard` | Monthly headline and core CPI small multiples, dynamic country coverage; no interpolation; common-month three-month breadth count. Dashboard uses individual Altair charts with monthly tooltips, five columns that stack on small screens, an inline legend after the breadth summary, and independent vertical scales, reading same-edition JSON or snapshot. PNG/SVG exports retained | OECD national CPI, COICOP 1999 / 2018 |

Not charts, but on the page and built in `app.py` from `world_snapshot.json`: the **central bank strip**, the
**five-week calendar** and the **six-economy scoreboard** (§6). `chart_macro_em_vulnerability`,
`chart_bdti_branded_screenshot` and `chart_hormuz_exposure` are old functions that nothing calls; they are not
published.

### 4.3 India — `generate_india.py`

Existing chart functions live in the generator; newer reusable implementations live under `charts/`,
including the two RBI survey modules (§0.2) and `charts.india_charts.india_monetary` (§6). Titles are set in the renderers. Sections are chosen in `app.py` `page_india()` by
words in the file name (§5.3). Where the data is typed by hand, §5.4 says how to enter or correct it.

| File | Caption | Section | Function | What it shows | Data |
|---|---|---|---|---|---|
| `00_india_table` | (India Economic Snapshot) | top, beside "What changed" | `chart_table` | Latest month's key indicators | `india_macro.db` (many columns) |
| `01_india_pmi` | India PMI | Growth & Activity | `chart_pmi` | Manufacturing and services PMI | `india_mfg_pmi`, `india_svc_pmi` (typed, S&P Global) |
| `15_india_iip` | India IIP | Growth & Activity | `chart_iip` | Industrial production, % YoY | official General IIP published YoY, base 2022–23; `india_iip_monthly` |
| `06_india_inflation_bar` | India Inflation | Inflation | `chart_inflation_bar` | Headline and food CPI, % YoY | official MoSPI published headline and Food and beverages rates; `mospi_inflation.py` bridge |
| `14_india_credit_deposit` | India Credit Deposit | Monetary Conditions | `chart_credit_deposit` | Credit against deposit growth | `india_bank_credit_yoy`, `india_deposit_growth_yoy` (DBIE) |
| `19_india_money_market_corridor` | WACR Relative to the RBI Policy Rate (legacy key/caption) | Monetary Conditions | `charts.india_charts.india_monetary.wacr_spread` | Overnight call rate minus same-day repo, bps; full observed range | `data/stores/india/rbi_money_market.csv`, official RBI MMO and MPC resolutions |
| `20_india_system_liquidity` | Banking System Liquidity | Monetary Conditions | `charts.india_charts.india_monetary.liquidity` | Surplus (+) / deficit (−), outstanding RBI operations; 20-weekday average | same canonical CSV; stored RBI sign reversed for display only |
| `16_india_forex_reserves` | India Forex Reserves | External Sector | `chart_forex_reserves` / `charts.india_charts.india_external.load_forex` | Reserves, weekly | canonical `data/stores/india/rbi_wss_reserves.csv`, RBI WSS |
| `17_india_trade` | India Trade | External Sector | `chart_trade_balance` | Exports, imports, deficit | `india_exports_usd_bn`, `india_imports_usd_bn` (DBIE; verified official release supplement for missing months) |
| `03_india_fpi_monthly` | India FPI Monthly | Equity Markets | `chart_fpi_flows` | Net foreign portfolio investment per month | NSDL only: completed-month `india_fpi_net_inr_cr` (official collector, ₹ crore; manual recovery), optional current-month MTD; no RBI fallback (`fpi_series()`) |
| `04_india_institutional_flows_weekly` | Foreign and Domestic Institutional Flows | Equity Markets | `chart_institutional_flows_weekly` | Six months of Friday-ending weekly FPI/FII and DII net cash-market flows with NIFTY 50 weekly return | `data/stores/india/nse_institutional_flows/`; initial public historical ledger validated against latest NSE daily API observation; weekday NSE provisional daily collection |
| `02_india_gst` | GST Revenue Growth | Fiscal Policy & Public Finances | `chart_gst` | Latest 12 months of gross/net YoY growth, excluding cess | `data/inputs/gst/gst_monthly.csv`, exact ₹ crore; official reports archived alongside |
| `07_india_expenditure_quality` | India Expenditure Quality | Fiscal Policy & Public Finances | `chart_expenditure_quality` | Capital against revenue spending, year to date; capex Budget ÷ 12 line | `data/inputs/cag/cag_monthly_accounts.xlsx` + `data/inputs/cag/cag_manual_accounts.csv` |
| `09_india_deficit_financing` | India Deficit Financing | Fiscal Policy & Public Finances | `chart_deficit_financing` | How the deficit is financed | `cag_manual_accounts.csv`, `fin_*` columns |
| `08_india_interest_revenue` | How Much Revenue Goes to Interest? | Fiscal Policy & Public Finances | `india_fiscal_interest.generate` | Annual actuals, provisional and BE; current-year cumulative interest/revenue | `data/inputs/fiscal_interest/annual.csv` + fiscal CSV interest, net taxes and non-tax revenue |

| `20_india_gross_fixed_capital_formation` | India Investment Rate | Growth & Activity | `chart_investment_rate` | Gross fixed capital formation as % of GDP | saved GMD CSV + JSON provenance |
| `22_india_gva_contributions` | Real GVA contributions | Growth & Activity | `chart_gva_contributions` | Primary, secondary and tertiary contributions to real growth | official MoSPI constant-price GVA, base 2022–23 |
| `21_india_risk_appetite` | India VIX and Realized Volatility Dynamics | Equity Markets | `chart_options_risk_premium` | India VIX vs trailing 30-calendar-day annualized NIFTY 50 realized volatility, shaded green when implied exceeds realized and red when realized exceeds implied; trailing 252-session drawdown below | verified `data/stores/india/nse_options_risk_premium/` and `data/stores/india/nse_indices/` |
| `22_india_sector_valuations` | NIFTY Sector Valuations | Equity Markets | `chart_sector_valuations` | Current sector multiples against validated history | `data/stores/india/nse_valuations/` |
| `23_india_sector_rotation_12m_benchmark` | NIFTY Sector Rotation | Equity Markets | `chart_sector_rotation_12m` | Trailing-year price returns with NIFTY 50 benchmark | official NSE snapshot; PNG + JSON sidecar |
| `24_india_cpi_contributions` | What’s Driving Indian Inflation | Inflation | `charts.india_charts.india_cpi_contributions.generate` | Six buckets contributing to headline inflation | independent verified CPI 2024 store; PNG + JSON sidecar |

| `25_india_inflation_expectations` | Inflation Expectations - India | Inflation | `charts.india_charts.india_inflation_surveys.generate` | Median perceived current inflation vs 3M/1Y expectations across three surveys | discovered official IESH workbook; PNG + JSON |
| `26_india_household_price_categories` | What Households Think Will Get More Expensive | Inflation | `charts.india_charts.india_inflation_surveys.generate` | Five category price-increase shares, 3M vs 1Y | same discovered IESH workbook; PNG + JSON |
| `27b_india_discretionary_spending_sentiment` | Discretionary Spending Sentiment — India | Consumer Confidence | `charts.india_charts.india_consumer_surveys.generate` | Table 8 non-essential spending balances, Current/1Y, Urban/Rural panels; common full history | discovered consumer workbooks; PNG + JSON |
| `27_india_consumer_confidence_urban_rural` | India Consumer Confidence — Urban vs Rural | Consumer Confidence | `charts.india_charts.india_consumer_surveys.generate` | CSI and FEI, common Urban/Rural history | discovered official consumer workbooks; PNG + JSON |
| `28_india_consumer_confidence_urban_components` | India Consumer Confidence — Urban Components | Consumer Confidence | `charts.india_charts.india_consumer_surveys.generate` | Five-row table, Current/1Y groups, previous/latest/Δ | discovered Urban workbook; PNG + JSON |
| `29_india_consumer_confidence_rural_components` | India Consumer Confidence — Rural Components | Consumer Confidence | `charts.india_charts.india_consumer_surveys.generate` | Five-row table, Current/1Y groups, previous/latest/Δ | discovered Rural workbook; PNG + JSON |

Additional artifacts use explicit renderers rather than ordinary PNG routing:

| Artifact | Page placement | Implementation / source |
|---|---|---|
| `india_iip_industry_heatmap.json` | Growth & Activity, below PMI/IIP | `charts.india_charts.india_mospi_activity`; 23 manufacturing industries, latest 12 months |
| `15b_india_urban_youth_unemployment.png` | Growth & Activity | same module; official monthly Urban/Persons CWS, ages 15–29 |
| `06b_india_cpi_items_increases/declines.png` + `06b_india_cpi_items.json` | Inflation, below headline/contributions | `charts.india_charts.india_cpi_items`, `app._render_cpi_items`; separate official item store |
| `30_india_reer.png` | External Sector, when valid history exists | `charts.india_charts.india_external`; official 40-currency CPI-based REER, 2015–16 = 100 |
| `31_india_external_vulnerability.png` | External Sector | same module; current-account/GDP and short-term debt/reserves, official RBI/DEA |

Money supply, promoter-holdings and standalone real-policy-rate charts are retired; the loader filters leftover images.

Also on the page: RBI's **State of the Economy** briefing and "What changed since last month" (`soe.json`,
§6), both quoted from RBI, never written by the pipeline.

### 4.4 RBI Sentinel — `rbi_sentinel/charts/`

| File | Module | What it shows | Data |
|---|---|---|---|
| `01_rbi_stance_meter` | `stance_meter.py` | Gauge of the latest meeting's composite tone (top of page) | `data/stores/rbi_sentinel/rbi_sentinel.db` |
| `02_rbi_sentiment_trajectory` | `sentiment_trajectory.py` | Tone over time, rate decisions in a strip below | same |
| `03_rbi_resolution_vs_minutes` | `doc_comparison.py` | Resolution against Minutes tone, recent cycles | same |
| `04_rbi_subdimension_radar` | `subdimension_radar.py` | Five sub-dimensions, current against previous meeting | same |
| `05_rbi_rate_and_sentiment` | `rate_and_sentiment.py` | Repo rate and tone through the policy cycle | same |
| `assets/rbi_research/07_rbi_tone_vs_10y` | `rbi_sentinel/research/tone_vs_10y_chart.py` | Change in Resolution tone against the decision-day 10-year G-sec move | price files in `docs/templates/rbi_sentinel/`; drawn by hand, not by the pipeline |

Each module has a `generate(...)` function called from `run_generate_charts()` in `rbi_sentinel/pipeline.py`.

### 4.5 Analysis page — no charts of its own

**Signal or noise** is HTML drawn from `signals.json` (52 markets' weekly moves against their typical week;
series and thresholds in `config/signals_settings.py`, arithmetic in `data/processors/signals.py`). **What I'm watching**
shows the site's own charts by key plus images saved in `assets/analysis/`, all listed in `config/analysis.py`.
**From the newsletter** reads the Substack archive when the page opens. Details §6; editing §5.10.

---

## 5. How to — the common changes, step by step

### 5.1 Change how a chart looks (title, series, time range, colours)

1. Find the chart in §4: its file, and the function (World, India, RBI) or search string (Weekly) that draws it.
2. Ask the owner to paste that code. Change only what was asked.
3. Where each thing lives:
   - **Title and subtitle** (the words inside the image): Weekly `WEEKLY_TITLES["<key>"]["dashboard"]` (also
     `["newsletter"]`, the Substack wording — keep the `# ── EDIT for each Substack issue ──` markers), or the
     `title=` in the drawing call for the six listed in §4.1; World `MACRO_TITLES`; India and RBI inside the
     function or module.
   - **Which markets appear**: the list of ids in the block (e.g. `eq_ids = ["sp500", "dow", …]`); a new id
     needs an entry in `config/settings.py` `INDICATORS` (name, ticker, colour key). World series are in
     `config/macro_settings.py` `MACRO_INDICATORS`.
   - **Time range**: the fetch call (`fred_fetcher.fetch_series("…", period_years=2)`, Yahoo `period="1y"`,
     `get_trend()` = 12 months), or a slice after it.
   - **Colours, fonts, sizes**: from `EconStyle` (§7) — `REGION_COLORS`, `LINE_*`, `POSITIVE`/`NEGATIVE`,
     `create_figure(size="wide" | "standard" | "compact")`. Never hard-code a font or a DPI.
   - **Frame**: every chart keeps `add_top_rule`, `set_title` (title + subtitle), `add_source` (source line and
     the wordmark credit) and is saved with `EconStyle.save_chart` — never `plt.savefig`.
4. The owner's taste, learned the hard way: lines about 2.5pt with bold end labels in the line's colour (as on
   Weekly); no second y-axis on new or redesigned charts; plot the difference itself rather than two marks to
   subtract; no repeated dumbbell/barbell charts; captions in normal case; Inter for body text. When proposing a
   restyle, show two or three versions drawn at real size — that is what works with this owner.
5. Run the page's generator locally and open the new PNG (§5.6). Run the tests.
6. Publish: push the code, **then** run that page's workflow on `main` (§5.7). Until the workflow redraws the
   chart, the live site keeps the old picture.

**The shapes to expect when the owner pastes code.** Title dictionaries:

```python
WEEKLY_TITLES = {                     # generate_weekly.py; MACRO_TITLES in generate_macro.py is the same shape
    "equities_weekly": {              # MACRO_TITLES keys name the subject ("inflation"), not always the chart key
        "dashboard":  ("Global Equities", "Weekly percentage change across major indices  ·  {date}"),
        "newsletter": ("…", "…"),     # under a "# ── EDIT for each Substack issue ──" marker
    },
}
```

Every chart block ends the same way:

```python
fig, ax = EconStyle.create_figure(size="wide")          # "standard" or "compact" for smaller charts
ax.plot(dates, values, color=EconStyle.LINE_BLUE, linewidth=2.5)
_t, _s = WEEKLY_TITLES["<key>"][mode]                    # or a literal title and subtitle
EconStyle.set_title(ax, _t, _s)
EconStyle.add_top_rule(ax)
fig.tight_layout(rect=[0.02, 0.04, 0.98, 0.96])
EconStyle.add_source(fig, "FRED")                        # source line + the wordmark credit
EconStyle.save_chart(fig, output_dir / "NN_<key>.png")
```

Data comes from the project's fetchers: `fred_fetcher.fetch_series("DGS10", period_years=2)` and
`yf_fetcher.get_close_series("^GSPC", period="1y")` return pandas Series indexed by date;
`yf_fetcher.weekly_change(ticker)` gives the week's move. Weekly blocks are wrapped in `try/except` that prints
`⚠ … failed`, so one broken source skips one chart rather than the run.

### 5.2 Change a caption or a chart's "Chart insights" text

- **Caption** (the words under the chart, and what search finds): `clean_title()` in `charts/loader.py` builds
  it from the file name; `_ACRONYMS` fixes capitals (GDP, BTC, NIFTY), `_TITLE_OVERRIDES["<key>"]` sets a caption
  outright. Live a few minutes after a push; no workflow, no reboot.
- **"Chart insights"** (the toggle under a chart): `CHART_INSIGHTS["<key>"]` in `config/insights.py` — Markdown,
  about two paragraphs, analyst tone, plain English, no "we" (it is one person's project). Live after a push.
- The title *inside* the picture is part of the image: §5.1.

### 5.3 Move, add or remove a chart

- **Weekly: which section** — `config/weekly_settings.py` `WEEKLY_SECTIONS`, a list of keys per section in page
  order. Every chart must appear exactly once (`tests/test_weekly_sections.py` checks); an unlisted chart shows
  under "Other". Live after a push.
- **World and India: which section** — decided in `app.py` (`page_world()`, `page_india()`) by words in the file
  name, first match wins, in this order:
  - World: `rate_cycle` (top) → United States (`inflation`, `labour`, `balance_sheet`) → US Equity Valuations
    (`macro_cape`, `equity_risk_premium`) → Country and Supply Chain Risks (`country_erp`, `regional_erp`, `ratings_vs_markets`, `supply_chain_pressure`) →
    Emerging Markets (`macro_em_`) → Global Growth (`oecd_cli`) → Other.
  - India: snapshot at top → **Growth & Activity** (PMI, IIP, investment rate, GVA; explicit order)
    → **Inflation** (headline/food CPI, contributions, item panels, inflation surveys)
    → **Monetary Conditions** (WACR, liquidity, credit/deposits)
    → **External Sector** (vulnerability, reserves, REER, trade) → **Public Finances**
    → **Equity Markets** (FPI, risk appetite, valuations, rotation) → **Consumer Confidence**
    → Supporting Indicators. Read `page_india()` for exact membership and order.
  - So a file name decides where a new chart lands. Changing these lists is an `app.py` change (needs a reboot).
  - India explicitly pairs growth/inflation/consumer rows and orders monetary/external charts; equity uses loader order.
- **Add a chart**:
  1. Write a block (Weekly) or `chart_*` function (World, India) that saves `NN_<key>.png` with `EconStyle.save_chart`.
     World and India functions must also be called from the page's main routine.
  2. Give it a title in `WEEKLY_TITLES` / `MACRO_TITLES` (both `dashboard` and `newsletter`).
  3. Place it: a `WEEKLY_SECTIONS` entry for Weekly; for World or India, a file name that matches the right keyword.
  4. Add a `CHART_INSIGHTS` entry, and a `_TITLE_OVERRIDES` caption if the file name reads badly.
  5. Run the generator locally, look at the chart, run the tests, publish (§5.6–5.7).
- **Remove a chart**: delete its block or function (and its call) and its `WEEKLY_SECTIONS` entry. The
  generators empty their output folder before each run, so a removed chart does not linger.
- **Link to one chart**: `/<page>?chart=<key-with-hyphens>` scrolls to it, e.g. `/?chart=crude-oil-curve`.

### 5.4 Enter or correct a data point

**Never type over a number the pipeline fetched** — fix the source, the mapping or the calculation instead.
Hand-entered figures and the separate official source stores are listed below. Run the commands from the project folder; add `--dry-run` to
preview any `set`.

| Page | Figure | How to enter or correct it | Stored in |
|---|---|---|---|
| Weekly Markets | any | Nothing is stored: every number is fetched fresh each run (Yahoo, FRED, NSE, Coin Metrics). A wrong number means a wrong ticker or series (`config/settings.py`) or a wrong calculation (the chart's block). | — |
| World | Manufacturing PMI (US, euro area, UK, Japan, China), China unemployment, China 10-year | `PYTHONPATH=. .venv/bin/python -m data.processors.world_manual_entry set 2026-08 --country US --pmi 52.4` (`--unemployment` and `--ten-year` China only; Japan CPI now uses OECD automatically). Running `set` again for the same month overwrites. `… status` lists what is missing. | `data/stores/world/world_manual.csv` |
| World | everything else | Automatic, with freshness limits (`config/world_settings.py`); no overrides by design. A stale source fails the run with a message naming it. | — |
| India | PMIs, GST, core CPI, unemployment; FPI (NSDL) manual recovery only; headline/food CPI and IIP have guarded manual fallbacks | `PYTHONPATH=. .venv/bin/python -m data.processors.india_manual_entry set 2026-08 --gst 2.04 --core-cpi 3.8` — flags `--mfg-pmi --svc-pmi --gst --cpi --core-cpi --food-cpi --unemployment --iip --fpi`. Units: PMI index; GST ₹ **lakh crore** (2.04, never 204000); CPI/IIP % YoY; unemployment %; FPI ₹ **crore**. Range-checked; prints before → after; setting a month again corrects it. `… status` shows 12 months, `… show 2026-08` one. Composite PMI is calculated — never enter it. | `data/stores/india/india_macro.db`, table `india_monthly` |
| India | DBIE bank credit, deposits, M3, exports/imports and legacy reserve/RBI portfolio rows (published reserves/FPI use separate sources) | Download RBI's DBIE workbook, save it over `data/50 Macroeconomic Indicators.xlsx` (same name), then `PYTHONPATH=. .venv/bin/python data/fetchers/india_fetcher.py --dry-run` and `… --append` (updates the months present; other columns untouched). A wrong figure is corrected by RBI's next workbook, not by hand. | `india_monthly`, `india_weekly` |
| India | fiscal: revenue spending, capex, fiscal deficit, interest, subsidies, Budget (BE) rows, deficit financing | One row per month in `data/inputs/cag/cag_manual_accounts.csv`, **year-to-date ₹ crore**, rules in the file's header comment (the financing rows must add up, to within ₹1 crore). A row in `data/inputs/cag/cag_monthly_accounts.xlsx` for the same month wins, except the `fin_*` columns. Checked by `tests/test_cag_manual.py` and by `generate_india.py`, which stops on a bad figure. | the CSV / workbook |
| India | official activity, CPI items and RBI external stores | Separate collector commands and contracts in §6; no manual replacement of official observations. | canonical CSVs / source archives |
| India | State of the Economy briefing | Automatic from RBI's Bulletin (`generate_soe.py`); never typed. | `soe.json` |
| RBI Sentinel | 10-year G-sec close on a decision day (live test) | Add one line: `2026-10-07,<previous day close>,<decision day close>,Investing.com` | `data/stores/rbi_sentinel/rbi_live_market.csv` |
| RBI Sentinel | a repo-rate decision recorded wrongly | Correct `RATE_CHANGES` in `rbi_sentinel/seed_rates.py` (`(date, new_rate, action, change_bps)`), then `python -m rbi_sentinel.seed_rates` | `data/stores/rbi_sentinel/rbi_sentinel.db` |
| RBI Sentinel | tone scores | Never edited by hand; rescoring costs money (§8). | `data/stores/rbi_sentinel/rbi_sentinel.db` |

India's `india_monthly` table has one row per month (`month` = `YYYY-MM`) with the columns `india_mfg_pmi,
india_svc_pmi, india_composite_pmi, india_gst_revenue, india_unemployment, india_cpi_yoy, india_core_cpi_yoy,
india_food_cpi_yoy, india_bank_credit_yoy, india_deposit_growth_yoy, india_fpi_flows, india_iip_yoy,
india_m3_yoy, india_exports_usd_bn, india_imports_usd_bn, india_trade_deficit_usd_bn, india_fpi_net_inr_cr,
source_flags, fetched_at`; `india_weekly` has `week_ending, forex_reserves_usd_bn, forex_reserves_wow_chg,
fpi_net_flows_usd_bn, fetched_at`. Release dates and source links for all of the above: `project_reminders.md`.

**Then publish:** commit the changed data file, push, and run the page's workflow (India Dashboard Generator
has a `skip_fetch` option for initial India/activity refreshes, not every independent updater; World Generator redraws everything). §5.7.

### 5.5 Change words on the site

| Words | Where | Live after a push? |
|---|---|---|
| Weekly macro-card titles/commentary/badges | `app.py`: `_eh_front_page`, `_eh_world_answer`, `_eh_front_india`, `_eh_front_stance`; detailed India answers remain separate | needs a reboot |
| Page titles and standfirsts (Weekly, World, India, RBI) | `app.py`, each `page_*()` calls `_page_header_html(title, standfirst, …)` | needs a reboot |
| Masthead, tab row, sidebar | `app.py` | needs a reboot |
| About page, footer links and lines | `config/resources.py` | yes |
| Analysis page: title, standfirst, threads, their charts, pinned essays | `config/analysis.py` + images in `assets/analysis/` (§5.10) | yes |
| Chart captions / "Chart insights" | §5.2 | yes |
| Headline feeds, themes and filters | `config/news_settings.py` | how they are shown: yes; which headlines: from the next Weekly run |

A `$` in text shown through `st.markdown` must go through `_esc()` in `app.py` (Streamlit reads `$…$` as maths).

### 5.6 Run and check it locally

```bash
.venv/bin/streamlit run app.py                                  # the site at http://localhost:8501
PYTHONPATH=. .venv/bin/python generate_weekly.py --preview      # Weekly → output/weekly/<date>/ (lower DPI)
PYTHONPATH=. .venv/bin/python generate_macro.py --preview       # World → output/macro/<month>/
PYTHONPATH=. .venv/bin/python generate_india.py --mode dashboard  # India → output/india/<month>/
PYTHONPATH=. .venv/bin/python generate_rbi_sentinel.py --charts-only  # RBI charts from the database, no API calls
PYTHONPATH=. .venv/bin/python generate_signals.py               # the Analysis board, into the newest weekly edition
for f in tests/test_*.py; do PYTHONPATH=. .venv/bin/python "$f" > /dev/null || echo "FAILED: $f"; done
```

- Weekly, World and the signals board need `FRED_API_KEY` in `.env`. Normal generators write to `output/`
  (the signals board into the newest `output/weekly/` edition). The targeted monetary command in §6 instead
  replaces two local `assets/india/` PNGs; it does not commit or push. Use `--assets` with a temporary asset root
  containing an existing `india/YYYY-MM/` folder for a disposable preview.
- On localhost the newest folder wins across `output/` and `assets/`, so after a local run the local site shows
  the local charts; the live site only ever shows committed `assets/`.
- Tests (run each `tests/test_*.py` script; unittest discovery alone misses plain-function suites): `test_weekly_sections` (every Weekly chart placed once), `test_units`
  (1,000× unit slips), `test_world`, `test_valuations`, `test_cag_manual`, `test_soe`,
  `test_news`, `test_signals`, `test_analysis` (also checks `config/analysis.py`), `test_rbi_rate_decisions`,
  `test_rbi_charts_current` (RBI charts drawn from the current database).
- For page layout changes, screenshot desktop and phone widths before calling it done.

### 5.7 Publish

1. **Git**: commit and push to `main` (structural work: a branch first, then merge). The owner approves each
   commit, merge and push. From the project folder:
   ```bash
   git pull                                     # FIRST, before changing anything: the workflows commit to main too
   # … make the change, run the checks (§5.6) …
   git status                                   # what has changed
   git add data/stores/india/india_macro.db                  # the files you mean to publish, by name
   git commit -m "data: GST for Aug 2026 corrected"
   git push
   ```
   If the push is refused because a workflow pushed in the meantime: `git pull --rebase`, then `git push`. If
   that reports a conflict in a database file (`data/stores/india/india_macro.db`, `data/stores/rbi_sentinel/rbi_sentinel.db`), don't try to merge
   it: run `git rebase --abort` (which puts everything back as it was) and ask for help — the figures need
   entering again on top of the newer database.
2. **What shows up when:**

| You changed | The live site shows it after |
|---|---|
| A generator, `charts/style.py`, `charts/templates/`, or a data file (`india_macro.db`, `world_manual.csv`, the CAG CSV/workbook) | the push **and** the page's workflow run — Actions → the workflow → **Run workflow** → `main` — or the Saturday run |
| `config/insights.py`, `config/resources.py`, `config/analysis.py`, `config/world_settings.py`, `config/weekly_settings.py`, `config/news_settings.py`, `config/soe_settings.py`, `config/signals_settings.py`, `charts/loader.py` captions, images in `assets/analysis/` | the push alone (Cloud pulls within minutes; these are re-read when they change) |
| `app.py`, or any other Python module | the push **and** Streamlit Cloud → Manage app → **Reboot** |

3. **Workflows** (Actions tab): Weekly Markets Generator, World Generator, India Dashboard Generator, RBI
   Monetary Conditions Daily (deployment pending), RBI Sentinel, Headline Collector, Keep Streamlit App Alive. Start them with **Run workflow**, never **Re-run** on an old run: a
   re-run reuses the commit it first ran on, and its final push is refused once `main` has moved on (the World
   run of 21 Sep 2026 failed twice this way). Don't start two chart workflows at once — the second one's push
   can be refused for the same reason.
4. Check the live page after a few minutes. New charts under old captions, or new words in an old layout, mean
   the app needs a reboot.

### 5.7.1 Publishing the directory migration — proposed rollout

The 9 Oct reorganization is complete locally. The owner authorized publication of the complete migration;
confirm the current published revision from Git history and GitHub Actions before declaring live verification.
No workflow runs are initiated as part of the migration push. The owner decides which optional
artifacts to keep; the working tree also includes chart/data/features predating the directory migration.

1. **Review the complete change set.** Include `data/paths.py`, `data/processors/`, `charts/india_charts/`,
   their updated consumers, required source inputs/stores, workflow updates, `.gitignore`, `.gitattributes`,
   tests/fixtures and documentation. Include removals of the old module/data locations and the retired
   `site/`/`pages.yml`. A long deletion/addition list mostly represents moves. Git can recognize many renames
   after both sides are staged; review the staged diff before committing. Avoid publishing new paths without
   the files they point to, or publishing moved files without their updated readers.
2. **Publish the coherent migration together.** Use a branch/PR and the owner's commit/push/merge approval
   process. Streamlit serves `main`; a push to a feature branch alone does not update the live dashboard.
   Keep the current published `assets/` needed by the dashboard available throughout the migration.
3. **Check the app after the migration reaches `main`.** Reboot Streamlit if it still runs old imported modules;
   verify Weekly, World, India, RBI and Analysis pages load the existing published editions. A directory move
   does not itself require regenerating every chart. The existing PNG/JSON asset locations are unchanged.
4. **Validate affected pipelines deliberately, one at a time.** Start a fresh workflow on the latest `main`,
   wait for it to finish and inspect its logs/live artifacts before starting the next writer. The proposed
   order is India → World → Weekly; World uses the India store, and Weekly commentary reuses saved snapshots.
   Then check the targeted daily monetary job. `skip_fetch=true` in India is available for a reduced refresh,
   but it still permits independent RBI/NSE/CPI refreshes and is not a completely offline migration check.
   Optional source failures can coexist with a green job; inspect omissions and warnings as well as job status.

Every workflow does not need an immediate manual run:

| Workflow | How it relates to migration verification |
|---|---|
| India Dashboard Generator | Main India generation, relocated inputs/stores and publication; primary check |
| World Generator | Relocated World inputs/ledgers, shared India reads and World publication |
| Weekly Markets Generator | Moved news/signals/matrix processors and Weekly publication |
| RBI Monetary Conditions Daily | Targeted collector/render/publication paths; unchanged source data is a successful no-op, so it may not render during a manual check |
| Central Bank Rates | Separate between-edition World refresh and PBoC ledger publication; optional additional check or observe its next scheduled run |
| RBI Sentinel | Relocated DB/cache/log paths; check its next routine run or deliberately trigger it. It can use the paid Anthropic scoring API and create/update an input-request issue, so do not run it merely to redraw charts |
| Headline Collector | Moved news module through `generate_news.py`; can be checked manually or at its next scheduled collection |
| Keep Streamlit App Alive | Browser availability check; no relocated data store to regenerate |
| Link Preview Page | Retired with `site/`; there is no replacement Pages workflow to run |

### 5.7.2 What belongs in GitHub — discussion, not a new tracking decision

The owner asked to discuss possible exclusions before changing policy. Do not expand `.gitignore`, remove
tracked material, stage, commit or push based on this section alone. Existing ignore rules remain in force.

| Category | Role and publication implications |
|---|---|
| Python modules, configuration, workflows, path registry, Git rules and tests | Required to publish the implementation coherently; workflow tests also need their referenced fixtures |
| `data/stores/` canonical DB/CSV/JSON and source archives | Used by deployed readers and source validation; local availability is insufficient for a fresh CI checkout or Streamlit deployment |
| `data/inputs/cag/`, `data/inputs/rbi/` and owner-facing DBIE/manual files | Active offline inputs. Keeping DBIE/manual files at the top of `data/` is a location preference, not an instruction to exclude them from Git |
| `assets/` published charts, edition JSON, branding and fonts | Deployed app content. Generated files here are intentional deployment artifacts, unlike local `output/` |
| `data/cache/`, `output/`, `.venv/`, Python/test caches, `.env`, local secrets and SQLite WAL/SHM files | Already excluded under current rules; not part of the publishable migration |
| `data/inputs/nse/NIFTY 50/` and `NIFTY Small Cap 250/` | Local bootstrap exports already excluded; existing published NSE stores do not require republishing those seed inputs |
| NSE diagnostic `runs/` and `start_investigation.json` | Already ignored at the new locations. One `start_investigation.json` was previously tracked at the old location; its old deletion/new exclusion needs an explicit owner decision during staged review |
| Optional input reference workbooks and future audit reports | Possible candidates for further exclusions only after checking runtime, tests, reproducibility and the owner's desired archive. No new exclusions were decided |

Do not blanket-ignore `data/stores/`, `*.db`, `*.csv`, JSON, raw sources or all generated files. CPI/GVA/IIP/NSE
and MoSPI stores include retained evidence and manifests their loaders check; stripping these can break
validation even when the normalized table still exists. Some stores can be generated again, but that is not
the same as having them available offline on the first deployment. An external archive or reduced retention
policy would be a separate design and migration, not just an ignore rule.

Ignoring a file does not untrack an already committed copy. Review optional exclusions and deletion records
with the owner first. The large pending diff also contains prior feature/data/chart work, so do not assume
every untracked file is either disposable or part of this directory-only change.

### 5.8 Undo

- A commit: `git revert <hash>` then push. A merge: `git revert -m 1 <merge hash>` then push.
- Charts: each page keeps its newest 4 editions in `assets/`; anything older is in git history.
- The last big merge (Analysis page, footer, smaller India and RBI hero charts, 21 Sep 2026) is `3660491`.

### 5.9 When a workflow run is red

| Where it failed | Usual cause | What to do |
|---|---|---|
| Any workflow, step *Commit and push charts* | another workflow pushed to `main` first | Run workflow again (not Re-run) |
| Weekly, a chart missing but the run green | that chart's block failed; the log shows `⚠ … failed` and the rest carried on | read the warning; usually a ticker Yahoo stopped serving |
| Weekly, *Rank the week's unusual moves* | over a quarter of the 52 series could not be read | nothing is published for the board that week; the charts are fine |
| World, *Generate World charts and snapshot* | a source is stale or failed: the log ends `FINISHED WITH PROBLEMS`, one line per source | nothing is published until it is fixed, by design; a renamed/discontinued series needs a replacement |
| India, source update steps | RBI/NSE/MoSPI blocked or changed | independent charts still render; failed optional sources gate their charts and remove stale artifacts; inspect source status/logs |
| RBI Monetary Conditions Daily, refresh/validation | bad or empty RBI response, invalid canonical observations, or latest data older than 7 days | prior canonical CSV and live charts are preserved; inspect RBI availability and source/schema errors; unchanged data is a successful no-op |
| RBI Monetary Conditions Daily, rendering/publication | chart render, asset replacement or Git conflict failed | no automated commit on render failure; prior live PNGs preserved; resolve source/code or rebase conflicts explicitly, never force-push |
| RBI Sentinel | see §8 | |
| Any, "FRED_API_KEY is not set" | the secret expired or was removed | re-add it in GitHub → Settings → Secrets; there is no fallback by design |

### 5.10 The Analysis page's hand-written parts

Everything is in `config/analysis.py` (its docstring lists every field) plus images in `assets/analysis/`.
Order in the file is order on the page.

```python
TITLE = "Connecting the Dots"
DEK = "…"                                           # the line under the title
PINNED = ["iran-war-is-more-than-just-oil", …]      # essays by the end of their Substack address, in order
NEW_FOR_DAYS = 30                                   # a new post leads the shelf, marked New, this long
WATCHING = [
    {
        "theme": "The Iran war, beyond oil",        # the thread's heading
        "why": "…",                                 # one or two sentences, the owner's own words
        "charts": [
            {"dashboard": "crude_oil_curve", "note": "…"},          # one of this site's charts, by key (§4)
            {"image": "analysis/eia_brent_2q26.png",                 # a saved chart, in assets/analysis/
             "title": "…", "source": "U.S. EIA", "url": "https://…",
             "date": "2026-07-15", "note": "…"},
        ],
    },
]
```

Replace a saved chart: put the new PNG in `assets/analysis/` (lower case, no spaces, e.g.
`eia_brent_2026-10.png`), change that entry's `image`, `title`, `source`, `url`, `date` and `note`, and delete the
old file. Then `PYTHONPATH=. .venv/bin/python tests/test_analysis.py` (must end "0 failed": it catches a missing
image, a misspelt field, a bad date or link, a missing comma), look at `/analysis` locally, commit, push. No
workflow and no reboot: the page updates a few minutes after the push. A slip that reaches the live site stops
only this page, with a note naming the line.

---

## 6. The pages in detail

The current state of each page, with the reasons behind it. The chart-by-chart list is §4.

### Weekly Markets — `generate_weekly.py`
- **Data:** yfinance + FRED + NSE `allIndices` + Coin Metrics community API (free, no key), fetched fresh every
  run (`--preview` for low DPI). There is no mock mode:
  a missing `FRED_API_KEY` or data source fails the run.
- **Charts (latest set):** summary table; global equities; FX; US yield curve; commodities;
  VIX; MOVE index; S&P sector rotation and NIFTY sector rotation (each this week and trailing 12 months, side by
  side; NIFTY's are price returns); credit spreads; breakevens;
  real yields; copper/gold; stock-bond correlation (since 2002); defensives/cyclicals; high-beta/low-vol; breadth;
  bond ETFs; gold/SPX; commodities vs equities (since 1984);
  EM FX, EM equities, India vs EM peers, EM stress monitor, EM VIX; crude futures curve, gold vs real rates,
  long commodity cycle (since 1984), commodity breadth (since 2008); agri;
  India VIX vs US; ETH/BTC, BTC/gold, BTC vs global M2, BTC MVRV
- **Titles:** `WEEKLY_TITLES` holds a `dashboard` and a `newsletter` title per chart.
  CI uses `--mode dashboard`. Newsletter strings are marked `# ── EDIT for each Substack issue ──`.

#### Weekly macro commentary and market matrix — local implementation, 9 Oct 2026

The six **Macro Picture at a glance** titles, in order:
1. Are global markets risk-on or risk-off?
2. Is global growth strengthening or slowing?
3. Are global inflation pressures building or easing?
4. How is India’s economic activity trending?
5. Are India’s inflation pressures broadening or cooling?
6. How hawkish is the RBI?

`_eh_front_page` reuses same-edition `signals.json`, `world_snapshot.json`, `_eh_india_observations`
and `_eh_brief`. Hero bodies lead with interpretation and support it with 2–3 available observations,
normally in two sentences. Definitions and calculation prose belong in Insights/methodology notes.
The India inflation card replaces the former monetary-conditions card; its link targets India inflation.
The global inflation card links directly to `/world#global-inflation-breadth`.
Detailed India answers are separate and were not rewritten by this hero-copy change.

Risk requires at least three existing equity/HY-spread/VIX signals, including HY and VIX: aligned signs
produce Risk-on/Risk-off, otherwise Mixed. Missing required inputs produce Awaiting data. Global growth/
inflation use US, euro area and China levels and prior-month changes; all three levels are required and at
least two changes must corroborate unanimously for Strengthening/Slowing or Building/Easing; a flat or
conflicting reading is Mixed. India activity requires same-month manufacturing/services PMI: both above
50 gives Expanding, both below gives Slowing, otherwise Mixed; conflicting IIP direction gives Mixed.
India inflation uses latest-month headline/core/food CPI and consecutive-month comparisons: at least two
rising/falling measures give Broadening/Cooling only when all available comparable directions agree.
This is trend corroboration, not an item diffusion or above-target-basket measure. Sentinel keeps its
existing ±0.05 tone thresholds and displays current/stored previous score, prior meeting month, repo
change/rate and stated stance. Missing evidence is never fabricated. Card CSS/HTML remain unchanged;
copy changes affected intrinsic row heights (known issue 16).

The **Cross-Asset Market Performance Matrix** is HTML, not a new PNG. `generate_market_matrix.py`
writes schema-v2 `market_matrix.json` into an existing Weekly chart edition; `--out` can select it.
`config.market_matrix` defines the universe; `data.processors.market_matrix` calculates observed returns, drawdown,
52-week sparklines and completed month-end distance from the 10-month average. Sources are explicitly
labelled: dividend-adjusted investable proxies, official NSE Nifty 50 gross TRI where available, and
underlying price returns for non-income assets. Do not substitute price/NTR data for official TRI or
spot prices for rolling commodity-futures investor returns. Horizons use actual dated anchors; 3Y/5Y
are annualised. Instrument currency/methodology are recorded; no silent currency conversion.

Source failures are listed under `left_out`; more than 20% missing fails the build. Stale inputs are
rejected (over three business days for markets, two calendar days for crypto); no stale-cache fallback
or interpolation. A failed rerun removes its old JSON. The Weekly workflow requires matrix generation
and copies its JSON with the edition; the app validates schema/date/provenance and never borrows another
edition's matrix. NSE retrieval audits stay under the local edition's `market_matrix_sources/nse_tri`.
Tests: `test_market_matrix.py`, `test_yfinance_market_matrix.py`, `test_nse_tri.py`.

### World — `generate_macro.py` (page "World", title "The World Economy")
Replaced Macro Pulse on 15 Sep 2026. Standfirst (rewritten 16 Sep 2026, the old one named charts that no longer exist
and framed the page around India): *Central banks, growth and inflation, equity valuations and country risk across the
world's major economies.*

**Page order:** header → central bank strip → global rate cycle chart + five-week calendar → six-economy scoreboard →
United States (inflation, labour, Fed balance sheet centred alone) → US Equity Valuations (Shiller CAPE
and excess CAPE yield, Damodaran implied ERP) → Country Risk (G20 premiums and regional premiums side by side,
ratings vs markets centred) → Emerging Markets (EM dollar borrowing costs, dollar vs EM currencies and
the rupee) → Global Growth (the ranked OECD CLI chart, drawn wider than a grid cell by `_render_wide`).

**Outputs** (`output/macro/YYYY-MM/`, copied to `assets/`): `world_snapshot.json` plus
`01_macro_inflation`, `02_macro_labour`, `07_macro_balance_sheet`,
`10_macro_rate_cycle`, `11_macro_oecd_cli`, `14_macro_em_borrowing`, `15_macro_em_dollar`, `16_macro_cape`,
`17_macro_equity_risk_premium`, `18_macro_country_erp`, `19_macro_regional_erp`, `20_macro_ratings_vs_markets`.
Retired: financial conditions, money & yield spreads (Weekly already has credit spreads, curve, real yields),
housing, consumer sentiment, the EM spreads / EMLC rows, and (15–16 Sep 2026, owner's call) the China CPI vs LPR chart,
Brent in rupees (the dashboard has an international audience, not only Indian readers), the Sahm rule chart (it
misfired in 2024 and repeats the unemployment rate) and the United States summary table (every row but the Sahm rule
was already on a chart; the Sahm series was dropped from `MACRO_INDICATORS` with it).

**US Equity Valuations** (`data/processors/valuations.py`, downloaded every run; `tests/test_valuations.py`):
- Shiller `ie_data.xls`: the link is scraped from shillerdata.com (its path changes with each upload); legacy .xls, so
  `xlrd` is in requirements.txt. Columns are found by header text (CAPE = "P/E10 or CAPE", not TR CAPE; "Excess CAPE
  Yield" is a fraction). Dates are year.month decimals (1990.1 = October). The latest row is dropped while Shiller's note
  says its price is a single day's close, and no month still in progress is used. Shiller estimates CPI where BLS data
  are missing or late (e.g. Oct 2025) — disclosed in the chart insight. Max age 100 days.
- Damodaran `ERPbymonth.xlsx`, sheet "Historical ERP", column "ERP (T12m)" (his headline series; matches the "Last 12
  months data" sheet). Start of month since Sep 2008. A few cells are text ("4.06%"), parsed by `_fraction`. Max age 70 days.

**Country Risk** (section after US Equity Valuations; owner asked 16 Sep 2026 for the G20 bars, ratings vs markets and
regional averages — "where investors might fly"): `fetch_country_risk` reads Damodaran's data page (datacurrent.html),
opens every `ctryprem*.xlsx` from the last two years (dated names like ctrypremJuly25.xlsx; the undated ctryprem.xlsx is
the January file) and uses each file's own "Date of update". Latest update + the one ~12 months earlier (9–15 months;
otherwise the run fails). Sheet "ERPs by country": the rated table only — it stops where the region column stops being
text, because unrated countries (Russia and other "Frontier Markets") follow in a PRS-scored table. Mature premium =
median(ERP − CRP), which must be the same for every country. Sheet "Regional Weighted Averages": the Region block down to
"Global" (total ERP only — the block's CRP column has a bad value for Australia & NZ). Updates come in January and July,
so max age is 260 days. Charts: `18_macro_country_erp` (G20 stacked bars, Russia unrated and left out, a renamed G20 country
fails the run), `19_macro_regional_erp` and `20_macro_ratings_vs_markets`. Both were redrawn on 16 Sep 2026: the owner
was "tired of barbell charts" and wanted the chart to do the talking rather than the reader.
- `19_macro_regional_erp` is now a **strip plot**: every rated country a dot on its region's row (deterministic beeswarm,
  `_swarm_offsets`), the GDP-weighted average a large maroon dot (a black rule was tried first and the owner asked for
  a big shaded dot instead, since the averages are already listed in the column), the year-ago comparison reduced to a
  change column. It shows
  the spread the average hides — Western Europe is tight, Africa and Asia are wide. Countries rated C sit near 31%, three
  times the next tier, so the axis is capped at `ERP_AXIS_CAP` (20%); the omitted countries are disclosed in the source
  line only (edge carets and an in-chart note were tried first and cut as clutter). `REGION_MEMBERS` maps the one region Damodaran spells differently in his two tables ("Eastern Europe" in the
  regional block, "Eastern Europe & Russia" in the country table); a region with no members fails the run.
- `20_macro_ratings_vs_markets` is now a **diverging bar chart of the gap itself** (CDS-implied CRP − rating-implied CRP,
  in percentage points), sorted, teal left / maroon right, with a caption at each end saying which way is which, so no
  one has to subtract two dots. Countries without CDS, e.g. Argentina, are noted in the source line.

**Emerging Markets section** (FRED, in `MACRO_INDICATORS`, so stale series fail the run): ICE BofA EM corporate
high-yield and high-grade effective yields (`BAMLEMHBHYCRPIEY`, `BAMLEMIBHGCRPIEY`) vs `DGS10`; the Fed's EM dollar
index `DTWEXEMEGS` vs ten EM currencies quoted per dollar (H.10 daily `DEX*US`, max age 16 days), indexed to 100 on
their first common week. The dollar chart always draws the index and the rupee `DEXINUS`, then picks the two extremes
from `EM_FX_PEERS` (Brazil, Mexico, South Africa, Korea, China, Thailand, Malaysia, Taiwan, Singapore) — whichever has
weakened most against the dollar and whichever has strengthened most, so the pair changes with the data. They are added
to `MACRO_INDICATORS` programmatically, so a retired FRED series fails the run like any other. Added 16 Sep 2026 after
the owner asked for "other currencies that have had extreme movements"; it also pulls the chart away from Weekly's
"Key FX Rates — Trailing 12 Months", which indexes DXY/EUR/JPY/INR over one year.
Deliberately different from Weekly's EM stress monitor, which charts the same ICE indices as SPREADS against the EM
dollar index: this section shows all-in yields and the rupee against the EM basket. FRED holds only 3 years of ICE data.

**US inflation by category** (24 Sep 2026, owner's request, modelled on a Conference Board chart): stacked bars of each
CPI category's contribution to the 12-month headline rate, in points, by the BLS method (`cpi_contributions`: December
relative importance carried forward by relative price change, split at December because weights change each January).
Uses NOT seasonally adjusted indexes, since only those aggregate: the bars add up to headline CPI to within 0.001 points,
and the run fails if they miss by more than 0.05 (a mistyped weight). Five categories (energy, food, core goods, services
ex-shelter, shelter) rather than the 8 BLS major groups: those hide energy inside Housing and Transportation and leave four
unreadable slivers. 12-month contributions, not month-on-month, so the bars match the core PCE line and the 2% target.
The 5y5y expectations line was dropped (Weekly charts the breakevens). BLS weights are typed each February (see
project_reminders.md); bls.gov blocks automated downloads.

**Line-chart style** (labour, both EM charts; redesigned 15 Sep 2026): `monotone_curve` draws a monotone cubic
(PCHIP) through monthly/weekly observations — passes through every value, never overshoots between neighbours (tested,
including a mutation check); daily series are shown as complete-week averages (`weekly_average`); year ticks; palette
`EconStyle.LINE_*`. The owner wants lines as heavy as the Weekly page's: both EM charts use `HEAVY_LINE` (2.5pt) with
Weekly-style bold end labels in the line's colour (`_margin_labels`, collisions spread around their average). "US Labour Market Indicators" (renamed from
Labour Market Pulse) keeps 2pt lines — the owner likes it as is — in two panels (no second y-axis), with the latest
payrolls change in a navy badge top right. The OECD CLI chart was small multiples of six economies for one day and is
now a **ranked bar chart of all 17 countries OECD publishes a CLI for** (owner's call, 16 Sep 2026): bars measure the
distance from the 100 trend line, and each row names its OECD phase (Expansion/Downturn/Slowdown/Recovery) in the phase
colour, so the phase is never carried by colour alone. `OECD_CLI_COUNTRIES` in `config/world_settings.py` holds the 17;
OECD's own aggregates (G7, G20, G4E, NAFTA, A5M) are excluded (`OECD_CLI_AREAS`, which added G4E for the retired
regime chart, went with it on 24 Sep 2026). `cli_phase(series, months=3)` judges direction over three
months rather than one, so a single month's wobble cannot flip a country between phases.
CAPE uses two panels like the labour chart; the ERP chart uses `HEAVY_LINE`. `_time_axis` picks 1/2/5/10/20-year labels
by span. The Fed balance sheet chart still uses the older style.

**Central bank strip** (HTML, app.py). Every rate is an official daily series with the bank's own latest
announcement applied on top, so a decision shows the day it is announced (owner, 24 Sep 2026: "as soon as announced
it should be reflected"), even when it takes effect later:
- Fed: FRED DFEDTARL/U + the latest FOMC statement (`apply_fomc_decision`; FRED posts the new range the morning after).
- ECB: FRED ECBDFR + the latest row of the ECB's key interest rates table (`fetch_ecb_decision`). ECBDFR is dated by
  effective day, usually the Wednesday after the decision, so without the table the 10 Sep 2026 hike showed only on 16 Sep.
  Not yet seen in action: whether the ECB adds the new row on decision day (expected) — check after the 29 Oct 2026 meeting.
- BoE: IADB IUDBEDR (~2 days behind) + the latest row of the Bank Rate history page (`fetch_boe_decision`).
- BoJ: BIS WS_CBPOL daily (~1 week behind) + the latest statement PDF on the year's decisions page
- BIS WS_CBPOL is read from the API (stats.bis.org), or from the BIS's own bulk file of the same dataset
  (data.bis.org/static/bulk/WS_CBPOL_csv_col.zip) when the API fails; both failing is still a problem that stops the run
  (`fetch_boj_decision`, PyMuPDF): "The Bank will encourage the uncollateralized overnight call rate to remain at around
  X percent" (a dissent says "would", never read) and "…will be effective from <date>". Missed the 18 Sep 2026 hike
  (1.00 → 1.25% from 24 Sep) for a week before this.
- PBoC: the **overnight reverse repo rate** is the main policy rate from 2 Nov 2026; before then the series uses the
  **7-day reverse repo rate**. The tenor switch is recorded as a series break and is not counted as a 15 bp policy cut.
  `data/stores/world/pboc_reverse_repo.csv` holds every 7-day rate change since Oct 2019. The separate
  `pboc_overnight_repo.csv` starts at 1.25% on 2 Nov 2026 and records overnight rate changes. Each run reads the newest
  notices on the **Chinese** open market operations list (posted 09:20 Beijing, hours before the English translation);
  a new rate is walked back to its first operation and appended to the relevant CSV. Pages declare no charset:
  decoded as UTF-8. Figures are split across spans, so `html_text` drops inline tags without a space.
- RBI: live from the Sentinel brief.
`apply_decision` adds the announced rate on its effective day when the daily series does not reach it, and raises
(the run fails) if the series later disagrees. Last move = the latest change in the combined series; a move not yet in
force reads "from 24 Sep" on the tile and in the scoreboard (`_move_phrase`, `fmt_period`). Next decision dates come from
`CENTRAL_BANKS` in `config/world_settings.py` — the banks' own calendars, verified 15 Sep 2026, listed through Dec 2027
(Fed 2027 tentative, BoE 2027 provisional). PBoC has no meetings: its tile says "No fixed meeting dates"; the LPR fixing
(20th, rolled to Monday at weekends, "around") stays on the calendar.
`tests/test_world.py` fails once a bank's list runs out. Tiles show the acronym only (full name on hover) and
"Next: 16 Sep 2026" — no countdown and no red highlight, by the owner's choice.

**Weekday rate refresh** (`rates.yml`, added 24 Sep 2026): `generate_macro.py --rates-only` rebuilds only the strip,
the scoreboard's policy-rate cells and the rate cycle chart (`build_rate_update`) and writes them into the newest
published edition, `assets/macro/<latest month>/` (never a new folder, which would hide the rest of the page). Runs
at 06:30 UTC (after the PBoC notice, BoJ and RBI) and 21:00 UTC (after the BoE, ECB and Fed), Mon–Fri, and by hand
with Run workflow. It checks every weekday rather than only on calendar dates because the PBoC has no calendar and
any bank can move between meetings. `rates_fingerprint` compares rates, last moves and monthly counts — not observation
dates — so an unchanged day writes and commits nothing. A problem writes nothing and fails the run. The page shows
"Rates updated <date>, <time> UTC" under the strip when the rates are newer than the Saturday snapshot. Pushes rebase
and retry (RBI Sentinel also pushes on weekdays).

**Scoreboard cells** (`CELL_SOURCES`):

| | Mfg PMI | CPI | Unemployment | Policy rate | 10Y | Currency YTD |
|---|---|---|---|---|---|---|
| US | manual | FRED CPIAUCSL | FRED UNRATE | FRED + FOMC statement | FRED DGS10 | DXY (Yahoo) |
| Euro area | manual | Eurostat prc_hicp_minr | Eurostat une_rt_m (EA21/EA20, latest wins) | FRED ECBDFR + ECB table | Bundesbank Bund | EURUSD |
| UK | manual | OECD | OECD | BoE IUDBEDR + Bank Rate page | BoE IUDMNPY | GBPUSD |
| Japan | manual | OECD national CPI | OECD | BIS + BoJ statement | MoF JGB CSV | JPY |
| China | manual | OECD | **manual** | PBoC notices (overnight reverse repo; 7-day history before 2 Nov 2026) | **manual** | CNY |
| India | India DB | India DB | India DB | Sentinel DB | DBIE workbook (FBIL) | INR |

**Freshness rule:** an automatic cell that fails or is older than its limit (`SCOREBOARD_COLUMNS[...]["max_age"]`, days from
the period start; overrides in `MAX_AGE_OVERRIDES`) is a *problem*: the generator writes what it has, prints
`FINISHED WITH PROBLEMS`, exits 1, and the workflow publishes nothing. Manual cells show "awaiting entry"; manual or
hand-refreshed (India DB, DBIE) cells past the limit show "not updated" — neither fails the run. Manufacturing PMI
keeps the latest uploaded observation and its period without a stale flag, including in the front-page growth card.
US FRED series have the
same check (`max_age` in `macro_settings.py`).

**Global rate cycle chart** (`10_macro_rate_cycle`, replaced the growth-vs-inflation regime chart on 24 Sep 2026 at
the owner's request, after the regime chart was judged noisy and a repeat of the OECD CLI chart): diverging monthly bars
since 2000 — how many of the 38 central banks in BIS WS_CBPOL raised (red, up) or cut (blue, down) their policy rate,
each bank counted once a month by its month-end rate against the previous month-end (`rate_moves_by_month`). One BIS
call, `detail=dataonly` (7 MB since 1999; the default response repeats long notes on every row and passes 70 MB).
BIS runs ~1 week behind (India ~2 months), so for the banks the page reads directly (`BIS_EXTENDED_AREAS`: Fed, ECB,
BoE, BoJ, RBI) moves after BIS's last day are carried on from those series (`extend_series`: the changes only, since BIS
takes the middle of the Fed's range). China stays as BIS records it (1-year LPR). A month still in progress or not yet
reported by every bank is drawn faded and labelled "so far". Episode labels: 2001 recession, 2004–06 tightening,
financial crisis, pandemic, post-pandemic inflation. A problem if fewer than 30 banks reported in 120 days or most
banks' data are over 45 days old. The monthly counts live in the snapshot as `rate_cycle` (lists of numbers written on
one line by `write_snapshot`).

Dashboard update (10 Oct 2026): `charts.world_charts.world_rate_cycle_dashboard` renders the snapshot directly as an
Altair chart beside the calendar. The default is unweighted counts; the **GDP weighted** toggle selects
the saved GDP (PPP)-weighted basis-point moves. Both show the six-month net average; weighted mode
also shows the equal-weight basis-point average as a dashed line. The legend wraps outside the plot below
the mode description. A dashed vertical guide, a partial-month label and a marker at the true value
make the tiny latest bar visible across the full history. The current/incomplete latest month
is faded and excluded from averages. Tooltips include reporting coverage, and the units and source
caption change with the toggle. The PNG generator remains available for exports.

**Calendar:** next 35 days, computed at page load: bank meetings (config), RBI (brief), PBoC LPR, US CPI / jobs / GDP / PCE
(FRED release calendar, stored in the snapshot). Heavy navy rule under its heading; no source footnote on the page.
The scoreboard's column titles are white on navy, the same size as the economy names.

**Bugs fixed on the way (15 Sep 2026):** US CPI YoY read 3.71% instead of 3.35% — FRED has no Oct 2025 CPI or
unemployment (shutdown) and YoY counted 12 rows; now matched by calendar month (`yoy_by_date`). UK CPI
(GBRCPIALLMINMEI) and EZ unemployment on FRED had stopped in 2025/2023 but were shown as current. Table colours were by
sign; now by meaning (`good` per column in `SCOREBOARD_COLUMNS`, applied in `_scoreboard_html`).

### India Dashboard — `generate_india.py`
- **DBIE ingestion** (`india_fetcher.py --append` → `india_macro.db`): bank credit/deposits, M3,
  exports/imports and legacy forex/RBI portfolio series. M3 has no current chart; legacy reserve/portfolio
  rows are not the sources for published reserves/FPI. Verified official merchandise releases in
  `data/stores/india/india_trade_releases.json` supplement only missing DBIE months; DBIE takes precedence on overlap.
- **FPI chart and table:** NSDL only (`india_fpi_net_inr_cr`, ₹ crore, official automated collector; `--fpi` for recovery), with optional
  current-month MTD (`--fpi-mtd`, `--fpi-mtd-asof`). No RBI fallback. `fpi_series()` selects completed months;
  a final monthly observation supersedes MTD, which never enters the completed-month cumulative total
- **NIFTY IT standalone chart:** function retained, but not called by the current dashboard; sector rotation includes IT.
- **Manual series** (`python -m data.processors.india_manual_entry set …`): manufacturing and services PMI,
  GST, core CPI and the legacy monthly unemployment field; **FPI** flags are recovery-only (NSDL, ₹ crore).
  The new urban youth PLFS chart/snapshot use the separate official monthly store, not `--unemployment`. Headline/food CPI and IIP are official automated series; emergency manual rules are in §0.1
- **Fiscal charts (4 since Oct 2026):** gross/net GST YoY growth (12 months, excluding cess), expenditure quality
  (with a "capex to date, % of Budget" badge), annual/current-year interest burden, and deficit financing.
  The standalone fiscal deficit/GDP chart is retired and filtered from archived editions; its snapshot metric remains.
  GST amounts come from `data/inputs/gst/gst_monthly.csv` (24-month minimum; exact ₹ crore, source URLs and archives).
  Interest annuals come from `data/inputs/fiscal_interest/annual.csv`; monthly cumulative receipts are
  `net_tax_revenue` + `non_tax_revenue` in the existing fiscal CSV, alongside `interest_payments` and `revenue_source`.
  Tax composition and monthly capex were retired (CGA stopped publishing tax by head; monthly capex repeated the others);
  the fiscal consolidation tracker was replaced by deficit financing on 15 Sep 2026.
  While CGA does not publish the workbook, months typed from its web page go in `data/inputs/cag/cag_manual_accounts.csv`
  (year-to-date ₹ crore: revenue expenditure, capex, fiscal deficit required; interest, subsidies optional;
  BE rows with GDP; deficit/GDP remains in the snapshot). `load_cag_tables()` merges them, the workbook wins on overlap,
  and bad figures stop the run (`tests/test_cag_manual.py`)
- **Deficit financing (`09_india_deficit_financing.png`):** `fin_*` columns in the same CSV, from CGA's "Sources of
  financing the deficit" page (monthly rows and the BE row). Checked to ₹1 crore: external + domestic = fiscal deficit,
  and rows (a)–(i) = domestic total; (h) surplus cash and (i) WMA may be blank. Chart groups: market borrowings,
  small savings (b + e), other domestic (c + d + f), cash (g + h + i), external. The workbook has no financing page,
  so `load_cag_financing()` keeps using these rows even after a workbook supersedes the month's other figures
- **State of the Economy (added 18 Sep 2026):** RBI's monthly article in the Bulletin, read by `generate_soe.py`
  (fetch and parse: `data/processors/rbi_soe.py`; settings: `config/soe_settings.py`; tests: `tests/test_soe.py`, offline, with
  saved editions in `tests/fixtures/soe/`). Two outputs:
  - `soe.json` — the opening summary, the concluding assessment and a month-on-month comparison, all **quoted
    verbatim**, written into the India edition folder and published with its charts, the way `news.json` is on Weekly.
    An edition without one shows no briefing.
  - **What changed since last month:** the first sentence under each of five section headings (Inflation, Aggregate
    Demand, Aggregate Supply, Financial Conditions, Global) beside the same sentence from the previous edition
    (`parse_topics`, `compare_editions`; `TOPIC_SECTIONS` in `config/soe_settings.py`). Sections are used rather than
    the summary for two reasons: the summary is already shown in full above it, and a section's opening sentence
    carries the month's figures in RBI's own words ("inflation increased marginally to 4.45 per cent (y-o-y) in July
    2026 from 4.38 per cent in June"), so no figure is ever parsed out of prose and re-presented on its own.
    Chart pointers ("(Chart III.5a)") are stripped; nothing else in a quoted sentence is touched. A topic missing from
    either month is left out, and a previous edition that cannot be read simply means no comparison. `generate_soe.py`
    fetches the previous edition too, trying two months back before giving up.
  - **PDF extraction:** Justified word fragments are rejoined before paragraph detection so the
    summary, conclusion and comparison remain faithful to the report.
  - **Access:** HTML first, then the official PDF linked in the same Bulletin row when needed. Challenge/
    CAPTCHA responses are rejected; there is no bypass. A manually downloaded PDF can be supplied with
    `generate_soe.py --month YYYY-MM --pdf-file /path/to/report.pdf`; official source identity and printed
    month are checked. Past editions use the Bulletin archive. The article starts in November 2020.
- **Workflow:** Saturday 08:00 UTC fetches then regenerates charts; a failed fetch still regenerates
  from the last good database. A push does **not** trigger it — use Actions → Run workflow. The two State of the
  Economy steps are `continue-on-error`: RBI being slow or reshaping its table never stops the charts.
- Monthly routine and source URLs: `docs/project_reminders.md`

#### Official activity, CPI items and external sources — 9 Oct 2026

**Industry IIP and labour:** `mospi_iip_industries` discovers the latest official monthly structured
annexure and reconciles its full current-base history. Require 23 manufacturing industries, base 2022–23,
NIC-2025 and Output PPI; pre-29-Jun-2026 superseded deflator vintages are rejected. Use published YoY,
not changes recomputed from rounded indices. Retain source bytes, release dates, explicit revision statuses
and hashes in `data/stores/india/mospi_activity_sources/`; no filling missing observations. The heatmap uses the latest
12 months, sorted by latest YoY, and reports positive-growth breadth. Leader TTM uses two complete
12-month index windows for all industries; missing coverage omits that metric. General IIP remains a
separate official series.

`mospi_plfs_monthly` validates monthly Urban/Persons CWS unemployment from the redesigned January-2025
methodology, with comparable observations starting Apr 2025. Store ages 15–29 and 15+ separately;
latest five months reconcile against Statement 3 of the newest bulletin. The youth chart highlights ages 15–29 with a 15+ comparison; the snapshot
uses ages 15–29; never splice quarterly, usual-status or older-methodology observations. Both collectors
run in Saturday India unless `skip_fetch`; failure flags omit their affected artifacts while independent
charts remain usable. Tests: `test_mospi_activity.py`, `test_mospi_activity_workflow.py`.

**CPI items:** separate All India Combined base-2024 store, `data/stores/india/CPI/items/`, with 358 validated item
codes, immutable responses, manifests and current/attempt status. Published YoY is preferred; an explicitly
supported derived value requires exact same-code/same-base indices twelve months apart. Missing published
YoY is not repaired by derivation. Panels rank the largest increases/declines, not weighted contributions
or inflation diffusion. `app._render_cpi_items` checks edition JSON against the canonical snapshot and both
PNGs; invalid/missing data gives an unavailable state. No new hero dependency was introduced. The normal
India workflow now refreshes/persists the independent item store, copies both panels with their audit,
and removes omitted artifacts. `skip_fetch` uses the validated saved store. Standalone refresh:
`PYTHONPATH=. .venv/bin/python -m data.fetchers.mospi_cpi_items --update`.
Tests: `test_cpi_items.py`, `test_india_source_workflow.py`. Deployment verification is pending.

**External:** `charts.india_charts.india_external.load_forex` reads `data/stores/india/rbi_wss_reserves.csv`, converting official
USD million to USD billion; week-on-week changes require adjacent seven-day observations. Legacy DBIE
reserves are never the rendering fallback. `rbi_reer.csv` holds the official 40-currency CPI-based REER
(2015–16 = 100, not fair value). `india_external_vulnerability.csv` holds official current-account/GDP
and short-term debt/reserves observations, with publication dates/source metadata; gaps remain gaps.
Collectors reject challenge pages, unofficial URLs, changed definitions and invalid rows. Standalone refresh:
`PYTHONPATH=. .venv/bin/python -m data.fetchers.rbi_external --series all` (or `wss`, `reer`, `vulnerability`).
Saturday India collects WSS through its India fetcher, then REER and vulnerability independently;
source CSVs retain publication metadata. The latest RBI Bulletin is required for a REER refresh; the
Handbook and older Bulletins are best-effort history/revision backfills, and a latest observation more
than two calendar months old fails visibly. A failed refresh preserves and labels validated stored history
with its release date; `skip_fetch` uses saved stores. Tests: `test_rbi_external.py`,
`test_india_source_workflow.py`. New wiring awaits deployment verification.

Merchandise quick estimates in `data/stores/india/india_trade_releases.json` are verified release inputs, not guesses.
The India fetcher supplements missing DBIE months only and validates the official release; retain month,
exports/imports, publication date and URL. DBIE wins on overlap. Tests: `test_india_trade.py`.

#### RBI monetary conditions: chart and source contracts

The two daily monetary charts live in `charts/india_charts/india_monetary.py`. The full India generator calls
`generate()` using the already-stored CSV; it does not fetch MMO itself. The daily workflow is separate
from the Saturday dashboard and RBI Sentinel (§10).

**Canonical inputs:** `data/stores/india/rbi_money_market.csv`, collected by `data/fetchers/rbi_money_market.py` from
official RBI Money Market Operations releases. Each row retains its operations date, release date,
official MMO URL, policy-source URL and timezone-aware retrieval timestamp. Repo/SDF/MSF history comes
from official MPC resolutions applied on their effective dates; the collector supports the SDF regime
from 8 Apr 2022. These are independent inputs, not a Sentinel or macro-database refresh.

**WACR (`19_india_money_market_corridor.png`):** the legacy filename is stable; this is a single-series
spread chart, not a multi-rate corridor. `wacr_spread_data()` calculates `(call_rate - repo_rate) * 100`
in bps. Plot consecutive valid, positive-volume observations directly, including genuine weekend trades.
Zero-volume missing WACR is allowed; positive-volume missing WACR is rejected. No calendar filling,
smoothing, winsorisation or suppression of genuine observations.

- Title: **Overnight Funding vs. the RBI Policy Rate**.
- Subtitle: **Measures how closely actual overnight funding conditions are aligned with the RBI’s policy stance**.
- Full observed minimum/maximum, padded on each side by 8% of the range or at least 10 bps. Major ticks
  sit strictly inside the plotting range, clear of the top rule. Signed tick labels carry `bps`, with Unicode
  minus; there is no generic vertical unit label, clipped scale or boundary triangle.
- Blue observed line, subtle ±10 bp alignment band, prominent zero line and horizontal house-colour grid
  at alpha 1.0. Fill from the line to zero uses `EconStyle.LOSS` (red) above zero and
  `LINE_TEAL` below, alpha 0.25. Positive means tighter overnight funding relative to repo; negative means easier.
- Only the latest observation has a direct value/date label. Muted 90° side-guide labels sit outside the
  far right edge, separately within the positive/negative regions: “Overnight funding tighter than policy”
  and “Overnight funding easier than policy”. They wrap for fit and remain clear of the latest annotation.
- Use the standard `EconStyle.create_figure`, `set_title`, `add_top_rule`, `add_source`, `save_chart`
  hierarchy; never override title typography after `set_title`. Methodology belongs in canonical Insights.

**Banking System Liquidity (`20_india_system_liquidity.png`):** retain the stored RBI convention,
`net_liquidity_injection_cr`: injection (+), absorption (−). `banking_system_liquidity()` reverses the sign
on a copy for presentation: `banking_system_liquidity = -1 * net_liquidity_injection_cr`; divide by
100,000 to show ₹ lakh crore. Positive surplus bars use `LINE_TEAL`; negative deficits use `LINE_MAROON`.
The latest label and average use that same transformed sign. This measures outstanding RBI liquidity
operations including today's operations, not broader bank cash, net durable liquidity, or WSS flows.

The title is **Banking System Liquidity**; subtitle is **Surplus (+) / deficit (−), based on RBI outstanding
liquidity operations**. The source line is RBI — Money Market Operations, total outstanding net.
`liquidity_average()` takes 20 Mon–Fri observations from the transformed series. Weekend operations remain
in the bars; a missing weekday invalidates the average window rather than being filled. Published holiday
operations are included: this is not an exchange-holiday calendar.

**Targeted commands** (project root; fetch only when authorized):

```sh
PYTHONPATH=. .venv/bin/python -m data.fetchers.rbi_money_market --refresh-recent --overlap 10
PYTHONPATH=. .venv/bin/python -m charts.india_charts.india_monetary --refresh-current
```

The original collector `--start YYYY-MM-DD --end YYYY-MM-DD` interface remains available for explicitly
requested history collection. Routine updates use the overlap; do not hand-edit canonical observations.
Manual workflow dispatch also skips rendering when source data are unchanged. For a chart-only design change,
run the targeted chart CLI locally and publish the two reviewed PNGs with owner approval, or let the next genuine
data update redraw them; dispatch alone is not a force-render option.
The targeted chart command validates canonical data, selects the newest existing valid `assets/india/YYYY-MM/`
folder, renders both PNGs in temporary storage, then replaces only those two files. Both renders must succeed
before either live file changes; replacement failure rolls back a previously replaced PNG. It never creates
an edition, removes unrelated assets, runs the full generator, or reads/writes Sentinel. Local `output/` may
still take precedence in the development dashboard; the daily job deliberately targets published `assets/`.

Focused verification:

```sh
.venv/bin/python -m unittest discover -s tests -p 'test_rbi_money_market.py'
.venv/bin/python -m unittest discover -s tests -p 'test_india_monetary_redesign.py'
.venv/bin/python -m unittest discover -s tests -p 'test_rbi_monetary_daily.py'
```

The daily suite simulates new observations, unchanged releases, recent revisions, bad/empty sources,
staleness, month-boundary archives, atomic-write/render/replacement failures, active-edition detection,
unrelated-asset preservation and no-op Git diffs. Synthetic data remain in temporary test directories.

### Analysis — `/analysis` (added 21 Sep 2026)
Title "Connecting the Dots" (`config/analysis.py` `TITLE`, `DEK`), no date in its header. Three blocks:
- **Signal or noise** — `signals.json` from the newest weekly edition, written by `generate_signals.py` in
  `weekly.yml`: each of 52 series' weekly move divided by its typical week (root mean square of three years of
  weekly moves), ranked; top 8 as rows with a diverging bar, the rest in a table; method and the week's dates in
  the "How this is measured" popover. An edition without the file shows a one-line note instead.
- **What I'm watching** — threads written by hand in `config/analysis.py` `WATCHING` (theme, why, charts);
  a thread chart is either one of this site's charts by key (always its newest edition) or an image saved in
  `assets/analysis/`. No counts, numbers or "following since" lines in the heads, by the owner's choice.
  `app.py` imports the file lazily (`_analysis_config()`), so a typing slip in it stops this page only, with a note
  naming the line; `tests/test_analysis.py` checks the file (missing images, misspelt fields, dates, links).
- **From the newsletter** — the Substack archive, read when the page opens and kept 3 hours; `PINNED` essays in
  order, led by a new post marked New for `NEW_FOR_DAYS` (30).

### About and the footer
- `/about` ("About & Resources"): every word and list is in `config/resources.py`; the page only renders them.
- The black **footer** on every page (`_footer_html()` in `app.py`, drawn after the page): the wordmark with its
  underline, Sections / The project / Connect link columns and the licence line, all from `config/resources.py`
  `FOOTER_*`. No contact form, by choice: readers write through the Connect column.

---

## 7. Styling (EconStyle)

All styling lives in `charts/style.py`, which reads its values from **`design/tokens.json`** (house style v6,
13 Dec 2026, branch `redesign/house-style-v6`). The same tokens file will feed the static website's CSS.
Change a colour, size or font there, never in a generator. New hex literals in generators are not allowed;
use the `EconStyle` names below.

**Every chart has:** `add_top_rule(ax)` (0.9pt ink hairline) · `set_title(ax, title, subtitle)` (16pt Inter
Display SemiBold / 10pt Inter) · `add_source(fig, "Source")` ("Source: … · date" left, and the wordmark
credit right: script "The" + letter-spaced "ECONOMICS HUB" with an underline, `draw_credit`; the underline
is part of the owner's logo) · saved with `save_chart(fig, path)`, never `plt.savefig()`. No figure frame
(v5's 2px black border was removed).

| Constant | Value |
|---|---|
| Type | Inter (bundled static cuts in `assets/fonts`, OFL), titles in Inter Display; DejaVu Sans fallback per glyph (has ₹) |
| Background | `#FFFFFF` |
| Ink / secondary / muted | `INK #0E1116` · `TEXT_SECONDARY #3A414B` · `INK_MUTED`/`TEXT_MUTED #5A6371` |
| Grid / axis | `#E3E6EA` / `#3A414B` |
| Gain / loss (also `POSITIVE` / `NEGATIVE`) | `#2A78D6` / `#E34948`: blue/red, never green/red |
| Categorical (`CATEGORICAL_COLORS`, fixed order) | cobalt `#1F4FD1`, orange `#C8620A`, teal `#0B8F82`, maroon `#9B1C31`, ochre `#B8860B`, violet `#6A4CE2`, then 6 unvalidated overflow slots |
| Line names | `LINE_BLUE` = cobalt, `LINE_ORANGE` = `LINE_RUPEE` = orange, `LINE_TEAL`, `LINE_MAROON` |
| Context greys | `CONTEXT_COLORS` `#7D8592`, `#B3B9C2` |
| Region colours | US cobalt, Europe teal, India orange, Asia violet (`REGION_COLORS`) |
| Sizes | wide 9.5×4.8, standard 8.5×4.5, compact 8.5×3.5 |
| DPI | 250 (120 with `--preview`) |

The six categorical slots and the gain/loss pair were checked with the dataviz palette validator (lightness,
chroma, colour-blind separation, contrast on white; dark-mode steps in tokens.json checked on `#0E1116`).
Keep the order: it is what keeps neighbours apart for colour-blind readers. A vector copy of the wordmark,
drawn by the same code, is at `assets/brand/wordmark.svg` (and `wordmark-dark.svg`) for web charts.

Charts drawn outside a generator (e.g. `rbi_sentinel/research/`) copy the same title block, rule, source line and watermark.

---

## 8. RBI Sentinel

Scores the tone of every RBI Monetary Policy Committee document from Oct 2016 on a
hawkish/dovish scale and tracks it against rate decisions.

### Scoring
- **Documents:** MPC Resolution, Governor's Statement, Minutes (press releases only; Monthly
  Bulletin reprints are classified and never scored)
- **Score:** −1 (very dovish) to +1 (very hawkish). Hybrid: **10% RBI-specific lexicon + 90% Claude Opus 5**
  (`LLM_DEFAULT_MODEL = "claude-opus-5"`, `SCORING_MODEL_VERSION = "hybrid_v2"` — bump the version
  if the method changes, so old scores are kept)
- **Sub-dimensions** (each −1 to +1): inflation concern, growth assessment, liquidity stance,
  rate guidance, external (rupee) stance — explained in the dashboard's methodology expander
- **Meeting composite:** Minutes 50% / Resolution 35% / Governor 15% (`score_normalizer._DOC_WEIGHTS`)
- **Policy cycle:** documents are grouped by the decision date they belong to (`rbi_sentinel/db/migrate_policy_cycle.py`)
- **Facts from text (no model):** `rbi_sentinel/cleaners/policy_facts.py` reads the rate decision, stated stance,
  CPI/GDP projections and next meeting date from the Resolution by regex (verified on all 61 cycles).
  These feed the decision strip, the takeaways and the automatic rate record.

### Charts
| File | Chart |
|---|---|
| `01_rbi_stance_meter.png` | gauge for the latest composite |
| `02_rbi_sentiment_trajectory.png` | tone over time with each rate decision in a strip below |
| `03_rbi_resolution_vs_minutes.png` | Resolution vs Minutes, recent cycles |
| `04_rbi_subdimension_radar.png` | sub-dimensions, current vs previous |
| `05_rbi_rate_and_sentiment.png` | repo rate and tone through the policy cycle |
| `assets/rbi_research/07_rbi_tone_vs_10y.png` | Δ Resolution tone vs decision-day 10-year G-sec move |

Chart 06 (meeting timeline) was merged into chart 02 in Sep 2026. Chart 07 is drawn by
`rbi_sentinel/research/tone_vs_10y_chart.py` from price files in `docs/templates/rbi_sentinel/`; it is not redrawn by the pipeline.

Charts are stamped with a fingerprint of the data they were drawn from (`.data_fingerprint`);
`tests/test_rbi_charts_current.py` fails if the database changed since.

### Automation — `.github/workflows/rbi_sentinel.yml`
| Schedule (IST, weekdays) | What happens |
|---|---|
| 10:45, 11:45, 13:15, 14:45 | Runs **only on MPC decision day**, read from the latest Resolution's "next meeting" sentence. Other days the gate stops it in seconds. |
| 18:15 | Always runs: catches Minutes (published 14 days after the decision), off-cycle meetings, and the 10-year close |

Each run: discover new documents on rbi.org.in → extract text → assign cycles → score new
documents → record the rate decision → live log → redraw charts only if data changed →
commit and push only if something changed.

**Claude spend guards** (`pipeline.py`): a document is sent to Claude only if it is new, belongs to an
MPC cycle, and meets a minimum length (Resolution 500 / Governor 1,000 / Minutes 2,000 words).
An automated run scores at most 4 documents; a larger backlog scores nothing and fails the run.
Normal use: 2 calls on decision day, 1 on Minutes day, 0 otherwise (~$0.15 per meeting).

**Failures:** if discovery finds 0 documents or scoring fails, the run ends red and GitHub emails you.

### Live test (from October 2026)
Historical scores could carry hindsight, because every past meeting predates the model's training.
From Oct 2026 `rbi_sentinel/live_log.py` records each Resolution's tone change and the time it
was scored (committed before the 17:00 G-sec close) in `data/stores/rbi_sentinel/rbi_live_log.csv`. The 10-year close
has no sanctioned automatic source, so the workflow opens a GitHub issue assigned to the owner;
the close is added by hand to `data/stores/rbi_sentinel/rbi_live_market.csv`.

### Research findings (Sep 2026)
- The composite tracks the policy cycle but adds nothing beyond the RBI's stated stance for
  predicting rate decisions; no reliable link to Nifty, Bank Nifty, USD/INR, gold or India VIX.
- Change in Resolution tone lines up with the decision-day 10-year G-sec move (~5 bps per typical
  shift, t ≈ 4). Not yet proven free of hindsight — that is what the live test checks.

### Commands
```bash
python generate_rbi_sentinel.py --auto          # what CI runs
python generate_rbi_sentinel.py                 # incremental, local
python generate_rbi_sentinel.py --charts-only   # redraw from the database, no API
python generate_rbi_sentinel.py --dry-run       # fetch only, no writes, no API
python generate_rbi_sentinel.py --full          # rescore EVERYTHING — costs real money, never needed routinely
python -m rbi_sentinel.seed_rates              # rewrite rate history from its list, then redraw charts if needed
```
Logs: `output/logs/rbi_sentinel.log`.
Test pipeline changes on a copy: `RBI_SENTINEL_DB=/path/to/copy.db python …`

---

## 9. Streamlit app (`app.py`)

- **Masthead** (rebuilt 18 Sep 2026 after the owner called the old one "weak and not distinguishing" — the
  descriptor and the byline were styled alike, so nothing told a first-time reader what the site was). Three
  deliberately unalike levels: nameplate **"GLOBAL MACRO & CROSS-ASSET MONITOR"** (Playfair 900, 2.55rem, uppercase),
  a navy strip between hairlines reading "Research & Maintained by *Shreyas Urgunde*" (`.insti-descriptor`,
  `width: fit-content` so the rules hug the text), then the Substack button and a small "About this site &
  resources" link (a grey "Updated every Saturday" line, `.insti-byline`, was removed on 20 Sep 2026).
  The name links to shreyasxi.github.io in the strip's own colour with a rule that appears on hover
  (`a.insti-author`), so a reader can find out who writes it without the link drawing the eye.
  **Every declaration in these rules needs `!important`:** Streamlit styles `h1` and `p` inside its markdown
  container and beats a bare class selector — that is why the old masthead rendered at 44px/700 and the
  descriptor at Streamlit's default 16px, identical to the byline, whatever the CSS asked for. "The Economics
  Hub" appears in the sidebar nameplate, the chart wordmark, the footer and the browser tab.
  Then the tab row: Weekly Markets · World · India · RBI Sentinel, a hairline, then Analysis
  (`.st-key-ehnav-analysis::before`).
- **Page headers** (`_page_header_html`, one per page; the old date/"Last updated" status bars were removed 16 Sep 2026):
  Weekly "The Week in Markets" (Last updated = the weekly folder's date), World "The World Economy" (Data as of =
  snapshot time), India "The Indian Economy" (Edition = month), RBI "The RBI Sentinel" (Latest MPC meeting),
  Analysis "Connecting the Dots" (no date), About "About & Resources".
- **Fonts:** Inter (UI and body text), Playfair Display (masthead, wordmark caps), Merriweather (sidebar
  nameplate), Newsreader (headlines), Dancing Script (the wordmark's "The"), via Google Fonts
- **Weekly routing** (reorganised 17 Sep 2026): explicit lists in `config/weekly_settings.py` (`WEEKLY_SECTIONS`), keyed by
  filename without the numeric prefix, in page order: Equities, Commodities, Rates Inflation & Credit, Currencies,
  Emerging Markets & India, Cross-Asset Signals, Crypto (each also a jump link in the page header, `.tab-jump`); an unlisted chart shows under "Other". Replaced first-match
  keyword routing, which misfiled copper/gold and gold/SPX (Commodities) and real yields (Fixed Income).
  `tests/test_weekly_sections.py` fails when the latest weekly folder and the lists disagree. Odd sections centre the last chart.
- **World page:** reads `world_snapshot.json` from the latest macro folder; strip, calendar and scoreboard are HTML built in
  app.py (`_central_bank_strip_html`, `_calendar_html`, `_scoreboard_html`). `config.world_settings` is reloaded when the file changes.
- **India page:** header "The Indian Economy". Seven question-led sections, in order: Growth & Activity,
  Inflation, Monetary Conditions, External Sector, Public Finances, Equity Markets and Consumer Confidence.
  `_eh_question_header`/`_eh_india_answers` supply detailed answers and metric strips. `page_india()` pairs
  PMI/IIP, inserts the industry heatmap, pairs headline CPI/contributions, then inserts CPI item panels.
  Monetary and external charts have explicit ordering. Consumer headline charts precede component tables.
  Retired images are filtered; unmatched charts appear under Supporting Indicators.
- **The Week in Headlines (live from 17 Sep 2026, commit 835c3dd):** the weekly workflow runs `generate_news.py`
  after the charts and copies `news.json` into `assets/weekly/<date>/`, so each edition keeps its own headlines and
  they are pruned with it. The Weekly page reads `news.json` from the same folder as its charts; an edition without
  one shows no strip. Locally: `python generate_news.py` writes into the newest `output/weekly/` edition that has
  charts (never a new folder, which would hide the charts). Feeds and filters: `config/news_settings.py`; logic:
  `data/processors/news.py` (feeds read in parallel); tests: `tests/test_news.py` (offline).
  - Content: RSS headlines from BBC, Guardian, CNBC, FT, Bloomberg (World) and Mint, Business Standard, BusinessLine,
    Indian Express (India), last 7 days. Sorted into themes (central banks, inflation, trade, energy, growth, markets,
    public finances), grouped into stories (TF-IDF with synonyms), one story per theme, ranked by outlet count;
    single-outlet stories only under the first three themes. Up to 5 per column; a column under 3 is left out.
    The user rated the theme-based selection highly.
  - Design (rebuilt the same day after the first, card-style version was judged too basic): editorial, no card, on
    the page's ivory background. Headlines in Newsreader (Google Fonts, added to the app's font import), everything
    else Inter. World = lead story over a 2×2 grid; India = narrower column; hairline rules; rank + theme kicker;
    coverage bars ("4 of 5 outlets", other outlets in the tooltip); lock on FT/Bloomberg (`PAYWALLED_PUBLISHERS`);
    method in a "How these are chosen" `<details>` popover (`HEADLINE_METHOD`). Styles live between
    `News strip: The week in headlines` and `end news strip` in the app's CSS; stacks at 1180px and 680px.
  - "Just out" (official releases on World and India) was built and then removed at the user's request: it crowded
    those tabs, and news belongs in one place.
  - Failure rule (agreed with the user): a failed feed is a warning and is skipped; a thin column is dropped; the
    run never fails.
  - Rejected while building: GDELT (429 on the first call), WSJ/Yahoo/Moneycontrol feeds (stale).
  - **Week-long collection (approved by the user and pushed 17 Sep 2026, commit 2636fcc):**
    `headlines.yml` ("Headline Collector") runs `generate_news.py --collect` every 4 hours. Feed depth measured
    that day: Business Standard markets about 6 h, Mint markets 10 h, Bloomberg 15 h, CNBC news 19 h, so the
    twice-daily plan first proposed would have missed stories. Each read adds choosable headlines (theme match, not
    excluded) to `output/headline_pool/pool.json`, deduplicated by link (latest headline kept), deleting anything
    published over 8 days ago (`POOL_KEEP_DAYS`, cap `POOL_MAX_PER_REGION` 3,000). The pool lives only in the
    GitHub Actions cache: restored by key prefix `headline-pool-`, saved under a new key each run, then the
    previous copy is deleted (`gh cache delete`, `actions: write`); GitHub also evicts entries unused for 7 days.
    Never committed. The user insisted it stays temporary (no month-long storage).
    `weekly.yml` restores the pool before its news step; `build_news` ranks pool + a fresh read. No pool: one read,
    as before. news.json gains `reads` {count, first}; the popover footer says "Collected N times since …".
    Size: about 265 bytes a headline; one read gave 162 headlines, 43 KB (12 KB gzipped); a full week is
    estimated at 0.3–0.4 MB uncompressed. Ranking 3,000 headlines per column takes under a second.
  - Ranking since the pool: outlets → days in the news (distinct publication dates, publisher's time zone) →
    theme priority → headline count → recency; `days` is in news.json and the coverage tooltip. The shown
    headline prefers a plain report over explainers/analysis/newsletters (`HEADLINE_EXPLAINERS`) and titles under
    `MIN_HEADLINE_WORDS` (5), among headlines within 0.1 of the story's most typical one. Also added: number
    words and "time" as story stopwords (a BBC Fed headline had joined an FT BoE column via "three"), "Warsh" →
    "fed" synonym (update when the Fed chair changes), and exclusions for closing reports, session previews and
    sector/group stock chatter, which a week's pool would otherwise rank as long-running stories.
- **Pages, not tabs (live since 18 Sep 2026, commit da2d3a7):** built on branch `multipage`, previewed as a second
  Cloud app pinned to that branch, then fast-forward merged into `main`. That preview route needs no configuration,
  because app.py reads no secrets and requirements.txt, both `.db` files and `assets/` are committed; delete the
  preview app after merging, or it keeps serving the charts of the week the branch was cut. Note for next time:
  Streamlit Cloud serves `main` only, so pushing a branch and rebooting the app changes nothing. The app is
  `st.navigation` with callable
  pages at the foot of app.py. Weekly Markets is `default=True`, so it keeps the root URL and links shared
  before the split still work; the others are /world, /india and /rbi-sentinel, and `st.set_page_config` on a
  non-default page titles the browser tab "World · The Economics Hub". The navigation is `position="hidden"`
  and drawn by hand: a `st.container(key="ehnav", horizontal=True)` of `st.page_link`s where the tab bar was,
  because Streamlit's own sidebar navigation would hide behind the collapsed sidebar and its top navigation
  would sit above the masthead. CSS `.st-key-ehnav` copies the old tab bar (uppercase Inter 0.80rem, navy
  underline on the current page): it must zero Streamlit's negative element margin, or the sideways-scrolling
  row clips that underline. Measured against the old bar: identical label positions (82/229/297/352 px) and
  1px of vertical difference. Each tab body became `page_weekly/world/india/rbi()` unchanged; no tab shared a
  variable with another. Only one page's charts now load per visit, instead of all four.
- **Insights:** `get_insight(filename)` strips the `NN_` prefix (`09_vix_trend.png` → `vix_trend`)
- **Chart widths (20 Sep 2026):** `use_container_width` fits a chart to the page and the layout is `wide`, so on a
  1,500px desktop the RBI charts came out 1,339 × 800 and the Weekly snapshot table 882 × 1,456 — the owner and a
  reader both called them out of proportion. `_render_capped(chart, cap)` puts a chart and its insights toggle in a
  `st.container(key=f"{cap}-{slug}")` and the CSS caps that key: `CAP_WIDE` 940px (2:1 time series), `CAP_SQUARE`
  540px (the radar), `CAP_TABLE` 660px (`_render_summary`, the Weekly snapshot). Used by every RBI chart from
  Sentiment Over Time down. The container needs `width: 100%` as well as `max-width` — with auto margins and an
  auto width a Streamlit block shrink-wraps instead of filling the cap — and the image rule needs `!important`,
  because Streamlit measures the container and writes the pixel width into the image's own `style` attribute.
  No phone rule is needed: `width: 100%` is the smaller of the two below the cap. Grid charts (`_render_grid`,
  two per row) were left alone; on a very wide monitor they still stretch.
- **RBI page:** header, stance meter, source documents with per-document scores, methodology
  expander, decision strip (policy rate, sentiment, RBI projections, next meeting), executive
  summary with six takeaways, then charts 02, 03/04, 05, 07
- **Admin panel:** sidebar pipeline controls appear only when `PIPELINE_KEY` is in local
  `.streamlit/secrets.toml`. Never add it to Streamlit Cloud.
- **Streamlit is pinned to 1.50.0.** Newer versions change the page structure the custom CSS targets.
- **Cloud quirk:** after a push, Cloud pulls the files but keeps the running process, so `app.py` and the
  modules it imported keep their old code. `app.py` re-reads, when their files change, `config.insights`,
  `config.resources`, `config.analysis`, `config.world_settings`, `config.weekly_settings`,
  `config.news_settings`, `config.soe_settings`, `config.signals_settings`, the caption code in
  `charts/loader.py` and the RBI brief (`_fresh_config`, `get_insight`, `_chart_title`). Anything else needs
  Manage app → Reboot.
- **Search and chart links:** the search box under the tabs searches every page's captions
  (`_search_index()`); a result, or a link ending `?chart=<slug>` (the key with hyphens), scrolls to
  `#chart-<slug>` on its page.
- **Hero charts:** the India Economic Snapshot table and the RBI stance meter sit in `CAP_HERO` containers
  (600px, left-aligned) beside their text; `CAP_WIDE` 940px, `CAP_SQUARE` 540px and `CAP_TABLE` 660px cap the
  others (below).
- **Footer and page end:** `st.container(key="ehfoot")` after `current.run()`; Streamlit's 10rem bottom padding
  is removed, and a collapsed sidebar's 2px border is zeroed so pages are centred.

---

## 10. CI, secrets, setup

### Workflows

Portfolio Lab also runs `portfolio_refresh.yml` on Wednesday/Saturday at 10:45 UTC; see §0.3.

| Workflow | Schedule (UTC) | Command | Commits |
|---|---|---|---|
| `weekly.yml` ("Weekly Markets Generator") | Sat 06:00 | `generate_weekly.py --mode dashboard`, `generate_market_matrix.py` (required), restores the headline pool, then `generate_news.py` (optional: `continue-on-error`, 8 min limit), then `generate_signals.py` (optional, 10 min limit), keeps the last 4 weeks | `assets/weekly/` (charts + `market_matrix.json` + `news.json` + `signals.json`), showcase |
| `headlines.yml` ("Headline Collector") | every 4 h at :41 | `generate_news.py --collect` into the headline pool (Actions cache only; previous copy deleted) | nothing |
| `rates.yml` ("Central Bank Rates") | Mon–Fri 06:30 and 21:00 | `generate_macro.py --rates-only` (strip, policy-rate cells, rate cycle chart into the newest `assets/macro/` edition; writes nothing when no rate changed) | `assets/macro/`, both PBoC rate ledgers |
| `macro.yml` ("World Generator") | Sat 10:00 | `generate_macro.py --mode dashboard` (fails on stale/failed sources), copies PNGs + `world_snapshot.json`, keeps the last 4 months | `assets/macro/`, showcase |
| `india.yml` ("India Dashboard Generator") | Sat 08:00 + manual (`skip_fetch` option) | GVA/General IIP/industry IIP/monthly PLFS tests and updates, NSE updates, CPI tests/update/bridge/items, REER/vulnerability, generation, RBI briefing, copy/prune; see §0.1; keeps the last 4 months | `india_macro.db`, NSE stores, CPI/main/contributions/items, WSS/REER/external CSVs, MoSPI activity CSVs/raw archives, GVA/IIP archives, `assets/india/` and showcase |
| `rbi_monetary_conditions.yml` ("RBI Monetary Conditions Daily") | Daily 15:10, including weekends + manual; 20:40 IST | `python -m data.fetchers.rbi_money_market --refresh-recent --overlap 10`, then targeted `python -m charts.india_charts.india_monetary --refresh-current` only on data change | only `data/stores/india/rbi_money_market.csv` and the two current-edition monetary PNGs, only when changed; local implementation, deployment pending |
| `rbi_sentinel.yml` | weekdays, see §8 | `generate_rbi_sentinel.py --auto`, keeps the last 4 months of charts | `rbi_sentinel.db`, `assets/rbi_sentinel/`, live log |
| `keep_alive.yml` ("Keep Streamlit App Alive") | 00:00, 10:00, 20:00 | `.github/scripts/keep_alive.py` visits the app so it doesn't hibernate | nothing |

GitHub often starts scheduled runs 1–3 hours late. Scheduled workflows in a public repo are
disabled after 60 days without repository activity; re-enable them on the Actions tab.

**Start a workflow by hand with Actions → the workflow → Run workflow → `main`, never with Re-run.** A
re-run reuses the commit of the original run, so its final `git push` is refused once `main` has moved
on. `weekly.yml`, `macro.yml` and `india.yml` push with a plain `git push`, so two of them started together
can collide the same way (on 21 Sep 2026 World collided with India's push, then failed again on Re-run).
`rbi_sentinel.yml` already pulls with `--rebase` and retries three times; copying that into the other three
was offered on 21 Sep 2026 and the owner declined: start runs one at a time with Run workflow instead.

#### Daily monetary refresh and Saturday coordination

The owner approved a standalone daily monetary workflow on 8 Oct 2026. It is implemented and locally
validated but **not yet committed, pushed or triggered**. Include the existing monetary CSV, modules,
tests/fixtures and current assets when publishing this work; several are still untracked in the working tree.
Saturday retains its 08:00 UTC cadence and full-dashboard responsibilities, reading the latest canonical MMO
CSV naturally. Its only changes for this addition are the shared lock and latest-branch checkout.

Both India workflows use `india-dashboard-${{ github.ref }}`, `cancel-in-progress: false`, `queue: max`.
Queued runs wait without cancelling an active or older pending India run. Checkout explicitly uses
`${{ github.ref_name }}` after acquiring the slot, so a queued Saturday run does not overwrite newer daily
assets from an obsolete checkout. This serializes the two India workflows only; other workflows can still push.

The collector re-fetches from the tenth-most-recent stored operations date through today's IST date.
Official revisions merge by operations date; later release/retrieval precedence cannot undo a newer stored
release. A retrieval timestamp alone is not a data revision: unchanged economic values and provenance
preserve the prior CSV bytes and skip chart rendering and committing.

Before atomic CSV replacement, validate the entire staged merge: unique chronological dates, finite required
numbers, valid policy values for WACR, finite spreads calculated by the exact formula in §6, no positive-volume
missing WACR, official URLs, and no backwards latest date. Bad/challenge/malformed pages, empty overall fetches,
invalid merges and write failures fail closed, preserving the prior CSV and live charts. A validated empty
current-month archive before its first release is legitimate; previous-month overlap still supplies observations.
Empty historical archives fail rather than silently masquerading as no new data.

Observed MMO release lags were 1–4 calendar days. Warn when the latest operations date is older than 3 days;
fail before canonical replacement when older than 7. The wider failure threshold allows weekends, holidays
and ordinary publication delays; it does not fill missing observations. An unchanged, acceptably fresh dataset
is a successful no-op. Source failure and excessive staleness are explicit failures, not no-ops.

When data change, stage-render only the two PNGs (§6). The commit step stages those exact current-edition
paths plus the canonical CSV, checks `git diff --cached --quiet`, and commits **Update RBI monetary conditions**
only for a non-empty diff. Rebase/push retries up to three times accommodate unrelated branch updates;
conflicts fail without automatic resolution or force-pushing. Render failure prevents the commit step.
This job installs only pandas, NumPy, Matplotlib, requests and Beautiful Soup, uses the automatic
`GITHUB_TOKEN` with `contents: write`, and has a 25-minute limit. No LLM/model calls, paid API keys,
Sentinel database, macro database, full India generation, pruning or briefing updates.

### Secrets
| Name | Where | Used by |
|---|---|---|
| `FRED_API_KEY` | GitHub Actions secrets, Streamlit Cloud secrets, local `.env` | weekly, World, india |
| `ANTHROPIC_API_KEY` | GitHub Actions secrets, local `.env` | RBI Sentinel scoring |
| `PIPELINE_KEY` | local `.streamlit/secrets.toml` only | shows the admin panel |
| `GITHUB_TOKEN` | automatic | workflow commits, RBI issue |

### Local setup
```bash
cd ~/Documents/economics_hub
source .venv/bin/activate        # Python 3.11.18; setup/rollback details in §0.3
pip install -r requirements.txt
streamlit run app.py
for f in tests/test_*.py; do PYTHONPATH=. python "$f" > /dev/null || echo "FAILED: $f"; done
```
The app reads `assets/` first and falls back to `output/` for local previews.

### Streamlit Cloud
The app is named **Monetaria**, at <https://monetaria.streamlit.app/>.
share.streamlit.io → repo `shreyasxi/the-economics-hub`, branch `main`, file `app.py`.
Secrets: `FRED_API_KEY` only.

### README showcase
Six charts at fixed names in `assets/readme_showcase/`, refreshed by the workflows: `weekly_summary_table.png`,
`weekly_crude_curve.png` (weekly), `macro_cape.png`, `macro_oecd_cli.png` (macro), `india_interest_revenue.png`,
`india_expenditure_quality.png` (india).

---

## 11. Known issues

1. **World manual cells.** Manufacturing PMIs (US, euro area, UK, Japan, China), China unemployment and
   China 10-year have no free API and show "awaiting entry" until keyed in (`data/processors/world_manual_entry.py`). (The old Macro Pulse cron bug — `0 8 8-14 * 6`
   running daily on the 8th–14th — was fixed on 15 Sep 2026 by the weekly Saturday schedule.)
2. **RBI fact-extractor coverage:** `tests/test_rbi_rate_decisions.py` already covers stored decisions,
   chained extraction and reverse-repo disambiguation. Extend fixtures for new wording when needed; tests are
   no longer wholly deferred. This documentation refresh did not rerun them.
3. **21 old RBI documents** have no cached page and no cycle; they are logged as skipped every run. Expected.
4. **`meeting_composites`** stores one row per document date; charts group by policy cycle.
5. **EM FX tickers** (`BRL=X` etc.) can be stale at weekends; weekly change uses 30 days of data.
6. **No chart explanation** for the two summary tables, Weekly "Market Snapshot" and "India Economic Snapshot" (by design).
7. **CAG fiscal data** ends Feb 2026 in the workbook; Mar 2026 (provisional) to Aug 2026 and BE 2026-27 are in
   `data/inputs/cag/cag_manual_accounts.csv` (BE from Budget at a Glance via PRS; July FD and total spending match CGA press
   reports). GDP 2026-27 is KPMG's rounded ₹393 lakh crore — replace with the exact Budget at a Glance figure.
   Financing and current-year interest/revenue rows (Apr–Aug 2026 and BE 2026-27) are in the same file. Next owner task: add any newer CGA accounts and financing rows after checking the
   official release. FPI coverage is dynamic; inspect `data.processors.india_manual_entry status` rather than relying
   on an old month recorded here.
8. **India source availability:** MoSPI/NSE endpoints can fail or change schema. Failed optional refreshes
   gate the affected chart and remove stale published artifacts; check source status journals and workflow logs.
   The official main CPI bridge covers Jan 2024 onward. Older legacy DB rows are not canonical CPI history;
   do not use FRED/OECD India CPI or silently extend the chart into those rows.
9. **Second y-axes remain on nine older charts** — Weekly 11 (credit spreads), 14 (copper/gold), 22b (EM stress),
   25 (India VIX), 26 (ETH/BTC), 28 (BTC vs M2); India 07 (expenditure quality), 17 (trade); RBI 05. The owner's
   rule for new and redesigned charts is one axis.
10. **`28_btc_global_m2` plots US M2** (FRED M2SL), not global M2; the file name is wrong, the caption is right.
11. **Unused code:** `chart_macro_em_vulnerability`, `chart_bdti_branded_screenshot` and `chart_hormuz_exposure` in
    `generate_macro.py` are never called. Nine `CHART_INSIGHTS` keys have no chart any more (`agflation_pipeline`,
    `india_credit`, `india_repo_rate`, `labour_market`, `macro_em_vulnerability`, `rbi_governor_divergence`,
    `stablecoin_mcap`, `us_yield_trend`, `wage_growth`). Harmless.
12. **Workflow push collisions** — see §10. Daily monetary and Saturday India publication now share a lock
    in the local implementation; unrelated workflows still need care. The daily job rebases/retries, while
    existing Weekly/World/Saturday push behavior is otherwise unchanged.
13. **Analysis page "why" lines** in `config/analysis.py` are drafts written for the owner to rewrite.
14. **`make_chart.py` moved from the project root into `charts/`** (owner, 21 Sep 2026; its `PROJECT_ROOT` is now
    `Path(__file__).resolve().parents[1]`, so it still finds the house style and writes to `output/custom/`).
    The historical uncommitted note is not current deployment evidence; the directory map uses the new path.
15. **Daily monetary deployment pending (8 Oct 2026):** local implementation and offline simulations pass;
    no deployment is established by local files. An earlier broader India test run reported the unrelated
    `test_gva_failure_still_persists_independent_monthly_source` failure: expected exports 35, existing trade
    supplementation supplies 43.81. This is outside the daily monetary workflow's focused test gate;
    its present status requires a fresh test run.
16. **Macro-card heights (9 Oct 2026):** commentary changed locally with CSS and card HTML unchanged.
    Dashboard inspection found no overflow, but text-sized grid rows changed height. Exact previous card
    heights were not preserved; do not describe the copy change as pixel-identical.

---

## 12. Rules for anyone (or any model) changing this code

1. Never use mock, placeholder or invented data. If a key or source is missing, the run fails.
2. All visual constants come from `EconStyle`; save with `EconStyle.save_chart`.
3. Every chart: top rule, title + subtitle, source line, watermark.
4. A new weekly/World chart needs a generator function, a `dashboard` **and** `newsletter` title,
   a place in `WEEKLY_SECTIONS` (Weekly) or a file name matching an `app.py` section keyword (World, India; §5.3),
   and a `config/insights.py` entry.
5. A new RBI chart: module in `rbi_sentinel/charts/`, call in `pipeline.run_generate_charts()`,
   section in the RBI tab, insight entry, and update the expected set in `tests/test_rbi_charts_current.py`.
6. Keep `# ── EDIT for each Substack issue ──` markers on newsletter titles.
7. No emoji in print/log output or chart text (the existing ℹ️ expander label is fine).
8. Insight text: objective, analyst tone, plain English; no "we" — it is an individual project.
9. `output/` is never committed; `assets/` is what goes live.
10. Don't change `weekly.yml`, `macro.yml` or `india.yml` without explicit instruction.
11. Never add `PIPELINE_KEY` to Streamlit Cloud.
12. Never add model calls to scheduled RBI runs beyond scoring new documents; test RBI changes
    with `RBI_SENTINEL_DB` pointing at a copy, never the real database.
13. Be precise about claims: say what a chart shows and what it doesn't.
14. Ask the owner before any commit, merge, push or workflow run. Structural changes (layout, navigation,
    workflows) go on a branch, with screenshots at desktop and phone widths before merging.
15. Streamlit is pinned to 1.50.0. Custom CSS in `st.markdown` needs `!important` (Streamlit's own `h1`/`p`
    styles win otherwise), and a `$` in page text must go through `_esc()`.
16. `docs/` stays local: never commit or publish it.
17. Don't try to get past CAPTCHAs or bot walls (rbidocs.rbi.org.in, some publishers): use the pages that
    answer normally, or ask the owner.
18. Keep this file current when something it describes changes, and add a line to §13.

---

## 13. History — what changed and why

**Central bank rates outage (30 Dec 2026).** Every `rates.yml` run failed from 23 Dec because the BIS API
answered 503, and one failed source stops the whole write. The published rate cycle stayed at 7 hikes for December
when the count was 13, and the web edition lost the BoJ path and the real policy rates table. `fetch_bis_policy` now
falls back to the BIS bulk file (same 41 series since Dec 1999, checked against the flat file; hike and cut counts for
all 323 completed months match the API's). `macro.yml` had not published since 5 Dec (a test on 13 Dec, an unread cause on
19 Dec, the BIS on 26 Dec): its generate step now tries twice, ten minutes apart. Failed sources are printed as public
error annotations on the run page (`report_problems`). The UK 10-year limit is 21 days, because the Bank of England
stops its yield curves from 18 Dec to 4 Jan. The RBI now posts each Bulletin as PDFs first and the web tables days
later; its document server asks for a human check, so REER (Table 37) waits for the web tables.

**Web prototype: India and RBI Sentinel tabs (13 Dec 2026, same branch, uncommitted).** The owner asked
for India and RBI Sentinel as separate tabs beside the Weekly page. `web/` now builds three pages that share
one template (`src/page.html`) and kit (`src/js/charts.js`, `src/js/page.js`):
- `index.html` is the Weekly page.
- `india.html` has 33 figures in seven sections. `web/export_india.py` reads them through the India
  dashboard's own loaders and stores.
- `rbi.html` covers the latest meeting, the tone since 2016, the sub-dimensions, an archive of all 63
  meetings and the live test log. `web/export_rbi.py` reads the Sentinel database read-only.
- The chart kit gained column charts (stacked or grouped, with overlays and legends).
The Streamlit app, generators and workflows are untouched.

**Web prototype: Global tab, paired charts, RBI signals (13 Dec 2026, same branch, uncommitted).** The owner asked for the World charts on the weekly page, compact side-by-side charts instead of full-width ones, bolder trend lines in the categorical colours with a thin border, and a better-organised RBI Sentinel with analysis a veteran would use. The Weekly tab is now Global: `web/export_world.py` writes `world.json` and `web/src/js/world.js` adds its figures to the Global sections and as three new ones (world economy, US economy, equity and country risk premiums), 38 figures in all. Every chart on the three pages now sits in a pair; only tables, card grids and the archive run full width. Data lines are drawn bold with a darker edge and a paper halo, in the categorical colours. RBI Sentinel has a new section, 'What the language foretells': the next decision by the tone of the meeting before (against the tone once in 62 meetings), lead time before policy pivots (four of five, median two meetings), the real repo rate on the MPC's own CPI projection, and split votes (no signal: 38% against 34%). Preview republished as version 1797172020-082c.

**Web prototype: byline, footer and About tab (13 Dec 2026, same branch, uncommitted).** The owner asked for their name on the site (for job applications), a footer like the Streamlit one and an About section. Every page now has "Researched and maintained by Shreyas Urgunde" under the nameplate (linked to the academic site), a Subscribe link in the top bar, author metadata, and an inverted footer with tagline, Subscribe button, Sections / The project / Connect columns, © line, licence and legal text, all read from config/resources.py. The email link ("Email me", from FOOTER_COLUMNS) is shown at the owner's request; SHOW_EMAIL in web/build.py turns it off. A fourth tab, About (web/export_about.py, web/src/js/about.js), shows the INTRO in the owner's words with an author card, the Substack essays from config/analysis.py PINNED, the METHODS (Weekly Markets and World renamed to the Global page's names) plus the web edition's chart rules, and the SOURCES with used-here tags. Preview republished as version 1797173675-7a7b.

**Web edition pushed and on GitHub Pages (13 Dec 2026).** At the owner's request, web/, design/tokens.json and a new workflow, .github/workflows/web_edition.yml, were committed (8900e006) and pushed as branch redesign/monetaria-site; main is unchanged, and the branch merges only when the owner is happy. Hosting is GitHub Pages for now (https://shreyasxi.github.io/the-economics-hub/, replacing the old site/ landing page still served from September); Cloudflare with a domain may follow. The workflow runs on each push to the branch: it copies assets/ and data/stores/ from main, runs the five web exports and build.py, and deploys web/dist/. A failed export stops the run and leaves the last good site up. The first run built cleanly, but the deploy was refused because the github-pages environment allowed only main; the owner must add the branch under Settings -> Environments -> github-pages. Workflows on a non-default branch cannot be scheduled or started by hand, so refreshes come from a push or a re-run. The owner added the branch and re-ran it, and the site went live (attempt 2 succeeded; all four pages are served, 38 figures on Global, no console errors). Substack answers 403 to GitHub Actions for both its archive and its RSS feed, so the CI-built About page shows the newsletter links but no essay cards. Repository Checks also ran and failed. The same 12 tests fail on main at dd75401e, and the workflow has failed on main since at least 30 Nov; the push added no failures.

**Web edition: chart notes, central banks, sectors (13 Dec 2026, local, not pushed).** The pill-shaped chart subtitles were a class clash: the new footer's Subscribe button and the figure description both used `.fsub`. The button is now `.subbtn`. At the owner's request, every figure description now sits behind an (i) button beside the title: hover on a desktop, click or tap to pin, Escape to close. Axis labels in line charts are drawn above the lines with a paper halo. Central banks was rebuilt as two pairs: a sans-serif policy table (rate, 12-month change, last move, next decision, three-year sparkline in each bank's colour; it answers to its own width through a container query) with real policy rates (policy rate less latest CPI, the six scoreboard economies); then policy-rate paths since 2015 (world_snapshot._policy_rates via export_weekly, weekly) with the BIS rate cycle. China's 12-month change is left blank because its policy-rate tenor changed on 2 Nov 2026. Equities gained S&P 500 sectors (11 SPDR ETFs, total return, week, 3 months, YTD and past year, with an SPY mark) beside Europe's. CAPE now pairs with the S&P 500 implied ERP in Equities, and Country risk is three c4 charts. India's NIFTY sector chart gained a Week horizon from the stored NSE snapshot, used only when its closing levels match the 12-month chart's.

**Web edition goes daily (13 Dec 2026, local, not pushed).** At the owner's request the web edition refreshes every weekday: web_edition_daily.yml (for main; GitHub runs schedules only from the default branch) calls web_edition.yml on the redesign branch at 22:30 UTC Mon–Fri and 13:00 UTC Saturday; it commits nothing, so Streamlit is untouched. The build refreshes the NSE stores (India VIX, flows, gross TRI, sector snapshot, valuations) in the runner before exporting. Market series run to the latest completed session (export_weekly.last_session, WEB_AS_OF override), not the edition's Friday; the lead, headline and weekly unusual moves stay with the week to Friday. A 1D horizon was added to every ranked chart (indices, commodities, currencies, S&P 500, Europe and NIFTY sectors), both scoreboards (market matrix rebuilt each day; India matrix rebuilt from the TRI store) and the key figures; unusual moves gained a Day view (latest session over the RMS of the previous 756 daily moves). RSP/SPY and SPHB/SPLV are daily. "This week" reads "over the past week" when the latest close is not a Friday.

**Interactive web prototype (13 Dec 2026, branch `redesign/monetaria-site`, uncommitted).** The owner
confirmed that Streamlit stays the main, live project; the static site is an experiment on its own branch.
They also asked that the web site carry no PNG charts. `web/` now holds an interactive Weekly page drawn
from data:
- `web/export_weekly.py` reuses the fetchers and the JSON in `assets/`.
- `web/build.py` writes a single page and takes its colours from `design/tokens.json`.
- The page uses broadsheet type (Newsreader) on a research-note structure.

No change to `app.py`, the generators or the workflows. See `web/README.md`.

**House style v6 (13 Dec 2026, branch `redesign/house-style-v6`, not yet merged).** First step of the
redesign toward a static site called Monetaria in a research-note look (owner's decisions, 13 Dec). Added
`design/tokens.json` as the one source of colour, type and chart sizes; `EconStyle` reads it. Bundled Inter
(static cuts from Google Fonts' variable font). Removed figure frames, lightened grid and top rule, unified the
palette and moved up/down colours to blue/red. Positional palette picks (`CATEGORICAL_COLORS[i]`) were remapped
to keep each chart's meaning, and the colour constants in `generate_india.py` / `generate_macro.py` now point at
`EconStyle`. The Economics Hub wordmark is unchanged and stays bottom right on every chart.

**Month-end data update (30 Oct 2026).** Owner supplied China September unemployment 5.2%, India
September core CPI 4.3%, and China October month-end 10-year yield 1.66%. Imported the replaced DBIE
workbook through the production monthly/fortnightly parsers (109 combined months; latest October).
CGA September unaudited April–September figures entered in the existing manual CSV, with official
HTML sources and SHA-256 manifest archived under `data/inputs/cag/sources/2026-09/`. Fiscal deficit
₹714,413 crore reconciles to financing ₹714,412.96 crore; interest/revenue is 36.77%. Continue the
web-page/manual-CSV route for CGA updates; a future official workbook still takes precedence on overlap.


Dated notes kept for the reasons behind decisions, roughly newest first. Where they differ from §1–§12,
§1–§12 describe the current state. Section numbers in older notes (e.g. "§4", "§7") refer to this file's
earlier layout: pages were §4, the app §7, CI §8.

**Operating documentation and Weekly macro commentary** (9 Oct 2026, local only). Documented the
same-edition market matrix, official industry IIP/PLFS, CPI items, RBI external stores and current India
question-led layout. Corrected NSDL-only FPI and RBI PDF fallback descriptions. Weekly hero copy now uses
levels and interpretation; India inflation replaces monetary conditions, and Sentinel uses its stored
previous-meeting score. No new hero data dependency or styling edit; intrinsic card heights still changed.
Deployment and previously reported broader test failures remain unverified by this documentation update.

**India monetary charts and standalone daily refresh** (8 Oct 2026, owner-directed; local only, not
committed/pushed/run in Actions). WACR was finalized as one unsmoothed spread series with the complete
observed range, signed bps ticks, categorical fills and a muted vertical side guide; constrained axes and
diagnostic outlier labels/triangles were rejected. Banking-system liquidity reverses RBI's canonical sign
for display only, including its latest value and weekday average. The five unusual spreads on 7 Feb,
30 Mar, 18 Apr and 4–5 Sep 2026 matched retrieved official MMO releases and linked MPC rates; no source
discrepancy or canonical correction was found. The new daily workflow separates monetary freshness from
Saturday's broader dashboard, preserves unchanged CSV bytes, stages both charts before publication and
shares a serialization group with Saturday. Operating definitions and commands are in §6; CI contracts
and deployment status in §10, rather than a separate validation report.

**Central bank rates the day they are announced; the global rate cycle** (24 Sep 2026, owner's request; not yet
committed on that day). The owner noticed the BoJ's 18 Sep hike missing from the strip: BoJ and PBoC came from BIS,
which runs about a week behind (the Fed was already current through the FOMC statement). Asked for a script to run by
hand on a phone notification, the owner chose an automatic check instead, wanted every decision shown as soon as it
is announced (not when it takes effect), and switched China from the 1-year LPR to the 7-day reverse repo. Built: the
BoJ statement, ECB and BoE rate tables and PBoC notices as sources on top of the daily series (§6 World, central bank
strip), the sourced PBoC ledger, `rates.yml` with `--rates-only`, and the global rate cycle chart replacing "Where
each economy is heading" (the owner picked it from a list of alternatives: real policy rates, 2-year minus policy rate,
term spreads, supply-chain pressure, world trade, r − g, uncertainty indices).

**Analysis page, footer, smaller hero charts** (21 Sep 2026, owner's request; built on branch `feat/analysis-tab`,
**merged to `main` as 3660491 and pushed on 21 Sep 2026** after a second round of owner edits, below). Background: the owner asked for an "executive summary"
section and feared it going stale; the advice (see memory `analysis-page`) was cadence-free, dated views,
threads by theme, and an automated board that stays fresh without them.
- **Nav:** fifth `st.Page(page_analysis, url_path="analysis")` after RBI Sentinel; a hairline separator drawn by
  `.st-key-ehnav-analysis::before` (inside the link box, so the sideways-scrolling row does not clip it).
- **Page (`page_analysis`)**, header "Connecting the Dots" (config/analysis.py `TITLE`, `DEK`; the owner reworded
  the DEK to "the issues I am following across the markets"). No date in the header — the owner removed "Week to";
  the board's week is in its method popover ("The week to Friday …"). Three blocks with editorial Newsreader headers (`.an-head`, no cards):
  1. **Signal or noise** — reads `signals.json` from the newest weekly edition (`_load_signals`). Each series' week
     move ÷ root mean square of its weekly moves over the past 156 weeks; ranked by |multiple|; "Largest rise/fall
     since" = last earlier week at least as large the same way (10 years of history; ICE BofA spreads on FRED have
     only 3 years). Top 8 as rows with a diverging bar (blue #23609E up / orange #C95F18 down, validated against the
     ivory page for CVD + contrast), the rest in a disclosure table; method in a popover. The lede is counts only
     (n of 52 at ≥2×, on the one-decimal figure shown; and a group holding over half the top 8). Series that fail or
     have not traded (last price >4 days before the Friday) are left out and listed; >25% missing fails the run.
     First run (week to Fri 18 Sep 2026): quiet — USD/KRW +2.3% (2.0×) top; dollar broadly up the week of the Fed's
     16 Sep hike (DXY +1.1%, EUR/USD −1.15%, GBP/USD −1.1%); numbers checked against raw Yahoo closes.
  2. **What I'm watching** — `config/analysis.py WATCHING`: theme, why (my draft for the owner to rewrite), charts (a site chart by
     key via `_dashboard_chart`, searched in weekly/macro/india latest editions, linked with `?chart=<slug>`; or a
     saved image in `assets/analysis/` with source/url/date), links (paywall lock, "My essay" tag). Two samples:
     Iran war beyond oil (crude_oil_curve + EIA Brent chart, public domain), AI capex (market_breadth + Epoch AI
     capex-vs-cash-flow, CC BY 4.0 — screenshot cropped of its toolbar). All links verified 21 Sep 2026.
     **Owner's style rule (21 Sep):** no counters or numbering in this page's heads — the "2 threads" and
     "31 posts since 2021" metas, the "01" thread numerals and "Following since March 2026" were all removed, and the
     `since` field with them. Threads after the first are set apart by a rule (`.wt-head.is-later`).
     **Guard:** config/analysis.py is edited by hand, so app.py does not import it at start-up; `_analysis_config()`
     imports it lazily and a slip in it (SyntaxError, NameError) stops only /analysis with "This page is being
     updated" and the file's line number — every other page keeps working, even after a reboot.
     `tests/test_analysis.py` also rejects unknown field names ("paywal"), and its runner reports a KeyError or a
     bad date as a FAIL instead of stopping. The owner's how-to is in project_reminders.md, "Analysis page".
  3. **From the newsletter** — `_substack_posts` (st.cache_data 3 h; a failed read is cleared, not cached) →
     `shelf()` in `data/processors/substack.py`: PINNED slugs in order, led by the newest post marked New for `NEW_FOR_DAYS` (30), so a
     quiet spell never shows as a gap. **Trap:** the archive API returns fewer rows than asked (23 for limit=50), so
     it is paged by `offset=len(rows)` until a page adds nothing — the first count (29) missed two 2021 posts; there
     are 31. Covers go through `substackcdn.com/image/fetch/w_640,...` (one original is 5,760 px / 2.7 MB).
- **weekly.yml step (added 21 Sep 2026 with the owner's explicit approval):** "Rank the week's unusual moves" runs
  `python generate_signals.py` (no arguments: newest folder in output/weekly/, week to the last Friday) after the
  headlines step, `continue-on-error`, 10-minute timeout, `FRED_API_KEY`; "Copy charts to assets/" copies
  `signals.json` beside news.json or logs that the edition has no board. The first board,
  `assets/weekly/2026-09-20/signals.json`, was committed by hand with the owner's approval so the page was not empty
  until Saturday (a re-run gave an identical file apart from the build time). After a merge, reboot the Cloud app
  (app.py changes do not load on a push); config/analysis.py edits and new images need no reboot.
- **Footer** (every page, after `current.run()`, `st.container(key="ehfoot")`, `_footer_html`, links in
  `config/resources.py FOOTER_*`): black strip (#0B0D12), wordmark (Dancing Script "The" + Playfair caps — Dancing
  Script added to the Google Fonts import), Sections / The project / Connect (LinkedIn, GitHub, Instagram
  the.economics.hub, academic site, mailto the address already public on the RBI page), CC BY-NC 4.0 line (the repo
  LICENSE), "not investment advice", Back to top (`#ehtop` above the masthead, `scroll-margin-top: 8rem`). Full
  bleed by cancelling Streamlit's own gutter: `--eh-gutter` 5rem at ≥864px (46rem content + 2×4rem), 1rem below.
  `stMainBlockContainer` padding-bottom 10rem → 0 (that empty band was why pages "ended abruptly").
  **Trap fixed:** the collapsed sidebar keeps its 2px border in the flex row (translated off-screen but 2px wide),
  so every page sat 2px right of centre; `[data-testid="stSidebar"][aria-expanded="false"]` border → 0.
  No contact form, by the owner's choice (21 Sep): the Connect column is enough.
  **The underline is part of the logo** (owner, 21 Sep): `a.ehf-mark::after` draws a 1.5px rule the full width of
  the mark, ~0.6em below the caps baseline, as the chart credit's `WATERMARK_RULE = "under"` does; `.ehf-name` takes
  back its last 0.22em of letter-spacing (`margin-right`) so the rule ends at the B.
- **Sidebar:** the "CC BY-NC 4.0 · Not Investment Advice" line and the two rules above it were removed (21 Sep,
  owner) — the footer carries the licence now. Readers' sidebar ends at the three buttons; the admin-only Pipeline
  Control keeps its own rule. `.sb-rule-thin` went with it.
- **World and India charts without the underline:** they were drawn on 19 Sep, before the underlined wordmark
  (cb95cf8, 20 Sep). No code change is needed — the Saturday runs (india 08:00, macro 10:00 UTC) redraw them, or
  Actions → Run workflow on `main`.
- **Hero charts:** India snapshot table and RBI stance meter (+ its source documents) in `CAP_HERO` containers
  (`max-width: 600px`, left-aligned) and their rows changed from `[1.2, 1]` to `[1, 1]`: ~665 → 600 px wide at 1440.
- **Screenshots:** headless Firefox cannot go below a 500px window; phone views were taken inside a 390px iframe
  (a throwaway script), which lays out exactly as a phone does.

**Weekly — Equities** (added 18 Sep 2026, owner's request): `10a_sector_rotation_12m` sits beside the weekly
`10_sector_rotation`, ranking the same 11 SPDR sector ETFs by trailing-12-month return, so the week's move can be read
against the year's trend (this week Healthcare and Technology led while Energy fell 0.7%; over the year Energy leads at
+48%). Both charts share one `SECTOR_ETFS` dict, so they can never cover different sectors. **These are total returns**,
because `yf.Ticker.history()` adjusts closes for dividends by default — at a 12-month horizon that is not cosmetic:
Utilities read +1.5% adjusted against −1.2% on price alone, which moves it several places up the ranking. The chart,
its source line and its insight all say "total return". Equities now holds 7 charts, so the last one is centred.

**About, wordmark and captions — third pass** (20 Sep 2026, owner's three follow-ups; branch
`feat/long-history-charts`, **merged to `main` as 72e10fc and pushed**):
- **`/about` reworked** after the owner saw the sample. Removed: the standfirst, the "Last reviewed" meta in the
  header, the suggest-and-reviewed footer, the whole "Worth reading" section (kept in `config/resources.py`, not
  rendered — it is meant to come back) and "Updated every Saturday" from the masthead (`.insti-byline` deleted; the
  gap it held is now `.substack-center-container`'s top margin). The chart search box is hidden on this page only
  (`if current.url_path != ABOUT_PAGE.url_path`). "Data I rely on" became **"Data and where to find it"** with a lede
  explaining the `used here` tag: the list now serves researchers as well as crediting sources, so it carries portals
  this site does not touch (ALFRED, IMF, World Bank, ECB, Ken French, Cboe, EIA, SEC EDGAR, Union Budget, data.gov.in,
  PRS, EPWRF, JST Macrohistory, Penn World Table, Maddison, Our World in Data) in four groups. `used` flags were
  corrected against the generators' own `add_source` strings — Damodaran, Shiller, MoSPI, BIS, Eurostat and DGCI&S are
  all used and were marked otherwise. Every URL was checked (FRED/IMF/NSE/RBI refuse a bot but are correct).
  **Body text moved off Newsreader onto Inter** at 1rem/#24282F: the owner has objected to thin body type repeatedly
  and the serif was lighter on the stem than the site's own prose. `Data Architecture` moved out of the sidebar into
  "How it is built" as `resources.ARCHITECTURE` (`.about-arch-*`); the sidebar's `.sb-arch-*` CSS was deleted with it.
- **Chart credit is now a wordmark**, the owner having rejected the caps-only version as not modern: script "The"
  (Dancing Script, +2.5pt) on one baseline with letter-spaced "ECONOMICS HUB". Drawn by `EconStyle.draw_credit`, which
  packs the two parts with `HPacker`/`AnchoredOffsetbox` rather than placing them by hand — the script word's width
  depends on the face, and measuring it would have to happen after layout but before save. Nine treatments were
  rendered at real size first (temporary renders, not kept).
  **Trap found and fixed:** `MASTHEAD_FONTS` began with Cambria and Palatino, which exist on neither this machine nor
  the runner, so the credit resolved to **Georgia locally and DejaVu Serif in Actions** — two different wordmarks on
  one site. Both faces are now committed to `assets/fonts/` (with their OFL licences) and registered on import by
  `_register_bundled_fonts()`. The caps are Playfair Display, the site's own masthead face. Keep a font with **U+2009**
  last in the list: the tracking is built from thin spaces, Matplotlib falls back family-by-family for a missing glyph,
  and Georgia, Lora and Libre Baskerville all render that glyph as tofu when they are the only family named.
  Four places draw the credit — `add_source`, `summary_table.py`, and **two in `generate_india.py`** (the snapshot table
  at ~line 1187 and the fiscal-deficit chart at ~line 2142, both of which had kept the old 10–13pt near-black version
  and would have printed a bare "Economics Hub" once `WATERMARK_TEXT` lost its article). India charts pick this up on
  their next run; the committed PNGs still carry the old credit.
- **Captions** now come from a rebuilt `clean_title()` (`charts/loader.py`): an `_ACRONYMS` map so indicators keep their
  capitals (GDP, BTC, NIFTY, MVRV, MoSPI) and a `_TITLE_OVERRIDES` map for names a filename cannot give — ratios that
  need a slash, and the World page's `macro_` files. Overrides are shortened from the generators' own title dicts, so
  `btc_global_m2` reads "Bitcoin vs US M2": **the chart plots US M2 (M2SL), not global — the filename is wrong.**
  `_SEARCH_ACRONYMS` and `_search_title` in app.py were deleted; search and captions are now the same string.
  **Why the owner saw title case at all:** the caption CSS targeted `[data-testid="caption"]`, which Streamlit renamed
  to `stImageCaption`, so every caption had silently fallen back to Streamlit's 14px near-black serif. The selector is
  fixed and the captions are deliberately **not** upper-cased — capitals only read as acronyms in mixed-case text.
- `.about-grid` is four columns at desktop width (`minmax(250px, 1fr)`) so no group is orphaned on a row of its own.
- **Publishing, two traps.** First: merging to `main` is not enough to change a chart. `output/` is git-ignored and the
  app serves `assets/weekly/`, which only `weekly.yml` writes (regenerate → copy → commit → push). Merge first, then
  dispatch the workflow **on main**, or it regenerates with the old code. On 20 Sep the charts were published by hand
  instead — the same steps the workflow takes, including `generate_news.py` against the local headline pool and
  `prune_assets.py weekly` — so the site could be reviewed before Saturday.
  Second, and the one that cost an hour: **a push does not restart the Cloud app.** Files are pulled, the process is
  not replaced. So chart PNGs update (read from disk at run time) and config modules behind `_fresh_config` update,
  while `app.py` and everything it imports keep running the code they started with. The symptom is new charts under
  old captions and new copy in an old layout. `_chart_title()` now reads `charts.loader` through the same mtime-guarded
  reload, but the running process still had to be rebooted once (Manage app → Reboot) to pick that up.

**Weekly — second pass on the same branch** (20 Sep 2026, owner's five suggestions; branch `feat/long-history-charts`):
- `27_btc_gold_ratio` **rebuilt**: was two years of BTC/gold against a 52-week mean, which the owner called useless.
  Now "Bitcoin Priced in Gold": ounces of gold per bitcoin, weekly (`W-FRI`) since 2015, log scale, parity line, turns
  from `_turning_points(oz, 0.9)`. Bitcoin's price comes from Coin Metrics (Yahoo's BTC-USD only starts Sep 2014); the
  fetch is shared with chart 29 through `btc_cm`. Numbers: 0.27 oz in Jan 2015, parity crossed for good Apr 2017, highs
  14 (Dec 2017), 35 (Oct 2021) and 38 (Jan 2025), lows 2.6 (Dec 2018) and 9.1 (Jan 2023), now 18.3, i.e. 52% below the
  peak. **The point: two peaks four years apart are 9% apart**, and gold is +20% over a year while bitcoin is −31%.
  Start year 2015, not 2010: the full series is a 267,000x rise that flattens everything after it.
- `19b_commodities_vs_equities` gained NBER recession bands (`_recession_bands`, FRED `USREC`, read from the series so a
  future recession draws itself). **Trap:** an `axvspan` widens the axes, so bands drawn before the limits were set
  pulled the x axis back to 1970; the helper must be called last and restores the x limits it found.
- **Chart credit restyled** (`EconStyle.WATERMARK_*`): was 11pt bold serif in near-black, three points larger than the
  source line, so on a page of 40 charts the byline out-shouted the data. Now 7.5pt letter-spaced serif caps in #6B7280
  on the source line's baseline (matplotlib has no tracking, so `_watermark_label()` joins the letters with thin
  spaces). Alternatives were rendered for the owner (temporary, not kept); switching is two constants.
- `_render_grid` now opens one `st.columns` per **row** instead of one per section. Streamlit stacks each column
  independently, so a tall chart used to push everything below it in its column out of line with the next column.
- **New `/about` page** (`page_about`, registered in `st.navigation` but kept out of the four-tab row; reached from a
  centred small-caps link under the Substack button, `.st-key-ehabout`). All copy and both lists live in
  `config/resources.py`; the page only renders them. Sample content only — awaiting the owner's edits.

**Weekly — long-history charts** (19 Sep 2026, owner's request; branch `feat/long-history-charts`). Background
numbers were run first and the owner picked from a list:
- `23d_commodity_cycle` — S&P GSCI deflated by US CPI (CPIAUCSL), monthly averages, since 1984, average = 100, with
  highs and lows marked by `_turning_points` (a log swing of 0.45). `^SPGSCI` is the **spot** index: it kept 84% of
  its Jul 2008 level while GSG (futures total return) kept 48%. A month appears only once its CPI is out.
- `19b_commodities_vs_equities` (Cross-Asset Signals, owner's placement) — GSCI ÷ S&P 500, month-end, Jan 1984 = 100,
  log scale; the note ("lower than in N% of months") is computed. The ratio drifts down structurally (earnings
  compound, commodities track inflation), so the insight says it is context, not timing. Its 2008/2022 highs and 2020
  low came a month before US CPI inflation peaked/bottomed; the 1999 low did not line up (CPI bottomed Mar 1998).
- `23c_commodities_breadth` extended to 2008 (Brent's Yahoo history starts Jul 2007). Gold and oil were **not**
  overlaid (owner agreed): since 2008 breadth has ~0 correlation (−0.10 to +0.06) with the next 3/6/12 months of the
  basket, gold or Brent, and the old insight's "mean-revert from extremes" line was removed. Per-member 200-day
  status with `ffill(limit=5)`: Yahoo's PL=F has 60-day holes in 2007–09, and on those days the share is of the 12
  that traded (never fewer). 18 years of a 13-member daily share is a smear, so the heavy line is a 63-day average and
  the daily reading is drawn faintly; captions have their own bands above 100 and below 0.
- `15_stock_bond_correlation` now from 2002 (TLT's launch), one reading a week on the line, 2021+ shaded; shares of
  days above zero are counted on daily readings: 13% in 2002–20 vs 62% since 2021.
- `10c_india_sector_rotation_12m` — NSE `allIndices` carries `oneYearAgoVal`/`date365dAgo`, so no backfill was needed;
  `fetch_nifty_sector_changes` (renamed from `fetch_nifty_sector_weekly`) returns week and year changes from one
  snapshot shared by both NIFTY charts. **Price return** (NSE sector indices exclude dividends) — the subtitle says
  "not total return". EM & India was reordered so the two NIFTY charts pair like the S&P ones. NSE works from GitHub
  Actions (the 19 Sep weekly run drew `10b`).
- `29_btc_mvrv` — `data/fetchers/coinmetrics_fetcher.py`, Coin Metrics community API (`CapMVRVCur`, `PriceUSD`; free,
  no key; `CapRealUSD`, `NVTAdj`, `SplyAct1yr` are paid — 403). Glassnode's API/CLI needs the ~$999/month plan, so it
  was not used. Starts 2011: Jul–Dec 2010 reads up to 146. **The "MVRV > 3.5 = top" rule broke:** cycle peaks fell
  7.7 (2011) → 5.9 (2013) → 4.7 (2017) → 4.0 (Feb 2021) → 2.8 (Mar 2024); the Nov 2021 and Oct 2025 price tops came
  at 2.85 and 2.29. The chart dates the last reading above 3.5 and labels every high MVRV later more than halved from.
- Sidebar Data Architecture: Weekly row now "Yahoo Finance · NSE · FRED · Coin Metrics" (FRED had been missing).

**Weekly — Cross-Asset Risk & Breadth** (changed 16 Sep 2026): the SPY/TLT ratio was cut. It only ever rose (6.0 to
9.5 over two years) because TLT is driven by long rates, so the ratio climbed whenever yields rose — even during an
equity selloff — which made it a risk gauge that never signalled risk-off, and it duplicated SPHB/SPLV. Replaced by
`15_stock_bond_correlation` (60-day rolling correlation of SPY and TLT daily returns, three years, shaded either side of
zero: below zero bonds hedge equities, above zero they fall together — the 60/40 question, and nothing else on the
dashboard answers it) and `15b_defensives_cyclicals` (XLP+XLU+XLV against XLY+XLK+XLI, both baskets rebased to 100 two
years ago, with a 26-week mean). The section is now correlation, defensives/cyclicals, SPHB/SPLV, RSP/SPY breadth; the
owner also flagged `23_brent_wti_spread` as near-useless (Brent is structurally above WTI; the spread sits in a $2–5
band).

**Weekly — Commodities** (changed 16 Sep 2026): `23_brent_wti_spread` cut for the reason above and replaced by three
charts the owner picked from a list of ten.
- `23_crude_oil_curve` — the WTI futures curve. The ladder is built by walking forward from the current month over
  Yahoo tickers `CL<month-code><yy>.NYM` (month codes `FGHJKMNQUVXZ`), keeping every contract that still returns data
  and stopping at 15. The nearest month is usually already expired (the front contract expires mid-month), so the
  fetcher's "no data" warning is swallowed inside the probe loop and one summary line is logged instead. Today's curve
  and the same contracts a month ago; the band between the curve and a flat line at the front-month price is shaded, so
  the backwardation/contango gap is drawn rather than left for the reader to subtract. The verdict label is anchored
  inside that band in data coordinates, so it follows the band if the curve flips into contango.
- `23b_gold_real_rates` — gold against the 10-year TIPS real yield as a **path**, one step per quarter over ten years,
  split at Jan 2022 and coloured blue (correlation −0.95) and maroon (+0.49). Single pair of axes, so it honours the
  no-dual-axis rule; quarterly rather than monthly because real yields have been range-bound since 2023 while gold
  doubled, which piles monthly points up as horizontal noise on a near-vertical path. Points are labelled by quarter so
  the last one is not misread as a spot price (Q3 2026 averages $4,298 against ~$4,390 spot).
- `23c_commodities_breadth` — share of 13 energy, metal and agricultural futures above their own 200-day average.
  **Gotcha found and fixed here:** `price > rolling(200).mean()` evaluates to `False`, not `NaN`, during the warm-up, so
  comparing first and calling `.dropna()` afterwards published eleven months of a fabricated 0% reading. The average is
  now dropped to its valid index *before* the comparison, and four years of prices are fetched to show three years of
  breadth. (Superseded 19 Sep 2026: now since 2008 with a per-member mask — see below.)

All three are named to match the existing `commo_kws` in app.py (`oil`, `gold`, `commodities`), so they route into the
Commodities section without an app.py change; "Other" is empty again.

**Stale charts on localhost** (fixed 16 Sep 2026): `charts/loader.py` serves the newest dated folder across *both*
`assets/` and `output/`, and `generate_weekly.py` wrote into an existing same-day folder without clearing it. A chart
deleted from the code therefore kept appearing on the dashboard — drifting into the "Other" section once its filename
stopped matching any section's keywords — which is how the owner was still seeing SPY/TLT after it was removed.
`get_output_dir()` now unlinks the folder's PNGs before a run. Local `output/` folders outrank `assets/`, so localhost
shows the newest local run while Streamlit Cloud (no `output/`) shows the newest committed edition.

*Historical revision record — 2026-09-21 by Claude Opus 5 — Sixteenth pass: reorganised for readers without the code: a
"read this first" section (§0), a chart-by-chart index with each chart's function and data (§4), step-by-step
recipes for changing charts, captions, sections and data points and for publishing (§5), current-state notes
for Analysis, About and the footer (§6, §9), known issues added (§11), rules added (§12); corrected four pages
to five, "a push redeploys" to what a push does and does not update, the masthead description, the README
showcase list, and recorded `make_chart.py`'s move to `charts/` with its path fix (§11). The same day: the Analysis page, footer and smaller hero
charts were merged (3660491), the licence line left the sidebar, and the World run's push failures were
traced to re-running an old run while India pushed (§10). Fifteenth pass: the About page reworked to the owner's eight points and its
body type moved onto Inter; Data Architecture moved out of the sidebar; the chart credit rebuilt as a script-and-caps
wordmark with both faces committed to `assets/fonts/` (local and CI had been drawing different credits); chart captions
rebuilt from an acronym and override map after finding Streamlit had renamed the caption testid; branch
`feat/long-history-charts` merged to `main` (§4). Fourteenth pass: four long-history Weekly charts (commodity cycle,
commodities vs equities, NIFTY 12-month rotation, BTC MVRV via Coin Metrics); breadth and stock-bond correlation
extended to 2008 and 2002 (§4). Twelfth pass: masthead rebuilt around three unalike levels
(§7) and the sidebar coverage line rewritten; `local/` moved to `docs/templates/rbi_sentinel/` and its
`.git/info/exclude` entry removed; the Obsidian vault `economics_hub_vault_v2` (9.1 MB) deleted, its seven
notes kept in `docs/vault_archive/` (since removed); a trailing-12-month S&P sector chart added beside the weekly one; a
research write-up for RBI Sentinel was drafted as `RBI_SENTINEL.md`, then deleted at the owner's request in
favour of the website page at shreyasxi.github.io/economics-hub (which the README now links to — do not
restore the file without repointing that link). That website page was rewritten the same day: it had claimed
the Sentinel "captures one of the most consistently mispriced signals in emerging market fixed income" and
that tone "tends to precede actual rate moves", which its own research contradicts, and it still named Claude
Haiku, 30 meetings, seven sub-dimensions and a 0.25/0.75 fusion. Eleventh pass: the four sections became four pages with their own URLs
(§7), built on a branch, previewed as a second Cloud app pinned to that branch, then merged into `main`; Streamlit
Cloud serves `main` only, so pushing a branch and rebooting the live app changes nothing. Tenth pass (17 Sep): The
Week in Headlines is collected through the week — `headlines.yml` runs `generate_news.py --collect` every 4 hours
into a pool held in the GitHub Actions cache (8 days, never committed), `weekly.yml` restores it before ranking, and
selection gained "days in the news", a plain-report-over-explainer preference and exclusions for closing reports and
stock chatter (§7, §8). Ninth pass: Weekly Commodities rebuilt (Brent–WTI out; crude futures curve,
gold-vs-real-rates path and commodity breadth in), and the generator now clears its output folder so deleted charts stop
reappearing under "Other". Eighth pass: EM dollar chart extended to the extreme movers. Seventh pass: OECD CLI redrawn as a ranked chart of all 17 countries; regional ERP redrawn as a strip plot and ratings-vs-markets as a diverging gap chart (owner tired of dumbbells, wanted the chart to do the talking); a World Bank "Long View" section was built and then removed the same day at the owner's request ("they just don't make sense in my project" — annual data on a markets dashboard would confuse readers; do not rebuild it without being asked); Weekly and World standfirsts rewritten; chart-insight expanders restyled (no icon, hairline rule, larger body text) — note that `.main`-scoped CSS has done nothing since the Streamlit 1.50 upgrade, so the chart-card shadow and the top-padding rule are dead and were left alone. Sixth pass: Country Risk section (Damodaran country and regional equity
risk premiums, ratings vs markets). Fifth pass: tab header for Weekly and date bars removed from all tabs;
US summary table retired (macro.yml showcase now copies the CAPE chart); India table renamed "India Economic Snapshot";
claims and excess CAPE yield panels in maroon (`EconStyle.LINE_MAROON`). World tab fourth pass: OECD CLI as small multiples, Sahm chart dropped,
US Equity Valuations section added (Shiller CAPE and excess CAPE yield, Damodaran implied ERP). Third pass (15 Sep): Weekly-weight lines and labels on inflation and EM
charts, labour chart renamed with payrolls badge, Brent in rupees removed. Second pass: inflation and labour charts
redesigned (smooth monotone lines, two-panel labour chart), China chart removed, Emerging Markets section added (EM
yields, dollar vs EM and the rupee), strip/calendar/scoreboard polish. Before that: Macro Pulse rebuilt as the World tab (central bank strip, scoreboard,
regime chart, calendar; overlapping and low-signal charts retired; CPI gap and table colour bugs fixed; weekly schedule);
India tab renamed "The Indian Economy". Earlier the same day: merged instructions.md; folder reorganisation; 4-edition
limit; mock data removed; monthly FPI from DBIE; NIFTY IT moved to India; RBI rate rows normalised.*
# Global government bond yields

World section immediately follows US Equity Valuations. Approved universe: USA, Canada, UK, Germany, France, Italy, Spain, Sweden, Switzerland, India, Japan, South Korea, Norway, Poland, Colombia, Chile, Mexico, Australia, New Zealand and South Africa (20; Singapore and Malaysia replaced by Norway and Poland).

`config/global_yields.py` owns the universe. `data/fetchers/global_yields.py` fetches five years of OECD monthly IRLT history for all 20 countries, with national observations for 12 (11 automated feeds plus India’s DBIE workbook). Norway’s daily Norges Bank API is enabled; Poland uses OECD monthly. One chronological country series uses national observations first and OECD monthly backfill for months without national observations. The latest retained national value remains preferred when newer than OECD, even after a failed refresh. Source definitions can differ at joins and remain disclosed in tooltips/details. The UI has region filters and highest/lowest yield or historical-percentile sorting, with no frequency selector or source legend. Historical ranks use one observation per month with at least 12 months required. India uses the newer dated value between OECD and FBIL ten-year G-Sec yields from the manually refreshed DBIE workbook’s Weekly sheet. Workbook hash and intake mode are retained in provenance. National parsing validates units/instrument fields and never uses coupons as yields.

Saturday World generation embeds the report in `world_snapshot.json` and writes `17b_macro_global_yields.png`. `.github/workflows/global_yields.yml` retries on Monday at 12:17 UTC. All three World snapshot writers share `world-publication` concurrency. The tracked `data/stores/world/global_yields.json` retains native observations and original retrieval timestamps across Actions runs. Raw response hashes/files are cached locally. `python -m data.fetchers.global_yields --published` updates only yields in the latest published edition. Source failures are disclosed, dates retained; never label cached observations fresh. `tests/test_global_yields.py` verifies semantics, fallback, source selectors, gaps, India inclusion and dashboard section order/filters.

10 Oct correction: national-first country series, dated fallback, simplified Bond Yields navigation and percentile sorting. Added Australia’s validated RBA F2 daily nominal ten-year series. New Zealand’s official daily B2 feed exists but direct requests returned HTTP 403 in local verification; OECD remains its fallback. France, Italy, Colombia, Chile, Mexico, New Zealand and South Africa still need verified timely connectors; India now compares OECD with the DBIE workbook.

10 Oct follow-up: centered divider before Bond Yields, thick red chart lines, and Largest YTD rise (bp) sorting. YTD uses the last available observation before 1 January, including an explicitly disclosed December monthly-average baseline where that is the available backfill. Missing baselines appear last.

10 Oct yield follow-up: India’s displayed stale label suppressed in native and exported panels; actual date and backend age flag retained. Replacement research recommends Norway (verified daily official API plus OECD history) and Poland (verified OECD monthly history; daily collector unverified), with Israel as a monthly regional alternative. Greece’s current daily webpage returned HTTP 403 in direct collection tests. Country roster remains unchanged pending selection. Detailed local research: output/global_yields_research/replacements_2026-10-10.md.

10 Oct approved replacement executed: removed Singapore and Malaysia from the yield universe and retained national store; added Norway and Poland. Norges Bank daily generic ten-year government bond yields are sampled weekly with validated tenor/instrument/frequency. All 20 countries now have OECD monthly history; the same Saturday/Monday refresh pipeline covers the replacements.
