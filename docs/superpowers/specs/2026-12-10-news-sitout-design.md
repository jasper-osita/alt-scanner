# News sit-out: design

Date: 2026-12-10. Status: draft, waiting on Jas's approval.
Approach: A, part of Event risk (picked by Jas).

## Why

Jas asked for a feature that "warns or reads market risks of whipsaws or unclear moves due to pooling of orders when a big news is near like US interest rates. The goal is to warn me and take the sidelines to keep risk off the table."

How he trades makes this matter. He trades the NBB setup on 15m, enters in Asia and London, and holds for the day. Two things hurt that style:
- **Whipsaws around a release** stop out a trade that was meant to run all day.
- **Waiting before a rate decision.** Price tends to chop in a box while everyone waits, so setups fail.

So the feature tells him, per market:
- when to stand aside, why, and until when;
- once it's over, whether price picked a side.

## What Jas decided

1. **The events that make a sit-out:** rate decisions, CPI and NFP.
2. **CPI and NFP:** sit out the whole trading day of the release, and come back the next day.
3. **Rate decisions:** sit out the whole week up to the decision, from the Monday open. Then trade the next full Asia → New York day after the release. In his words: "sit out the whole week then only make a trade after the release asian to new york opportunities". This doc calls that day the **opportunity day**.
4. **Which banks:** "focus more on fed with emphasis, next is ECB, and for pound". So the order is Fed, then ECB, then BoE. The other banks don't make a sit-out.
5. **How it's built:** approach A, as part of Event risk. One shared rule; every screen reads it.
6. **Alerts that invite a trade, during a sit-out:** keep the phone quiet. They still land in the bell, with the sit-out note, but they don't go to the phone. Opportunity days are normal. (Picked "2" of three: note only / phone quiet / mute.)

Everything else below that isn't in this list is marked **(my call)**: Jas can overrule it.

## Goals

- **One rule** answers "should I trade this market right now?" for any market. Every screen shows the same answer.
- **Per-market tags** on:
  - the Focus card (top 3 today and the week's markets);
  - the boards;
  - the chart (Charts page and the Desk).
- **Bell and phone alerts:** one when a sit-out starts, one when the opportunity day starts.
- **A quiet phone while a market sits out:** alerts that invite a trade on that market stay in the bell, with the sit-out note, and don't go to the phone.
- **A "sure?" step** in the order ticket before a new order in a market that's sitting out.
- **A box-and-chop read:**
  - during the sit-out: the box price is stuck in, and whether it's choppy;
  - on the opportunity day: whether price broke out of that box and held.
- **Works with the calendar down.** Fed, ECB and BoE meetings are built in, so a feed outage can't hide a Fed week.

## Non-goals

- **It never blocks.** "Place anyway" always works.
- **It never touches existing trades.** Closing, amending and cancelling are never slowed down. Existing pending orders are left alone.
- **No change to Focus scores or board rankings.** It only adds tags.
- **No phone alerts when the app is closed.** The cloud watcher (GitHub Actions) is a follow-up. The core code stays DOM-free so it can be reused there later.
- **No guess at a release's direction.** No AI, no paid data.

## Anti-goals (a failure even if it technically works)

- **A Fed week paints the whole app red for four days.** Jas would learn to ignore it. The sit-out is shown per market. The banner's level only rises in the hour around the release itself.
- **A Fed week is missed** because the calendar feed was down.
- **Times are off by an hour** from November to March because the code compared plain PHT instead of using the session clock.
- **Alert spam:** an alert per market, or one every minute.
- **Anything that gets in the way of closing a trade.**

## Constraints

- **One file.** Everything lives in `index.html`.
  - The window math goes in `<script id="core">`, DOM-free.
  - The UI code goes next to Event risk in `<script id="extras">`.
- **Session clock only:** `sessD`, `tdKey`, `tdStart`, `fcWeek`.
  - A trading day runs from session 8:00 to the next session 8:00. That is 8 AM PHT in New York summer time and 9 AM in winter.
  - Times are shown in PHT (`phtDay`, `phtHM`), but never computed from plain PHT.
- **Copy:** plain language and sentence case.
- **Tests:** a new test, `t_sitout`, using mocks only. It never places a real order.
- **After the change:** run `TZ=Asia/Manila bash bump-version.sh`, and add a CLAUDE.md bullet.
- **Alerts** use the existing bell kind "Event risk". It's already on for the phone (Telegram) by default.

## Approaches considered

- **A. Part of Event risk (picked).**
  - The sit-out becomes part of `riskRead`, the Trading day banner, "Today's read", the "Event risk" alerts and "protect your trade".
  - Tags and the ticket step read one shared rule.
  - Trade-off: Event risk changes a little. The sit-out must not raise the banner's level for days, so it's shown per market, not as one global level.
- **B. A separate "News sit-out" feature**, with its own card and bell kind.
  - Event risk stays untouched.
  - Trade-off: two risk warnings that can disagree, plus duplicated alerts and "already told you" memory.
- **C. Calendar only:** shade the windows in the calendar views and add the ticket step.
  - Smallest build.
  - Trade-off: no per-market tag, no chop read, no opportunity-day call. Too thin for "keep risk off the table".

## The design

### 1. Events and windows (core)

| Event | Where its time comes from | Release time | Markets | Window |
|---|---|---|---|---|
| Fed decision | Built-in `FOMC_DATES`; the calendar wins when it has the item | 2:00 PM New York: Thu 2 AM PHT (summer), 3 AM (winter) | Dollar markets | Sit-out from the week's open to the end of the decision's trading day. Opportunity day follows. |
| ECB decision | New built-in `ECB_DATES`; calendar wins | 2:15 PM Frankfurt: Thu 8:15 PM PHT (summer), 9:15 PM (winter) | Euro pairs | Same as the Fed |
| BoE decision | New built-in `BOE_DATES`; calendar wins | 12:00 PM London: Thu 7 PM PHT (summer), 8 PM (winter) | Pound pairs | Same as the Fed |
| US CPI | Calendar: USD, High, title starts "CPI" or "Core CPI" | 8:30 AM New York | Dollar markets | Sit-out for the whole trading day of the release. Opportunity day follows. **(my call** to give CPI and NFP an opportunity day too, with the same box read) |
| US NFP | Calendar: "Non-Farm Employment Change" | 8:30 AM New York | Dollar markets | Same as CPI. NFP is on a Friday, so Monday is the opportunity day. |
| Other banks' decisions (BoJ, RBA, BoC, SNB, RBNZ) | Calendar: type "Central Bank", High, a decision title | as listed | That currency's pairs | Careful: 1 hour before to 2 hours after **(my call**: press conferences run long) |
| Other high-impact releases (any currency) | Calendar: High | as listed | That currency's markets (for USD: the dollar markets) | Careful: 15 min before to 30 min after **(my call)** |

Only US CPI and NFP make a sit-out **(my call)**. UK and euro-area CPI get the careful window.

**Rules, all on the session clock:**
- **The decision's trading day** is `tdKey(release)`. A Fed decision at Thu 3 AM PHT still belongs to **Wednesday's** trading day.
- **"Until" in every message is the end of the window** (the next Asia open, for example Thu 9:00 AM in winter), not the release time. The release time is named separately ("The Fed decides Thu 3:00 AM").
- **Rate-decision sit-out:** from the Monday open of the week that holds the decision's trading day (`fcWeek`'s `open`), to `tdStart(k + 1)`.
  - The hours between the release and the next Asia open stay off. Jas said to wait for the next Asia → New York day.
- **CPI/NFP sit-out:** `tdStart(k)` to `tdStart(k + 1)`.
- **Opportunity day:** the next trading day that isn't a Saturday or Sunday, from its `tdStart` to the next `tdStart`.
- **Calendar against built-in table:**
  - If the calendar has the same bank's decision within a day of a built-in date, the calendar's time wins. That handles a moved meeting.
  - Otherwise the built-in date stands.
- **Unscheduled or emergency decisions** reach the calendar late. They get the careful window, not a sit-out.
- **Priority when windows overlap on one market:** sit-out, then careful, then opportunity day, then clear.
  - Among sit-outs, Fed comes before ECB, which comes before BoE, which comes before CPI/NFP. The first one is the headline; the others follow as "also" lines.
  - For example, EUR/USD in a week with both the Fed and the ECB shows "Fed week" first and "ECB Thursday" second.
  - A new sit-out replaces an opportunity day. Example: Friday is the ECB's opportunity day, but it's also NFP day, so it's a sit-out.

### 2. Which markets (my call)

- **Dollar markets** (Fed, US CPI, US NFP):
  - every pair with USD (`FX_PAIRS` and `FX_MORE`);
  - the dollar index;
  - the metals (Gold, Silver, Platinum, Palladium);
  - the US indices (S&P 500, Nasdaq 100, Dow Jones, Russell 2000);
  - every coin.
- **Not dollar markets:** oil and the other energy markets, grains and softs, and non-US indices. They move on their own news.
- **Euro pairs** (ECB): pairs with EUR. EUR/USD is in both lists.
- **Pound pairs** (BoE): pairs with GBP.
- **Crosses without the dollar stay open in a Fed week**, for example GBP/JPY and EUR/GBP. A cross with EUR or GBP is still off in that bank's own week.

### 3. The shared rule (core)

Names are suggestions; the builder may rename them.

- **`sitWindows(from, to, cal, now)`** returns the windows. Each one is: `{ id, kind: "sit" | "careful" | "opp", ev: "fed" | "ecb" | "boe" | "cpi" | "nfp" | "cb" | "data", ccy, at (the release), start, end, title }`.
  - `cal` is `calAll()`. With an empty calendar, it still returns the Fed, ECB and BoE weeks.
- **`sitFor(market, now, wins)`** returns `{ state: "sit" | "careful" | "opp" | null, win, until, msg, short, also: [] }`.
  - This is the one function every screen and the ticket call.
  - `market` is a scanned row, or a symbol plus name.
- **Messages** show PHT with the weekday:
  - Rate-decision sit-out: "Fed week: sit out until Thu 9:00 AM. The Fed decides Thu 3:00 AM; Thursday from 9:00 AM is the opportunity day."
  - CPI/NFP sit-out: "US CPI day: sit out today. CPI at 9:30 PM; back tomorrow from 9:00 AM."
  - Careful: "BoJ decision in 40 min: careful until 1:00 PM."
  - Opportunity day: "Opportunity day after the Fed: trade Asia to New York today."
- **Short tags:**
  - "Sit out · Fed week"
  - "Sit out · CPI day"
  - "Careful · BoJ 40m"
  - "Opportunity day"

### 4. Inside Event risk

- **`riskRead`** lists each active sit-out once per event (one line for the whole event, not one per market), Fed first.
  - These lines don't raise `level` until the release is close.
  - From 1 hour before to 1 hour after a Fed, ECB, BoE, CPI or NFP release, that event counts as level 2.
    - **(my call)** This makes the banner turn red and puts the event first in the header.
    - It does **not** send the general "⚠️ Event risk" alert that `riskTick` sends for other level-2 items. The sit-out-start alert already told Jas.
  - Careful windows never raise the level. They happen most days.
- **Trading day banner (`riskRender`)** gets a "Sit out" part:
  - one line per active sit-out, for example "Fed week: dollar markets, gold, silver, US indices and coins. Sit out until Thu 9:00 AM.";
  - under it, the box read for the Focus week's markets, today's top 3 and the markets of any open trades that are sitting out (at most 4 lines);
  - a "Coming up" line for the next sit-out within 7 days, for example "ECB week next week: euro pairs off from Mon 9:00 AM";
  - an opportunity-day line while one is on.
- **"Today's read":**
  - The cards in a sit-out (Gold, Silver, Nasdaq, dollar, EUR/USD, USD/JPY, Bitcoin) get a warning line, for example "Sit out: Fed week until Thu 9 AM". Oil doesn't.
  - The header gets "⚠ Sit out: Fed week" while any sit-out is on.
- **"Protect your trade"** **(my call**, broader than today's rule; that rule only covers trades at 1.5R or more):
  - Any open trade in a sitting-out market gets one alert when the window starts, for example "You hold a GBP/USD long into a Fed week: decide before Thu 3 AM".
  - It gets another alert 1 hour before the release.
  - **One trade gets one alert per moment (my call).** In that release hour, the old 1.5R rule and the new one are merged, so a trade at 1.5R doesn't get two alerts.

### 5. Alerts

All alerts use kind "Event risk". Each fires once per window; the ids are kept in `RISK_SEEN`, for example `sit:fed:2026-12-09` and `opp:fed:2026-12-09`.

- **When a sit-out starts**, or on the app's first minute inside one:
  - Title: "🚫 Fed week: sit out dollar markets until Thu 9:00 AM".
  - Body: the markets in plain words, plus "Thursday from 9:00 AM is the opportunity day."
  - For CPI and NFP it fires at the day's open.
- **1 hour before the release:** only for open trades (see "protect your trade" above).
- **When the opportunity day starts:**
  - Title: "✅ Opportunity day after the Fed: dollar markets are back".
  - Body: the box read for up to 4 markets: the Focus week's markets first, then today's top 3. For example: "Gold broke above the box and held. EUR/USD is back inside the box."
- **No alerts for careful windows.** The calendar's opt-in reminder (`calRemind`) already covers them.
- **No preview alert for next week (my call).** The "Coming up" line and the Focus card cover it.

**Alerts that invite a trade, while their market sits out (Jas's pick):**
- **Which alerts:**
  - "Setups" (NBB and V-Trade triggers on forex and gold, around lines 4593 and 5887);
  - "Breakouts";
  - Focus's "Money flow" alerts: "new in today's top 3" (`fcDayCheck`) and the focus shift (`fcShiftCheck`).
- **What changes:**
  - Each still goes to the bell, with the short tag first, for example "Sit out · Fed week: Gold NBB long triggered".
  - None goes to the phone. Use the bell's existing in-app-only path (`noTg`, as the central bank reads already do).
  - **(my call)** For a focus shift, it applies when the new focus group is sitting out.
- **Careful windows** only add the note. Phone delivery is unchanged.
- **Opportunity days are normal.**
- **Never quieted:** Event risk's own alerts (sit-out start, opportunity day, protect your trade) and price alerts set by hand (`CHA`, chart alerts).
  - **(my call)** A price alert is Jas's own choice, so it stays as is.

### 6. Tags

- **Focus card (`#xFocus`):**
  - each top-3 market (today and the week) gets its tag after its name;
  - in a sit-out, the week line adds "sit out until Thu 9 AM (Fed week), then trade it".
- **Boards (my call):**
  - Forex, metals and index rows get a tag next to the name, styled like `dayTag`.
  - Coin rows don't get a tag each; 200 tags would be noise. Instead, one strip at the top of the boards: "Sit out now: Fed week (dollar markets, metals, US indices, coins) until Thu 9:00 AM".
- **Chart:**
  - A chip in the Charts header, next to `#chDay`, and in the Desk header, for example "Sit out · Fed week".
  - Clicking it shows the full message and the box read.
  - It's hidden when the chart's market has nothing on.

### 7. The ticket "sure?" step

- **Where:** new orders only:
  - the Trade page ticket (`trSubmit`, which the Desk ticket also uses);
  - Quick trade (`qtPlace`);
  - the chart's long/short position tool, "Place order" (`tpGo`), which calls `cttPlace`/`mxtPlace` directly;
  - cTrader and MEXC, demo and live.
  - Every place in the app that makes a new order gets the step. The builder greps every caller of `cttPlace` and `mxtPlace` to be sure.
- **How (my call):** it reuses the existing arm step, so it feels like the rest of the app.
  - The first click sends nothing. The button reads "Sit out: place anyway?" with the reason under it: "Fed week until Thu 9:00 AM. You planned to keep risk off the table."
  - A second click within 5 seconds sends the order.
- **It's required during a sit-out or a careful window, even with the "confirm" setting off.** One arm covers both; the sit-out text wins.
- **When placed anyway**, the trade log says so, for example "Placed during a sit-out (Fed week)".
- **Never on** close, amend or cancel.

### 8. The box-and-chop read

- **Data:** 1-hour candles with highs and lows.
  - Rows now carry closes only (`c1`, 220 hourly).
  - **(my call)** Extend `c1` with `h` and `l` for the last 120 hours on forex, metals and index rows.
  - Coins get no box read, only tags.
- **The box:** the high and low of the hourly candles since the window started (the Monday open, or the CPI/NFP day's open).
  - It runs up to now during the sit-out, and up to the release for the opportunity-day read.
  - It needs 6 candles or more; before that the read says "Too early for a box."
- **Box size:** the box's height compared with the market's usual day (`adrOf`), for example "0.7 of a usual day since Monday".
- **Chop signs, on the last 12 hourly candles:**
  - **Overlap:** a candle's range covers at least half of the smaller of it and the candle before.
  - **Wicks both ways:** both wicks are at least a quarter of the candle's range.
  - **"Choppy"** means at least 8 of the 12 overlap and at least 4 have wicks both ways. Otherwise it's "drifting".
  - These numbers are starting points **(my call)**, checked in tests on made-up candles.
- **Text during the sit-out:** "Stuck in a box since Monday: 1.0850 to 1.0912, 0.7 of a usual day. Choppy: candles overlap, wicks both ways."
- **Opportunity-day read,** with the box frozen at the release, using hourly closes since the release and the live price:
  - "Broke above the box and held": the last 2 hourly closes are above the top, and the price is still above it.
  - "Broke below the box and held": the same, below the bottom.
  - "Broke out, then came back inside": at least one close outside, but the last close is inside.
  - "Still inside the box": no close outside.

### 9. Built-in schedules

- **Fed:** `FOMC_DATES` (2026–2027) is already in core.
- **ECB and BoE:** new `ECB_DATES` and `BOE_DATES` for 2026–2027 decision days.
  - The builder copies them from the banks' own published calendars (ecb.europa.eu monetary policy meetings; bankofengland.co.uk MPC dates), never from memory.
  - A year that isn't published is left out. The calendar covers it.
- **US CPI and NFP:** the calendar only. The feed covers the current week, so the release day is known from Monday.

### 10. Refresh

- **Windows** are worked out from `calAll()` plus the built-in tables on each `riskTick` (every minute) and when drawing. That's cheap.
- **Box reads** come from the scanned rows (`MACRO.rows`) when those are fresh.
  - **The problem:** `macroScan` only runs on the forex and Fundamentals pages, and after a coin scan. A day spent on Charts or the Desk can leave the rows hours old.
  - **(my call)** When the banner, the chart chip or the opportunity-day alert needs a read and the row is older than 20 minutes (or, for the opportunity-day read, older than the release), fetch 1-hour candles for just those markets (4 or fewer) through the existing candle paths. Each market is fetched at most once every 15 minutes.
  - If the fetch fails, leave the read out: "Box read not ready yet." A stale read must never be shown, above all on the opportunity-day alert.

## Testing (`t_sitout`)

1. **Windows**, on a frozen clock:
   - a Fed week in summer and in winter time: the decision at Thu 2 AM against 3 AM PHT, the week open at Mon 8 against 9 AM PHT, and the opportunity day starting Thu 8 against 9 AM PHT;
   - ECB and BoE weeks, whose opportunity day is Friday;
   - a CPI day;
   - an NFP Friday, whose opportunity day is Monday;
   - the calendar's time beats the built-in date;
   - an empty calendar still gives the Fed week.
2. **Markets:**
   - EUR/USD in a Fed + ECB week: sit-out, with Fed first and ECB second;
   - EUR/GBP and GBP/JPY in a Fed week: clear;
   - Gold, Nasdaq 100 and a coin in a Fed week: sit-out;
   - Oil: clear;
   - USD/JPY during a BoJ decision: careful.
3. **Priority:** a sit-out replaces an opportunity day.
4. **Box and chop** on made-up candles: a choppy box, a clean trend, a breakout that held, one that came back, and one still inside.
5. **UI:**
   - the banner lines and the "Coming up" line;
   - the "Today's read" line;
   - the tags on the Focus card, the boards (rows and the coin strip) and the chart chip;
   - the alerts fire once per window, with kind "Event risk";
   - the opportunity-day alert carries the box reads.
6. **Ticket**, with mocks only:
   - the first click arms, shows the sit-out reason and sends nothing;
   - the second click sends to the mock;
   - with "confirm" off, a sit-out still arms;
   - this holds in all three places: the Trade page ticket, Quick trade and the position tool;
   - close, amend and cancel are not affected.
7. **Alerts in the release hour:**
   - there is no general "Event risk" alert for the release hour;
   - an open trade at 1.5R gets one alert, not two;
   - a stale row starts a candle fetch (mocked), and the opportunity-day alert never shows a read from before the release;
   - during a Fed week, a Gold setup alert lands in the bell with "Sit out · Fed week" and is not sent to the phone (Telegram mock);
   - an EUR/GBP setup alert in the same week still goes to the phone;
   - on the opportunity day, alerts are normal again.
8. **Regression:** `t_focus`, `t_td`, `t_risk`, `t_desk`, `t_tabs`, `t_smoke`, plus whatever touches the boards and the trade ticket.

## Left to the builder

- Function names, CSS and the exact layout of the tags and the chip. Match `dayTag` and `.chday`.
- How calendar titles are matched to the Fed, ECB and BoE decisions and to CPI/NFP. Check them against `ffNorm` output.
- How a row's currencies are worked out (pair to base/quote; metals, indices and coins by name list).
- Small wording changes, as long as they stay plain-language.
