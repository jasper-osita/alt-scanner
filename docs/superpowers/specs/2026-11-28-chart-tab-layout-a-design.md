# The chart tab in layout A (redesign, piece 2)

## Why
Jas wants The Finder to replace TradingView as the place he charts and trades every day. Piece 1 gave the app
browser-style tabs and a Home tab; a chart tab still looks like the old Charts page. Piece 2 makes the chart tab a
workstation like TradingView's: tools on the left, the chart, a panel on the right you switch with an icon strip, a drawer
of positions and orders underneath, and Buy/Sell on the chart.

Mockup: https://claude.ai/artifact/CzLyyYsAivYdgtDQdWykv8, artboard "A · Workstation with tabs: a chart tab" (and "A · A
page in its own tab, with the + menu open" for "Show beside a chart instead").

## Decided by Jas
- Layout A (Workstation) as the chart tab.
- **Sell / Buy on the chart are Quick trade, always showing** (option B): a market order with the stop and target lines
  drawn and Quick trade's confirm; shown only when a trading account is connected; demo by default as today.
- **Demo asks twice too, by default.** Today Quick trade asks to confirm on live and MEXC but not on demo (each switchable
  in its gear under "Ask to confirm on"). With the buttons always on screen, "Ask to confirm on: Demo" is switched on once
  for everyone (a one-time flag, so turning it back off in the gear sticks). Nothing else about confirming or sending an
  order changes.

## Calls I made (each can change)
- **Journal waits.** The drawer's Journal tab (notes per trade, stats) is a feature of its own; it gets its own design later.
  Piece 2's drawer has Positions, Orders, History and Scanner hits.
- **Range buttons zoom; they don't change the timeframe.** 1D / 5D / 1M / 3M / 6M / YTD / 1Y / All show that span on the
  active chart at its own timeframe (Jas trades 15m; "1D" shows the last day of 15m candles), loading older candles as
  needed up to the chart's 5000-candle limit. "All" shows everything loaded. (TradingView also switches the timeframe; we
  don't, so a range click never takes you off 15m.)
- **Header timeframe buttons act on the active pane.** 1m 5m 15m 1h 4h D W in a row, plus "More timeframes" for the rest.
  The per-pane timeframe selects stay as they are.
- **The right panel is one per device**, not per tab: which panel is open and its width stay as you leave them when you
  switch chart tabs.
- **A click in the Boards panel or on a Scanner hit changes this tab's market** (like a TradingView watchlist);
  Ctrl/⌘-click opens it in a new chart tab.
- **"Show beside a chart instead" closes that page's tab** and opens the chart tab you used last with the Boards panel on
  that board.
- **The drawer is the Trade watch as it is today**: on and open by default (Settings → Chart → Trading → Trade watch,
  `CS_DEF.trWatch`), foldable to its tab strip with its own button, height remembered. Your own setting is kept; nothing is
  migrated. "Less chart than today" (anti-goals) is measured with the Trade watch open, as it is by default today.
- **Range buttons count trading days**: 1D is the current trading day (the session clock's day from 8:00, `tdStart`),
  5D the last five trading days (days with candles, so forex weekends are skipped), 1M / 3M / 6M / 1Y calendar spans back
  from now, YTD from 1 January.
- **Buy/Sell show wherever Quick trade can trade the chart's market today** (`trVenue`: broker markets go to the cTrader
  trading account you picked, crypto to MEXC futures when MEXC keys are set). The box names where the order goes (the
  account, or "MEXC futures") so a Binance-priced chart never hides that the order goes to MEXC.
- **The always-showing box is one compact line**, as in the mockup: Sell price · spread · Buy price · size, plus the gear.
  Stop/target switches, reward-to-risk and the notes open from the gear, and the full box (lines on the chart, the confirm
  row) shows once you click Sell or Buy, as today. The size stays visible before any click.
- **The order ticket goes where you're looking.** It sits in the right panel while a chart tab with the ticket panel open
  is on screen, and back on the Trade page whenever the Trade page is on screen (the way the Overview borrows the chart and
  hands it back). In the panel its market is the chart's market: changing the chart's market changes the ticket's (and,
  as on the Trade page today, clears a half-typed order for the old market); choosing a market in the ticket changes the
  chart.
- **Today's read** sits at the foot of the Watchlist panel for the chart's market when Fundamentals covers it (Gold,
  Silver, Nasdaq 100, the dollar, EUR/USD, USD/JPY, Oil, Bitcoin); for other markets the Trading day call if there is one;
  otherwise nothing.

## How it looks (desktop, a chart tab)
```
┌ tabs (piece 1) ────────────────────────────────────────────────────────────────────────────┐
│ XAUUSD Gold · Pepperstone ▾ │ 1m 5m 15m 1h 4h D W ▾ │ Indicators Alert Replay … │ Demo · 10,000 USD │ London │
├──┬──────────────────────────────────────────────────────────────┬──────────────────────┬──┤
│✎ │ Gold Spot / US Dollar · 15 · Pepperstone  O H L C  +0.3%       │ Watchlist        ⋯   │☰ │
│╱ │ ┌ Sell 2,651.2 │ 0.24 │ Buy 2,651.4 ┐   (Quick trade)          │ Symbol  Last  Chg%   │🔔│
│⌇ │ EMA 20 / 50 / 100 · Sessions                                   │ …                    │▦ │
│T │                       chart(s)                                 │                      │📅│
│▭ │                                                                │ ─ Today's read ───── │📰│
│  │ 1D 5D 1M 3M 6M YTD 1Y All      15:42:08 PHT  London · 3h 18m left   % log auto │ Tailwind: …  │🧾│
├──┴──────────────────────────────────────────────────────────────┴──────────────────────┴──┤
│ Positions 1 │ Orders 0 │ Scanner hits 6 │ History │                                         │
│ Market  Side  Size  Entry  Stop  Target  P&L                                       [Close]   │
└──────────────────────────────────────────────────────────────────────────────────────────────┘
```
(Exact widths, spacing and icons are left to the builder; the mockup is the reference.)

### Header (one row above the chart)
- Market button (name and source, opens the market picker), then the timeframe buttons for the active pane, then today's
  toolbar buttons (compare, chart type, layout, indicators, alert, replay, snapshot, Quick trade, settings, undo/redo), then
  the account chip and the Trading day chip (`#chDay`). Nothing is removed; the order follows the mockup.

### Left: drawing tools
- Today's drawing toolbar (`#chTools`, favourites bar) as it is.

### Bottom bar (under the chart, inside the chart area)
- Range buttons (see calls).
- The clock in PHT, ticking each second.
- The session you're in and the time left in it, from the session clock (`sessD`/`sessH`, so New York winter time shifts
  it); between sessions, the next one and the time until it starts.
- % / log / auto for the active pane's price scale (the same settings `chScaleMenu` changes today).

### Sell / Buy (Quick trade)
- Quick trade's box (`qtBox`) shows by itself, as one compact line (see calls), whenever Quick trade can trade the chart's
  market (see calls), with the spread between Sell and Buy. Everything else about Quick trade (its confirm settings, demo
  by default, "Allow live" + typing LIVE for live, replay blocking orders, how `qtPlace` builds and sends the order) is
  unchanged, apart from the one-time "Ask to confirm on: Demo" switch (see "Decided by Jas").
- The toolbar's Quick trade button becomes show / hide; hiding it is remembered per device.
- Not shown when no trading account is connected, in replay, on the Overview charts or in the coin window.

### Right: the icon strip and its panels
The strip runs down the right edge; each icon opens its panel between the chart and the strip; clicking the open icon
closes the panel (the chart takes the width). Panels:
1. **Watchlist** — today's watchlist with its Objects and Data tabs, plus Today's read at the foot (see calls).
2. **Alerts** — chart alerts and price alerts, this market's first, each with on/off and delete as in today's alerts list;
   "Create alert" (Alt+A) at the top. A click on another market's alert opens that market (this tab).
3. **Boards** — a board picker (Day trade, Momentum, Swing, Trend starting; Forex · metals · indices momentum and Pair
   Picker when the forex scan has run) and that board's rows in compact form (market, direction, the play, day range used).
   A click changes this tab's market (Ctrl/⌘-click: new chart tab). The panel follows the latest scan.
4. **Calendar** — today's and tomorrow's medium- and high-impact events: time (PHT), countdown, impact, currency, forecast,
   previous, actual when out; "Open the calendar" goes to Home › Calendar.
5. **News** — the headlines Fundamentals already collects (`FUND.news`), newest first, big ones marked as today; a click
   opens that market's brief.
6. **Order ticket** — the Trade page's order ticket for the chart's market, the same one (not a copy), so an order
   placed here is placed exactly as on the Trade page. While it's in the panel, the Trade page says the ticket is beside
   your chart. The order panel that appears when you draw a Long/Short position (`trFromPos`) opens in this same slot
   instead of its own extra column.
- The open panel and its width are remembered per device. Dragging the panel's left edge resizes it (min 240 px).

### Bottom: the drawer
- Today's Trade watch (`twMount`: Positions, Orders, History with Columns and click-a-row-to-see-it-on-the-chart), on by
  default on desktop, with a new **Scanner hits** tab: the current hits from the boards (crypto and, when scanned, forex,
  metals and indices), this market's first, with the board each came from; click as in the Boards panel.
- Collapsible to its tab strip; its height is remembered (as today).

### "Show beside a chart instead"
- A button on the board page tabs (Day trade, Momentum, Swing, Trend starting, Forex · metals · indices momentum, Pair
  Picker): closes that page tab and opens the chart tab you used last with the Boards panel on that board (see calls).

## What stays as it is
- Phones: unchanged until piece 3 (no icon strip, no drawer by default, no bottom bar; Quick trade as today).
- The Overview pages and the coin window keep borrowing the chart without the workstation chrome (no panel, no drawer, no
  bottom bar, no automatic Quick trade).
- Focus mode (`chFocus`) hides the panel, the strip and the drawer with the rest of the chrome.
- Order placement code (`cttPlace`, `mxtPlace`, `qtPlace`), order lines and the Trade page's own logic.

## Goals
- A chart tab you can chart and trade from all day without opening another page.
- Everything around the chart one click away, without covering candles.

## Non-goals (this piece)
- The Journal; the phone layout (piece 3); per-tab panels; new kinds of orders.

## Anti-goals (a failure even if it works)
- Any change to how an order is built, confirmed or sent.
- A Buy/Sell click that places an order in one click, or on live without today's live safeguards.
- Losing a feature the Charts page has today (every toolbar button, the per-pane timeframe, the watchlist's Objects and
  Data tabs, the Trade watch's columns and history).
- The chart getting so narrow that a 1440 px laptop shows less chart than today with the panel and drawer open (the panel
  replaces the watchlist column; the drawer replaces nothing, so it must collapse).

## Constraints
- Everything stays in `index.html` (scripts in order core, UI, charts, extras, trade, tabs); core stays DOM-free.
- Plain-language UI copy, sentence case. Tests run on mocks and never place real orders. Bump the version after changes.
- The chart engine is shared by chart tabs, the Overview pages and the coin window (`OVC`, `CHDLG`); the new chrome must
  attach only to chart tabs and park cleanly when the chart is borrowed.

## Approaches considered
1. **Rearrange today's chart screen and reuse its pieces** (chosen): the drawing toolbar, the right panel framework
   (`CH.side`), the Trade watch, Quick trade and the Trade page's ticket move into layout A; new panels (Alerts, Boards,
   Calendar, News) and the bottom bar are added. Keeps the tested trading paths untouched.
2. **A new chart-tab screen from scratch.** Rejected: throws away tested pieces and puts order placement at risk.
3. **Panels as floating overlays on the chart.** Rejected: they cover candles; the mockup puts them beside the chart.

## Left to the builder
- Widths, icons, spacing, animation; how the ticket is moved into the panel and back (the Overview's `ovcHost`/`ovcPark`
  borrowing is the existing pattern); how the Boards panel renders compact rows from the boards' data; test structure.
