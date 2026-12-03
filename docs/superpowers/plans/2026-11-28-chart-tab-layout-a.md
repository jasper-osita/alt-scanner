# The chart tab in layout A — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn a chart tab into a TradingView-style workstation: header timeframe buttons, a bottom bar (range, clock, session, scale), Sell/Buy always on (Quick trade, compact), an icon strip switching a right panel (Watchlist + Today's read, Alerts, Boards, Calendar, News, Order ticket), Scanner hits in the drawer, and "Show beside a chart instead".

**Architecture:** A new `<script id="desk">` after `<script id="tabs">` holds the state `DK` and everything new. "Desk mode" (`body.desk`) is on only while a chart tab is on screen on desktop (`dkOn()`); the existing chart screen (`chBuild` markup) gets a 4th grid column (the icon strip) and the existing right column `#chWL` becomes the panel host. Existing pieces are reused: `chWLRender` (Watchlist, Objects, Data), the Trade watch (`twMount`/`twRender`) as the drawer, Quick trade (`qtBuild`/`qtUpdate`) as Sell/Buy, the Trade page's `.trticket` moved into the panel and back (the `ovcHost`/`ovcPark` pattern).

**Tech Stack:** Plain JS in `index.html`, Lightweight Charts, Playwright tests with `tests/mock.py` (cTrader trading mock `ct_handler(OPTS)` as in `tests/t_qt.py`).

**Spec:** `docs/superpowers/specs/2026-11-28-chart-tab-layout-a-design.md` (read it with this plan).

## Global Constraints

- Everything stays in `index.html`; scripts in order core, UI, charts, extras, trade, tabs, then the new `desk`. Core stays DOM-free. New names start `dk`/`DK` (checked free); check any other new name with `grep -n "function <name>\b"`.
- Plain-language UI copy, sentence case. Tests run on mocks and never place real orders. After changes: `TZ=Asia/Manila bash bump-version.sh`.
- Nothing changes in how an order is built, confirmed or sent (`cttPlace`, `mxtPlace`, `qtPlace`, order lines). The only trade-script changes allowed: Quick trade's box markup (compact line, spread, venue), the one-time "Ask to confirm on: Demo" switch, the Trade page's `page === "trade"` guards becoming `trLive()`, the Trade watch's Scanner hits tab, and where the Long/Short order panel docks.
- Desk chrome (strip, panel switching, bottom bar, automatic Quick trade, the ticket in the panel) shows only when `dkOn()`: desktop (`!isPhone()`), `page === "charts"`, `!OVC.on`, `!CHDLG.on`, `chBuilt`. Phones, the Overview charts and the coin window look as today.
- A 1440 px laptop must show no less chart than before with the panel open: the panel's default width is 260 px (260 + the 40 px strip = the old 300 px watchlist column).
- Per device (localStorage `finder-desk`): the open panel, its width, the chosen board. Not synced.

## Known traps (learned building the tabs, piece 1)

- **Load-time code and `const`/`let`.** A later script's top-level function replaces an earlier one with the same name, but a `const`/`let` used before its line runs throws ("Cannot access … before initialization") and **aborts the rest of that script** (the whole tab row once vanished this way). In `<script id="desk">`, don't call anything at load that reaches a `const` defined further down; render from a boot step at the end of the script.
- **The chart engine is shared.** `OVC.on` (the Overview borrows the chart) and `CHDLG.on` (the coin window borrows it) put `CH` into someone else's state: never read the chart tab's settings, save views or show desk chrome while either is on. `chSave()` already calls `tbSyncActiveChart()` and `chLoad()` calls `tbViewHook(P)`; don't break those hooks.
- **Late candles.** Every pane has `P.tok`; `chLoad` and pollers drop results whose token changed. Keep that guard on anything async that writes into a pane.
- **Test waits.** Wait on the pane's loaded market (`chVis()[i].sym === …` and `.t.length`), not only `CH.sym`, which changes before the candles arrive (a part-4 race in `t_tabs`).
- **Observers.** `mirrorSide` runs on every attribute change of `#liveBadge`; anything it calls must set attributes only when the value differs, or it loops.
- **`ncAdd` is wrapped twice already** (Telegram in extras, the tab 🔔 in tabs). Wrap again only by reassigning `ncAdd` the same way.
- **Test noise.** `tests/runall.sh` drops lines containing "Failed to load resource" (relay URLs the static test server doesn't serve, e.g. in `t_chx`); a test fails only on a Traceback, `errors: [...]`, or a `*Error:` line. Run one test file at a time with `bash tests/runall.sh <name>` (port 8765), or in parallel only inside separate network namespaces.
- **Orders in tests.** The mocked cTrader trading socket logs every sent message in `CT_TRADE["log"]` (payload 2106 = a new order); trading tests assert that count doesn't move unless the test means to place a mock order.
- **Commits.** As Jas: `git -c user.email=jasperosita18@gmail.com -c user.name="Jasper Osita" commit`, message ending with the Co-Authored-By and Claude-Session lines the session gives you.

## Review Focus

1. **Narrow desktop windows (761–1100 px)**, where today's watchlist drops under the chart → the panel drops under the chart as today and the strip lies flat above it; the chart column never goes below 600 px and the page never scrolls sideways. Test in Task 1.
2. **Switching chart tabs with a market-specific panel open** (Today's read, Alerts order, the ticket) → the panel follows the new tab's market at once. Tests in Task 4 and Task 6.
3. **The chart borrowed by the Overview or the coin window while Quick trade, a panel or the ticket is active** → none of it shows there, and the ticket is never left inside a hidden chart page. Tests in Task 3 and Task 6.
4. **No scan yet, the forex scan not run, an empty board** → the Boards panel and the Scanner hits tab show a plain note, never a blank or an error. Test in Task 5.
5. **A range longer than the market's history or the 5000-candle cap** (1Y on 1m, a new listing) → shows everything there is and stops loading. Test in Task 2.

---

### Task 1: Desk mode, the icon strip and the panel

**Files:**
- Modify: `index.html` — new `<script id="desk">` before the service-worker script; `chWLRender` (`index.html:8979`): bail out when another panel owns `#chWL`, and in desk mode the hide button (›) closes the panel; calls to `dkSync()` (guarded with `typeof dkSync === "function"`) at the end of `pgShow`, `chPageShown(true)` (after `chQuotesFetch()`), `ovcHost`, `ovcPark`, `chDlgStart`, `chDlgEnd`, `chFocus`, and on window `resize`; CSS at the end of the stylesheet.
- Test: create `tests/t_desk.py` (imports `asyncio, sys, os, re`; skeleton of `tests/t_tabs.py`: `F`, `check`, `PARTS`, parts get `pg`/`q`/`wait` by name; the browser setup of `tests/t_qt.py`: `OPTS = {"secret": "sec", "token": "tok", "live": True, "scope": "SCOPE_TRADE", "demo2": True, "names": True}`, `ct_handler(OPTS)`, MEXC mocks, `finder-ctrader` set after the first load, `setup(ctx, start=None)`, viewport 1440×900).

**Interfaces:**
- Produces:
  - `DK = { panel: "wl"|"alerts"|"boards"|"cal"|"news"|"ticket"|null, w: number, board: string }`, read from `lsGet("finder-desk", {})` with defaults `{ panel: "wl", w: 260, board: "day" }`; `dkSave()`.
  - `DK_PANELS = [["wl", "Watchlist"], ["alerts", "Alerts"], ["boards", "Scanner boards"], ["cal", "Economic calendar"], ["news", "News and fundamentals"], ["ticket", "Order ticket"]]` (label = the icon's `aria-label` and `title`).
  - `DK_RENDER: { [panel]: () => string }` — later tasks register `alerts`, `boards`, `cal`, `news`; `ticket` is Task 6's.
  - `dkOn() -> boolean`, `dkSync() -> void` (toggles `body.desk` and `body.dkshut` (panel closed), builds `#dkStrip` once inside `.chbody` after `#chWL`, sets `--dkw` to `DK.w + "px"`, renders the panel), `dkOpen(k: string|null) -> void` (the open icon again → `null`), `dkPanelRender() -> void`, `dkOwnsPanel() -> boolean` (`dkOn() && DK.panel !== "wl"`).
  - Resize: `#dkGrip` on the panel's left edge; `DK.w` clamped 240–600, saved on release.

- [ ] **Step 1: Write the failing test** — `part1(pg, q, wait)`:

```python
await q("() => goPage('charts')"); await wait("() => chBuilt && chVis()[0].t.length > 50")
check("desk mode in a chart tab", await q("() => document.body.classList.contains('desk')"))
icons = await q("() => [...document.querySelectorAll('#dkStrip [data-dkp]')].map(b => b.getAttribute('aria-label'))")
check("icon strip", icons == ["Watchlist", "Alerts", "Scanner boards", "Economic calendar", "News and fundamentals", "Order ticket"], icons)
check("Watchlist keeps Objects and Data", await q("() => DK.panel === 'wl' && !!document.querySelector('#chWL [data-side=\"obj\"]') && !!document.querySelector('#chWL [data-side=\"data\"]')"))
r = await q("() => { const a = document.getElementById('chGrid').getBoundingClientRect().width; document.body.classList.remove('desk'); const b = document.getElementById('chGrid').getBoundingClientRect().width; dkSync(); return [Math.round(a), Math.round(b)]; }")
check("no less chart than before at 1440 px", r[0] >= r[1] - 1, r)
w0 = await q("() => document.getElementById('chGrid').getBoundingClientRect().width")
await pg.click('#dkStrip [data-dkp="alerts"]'); await asyncio.sleep(0.3)
check("another panel replaces the watchlist", await q("() => DK.panel === 'alerts' && !document.querySelector('#chWL .chwr')"))
await pg.click('#dkStrip [data-dkp="alerts"]'); await asyncio.sleep(0.4)
check("the open icon closes the panel; the chart gets the width", await q(f"() => DK.panel === null && document.getElementById('chGrid').getBoundingClientRect().width > {w0} + 200"))
await pg.click('#dkStrip [data-dkp="wl"]'); g = await q("() => { const r = document.getElementById('dkGrip').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }")
await pg.mouse.move(g[0], g[1]); await pg.mouse.down(); await pg.mouse.move(g[0] - 100, g[1], steps=5); await pg.mouse.up()
check("drag the edge to widen the panel", await q("() => DK.w >= 350 && DK.w <= 370 && lsGet('finder-desk').w === DK.w"))
await pg.reload(); await ready(pg); await wait("() => document.body.classList.contains('desk') && chBuilt")
check("open panel and width remembered", await q("() => DK.panel === 'wl' && DK.w >= 350"))
await q("() => goPage('overview')"); await wait("() => OVC.on === 'c'")
check("no desk chrome on the Overview chart", await q("() => !document.body.classList.contains('desk') && getComputedStyle(document.getElementById('dkStrip')).display === 'none'"))
await q("() => goPage('charts')"); await wait("() => document.body.classList.contains('desk')")
await q("() => chFocus(true)"); check("focus mode hides strip and panel", await q("() => getComputedStyle(document.getElementById('dkStrip')).display === 'none' && getComputedStyle(document.getElementById('chWL')).display === 'none'")); await q("() => chFocus(false)")
await pg.set_viewport_size({"width": 1000, "height": 800}); await asyncio.sleep(0.5)
check("narrow window: chart ≥ 600 px, no sideways scroll", await q("() => document.getElementById('chGrid').getBoundingClientRect().width >= 600 && document.documentElement.scrollWidth <= innerWidth + 1"))
await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(0.5)
check("phones: no desk mode", await q("() => !document.body.classList.contains('desk')"))
await pg.set_viewport_size({"width": 1440, "height": 900}); await q("() => { DK.w = 260; dkSave(); dkSync(); }")
```

- [ ] **Step 2: Run it to verify it fails** — `bash tests/runall.sh t_desk`. Expected: `FAIL desk mode in a chart tab` (and the rest).
- [ ] **Step 3: Implement** the Interfaces. CSS: `body.desk .chbody{grid-template-columns:40px minmax(0,1fr) var(--dkw) 40px}`, `body.desk.dkshut .chbody` with a 0 panel column, `#dkStrip` hidden unless `body.desk` (and hidden under `body.chfocus`, as is `#chWL`); at ≤1100 px the panel and the strip follow today's watchlist rule (under the chart), the strip as a row. Unregistered panels render `<div class="empty">This panel is coming.</div>` until their task lands.
- [ ] **Step 4: Run** `bash tests/runall.sh t_desk t_charts t_chlayout t_tabs t_ovch`. Expected: all pass.
- [ ] **Step 5: Commit** — `"Desk: the icon strip and the right panel on chart tabs"`.

### Task 2: Header timeframe buttons and the bottom bar

**Files:**
- Modify: `<script id="desk">`; `chScaleMenu` (`index.html:7803`): move its `onPick` body into `chScaleSet(P, k)` and call that (behaviour unchanged).
- Test: `tests/t_desk.py` `part2`.

**Interfaces:**
- Consumes: Task 1 (`dkOn`, `dkSync`); `chActP()`, `chLoadOlder(P)`, `CH_MAXBARS` (5000), `tdKey(ms)`, `tdStart(key)`, `sessH(ms)`, `sessD(ms)`, `PHT_MS`.
- Produces:
  - `DK_TFS = ["1m", "5m", "15m", "1h", "4h", "1d", "1w"]`; `#dkTf` in `.chbar` right after the market picker: one button per tf (`data-dtf`, label `CH_TFL[tf]`, `aria-pressed` = the active pane's tf) and "More timeframes" (`#dkTfMore`, a `chMenu` of the other `CH_TFS`); `dkSetTf(tf)` sets the active pane's `.chtf` select and runs its `onchange`.
  - `DK_RANGES = ["1D", "5D", "1M", "3M", "6M", "YTD", "1Y", "All"]`; `dkRangeStart(k, now, t) -> number|null` (pure): 1D `tdStart(tdKey(now))`; 5D `tdStart` of the 5th distinct `tdKey` counted back from the end of `t` (`null` when `t` has fewer than 5); 1M/3M/6M/1Y the same PHT date and time 1/3/6/12 months back; YTD 1 January 00:00 PHT of now's PHT year; All `t[0]`.
  - `dkRange(k) -> Promise<void>`: on `chActP()`, loads older candles (`chLoadOlder`, awaiting each) until the start is covered, the pane has `CH_MAXBARS` candles or `P.noOlder`; then sets the visible range from the first candle at or after the start to the newest.
  - `DK_SESS = [["Asia", 8, 12], ["London", 12, 18], ["London lunch", 18, 19.5], ["Pre-NY", 19.5, 21.5], ["NY AM", 21.5, 24], ["NY PM", 0, 4]]` (session-clock hours, CLAUDE.md); `dkSessText(ms) -> string`: `"<name> · <h>h <mm>m left"`, or between 4 and 8 `"Next: Asia in <h>h <mm>m"`.
  - `#dkBar` under `#chGrid` (desk mode only): `[data-dr]` range buttons, `#dkClock` (`HH:MM:SS PHT`, every second), `#dkSess` (every 15 s), and `[data-dsc="pct"|"log"|"auto"]` → `chScaleSet(chActP(), "m2"|"m1"|"auto")`; pressing an on "pct"/"log" again → `"m0"`. `aria-pressed` follows `chCS().scMode` and the pane's `autoScale`.
  - `chScaleSet(P, k)` with `k` as in today's menu (`"reset"`, `"auto"`, `"inv"`, `"m0"`…`"m3"`, …).

- [ ] **Step 1: Write the failing test** — `part2(pg, q, wait)`:

```python
check("session text, summer", await q("() => dkSessText(Date.UTC(2026, 6, 15, 5, 0))") == "London · 5h 00m left")
check("session text, New York winter (an hour later in PHT)", await q("() => dkSessText(Date.UTC(2026, 11, 15, 5, 0))") == "London · 6h 00m left")
check("between sessions", await q("() => dkSessText(Date.UTC(2026, 6, 15, 21, 30))") == "Next: Asia in 2h 30m")
r = await q("""() => { const now = Date.UTC(2026, 10, 28, 4, 0), H = 3600e3, t = []; for (let i = 240; i >= 0; i--) { const x = now - i * H, d = sessD(x).getUTCDay(); if (d !== 0 && d !== 6) t.push(x); }
  const keys = [...new Set(t.map(tdKey))];
  return [dkRangeStart('1D', now, t) === tdStart(tdKey(now)), dkRangeStart('5D', now, t) === tdStart(keys.at(-5)), dkRangeStart('5D', now, t.slice(-30)) === null,
    dkRangeStart('1M', now, t) === Date.UTC(2026, 9, 28, 4, 0), dkRangeStart('YTD', now, t) === Date.UTC(2025, 11, 31, 16, 0), dkRangeStart('1Y', now, t) === Date.UTC(2025, 10, 28, 4, 0), dkRangeStart('All', now, t) === t[0]]; }""")
check("range starts", r == [True] * 7, r)
await q("() => { CH.layout = '1'; chApplyLayout(); chSetSym('BTCUSDT'); }"); await wait("() => chVis()[0].sym === 'BTCUSDT' && chVis()[0].t.length > 50")
await pg.click('#dkTf [data-dtf="15m"]'); await wait("() => chActP().tf === '15m' && chActP().t.length > 50")
check("timeframe button sets the active chart", await q("() => chActP().pane.querySelector('.chtf').value === '15m' && document.querySelector('#dkTf [data-dtf=\"15m\"]').getAttribute('aria-pressed') === 'true'"))
await pg.click('#dkBar [data-dr="1M"]'); await wait("() => chActP().t.length >= 2800", 60); await asyncio.sleep(0.5)
check("1M loads older candles and shows the month", await q("() => { const P = chActP(), r = P.chart.timeScale().getVisibleLogicalRange(), s = dkRangeStart('1M', Date.now(), P.t); return Math.abs(P.t[Math.max(0, Math.ceil(r.from))] - s) <= 900e3 && r.to >= P.t.length - 2; }"))
await pg.click('#dkTf [data-dtf="1m"]'); await wait("() => chActP().tf === '1m' && chActP().t.length > 50")
done = await q("() => Promise.race([dkRange('1Y').then(() => true), new Promise(r => setTimeout(() => r(false), 90000))])")
check("a range past the 5000-candle cap stops and shows everything", done and await q("() => { const P = chActP(), r = P.chart.timeScale().getVisibleLogicalRange(); return P.t.length <= 5000 && r.from <= 0.5; }"))
c1 = await q("() => document.getElementById('dkClock').textContent"); await asyncio.sleep(1.2); c2 = await q("() => document.getElementById('dkClock').textContent")
check("clock ticks", bool(re.match(r"^\d\d:\d\d:\d\d PHT$", c1)) and c1 != c2, [c1, c2])
await pg.click('#dkBar [data-dsc="log"]'); check("log scale", await q("() => chCS().scMode === 1"))
await pg.click('#dkBar [data-dsc="log"]'); check("log off again", await q("() => chCS().scMode === 0"))
await pg.click('#dkTf [data-dtf="15m"]')
```

- [ ] **Step 2: Run it to verify it fails** — Expected: `ReferenceError: dkSessText is not defined` (part 2 crashes; part 1 passes).
- [ ] **Step 3: Implement** the Interfaces, and `chScaleSet` in the charts script.
- [ ] **Step 4: Run** `bash tests/runall.sh t_desk t_charts t_chx t_tvx`. Expected: all pass.
- [ ] **Step 5: Commit** — `"Desk: timeframe buttons, range buttons, clock, session and scale under the chart"`.

### Task 3: Sell / Buy always on (Quick trade, compact)

**Files:**
- Modify: `index.html` trade script — `qtBuild` (`index.html:11838`): the bar gains `#qtSpread` between Sell and Buy and `#qtVenue` (where the order goes); `qtUpdate` (`11879`) fills both; `.qtbox.compact` hides every row but the bar until Sell/Buy is clicked (`QT.armed`) or the gear is open. `<script id="desk">`: `dkQtWant`, the show/hide button, the one-time switch; guarded `dkSync()` calls at the end of `rpEnter` and `rpExit`.
- Test: `tests/t_desk.py` `part3`.

**Interfaces:**
- Consumes: Task 1 (`dkOn`, `dkSync`); `CH.qt`, `qtBuild()`, `qtUpdate()`, `QT`, `qtSave()`, `trVenue(sym)`, `CTT.state`, `cttSym(sym)`, `mxtOn()`, `RP.on`, `#chQtBtn`.
- Produces:
  - `dkQtWant() -> boolean` — `dkOn() && !RP.on && !CH.qtHide` and Quick trade can trade `CH.sym`: `trVenue(CH.sym) === "ct" ? CTT.state === "ready" && !!cttSym(CH.sym) : mxtOn()`.
  - In desk mode `dkSync` sets `CH.qt = dkQtWant()` and calls `qtBuild()` when it changes (outside desk mode `CH.qt` keeps today's meaning: the toolbar toggle). In desk mode `#chQtBtn` toggles `CH.qtHide` (saved with `CH`).
  - `#qtSpread` text = Buy price − Sell price in the market's price format; `#qtVenue` = the account as `trRender` names it (`<broker> demo|live <login>`) or `"MEXC futures"`.
  - One-time: if `localStorage["finder-qt-cfdemo-v1"]` is missing → `QT.cfDemo = true; qtSave()`; then set it.

- [ ] **Step 1: Write the failing test** — `part3(pg, q, wait)` (cTrader set-up lines copied from `tests/t_qt.py`: `exF = mexc`, `trSave({ ...trCfg(), acct: '777' })`, `macroScan(true)`, wait for `MACRO.rows.some(r => r.ct)`):

```python
sent = lambda: [p for t, p in CT_TRADE["log"] if t == 2106]
await q("() => { tbActivate(tbOpenChart('CT:XAUUSD', { reuse: true }).id); CH.layout = '1'; chApplyLayout(); }")
check("Sell/Buy show by themselves", await wait("() => CTT.state === 'ready' && !!document.getElementById('qtBox')", 40))
await wait("() => { const x = cttSym('CT:XAUUSD'); return x && (CTT.spots[x.symbolId] || {}).bid > 0; }", 20); await asyncio.sleep(1)
r = await q("() => { const b = document.getElementById('qtBox'); return [b.classList.contains('compact'), !!(document.getElementById('qtSpread').textContent.trim()), /demo/i.test(document.getElementById('qtVenue').textContent)]; }")
check("one compact line with the spread and where the order goes", r == [True, True, True], r)
check("demo asks twice from now on", await q("() => QT.cfDemo === true && localStorage.getItem('finder-qt-cfdemo-v1') !== null"))
n = len(sent()); await q("() => document.querySelector('#qtBox [data-qs=\"buy\"]').click()"); await asyncio.sleep(1)
check("first click only arms (no order), the box opens up", len(sent()) == n and await q("() => !!QT.armed && !document.getElementById('qtBox').classList.contains('compact')"))
await q("() => { QT.armed = null; qtUpdate(); }")
await q("() => document.getElementById('chQtBtn').click()"); check("toolbar button hides it, remembered", await q("() => !document.getElementById('qtBox') && CH.qtHide === true && lsGet('finder-charts').qtHide === true"))
await q("() => document.getElementById('chQtBtn').click()"); await wait("() => !!document.getElementById('qtBox')")
await q("() => rpEnter()"); check("not in replay", await wait("() => !document.getElementById('qtBox')", 5)); await q("() => rpExit()")
await q("() => goPage('macroov')"); await asyncio.sleep(1); check("not on the Overview chart", await q("() => !document.getElementById('qtBox')"))
await q("() => { QT.cfDemo = false; qtSave(); }"); await pg.reload(); await ready(pg)
check("turning demo confirm off sticks", await q("() => QT.cfDemo === false"))
```

- [ ] **Step 2: Run it to verify it fails** — Expected: `FAIL Sell/Buy show by themselves`.
- [ ] **Step 3: Implement** the Interfaces.
- [ ] **Step 4: Run** `bash tests/runall.sh t_desk t_qt t_trade t_trlines`. Expected: all pass (t_qt still clicks `#chQtBtn` on a chart: in desk mode the box is already there, so adjust t_qt only if its first step now hides the box — make it click only when `!$('qtBox')`).
- [ ] **Step 5: Commit** — `"Desk: Sell and Buy always on the chart (Quick trade, one compact line)"`.

### Task 4: Today's read, Alerts, Calendar and News panels

**Files:**
- Modify: `<script id="desk">`; `chWLRender`: in desk mode append `dkReadHTML(CH.sym)` at the foot of the Watchlist.
- Test: `tests/t_desk.py` `part4`.

**Interfaces:**
- Consumes: Task 1 (`DK_RENDER`, `dkOpen`, `dkPanelRender`); `fundCardsData()` (`[{ k, sym, v: [cls, text], L: [[score, text], …] }]`), `tbSameMkt(a, b)`, `TD.markets` (`{ mk, call }`), `tdMk(sym)`, `TD_CALL`, `CHA`, `chaRows()`/`chaListBind()` (today's alerts list rows and buttons), `chaDialog(P)`, `WL.alerts`, `calAll()` (`{ id, at, ccy, title, impact, forecast, previous }` + actual via `calActual`), `FUND.news.items` (`{ title, link, t, src, tag }`), `naMine()` (`[{ k, tag: [...] }]`), `fbOpen(k)`, `newsBig(title)`.
- Produces:
  - `dkReadHTML(sym) -> string`: the card from `fundCardsData()` whose `sym` is the same market (`tbSameMkt`) → its `v[1]` and the first reason `L[0][1]`; else the Trading day call `TD_CALL[m.call][0]` of `TD.markets.find(m => m.mk === tdMk(sym))`; else `""`. Wrapped in `<div class="dkread">` with the heading "Today's read".
  - `DK_RENDER.alerts`: "Create alert" (Alt+A → `chaDialog(chActP())`), chart alerts for `CH.sym` first then the rest (today's row markup and on/off/delete via `chaListBind`), then price alerts (`WL.alerts`, not fired) with a delete button; a click on another market's row → `chSetSym(sym)`.
  - `dkCalItems(now) -> Array` — `calAll()` items whose PHT date is today or tomorrow and `impact` is `"High"` or `"Medium"`, in time order. `DK_RENDER.cal` lists them (PHT time, countdown, impact, currency, title, forecast, previous, actual when out) and "Open the calendar" → `TB.home = "calendar"; tbActivate("home")`.
  - `DK_RENDER.news`: `FUND.news.items` newest first (max 30), big ones (`newsBig`) marked; a click → `fbOpen(m.k)` for `naMine().find(y => y.tag.includes(x.tag))`, else opens `x.link` in a new tab.
  - The open panel re-renders when the chart's market changes (`tbSyncActiveChart`/`chSetSym` → `dkPanelRender()`), and every 15 s.

- [ ] **Step 1: Write the failing test** — `part4(pg, q, wait)`:

```python
g = await q("() => { const c = fundCardsData().find(c => c.k === 'Gold'); return c && c.sym ? [c.sym, c.v[1]] : null; }")
check("Today's read for Gold", bool(g) and g[1] in await q(f"() => dkReadHTML('{g[0]}')"), g)
check("nothing for a market Fundamentals and Trading day don't cover", await q("() => dkReadHTML('ZZZUSDT') === ''"))
await q("() => { CHA = [{ id: 'a1', sym: 'ETHUSDT', tf: '15m', L: { k: 'price' }, op: 'cross', R: { k: 'val', v: 1 }, trig: 'once', on: true }, { id: 'a2', sym: CH.sym, tf: '15m', L: { k: 'price' }, op: 'cross', R: { k: 'val', v: 2 }, trig: 'once', on: true }]; chaSave(); dkOpen('alerts'); }")
check("Alerts: this market's first, with on/off and delete", await q("() => { const rows = [...document.querySelectorAll('#chWL [data-caid]')]; return rows[0].dataset.caid === 'a2' && !!document.querySelector('#chWL [data-ca=\"tog\"]') && !!document.querySelector('#chWL [data-ca=\"rm\"]'); }"))
r = await q("""() => { const now = Date.now(), day = 864e5, k = ms => phtDayKey(ms); CAL.items = [{ id: 'e1', at: now + 2 * 3600e3, ccy: 'USD', title: 'GDP', impact: 'High', forecast: '2%', previous: '1%' }, { id: 'e2', at: now + 3600e3, ccy: 'USD', title: 'Low thing', impact: 'Low' },
  { id: 'e3', at: now + day, ccy: 'EUR', title: 'CPI', impact: 'Medium' }, { id: 'e4', at: now + 3 * day, ccy: 'JPY', title: 'Later', impact: 'High' }];
  return dkCalItems(now).map(x => x.id).filter(id => id.startsWith('e')); }""")
check("Calendar: today and tomorrow, medium and high, in time order", r == ["e1", "e3"], r)
await q("() => { FUND.news = { at: Date.now(), items: [{ title: 'Gold jumps on Fed cut bets', link: 'https://x/1', t: Date.now() - 60e3, src: 'T', tag: 'GOLD' }, { title: 'Older story', link: 'https://x/2', t: Date.now() - 3600e3, src: 'T', tag: '' }] }; window.__fb = null; window.fbOpen = fbOpen = k => { window.__fb = k; }; dkOpen('news'); }")
check("News: newest first", await q("() => document.querySelector('#chWL .dknews').innerText.indexOf('Gold jumps') < document.querySelector('#chWL .dknews').innerText.indexOf('Older story')"))
await q("() => document.querySelector('#chWL .dknews [data-ni=\"0\"]').click()"); check("a headline opens its market's brief", await q("() => window.__fb === 'Gold'"))
await q("() => { dkOpen('wl'); const b = tbOpenChart('BTCUSDT', { reuse: true }); tbActivate(b.id); }")
check("the panel follows the chart tab's market", await q("() => { const d = document.createElement('div'); d.innerHTML = dkReadHTML(CH.sym); const el = document.querySelector('#chWL .dkread'); return CH.sym === 'BTCUSDT' && (el ? el.textContent : '') === d.textContent; }"))
```
(The alert rows need `data-caid` with the alert id: add it to `chaRows()`'s row (`index.html:9672`); 24 hours ahead is always tomorrow's PHT date, so e3 counts.)

- [ ] **Step 2: Run it to verify it fails** — Expected: `ReferenceError: dkReadHTML is not defined`.
- [ ] **Step 3: Implement** the Interfaces.
- [ ] **Step 4: Run** `bash tests/runall.sh t_desk t_tvx t_fund t_calview t_brief`. Expected: all pass.
- [ ] **Step 5: Commit** — `"Desk: Today's read, and the Alerts, Calendar and News panels"`.

### Task 5: Boards panel, Scanner hits and "Show beside a chart instead"

**Files:**
- Modify: `<script id="desk">`; `twRender` (`index.html:12059`): a 4th tab `["hits", "Scanner hits", n]` whose body is `dkHitsHTML()`; markup: one `<div class="besiderow" data-page="<page>"><button class="btn sm" data-beside="<page>">Show beside a chart instead</button></div>` for `day`, `momentum`, `swing`, `aots`, `macromomo`, `macropair`, shown on desktop page tabs only (`body:not(.homeon)`, ≥761 px).
- Test: `tests/t_desk.py` `part5`.

**Interfaces:**
- Consumes: Task 1; `mkDay()`, `momoRows(true)` (`{ momentum, awaiting, breakout }`), `mkSwing()`, `aotsList(true)`, `xMomoRows(xRows())`, `ppGroups(xRows())` (`.pick`), `rowOf(sym)`, `coinPlay(r)`, `r.day`, `MACRO.rows`, `tbOpenChart`, `tbActivate`, `tbClose`, `chSetSym`, `TWS()`/`twSave()`.
- Produces:
  - `DK_BOARDS = [["day", "Day trade"], ["momentum", "Momentum"], ["swing", "Swing"], ["aots", "Trend starting"], ["xmomo", "Forex · metals · indices momentum"], ["pair", "Pair Picker"]]` (the last two only when `MACRO.rows.length`).
  - `dkBoardRows(b) -> Array<{ sym, dir, play, day }>` — the same rows, in the same order, as the board on its page (`play` = `coinPlay(row).short || ""`, `day` = the row's day-range text or `""`).
  - `DK_RENDER.boards`: a `<select id="dkBoard">` of the boards (saved in `DK.board`) and the rows (`[data-dks]`), or a plain note: no scan yet → "Run a scan to fill the boards."; forex board before the forex scan → "Open Forex, metals & indices once to scan them."; empty → "Nothing on this board right now.".
  - `dkPick(sym, ev)`: Ctrl/⌘ → `tbActivate(tbOpenChart(sym).id)`; else `chSetSym(sym)` (this tab).
  - `dkHits() -> Array<{ sym, dir, board }>` — every board's rows, one per market (first board wins), `CH.sym`'s first; `dkHitsHTML()` renders them (click as `dkPick`) or the notes above.
  - `dkBeside(page)`: `DK.panel = "boards"`, `DK.board` = `{ day: "day", momentum: "momentum", swing: "swing", aots: "aots", macromomo: "xmomo", macropair: "pair" }[page]`, `dkSave()`, close that page's tab if it is one (`tbClose`), `goPage("charts")`.

- [ ] **Step 1: Write the failing test** — `part5(pg, q, wait)`:

```python
await q("() => { DK.panel = null; data = null; dkOpen('boards'); }"); await asyncio.sleep(0.3)
check("no scan yet: a plain note", "Run a scan" in await q("() => document.getElementById('chWL').innerText"))
await q("() => run()"); await wait("() => !document.getElementById('runBtn').disabled && data && data.all.length", 200)
await q("() => goPage('day')"); await asyncio.sleep(0.5); n = await q("() => document.querySelectorAll('#dayBoard .row').length")
check("Day trade rows match the board", await q("() => dkBoardRows('day').length") == n and n > 0, n)
await q("() => goPage('charts')"); await q("() => { DK.board = 'day'; dkOpen('boards'); }")
s = await q("() => { const r = document.querySelector('#chWL [data-dks]'); r.click(); return r.dataset.dks; }"); n0 = await q("() => TB.list.length")
check("a click changes this tab's market", await q(f"() => CH.sym === '{s}' && TB.list.length === {n0}"))
await pg.click("#chWL [data-dks] >> nth=1", modifiers=["Control"])
check("Ctrl-click opens a new chart tab", await q(f"() => TB.list.length === {n0} + 1"))
await q("() => { twSave({ tab: 'hits', open: true }); twRender(); }")
check("Scanner hits in the drawer", await q("() => !!document.querySelector('#trWatch [data-twt=\"hits\"]') && document.querySelectorAll('#twBody [data-dks]').length === dkHits().length && dkHits().length > 0"))
await q("() => { window.__mr = MACRO.rows; MACRO.rows = []; DK.board = 'xmomo'; dkPanelRender(); }")
check("forex board before the forex scan: a note", "Open Forex, metals" in await q("() => document.getElementById('chWL').innerText"))
await q("() => { MACRO.rows = window.__mr; MACRO.by = Object.fromEntries(MACRO.rows.map(r => [r.symbol, r])); }")
await q("() => goPage('day')"); await pg.click('[data-page="day"] [data-beside="day"]')
check("Show beside a chart instead", await q("() => page === 'charts' && !TB.list.some(t => t.page === 'day') && DK.panel === 'boards' && DK.board === 'day'"))
```

- [ ] **Step 2: Run it to verify it fails** — Expected: `FAIL no scan yet: a plain note`.
- [ ] **Step 3: Implement** the Interfaces.
- [ ] **Step 4: Run** `bash tests/runall.sh t_desk t_mkts t_momoui t_trade`. Expected: all pass (`t_trade` covers the Trade watch).
- [ ] **Step 5: Commit** — `"Desk: the Boards panel, Scanner hits in the drawer, and Show beside a chart instead"`.

### Task 6: The order ticket in the panel

**Files:**
- Modify: `<script id="desk">`; trade script: `const trLive = () => page === "trade" || (typeof DK !== "undefined" && DK.ticketIn)` and the `page === "trade"` checks in `trSetSym` (`11478`), the `TR.poll` interval (`12283`), the trading socket's spot handler and `onclose` (`11295`, `11305`) use it; the Long/Short order panel (`trFromPos`, `#trPosPanel`) sits in the panel column in desk mode (CSS: `body.desk .chbody.trdock #trPosPanel{grid-column:3}` with the panel open while it shows).
- Test: `tests/t_desk.py` `part6`.

**Interfaces:**
- Consumes: Task 1; `#tradePage .trticket`, `trStart()`, `trSetSym(sym)`, `TR.sym`, `#trSym`, `chSetSym`, `trFromPos(d)`, `trPosClose()`.
- Produces:
  - `DK.ticketIn: boolean` (runtime, not saved); `dkTicketHost()` — when `dkOn() && DK.panel === "ticket"`: moves `.trticket` into `#chWL` (remembering its place), `DK.ticketIn = true`, `trStart()`, `trSetSym(CH.sym)` if different; `dkTicketPark()` — puts it back exactly where it was, `DK.ticketIn = false`. `dkSync` hosts or parks (so the Trade page, the Overview, the coin window, phones and other panels all get it back).
  - While hosted: a change of the chart's market → `trSetSym(CH.sym)`; a market chosen in `#trSym` → `chSetSym(TR.sym)` (a `change` listener added after `trBind`'s `onchange` at `index.html:12291`, so `TR.sym` is already set).

- [ ] **Step 1: Write the failing test** — `part6(pg, q, wait)` (after part 3's cTrader set-up):

```python
sent = lambda: [p for t, p in CT_TRADE["log"] if t == 2106]; n = len(sent())
await q("() => { tbActivate(tbOpenChart('CT:XAUUSD', { reuse: true }).id); dkOpen('ticket'); }"); await asyncio.sleep(0.5)
check("the ticket sits in the panel on the chart's market", await q("() => !!document.querySelector('#chWL .trticket') && TR.sym === 'CT:XAUUSD' && DK.ticketIn"))
await q("() => chSetSym('CT:EURUSD')"); check("it follows the chart's market", await wait("() => TR.sym === 'CT:EURUSD'", 10))
await q("() => { document.getElementById('trPrice').value = '1.2345'; }")
await q("() => goPage('trade')"); await asyncio.sleep(0.3)
check("on the Trade page it's back there, half-typed order kept", await q("() => !!document.querySelector('#tradePage .trticket') && !DK.ticketIn && document.getElementById('trPrice').value === '1.2345'"))
await q("() => goPage('charts')"); await asyncio.sleep(0.3); check("back to the chart: back in the panel", await q("() => !!document.querySelector('#chWL .trticket')"))
await q("() => goPage('overview')"); await asyncio.sleep(0.5); check("the Overview borrowing the chart never keeps the ticket", await q("() => !!document.querySelector('#tradePage .trticket')"))
await q("() => goPage('charts')"); await asyncio.sleep(0.3)
await q("() => { const i = document.getElementById('trSym'); i.value = 'XAUUSD'; i.dispatchEvent(new Event('change', { bubbles: true })); }")
check("a market chosen in the ticket changes the chart", await wait("() => CH.sym === TR.sym && /XAU/.test(CH.sym)", 10))
await q("() => { const P = chVis()[0], p = P.c.at(-1); trFromPos({ id: 'lp1', type: 'long', pts: [{ t: P.t.at(-5), p }, { t: P.t.at(-1), p: p * 1.01 }, { t: P.t.at(-1), p: p * 0.99 }] }); }"); await asyncio.sleep(0.5)
# (the drawing's shape as the Long position tool stores it: read `trFromPos` first and match it)
check("the Long/Short order panel opens in the panel's place", await q("() => { const a = document.getElementById('trPosPanel').getBoundingClientRect(), s = document.getElementById('dkStrip').getBoundingClientRect(); return a.right <= s.left + 1 && a.left >= document.getElementById('chGrid').getBoundingClientRect().right - 1; }"))
await q("() => trPosClose()"); check("no order was sent", len(sent()) == n)
```

- [ ] **Step 2: Run it to verify it fails** — Expected: `FAIL the ticket sits in the panel…`.
- [ ] **Step 3: Implement** the Interfaces.
- [ ] **Step 4: Run** `bash tests/runall.sh t_desk t_trade t_qt t_trlines t_tabs`. Expected: all pass.
- [ ] **Step 5: Commit** — `"Desk: the order ticket beside the chart"`.

### Task 7: The rest of the suite, notes and version

**Files:**
- Modify: tests that assumed today's chart screen (find failures with the full suite; typical causes: `.chbody` grid columns, `#chWL` content when another panel is open, `qtBox` already present).
- Modify: `CLAUDE.md` "Key code areas": a Desk line (`<script id="desk">`, `DK`/`finder-desk`, `dkOn`/`dkSync`, `DK_PANELS`/`DK_RENDER`, `dkOpen`, `#dkStrip`/`#dkGrip`, `#dkTf`/`dkSetTf`, `#dkBar`/`dkRange`/`dkRangeStart`/`dkSessText`/`chScaleSet`, `dkQtWant`/`CH.qtHide`/`finder-qt-cfdemo-v1`, `dkReadHTML`, `dkCalItems`, `dkBoardRows`/`dkHits`/`dkPick`/`dkBeside`, `dkTicketHost`/`dkTicketPark`/`trLive`; test `t_desk`), and the script list in "Files".
- Modify: `version.json`, `index.html`, `sw.js` via `TZ=Asia/Manila bash bump-version.sh`.

- [ ] **Step 1: Run the full suite** — `bash tests/runall.sh` (split across parallel runs). Expected: a list of failures to fix.
- [ ] **Step 2: Fix each failure** at its cause (a changed selector in the test, or a real regression in the app); re-run only the failing tests.
- [ ] **Step 3: Update `CLAUDE.md`, bump the version, run** `bash tests/runall.sh t_desk t_tabs t_smoke`. Expected: `errors: none`.
- [ ] **Step 4: Commit** — `"Desk: suite, notes, version"`.
