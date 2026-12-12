# Challenge guard: automatic closes for prop firm challenges — design

Status: updated with Jas's answers, for approval. Mockup: Design canvas, board "Challenge guard"
(https://claude.ai/artifact/CzLyyYsAivYdgtDQdWykv8).

## Why

Jas trades prop firm challenges by hand. He wanted to close at +10% and missed it: the account closed at +9.8%, so he had
to take another trade just to meet the target, which put the pass at risk again. The same thing can happen on the loss
side: a daily or max loss limit missed by a few dollars fails the challenge.

He wants the app to close everything at the $ or % he set, at once, for any challenge he takes (forex, CFDs, and
futures-style rules such as a trailing drawdown), with the settings adjusted per challenge.

## What Jas decided

- **Customisable per challenge**, with presets per firm. Alpha Capital must be one of them. Picking a firm, program and phase
  fills in the rules, and every number stays editable ("show the rules as well, adjusting to the challenge taken").
- **Venues: cTrader and MEXC only.** Futures platforms (Rithmic, Tradovate, NinjaTrader, TopstepX) are out, but the rules
  must support futures-style limits, e.g. trailing drawdown.
- **No cTrader robot.** He didn't want a robot that must be restarted every 7 days (cTrader stops cloud robots on demo
  accounts after 7 days) or re-downloaded when rules change.
- **No paid hosting.** The always-on part runs on his Mac at home, inside the existing local app (`server.py`), which
  already runs all the time and updates itself from GitHub.
- **It doesn't need to be told he is away.** The guard in The Finder and the one on the Mac both watch all the time;
  whichever sees a limit first closes, the other finds nothing left to do.
- **No Telegram for now.** Every guard alert is in the app only (bell, banner, sound). No phone messages, and no Telegram
  token on the Mac.
- **Target reached before the minimum trading days:** allow tiny trades (0.01 lots) that exit fast, to count the days left.
- **Free Upstash Redis** holds the store, so the Mac can check in every 30 seconds.
- **He is on Alpha Capital, Alpha Pro, now**, so its presets come first and Alpha Pro is the default.
- **The target closes immediately**: the moment equity reaches it, with no waiting or double-checking on that side.
- **Best day 40% only for on-demand payouts.** A funded account has a payout type (On-demand / Bi-weekly); the rule is
  only there for on-demand.
- **Build order:** after journal Tasks 1–4 (server login, log in/out, hiding trading when logged out), then the rest of the
  journal.

## Goals

1. The moment equity reaches the profit target, every open trade on that account closes at once (all close requests sent
   together, within about half a second of the price tick that got there),
   pending orders are cancelled, and new orders are blocked until Jas starts the next phase (or, if trading days are still
   needed, limited to tiny day-counting trades: §3).
2. The same for the daily loss limit (blocked until the day resets) and the max loss limit (blocked until he unblocks it).
3. It keeps working with The Finder closed, the phone locked or the laptop asleep, as long as the Mac at home is on.
4. Rules come from a firm preset or are typed in, for each challenge, and both guards use the same saved rules.
5. Jas can see at a glance how far each limit is, in money, and gets a heads-up at 80% of the way.
6. An in-app alert (bell, banner, sound) when a limit closes the account, and a clear "Mac guard quiet since …" in The
   Finder when the Mac stops checking in.

## Non-goals

- Futures platforms, other brokers, MetaTrader.
- Phone or Telegram alerts (maybe later).
- Taking trades or managing exits trade by trade (trailing stops, partials). The guard only closes all and blocks.
- Guaranteeing the firm's own numbers: the firm's server is the judge. The guard closes a buffer early (loss side) or late
  (target side) to allow for slippage, and says so.
- A cloud or paid always-on host. The design leaves room to move the Mac guard to a free cloud computer later; not now.

## Anti-goals (a failure even if it technically works)

- Closing trades when no limit was hit (a wrong equity read, stale prices, a reconnect glitch). A false close on a challenge
  can cost as much as a missed one.
- Opening a trade, ever. Neither guard places an order other than a close or a cancel.
- Silently not watching. If a guard can't see the account (logged out, socket down, Mac asleep), Jas must be able to see
  that the moment it opens The Finder on any device.
- Blocking or closing the wrong account: a rule belongs to one account (cTrader account id), never "the current account".
- Breaking his rule on secrets: no cTrader or Telegram token in code, commits or chat; the cTrader login is never written
  to disk on the Mac.

## Constraints

- `index.html` single file, scripts in order; the guard's DOM-free rule math goes in core (`<script id="core">`), so the
  Mac guard can run the exact same code (core already runs in Node for `cloud/watch.mjs`).
- The Mac has `python3` (the installer requires it). Node is not guaranteed on the Mac.
- `server.py` serves only 127.0.0.1 and restarts itself when `server.py` changes on pull.
- cTrader Open API over WebSocket JSON, `wss://{demo|live}.ctraderapi.com:5036`, as The Finder uses
  (`CT_HOST`, `cttConnect`): trader info 2121, unrealized P&L 2187, close 2111, cancel 2108, reconcile 2124.
- One cTrader login (cTID) covers all his challenge accounts; the trading socket authorises each account (2102) and can watch
  several at once.
- The shared cTrader login lives in the keeper (`api/ct-keeper.js`); with the journal login, devices borrow it with the
  session token (journal design §1).
- The session clock for days and resets: a firm's reset is in its own time zone, not the session clock; convert with IANA
  zones (DST included), never by fixed offsets.
- Tests: Playwright + `tests/mock.py`, no network, never real orders.

## Approaches considered

1. **The Finder only.** Nothing extra, but it guards only while The Finder is open and awake. Doesn't cover him being away.
2. **The Finder + a cTrader cloud robot (cBot).** Most reliable host and free, but cloud robots have no internet (rules
   baked in, re-download on change), and on demo accounts cTrader stops them after 7 days. Rejected by Jas.
3. **The Finder + a guard on our own always-on server.** Paid hosting, or a free cloud computer with a sign-up. Rejected
   for cost (no paid hosting); kept as a later move for the Mac guard.
4. **The Finder + a guard on the Mac at home (chosen).** Free, uses the local app that already runs all the time and
   updates itself. Works only while the Mac is on and online; The Finder shows when the Mac went quiet.

## The design

### 1. A challenge (the settings)

Stored per challenge in the journal store (`journal/guard.json`, same store and same conditional writes as the journal).
The store is free Upstash Redis (Jas approved): connect it before the journal build starts. The keeper already prefers Redis
when it's connected, so the keeper, the journal and the guard all live there; the cTrader login is seeded into it once.

- `id`, `name` (e.g. "Alpha Capital 100k · Alpha Pro 8%"), `venue` ("ct" | "mexc"), `acctId` (cTrader `ctidTraderAccountId`;
  MEXC: "mexc"), `acctLogin` (shown), `on` (guarding or paused).
- `firm`, `program`, `phase` (1, 2, … or "funded"), `payout` ("onDemand" | "biWeekly", funded only), `presetChecked`
  (date the preset numbers were checked).
- `start` (starting balance), `unit` ("%" | "$"; the stored values are always money, the unit is only how they're shown).
- `target`: money, or `null` (funded / no target).
- `daily`: `{pct, amount, pctOf: "dayStart" | "start", basis: "balance" | "equity" | "higher", reset: "HH:MM", tz: IANA zone}`.
- `max`: `{amount, type: "static" | "trailEod" | "trailBalance" | "trailLive", lockAtStart: bool}`.
- `targetCushion` (default 0.02% of start, can be 0): the target trigger is `start + target + targetCushion`, so the fills
  land at or above the target after the half second it takes to close.
- `lossBuffer` (default 0.05% of start): losses close at limit + buffer, before the firm's line.
- `friClose`: `{on, at: "HH:MM" PHT}` (close all before the weekend; Friday night US = Saturday morning PHT).
- `onHit`: `{cancelPending: true, block: true, bell: true}` (closing all is always on).
- `early`: what happens when the target comes before the minimum days: `{lots: 0.01, holdSec: 300}` (§3; over 2 minutes
  because of Alpha's 2-minute rule; must close before the firm's day ends so it counts).
- `warnAt`: 80 (% of the way to any limit).
- `extras`: firm rules beyond the limits, each `{kind, value, enforce}`:
  - `maxRiskPerMarket` (Alpha funded: 2% or 3% by size): open loss on one market, losing trades added up and chained
    within 10 minutes in the same direction. Enforced: that market's trades close at the limit − 0.1%.
  - `maxLots` (Alpha funded $100k: 40): The Finder refuses an order that would take open lots over it.
  - `shortTrades` (Alpha, all stages): average trade length > 2 min, and profit from trades ≤ 2 min < 50% of the target
    (or of gross profit when funded). Tracked and shown; the 80% warning applies.
  - `inactiveDays` (Alpha: 30): reminder on day 25.
  - `bestDay` (e.g. 40%), with when it applies (Alpha Capital: funded accounts with `payout` "onDemand" only; never during
    the challenge phases, never on bi-weekly payouts): no
    day's profit over that share of total profit. Enforced: when today's profit reaches the cap,
    new orders are blocked for the rest of the day (closing open trades at the cap is a setting, off by default).
  - `minDays` (e.g. 3 trading days per phase): counted and shown, and used by the early-target mode (§3). A trading day is
    a firm day (from the reset) with at least one trade opened.
  - `minProfitDays`: counted and shown, reminder only (tiny trades can't make profitable days).
  - `newsBan` (minutes either side, which releases and markets, whether closing is banned too, which phases): new orders
    are refused in the window (The Finder, through the sit-out windows). Where closing is banned too (Alpha funded), the
    guard holds back its own closes in the window (Friday close-all, the early-target hold, the target) and closes right
    after it; it closes anyway when a loss limit would otherwise break, because losing the account is worse than a soft
    breach. Alpha's list of releases and markets goes into the preset.
  - `weekendFlat`: turns `friClose` on.
- State kept by the guards (in `journal/guard-state.json`, per challenge): `dayStart {at, balance, equity}`, `peak`
  (highest end-of-day balance, or highest equity for live trailing), `blocked {why, until}`, `hit` history, last heartbeat
  of each guard.

**Presets** (`GUARD_PRESETS` in core): Alpha Capital first (Alpha Pro 8%, 10%, 6%; Alpha One), then FTMO (2-step,
1-step), FundedNext (Stellar 2-step, 1-step), Funding Pips (2-step, 1-step), The5ers (High Stakes), and Blank. Each program
lists its phases' targets, daily and max loss, max-loss type, daily basis, reset time and zone, and extras.

Alpha Capital, read on its own help centre (help.alphacapitalgroup.uk, 12 Dec 2026; articles "Alpha Pro 8%/10%",
"Alpha Pro 6%", "Alpha One", "Daily Risk Limits", "Maximum Total Loss", "Can I trade news?", "Max Risk Rule",
"2-minute average trade duration", "If I pass before the minimum trading days…", "Weekend", "On-Demand" and "Bi-Weekly
performance fee", "Inactivity", "EA"):

| Program | Targets | Daily loss | Max loss | Min days |
|---|---|---|---|---|
| Alpha Pro 8% | 8%, then 5% | 4% of start-of-day balance | 8% static | 3 per phase |
| Alpha Pro 10% | 10%, then 5% | 5% of start-of-day balance | 10% static | 3 per phase |
| Alpha Pro 6% | 6%, then 6% | 3% of the higher of start-of-day balance or equity | 6% static | 3 per phase |
| Alpha One 6% / 10% / 12% | 6% / 10% / 12% | 3% (4% funded) / 4% / 5%, higher of balance or equity | 4% / 6% / 8% trailing the highest balance, locks at the start | 1 |

- The daily loss is a percentage of that day's starting amount (not of the initial balance), measured at the daily candle
  open, 00:00 broker time (GMT+2; GMT+3 in US summer per the Terms) = 17:00 New York, stored as `17:00 America/New_York`.
  So `daily` needs `pctOf: "dayStart" | "start"` (FTMO-style firms use the initial balance).
- `max.type` needs `"trailBalance"`: trails the highest balance (closed trades), locks at the start balance.
- A trading day = a trade opened and closed on the same day (a trade spanning days counts once). If the target comes before
  the minimum days, "you must place at least one trade per day for the remaining days"; no lot size rule in the challenge.
- 2-minute rule (all accounts): the average trade length must be over 2 minutes, and profit from trades of 2 minutes or less
  must stay under 50% of the target (challenge) or of gross profit (funded). Breaking it after passing means restarting
  Phase 1. So the guard's day-counting trades are held 5 minutes, and the guard tracks both numbers.
- News: during the challenge phases, trading news is free. On funded (Qualified) Pro/One accounts, no opening or closing on
  the affected markets from 5 minutes before to 5 minutes after the listed releases (a take profit or stop filling there
  counts too). Breaking it is a soft breach (those profits don't count).
- Funded only: Max Risk Rule (open loss on one market, losing trades on it added up and chained within 10 minutes in the
  same direction, under 2% on $50k–$200k, 3% on $5k–$25k; costs included; closes the account); weekend holding not allowed
  on Pro (soft breach), allowed on One; max lots open: $100k = 40 (assessed at withdrawal); best day 40% only with
  on-demand payouts (bi-weekly has none).
- 30 days without a trade closes the account (all stages).
- EAs: "EA functionality is not currently available for cTrader"; risk-management tools are the approved kind, fully
  automated trading is banned. The guard only closes and blocks (risk management) through the cTrader Open API, but Jas
  should confirm with Alpha support that this is fine on a cTrader account before relying on it.

Every preset carries `presetChecked` (or "Not checked yet"), and the setup screen asks Jas to confirm each number before the
guard goes on.

### 2. The math (core, shared by both guards)

`guardRead(ch, acct, now)` → `{eq, bal, dayStart, floors: {daily, max}, targetAt, dist: {target, daily, max}, pct, state}`:
- equity = balance + net unrealized P&L of all open positions (commission and swap included). To react at once, each guard
  subscribes to live prices for the symbols it holds (cTrader spot events) and recomputes equity on every tick from the
  positions and the tick (the close side: bid for buys, ask for sells, converted to the account currency as cTrader does);
  every 5 s the broker's own number (2187) corrects it, and a gap over 0.02% of start is logged;
- daily floor = day-start basis (balance, equity, or the higher) − `daily.amount`;
- daily amount = `pct ×` the day-start basis when `pctOf` is "dayStart", else `pct × start`;
- max floor: static `start − amount`; trailing EOD `peakEodBalance − amount`; trailing balance `peakBalance − amount`;
  trailing live `peakEquity − amount`;
  `lockAtStart` stops it rising above `start`;
- target hit when `eq ≥ start + target + targetCushion`; loss hits when `eq ≤ floor + lossBuffer`.
- `guardDayKey(ch, now)`: the firm's day from `reset` in `tz` (DST-correct).
- `guardBestDay(ch, closedDeals, todayPnl)`: today's cap = `p/(1−p) ×` profit before today.

**Target side: no waiting.** The first fresh reading at or past the target closes everything. A reading only counts when the
socket is up and the prices are under 5 s old, and the 5-second broker check catches any drift in our own sum.

**Loss side:** two readings in a row past the line (≤ 1 s apart), so one bad tick can't close the account (anti-goal 1).

### 3. What happens at a hit

In order: close every open position (2111, full volume, all requests sent at once, not one after another) and cancel
pending orders (2108) in the same burst → re-read positions; if any are
left (e.g. market closed for that symbol), retry every 5 s and alert "couldn't close X: market closed" → set `blocked`
→ log and alert.

**Blocked:** The Finder refuses new orders on that account (ticket, Quick trade, position tool, desk ticket: one gate next
to `sitGate`, which can't be passed with "place anyway"). Orders placed from elsewhere (the cTrader app) are cancelled and
positions opened during a block are closed by whichever guard sees them. Blocks end: target → when Jas starts the next phase
(he picks it; the rules change to that phase); daily → at the next reset; max → only by Jas, with a typed confirm; best day
→ at the next reset.

**Target before the minimum days (early-target mode).** If the target is hit while the phase still needs trading days:
everything closes as usual, then from the next firm day the account allows only trades of `early.lots` (0.01) lots. Each one
is closed by the guard after `early.holdSec` (5 minutes), always before the firm's day ends, and the guard closes all if equity falls back to the target line
(`start + target`). Anything bigger, or held longer, is closed by whichever guard sees it. The panel shows "Target reached ·
days still needed: 2". When the days are done, the block becomes the normal "start the next phase" block.

**Friday close-all** and the **80% heads-up** (once per limit per day) work the same way.

### 4. The guard in The Finder

- Runs whenever The Finder is logged in and the trading socket (`CTT`) is up, for every challenge whose account the socket
  can authorise (not only the account shown on the Trade page). MEXC challenges use `MXT` (equity from the MEXC asset call,
  close via `mxtReq`).
- UI on the Trade page: a "Challenge guard" panel (mockup): your challenges list, the three meters, the rules (firm / program
  / phase chips that fill the fields, then the fields), "Other rules on this challenge", the always-on guard status, and
  "What it did" (the log). A small meter chip in the Trade watch and the desk order ticket shows the nearest limit.
- Bell kind "Challenge" (`NC_KINDS`), in-app only: no phone column for it (`ncPhoneHook` skips it).

### 5. The guard on the Mac (always-on)

- A part of `server.py` (Python standard library only): a small WebSocket client for the cTrader Open API, and the core rule
  math. The math must be the same code as The Finder's: the builder either runs core's guard functions with a JS runtime if
  the Mac has one, or keeps a Python port that a test checks against core on the same cases (builder's choice; the test is
  required either way).
- **Turning it on** (once, from The Finder opened on that Mac at http://localhost:8787, logged in): "Turn on always-on guard"
  posts to `localhost:8787/guard/setup` the journal session token. It is saved in `~/.finder-guard.json` (mode 600). With it
  the Mac guard reads the challenges from the journal store and borrows the cTrader login from the keeper in memory (never
  written to disk), renewing it the way devices do.
- Watches each challenge account on one trading socket; re-reads rules every 60 s (and when The Finder on the Mac pokes
  `localhost:8787/guard/poke` after a save). Writes a heartbeat every 30 s (Redis) and its own log lines, which The Finder
  shows in "What it did" and in the bell the next time it opens.
- If the session token is refused (e.g. "Log out all devices"), it keeps guarding with the last rules it had, and The Finder
  shows "Mac guard needs you to log in again on the Mac".
- Mac settings it needs: never sleep while plugged in (shown in setup, with the steps).

### 6. Alerts (in the app only)

- Limit hit, blocked, couldn't close, early-target mode, 80% heads-up: in the bell with a banner and sound on any open
  device; actions taken by the Mac guard while no device was open show up when The Finder next opens.
- Mac guard quiet (no heartbeat for 3 minutes): the always-on card turns red ("Mac guard quiet since 2:14 PM"), and the bell
  says so once, more loudly if that account has open trades.

### 7. Tests

- Core: `t_guard` cases for each max-loss type, each daily basis, reset across DST (Prague, New York), the two-reads rule,
  stale reads, the target closing on the first reading, best day only on funded on-demand, funded (no target), buffer on both sides, early-target mode
  (0.01 lots allowed, bigger refused, 5-minute hold, closed before the day ends, fall back to the target line), daily % of
  the day-start amount, trailing on the highest balance with the lock, max risk per market with the 10-minute chain,
  holding closes back in a no-close news window except for loss limits, and each preset loading.
- App with mocks (`tests/mock.py`): equity crossing the target → cancels then closes then blocks, ticket refused while
  blocked, Friday close, 80% heads-up once, a single bad tick doesn't close, a pause stops it, two accounts kept apart.
- Mac guard: a Python test (no network) against a fake cTrader socket: the same hit/no-hit cases as core, heartbeat, rules
  reload, refused token keeps guarding.
- Never real orders: the mock socket records closes and cancels.

## Calls I made (Jas can overrule)

- MEXC: guarded by The Finder only. The Mac guard could guard MEXC too, but that needs the MEXC keys on the Mac; not now.
- Blocks after a max-loss hit need a typed confirm to lift ("the challenge is over" is the usual case).
- Best day: blocks new orders at the cap, doesn't close open trades (setting, off by default).
- Loss side: two reads in a row ≤ 1 s apart; target side: the first read. Reads older than 5 s ignored.
- Target cushion 0.02% by default (on 100k: $20), because closing takes a moment; Jas can set it to 0.
- Mac heartbeat every 30 s, quiet after 3 minutes.

## Calls made after the builder check (mine; Jas can overrule)

- **The Mac's login doesn't lapse.** `api/journal.js` gets a `renew` action: a token past half its life is swapped for a new
  30-day one (same `gen`). The Mac guard renews daily, so it never expires while the Mac is on; "Log out all devices" still
  ends it. If renewal fails for 3 days, The Finder says so. This adds one small action to journal Task 1.
- **Store traffic.** Even on Redis, the Mac guard reads the rules only when they change: The Finder bumps a small
  `guard-rev` value on save, and the Mac reads the full rules only when that value moves.
- **Where preset numbers come from.** The firms' own sites are now allowed in this environment (Alpha Capital, FTMO,
  FundedNext, Funding Pips, The5ers). Alpha Capital is checked (above). The others are read from their own help pages
  during the build (Funding Pips' and The5ers' help addresses still need finding).
- **Presets that can't be checked.** A preset whose numbers couldn't be checked against the firm's own page is marked
  "Not checked yet", and the setup screen makes Jas confirm each number before the guard goes on. Checked ones show the date.

## Left to the builder

- WebSocket client details in Python, reconnect timing, how often to ask for 2187 (target: a reaction within ~2 s).
- Exact store keys and merge rules, following the journal's.
- Panel layout details beyond the mockup; phone layout.
