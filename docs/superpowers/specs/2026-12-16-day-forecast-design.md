# Day forecast — design

Date: 2026-12-16 · Status: written by Claude from the brainstorm notes (`2026-12-11-day-forecast-notes.md`) and the Forecast artboard,
after Jas said "do whats next … just follow previous approvals" and opted out of more questions. Lines marked **(Claude's call)**
were not discussed with Jas; everything else is from the notes or the mockup.

## Why
Jas: "adding a forecast where price could go for the day? so I would have expectation till when I hold." His habit to fix is
"not knowing when to get out". He wants a level to take some off at, and a sense of how long a day's move usually lasts.
Idea from SMB Capital: a fear gauge ÷ 16 ≈ the expected daily move in % (the gauge is a yearly figure; a year has about 256
trading days and √256 = 16).

## Goals
- On the chart: a band for today from the day open, drawn from "Now" to the right only, with one switch for all of it.
- For each market: today's levels with how often each was reached, a trust label from Jas's own history, "till when", and a
  plan for an open trade (take some off at halfway, most at the edge, a small runner past it).
- An alert when price reaches a level; a "set take-profit at the halfway line" button; the ticket can fill its take-profit
  from a level; the journal shows where each exit landed against that day's band.

## Non-goals
- No new page. **(Claude's call: the mockup is one board, but the app already has Trading day for "the day" and the Desk panel
  beside the chart; the forecast lives in both rather than in a third place.)**
- No orders placed by the forecast. The one button that changes anything (take-profit at halfway) amends the trade's TP with
  the same 2110 request the chart's TP drag sends, after a confirm. Nothing else sends anything.
- No widening on news days in this version. **(Claude's call: the notes proposed it, but a widening factor can't be tested on
  history without past news dates for every market, and an untested number is a guess. The 20-day figure already includes past
  news days. Can come later.)**
- No Telegram (Jas: "no telegram features for now"). Forecast alerts are in-app only (`noTg: true`).

## Anti-goals
- A band that looks precise but doesn't hold up on the market. Where the test says it doesn't hold up, the band isn't drawn.
- Claims in the copy that the test doesn't back. The legend says what was measured on that market ("closed inside on 7 days in 10"),
  not a textbook "2 days in 3".

## Approaches considered
1. **One shared core model, shown on the chart, in a Desk panel and on Trading day** (chosen). Pure core functions compute
   the move, levels, test and "till when" from the 1-hour history Trading day already caches (`tdHist`, ~2 years) plus the
   gauge history from FRED. The chart, the Desk panel, Trading day, the ticket chip, the alerts and the journal all read one
   result per market (`DF.by[mk]`). Cheapest to keep right: one model, many views.
2. A separate Forecast page laid out like the mockup. Same model, but a third place to look, and on the chart page the detail
   would be a page away. Rejected: the chart is where Jas decides exits.
3. Chart band only, no test. Quick, but nothing to say whether to trust it. Rejected by the notes' trust labels.

## The model (core, pure, also runs in Node)
Markets: `dfMk(sym)` = `tdMk(sym)` plus Oil (`USOIL`, `WTI`, `XTI`, `BRENT`… → "Oil") and Bitcoin (`BTC…` → "BTC").
Everything else: no forecast.

**Day open.** The trading day is the session-clock day that Trading day uses (`tdKey`, from session 8:00 = Asia open; 8 AM PHT in
New York summer time, 9 AM in winter). The day open = the open of the first 1-hour candle of that day.

**Expected move `M` (price units).**
- Gauge markets: `M = open × gauge / 16 / 100`, gauge = the latest close dated before today's open.
  Nasdaq 100 ← VXN (`VXNCLS`), S&P 500 and Dow ← VIX (`VIXCLS`) **(Claude's call: the Dow has no FRED gauge; VIX is the closest)**,
  Gold ← GVZ (`GVZCLS`), Oil ← OVX (`OVXCLS`). `VXNCLS` joins the FRED allow-lists (server.py `FRED_SERIES`, `api/fred.js`).
- All others (forex, silver, other indices, Bitcoin): `M = open × σ`, σ = the standard deviation of the last 20 days'
  close-to-close log returns on the trading-day closes (days before today only). Needs 21 closed days, else no forecast.
- A gauge market without a gauge value (FRED down, no key) falls back to its own 20 days and says so.

**Levels.** Day open; ±½M "Halfway"; ±M "Edge" (the usual day's move); ±1½M "Stretch".

**Test on Jas's history** (`dfTest`), over the last up to 500 trading days with a computable `M` for that day (using only data from
before that day; for gauge markets the gauge as it stood then). Per day, from the 1-hour candles in order:
- `inside`: the day's close is within ±M of the open.
- `touch`: the high reached +M or the low reached −M.
- `back`: after the first hour that touched an edge, a later candle of the same day came back to the halfway line on that side.
- `beyond`: the day closed past an edge it touched.
- `reach[level]`: the share of days the high reached each + level / the low each − level (shown as one number per level, the
  side's own).
Results: `n`, `insidePct`, `touchPct`, `backPct` (of touch days), `beyondPct` (of touch days), `reach` per level.

**Trust** **(Claude's call on the cut-offs)**:
- `n < 120` days → "Not tested yet" (band drawn, label says so).
- "Holds up well": `insidePct` 60–80 and `backPct` ≥ 40.
- "Mixed": `insidePct` 50–88.
- Otherwise "Not reliable here": the band is not drawn on the chart; the panel shows the numbers and why.

**Till when** (`dfTill`). From the Trading day profile (`tdProfile` bins: the usual range of each hour after session 8:00):
each session's share of a normal day's move (Asia 8–12, London 12–18, Lunch 18–19:30, Pre-NY 19:30–21:30, NY AM 21:30–24,
NY PM 0–4, by the session clock; half hours split the hour bin), the session clock time when 80% of a normal day's move is
usually done, and "day's move used so far" = today's range so far ÷ the usual day range (`prof.day`), capped at 999%.
Line: "A normal Gold day has done 80% of its move by 9:30 PM. Plan to be out or trailing by then." (time shown in today's PHT
through the session clock: `sessLbl`-style conversion, never plain PHT arithmetic).

**With your trade** (`dfPlan(levels, side, entry, stop, price)`): for a long, the levels above the entry in order; step 1
"Take some off near the halfway line" uses the first of halfway/edge/stretch that is above both the entry and the current
price, step 2 "Most of the rest near the edge" the next, step 3 "Keep a small runner only past the edge"; R multiples when the
trade has a stop. Mirror for a short. Each step carries its reach and turn-back numbers from the test.
**(Claude's call: when price is already past halfway, the plan starts at the next level rather than telling you to sell below
the market.)**

## Where it shows
**Chart (Charts page and Desk).** Drawn in `chPaintBody` beside `trChartLines`, on intraday timeframes up to 1 hour only, for
`DF.by[dfMk(sym)]` when the switch is on and the trust isn't "Not reliable here":
- shading between the edges from the "Now" x (the last candle) to the right edge;
- edges solid, halfway dashed, stretch dotted, each from Now to the right, with a small label at the right end
  ("Edge +1", "Halfway", "Stretch");
- the day-open line dotted from the day's first candle to the right edge **(Claude's call on the open question: from where it
  applies, not the whole chart)**.
A "Forecast" switch in the chart header (`#chFc`, beside the Trading day chip) turns lines, band, labels and the day-open line
on or off together; saved per device (`finder-df`, `on`, default on).

**Desk panel "Day forecast"** (`DK_PANELS` gains `["fc", "Day forecast"]`, follows the chart's market): the mockup's right
column for that market: source line, today's levels table (level, price, from now, reached), how it held up (four numbers and
the trust label), with your trade (plan + "Tell me when price reaches a level" + "Set take-profit at the halfway line"),
till when (session bar + 80% line + used so far).

**Trading day page.** A "Day forecast" section under "Your markets today": the mockup's markets table (market, forecast from,
move ±%, where price is in the band, trust) for the Trading day markets plus Bitcoin when it's on the watchlist; clicking a row
selects it (`TD_SEL`) and shows the same detail card as the Desk panel. This is how phones see it.

**Ticket.** One line under Take profit when the ticket's market has a forecast: "Forecast: halfway 2,412.5 · edge 2,431.0";
clicking a price fills the take-profit field (nothing is sent).

**Alerts.** "Tell me when price reaches a level" is per market (`finder-df` `alert: {mk: true}`), default off. `dfTick` (every
minute and on live ticks the chart already receives) checks the market's last price against today's levels; a level crossed
for the first time today → `ncAdd({ kind: "Forecast", noTg: true, … })` "Gold reached the halfway line (2,412.5)" with the
test's next-step number ("reached the edge on 31% of days"). Once per level per day (`finder-df` `seen`). New bell kind
"Forecast" in `NC_KINDS` (notification settings pick it up).

**Journal.** On one trade's page (`renderJnTrade`), a line "Exit vs the day's band: before halfway / between halfway and the
edge / past the edge / past the stretch", from that trade's day band computed by the same core (`dfBandFor`), when the
history covers that day. **(Claude's call: one line, no new stats tab; the habit read can come later once there are trades.)**

## Data and loading
- 1-hour history: `tdHist(sym)` (already cached as `td|sym`). Today's candles: the same history topped up (it refetches when
  over 2 h old) plus 15m for the live range (as Trading day does).
- Gauges: `dfGauge(id)` fetches `/proxy/fred/series/observations?series_id=…&limit=600` (about 2½ years), cached 6 h in
  memory and in `finder-cache` (`kl` store key `df|<id>`), shared with nothing else.
- `DF` state: `{ by: { mk: result }, at, busy, err }`. `dfLoad(sym)` loads one market on demand (chart market change, Desk
  panel open); `tdLoadRun` also computes `df` for each Trading day market from the candles it already holds. Recomputed at
  each 15-minute close while the chart or panel is visible (the band's levels only change at the day open; the test once a day).

## Copy (plain, sentence case)
- Source: "From GVZ (the gold fear gauge) at 18.4 last night: 18.4 ÷ 16 ≈ ±1.15% today, from the day open at 2,398.2."
- Own history: "No fear gauge for EUR/USD: the band comes from its own last 20 days, about ±0.43% today, from the day open at 1.0841."
- Legend: "Usual day's move (closed inside on 7 days in 10 here)", "Halfway", "Stretch (1½ times)", "Day open".
- Trust help: "Tested on the last N days of your broker's candles."
- Not reliable: "The band didn't hold up on Bitcoin (closed inside on 4 days in 10), so it isn't drawn."

## Constraints
- Core is DOM-free and runs in Node; session times through the session clock (`tdKey`, `tdStart`, `tdBin`).
- No new network hosts. FRED via the existing relay; the allow-list gains `VXNCLS` only.
- Tests: `t_dayfc` (Playwright with mocks: chart band drawn and switch, panel, Trading day section, ticket chip, alert once,
  TP button sends one 2110 after the confirm, journal line) and core cases checked in the same suite with known synthetic
  candles (a day that stays inside, a touch-and-back day, a close-beyond day, the trust cut-offs, the 80% time across a DST
  change).

## Left to the builder
Colours from the existing chart palette (edges blue `#5b8cff`, halfway grey, stretch amber, as in the mockup); exact layout of
the panel inside the 240–600 px Desk width; the test's hour-order rule when one candle touches both an edge and halfway
(count it as touch, not back).
