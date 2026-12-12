# cTrader-only Markets Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Forex, metals, energy, indices, the dollar index, the VIX and bonds come only from the connected cTrader account.
The crypto exchanges are left for crypto only. Old exchange symbols move to the broker's.

**Architecture:**
- **Core:** new `CT_CFD` markets (the VIX, Bonds) plus pure helpers for the estimated yield and for the symbol migration.
- **The scan:** the macro scan becomes `ctScan` alone. The Binance TradFi and MEXC TradFi/stock code paths are deleted.
- **The app:** a symbol check in the cTrader settings, and a one-time migration of saved chart state once cTrader is ready.

**Tech Stack:** `index.html` (vanilla JS); Playwright tests with `tests/mock.py`; Node test `tests/ctonly_test.mjs`.

**Spec:** `docs/superpowers/specs/2026-12-12-ctrader-only-markets-design.md`.

## Global Constraints

**Code rules**
- **Never read the whole of `index.html`.** Grep for a name, then read that range.
- **Core is DOM-free.** New core code touches no `document`, `localStorage` or `CT` without a `typeof` guard. Core runs in
  Node (`cloud/watch.mjs`).
- **Crypto stays as it is.** Crypto scans, crypto charts, crypto live streams and MEXC crypto trading behave exactly as
  before. A `MEXC` crypto symbol is a plain one (`BTCUSDT`, or `BTC_USDT` in MEXC calls); only `MX:` symbols are TradFi
  or stocks.

**Spec values (verbatim)**
- **VIX "fear jumping" check:** +8% in 24 h → level 1, +15% → level 2, on the broker's "Volatility (VIX)". With no VIX on
  the account, the check is off and Event risk says "VIX not on your broker".
- **Estimated yield:** `est = y₀ − (P − P₀) / (P₀ × D) × 100`.
  - `D` is a least-squares slope through the origin over the last 60 paired days. It needs at least 20 pairs.
  - Otherwise the default `D`: 2Y 1.9, 5Y 4.3, 10Y 6.3, 30Y 11.5.
  - US tenors only, shown as "≈ 4.21% est.".
- **Exact copy:**
  - "Connect cTrader to see forex, metals and indices" (boards with cTrader not connected);
  - "Connect cTrader to see this market" (an old symbol before the migration);
  - "What your broker has" (the symbol check);
  - "<n> of <m> markets on <broker> (<demo|live> <login>)";
  - "Moved to your broker: <n> · no match: <names>".

**Commits and branch**
- Author: `git -c user.email=jasperosita18@gmail.com -c user.name="Jasper Osita" commit`. The message ends with:
  ```
  Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
  Claude-Session: https://claude.ai/code/session_01LUZ3b8Y1ScjRHnvquC8LYF
  ```
- Branch: `claude/loving-faraday-eva9zo`. Push only there.
- After changes: `TZ=Asia/Manila bash bump-version.sh` (Task 5).

**Tests:** browser tests use `check()` and end with `print("errors:", F + errs[:4] or "none")`, like `tests/t_sitout.py`.
The Node test prints `ok <name>` / `FAIL <name>: why`.

## Review Focus

1. **A device that has never connected cTrader** (a phone, a fresh browser) opens with an old `XAUUSDT` chart tab. It must
   show "Connect cTrader to see this market", not a blank chart or an error loop. Pinned in Task 4 (`OLD_TAB_NO_CT`).
2. **The broker lists a market under a name no alias covers.** It shows as "missing" in the symbol check, and nothing else
   breaks. Pinned in Task 3 (`ALIAS_MISS`).
3. **Exchange set to MEXC or Bybit.** Crypto must still scan, chart and stream, and no `MX:` or Binance TradFi request may
   go out. Pinned in Task 2 (`MEXC_CRYPTO_OK`, `NO_TRADFI_REQ`).
4. **Bond yields not loaded yet** (Fundamentals never opened). The bond row shows price only, no "NaN%", and fills in
   when `FUND.ust` arrives. Pinned in Task 3 (`EST_LATER`).
5. **A synced gist from another device still holding old symbols** (drawings, alerts, tabs) after this device migrated.
   It must be migrated on arrival too. Pinned in Task 4 (`SYNC_IN_MIGRATES`).

---

### Task 1: Core: new markets, estimated yield, the migration map

**Files:**
- Modify: `index.html` `<script id="core">`: `CT_CFD` (~2415) and new helpers after it.
- Create: `tests/ctonly_test.mjs` (loads core like `cloud/watch.mjs`).

**Interfaces:**
- Produces:
  - `CT_CFD` gains the spec §2 rows, each with its aliases and group: "Volatility (VIX)" (Indices) and the six bonds
    (group "Bonds"). Their TradingView fallbacks: `TVC:VIX`, `CBOT:ZT1!`, `CBOT:ZF1!`, `CBOT:ZN1!`, `CBOT:ZB1!`,
    `EUREX:FGBL1!`, `ICEEUR:G1!`.
  - `BOND_TENOR = {"US 2Y T-Note": "2yr", "US 5Y T-Note": "5yr", "US 10Y T-Note": "10yr", "US 30Y T-Bond": "30yr"}`: the
    keys in `FUND.ust.rows[i].v`.
  - `bondDur(pairs, tenor) → number`. `pairs = [{dp: % price change, dy: yield change in points}]`. It returns
    `−Σ(dp·dy)/Σ(dy²)` when there are ≥ 20 pairs and the result lies between 0.5 and 30; else the default for `tenor`.
  - `bondEstYield(P, P0, y0, D) → number | null`: null when any input is missing or not finite.
  - `bondPairs(closes, ust, key) → pairs`:
    - `closes` = `[[dayKey "YYYY-MM-DD", close]]` from the broker's daily candles; `ust` = `FUND.ust.rows` (newest first,
      each `{date, v}`);
    - pairs consecutive matching dates, at most 60.
  - `ctOnlyName(sym) → string | null`: the market name of an old exchange symbol.
    - `XAUUSDT` → "Gold"; `MX:XAU_USDT` → "Gold"; `QQQUSDT` → "Nasdaq 100"; `SPYUSDT` → "S&P 500"; `CLUSDT` →
      "WTI Crude Oil"; `UVXYUSDT` → "Volatility (VIX)";
    - `MX:EUR_USDT` → "EUR/USD"; `MX:JPY_USDT` → "USD/JPY";
    - crypto (`BTCUSDT`) → null;
    - the table is a literal in core (copy the names from today's `MACRO_INFO`/`MX_INFO` before Task 2 deletes them).
  - `ctOnlyMap(sym, list) → "CT:<symbolName>" | null | undefined`:
    - `list` = `[{name, x: {symbolName}}]` (the shape of `ctList()`);
    - undefined = not an old symbol;
    - null = old, with no broker match.
- [ ] **Step 1: Write the failing tests** in `tests/ctonly_test.mjs`:
  - `CFD_BONDS` (the six bonds in group "Bonds"; `UST10Y` matches "US 10Y T-Note");
  - `CFD_VIX`;
  - `DUR_FIT` (pairs built with dp = −6.3·dy plus small noise, 30 of them → 6.3 ± 0.1);
  - `DUR_FEW` (10 pairs → 6.3 for "10yr");
  - `DUR_SILLY` (a fitted 45 → the default);
  - `EST` (P 110.5, P0 110, y0 4.20, D 6.3 → 4.20 − 0.5/(110·6.3)·100 = 4.1279…);
  - `EST_NULL`;
  - `PAIRS_DATES` (only dates present in both);
  - `NAME_MAP` (each example above);
  - `MAP_MISSING` (`KOSPIUSDT`-style or `MX:KOSPI_USDT` → null when the list lacks it);
  - `MAP_CRYPTO` (`ETHUSDT` → undefined).
- [ ] **Step 2: Run** `node tests/ctonly_test.mjs`. Expected: `FAIL`s.
- [ ] **Step 3: Implement** the rows and helpers.
- [ ] **Step 4: Run** `node tests/ctonly_test.mjs`. Expected: all `ok`.
- [ ] **Step 5: Commit** "cTrader only 1: VIX, bonds, estimated yield and the symbol map".

### Task 2: One source: delete the exchange TradFi paths

**Files:**
- Modify: `index.html`, every site from this grep (about 60 lines):
  `grep -n 'TRADFI_SYMS\|isMX(\|chIsTF(\|MX_INFO\|MACRO_INFO\|scanMacro\|mxScanMacro\|UVXY\|MX_ALIAS\|MX_INV\|mxInv\|macroSrc\|CT_ALIAS\|MX_NAME\|chMexc(' index.html`.
  The groups:
  - core: `TRADFI_SYMS`, `MACRO_INFO`, `MX_INFO`, `MX_INV`, `mxInv*`, `MX_ALIAS`, `MX_NAME`, `scanMacro`, `mxScanMacro`,
    the klines routing branches (~1916–1945), `intra` (~2390), currency lookup (~3168–3176);
  - UI: `macroScan` (~6275), `macroSrc`/`macroSrcName`, `renderMacro`'s meta line and "MEXC Forex" note, `macroReadHTML`
    (~6235, read by name), live streams (~4746, 4935, 5052–5139), alerts routing (~6015);
  - charts: `chIsTF`/`chKind`/`chGroup`/`chName`/`chSourceOK`/`ctEquiv`, the picker (`pkMarkets`, `pkSrcOf`, ~8240–8390),
    watchlist default `CHW` (~6824: `["BTCUSDT","ETHUSDT","SOLUSDT"]` plus the CT names of Gold, Silver, WTI Crude Oil,
    Nasdaq 100, S&P 500, added by Task 4 once cTrader is ready), compare (~9845), the data window source line (~6898);
  - extras: `riskRead` VIX (~10605) and the Event risk text, `fundStrip`;
  - MEXC contract list (~1692–1698): keep crypto contracts only (drop `*STOCK_USDT` and the `MX_INFO` ones).
- Modify: `tests/mock.py` and these suites so they test cTrader-only (no Binance TradFi or MEXC TradFi expectations):
  `t_macro`, `t_charts`, `t_picker`, `t_chpick`, `t_ctfeed`, `t_focus`, `t_sitout`, `t_td`, `t_dlgch`. Delete
  `tests/t_mxinv.py` and `tests/t_mxtf.py`, and their mentions in `tests/README.md` and `tests/runall.sh`.
- Mock: append to `CT_LIST` (at the end, so the existing symbol ids don't change): `VIX`, `UST2Y`, `UST5Y`, `UST10Y`,
  `UST30Y`, `BUND`, `GILT`, with candles from `candles()`. Their quote asset is USD, except BUND (EUR) and GILT (GBP).
- Test: `tests/t_ctonly.py` `part1`.

**Interfaces:**
- Consumes: Task 1's `CT_CFD`.
- Produces:
  - `macroScan` = `ctScan` only. With cTrader not connected (or not configured), `MACRO.rows = []` and the macro boards
    show "Connect cTrader to see forex, metals and indices" with the existing Connect button;
  - `macroRow(name) → row | undefined` (by `r.name`), used by `macroReadHTML` and `riskRead`;
  - `chKind(s) → "ct" | "crypto"`.
- Done when the grep in **Files** prints nothing except the new `macroRow` callers, and `MX:` appears only in the
  migration code (Task 4).

- [ ] **Step 1: Write the failing test** `part1` in `tests/t_ctonly.py`:
  - `NO_TRADFI_REQ`: Overview and Forex overview loaded with the exchange set to Binance, then Bybit, then MEXC → no
    request to `fapi.binance.com` for a TradFi symbol (`XAUUSDT`, `QQQUSDT`, `SPYUSDT`, `CLUSDT`, `UVXYUSDT`), and no MEXC
    request naming `XAU_USDT`, `NAS100_USDT`, `EUR_USDT` or `STOCK`;
  - `MACRO_CT_ONLY`: every `MACRO.rows` row has `ct: true`;
  - `NO_CT_MSG`: with cTrader not configured, the Forex overview shows "Connect cTrader to see forex, metals and indices";
  - `PICKER_CT_ONLY`: the chart picker's Metals and Indices categories list only `CT:` sources;
  - `VIX_RISK`: the mock VIX row at +9% → `riskRead()` has a "fear jumping" item at level 1; at +16%, level 2;
  - `VIX_MISSING`: without VIX in the list → Event risk shows "VIX not on your broker";
  - `MEXC_CRYPTO_OK`: exchange MEXC → the crypto boards render rows, and a BTC chart loads;
  - `BOND_ROWS`: the Forex overview has a Bonds board with the six bond rows.
- [ ] **Step 2: Run** `bash tests/runall.sh t_ctonly`. Expected: `FAIL`s.
- [ ] **Step 3: Implement** the deletions and changes. Keep crypto paths byte-for-byte where they don't touch the deleted
  names.
- [ ] **Step 4: Run** `bash tests/runall.sh t_ctonly t_macro t_charts t_picker t_chpick t_ctfeed t_focus t_sitout t_td t_dlgch t_risk t_mexc t_finder t_smoke`.
  Expected: `errors: none` in all.
- [ ] **Step 5: Commit** "cTrader only 2: forex, metals and indices from the broker only".

### Task 3: Bonds' estimated yield, and the symbol check

**Files:**
- Modify: `index.html`:
  - UI script: the bond rows' yield cell on the macro boards;
  - charts: `chLegend` (~8733) for US bond markets;
  - extras: `fundStrip` (~10944) US10Y cell; `openCTSettings` (~6727) gets "What your broker has".
- Test: `tests/t_ctonly.py` `part2`.

**Interfaces:**
- Consumes: `BOND_TENOR`, `bondPairs`, `bondDur`, `bondEstYield` (Task 1); `FUND.ust`, `fundUST()`; `ctKlines(sym, "1d",
  90)`; `ctList()`, the account's full symbol list from 2114.
- Produces:
  - `bondEst(name) → {est, D, y0, at} | null`:
    - caches daily closes per bond for 6 h;
    - calls `fundUST()` when `FUND.ust` is missing (once per 10 min);
    - null until both are loaded.
  - The text "≈ 4.13% est." on the board row, in the chart legend, and on the Fundamentals strip beside the official US10Y.
    The tooltip: "Estimated from today's price move on top of the US Treasury's latest yield (<date>)."
  - `ctHasHTML() → string`:
    - the title "What your broker has";
    - one line per app market, by group: "✓ <broker symbol>" or "missing";
    - the count line.

    It lists every `CT_CFD` name and `FX_PAIRS`/`FX_MORE`.
- [ ] **Step 1: Write the failing test** `part2`:
  - `EST_SHOWN`: the mock UST rows hold 10yr 4.20 and the UST10Y daily closes are set → the board row shows "% est." with
    the value from `bondEstYield`;
  - `EST_LATER`: before `FUND.ust` loads, the row shows price only, with no "NaN"; after it loads, the est. appears;
  - `EST_NOT_EU`: the BUND row has no "est.";
  - `LEGEND_EST`: the chart on UST10Y shows "est." in the legend;
  - `HAS_LIST`: the cTrader settings show "What your broker has" with a "✓ XAUUSD" line and a "N of M markets on" count;
  - `ALIAS_MISS`: the mock lists `US10YNOTE` (no alias) instead of `UST10Y` → "US 10Y T-Note" shows "missing", and the
    page has no errors.
- [ ] **Step 2: Run** `bash tests/runall.sh t_ctonly`. Expected: the part-2 checks `FAIL`.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `bash tests/runall.sh t_ctonly t_fund t_charts t_ct t_smoke`. Expected: `errors: none` in all.
- [ ] **Step 5: Commit** "cTrader only 3: bond yield estimate and the symbol check".

### Task 4: Moving saved symbols to the broker

**Files:**
- Modify: `index.html`: the charts script (after `chSave`), plus a hook where cTrader becomes ready (`ctConnect`'s ready
  path) and in the sync receive path (`SYNC_PARTS` setters for draw, alerts, tabs and watchlist).
- Test: `tests/t_ctonly.py` `part3`.

**Interfaces:**
- Consumes: `ctOnlyMap`, `ctOnlyName` (Task 1); `ctList()`; `CHW`, `CHD`, `CHA`, `CH.sym`, `CH.cmp`, `TB.list`/`TB.mem`,
  and their save functions (`chSave`, `chSaveDraw`, `chaSave`, `tbSave`).
- Produces:
  - `ctOnlyMigrate(src = "local") → {moved, missing: [names]}`:
    - runs when `CT.state === "ready"`;
    - rewrites every old symbol by `ctOnlyMap`. In `CHD` and `CHA` the key or `sym` moves; when the target already has
      drawings, the lists are joined;
    - removes the ones mapped to null from `CHW` and `CH.cmp`, and keeps them in chart tabs and alerts (shown as missing);
    - saves `finder-ct-only` = `{done: true, missing}`;
    - posts one bell item, kind "System": "Moved to your broker: <n> · no match: <names>" (only when n > 0 or missing
      isn't empty).
  - `ctOnlyGate(sym) → string | null`: for an old symbol before migration, "Connect cTrader to see this market". `chLoad`
    and the tab label use it instead of fetching.
  - Sync receive: data from another device runs through `ctOnlyMigrate("sync")` before it is applied, when cTrader is ready.
  - The new watchlist default: crypto three plus the CT names for Gold, Silver, WTI Crude Oil, Nasdaq 100 and S&P 500,
    added once cTrader is ready.
- [ ] **Step 1: Write the failing test** `part3`. Seed localStorage with `finder-chart-wl` = `["BTCUSDT", "XAUUSDT",
  "MX:NAS100_USDT", "MX:KOSPI_USDT"]`, a drawing on `XAUUSDT`, an alert on `QQQUSDT` and a chart tab on `XAUUSDT`. Then:
  - `MIGRATE`: after cTrader is ready → the watchlist is `["BTCUSDT", "CT:XAUUSD", "CT:NAS100"]`; the drawing is under
    `CT:XAUUSD`; the alert's `sym` is `CT:NAS100`; the tab is `CT:XAUUSD`;
  - `MIGRATE_BELL`: one bell item "Moved to your broker: 4 · no match: KOSPI";
  - `MIGRATE_ONCE`: a reload adds no second bell item;
  - `OLD_TAB_NO_CT`: cTrader not configured → the `XAUUSDT` tab shows "Connect cTrader to see this market"; no request
    to Binance for `XAUUSDT`; no page errors;
  - `SYNC_IN_MIGRATES`: a fake sync pull with a drawing on `MX:XAU_USDT` → stored under `CT:XAUUSD`;
  - `JOIN_DRAWINGS`: drawings on both `XAUUSDT` and `CT:XAUUSD` → both kept under `CT:XAUUSD`.
- [ ] **Step 2: Run** `bash tests/runall.sh t_ctonly`. Expected: the part-3 checks `FAIL`.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `bash tests/runall.sh t_ctonly t_tabs t_sync t_tvx t_chdraw t_smoke`. Expected: `errors: none` in all.
- [ ] **Step 5: Commit** "cTrader only 4: saved charts move to your broker".

### Task 5: Notes, version, regression

**Files:**
- Modify: `CLAUDE.md`:
  - "What it is": forex/metals/indices/bonds from cTrader only, crypto exchanges for crypto only;
  - Key code areas: remove the `MX`/TradFi mentions, add Bonds (`BOND_TENOR`, `bondEst`), `ctHasHTML`, `ctOnlyMigrate`,
    and test `t_ctonly`;
  - "Removed on purpose": add the "Binance TradFi and MEXC TradFi/stock sources (Dec 2026)".
- Run: `TZ=Asia/Manila bash bump-version.sh`.

- [ ] **Step 1: Update the notes** and bump the version.
- [ ] **Step 2: Run** `node tests/ctonly_test.mjs`, then
  `bash tests/runall.sh t_ctonly t_macro t_charts t_picker t_chpick t_ctfeed t_focus t_sitout t_td t_dlgch t_risk t_mexc t_fund t_tabs t_sync t_tvx t_chdraw t_pair t_desk t_brief t_finder t_mob t_smoke`.
  Expected: all `ok`; `errors: none` in all.
- [ ] **Step 3: Commit** "cTrader only 5: notes and version", then push to `claude/loving-faraday-eva9zo`.
