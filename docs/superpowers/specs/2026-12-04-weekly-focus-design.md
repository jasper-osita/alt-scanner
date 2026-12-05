# Focus this week: metals, forex or US indices — design

Asked for by Jas on 4 Dec 2026: "find where the money flow is, because I want to know where to focus in a certain week,
whether metals, forex or US indices."

## Intent
At the start of each week The Finder tells Jas which of three groups to hunt NBB setups in: **metals, forex or US indices**.
The answer is where the moves are (big ranges, clean trends), plus which way the money leans and why. It saves him reading
three sets of charts before he knows where to look. His trades are entered on 15m in Asia and London and held for the day, so
a group with large, clean daily moves is worth more than one that's drifting the right way slowly.

Added on 5 Dec, after he approved the weekly design: "create a top 3 assets to trade for that day, and for the week. I
usually scan trades for the day and always try to find the most meaningful asset to trade that day, because I don't want to
be in a wrong market with low momentum and volatility when there's already a runner I can participate in."

## Decided by Jas
- **The weekly design below: approved** ("yes", 5 Dec).
- **A top 3 to trade today and a top 3 for the week**, across the markets, so he's in the market that's running, not a
  quiet one. The proposals for how are in "Top 3 today" and "Top 3 this week" below.
- **What "the money is there" means (C):** rank the groups by *where the moves are*: how big this week's ranges are against
  their own normal, and how many markets trend cleanly. Explain with *where the money is going*: risk-on/off, the dollar,
  what funds added. He picked C from: A (moves only), B (direction of capital only), C (rank by A, explain with B).
- **Both a weekly call and a live read:**
  - The live ranking updates with each scan.
  - The week's call is made from the data as of the week's open and stays fixed.
  - When the live leader clearly differs from the call, the card says "The flow has shifted to … since Monday", and the
    bell gets it once.
- **How it gets its data (approach B, below):** its own daily candles, so the week's call uses only candles closed before
  the week opened. It comes out the same whenever the app is first opened that week.
- **Forex is scored by the currency in play** (Claude's pick after the builder check; Jas said "continue"). Each of the 8
  currencies is scored on its 7 pairs, and forex takes the score of the currency moving most. Scoring all 28 pairs together
  would almost never let forex lead: a dollar or yen week moves only the 7 pairs containing it. The alternative, its best
  4 pairs, would let forex lead too often (the best 4 of 28 nearly always beat all 4 metals).

## Approaches considered
- **A. Use only the scan's rows.**
  - Cheapest.
  - But the "Monday call" would be made from whatever the rows say when the app is first opened that week (open it on
    Wednesday and it's Wednesday's).
  - A row only knows today's range and the 14-day average, not the last five days.
- **B. Its own daily candles (picked).**
  - The week's call fetches each group's daily and 4-hour candles once a week, cut exactly at the week's open (cTrader:
    `ctKlines(sym, tf, limit, false, weekOpen)`; exchange markets: `klines`, cut locally).
  - The live read uses the daily candles the scan already loads (`analyse` fetches 130 per market). The rows keep a short
    slice of them, the way they already keep `c1`/`c4` closes.
  - Broker candles are not cached by `klines` (only coin scans are), so the weekly fetch is real network traffic. It's
    about 36 markets × 2 requests, throttled by `ctThrottle` (~20 s in the background), once per week per device.
- **C. The cloud watcher makes the call at Monday's open and sends it to Telegram.** Dropped: the watcher has no cTrader
  login, only exchange data, so it can't see the broker's metals and indices.

## Goals
1. A **"Focus this week"** card that ranks metals, forex and US indices, names the leader, gives the reason and direction,
   and lists the top 3 markets for the week.
2. **The week's call**, fixed for the week, made from candles closed before the week's open.
3. **A live ranking** next to it, and a shift note plus one bell alert when the live leader clearly overtakes the call.
4. **A live top 3 for today**: the markets running today, with an alert when a new one joins during Asia or London.
5. One line in the Trading day page's **This week** view and one in its **Today** view.

## Non-goals
- No orders and no trade decisions: it says where to look, not what to trade.
- No crypto (the coin boards have their own Money Flow card).
- No scorecard of past calls (Scorecard was removed on purpose in Nov 2026).
- No weekly Telegram push from the cloud. The bell alert reaches the phone only if Jas turns on that kind's Phone column.
- The existing Money Flow cards (Overview and forex overview) stay as they are.

## Anti-goals (fails even if it works)
- **A pick that flips back and forth.** A shift needs a clear margin and must hold for a while (below).
- **A black-box score.** Each group shows the two numbers it was ranked on, in words.
- **A stale call passed off as current.** The call says when it was made; the live line says "now".
- **A group ranked on one or two markets** as if that were the whole group.

## The groups (Claude's call; Jas didn't object)
- **Metals:** Gold, Silver, Platinum, Palladium (precious metals). Copper and the other industrial metals are left out:
  they aren't what Jas trades, and they follow growth, not the dollar.
- **Forex:** the 28 pairs in `FX_PAIRS` (group "Forex"), read as 8 currencies (USD, EUR, GBP, JPY, CHF, CAD, AUD, NZD),
  each with its 7 pairs. `FX_MORE` exotics are left out.
- **US indices:** S&P 500, Nasdaq 100, Dow Jones, Russell 2000.
- **Rows:** `xRows()`, so the broker's market wins when both sources list it.
- **Minimum to be ranked:** at least 2 metals and 2 indices with enough candles; for forex, at least one currency with 5
  of its 7 pairs. Otherwise the group shows "Not enough markets loaded" and isn't ranked.

## The week
- The week opens at **Monday's Asia open**: session-clock Monday 8:00 (`tdStart` of that Monday's `tdKey`). That's 8 AM PHT
  in New York summer time and 9 AM in winter.
- **The week's call** uses only candles whose close time is at or before that moment. For the broker (5 PM New York daily
  close), that is up to Friday's daily candle.
- **From Friday's daily close until Monday's Asia open**, the card shows **next week's call** ("Next week: …"), so Jas can
  plan over the weekend. The live line is hidden then; there's nothing new to read.
- **Fund positions** (`FUND.cotf`, weekly CFTC): the call uses the latest report published before the week's open. The live
  read uses the latest report.

## How a group is scored (Claude's proposal; the builder may tune the numbers, not the rule)
Per market:
- **Range vs normal:** the average high−low of the last 5 full daily candles, divided by the average of the 20 full daily
  candles before those. Leave out stub days the way `adrOf` does.
- **Clean trend:** `macroTrend` says Uptrend or Downtrend (4H and Daily stacked the same way), or the 4H is AOTS.

Per group:
- **Range** = the median of its markets' range vs normal.
- **Trending** = the share of its markets in a clean trend.
- **Score, 0–100:**
  - range part 0–60: 50% of normal or less = 0, 100% = 30, 150% or more = 60, straight line between;
  - plus trending share × 40.
- **Shown as words:** "ranges 140% of normal · 3 of 4 trending up".

Forex, by the currency in play:
- **For each currency:** range = the median range vs normal of its pairs; trending = the larger of two shares: its pairs in
  a clean trend with the currency rising, or with it falling. A pair rises with the currency when the currency is first in
  the pair (EUR in EUR/USD) and falls with it when it's second.
- **Score:** same formula as a group. Forex's score is the best currency's; a tie goes to the bigger 5-day move.
- **Shown as:** "Forex · the yen, weaker: ranges 135% of normal · 5 of 7 JPY pairs trending".
- **Cost accepted:** the best of 8 overlapping currencies gives forex a small edge over metals or indices that move as
  much. Each currency is still averaged over 7 pairs, so a quiet forex week can't lead.
- **When forex leads both the call and the live read but the currency changes** (the yen, then the dollar): the live
  line says "Forex · now the dollar". That's not a shift, so there's no alert.

Live read:
- Uses the 5 most recent full daily candles and the scan's current `s4h`/`s1d`/AOTS.
- Today's unfinished candle counts for range only once its range so far beats that market's 5-day average, so a big day
  shows up at once and a young day doesn't drag the score down.

For the call: the same, on candles cut at the week's open, with trend states recomputed by `structure` on the cut 4H and
daily candles (same moving-average settings as the scan).

## Which way, and why (B)
Each group gets a direction (leaning up, leaning down, or two-way) from the majority of its clean-trend markets, plus up to
two reasons:
- **Metals:**
  - Gold's and Silver's 5-day change.
  - The dollar's 5-day change against the other majors (`xCcy`-style, from the 28 pairs' daily closes).
  - Funds' (managed money) weekly change in Gold.
- **Forex** (direction = the currency in play's: stronger or weaker):
  - Its 5-day change against the others.
  - The currency at the other end (strongest or weakest), and the pair made of the two when it's in `FX_PAIRS` ("JPY
    weakest, GBP strongest: GBP/JPY").
  - Funds' weekly change in that currency's futures (`COT_MK`: Euro, Pound, Yen, Aussie, Kiwi, Canadian dollar, Swiss
    franc, US dollar index).
- **US indices:**
  - Risk tone (S&P and Nasdaq trend).
  - The 5-day change of the Nasdaq 100 and S&P 500.
  - Volatility (VIX via UVXY) rising or falling.
  - Leveraged funds' weekly change in the Nasdaq 100.

A reason with no data is left out, never shown as "—".

## Top 3 this week (Claude's proposal)
- **Which:** the 3 best markets across all three groups (the 4 metals, the 28 pairs, the 4 indices), by the same score per
  market: range part + 40 if in a clean trend. They usually come from the leading group, but a runner elsewhere still
  shows (e.g. "Gold, Silver, GBP/JPY").
- **When:** made with the week's call, from the same candles cut at the week's open, and kept for the week. The live
  ranking's own top 3 shows in the "Now" line only when it differs.
- **Each one shows:** its name, an arrow for its trend, and its range vs normal.
- **Clicking one:** opens its chart through `openChart` (respects "Open charts in").

## Top 3 today (Claude's proposal)
The market that's running today, so the day isn't spent in a quiet one.
- **Pool:** all three groups, whatever the week's focus is. Markets closed today (e.g. US indices on a US holiday) are left
  out.
- **Live:** re-ranked with each forex scan (about every 15 minutes while a forex page is open) and with live prices between
  scans. It follows the broker's daily candle, like the "Day range" tags elsewhere.
- **Score, 0–100:**
  - **Pace, 0–50.** Today's range so far against what that market usually covers by this hour: 1× its usual pace = 25,
    2× or more = 50. The usual pace is the typical share of a day's range done by this hour, from its last 20 days of 1H
    candles. The scan works it out while it has the candles and keeps 24 numbers on the row.
  - **Momentum, 0–35.** 1H and 4H trending the same way = 20. Plus 15 if the momentum read is in its "momentum" stage
    (`r.momo`) or the 1H or 4H is AOTS. Minus 10 if the move is stretched (`momo.stretched`).
  - **Room left, 0–15.** Day range used (`dayUsed`): up to 100% = 15, falling to 0 at 150%. A market that has already
    done one and a half normal days is mostly spent for a trade held for the day.
- **Shown as:** "Gold ↑ · moving 1.8× its usual pace · 1H and 4H up · 65% of a day used".
- **Since:** each one says when it entered today's top 3 ("since 12:40 PM"), so a new runner stands out.
- **New runner alert:** when a market enters today's top 3 during Asia or London (session 8:00–18:00, his entry windows),
  the bell says "New in today's top 3: GBP/JPY ↑, moving 2.1× its usual pace". At most once per market per day, kind
  "Money flow", in-app, Phone off until switched on.
- **Not a trade signal:** it says where the movement is, not where to enter. The NBB setup is still his to find on 15m.

## This week's events
- The next 3 high-impact events this week from `calAll()`, listed under the card as context. They aren't scored.
- US events (CPI, jobs, Fed) move all three groups, so they aren't tied to one group.

## The shift note and alert
- **The shift:** the live leader differs from the call's leader, and its live score beats the call group's live score by
  at least 15 points.
- **It must hold for at least 60 minutes** across refreshes before it shows.
- **The note:** "The flow has shifted to US indices since Monday" (the group's name), with both scores.
- **The alert:** once per week per new leader, through `ncAdd`, as a new bell kind **"Money flow"** (added to
  `NC_KINDS`). It's on in the app; Phone (Telegram) stays off until Jas switches it on in Notification settings. It carries
  an action that opens the card.
- **Shifting back:** the note clears when the call's group leads again; no alert for that.

## Where it shows
1. **The forex overview** (`macroov`): a card above the Money Flow card, at full width on desktop, stacked on phones. Top
   3 today comes first (it's what he checks every day), then the week's focus.
2. **Trading day → This week** (`tdWeekHTML`): one line at the top, e.g. "Focus this week: Metals (Gold, Silver). Since
   Monday: still metals." or "… shifted to US indices." Clicking it opens the forex overview at the card.
3. **Trading day → Today** (`tdTodayHTML`): one line at the top, e.g. "Top 3 today: Gold ↑ · GBP/JPY ↑ · Nasdaq 100 ↓".
   Each name opens its chart.

Text sketch (desktop):
```
Top 3 today                                                     live · 2:15 PM
1  Gold ↑        moving 1.8× its usual pace · 1H and 4H up · 65% of a day used   since 9:10 AM
2  GBP/JPY ↑     moving 2.1× · 1H and 4H up, momentum · 80% used                 since 12:40 PM
3  Nasdaq 100 ↓  moving 1.3× · 1H and 4H down · 40% used                         since 8:00 AM

Focus this week                              Call made Mon 8:00 AM · Metals
Metals      ████████░░ 78  ranges 140% of normal · 3 of 4 trending up
US indices  █████░░░░░ 52  ranges 105% · 2 of 4 trending, mixed
Forex       ███░░░░░░░ 31  the dollar, weaker: ranges 80% · 3 of 7 USD pairs trending
Why metals, leaning up: dollar −0.9% on the week · funds added to gold longs
Top 3 this week: Gold ↑ 152% · Silver ↑ 141% · GBP/JPY ↑ 133%
Now: metals still lead (live 81 · 49 · 35)
This week: Wed 8:30 PM US CPI · Thu 2:00 AM Fed decision · Fri 8:30 PM US jobs
```

## Refresh and storage
- **When it recomputes:** when a forex scan finishes (`MACRO.at` changes), and every 15 minutes while the page is
  visible. It never starts a scan by itself; if there are no rows yet it says "Run a scan to read the week".
- **The call** is stored per week in localStorage `finder-focus` (the last 8 weeks), so it stays the same even if the broker
  revises a candle.
- **If the stored call is missing** it's recomputed from candles fetched up to the week's open (same answer), so it isn't
  synced between devices.
- **While the call's candles are still loading:** the card shows the live ranking with "Working out this week's call…".
- **Shift state:** the shift's first-seen time and the alerts already sent are stored per week in the same key.
- **Today's top 3:** each market's "since" time and the new-runner alerts already sent are stored per trading day
  (today only) in the same key, so a reload doesn't alert again.
- **The usual pace by hour:** worked out by the scan from the 1H candles it already fetches (`analyse` has 400), so
  there's no new fetching.

## Constraints
- Single file `index.html`. The pure scoring and cut-off functions are kept apart from the drawing, so a test can feed
  them synthetic candles.
- All session times through the session clock (`sessD`/`tdKey`/`tdStart`), never plain PHT (CLAUDE.md).
- Plain-language copy, sentence case, a hint on "normal range" ("the average day over the 4 weeks before").
- Keep it light (Claude's call after the builder check):
  - The only new network traffic is the week's call fetch (once per week per device, in the background, behind the
    charts' requests) and the existing fund-position fetch.
  - The live read adds none: it uses the rows' daily slice from the scan.
- Tests: a new `t_focus`.
  - Synthetic candles with known answers: range ratio, trending share, score order.
  - A yen week (only the JPY pairs moving) puts forex first, with the yen named. A quiet forex week doesn't.
  - Top 3 today: a fast, aligned market outranks a quiet one; a spent one (150%+ of a day) drops; a closed market is left
    out; a new entrant during Asia or London alerts once and gets its "since" time.
  - The cut-off leaves out Monday's candle, and the weekend shows next week's call.
  - The shift needs both the margin and the hour, and alerts once.
  - The card and the Trading day line render.
  - Mocks only, no network.
- After changes: `TZ=Asia/Manila bash bump-version.sh`; CLAUDE.md gets a line naming the new functions and test.

## Left to the builder
- Function names, the card's exact CSS (reuse the Money Flow card's classes and bar style), and the exact score curve
  within the rule above.
- How the 15-minute refresh hooks in (alongside the forex overview's own refresh).
- Exact wording of reasons, within plain-language rules.
