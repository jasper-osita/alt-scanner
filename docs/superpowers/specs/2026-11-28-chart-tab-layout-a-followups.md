# The chart tab in layout A — decisions made and follow-ups

Written at the end of piece 2 (branch `claude/loving-faraday-eva9zo`, up to 3b1284a), so the calls made on Jas's behalf
and the small things left for later survive the build notes. Spec: `2026-11-28-chart-tab-layout-a-design.md`.

## Decided by Jas during the build
- **An armed Sell/Buy belongs to its market** (yes, 4 Dec): after a market change the next click arms on the new market
  instead of sending. Fixed in 3b1284a.
- **...and to its account** (yes, 4 Dec): if the cTrader account or demo/live changes between the two clicks (e.g. armed on
  demo, then a live account with "Allow live" on), the next click arms on the new account instead of sending.
  `qtArmKey`/`qtArmedOn`; test `t_qt` 13d.
- **...and nothing is sent while cTrader is connecting** (yes, 4 Dec): a Sell/Buy click while the trading connection isn't
  ready only connects and says which account it reached ("Nothing was sent: click again to trade"); live or demo, the
  confirm and the arm are then judged on that account. Test `t_qt` 13e.

## Calls I made (in order), each with what it costs if wrong
1. Plan named a test `t_trlines` that doesn't exist; `t_qt` and `t_trade` ran instead. Cost: none.
2. Test hooks the plan named (`.dknews`, `data-ni`, `data-caid`) treated as binding. Cost: none.
3. Panel grid: a 32 px fourth column with the 40 px strip pulled 8 px left, not the plan's CSS, which lost 8 px of chart.
   Cost: none visible (chart 1056 px at 1440, same as before).
4. `dkOpen(k)` sets the panel; only the strip's click toggles "same icon closes". Cost: none.
5. Quick trade's preview lines show only after a Sell/Buy click, not while the box is compact (lines always on caught
   drags meant for drawings). Cost: you can't drag the entry before the first click. Its 5 s time limit was later found
   wrong and fixed (the box now stays open until the market changes, × or the order is sent).
6. `t_qt` pre-sets the one-time demo-confirm flag so its placement steps still send mock orders. Cost: none.
7. Accepted: the toolbar button marks "hidden" only if the box was showing; compact keeps warnings and the pending-entry
   row in sight; `t_trade` step 35's selector scoped to the order panel. Cost: none.
8. `t_qt` opens the gear after step 1 so its line checks see lines in desk mode. Cost: none.
9. Accepted: in desk mode the gear stays open across the box rebuild a switch causes; the box narrowed to ~420 px so it
   doesn't cover the line tags. Cost: none.
10. News clicks use an explicit tag → brief map (Gold, Nasdaq 100, WTI crude, USD/JPY, EUR/USD, GBP/USD, US dollar,
    Bitcoin), preferring the chart's own brief when it covers the tag; MACRO → the chart's brief if it has one, else the
    story. The plan's rule sent dollar news to Gold. Cost: a MACRO click lands on the chart's brief, not the dollar's.
11. Accepted: "Show beside a chart instead" opens the chart first, then closes the page tab (no flash, same end state);
    Ctrl/⌘-click opens the same market a plain click would; the Boards panel's forex board follows the page's class tab
    (Scanner hits later changed to take every class); Trend starting shows only that board; a Pair Picker market picked
    twice appears once. Cost: the Boards panel shows one forex class at a time, as its page does.
12. Final review: the bottom bar's 36 px of height at 1440 stands (the spec puts it inside the chart area; the anti-goal
    is about width). Cost: ~7% less chart height with the drawer open.
13. The one-time "Ask to confirm on: Demo" also turns on for phones (spec: for everyone; stricter). Cost: one extra tap on
    phone demo until switched off in the gear (it sticks).
14. With demo confirm switched off, compact Sell/Buy sends a demo order in one click with no lines drawn — as decided.
    Cost: a one-click demo order if you switch it off.
15. Look vs the mockup checked by a 1440 px screenshot (fits, nothing overlaps). Real cTrader/MEXC behaviour and real
    scan sizes not tested (mocks only, by rule). macOS: ⌘-click for a new tab (Ctrl-click opens the context menu).
    Deeper accessibility left for later.

## Fixed after the merge (polish, 4 Dec)
- The Trade page ticket (also beside the chart) connects first while cTrader is connecting and sends nothing on that click.
- The ticket beside the chart shows its latest activity (orders sent, accepted, refused); Trade settings → Save and the
  Long/Short panel's "Open in ticket" keep you on the chart, with the ticket beside it.
- Panels aren't redrawn by the 15 s refresh when nothing changed; the Boards panel shows a new scan within a second.
- Focus left on a drawer button (hide/show, Columns, Reload) no longer freezes the P&L.
- The 1D hint names today's start in PHT (9 AM in New York winter time).
Tests: `t_desk` part 7.

## Follow-ups (small, none blocking)
**Layout and sizes**
- 761–1100 px wide windows: the chart gets much shorter (about 178 px tall at 900–1100 wide, 123 px at 770, window 860
  tall); give the chart row more weight there.
- The header wraps to a second row at about 1100–1260 px (about 36 px of chart height).
- A 600 px panel squeezes the chart in 1101–1300 px windows (377 px at 1101); clamp the panel width to the window.
- The panel opens on Watchlist by default even for anyone who had hidden the watchlist (260 px less chart until closed once).
- The 260 px panel cuts long watchlist names ("Nasd…").
- At 901–1100 px with the drawer open the Long/Short order panel is cramped (148 px).
- In short multi-row panes with an oscillator, the pushed-down main legend can touch the oscillator's legend.
- Up to 1 s lag in that legend offset after a layout change, maximise, split drag or window resize.
- The resize grip is mouse-only; `#dkTfMore` and `#qtSpread` want aria labels; outside desk mode Tab goes Sell → Buy → size.
- Code nit: a redundant `chResizeAll` in `dkOpen`/`dkSync`.

**Panels and drawer**
- A market change keeps the panel's scroll; the "Chart" button on this market's alert rows does nothing; the Alerts empty
  text says "use the Alert button" (the panel's is "+ Create alert"); "News and fundamentals" promises more than headlines.
- On a dollar-index chart before the forex scan, a MACRO headline opens the story instead of the dollar's brief.
- The no-brief headline opens with "noopener" only (links are already http(s)-only).
- Today's read rebuilds all Fundamentals cards on every 2 s watchlist redraw (~3 ms); cache it.
- The drawer works out Scanner hits every second even when that tab is closed (~2–4 ms on test data); cache per scan.
- Day range worked out twice per Boards row.
- Narrowing a desktop window below 761 px saves the drawer tab as Positions, so widening again loses Scanner hits.
- macOS might count a fast click on a different row as a double-click and drop it (can't be tested here).
- Keyboard: Enter on a Scanner hit, or Tab through the drawer's rows, still pauses its refresh until focus leaves them.

**Ranges and the bottom bar**
- The range load wait reads chLoad's "Couldn't…" text (a flag would be sturdier).
- `minBarSpacing` stays lowered on a pane after a long range.
- Month/YTD ranges use today's date in bar replay (should use the last replayed candle).
- In a hidden browser tab the 250 ms fallback can record the view before the range lands (one extra load may follow).
- `chFit` hard-codes `to: n + 8`, so the right-margin setting doesn't change a fresh load's view (pre-existing); changing
  the right margin after a range click ends the hold.

**Sell/Buy and the ticket**
- After a cTrader reconnect or account switch mid-trade, the box comes back compact with no lines (display only).
- Fix 1 knows an order was sent because `qtPlace` disables the buttons before its first wait; re-check if `qtPlace` is
  restructured.
- If the chart refuses a market typed in the ticket (e.g. cTrader not ready), the ticket keeps it and the chart only toasts.
- Quote subscriptions pile up as the ticket follows each chart market; extra MEXC refreshes while the panel is open.
- Old line hit areas linger on the cleared canvas while a new market loads (pre-existing).

**Tests**
- `t_desk` doesn't test All, %, auto, More timeframes, the header/bar hidden on phones/Overview/coin window, the box hidden
  when nothing can trade, the "MEXC futures" label, empty boards; the hold test covers only log; part 4 doesn't check the
  news restore; Ctrl-click and beside checks are thin.
- `t_tvx` "follows the crosshair: False" — after a chart update the data window jumps to another pane (pre-existing).
- My full-suite runner flags `t_chx` because runall filters its relay 404 line; it passes (same on main).
