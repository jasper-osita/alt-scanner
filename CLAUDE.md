# The Finder — notes for Claude

Read this first. Keep answers and diffs tight; Jas architects, Claude executes.

## What it is
Single-page screener PWA for Jas (Philippines, PHT = UTC+8). Crypto boards (Binance/Bybit/MEXC: crypto only), forex/metals/indices/VIX/bonds only from his
Pepperstone cTrader account (no exchange copies; without cTrader those boards say "Connect cTrader…"), a TradingView-style Charts engine, economic calendar, alerts.
Trading scope: NBB setup, executed on 15m: entries in Asia and London, held for the day (no longer tied to one session); AOTS = price beyond 20/50/100 with them stacked.
Sessions (PHT): Asia 8–12, London 12–18, London lunch 18–19:30, Pre-NY 19:30–21:30, NY AM 21:30–24, NY PM 0–4.
These are New York based and written as in US summer time: from November to March (New York winter time) they all land 1 hour later in PHT.
Never compare session times with plain PHT: use the session clock in core (`sessD`/`sessH`, New York + 12h; `sessLbl` shows today's PHT; `nyDst`/`ukDst`, `CLK_SHIFT`). Test: `t_dst`.

## Files
- `index.html` (~850 KB, everything). Scripts in order: `<script id="core">` (DOM-free, also run by cloud/watch.mjs in Node),
  UI script, `<script id="charts">`, `<script id="extras">` (calendar, Telegram, Fundamentals, overview charts), `<script id="trade">`, `<script id="tabs">` (tabs, router, first page), `<script id="desk">` (a chart tab as a workstation), `<script id="focus">`, `<script id="journal">` (journal state, trade watcher, journal pages, reminders), SW registration.
  Grep for the function you need and read only that range; never read the whole file.
- `server.py` local app on http://localhost:8787 (LaunchAgent, auto-pulls from GitHub). Relays: /proxy/ff, /proxy/earnings.
- `vercel.json` (CSP + rewrites), `sw.js` (skips /proxy, /api, version.json), `cloud/` (GitHub Actions watcher), `tests/`.

## Key code areas (grep these names)
- Scan: `structure`, `aots`, `preAots`, `preBest`, `coinPlay`, `renderBoards`, `TABS`, `testFilter`.
  Cache (IndexedDB `finder-cache`, `SC`): `scShow` draws the last scan for these settings on open (`data.cached`: alerts skip it),
  `scSave` stores each fresh one; during a scan `klines` keeps closed candles and fetches only new ones (`klinesNet` is the real fetch, `klFlush` saves).
- cTrader markets: `FX_PAIRS` (28, group "Forex": the strength meter), `FX_MORE` (USD/CNH, SEK, NOK, MXN, ZAR, SGD: group "Other Forex", counted in the dollar's
  lean and movers, not the meter), `CT_CFD` (metals, energy, indices, dollar index, VIX, grains and softs in group "Commodities", US T-Notes/T-Bond, Bund and Gilt in group "Bonds"; aliases are full names only).
  Bonds: `BOND_TENOR` (US tenors → `FUND.ust` keys), `bondEst(name, price)` (Treasury's latest yield moved by the price change since that day, duration fitted by `bondDur`/`bondPairs`; daily closes cached 6 h in `BEST`), `bondEstHTML` ("≈ 4.13% est." on rows, chart legend, Fundamentals strip). VIX row "Volatility (VIX)" feeds `riskRead` (+8% / +15%).
  Symbol check in the cTrader settings: `ctHasHTML` ("What your broker has"). Old exchange symbols (`XAUUSDT`, `MX:XAU_USDT`…): `ctOnlyName`/`ctOnlyMap`, `ctOnlyGate` ("Connect cTrader to see this market"),
  `ctOnlyMigrate` (on cTrader ready and on sync receive: watchlist, drawings, chart alerts, tabs, compare → `CT:` symbols; bell "Moved to your broker"; `finder-ct-only`). Test `t_ctonly` (part1 sources, part2 bonds and the check, part3 migration).
- cTrader: `ctKlines(sym, tf, limit, keepForming, toMs)`, `ctAccountInfo`, `ctSpec`, `ctLots`, `CT_PERIOD/CT_MS/CT_SPAN`, `ctPrefer`, `ctEquiv`.
  Staying connected: `ctSignIn`/`ctOAuthReturn` (OAuth; token swap direct, or via `/api/ct-token`: server.py on the Mac, `api/ct-token.js` on Vercel), `ctRenew` (2173), `ctScheduleReconnect`, `ctResubscribe`.
  Shared login: `api/ct-keeper.js` (private Vercel Blob store `the-finder-keeper`, or Upstash Redis if connected; env `FINDER_PASS`; `GET /api/ct-keeper?check=1` = set-up check) holds and renews the one login (Redis connected after Blob: what Redis lacks is copied from Blob on first read, `store.js` `old` and the keeper's `getLogin`; forget clears both); devices borrow it (`ctCfg().keeper`, no local refresh token): `ctKeeperSeed`/`ctKeeperJoin`/`ctKeeperPull(bad)`, dialog `ctShareHTML`; passphrase in `finder-keeper`. Tests `t_keeper`, `t_keeper_ui`.
- Charts: `CHP` panes, `chLoad`, `chSetData`, `chLoadOlder` (history on scroll, max 5000), `chPaint`, `chIndPaint`, `IND` registry,
  `chIndBuild/Layout/Sync`, dialog mode `CHDLG`/`chDlgStart`, settings `CS_DEF`/`chCS()`.
  Comparison indicators `cmp` (another market over the chart on its own scale, `ownScale`) and `ratio` (pane): `chCmpSym` (typed name → symbol), `chCmpData` (cache `CHCMP`), `chCmpLine`.
  Overview main charts borrow the same engine: `OVC`, `ovcHost`/`ovcPark` (Bitcoin on Overview; dollar + Nasdaq 100 side by side on the
  forex overview, each pane its own symbol via `P.psym`/`chPS(P)`; the Charts page's own state is restored on park).
  Forex overview charts start on 15m and keep your own pick (`ovcSessApply`; `ovcMigrate` moved the old 1m/5m session picks to 15m once); same timeframe `ovcTfPicked`.
- Day range used (core, also in Node): `adrOf` (14-day average high−low), `dayRange` (closed candles since the current daily candle opened) and `dayUsed` (+ live price);
  `r.day` on every scanned row, `dayTag` on forex/momentum rows, `nwDay` on NBB Watch cards, checklist and alerts. Currency strength window
  `XCS` (Session/24h/7d) in Money Flow: `xSessStart` (latest of Asia 8 AM, London 12 PM, New York 9:30 PM PHT), `xSessRet` from `r.opens` (15m opens, forex/metals/indices rows only).
- Pair Picker page (`macropair`): `PP_GROUPS` (legs in cross order, ±1 = how each prices the other side in the shared one), `ppGroups` → per group the shared side's lean
  `ppLean` (dollar index + every pair with that currency, or the legs' own trend), which leg is stronger (cross/ratio from `r.c1`/`r.c4` closes via `ppAlign`:
  session + 24h change, 20/50/100 stack `ppStack`), `ppCorr` (hourly, ~5 days) and the pick; `ppCardHTML`, `renderPP`. Test: `t_pair` (synthetic rows with known answers).
- Trade page (`<script id="trade">`): cTrader trading on its own socket `CTT` (`cttConnect`, `cttPlace` 2106, reconcile 2124, close 2111,
  amend 2110, cancel 2108, P&L 2187; demo by default, live needs "Allow live" + typing LIVE); chart account picker `trAcctPop`/`trAcctChip`, position sizing `trSizeCalc`/`trPosSize` (Sync or Manual account size); MEXC futures `mxtReq` (HMAC signed in the
  browser, forwarded by `/proxy/mexc-priv`: server.py or a Vercel rewrite), `mxtPlace`.
  Quick trade on the chart (`QT`, toolbar "Quick trade"): `qtLevels` (entry/SL/TP per side), `qtLines` (dashed preview lines, drawn by
  `trChartLines`), `qtDrop` (dragged entry → limit/stop, 2-tick snap to market), `qtPlace` (→ `cttPlace`/`mxtPlace`).
  MEXC auto leverage `mxtLev` (lowest under the margin cap `levCap`%, liquidation ≥ `levBuf`× the stop, isolated; UI `mxtLevUi`). The chart order panel docks right of the charts (`.chbody.trdock`).
- Trade watch: a row → `twShow` marks the trade cTrader style on the chart (`chTradeMarks`, state `CHM`, `chStudyGo`). Never place real orders in tests; mocks only.
- Model Guide (`renderGuide`, scanned `MODELS`): your own models `MYM` (localStorage `finder-my-models`; `renderMyGuide`, form `guideEdit`, `mymText` = Copy for Claude); the scanner doesn't look for them. Test: `t_guide`.
- Models: only NBB and V-Trade (`MODELS`, `detectModels`, A-grade `gradeModels`; Playbook switch "A-grade only" = `EDGE.aOnly`, `liveModels`).
- Removed on purpose (Dec 2026): Binance TradFi and MEXC TradFi/stock sources (forex, metals, indices, stocks from the exchanges). Markets now come only from cTrader.
- Removed on purpose (Nov 2026): Bot Simulator, NBB Watch (and its keep-awake and cloud NBB alerts), Session Picks, Scorecard,
  Backtest + Edge Finder, and every model except NBB and V-Trade (OB, Bounce, Fade, Breaker, Pullback, ORB, AMD, Leader, Daily 20 Reset, Ignition). Don't bring them back unasked.
- Fundamentals page (`fund`, terminal style): "Today's read" on top (`fundSignals` → `fundCardsData`: Gold, Silver, Nasdaq, dollar, EUR/USD, USD/JPY, Oil, Bitcoin tailwind/headwind with reasons; a card shows its top 3 reasons and 2 warnings), live ticks `fundLive`; `fundLoad` → `fundUST` (Treasury curves via /proxy/ust), `fundCOT` (CFTC via /proxy/cot), `fundFRED` (via /proxy/fred; the relay adds its own key: Vercel env FRED_API_KEY in `api/fred.js`, Mac `~/.finder-fred-key`; a key pasted in the panel, `finder-fred`, wins), `fundBIS` (policy rates for BoE/BoJ/RBA/BoC/SNB/RBNZ, daily; OECD monthly via FRED only as fallback) and `fundYields` (euro-area and Japan 2Y/10Y → `fundGaps`: US minus them), both via /proxy/rates/<bis|ecb|jgb|jgb-all> (server.py `RATE_SRC`, Vercel `api/rates.js`), `fundNews` (RSS via /proxy/rss/<name>); relays in server.py `relay_fund` and vercel.json rewrites.
  Extra FRED series `FUND_MORE` (add new ones to the allow-lists in server.py `FRED_SERIES` and `api/fred.js` too): `fundRank` (gold/oil volatility vs its own year),
  `fundBroad` (Fed broad dollar), `fundLiq` (balance sheet − Treasury cash − reverse repo, $bn), `fundCuts` (rough Fed cuts priced: 2×1Y − 6M yield vs the effective rate).
  EIA weekly stocks `fundEIA` (/proxy/eia?series=…: server.py `EIA_SERIES` + key from env EIA_API_KEY or `~/.finder-eia-key`, Vercel `api/eia.js` with env EIA_API_KEY;
  a key pasted in the panel, `finder-eia`, wins; failures retry after 10 min), `eiaRead` (level, week change, vs 5-year same week), Oil card line, calendar actuals via `CAL_ACT` "EIA:" ids.
  Seasonality `fundSeas` (cTrader monthly candles `ctKlines(sym, "1M", …)`, MN1 = period 14, 5 years a request, up to 20 years; `seasStats`, panel `fundSeasHTML`, card line `seasLine`).
  `COT_MK` [name, CFTC code, group] (a new code refetches the cache); hedge-fund column `fundCOTFunds` (leveraged funds from /proxy/cot-tff for currencies, indices,
  Bitcoin; managed money from /proxy/cot-dis for commodities; fields found by name, falls back to all columns for recent weeks if a $select column is refused); World markets ratios `fRatio` (Gold ÷ Silver, Copper ÷ Gold) and `fGoldIn` (gold in euros and yen;
  the Gold card warns "mostly the dollar" when gold moves in dollars but not in euros).
  Clicking a market opens the market brief (`<dialog id="fbDlg">`, `fbOpen(k, src, dir)`/`fbRender`/`fbClose`; grows out of the clicked row, sections fade up, `FB.hold` defers redraws during it; reduced motion = a fade), not the chart: registry `FB_MK`, lean rules `fbDrivers` (score ±2 = tailwind/headwind, `fbSay`/`fbTip`),
  levels from 1H candles `fbLevels`/`fbLvCalc` (US indices: 15m `fbUsLv`, overnight range, 4 PM close, open gap, first 15 min), `fbFedExp`, `fbStrength`, `fbEvents` (+ `fbEarn`), `fbNews`;
  sudden moves `fbSample` (every 2 s, live prices, alert via `ncAdd` for Gold and the Nasdaq 100); release read `rxTick` (market reaction 2 and 10 min after a high-impact release, history `finder-react`);
  headline alerts on any page `naCheck` (core `NEWS_TAGS`/`newsBig`, MACRO tag; alerts carry `action: "brief"`). Cloud watcher sends headlines too (`.github/workflows/cloud-watch.yml`). Test: `t_brief`.
  Central bank reads (no AI, free): core `CB_BANKS` (Fed/ECB/BoE/BoJ/RBA/BoC: decision list + statement markers), `cbItems`, `cbParse` (decision, rate, dissents), `cbDiff`, `cbVerdict`
  (surprise vs forecast ±3, dissents ±2, wording ±2 → Hawkish/Dovish; As expected, or No clear lean when the calendar has no forecast); UI `cbTick` (polls a bank 2 min before to 90 min after its high-impact decision, catch-up every 6 h), `cbRead`, `CBR`
  (`finder-cbreads`), `cbLean`, panel `fundCBReads`, brief `cbBriefHTML`, today's read `cbL`; alerts are `noTg` (in-app only). Relay `/proxy/cbpage?bank=&p=` (server.py; Vercel `api/cb.js`: bank sites only, plain text, sandboxed). BoJ is PDF-only (not read). Test: `t_cbread` (samples in tests/cb).
- TradingView extras on Charts (end of `<script id="charts">`; test `t_tvx`, `t_sync`): chart types `CH_TYPES`/`chMainSeries`/`chSerPt` (Heikin Ashi `chHA`);
  chart alerts `CHA` (`chaDialog`, `chaQuick`, `chaEval` every 3 s, `chaCandles`, list `chaList`); bar replay `RP` (`rpEnter`, `rpCut`, `rpForward`; blocks `cttPlace`/`mxtPlace`/`qtPlace`);
  compare `CH.cmp` (`chCmpSync`, percent scale); right panel tabs `CH.side` (object tree `chSideRender`, data window `chDataWin`); snapshot `chSnap`;
  sync via private GitHub gist `SYNC_PARTS`/`syNow` (token in `finder-sync`, Settings → Sync); scripts `PS` (Pine-like, no eval: `psLex`/`psParse`/`psCompile`/`psRun`, editor `psEditor`, registered as `IND["ps_<id>"]`).
- Market picker (TradingView style, `#chPick` as a centred dialog): `pkMarkets(cat, src)` groups each market's sources (key = `chName`), preferred first;
  `pkSrcOf`/`pkSrcName`/`pkType`/`pkIcon`; sources page `chPickView = "src"`; a source picked by hand sticks (`chSetSym(sym, true)` → `CH.symExact`). Test `t_picker`.
  Tests start on Overview unless `setup(ctx, start=None)` (the app opens on the last tab; Charts the first time).
- Markets switch on the boards (`MK`, `boardRows`, `mkDay`/`mkSwing`, `mkMix`, `rowOf`; test `t_mkts`): crypto plus `MACRO.rows` (forex, indices, metals & energy) through the same detectors.
  `data.day`/`data.swing`/`aotsList()` stay coin-only for history, streams and exports; the boards call the mixed versions.
- Tabs (desktop; `<script id="tabs">`, spec `docs/superpowers/specs/2026-11-27-tabs-and-home-design.md`, piece 1 of the redesign): model `TB` (`list`, `active`, `home`, `last`, `mem`),
  `tbRead`/`tbSave` (`finder-tabs`), `tbFirst`, `tbOpenPage`/`tbOpenChart(sym, {reuse, exact})` (12 chart tabs max), `tbClose`/`tbMove`; `goPage` is the router (old body = `pgShow`),
  `tbActivate`, tab row `tbRender` (`#tabRow`), + menu `tbPlusMenu` (`#tbMenu`, "New chart" → `tbNewChart`), Alt+1…9; Home (`body.homeon`, rail `#homeNav`/`tbHomeRender`, `data-owntab`).
  Chart tabs share the one chart: `tbShowChart`/`tbSnapChart`/`tbLeaveChart`, `chSave` → `tbSyncActiveChart`, views back via `tbViewHook`; hidden tabs live in `TB.mem` (`tbBgTick` every 15 s,
  one fetch per market and timeframe, `tbMerge`, `tbMemFor`), labels `tbLabel`, 🔔 `tbBell`. Board Chart buttons `openChart` ("Open charts in", `#chartMode`); sync `SYNC_PARTS.tabs`
  (`tbSyncGet`/`tbSyncSet`, `finder-tabs-in`, quiet on phones). Phones use the phone shell (`<script id="phone">`). Test `t_tabs`.
- Desk (a chart tab as a workstation; `<script id="desk">`, spec `docs/superpowers/specs/2026-11-28-chart-tab-layout-a-design.md`): state `DK` (`panel`, `w` 240–600 `dkW`, `board`; `finder-desk`, per device, not synced),
  `body.desk` only while `dkOn()` (desktop, Charts, not `OVC.on`/`CHDLG.on`), `dkSync`; icon strip `#dkStrip`, grip `#dkGrip`; panels `DK_PANELS` in the old watchlist column `#chWL`: `dkOpen(k|null)`,
  `dkPanelRender` (keeps scroll and focus), `dkOwnsPanel`, a panel = `DK_RENDER[k]` + `DK_BIND[k]` (its clicks), `DK_TICK` redrawn every 15 s by `dkPanelTick`, `dkFollow` (the chart's market), `dkRefresh`.
  Watchlist (its › closes the panel, `CH.wl` untouched) + Today's read `dkReadHTML`; Calendar `dkCalItems`; News `DK_NEWS_MK`/`dkNewsMk` (a headline → its market's brief); Boards `DK_BOARDS`/`dkBoardList`/`dkBoardRows`,
  `dkPick` (Ctrl: new tab); Scanner hits in the Trade watch `dkHits`; "Show beside a chart instead" `dkBeside`. Order ticket = the Trade page's own, moved: `dkTicketHost`/`dkTicketPark` (a new market → `trSetSym`), `trLive()`.
  Header timeframes `#dkTf`/`dkSetTf`; bar under the chart `#dkBar`: `dkRange`/`dkRangeStart` (`P.rangeHold`/`dkHeld`: no scroll-back loading while the view is the range's; `P.rbSet`), `dkSessText`, % / log / auto `chScaleSet`.
  Sell/Buy always on: `dkQtWant`/`dkQtSync` (`CH.qtHide`, `finder-qt-cfdemo-v1`). Test `t_desk`.
- Phone layout (≤ 760 px, `body.phone`; `<script id="phone">` after journal + CSS in the 760 px media query; spec `docs/superpowers/specs/2026-12-17-phone-layout-design.md`): layout and navigation only, every page, chart, ticket and trading call is the existing one.
  State `PH` (`finder-ph`: tab, `sbOn`, strip), `phOn`/`phSync` (leaving phone mode puts the desktop chrome back); bar Watchlist · Explore · Trade · Journal · Menu: `phTab`/`phOpen`/`phBack`, `phHash`/`phHashGo` (back stack per tab), overlays `phLayer`/`phLayerOff` (Back or a tab closes them), screens `PH_SCREENS`/`PH_BIND`, `phTick`/`PH_TICK`.
  Watchlist `phWlRows` (price boxes, core `pxSplit`), Explore boards `phBoards`; full-screen chart `phChartOpen`/`phChartClose` with bottom sheets `phSheet`; Trade tab `phTrRun`, details `phDetail`, `phConfirm` (Close and Close half ask once: `phCloseHalf`; `phStopToEntry`).
  Order page `phOrder` (the Trade page's ticket hosted, parked on close; sends only via `trSubmit()`; stop/target from core `phOrderLevels`; a 500 ms double-tap gap `PH.ord.armAt`); chart Sell/Buy bar `#phSB` only opens it.
  A dragged line asks first: `phDragCheck` in `trLineUp` (< 8 px = a click; "Not changed: …" toasts). Journal: core `jnPlanDays`, hub "Journal this trade" `phJnTradeOf` (hidden when logged out).
  A closed chart sleeps: `chOnScreen` (trade watch and 5 s refresh only while it shows), `phChWake` on reopen (catches up candles like `tbShowChart`). Test `t_phone` (part1–part10).
- Trading day page (`tday`, Home › Trading day; spec `docs/superpowers/specs/2026-11-27-trading-day-design.md`, piece 1 built): core `tdKey`/`tdBin`/`tdStart`
  (session-clock day from 8:00, so 3 AM PHT is still yesterday), holiday rules `holRules`/`HOL_TABLE` (HK, KR 2026–2027 only), `holEntries`, broker list
  `ctHolidays`/`brokerHolidays` (`finder-hol`); profiles `tdDays`/`tdProfile`/`tdFx`/`tdDow`/`tdSeries`; forecast and calls `TD_CENTRES`/`tdMk`/`tdForecast`/`tdCall`
  /`tdLive`/`tdRoom`/`tdCalcMarket`; words `tdSay`/`tdSayWeek`. Extras: `tdLoad(force, now)` (1H history ~2 years cached as `td|sym` in `finder-cache` → `kl`,
  15m today, calls kept in `finder-td-calls`), `tdRender` (Today / This week), `tdNote` (Overview session note) and `tdChip` (`#chDay` on Charts). Test `t_td`
  (pass the day to `tdLoad`: a frozen test clock stalls the rate limiter `spend`).
- Focus this week (`<script id="focus">`; card `#xFocus` on `macroov`, above Money Flow; spec `docs/superpowers/specs/2026-12-04-weekly-focus-design.md`): which group to focus on (metals, forex by currency, US indices) and the 3 markets running today. State `FC` (`call`, `live`, `day`, `shift`, `err`, `loading`, `retryAt`); `FC_GROUPS`, `fcWeek` (week opens session Monday 8:00, i.e. 8 AM PHT in New York summer time, 9 AM in winter; `next` = weekend window, next week's call),
  `fcRangeRatio` (day range vs the 4 weeks before), `fcRank` (groups + `top3`), `fcFxScore` (forex by the currency in play), `fcDayScore`/`fcDayTop` (today's pace vs usual, from `paceProfile`: rows `d1`/`pace24`). `fcLoadCall` makes and stores the week's call (once a week, retry after 10 min), `fcLiveRead` the live ranking,
  `fcShiftCheck` (15+ points held 60 min, a 30-min gap in checks restarts it (`st.seen`) = `FC.shift`, only on rows under 30 min old, never in the weekend window), `fcDayCheck` (new top-3 runners, in Asia/London only). `renderFocus` only draws; `fcTick` (every minute, and after each forex scan) reads, checks, alerts (kind "Money flow", `ncAdd`) and saves `finder-focus`.
  Bell action "focus" and the Trading day week line both go through `fcOpenCard`. Trading day lines `fcTodayLine`/`fcWeekLine` (top of Today and This week; bound by `fcLineBind` in `tdRender`; "" with no data). Test `t_focus`.
- News sit-out (spec `docs/superpowers/specs/2026-12-10-news-sitout-design.md`): when to stay out around Fed/ECB/BoE decision weeks, CPI and NFP days, and careful windows around other high-impact releases. Core: `sitWindows` (sit / careful / opp windows from `SIT_BANKS`, `ECB_DATES`, `BOE_DATES`; the calendar beats the tables), `sitCcys` (which currencies a market answers to), `sitFor` (the one answer per market: sit, careful, opportunity day or nothing), `sitNow`, `sitSoon`, `sitRead` (the box and chop in words, or the opportunity day's break, from hourly candles; scanned rows carry `k1`). Extras: `SIT`, `sitWins` (cached windows), `sitRows`, `sitKOf`, `sitBoxLines`, `sitTick` (once a minute: a window starting, open trades going into one), `sitQuiet`/`SIT_QUIET` (Setups, Breakouts, Money flow stay in the bell, off the phone, during a sit-out). UI: `sitTagHTML` (tags on boards, Focus, Trading day), `#sitStrip`, chart chip `#chSit`. Orders: `sitGate(sym)` (trade script; never throws) makes the ticket, Quick trade and position tool ask once more ("Sit out: place anyway?" / "Careful: ..."), even with confirm off; close, amend and cancel are untouched. Test: `t_sitout` (`tests/mock.py` `ready` turns `sitWins` off for every other suite; `window.__sitReal` is the real one).
- Trading journal and login (spec `docs/superpowers/specs/2026-12-11-trading-journal-design.md`; tests `t_journal`, `tests/journal_test.mjs`): a passphrase login keeps trading on Jas's own devices.
  Server `api/journal.js` (login → signed 30-day token, journal data) with `api/_lib/auth.js`/`store.js` (same private store as the keeper; the keeper takes the token in place of the passphrase).
  App: `finder-auth`, `authOn`/`authApi`/`authLogin`/`authCheck` (hourly; under 7 days left the server hands back a fresh token, `authKeep`; `authTimers`: bell warning 3 days before, trading hides at the end)/`authLogout`/`authGate`/`authCardHTML` (logged out: trading hidden, cTrader/MEXC not connected; credentials wiped only by Log out or a 401).
  Core (pure): `SESS_NAMES`/`sessNameAt`, `jnExcursion`, `jnChecks`/`jnPlanScore`, `jnDayKey`/`jnStreak`, `jnStats`/`jnHabits`/`jnWorking`/`jnSplits`/`jnNoteReads`.
  `<script id="journal">`: `JN`/`jnLoad`/`jnPut` (debounced 5 s; a caller may pass `_t` stamps)/`jnFlush`, re-read on return (`jnReread`), trade watcher `jnSeeOpen`/`jnSyncClosed`/`jnCalcRan` (fields stamped with when they were true, so a device that knows less never overwrites; nothing unknown is sent; one sync mark per source `settings["synced:<ct:live|demo:acct | mx>"]`; `jnReadable` = trades this device can check); your rules ask once more at the order: `ruleGate` (trade script, beside `sitGate`; never blocks close/amend/cancel).
  Pages: `journal` (`renderJournal`, `JNV`), one trade `#journal/<id>` (`renderJnTrade`, drawer `jnChart`, `jnCandles`, `jnTfRead`, `JNT`), daily journal `#journal/day` (`renderJnDay`); reminders `jnRemTick` (bell kind "Journal", `finder-jn-rem`).
- Challenge guard (spec `docs/superpowers/specs/2026-12-11-challenge-guard-design.md`; tests `t_guard`, `tests/guard_test.mjs`, `tests/guard_py_test.py`): closes every trade on a prop firm challenge account at the profit target or near a loss limit, then blocks new orders.
  Core (pure, shared cases `tests/guard_cases.json`): firm presets `GUARD_PRESETS`/`guardFromPreset` (Alpha Capital first), `guardRead`, `guardJudge` (target on the first fresh read, a loss on two reads ≤ 1 s apart), `guardLivePnl` (the broker's figure moved by k × the move since it was read; k learnt only far from the entry, `gdSnapPx`), `guardDayKey` (the firm's own zone), `guardEarly`, `guardRiskChain`, `guardNewsHold`,
  `guardKeepState` (day start and peak tagged `of` = account:start; peaks only rise, an exact day start beats an estimate; the server's `keepState` in api/journal.js and both guards' `gdBestOf`/`best_of` use it).
  `<script id="guard">` (after trade): `GD` (rules/state from journal actions guardGet/guardPut/guardState/guardBeat/guardLog; `_all` = master switch, `gdMasterOn`), own cTrader sockets `gdSock`/`gdWatch`, `gdCloseAll` (one burst of 2111/2108 only, "not found" = closed), `gdHit`, `gdBlocked`, `guardGate` (in `cttPlace`/`mxtPlace`, no "place anyway"); panel on the Trade page `gdRender`/`gdPaint` (switch per challenge, `gdSaveRules`), Mac card `gdMacCard`/`gdMacSetup`/`gdMacWatch` (`finder-guard-seen`). Bell kind "Challenge" (in-app only).
  Mac: `guard.py` (started by server.py; `/guard/setup|poke|off|status`, localhost origins only) runs `guard_rules.py` (Python port of core). `~/.finder-guard.json` (600) holds only the site and the session token; the cTrader login is borrowed from the keeper and never written to disk. Beats and the log need Upstash Redis (Blob answers 503).
  Lifting a block: Unblock and next phase write `lift` (ms) into the state; hit ids carry it (a second hit the same day rings again), and a device holding a block older than a newer trade asks the store once (`gdRecheck`/`recheck`: a newer block is adopted, `lift` newer than the block = lifted, otherwise it stands).
  Next phase turns the guard off until its numbers are confirmed; the firm's other rules have their own confirm (`GD_CONF` "extras"). The 80% heads-ups given are kept in `warned` (server keeps the union, latest 6). Early-target mode ends by itself when the minimum days are done.
  A device that can't run the guard (`gdIdle`) says so once a day in the bell unless the Mac guard is beating; the Mac card says "needs Upstash Redis" on a Blob store (`GD.beatErr`). A close cTrader rejects (`gdRejected`) is "couldn't close"; "not found" counts as closed only for a position or order (`gdGone`).
- Day forecast (spec `docs/superpowers/specs/2026-12-16-day-forecast-design.md`; test `t_dayfc`): how far each market should move today, as levels from the day open (halfway ±½, edge ±1, stretch ±1½ of the move).
  Core: `dfMk` (aliases first: Brent and WTI ("Oil") apart, Bitcoin but not BTC-named others; then `tdMk`), `DF_GAUGE` (Nasdaq VXNCLS, S&P and Dow VIXCLS, Gold GVZCLS, Oil and Brent OVXCLS; ÷16 from before today's open, ≤ 7 days old, else own 20-day σ `dfMoveFor`), `dfLevels`, `DF_ALLWEEK` (Bitcoin keeps weekend days), `dfTest`/`dfTrust` (last ~500 days of 1H candles: inside, touched and back, closed beyond; cut-offs in the spec), `dfTill` (session clock, 80% of the usual day), `dfPlan` (halfway → edge → runner, R from your stop), `dfExitWhere`, `dfCalc`.
  Extras: `DF`, `dfGauge` (FRED, 6 h; IDB `df|<id>`), `dfLoad`/`dfStore`/`dfWant` (`dfFresh`: a view uses only a forecast made for its own symbol and reloads it after 15 min; alerts keep the symbol they were set on), the day's gauge reading is picked once (`dfCfg().pick`), chart band `dfChartPaint` (intraday ≤ 1h, hidden when "Not reliable here" and in bar replay), switch `#chFc` (`finder-df`), card `dfCardHTML`/`dfCardBind`, take-profit `dfSetTp` (one 2110 after a yes), alerts `dfAlertSet`/`dfTick` (bell kind "Forecast", in-app only), Trading day `dfTdMarkets` (+ Bitcoin when on the watchlist)/`dfMarketsHTML`/`dfTdBind`, ticket buttons `dfTicket` (`#trDf`), journal `dfBandFor` (`#jnBand`). Desk panel "fc" (Day forecast). New FRED series go in both relays' allow-lists.
- Event risk (extras): `riskRead` (level 0–2 + reasons: US election nights by rule `usElectionDay`, your own events `riskOwn`/`EVR_KEY`, shock headlines
  `RISK_WORDS`/`RISK_SEVERE` from `FUND.news`, VIX jump via UVXY, Friday weekend gap), `riskCalItems` (into `calAll`),
  `riskTick` every minute (alerts kind "Event risk" once per reason; "protect your trade" for real positions `riskPositions` at ≥1.5R whose stop is still on the losing side),
  banner `riskRender` on Trading day (add/remove your own events), "Today's read" header + card warning. Test: `t_risk`.
- Calendar: List / Week / Month views (`CALV`, `calGrid`, `calGridRange`), `ffNorm`, `usMarketEvents`, `FOMC_DATES`, `earnImpact`.
  Actuals for main US releases from FRED: `CAL_ACT` (title → series, how, months back, dollar sign, kind), `calActual`, `calActFetch` (each series at most every 10 min;
  new series go in the FRED allow-lists too), `calLastSurprise` → "Today's read" header and card line `surLine`. Alerts: `ncAdd` (wrapped to forward to Telegram), `NC_KINDS`; Notification settings in the bell drawer (`ncSetView`/`ncRenderSet`, per kind on/banner/sound/pop-up via `ncPref`, `finder-nc-prefs`; Phone column = Telegram kinds through `ncPhoneHook`).

## Workflow
- After changes: `TZ=Asia/Manila bash bump-version.sh` (updates version.json, index.html, sw.js).
- Tests: `bash tests/runall.sh t_smoke t_charts …` (Playwright + mocks in tests/mock.py, no network). Run only the ones
  that touch the change; the full suite takes about an hour. A test fails on a Traceback or `errors: [...]`.
  Prefer printed checks over screenshots; look at a screenshot only when layout is the question.
- Commit as Jas: `git -c user.email=jasperosita18@gmail.com -c user.name="Jasper Osita" commit`, message ends with the
  Co-Authored-By line. Claude pushes from the cloud clone (Claude GitHub App is installed on the repo).

## Rules
- Never put the cTrader Client ID/Secret/token or the Telegram bot token in code, commits or chat. They live only in the
  browser's localStorage (Connect cTrader dialog, `finder-telegram`). Cloud secrets are GitHub Actions secrets Jas adds himself.
- Plain-language UI copy, sentence case, no jargon without a hint.
