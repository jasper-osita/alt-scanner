# Trading journal, with a login for your trading — design

Date: 2026-12-11 · Status: approved by Jas · Mockups: the "Trading journal" row of the design canvas
"The Finder chart-first layouts" (artboards Journal, Journal-trade, Journal-guard, Journal-day).

## Why

Jas wants The Finder to be his daily platform, and his results suffer from habits he named himself:

1. Overrisking
2. Having too many positions at a time
3. Not knowing when to get out
4. Not journaling and not reviewing
5. "I feel like gambling rather than trading by not focusing or diving deeper in being a trader"
6. Entering on sessions he's not supposed to
7. Risking more than 2% on a pair

He wants "insights and analysis and capture bad patterns and good patterns that impact performance like tradezella and
edgewonk style", and it "should tell during not just afterwards". So the app warns him at the order and keeps score afterwards.

He also wants all of it kept to himself: "the journal and the trades the account view is only accessible when I login so if
other people access the link, they would not see my trading accounts and trade history."

## What Jas decided

- **Login:** a passphrase login checked by the server, using his existing `FINDER_PASS` (option 1 of three).
- **Kept behind the login:**
  - the Trade page, the account picker, Positions, Orders and History;
  - Quick trade Sell/Buy and the journal;
  - connecting cTrader, borrowing the keeper login and the MEXC keys.
- **Journal storage:** his private Vercel store, behind the same passphrase, so it follows him across devices.
- **Log out** wipes the cTrader login, the MEXC keys and the trade and journal data from that browser.
- **Rules asked at the order:**
  - more than 2% risk on one pair, counting the open trades on that pair together;
  - more than 2 trades open at once;
  - an entry outside Asia and London.
  - The journal shows how often he clicked through and what it cost.
- **Trade review:**
  - a trade line from entry to exit;
  - a main chart on 15m, with buttons for 5m/15m/1H/4H/Daily;
  - "Other timeframes": three small snapshots, 1H, 4H and Daily by default, each with its own buttons;
  - "How far it ran": a line up to the best price and down to the worst during the trade. It is a toggle, and always on
    when a trade opens.
- **Notes:** a short daily journal (Before you trade, After you trade), mostly taps with three one-line boxes. Each trade
  gets "Why you took it", "Next time, I'll", mistakes, how you felt, a 1–5 rating and an optional note. "Not too much but
  enough to help me be consistent and have better analysis."
- **Reminders:** off by default. A setting turns each one (Before, After) on at a time he picks.

## Goals

- A stranger opening the site on any device sees no account, position, order, trade, balance or journal entry. They can't
  connect to his cTrader or MEXC through it.
- At the order, before it is sent, he is asked once more when an order breaks one of his rules, with each broken rule in
  plain words.
- Afterwards, the journal shows which habits cost him and which work, in R and in money. Most of it comes from data the app
  already has, so he has little to type.
- One trade can be reviewed on the chart: entry to exit, how far it ran each way, the other timeframes, and his notes.
- A daily habit of about 5 minutes: plan before, review after, and a "one thing to fix" carried to the next day.
- Works the same on the Vercel site, the Mac app (localhost:8787) and his phone.

## Non-goals

- No blocking: every rule asks once more and then lets him place the order. He decided "sure?" steps, not hard stops.
- No AI analysis. The reads are counts and averages with plain sentences.
- No import from other journals or brokers beyond what The Finder already reads (cTrader deals, MEXC position history).
- Market data is not hidden. Boards, charts, the calendar, Fundamentals and so on stay public.
- No backtesting or scorecards (removed on purpose in Nov 2026). The journal reads his real trades only.

## Anti-goals (a failure even if it technically works)

- Anything that lets an order fail or slow down because the journal, the store or the login check is down. Gates never throw.
- A login that can be skipped by editing localStorage to reach the journal data or the shared cTrader login. Hiding the UI on
  the device is not enough: the server must refuse without a valid login.
- A journal that needs long typing to be useful. If a field can be a tap or worked out from data, it is.
- Numbers that mislead. When something is unknown, such as the stop of a trade opened while the app was shut, the journal
  says so and leaves it out of the averages. It never guesses.
- Secrets in code, commits or chat (CLAUDE.md rule). `FINDER_PASS` stays a Vercel env var. Session tokens are not logged.

## Constraints

- Everything is in `index.html`. Its scripts are core (DOM-free, also run by `cloud/watch.mjs` in Node), UI, charts, extras,
  trade, tabs, desk and focus. New core code stays DOM-free.
- Session times go through the session clock (`sessD`, `tdKey`, `sessLbl`), never plain PHT. From November to March the
  sessions land 1 hour later in PHT.
- Server side means Vercel functions in `api/` and the existing private Blob store (or Upstash Redis, as `api/ct-keeper.js`
  already supports). The Mac app has no store of its own: it calls the Vercel site, as the keeper dialog already does
  (`KP_SITE`, CORS already allows localhost:8787).
- Tests are Playwright plus mocks (`tests/mock.py`), with no network and no real orders.
- UI copy is plain language in sentence case, with no jargon without a hint.

## Approaches considered

**Login (Jas picked 1):**
1. **Server-checked passphrase (`FINDER_PASS`), 30-day device session. Picked.** It protects the journal data and the
   shared login on the server, and it hides the trading UI on the device. It reuses the passphrase and store he already set up.
2. A device PIN only. Quick, but it protects nothing on the server: anyone with the keeper passphrase or the journal URL
   gets in.
3. Password-protect the whole site (Vercel Deployment Protection). Too wide: it hides the market pages he's happy to share,
   and it fights the Mac app and the service worker.

**Journal storage (Jas picked 1):**
1. **The private Vercel store behind the login. Picked.** It follows him across devices, and nothing is readable without
   the passphrase.
2. The existing GitHub gist sync. It already syncs settings, but it sits outside the login, with a different token. It
   would put trade history in GitHub.
3. This browser only. It doesn't follow him to his phone, and it's lost if site data is cleared.

**Trade review charts (my call, see "Left to the builder"):** a small read-only chart drawer for the journal, not the full
Charts engine. The engine is built around the Charts page's panes. Four read-only pictures with lines and markers are
simpler and safer as their own drawer. "Open on the chart" hands the trade to the real chart (`twShow`/`chTradeMarks`).

## The design

### 1. The login

**Server: a new function `api/journal.js`.**
- `POST {action: "login", pass}`:
  - checks the passphrase the way `api/ct-keeper.js` does: same attempt counter and limits, `samePass`, origin check;
  - returns a session token valid for 30 days.
- The token is signed by the server, an HMAC-SHA256 over `{iat, exp, gen}`. The signing key comes from `FINDER_PASS` and a
  fixed label, so changing `FINDER_PASS` logs every device out.
- `gen` is a number kept in the store. "Log out all devices" adds 1 to it, which ends every token issued before.
- Every other journal action needs a valid, unexpired token whose `gen` matches. A wrong or old token gets 401, and the app
  then shows the login again.

**Keeper (`api/ct-keeper.js`):**
- The `get` and `seed` actions also accept the session token in place of the passphrase. A device then no longer stores the
  passphrase itself; today `finder-keeper` keeps it in localStorage.
- `forget` still requires the passphrase.
- The change is small and must not touch renewal.

**App:**
- localStorage key `finder-auth`: `{token, exp}`.
- `authOn()` is true when a token exists and hasn't expired. The server is the real check; a token is only trusted after
  the server accepts it.
- On start, a logged-in device checks its token once with `POST {action: "check"}`:
  - on 401 it logs out, as described below;
  - if the server can't be reached, it stays logged in. Being offline must not wipe a session.

**Logged out, the device hides or turns off:**
- the Trade page (nav and tabs), the Trade watch under the charts and the chart account chip/picker;
- Quick trade Sell/Buy and the position tool's order buttons;
- the order ticket beside the chart (desk panel), the journal pages and the Trading day "protect your trade" lines;
- the risk and sit-out alerts about open trades (`riskTick`, `sitTick` checks of real positions);
- the Connect cTrader dialog, keeper join/share and MEXC key settings.

These show a "Log in" button instead, in the top bar and in place of each hidden page (mockup Journal-guard, right side).

**What a logged-out device can't do:** without a token it has no cTrader login, no keeper access and no MEXC keys. That means:
- no account data;
- no forex, metals or indices prices either, because those come from the cTrader feed.

Crypto boards, the calendar, Fundamentals and the other market pages work as now. The boards that need cTrader prices show
"Log in to see forex, metals and indices".

**Log in:**
- A dialog asks for the passphrase, with "Keep this device logged in for 30 days" ticked by default. Unticked, the token
  is kept only for this tab session (sessionStorage).
- After logging in, the device joins the shared cTrader login through the keeper with the token. MEXC keys still have to
  be typed on each device: they stay on that device, as today.

**Log out** (top bar menu) clears from this browser:
- `finder-auth`, the cTrader config (`CT_KEY` and the OAuth leftovers `CT_OAUTH`/`CT_AUTO`), `finder-keeper` and the
  MEXC key (`MXT_KEY`);
- the trade log, trade history and journal caches, and the IndexedDB journal cache.

It also closes both cTrader sockets and reloads the page. "Log out all devices" also adds 1 to `gen` first.

**Phones:** the same login, in the More sheet and the top bar.

### 2. What the journal keeps (server)

Store layout under `journal/` in the same Blob store as the keeper, with Redis keys of the same names if that's the store:

- `journal/settings.json`:
  - rules: `{pairRisk: 2, maxOpen: 2, sessions: ["Asia", "London"], sitOut: true}`;
  - reminders: `{before: {on: false, at: "07:45"}, after: {on: false, at: "18:30"}}`.
- `journal/trades-YYYY-MM.json`: one file per month of the close (or of the open, for trades still open). It is a map from
  trade id (`venue:account:positionId`) to its record.
- `journal/days-YYYY-MM.json`: a map from day (`tdKey`) to the daily journal.
- `journal/open.json`: what the app saw about positions still open, such as the first stop and the risk at entry, keyed by
  trade id. It is moved into the trade's record at close.

**Writes:**
- read-modify-write with the ETag conditional write that `api/ct-keeper.js` uses (`change`), field by field, so two devices
  saving different fields don't overwrite each other;
- the newest edit of the same field wins.

**API:** `POST` actions `check`, `logoutAll`, `get` (`{months: [...]}` → settings, trades, days), `putTrade` (`{id, fields}`),
`putDay` (`{day, fields}`), `putSettings`, `putOpen`.

**App:**
- keeps a cache in IndexedDB (`finder-cache`) for fast opening and offline reading, and queues writes made while offline;
- the newest change of a field wins on reconnect.

### 3. A trade record

Filled in by the app:
- `id, venue, live (true/false), acctLogin, sym, name, dir, opened, closed, entry, exit, lots|contracts, net, ccy`.
- `stop` and `stopSrc`:
  - `"placed"` from `cttPlace`/`mxtPlace`/`qtPlace`;
  - `"seen"` the first time the app saw the open position with a stop;
  - `"typed"` when Jas fills it in on the trade page.
- `stopMoved`: the stop was widened later. It suggests the "Moved my stop" mistake; it doesn't add it on its own.
- `riskMoney`, `riskPct` (`riskMoney` ÷ balance at entry), `pairRiskPct` (this trade plus the other open trades on the same
  symbol at entry), `R` (net ÷ `riskMoney`).
  - The balance at entry is the account balance when seen, or else the deal's balance after close minus its net.
- `session`: the session-clock name at entry (Asia, London, London lunch, Pre-NY, NY AM, NY PM).
- `openAtEntry`: the number of trades already open, the same venue and account type, when it opened.
- `setup`: the scanner model at entry, if the market had an NBB or V-Trade hit on the boards in the 2 hours before entry
  (from `detectModels` rows, as Scanner hits uses). It holds the name and grade, or `null` = "No scanner setup".
- `aots`: whether 20/50/100 were stacked in the trade's direction on 15m at entry.
- `news`: the `sitFor` state at entry (sit / careful / none) and the window's name.
- `focus`: whether the market was in that week's Focus top groups or the daily top 3.
- `best`/`worst`: the highest and lowest price during the trade, with their times and R (`mfeR`, `maeR`). They are worked
  out once after close, from 1m candles (5m for trades longer than 3 days).
- `kept`: R ÷ `mfeR` (exit efficiency), only when `mfeR` > 0.
- `askedOnce`: the rules broken at the order and whether he placed anyway, from section 5.

Filled in by Jas (all optional):
- `why` and `next` (one line each), `mistakes` (tags), `moods` (tags), `stars` (1–5), `notes`.
- Mistake tags: Closed too early, Moved my stop, Chased the entry, Too big, Revenge trade.
- Mood tags: Calm, Confident, Nervous, Bored, Frustrated.

**Unknown stop:** a trade opened and closed while The Finder was shut has no stop. Then:
- `R`, `riskPct` and plan score stay blank and are left out of R averages;
- the trade page asks "What was your stop?" in one field;
- the money result still counts.

**Plan score (0–100):** the share of the six checks passed, rounded:
1. a scanner setup;
2. entered in an allowed session;
3. risk on that pair ≤ the limit;
4. trades open ≤ the limit, counting this one;
5. a stop set from the start (`stopSrc` "placed" or "seen" within 1 minute of opening);
6. not in a sit-out or careful window.

A check that can't be known is left out of the share, and the page says "score from 5 checks".

### 4. Seeing trades as they happen

- When logged in, the app watches open positions as it does now (`CTT.positions`, `MXT.positions`). For each new position
  it writes `journal/open.json` with the first stop, risk, balance, session, setup, AOTS, news, focus and open count.
- On close, history loading (`twLoadHist`, or a lighter check every minute while the app is open) moves that into the
  month's record and queues the best/worst calculation.
- When the app opens, it reads the cTrader deals and MEXC history since the last journal sync (up to 90 days the first time)
  and adds any trades the journal doesn't have yet.
- Demo and live are both kept, marked by `live`. The journal defaults to Live, with a Live/Demo switch.

### 5. At the order: your rules ask once more

`ruleGate(sym, order)` sits in the trade script next to `sitGate` and is shaped the same way: it never throws, and returns
`null` or `{rules: [{k, text}], ask, note}`. It runs wherever `sitGate` runs today:
- the ticket and Quick trade;
- the position tool;
- the desk ticket.

Its sit-out answer stays as one of the rules. The order is asked about once more (even with confirm off), listing every
broken rule (mockup Journal-guard, left):

- **Risk on one pair:**
  - this order's risk % (from its stop and size: `trSizeCalc`'s risk, or worked out from lots and stop) plus the open
    trades on the same symbol and account;
  - over `pairRisk` → "Over your 2% limit on EUR/USD: 1.5% here + 1.1% open = 2.6%".
  - An open trade on that pair with no stop → "EUR/USD already has a trade with no stop, so its risk is unknown."
  - An order with no stop → "No stop on this order."
- **Trades open:** real open trades ≥ `maxOpen`, counted as in "Calls made after the builder check" → "2 trades already open
  (your limit is 2)".
- **Session:** the session clock now is not in `sessions` → "Outside Asia and London (now: Pre-NY)".
- **News:** `sitGate` as today.

The button reads "Sell anyway: 3 rules broken". Cancel keeps the order. Either way, the result is kept for the journal:
- placed anyway → it goes on the trade's `askedOnce` when the position appears;
- cancelled → it is counted as an avoided break, kept in `journal/open.json` under `cancelled` with the day and rules.

Close, amend and cancel are never asked. Logged out, there is no trading UI to ask in.

**Your rules** can be edited on the journal page: risk per pair %, trades open, allowed sessions (session names on the
session clock) and the news sit-out on/off.

### 6. Journal pages

These are new pages in the router (`PAGES`, `goPage`, tabs), under "MY TRADING" and in the Home rail, hidden when logged out:

**Journal (`journal`, mockup Journal):**
- the logged-in chip and Log out;
- the range (Week, Month, 3 months, All) and Live/Demo;
- six tiles: net result in R (and money), win rate, average win/loss in R, per trade in R, average plan score, and the
  biggest risk on one pair;
- an equity curve in R: all trades against plan-only trades (plan score 100);
- the month calendar: each day's R, with weekends and holidays greyed, the review streak, and "Review today" (to the
  daily journal);
- **What's costing you** and **What's working** (section 7);
- **Break it down**: a table split by Session, Setup, Market, Day of week, Risk band (under 1%, 1–2%, over 2%), Open trades
  at entry (1, 2, 3+), and How you felt (moods from the trade and the day). Columns: trades, win rate, average R, total R;
- the Trades list: date, market, side, R, plan score, flags. A row opens its trade.

**One trade (`journal/<id>`, mockup Journal-trade):**
- header: market, side, R, plan score, date and times (PHT), venue/account, and previous/next;
- main chart on 15m with buttons for 5m, 15m, 1H, 4H and Daily. It shows:
  - candles, the in-trade shading and the stop line;
  - the dashed trade line from the entry dot (blue) to the exit dot (green or red by result), with labels;
- "How far it ran" toggle, on every time a trade opens:
  - a gold line from the entry price up to the best price at the candle where it happened, and a red line down to the worst;
  - dotted levels at the entry, best and worst;
  - labels with price, R and time;
- "Other timeframes": three small charts, 1H, 4H and Daily by default, each with its own buttons. Each shows the same
  trade line, dots and "How far it ran" lines, with a one-line read under it. The read is a factual sentence from the
  candles: the 20/50/100 stack state, whether entry was near the day's high/low, and the trend of the last 20 candles. The
  last pick is remembered per device;
- "Open on the chart" → the Charts page with the trade marked (`twShow`);
- **How you got out:** best it got, worst it got, you kept (% of the best, against your average), and one sentence. For
  example: "Price reached 2.8R and pulled back 1.2R before you closed; a partial close at 2R would have kept 2.2R."
  - The partial-close sentence is only shown when the best was at least 2R;
- **Logged for you:** setup, session, risk, size, trades open at entry, moving averages, news and time held;
- **Plan check:** the six checks with ✓ or ✕;
- **Your notes on this trade:** Why you took it, Next time I'll, mistakes, how you felt, rating, and anything else.
  Each saves on change.

**Daily journal (`journal/day`, mockup Journal-day):**
- At the top: the "one thing to fix" written the day before.
- **Before you trade:**
  - how you are (Rested, Tired, Calm, Stressed, Rushed, Bored);
  - markets you'll watch, pre-ticked from Focus this week, plus Add;
  - today's news (the sit-out and careful windows for the day);
  - your plan in one line;
  - your rules, and "I've read my rules for today".
- **After you trade:**
  - the day's trades, R, plan score and times asked once more, all filled in;
  - stuck to the plan (Yes/Mostly/No);
  - did yesterday's one thing (Yes/Partly/No);
  - what went well (one line);
  - one thing to fix tomorrow (one line);
  - rate how well you traded, 1–5.
- **Reminders:** two switches with times, off by default (section 8).
- **What your notes are telling you:** up to four sentences from section 7's note reads.

**Which day the boxes belong to:**
- The After box belongs to the current trading day (`tdKey(now)`; 3 AM PHT is still yesterday).
- The Before box belongs to the next trading day from 4 hours before its Asia open, so filling it at 7:45 AM counts for
  today.
- Days with no trades still take a daily journal, and they don't break the streak.
- The streak counts trading days with After done, skipping weekends and the days the holiday list marks closed.

### 7. Reading the habits

Each read is computed over the selected range and venue, only when there are enough trades (at least 5 in the group). The
result is shown in R, plus money where it helps. Below 5, the row says "not enough trades yet".

**What's costing you:**

| Habit | How it's read | Shown as |
|---|---|---|
| Overrisking / over 2% on a pair (1, 7) | trades with `pairRiskPct` > limit | count, their total R and money against the same trades sized at the limit |
| Too many positions (2) | trades opened with `openAtEntry` ≥ limit | count, average R against the rest |
| Not knowing when to get out (3) | `kept` average; trades that reached ≥ 2R and closed under 1R; trades that hit −1R after being ≥ +1R | average kept %, R given back |
| Not journaling (4) | % of trades with notes; days with Before/After done | %, streak |
| Gambling, not trading (5) | trades without a scanner setup; trades on markets outside that day's watched markets; a trade within 30 min of a loss | count, average R against setup trades |
| Wrong sessions (6) | trades outside allowed sessions | count, average R against allowed |
| Clicked through | trades placed after "asked once more", and orders cancelled at that step | count, R of the placed ones, plus a "cancelled N times" line |

Rows are sorted by R cost. Each row opens its trades in the Trades list.

**What's working:** the best splits from Break it down with at least 5 trades and average R above the overall. For example:
"London, A-grade NBB: +0.9R average on 11 trades". Plus the plan-only result against all.

**Note reads (daily journal):**
- average R and rule breaks by morning mood (Rested and Calm against Tired, Rushed and Stressed);
- plan score on days with a plan written against without;
- whether "one thing to fix" was done (count of Yes);
- the most common mistake tag and its R.

Each is shown only with enough days (at least 5 on each side), as one plain sentence.

### 8. Reminders

- They are stored in `journal/settings.json`, so they follow him across devices.
- Each is off until switched on, at a time he picks.
- The time is a plain Philippine clock time (PHT, read with the existing PHT helpers whatever the device's time zone). It
  doesn't follow the session clock.
- While the app is open on a logged-in device and that day's box isn't done, a bell alert fires at the time: new
  notification kind "Journal", with Telegram if he turns its Phone column on. The alert opens the daily journal.
- It fires once a day per reminder, across tabs.

### 9. Tests

**Node:** `api/journal.js` with a fake Blob store (the keeper's test hook pattern):
- login right and wrong, rate limit, token expiry, `gen` bump;
- field-wise writes from two devices with a conflict;
- `putTrade` merging;
- keeper `get` with a token.

**Playwright:** `t_journal`, with mocks for `/api/journal` and the keeper:
- logged out: Trade page, Trade watch, account chip, Sell/Buy, desk ticket and journal are absent, and "Log in" is shown;
- log in, then they appear; log out, then the stored keys listed in section 1 are gone;
- `ruleGate`: an order over the pair limit, with 2 open, outside Asia and London, asks once with the three lines. It places
  through the mock (never a real order). It is recorded as placed-anyway; cancel is recorded as avoided;
- a trade record built from mocked deals and positions: stop seen, `R`, `pairRiskPct`, session (summer and winter dates),
  plan score; an unknown stop leaves R blank;
- best/worst from mocked 1m candles; "How far it ran" toggle on by default and off on click;
- the daily journal's day rule at 7:45 AM and at 3 AM PHT; the streak skipping a weekend;
- the habit reads on a synthetic set of trades with known answers (like `t_pair`).

**Existing suites** to re-run: `t_smoke`, `t_charts`, `t_keeper`, `t_keeper_ui`, `t_sitout`, `t_desk`, `t_tabs`, `t_nc`,
`t_ncset`, `t_td`, `t_dst`.

## Approved as written (2026-12-11)

Jas approved the doc without choosing on two open questions, so they stay as the doc already reads:

- **Accounts:** only the cTrader account The Finder is connected to, plus MEXC. Trades placed elsewhere arrive from history
  without a stop, and Jas types the stop on the trade page. Reading every cTrader account in the background is a possible
  later addition.
- **2% basis:** the real account balance (section 3 `riskPct`), not a typed Manual account size.

## Calls made after the builder check (mine; Jas can overrule)

- **Counting trades open:** the gate, `openAtEntry` and plan check 4 all count the same thing:
  - every real open trade across cTrader live accounts and MEXC together;
  - demo trades count only against other demo trades.

  His habit is too many positions in total, not per venue.
- **Scanner setup when no scan was running:** `setup` is read on the device that sees the trade first:
  - at the order, for orders placed through The Finder;
  - or when the position first appears.

  It needs a scan of that market under 2 hours old on that device. Without one, `setup` is "unknown": plan check 1 is left
  out of the score (section 3's rule) and the trade stays out of the "no scanner setup" row. There is no server log of hits.
- **Risk of open trades in the pair rule:** the risk they still carry now: current stop distance × size. A trade with its
  stop at breakeven or better adds 0%. A trade with no stop is "unknown" and is itself named in the warning.
- **Store writes:** the design must fit the Vercel Hobby Blob limits as well as Pro. That means:
  - notes and daily-journal edits are debounced and sent in batches (at most one write per 5 s per record, and on leaving
    the page);
  - `putOpen` only when a new position appears or its stop first appears or widens;
  - the close check reads only;
  - "cancelled at the ask" is batched into the next write;
  - requests that carry a valid token skip the attempt counters, which only run on login and passphrase actions.

  If Upstash Redis is connected, it is used instead, as the keeper already does. The target is under 50 writes on a busy
  trading day.
- **Lost device:** the threat Jas named is a stranger with the link, and the design covers it. For a lost logged-in device:
  - "Log out all devices" takes effect when that device next reaches the server. A logged-in device re-checks its token on
    start and every hour while open; this is a read only.
  - For full safety the cTrader access itself can be cut from cTrader's own settings (revoke the app). The journal settings
    say so next to "Log out all devices".
  - The keeper's renewal stays untouched.

## Left to the builder

- Splitting the work into steps, and code layout: whether the journal gets its own `<script id="journal">`, and how
  `api/journal.js` and the keeper share the store and pass-check code (a shared helper file is fine). Keep the keeper's
  renewal untouched.
- The trade-review chart drawer: canvas or SVG, and how many candles to show either side of the trade (at least 30 before
  and 15 after, scaled per timeframe). Candle source: cTrader `ctKlines`, the crypto klines for MEXC.
- Exact copy, layout and spacing, following the mockups.
- How the minute-by-minute close check is scheduled, without adding a second history load when Trade watch already loads one.
- The IndexedDB cache shape and the offline write queue.
- Where "Log out all devices" lives (top bar menu or journal settings).
- CLAUDE.md notes for the new names, and the version bump.
