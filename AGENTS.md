# AGENTS.md

## Project

Richmond, BC gas-price history tracker. A Playwright scraper takes periodic
snapshots of GasBuddy prices and appends them to CSV files; a React/Vite
dashboard charts the history and is deployed to GitHub Pages.

- Live site: https://yung2004.github.io/gaspricetracker/
- Canonical pipeline: `scrape_gas_prices.cjs` -> CSV -> `src/App.jsx`
- No backend database. The CSV files *are* the datastore.
- History is a rolling window: only the latest 60 days are kept in the CSVs.

## Stack

- Frontend: React 19 + Vite 6 + Tailwind CSS 3 + Recharts 3 (JavaScript/JSX, no TypeScript)
- Scraper (primary): Node.js `.cjs` + Playwright (headless Chromium)
- Scraper (alternate/legacy): Python 3.11 + Playwright, managed with `uv`
- CI/CD: GitHub Actions (cron every 2h) -> scrape, commit CSVs, build, deploy `dist/` via gh-pages

## Layout

```
src/App.jsx              Entire dashboard UI (components, data loading, charts)
src/main.jsx             React entrypoint
src/index.css            Tailwind directives + dark body background
index.html               Vite HTML shell
vite.config.js           React plugin, port 3000, base '/gaspricetracker/'
tailwind.config.js       Scans ./index.html and ./src/**/*.{js,jsx}
scrape_gas_prices.cjs    Primary scraper; writes data + public data CSVs
scrape_gas_prices.py     Alternate Python scraper; writes gas_prices.csv only
run_repeat.cjs           Local dev loop: runs `npm run scrape` hourly
server.cjs               Minimal static file server on port 3001
data/richmond/*.csv      Committed history (source of truth)
public/data/richmond/*.csv  Copy served to the browser by Vite
.github/workflows/scrape-and-deploy.yml   Scheduled scrape + deploy
```

## Commands

| Command | Purpose |
|---|---|
| `npm install` | Install Node deps |
| `npx playwright install chromium` | Required before first scrape (CI uses `--with-deps`) |
| `npm run dev` | Vite dev server on http://localhost:3000 |
| `npm run build` | Production build into `dist/` |
| `npm run preview` | Preview built app |
| `npm run scrape` | Run `scrape_gas_prices.cjs` once |
| `node run_repeat.cjs` | Run scraper immediately, then hourly (local only) |
| `npm run server` | Static server on http://localhost:3001 |
| `npm run deploy` | Build + publish `dist/` to gh-pages |
| `uv run python scrape_gas_prices.py` | Alternate Python scraper (writes `gas_prices.csv`) |

## Data pipeline

1. `scrape_gas_prices.cjs` loads https://www.gasbuddy.com/gasprices/british-columbia/richmond,
   waits 8s, extracts up to 10 stations via in-page DOM heuristics (first `<digits> ¢`
   match per station/card container, then a brand-name match).
2. Cents are converted to dollars/litre: `price_cents / 100`, formatted to 3 decimals.
3. Two files are appended (headers written only if the file is missing):
   - `avg.csv`: `average,price,capture time`
     `average,2.062,2026-03-22 17:45:42`
   - `vendors.csv`: `station name,price,capture time`
     `Super Save Gas,2.039,2026-03-22 17:45:42`
4. Each snapshot is written to **both** `data/richmond/` and
   `public/data/richmond/`. `data/` is what CI commits; `public/` is what the
   running app fetches.
5. After appending, `pruneOldRows()` removes rows older than `RETENTION_DAYS`
   (60) from all four CSVs, preserving the header and row order. Pruning only
   runs when a snapshot was actually appended, so a failed scrape never wipes
   data. The cutoff is a Vancouver wall-clock timestamp and rows are compared
   as fixed-width strings.
6. `src/App.jsx` fetches `/gaspricetracker/data/richmond/avg.csv` and
   `vendors.csv` with a `?t=<epoch>` cache buster, parses CSV manually, and
   renders stat cards + two Recharts line charts. Auto-refresh polls every 5 minutes.

### CSV rules (do not break these)

- Prices are **$/litre**, always 3 decimals.
- `capture time` is a **Vancouver wall-clock** string `YYYY-MM-DD HH:MM:SS`, not
  ISO/UTC. It is produced from the `America/Vancouver` timezone (see below), never
  from a fixed UTC offset.
- Files hold a **rolling 60-day window**. New rows are appended; rows older than
  the window are pruned by the scraper on each successful run. Do not hand-truncate,
  re-sort, or reformat them, and do not change `RETENTION_DAYS` without updating this
  document.
- Keep `data/` and `public/` copies identical.

## Timezone rules

- The single source of truth is `America/Vancouver`. Do **not** reintroduce manual
  `UTC-7` / `UTC-8` offsets.
- Node: `Intl.DateTimeFormat` with `timeZone: 'America/Vancouver'` and
  `hourCycle: 'h23'` (h23 avoids `24:00:00` at midnight).
- Python: `datetime.now(ZoneInfo("America/Vancouver"))`. `tzdata` is a declared
  dependency because Windows has no system IANA database; run `uv lock` after
  changing Python deps.
- Frontend: CSV timestamps are parsed as Vancouver wall time (`parseDate`) and
  formatted in Vancouver (`formatDate`), so charts look identical in every
  viewer's timezone and the 24h/auto-refresh windows compare true instants.
- Existing history was recorded with a now-fixed PDT offset, so PST-era rows are
  about 1 hour ahead of true local time. This is **intentionally left untouched**;
  do not back-fill or rewrite committed history. Only new rows are exact.
- Retention: the 60-day cutoff is computed in Vancouver time and compared against
  the `capture time` string (fixed-width, so lexical order is chronological). Rows
  older than the window are expected to disappear on the next scrape, including
  old committed rows.

## Frontend conventions

- One component file (`App.jsx`) with small local components (`StatCard`,
  `ChartCard`, `ToggleButton`, `CustomTooltip`). Function components + hooks only.
- Styling is Tailwind utility classes only, dark slate theme (`bg-slate-800`,
  body `#0f172a`). No CSS modules, no styled-components.
- Station line colors come from the `COLORS` array by station insertion order.
- `API_BASE = ''` plus absolute `/gaspricetracker/...` paths must stay aligned
  with `vite.config.js` `base` and `package.json` `homepage`. Changing one
  requires changing all three.

## Deployment

- `.github/workflows/scrape-and-deploy.yml` runs on `0 */2 * * *` (UTC) and
  manual dispatch: install -> Playwright -> scrape -> commit the 4 CSVs ->
  build -> `npm run deploy`. Requires the `GH_TOKEN` secret with push rights.
- `ubuntu-latest` is Ubuntu 26.04. Playwright only supports Ubuntu 26.04 from
  **1.61.0** onward, so keep `playwright` at `>=1.61` (currently `^1.66.0`); a
  downgrade fails with `Playwright does not support chromium on ubuntu26.04-x64`.
  CI installs browsers with `npx playwright install --with-deps chromium`.
- `dist/` is generated and gitignored; never hand-edit it.
- CI runs Node.js 24 (`actions/setup-node@v7`, `actions/checkout@v7`). Both
  action majors run on the `node24` Actions runtime, so do not downgrade them to
  `@v4` — Node.js 20 is EOL (April 2026) and those majors emit deprecation
  warnings / stop working.

## Gotchas

- Brand list order matters: `Petro` also matches `Petro-Canada`.
- Scraping is selector-heuristic based; GasBuddy markup changes can silently
  reduce station count instead of erroring. Sanity-check output length.
- `run_repeat.cjs` and the CI schedule are independent; don't run both against
  the same working tree while committing.
- `.py` script and `main.py` are secondary/stub; do not treat them as the
  canonical pipeline.
- `server.cjs` has no SPA fallback and is not used by `npm run dev`.
- `.gitignore` currently does not ignore `node_modules/`, `.venv/`,
  `gas_prices.csv`, or `__pycache__/` even though they are untracked. Do not
  commit them.
- No test suite or linter is configured. Verify changes with `npm run build`
  and `npm run dev`; run `npm run scrape` only if the change touches the scraper.

## Change checklist

- [ ] Touched scraper? Update both `data/` and `public/`, keep CSV headers exact.
- [ ] Touched retention? Update `RETENTION_DAYS` and confirm pruning keeps the
      header, preserves order, and skips when no snapshot was appended.
- [ ] Touched data paths? Update `App.jsx`, `vite.config.js` base, and homepage together.
- [ ] Touched dates? Use `America/Vancouver` only; never a fixed UTC offset.
- [ ] Touched charts/UI? Check both charts, station toggles, 24h filters, and the
      5-minute auto-refresh.
- [ ] Run `npm run build` before finishing.
