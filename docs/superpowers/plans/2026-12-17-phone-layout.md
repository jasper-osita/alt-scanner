# Phone layout Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** On phones (≤ 760 px), The Finder gets a new shell:
- a five-tab floating bar and a mini chart;
- a full-screen TradingView-style chart with bottom sheets;
- cTrader-style trading: price boxes, a Trade tab, an order page, and position lines you drag with a check before anything sends.

**Architecture:** A new `<script id="phone">` after `<script id="journal">`, plus CSS inside `@media (max-width:760px)`. It owns only layout and navigation (`PH` state). Every page, chart, ticket, trade row and trading call is the existing one, hosted inside the phone frame. Two pure helpers go in `core` (DOM-free).

**Tech Stack:** Vanilla JS/CSS in `index.html`; Playwright tests with mocks (`tests/mock.py`).

**Spec:** `docs/superpowers/specs/2026-12-17-phone-layout-design.md`. Mockups: canvas files `project/Phone.dc.html` and `project/PhoneCT.dc.html` (https://claude.ai/code/artifact/61163c15-14e1-448a-aea6-002c241c4de5).

## Global Constraints

- **Phone mode:** only when `isPhone()` (`matchMedia("(max-width:760px)")`). Desktop and tablet behaviour and DOM are unchanged; `body.phone` gates every phone rule.
- **Bottom bar labels**, exactly and in this order: Watchlist, Explore, Trade, Journal, Menu.
- **No order from a single tap.** Sell/Buy boxes open the order page; only the order page's button sends.
  - Close and Close half ask once.
  - Close all lists the trades first.
  - A dragged line asks "Move stop to <price>? Risk becomes <money>" (or "Move target to <price>? Profit at target <money>"). Buttons: Move / Cancel.
- **Never re-implement trading checks.** Orders go through the Trade page's `trSubmit()`, which runs `ruleGate` (with `sitGate`), `guardGate` in `cttPlace`/`mxtPlace`, and the live-account step. Closes use `trCloseIt`; amends use 2110 / 2109 as `trLineUp` does.
- **Order page defaults:**
  - **Stop:** at the day open when price is on the trade's side of it; otherwise the halfway line on the other side.
  - **Target:** the next forecast line at least 0.3 × the day's move away.
  - **No forecast** → stop and target empty.
- **Touch targets** ≥ 44 px. Real `<button>`s, `aria-label` on icon-only ones. Honour `env(safe-area-inset-bottom)` on the bar, sheets and order button.
- **Copy:** plain language, sentence case.
- **Core stays DOM-free.**
- **Tests:** never place real orders; mocks only. Phone tests use 390 × 844 (`pw.devices["iPhone 13"]`).
- **After code changes:** `TZ=Asia/Manila bash bump-version.sh`.
- **Commits:** `git -c user.email=jasperosita18@gmail.com -c user.name="Jasper Osita" commit`; the message ends with the Co-Authored-By and Claude-Session lines from the session.

## Review Focus

1. The phone rotated to landscape or the browser resized across 760 px: leaving phone mode puts back `#mTab`/desktop chrome with no stuck `body.phone*` classes (Task 2 test `PH_RESIZE`).
2. cTrader disconnects while the order page or a sheet is open: the page shows "Connect cTrader to trade" and the button can't send (Task 8 test `PH_ORDER_DROP`).
3. A position closes (elsewhere or by the guard) while its details sheet is open: the sheet closes, with no action on a stale id (Task 7 test `PH_DETAIL_GONE`).
4. Tapping a tab while a sheet or the drag check is open: the sheet or check closes and nothing is sent (Task 6 test `PH_SHEET_TAB`, Task 9 test `PH_DRAG_TAB`).
5. Logged out (`authOn()` false): Trade and Journal show the login card; the order page and Sell/Buy bar can't send (Task 2 test `PH_AUTH`).

---

### Task 1: Core helpers for prices and order defaults

**Files:**
- Modify: `index.html` (`<script id="core">`, next to `dayUsed`)
- Test: `tests/t_phone.py` (new; harness copied from `tests/t_dayfc.py`: `check`, `PARTS`, `main` under `if __name__ == "__main__"`, context `**pw.devices["iPhone 13"]`, `setup`, `setup_mexc`, `setup_extra`, `setup_fund`, `ct_handler`)

**Interfaces:**
- Produces:
  - `pxSplit(s: string) → [head, big, tail]`: the last character is the small tail. A `.` right before it joins the tail. Big is the previous two digits, counting digits only and keeping any separator between them.
  - `phOrderLevels({ side: "buy"|"sell", bid, ask, open, move }) → { sl, tp, tpName: "halfway"|"edge"|"stretch"|null, rr } | null`. Null when `open` or `move` is missing. Rules as in Global Constraints; the fallback stop is the halfway line on the other side of the open; `rr = |tp − entry| / |entry − sl|`.

- [ ] **Step 1: Write the failing test** `part1` in `tests/t_phone.py`, evaluated in the page:
  - `PX_SPLIT`: `pxSplit("47,985.8")` → `["47,9","85",".8"]`; `"1.07179"` → `["1.07","17","9"]`; `"4,318.35"` → `["4,31","8.3","5"]`; `"106.236"` → `["106.","23","6"]`; `"104,210"` → `["104,","21","0"]`.
  - `PH_LEVELS_BUY`: `{side:"buy", bid:47985.8, ask:47990.2, open:47954.6, move:120}` → sl 47954.6, tp 48074.6, tpName "edge", rr ≈ 2.4 (±0.05).
  - `PH_LEVELS_SELL`: the same prices, side "sell" → sl 48014.6 (open + move/2), tp 47894.6 (open − move/2), tpName "halfway".
  - `PH_LEVELS_NONE`: `open: null` → `null`.
- [ ] **Step 2: Run and see it fail.** `cd tests/out && python3 ../t_phone.py part1`. Expected: FAIL, `pxSplit is not defined`.
- [ ] **Step 3: Implement both** in core.
- [ ] **Step 4: Run again.** Expected: all `ok`, `errors: none`.
- [ ] **Step 5: Commit** "Phone: price split and order defaults (core)".

### Task 2: Phone shell, bottom bar, router and back

**Files:**
- Modify: `index.html` (new `<script id="phone">` after `<script id="journal">`; markup `#phBar`, `#phTop` (header with back), `#phScreen`; CSS)
- Test: `tests/t_phone.py` `part2`

**Interfaces:**
- Consumes: `isPhone`, `goPage`, `page`, `authOn`, `authCardHTML`, `PAGES`.
- Produces:
  - `PH = { on, tab, stacks: {watch:[], explore:[], trade:[], journal:[], menu:[]}, chart: null|{ from }, sheet: null|string }` (`finder-ph` keeps `tab` and `sbOn`).
  - `phOn() → bool`, `phSync()`: enter or leave phone mode; on resize, toggles `body.phone`.
  - `phTab(t)`: re-tapping the active tab clears its stack.
  - `phOpen(pageId)`: pushes onto the current tab's stack, calls `goPage`, shows `#phTop` with back.
  - `phBack()`.
  - `phHash(h) → { tab, page|null }`.
  - Screen renderers registered as `PH_SCREENS[tab] = () => html` (filled by Tasks 3, 4, 7).
  - The old `#mTab` and the More drawer are hidden in phone mode.
- **Hash map:**
  - `trade` → tab trade; `journal` and `journal/*` → tab journal (the page opens on its stack); `watch` → menu + page "watch".
  - `tday`, `playbook`, `fund`, `calendar` → tab explore + that page.
  - Boards (`overview`, `momentum`, `day`, `swing`, `aots`, `macroov`, `macromomo`, `macropair`) → explore + page.
  - `guide`, `screener` → menu + page.
  - `charts` → watch + chart open.
  - Unknown → watch.

- [ ] **Step 1: Failing tests:**
  - `PH_BAR`: five buttons whose text is exactly the five labels.
  - `PH_TAB`: tapping Trade sets `PH.tab === "trade"`, and the active button has `aria-current="page"`.
  - `PH_MTAB_HIDDEN`: `#mTab` is not visible.
  - `PH_HASH`: `#playbook` gives tab explore and `page === "playbook"`; back returns to the Explore screen. `#nope` gives Watchlist.
  - `PH_STACK`: Explore → Playbook, switch to Menu and back to Explore, and Playbook is still shown. Tapping Explore again shows the Explore screen.
  - `PH_RESIZE`: viewport 1400 × 900 leaves no `body.phone` and shows `#mTab`'s desktop equivalents. Back to 390 restores the bar.
  - `PH_AUTH`: logged out, the Trade and Journal tabs show the login card (`.authcard`).
  - `PH_DESKTOP`: a separate 1400 × 950 context never has `#phBar` visible.
- [ ] **Step 2: Run** `python3 ../t_phone.py part2`. Expected: FAIL (no `#phBar`).
- [ ] **Step 3: Implement** the shell. Bar markup and look follow `Phone.dc.html` (floating pill, 12 px from the edges, 20 px + safe area from the bottom).
- [ ] **Step 4: Run** part2. Expected: all ok. Also `bash tests/runall.sh t_mob t_tabs`: no errors.
- [ ] **Step 5: Commit** "Phone: shell, bottom bar, back".

### Task 3: Watchlist screen (cTrader style)

**Files:** `index.html` (`<script id="phone">`, CSS); Test `part3`

**Interfaces:**
- Consumes: `chWLItems`, `chGroup`, `MACRO.by`, `CTT.spots`, `cttSym`, `cttWatch`, `trVenue`, `sitFor`/`sitWins`, the Focus tags (`fcLiveRead` top 3 → "Running"), `dayRange`/`dayUsed`/`adrOf` as `r.day`, `ncShow(true)`, `pxSplit`.
- Produces:
  - `phWlRows(chip) → [{ sym, name, pc, tag, tagKind, bid, ask, one, spread, lo, hi, pos, used }]`. `one` is set when bid/ask are unknown or the market is crypto.
  - `PH_SCREENS.watch`.
  - Chips: `My list`, `Forex`, `Metals & energy`, `Indices`, `Crypto`, `Bonds`.
  - `phRowOpen(sym)`.
  - A price box calls `phOrder(sym, side)` (Task 8; until then a no-op stub defined here).
  - The account chip calls `phTab("trade")`.
  - Rows update every 2 s while visible (`phTick`).

- [ ] **Step 1: Failing tests** (stub `CTT.state="ready"`, `CTT.spots`, `cttSym` as `t_dayfc` part4 does):
  - `WL_BOXES`: a cTrader row has `.phsell` and `.phbuy` whose text joins to the bid and ask, with the big part in `.phbig`.
  - `WL_ONE`: Bitcoin shows one price (`.phone1`), and no boxes.
  - `WL_NOCT`: with `CTT.state="closed"`, every row shows one price.
  - `WL_CHIPS`: the Forex chip lists only `chGroup` "Forex" markets.
  - `WL_EXPAND`: tapping a row name shows low/high, spread and range used, plus Chart / Market brief / New order.
  - `WL_BOX_TAP`: tapping Buy calls `phOrder(sym, "buy")` (spy).
  - `WL_BELL`: the bell opens `#ncDrawer`.
- [ ] **Step 2: Run** part3. Expected: FAIL.
- [ ] **Step 3: Implement.** Layout as `PhoneCT.dc.html` prices screen: Sell box tint `#3a1820`, Buy `#15264d`, boxes 110 px wide and ≥ 52 px tall.
- [ ] **Step 4: Run** part3. Expected: ok.
- [ ] **Step 5: Commit** "Phone: watchlist with Sell/Buy prices".

### Task 4: Explore, Journal and Menu screens

**Files:** `index.html`; Test `part4`

**Interfaces:**
- Consumes: `phOpen`, `fundCardsData` (first 3), `calAll` (next high-impact event) with `sitTagHTML`, `FUND.news` (first 2), `JN` with `jnStreak`/`jnWorking`/`jnStats`, `authOn`, `GD` (`gdMasterOn`), `CTT.state`.
- Produces:
  - `PH_SCREENS.explore`:
    - tiles News (`phOpen("fund")` with the news panel in view), Calendar, Fundamentals, Trading day, Playbook, Boards;
    - Boards → `phBoards()`, a list of: Overview, Momentum, Day trade, Swing, Trend starting, Forex overview, Forex momentum, Pair picker;
    - "Markets today" cards: Nasdaq 100, US 30, Gold, Dollar index.
  - `PH_SCREENS.journal`:
    - cards: today P&L, kept-the-plan days, last-30-days R;
    - the no-note reminder;
    - today's trades opening `#journal/<id>`;
    - What's working;
    - a "Daily journal" button → `#journal/day`.
  - `PH_SCREENS.menu`:
    - account card;
    - tiles Trading day, Focus this week (`fcOpenCard`), Pair picker, Model guide;
    - list: Notifications (`ncShow(true)`), Challenge guard (`phOpen("trade")` scrolled to the guard panel, state On/Off), Alerts (`watch`), All coins (`screener`), Sync (Settings → Sync), Connections (the cTrader dialog), Log out (`authLogout`).

- [ ] **Step 1: Failing tests:**
  - `EX_TILES`: six tiles with exactly those labels; Playbook opens `page === "playbook"`.
  - `EX_BOARDS`: the list has 8 entries.
  - `JN_TAB`: with a mock `JN` of 2 trades today (one without a note), 2 rows and the reminder.
  - `MENU_ITEMS`: the list contains Notifications, Challenge guard, Alerts, All coins, Sync, Connections, Log out.
  - `JN_LOGGED_OUT`: logged out shows `.authcard` and no reminder.
- [ ] **Step 2–4: Run** part4: FAIL, then implement, then ok.
- [ ] **Step 5: Commit** "Phone: Explore, Journal, Menu".

### Task 5: Full-screen chart and mini chart

**Files:** `index.html`; Test `part5`

**Interfaces:**
- Consumes: `goPage("charts")`, `CH`, `chSave`, `chPaint`, `chWLItems`, the favorite-tool strip (`data-ftool` buttons, `chPickTool`), `dfChip`/`#chFc`, `#chSit`, `RP`.
- Produces:
  - `phChartOpen(sym?)`: sets `PH.chart = { from: {tab, page} }`, `body.phchart`, one pane (`CH.layout="1"`), watchlist column closed, desktop chart toolbar hidden.
  - `phChartClose()`: back to `from`.
  - Mini chart `#phMini`: name, live price, % today, a line from the pane's last 32 closes, ^ button; hidden while the chart is open.
  - Chart buttons:
    - `#phChBar`: `[data-ph="sym"]`, `[data-ph="tf"]`, `[data-ph="draw"]`, `[data-ph="trade"]`, `[data-ph="hub"]`.
    - `#phChClose` (⌄).
    - The left strip uses the existing favorite tools with a hide toggle (`finder-ph` `strip`).
- [ ] **Step 1: Failing tests:**
  - `CH_OPEN`: tapping `#phMini` gives `body.phchart`, and the chart canvas width is ≥ 320 px and height ≥ 560 px at 390 × 844.
  - `CH_CLOSE`: open from Trade → ⌄ returns to the Trade tab.
  - `CH_BAR`: the five `[data-ph]` buttons exist and are ≥ 44 px.
  - `CH_MINI`: `#phMini` text contains `chName(CH.sym)`.
  - `CH_STRIP_HIDE`: hiding persists after reload.
- [ ] **Step 2–4: Run** part5: FAIL, then implement, then ok. Then `bash tests/runall.sh t_charts t_desk`: no errors (desktop untouched).
- [ ] **Step 5: Commit** "Phone: full-screen chart and mini chart".

### Task 6: Bottom sheets: market, timeframe, drawings, chart menu

**Files:** `index.html`; Test `part6`

**Interfaces:**
- Consumes: `pkMarkets`, `chSetSym`, `dkSetTf`, `CH_TFS`/`CH_TFL`, `dkRange` with `["1D","5D","1M","3M"]` labelled Today / This week / 1 month / 3 months, `CH_T`/`chTName`/`chTIco`/`chPickTool` and the favorite tool list, and the existing actions:
  - the indicators dialog, compare, `chaDialog`, `rpEnter`, chart type, object tree (`CH.side`);
  - `psEditor`, `chSnap`, `chChartSettings`;
  - the `#chFc` switch, the sessions switch, `fbOpen` for the market, News and sit-out (`phOpen("fund")`), Journal this trade (`#journal/day`).
- Produces:
  - `phSheet(kind)` with kind `"sym"|"tf"|"draw"|"hub"`; `phSheetClose()`.
  - Timeframe favorites live in `finder-ph` `tfFav` (default `["1m","5m","15m","1h","4h","1d"]`); holding 500 ms toggles one.
  - The drawing tabs are Lines, Fib and shapes, Trade tools, Text and marks; holding a tool toggles its star in the existing favorites.
  - The chart menu adds the switch "Show Sell/Buy" (`PH.sbOn`).
- [ ] **Step 1: Failing tests:**
  - `SH_SYM`: picking "Gold" sets `chName(CH.sym) === "Gold"` and closes the sheet.
  - `SH_TF`: tapping 1H sets the active pane to `1h`.
  - `SH_TF_FAV`: a long press on 30m adds it to `tfFav`.
  - `SH_DRAW`: tapping Trend line sets the active tool to the trend line.
  - `SH_HUB`: Bar replay calls `rpEnter` (spy), and Day forecast toggles `#chFc`.
  - `SH_SCRIM`: tapping the scrim closes the sheet.
  - `PH_SHEET_TAB`: with a sheet open, tapping the Trade tab closes the sheet and leaves the chart.
- [ ] **Step 2–4: Run** part6: FAIL, then implement, then ok.
- [ ] **Step 5: Commit** "Phone: chart sheets".

### Task 7: Trade tab and position details (cTrader style)

**Files:** `index.html`; Test `part7`

**Interfaces:**
- Consumes: `twRows("pos"|"ord")` (both venues), `CTT.acct`/`CTT.info` (balance, equity, margin, free, level; for MEXC the existing balance read), `trAcctPop`, `GD` guard state, `trCloseIt(kind, ref)`, `cttReq` 2110 / 2111 with `volume`, the symbol spec (`twSpec`: `lotSize`, `minVolume`, `stepVolume`), `JN` notes for History, `dfFresh`/`DF.by` for the forecast line.
- Produces:
  - `PH_SCREENS.trade`: account box, a guard line when `gdMasterOn()`, and the Positions (n) | Orders (n) | History switch.
  - `phSwipe(row)`: a left swipe past 60 px reveals Edit and Close; there is no close on a full swipe.
  - `phDetail(key)`: the details sheet.
  - `phConfirm(text, okLabel) → Promise<bool>`: a modal, shared with Tasks 8 and 9.
  - `phCloseHalf(row)`: volume = floor(volume / 2 / step) × step. Disabled with "too small to split" when below `minVolume`.
  - `phStopToEntry(row)`: 2110 with the stop at the entry, keeping the target. Disabled until price is past the entry in the trade's favour.
  - Close all lists the trades in the confirm text.
- [ ] **Step 1: Failing tests** (fake `CTT` positions and a spy `cttReq` as in `t_dayfc` part4; one MEXC position via `MXT` mocks):
  - `TR_ROWS`: two cTrader rows and one MEXC row with side, lots and P&L.
  - `TR_SWIPE`: a swipe shows Edit/Close; Close → confirm → exactly one 2111 with the full volume.
  - `TR_CANCEL`: Close → Cancel sends nothing.
  - `TR_HALF`: volume 100, step 10 → 2111 with 50. A volume equal to `minVolume` → button disabled.
  - `TR_BE`: price below the entry on a Buy → disabled; above → 2110 with `stopLoss` = entry and the target kept.
  - `TR_ALL`: the Close all confirm text names every trade.
  - `TR_GUARD`: with the guard on, the guard line shows the loss room.
  - `PH_DETAIL_GONE`: removing the position from `CTT.positions` while its sheet is open closes the sheet.
  - `TR_ONLY`: spy calls contain only 2110 / 2111 / 2108.
- [ ] **Step 2–4: Run** part7: FAIL, then implement, then ok. Then `bash tests/runall.sh t_trade t_guard`: no errors.
- [ ] **Step 5: Commit** "Phone: Trade tab, swipe, position details".

### Task 8: New order page and the chart's Sell/Buy bar

**Files:** `index.html`; Test `part8`

**Interfaces:**
- Consumes:
  - The Trade page ticket: `TR`, `trSetSym`, inputs `trPrice`/`trSL`/`trTP`/`trSize`, `trSubmit()`, `trSizeCalc`.
  - The ticket hosting pattern of `dkTicketHost`/`dkTicketPark`.
  - `dfFresh`/`DF.by` for `open` and `move`, `phOrderLevels`, `pxSplit`, `sitFor`, `ruleGate` (text only, for the checks box), `guardGate`, `CTT.state`, `authOn`.
- Produces:
  - `phOrder(sym, side)`: the full-screen order page `#phOrder`:
    - header and back;
    - the Sell/Buy boxes (the chosen side outlined; tapping one switches `TR.side`);
    - Market / Limit / Stop;
    - lots − / +;
    - stop and target filled from `phOrderLevels`, with Halfway / Edge / Stretch chips;
    - the checks box;
    - the button "Buy <lots> <name> at market" (blue `#2f6fed`) or "Sell …" (red `#b8263a`), which calls `trSubmit()`.
    - The ticket's own controls are moved in and parked back on leave.
  - `#phSB` on the chart (when `PH.sbOn` and cTrader or MEXC can trade the symbol): Sell box · lots · Buy box. Each opens `phOrder`.
  - The old Quick trade box is hidden in phone mode.
  - Not connected or logged out → the page shows "Connect cTrader to trade" (or the login card) with a Connect button, and no send button.
- [ ] **Step 1: Failing tests:**
  - `OR_FILL`: `phOrder("CT:US30","buy")` with a mock forecast (open 47954.6, move 120) → `trSL` 47954.6 and `trTP` 48074.6, button text "Buy 0.50 US 30 at market".
  - `OR_SWITCH`: tapping Sell flips `TR.side`, recalculates the levels and turns the button red.
  - `OR_SEND`: the button calls `trSubmit` once (spy); no 2106 before the tap.
  - `OR_SIT`: a mock sit-out window → the checks box shows "Careful" or "Sit out".
  - `OR_NOFC`: no forecast → SL/TP empty.
  - `PH_ORDER_DROP`: `CTT.state = "closed"` while open → "Connect cTrader to trade" and no send button.
  - `SB_BAR`: on the chart `#phSB` shows the bid/ask from `CTT.spots`; tapping Buy opens `#phOrder` and sends nothing.
  - `SB_OFF`: the "Show Sell/Buy" switch hides `#phSB`.
  - `OR_PARK`: leaving the page puts the ticket back on the Trade page (`$("trSize")` inside `#page-trade`'s container).
- [ ] **Step 2–4: Run** part8: FAIL, then implement, then ok. Then `bash tests/runall.sh t_trade t_qt t_sitout t_dayfc`: no errors.
- [ ] **Step 5: Commit** "Phone: order page and Sell/Buy bar".

### Task 9: Check before a dragged line moves a real stop or target

**Files:** `index.html` (`trLineDown`/`trLineUp` in the trade script, phone-only branch); Test `part9`

**Interfaces:**
- Consumes: `phOn`, `phConfirm`, `trLineDown`, `trLineMove`, `trLineUp`, `TW.drag`, `trMoney`.
- Produces:
  - In `trLineDown`, phone only: record `TW.drag.y0`. In `trLineUp`, phone only, for `it.kind !== "qt"`:
    - if the finger moved < 8 px → treat it as a click;
    - else await `phConfirm("Move stop to <price>? Risk becomes <money>", "Move")` (target: "Move target to <price>? Profit at target <money>"; pending entry: "Move order to <price>?");
    - false → `TW.drag = null`, repaint, send nothing.
  - Desktop path unchanged.
- [ ] **Step 1: Failing tests:**
  - `DR_ASK`: phone, a position with a stop; drive `trLineDown`/`trLineMove`/`trLineUp` on the stop line 40 px down → the confirm shows the new price and no call yet; Move → one 2110 with the new `stopLoss`.
  - `DR_CANCEL`: Cancel → no call, and the line is back at the old price.
  - `DR_SMALL`: a 5 px move → no confirm, no call.
  - `PH_DRAG_TAB`: tapping a tab while the confirm shows dismisses it and sends nothing.
  - `DR_DESKTOP`: a 1400 px context → the drop sends 2110 with no confirm (as today).
- [ ] **Step 2–4: Run** part9: FAIL, then implement, then ok. Then `bash tests/runall.sh t_tvx t_trade`: no errors.
- [ ] **Step 5: Commit** "Phone: confirm before a dragged line moves a stop or target".

### Task 10: Notes, version, regression

**Files:** `CLAUDE.md` (a "Phone layout" bullet listing `PH`, `phOn`/`phSync`, `phTab`/`phOpen`/`phBack`/`phHash`, `PH_SCREENS`, `phWlRows`, `phChartOpen`, `phSheet`, `phDetail`/`phConfirm`/`phCloseHalf`/`phStopToEntry`, `phOrder`, `#phSB`, the `trLineUp` phone check, `pxSplit`/`phOrderLevels`, test `t_phone`), `version.json`, `sw.js`, `index.html` (bump).

- [ ] **Step 1:** Write the CLAUDE.md bullet. Also update the Tabs bullet: "Phones keep the bottom bar and More sheet" becomes "Phones use the phone shell (`<script id="phone">`)".
- [ ] **Step 2:** `TZ=Asia/Manila bash bump-version.sh`.
- [ ] **Step 3:** `bash tests/runall.sh t_phone t_mob t_mob2 t_tabs t_charts t_desk t_trade t_qt t_guard t_journal t_dayfc t_sitout t_tvx t_smoke`. Expected: every suite's result line `errors: none`.
- [ ] **Step 4:** Look at four 390 × 844 screenshots (Watchlist, chart with `#phSB`, Trade tab, order page) against the mockups; fix anything clipped or overlapping.
- [ ] **Step 5: Commit** "Phone layout: notes and version".
