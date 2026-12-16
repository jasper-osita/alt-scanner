# Day forecast Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A day band (open ± the expected move, halfway, stretch) per market, tested on Jas's own history, shown on the chart, in a Desk panel and on Trading day, with a trade plan, level alerts, a ticket chip and a journal exit line.

**Architecture:** Pure core functions (`dfMk`, `dfDaysOHLC`, `dfMoveFor`, `dfLevels`, `dfTest`, `dfTrust`, `dfTill`, `dfPlan`, `dfCalc`, `dfExitWhere`) in `<script id="core">` after the Trading day core. A `<script id="dayfc">`-free approach: UI pieces go in `<script id="extras">` after Trading day (`DF` state, `dfGauge`, `dfLoad`, `dfCardHTML`, Trading day section, `dfTick`), the chart band beside `trChartLines` in `<script id="charts">` via a hook (`dfChartPaint`, defined in extras, called with `typeof` guard), the Desk panel in `<script id="desk">`, the ticket chip and TP button in `<script id="trade">`, the journal line in `<script id="journal">`.

**Tech Stack:** Single-file `index.html`, Playwright tests with `tests/mock.py`, Python relay `server.py`, Vercel `api/fred.js`.

**Spec:** `docs/superpowers/specs/2026-12-16-day-forecast-design.md`

## Global Constraints
- Core is DOM-free; session times only through `tdKey`/`tdStart`/`tdBin` (never plain PHT arithmetic).
- No orders except the "Set take-profit at the halfway line" amend: one `cttReq(2110, …)` after `confirm`, same shape as `trLineUp`.
- Alerts: `ncAdd({ kind: "Forecast", noTg: true, … })`; new kind in `NC_KINDS`.
- No new hosts. `VXNCLS` added to `server.py` `FRED_SERIES` and `api/fred.js` `SERIES` only.
- Copy plain, sentence case. Trust labels exactly: "Holds up well", "Mixed", "Not reliable here", "Not tested yet".
- Saved per device: `finder-df` = `{ on: true, alert: { mk: bool }, seen: { "<key>:<mk>:<level>": 1 } }`.
- After changes: `TZ=Asia/Manila bash bump-version.sh`.

## Review Focus
- A market with fewer than 21 closed days, or a gauge series with no value before today: no forecast, no crash, panel says why.
- Weekend / closed day (`tdWeekend(key)`): no band, panel says the market is closed.
- Timeframe 4h and above: no band drawn.
- Price already past halfway when a plan is built: the plan starts at the next level, never below the market for a long.
- A day where one hour touches an edge and halfway: counted as touch, not back.

---

### Task 1: Core model

**Files:** Modify `index.html` (core, after `tdCalcMarket`). Test: `tests/t_dayfc.py` part1.

**Interfaces — Produces:**
- `dfMk(sym) → "Gold"|"NAS100"|…|"Oil"|"BTC"|null` (tdMk, plus Oil and BTC aliases)
- `DF_GAUGE = { NAS100: "VXNCLS", US500: "VIXCLS", US30: "VIXCLS", Gold: "GVZCLS", Oil: "OVXCLS" }`, `DF_GNAME` (VXN, VIX, GVZ, OVX with words)
- `dfDaysOHLC(K1h) → [{ key, o, h, l, c, bars: [{ h, l }] }]` sorted by key, weekends dropped, only days with ≥ 12 hourly bars count as closed days (today may have fewer).
- `dfMoveFor(D, i, gauge) → { pct, src: "gauge"|"own", g, gDate } | null` (gauge: `[{ day (trading key), v }]` sorted; uses the latest gauge with day < D[i].key; own: σ of 20 log close-to-close returns before i, needs 21 closes)
- `dfLevels(o, M) → [{ id: "s+"|"e+"|"h+"|"o"|"h-"|"e-"|"s-", name, k, p }]` (k = 1.5, 1, .5, 0, -.5, -1, -1.5)
- `dfTest(D, gauge, endIdx, max = 500) → { n, insidePct, touchPct, backPct, beyondPct, reach: { "h+":…, "e+":…, "s+":…, "h-":…, "e-":…, "s-":… } }`
- `dfTrust(t) → "Holds up well"|"Mixed"|"Not reliable here"|"Not tested yet"`
- `dfTill(prof, key, today) → { sess: [{ name, w }], at80 (ms), used (0..9.99|null) }`
- `dfPlan(lv, side ("buy"|"sell"), entry, stop, price, t) → [{ n, lvl, p, r, why }]`
- `dfCalc(mk, K1h, gauge, key, now, prof, todayK) → { mk, key, o, M, pct, src, g, gName, lv, test, trust, till, err }`
- `dfExitWhere(o, M, side, exitPx) → "before halfway"|"between halfway and the edge"|"past the edge"|"past the stretch"`

- [ ] Step 1: write `tests/t_dayfc.py` (frame copied from `tests/t_td.py`: mocks, cTrader live mock) with part1 checks on synthetic candles built in the page (a JS helper `mkK(days)` in the test building 24 hourly candles per weekday from a list of `[o, h, l, c, touchHour, backHour]`):
  - `DF_MK`: `dfMk("CT:XAUUSD") === "Gold"`, `dfMk("USOIL") === "Oil"`, `dfMk("BTCUSDT") === "BTC"`, `dfMk("DOGEUSDT") === null`.
  - `DF_OWN_MOVE`: 21 days of closes alternating ±1% → own σ ≈ 1% (0.9–1.1), `src === "own"`; 20 days → null.
  - `DF_GAUGE_MOVE`: gauge 16 dated the day before → `pct === 1`; gauge dated the same day isn't used.
  - `DF_LEVELS`: o 100, M 2 → `e+` 102, `h-` 99, `s+` 103.
  - `DF_TEST`: 3 days: inside, touch-and-back, touch-and-close-beyond → `insidePct` 67 (2 of 3 closed inside), `touchPct` 67, `backPct` 50, `beyondPct` 50; same-hour touch+halfway counts as not back.
  - `DF_TRUST`: n 100 → "Not tested yet"; inside 70 back 45 → "Holds up well"; inside 85 back 20 → "Mixed"; inside 40 → "Not reliable here".
  - `DF_TILL_DST`: a flat profile (24 equal bins): `at80` = tdStart(key) + 19.2 h for a July key and a December key (session clock, so PHT differs by 1 h).
  - `DF_PLAN`: long from 100, stop 99, price 99.5, levels o 100 M 2 → steps at 101 (+1.0R), 102 (+2.0R), runner past 102; price 101.5 → first step 102.
  - `DF_EXIT`: o 100 M 2 long exit 100.5 → "before halfway", 101.5 → between, 102.4 → "past the edge", 103.2 → "past the stretch"; short mirrors.
- [ ] Step 2: run `cd tests/out && python3 ../t_dayfc.py part1` — Expected: FAIL (`dfMk is not defined`).
- [ ] Step 3: implement the core functions.
- [ ] Step 4: run again — Expected: all part1 ok, `errors: none`.
- [ ] Step 5: commit "Day forecast: core model".

### Task 2: Data and load

**Files:** `server.py` (`FRED_SERIES` + `VXNCLS`), `api/fred.js`, `tests/mock.py` (`fred_json`: `VXNCLS` 21.6; a `limit` up to 600 returns 600 daily rows for VIX/VXN/GVZ/OVX), `index.html` extras. Test part2.

**Interfaces — Produces:** `DF = { by: {}, at: 0, busy: false }`, `dfGauge(id) → Promise<[{ day, v }]>` (6 h memory + `finder-cache` `kl` key `df|id`), `dfLoad(sym, force) → Promise<result|null>` (uses `tdHist`, `klines(sym,"15m",110)`, `tdProfile(tdDays(K1h)…)`, writes `DF.by[mk]`), `tdLoadRun` sets `out.df` for each market via the same path.

- [ ] Step 1: part2 checks: `DF_LOAD`: after `dfLoad("CT:XAUUSD")` `DF.by.Gold` has `src === "gauge"`, `gName` "GVZ", 7 levels, a test with `n > 0`; `DF_FALLBACK`: with the FRED mock answering 500, Gold falls back to `src === "own"`; `DF_TD`: after `tdLoad(true, …)` each market with history has `df`. `DF_FRED_ALLOW`: `grep`-style check in Python that `VXNCLS` is in `server.py` and `api/fred.js`.
- [ ] Step 2: run — FAIL. Step 3: implement. Step 4: run — ok. Step 5: commit "Day forecast: gauges and loading".

### Task 3: Chart band and switch

**Files:** `index.html` charts (`chPaintBody` call `dfChartPaint(P, g, W, H, axis)` before `trChartLines`), extras (`dfChartPaint`, `dfOn`, `dfSet`), chart header `#chFc` button beside `#chDay`. Test part3.

- [ ] Step 1: part3 checks (chart on CT:XAUUSD 15m, `DF.by.Gold` loaded): `DF_BAND_DRAWN` — `P.dfDrawn` (set by the painter: `{ x0, lines: 7, shade: true }`) has `x0` ≥ the last candle's x − 1 and 7 lines; `DF_SWITCH` — clicking `#chFc` sets `finder-df.on` false and `P.dfDrawn` null after a repaint; `DF_TF4H` — on 4h no band; `DF_UNRELIABLE` — with `DF.by.Gold.trust = "Not reliable here"` no band.
- [ ] Steps 2–5 as above; commit "Day forecast: the band on the chart".

### Task 4: Detail card, Desk panel, Trading day section

**Files:** extras (`dfCardHTML(mk, opts)`, `dfMarketsHTML()`, called from `tdTodayHTML`), desk (`DK_PANELS` + `fc`, `DK_RENDER.fc`, `DK_BIND.fc`, `DK_TICK.fc`). Test part4.

- [ ] Step 1: part4: `DF_PANEL` — `dkOpen("fc")` shows "Today's levels", the source line with "GVZ", a trust chip, "Till when" and "Day's move used"; `DF_TD_SECTION` — Trading day shows a "Day forecast" table with a row per market and a trust chip; clicking a row shows its card; `DF_NO_TRADE` — with no position the card says "No open trade on Gold".
- [ ] Steps 2–5; commit "Day forecast: panel and Trading day".

### Task 5: Trade plan, TP button, ticket chip, alerts

**Files:** extras (`dfTradeOf(sym)` → open cTrader position on that market, plan HTML, alert toggle, `dfTick`), trade (`dfSetTp(posId)`, ticket line `#trDf` under Take profit, filled by `trRender`), `NC_KINDS` + "Forecast". Test part5.

- [ ] Step 1: part5: `DF_PLAN_SHOWN` — a mock long on Gold shows 3 steps with R; `DF_SET_TP` — the button, after accepting the confirm, sends exactly one 2110 with `takeProfit` = halfway (rounded), no 2106; dismissing the confirm sends nothing; `DF_TICKET` — `#trDf` shows halfway and edge; clicking edge fills `#trTP`, no request sent; `DF_ALERT_ONCE` — with the toggle on, a price past halfway gives one "Forecast" bell item, a second tick gives none; toggle off gives none.
- [ ] Steps 2–5; commit "Day forecast: trade plan, take-profit, ticket and alerts".

### Task 6: Journal line

**Files:** journal (`renderJnTrade`: line from `dfBandFor(sym, closeTime)` → uses cached `td|sym` candles and `dfGauge`), extras `dfBandFor`. Test part6.

- [ ] Step 1: part6: `DF_JOURNAL` — a closed Gold long with exit above the edge shows "Exit vs the day's band: past the edge".
- [ ] Steps 2–5; commit "Day forecast: exit vs the band in the journal".

### Task 7: Notes, version, regression

- [ ] CLAUDE.md bullet "Day forecast" (names above). `TZ=Asia/Manila bash bump-version.sh`.
- [ ] `bash tests/runall.sh t_dayfc t_td t_charts t_desk t_trade t_qt t_journal t_nc t_ncset t_fund t_smoke t_mob` — Expected: `errors: none` in each.
- [ ] Commit "Day forecast: notes and version"; final review; PR; merge.
