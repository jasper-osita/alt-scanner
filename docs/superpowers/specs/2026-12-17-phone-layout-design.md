# Phone layout (redesign piece 3)

Status: design, for Jas to approve. Mockups: the design canvas "The Finder chart-first layouts", rows "Phone layout" and "Trading, cTrader style"
(https://claude.ai/code/artifact/61163c15-14e1-448a-aea6-002c241c4de5). Sample numbers only.

## Why

The desktop is now a workstation (tabs, Desk, Trading day, Journal, Trade page with the challenge guard, Day forecast). The phone still has the old bottom bar
(Overview, Playbook, Charts, Watchlist, More). It has no tabs, no Desk and the old Quick trade, and everything new is buried behind More.
Jas trades NBB on 15m with entries in Asia and London. Away from the Mac he needs to see positions and the guard, take or manage a trade from the chart,
and journal it, without hunting through menus.

Jas asked for the phone to work like the TradingView app for reading charts and markets, and like the cTrader app for trading. That means the way those
apps work, not a copy of their look: The Finder keeps its own colours, icons and words.

## Goals

- Phones (`isPhone()`, ≤ 760 px wide) get a new shell: a floating bottom bar with **Watchlist, Explore, Trade, Journal, Menu**.
  A mini chart sits above the bar, and opening it gives the chart full screen.
- Chart full screen, TradingView-style:
  - A ⌄ button closes it.
  - Starred drawing tools sit in a strip on the left, and the strip can be hidden.
  - At the bottom: [market · timeframe] on the left, [pencil · trade · ···] on the right. Each opens a bottom sheet: market search, timeframe, drawings, chart menu, order.
- Trading, cTrader-style:
  - **Prices:** Watchlist rows have Sell/Buy price boxes with the main digits large and the last digit small. Tapping a row opens its day low–high, spread and actions.
  - **Trade tab:** an account box and Positions | Orders | History. Swipe a position to edit or close it, tap it for details.
  - **Orders:** a full-screen New order page.
  - **On the chart:** a Sell / lots / Buy bar, and position lines you drag to move the real stop and target, with a check before it sends.
- Everything the desktop added is reachable in at most two taps: Trading day, Day forecast, Journal and daily journal, the guard, Focus, the boards, Fundamentals, Calendar, News.

## Non-goals

- No new trading features or calculations: the phone uses the desktop's own order, guard, sit-out, rules, forecast and journal code.
- No change to the desktop or tablet layouts (wider than 760 px).
- No native app and no new hosting. It stays the same PWA, in the same `index.html`.
- No one-tap market orders: every order goes through the order page (see Trading rules).
- Nothing removed on purpose comes back (CLAUDE.md "Removed on purpose").

## Anti-goals (a failure even if it works)

- A mis-tap places or closes a real trade.
- The guard, sit-out or rules checks are skipped on the phone.
- The phone gets a second copy of trading logic that drifts from the desktop.
- The chart is cramped: on a 390 × 844 screen it should fill the screen apart from the bottom buttons and the Sell/Buy bar.
- Old phone links or saved state (`#page`, last page) land on a blank screen.

## Approaches

1. **A phone shell inside `index.html` (chosen).** A new `<script id="phone">` after `journal`, plus CSS under the 760 px media query. It draws the bar,
   mini chart, sheets, Watchlist rows, Trade tab and order page, and hosts the existing pages and chart in its frame.
   - Trading calls the existing `cttPlace` / `mxtPlace` (through `guardGate`, `sitGate`, `ruleGate`), amend 2110 and close 2111.
   - Pages reuse `goPage`.
   - Fits the single-file rule and the shared login, sync and tests. Cost: one more script block in an already large file.
2. A separate `phone.html` that loads the core script. Rejected: it duplicates the UI and trading wiring, and breaks the one-file app, service worker and sync assumptions.
3. Restyle the existing phone CSS only. Rejected: CSS alone can't make bottom sheets, the mini chart, swipe actions or the new order page.

Jas handed over the how. Approach 1 is Claude's call.

## The design, screen by screen

### Bottom bar and mini chart
- **Bar:** a floating pill with five tabs (Watchlist, Explore, Trade, Journal, Menu): icon above label, active tab on a lighter pill.
  It replaces `#mTab` on phones. The old More drawer goes; its pages move to Explore and Menu.
- **Mini chart:** sits above the bar. It shows the last chart market with its icon, name, live price, % today and a small line; tap it or its ^ to open the chart.
- **Hidden** while the chart is open or the order page shows.
- **Bell:** top left of Watchlist and Menu, with an unread dot. It opens the existing notification drawer.

### Watchlist (cTrader style)
- **Header:**
  - Title on the left.
  - An account chip: demo/live dot, equity and open P&L. Tapping it goes to Trade.
  - Search on the right.
- **Group chips:** My list (the user's watchlist, `chWLItems()`), Forex, Metals & energy, Indices, Crypto, Bonds.
- **Row:** name, % today and the sit-out or Focus tag on the left. Two boxes on the right:
  - Sell (bid, red tint) and Buy (ask, blue tint).
  - Main digits large, the last digit small. `split()` in the mockup: the last digit small, the two digits before it large, the rest small.
  - Bid/ask come from `CTT.spots` (subscribe with `cttWatch`).
  - Without a cTrader trading connection, or for crypto, the row shows one last price in place of the two boxes.
- **Tap the row (name side):** it opens in place with low–high for today with the price marked, the spread, today's range used (`dayUsed`), and Chart / Market brief / New order.
- **Tap a price box:** opens the New order page on that side.

### Explore
- **Tiles:** News, Calendar, Fundamentals, Trading day, Playbook, Boards (see Settled 4). Each opens the existing page in the phone frame with a back button.
- **Below the tiles:**
  - "Markets today" cards: market, price, % today, small line.
  - Today's read: up to 3 cards from `fundCardsData`.
  - The next high-impact event with its sit-out tag.
  - Top stories from `FUND.news`.

### Chart (full screen)
- It is the existing Charts engine (`CHP`, `chPaint`) in a full-screen frame.
- **Layout:** one pane, and the day's forecast band on intraday timeframes, as on the desktop.
- **Top left:**
  - The indicator legend, which can be folded away.
  - The sit-out chip.
  - The forecast chip.
- **Top right:** a ⌄ button that goes back to the tab you came from.
- **Left:** a strip of starred drawing tools, with ··· at the end to open the drawings sheet. It can be hidden.
- **Bottom left:** a pill showing [market icon + name] (opens market search) and [timeframe] (opens the timeframe sheet).
- **Bottom right:** a pill with pencil (drawings sheet), trade (order page) and ··· (chart menu).
- **Sell/Buy bar** above the bottom pills: Sell price box · lots · Buy price box. Tapping Sell or Buy opens the New order page filled in for that side.
  Tapping lots opens it too. There's a "Show Sell/Buy" switch in the chart menu.
- **Position lines**, cTrader style (they already exist: `trChartLines`):
  - Entry line in blue (Buy) or red (Sell) with side, lots and money; red stop line; green target line, each with its money.
  - Dragging a stop or target line (`trLineDown`/`trLineMove`/`trLineUp`) shows a check, "Move stop to 47,880.0? Risk becomes 21.00", with Move / Cancel.
    Only then does it send 2110 (positions) or 2109 (pending orders).
  - The desktop keeps sending on drop as today.

### Sheets (bottom sheets with a grab handle, a close ×, and a scrim that closes them)
- **Market search:**
  - A search field and the same group chips.
  - The existing picker logic (`pkMarkets`) gives the rows.
  - Picking one sets the chart market and closes the sheet.
- **Timeframe:**
  - Show: Today / This week / 1 month / 3 months (the existing range presets).
  - Favorites, starred, from the chart's own timeframe favorites.
  - Minutes, Hours, Days and up.
  - Holding a timeframe stars it.
- **Drawings:**
  - Search, then tabs: Lines, Fib and shapes, Trade tools, Text and marks.
  - A 3-column grid of the tools the chart already has.
  - Holding a tool stars it, which puts it in the strip.
- **Chart menu:**
  - A "Trade on <broker> (demo|live)" button on top.
  - On this chart: Day forecast, Sessions, Market brief, News and sit-out, Show Sell/Buy.
  - Tools: Indicators, Compare, Alerts, Bar replay, Chart type, Object tree.
  - More: Scripts, Snapshot, Journal this trade, Chart settings.
  - Each opens the existing dialog or switch.

### Trade tab (cTrader style)
- **Account box:**
  - Equity, large, with today's open P&L.
  - Balance, margin, free margin and margin level.
  - A guard line ("Guard on · loss room 312 of 500" with a bar) when a challenge guard is on, from `GD`.
  - An account picker (demo/live, account number), as in `trAcctPop`.
- **Positions | Orders | History** switch:
  - **Positions:** each row has a side bar, market, side and lots, entry → now, stop and target, P&L and R on the right.
    Swipe left to show Edit and Close; a full swipe does not close. Tapping a row opens details.
    At the bottom: Close all (n) and New order.
  - **Orders:** pending orders with distance to price and Cancel.
  - **History:** today's and recent closed trades with P&L and "Note added" / "No note yet", from the journal. Tap one to open its journal trade.

### Position details (sheet)
- P&L shown big with the R.
- A grid: entry, now, points, stop, target, swap, commission, gross, position ID.
- One line on today's forecast (next level and distance; which levels were hit).
- Buttons: Edit stop & target, Move stop to entry, Close half, Open chart, and the red "Close position · <P&L>".

### New order page (full screen)
- **Header:** back, "New order · <market>", account.
- **Side:** big Sell and Buy price boxes with the spread between; the chosen side has an outline.
- **Type:** Market / Limit / Stop (Limit and Stop add a price row).
- **Volume:** − / + lots, with margin and the lots from the risk setting (`trSizeCalc`).
- **Stop loss and Take profit:** switches with price, points and money. Defaults:
  - Stop at the day open when price is on the right side of it, else the forecast's halfway line on the other side.
  - Target at the next forecast line at least 0.3 of the day's move away.
  - Chips Halfway / Edge / Stretch to switch the target, and the R shown.
  - With no forecast for the market, the stop and target start empty, as on the desktop ticket.
- **Checks box:** sit-out (`sitFor`), your rules (`ruleGate` reasons), and how much of the guard's loss room the stop uses.
- **Button:** "Buy 0.50 US 30 at market", blue for Buy, red for Sell. It goes through `cttPlace`, so the existing "Sit out: place anyway?" and rules asks still show, and `guardGate` can still block.
  Live accounts keep the existing "type LIVE" step.

### Journal tab
- **Header:** "Journal" and a "Daily journal" button (`#journal/day`).
- **Below it:**
  - Cards: today's P&L, days you kept the plan (`jnStreak`), last 30 days' average R.
  - A reminder when a trade has no note ("Add note").
  - Today's trades (setup, session, plan score, R, note), each opening `#journal/<id>`.
  - "What's working" (`jnWorking`).
- It shows the existing journal views inside the phone frame.

### Menu
- **Top:** bell and settings, then the account card (logged in, days left, cTrader status).
- **Then:**
  - Tiles: Trading day, Focus this week, Pair picker, Model guide.
  - A list: Notifications, Challenge guard (on/off state), Sync, Connections (cTrader, MEXC), Log out.
- Logged out (`authOn()` false): Trade and Journal show the login card in place of their content, as the desktop does.

## Trading rules on the phone

- No order is sent from a single tap. The Sell/Buy boxes on the Watchlist and chart open the order page, and the order page's button sends.
- Closing: Close in the swipe and in details sends 2111 after one "Close US 30 Buy 0.50 at about +38.00?" check.
  "Close all" lists the trades first. None of this sends anything other than 2111.
- Dragging a line asks first (above). Replay (`RP`) blocks orders as it does today.
- `guardGate`, `sitGate`, `ruleGate` and the live-account step are reused, never re-implemented.

## Constraints

- Same file, same scripts order; `core` stays DOM-free. The new code goes in `<script id="phone">` and CSS inside `@media (max-width:760px)`.
- Touch targets ≥ 44 px; text and labels pass 4.5:1; buttons are real `<button>`s with labels on icon-only ones.
- Plain-language copy, sentence case (CLAUDE.md rules).
- Notch and home bar: honour `env(safe-area-inset-*)` for the bar, sheets and the order button.
- Tests: Playwright at 390 × 844 with mocks only, never real orders. New suite `t_phone`; `t_mob`, `t_trade`, `t_qt`, `t_journal`, `t_guard`, `t_dayfc`, `t_smoke` must stay green.
- After changes: `TZ=Asia/Manila bash bump-version.sh`.

## Settled after the builder check (Claude's calls, for Jas to check)

1. **MEXC futures.** The Trade tab lists positions and orders from every connected venue, using the same rows the desktop Trade watch builds (cTrader and MEXC).
   The account box shows the account picked in the picker. Close, Edit and Cancel call each venue's existing functions (cTrader 2111/2110/2108, MEXC `mxtReq` close/cancel).
   The order page sends through `cttPlace` or `mxtPlace` by `trVenue(sym)`.
2. **The drag check.** A phone-only gate goes inside the shared `trLineUp`, before anything is sent. A drag counts only after the finger moves 8 px.
   No long-press is needed: the Move / Cancel check is the safety. The desktop is unchanged.
3. **Markets you can't trade right now** (no cTrader trading connection yet, still loading, or crypto): the row shows one last price in place of the two boxes.
   - New order from that row opens the order page with "Connect cTrader to trade" and a Connect button, and nothing to send.
   - Crypto with MEXC connected trades through MEXC as today.
4. **Where the old phone pages go:**
   - Explore tiles become News, Calendar, Fundamentals, Trading day, **Playbook**, Boards.
   - Boards opens a list: Overview (crypto), Momentum, Day trade, Swing, Trend starting, Forex overview (with Money flow and Focus), Forex momentum, Pair picker.
   - Menu holds Focus this week, Model guide, Alerts (the "Watchlist & alerts" page) and the screener (All coins).
   - Any old `#page` hash still opens that page in the phone frame. An unknown one opens Watchlist.
5. **Back.** Each tab keeps its own back stack: a page opened from a tab, then back, returns there. The chart's ⌄ returns to the tab and screen it was opened from.
   Switching tabs keeps each tab where you left it. Tapping the active tab again goes to its top.
6. **The old Quick trade on phones.** The Sell/Buy bar replaces the Quick trade box on phones (`QT`/`dkQtWant` are not shown there). The desktop is unchanged.
7. **Close half and Move stop to entry** use existing calls only:
   - **Close half:** 2111 with half the volume, rounded down to the symbol's volume step. It is greyed out ("too small to split") when half is below the minimum.
   - **Move stop to entry:** 2110 with the stop at the entry price. It is greyed out until price is past the entry in the trade's favour.
   - On MEXC both use its own close and amend calls, or are greyed out where it has none.
8. **Logged out.** Trade and Journal show the login card. "Journal this trade" and the journal reminder are hidden.

## Left to the builder

- How the existing pages are reparented or framed inside the phone shell, as long as back always returns to where you came from.
- Swipe physics (the threshold for showing Edit and Close).
- How the mini chart's small line is drawn (from cached 15m candles is fine).
- Exact sheet heights. The mockups are the guide.
