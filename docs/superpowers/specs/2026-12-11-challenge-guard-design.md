# Challenge guard: automatic closes for prop firm challenges — design

Status: draft for Jas to approve. Mockup: Design canvas, board "Challenge guard"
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
- **Build order:** after journal Tasks 1–4 (server login, log in/out, hiding trading when logged out), then the rest of the
  journal.

## Goals

1. When equity reaches the profit target (plus a small buffer), every open trade on that account closes within ~2 seconds,
   pending orders are cancelled, and new orders are blocked until Jas starts the next phase.
2. The same for the daily loss limit (blocked until the day resets) and the max loss limit (blocked until he unblocks it).
3. It keeps working with The Finder closed, the phone locked or the laptop asleep, as long as the Mac at home is on.
4. Rules come from a firm preset or are typed in, for each challenge, and both guards use the same saved rules.
5. Jas can see at a glance how far each limit is, in money, and gets a heads-up at 80% of the way.
6. A phone alert when a limit closes the account, and when the Mac guard goes quiet while trades are open.

## Non-goals

- Futures platforms, other brokers, MetaTrader.
- Taking trades or managing exits trade by trade (trailing stops, partials). The guard only closes all and blocks.
- Guaranteeing the firm's own numbers: the firm's server is the judge. The guard closes a buffer early (loss side) or late
  (target side) to allow for slippage, and says so.
- A cloud or paid always-on host. The design leaves room to move the Mac guard to a free cloud computer later; not now.

## Anti-goals (a failure even if it technically works)

- Closing trades when no limit was hit (a wrong equity read, stale prices, a reconnect glitch). A false close on a challenge
  can cost as much as a missed one.
- Opening a trade, ever. Neither guard places an order other than a close or a cancel.
- Silently not watching. If a guard can't see the account (logged out, socket down, Mac asleep), Jas must be able to see
  that, and get a phone alert if trades are open.
- Blocking or closing the wrong account: a rule belongs to one account (cTrader account id), never "the current account".
- Breaking his rule on secrets: no cTrader or Telegram token in code, commits or chat.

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
   updates itself. Works only while the Mac is on and online; covered by a "Mac went quiet" phone alert.

## The design

### 1. A challenge (the settings)

Stored per challenge in the journal store (`journal/guard.json`, same store, same ETag writes as the journal):

- `id`, `name` (e.g. "Alpha Capital 100k · Alpha Pro 8%"), `venue` ("ct" | "mexc"), `acctId` (cTrader `ctidTraderAccountId`;
  MEXC: "mexc"), `acctLogin` (shown), `on` (guarding or paused).
- `firm`, `program`, `phase` (1, 2, … or "funded"), `presetChecked` (date the preset numbers were checked).
- `start` (starting balance), `unit` ("%" | "$"; the stored values are always money, the unit is only how they're shown).
- `target`: money, or `null` (funded / no target).
- `daily`: `{amount, basis: "balance" | "equity" | "higher", reset: "HH:MM", tz: IANA zone}`.
- `max`: `{amount, type: "static" | "trailEod" | "trailLive", lockAtStart: bool}`.
- `buffer` (default 0.05% of start): target closes at target + buffer, losses at limit − buffer.
- `friClose`: `{on, at: "HH:MM" PHT}` (close all before the weekend; Friday night US = Saturday morning PHT).
- `onHit`: `{cancelPending: true, block: true, phone: true}` (closing all is always on).
- `warnAt`: 80 (% of the way to any limit).
- `extras`: firm rules beyond the limits, each `{kind, value, enforce}`:
  - `bestDay` (e.g. 40%): no day's profit over that share of total profit. Enforced: when today's profit reaches the cap,
    new orders are blocked for the rest of the day (closing open trades at the cap is a setting, off by default).
  - `minDays` (e.g. 3 trading days) and `minProfitDays`: counted and shown, reminder only.
  - `newsBan` (minutes either side of high-impact news): enforced in The Finder through `sitGate`/the sit-out windows; the
    Mac guard doesn't place orders, so it doesn't need it.
  - `weekendFlat`: turns `friClose` on.
- State kept by the guards (in `journal/guard-state.json`, per challenge): `dayStart {at, balance, equity}`, `peak`
  (highest end-of-day balance, or highest equity for live trailing), `blocked {why, until}`, `hit` history, last heartbeat
  of each guard.

**Presets** (`GUARD_PRESETS` in core): FTMO (2-step, 1-step), Alpha Capital (Alpha Pro 8%, Alpha Pro 10%, Alpha One),
FundedNext (Stellar 2-step, 1-step), Funding Pips (2-step, 1-step), The5ers (High Stakes), and Blank. Each program lists its
phases' targets, daily and max loss, max-loss type, daily basis, reset time and zone, and extras. Review sites disagree on
some numbers (notably Alpha One), so every preset is checked against the firm's own rules page when built, carries
`presetChecked`, and the setup screen asks Jas to confirm the numbers before the guard goes on.

### 2. The math (core, shared by both guards)

`guardRead(ch, acct, now)` → `{eq, bal, dayStart, floors: {daily, max}, targetAt, dist: {target, daily, max}, pct, state}`:
- equity = balance + unrealized P&L of all open positions (cTrader 2187, the broker's own numbers, not our prices);
- daily floor = day-start basis (balance, equity, or the higher) − `daily.amount`;
- max floor: static `start − amount`; trailing EOD `peakEodBalance − amount`; trailing live `peakEquity − amount`;
  `lockAtStart` stops it rising above `start`;
- target hit when `eq ≥ start + target + buffer`; loss hits when `eq ≤ floor + buffer`.
- `guardDayKey(ch, now)`: the firm's day from `reset` in `tz` (DST-correct).
- `guardBestDay(ch, closedDeals, todayPnl)`: today's cap = `p/(1−p) ×` profit before today.

A hit needs two equity reads in a row past the line (≤ 1 s apart) from a socket that is up, so one bad tick can't close the
account (anti-goal 1). Reads older than 5 s don't count.

### 3. What happens at a hit

In order: cancel pending orders (2108) → close every open position (2111, full volume) → re-read positions; if any are
left (e.g. market closed for that symbol), retry every 5 s and alert "couldn't close X: market closed" → set `blocked`
→ log and alert.

**Blocked:** The Finder refuses new orders on that account (ticket, Quick trade, position tool, desk ticket: one gate next
to `sitGate`, which can't be passed with "place anyway"). Orders placed from elsewhere (the cTrader app) are cancelled and
positions opened during a block are closed by whichever guard sees them. Blocks end: target → when Jas starts the next phase
(he picks it; the rules change to that phase); daily → at the next reset; max → only by Jas, with a typed confirm; best day
→ at the next reset.

**Friday close-all** and the **80% heads-up** (once per limit per day) work the same way.

### 4. The guard in The Finder

- Runs whenever The Finder is logged in and the trading socket (`CTT`) is up, for every challenge whose account the socket
  can authorise (not only the account shown on the Trade page). MEXC challenges use `MXT` (equity from the MEXC asset call,
  close via `mxtReq`).
- UI on the Trade page: a "Challenge guard" panel (mockup): your challenges list, the three meters, the rules (firm / program
  / phase chips that fill the fields, then the fields), "Other rules on this challenge", the always-on guard status, and
  "What it did" (the log). A small meter chip in the Trade watch and the desk order ticket shows the nearest limit.
- Bell kind "Challenge" (`NC_KINDS`), phone via Telegram as now.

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
  `localhost:8787/guard/poke` after a save). Writes a heartbeat every 30 s to `journal/guard-state.json`.
- If the session token is refused (e.g. "Log out all devices"), it keeps guarding with the last rules it had, and The Finder
  shows "Mac guard needs you to log in again on the Mac".
- Mac settings it needs: never sleep while plugged in (shown in setup, with the steps).

### 6. Phone alerts

- Limit hit, blocked, couldn't close, 80% heads-up: from whichever guard acted.
- The Mac guard goes quiet (no heartbeat for 3 minutes) while that account has open trades: sent by the cloud watcher
  (`.github/workflows/cloud-watch.yml`, every 5 minutes, already has the Telegram secrets), which reads the heartbeat
  through `api/journal.js` with a new secret Jas adds. GitHub runs that schedule late sometimes, so this alert can be
  10–20 minutes late; The Finder, when open, shows it at once.
- See open question 1 for how the Mac guard itself sends alerts.

### 7. Tests

- Core: `t_guard` cases for each max-loss type, each daily basis, reset across DST (Prague, New York), the two-reads rule,
  stale reads, best day cap, funded (no target), buffer on both sides, and each preset loading.
- App with mocks (`tests/mock.py`): equity crossing the target → cancels then closes then blocks, ticket refused while
  blocked, Friday close, 80% heads-up once, a single bad tick doesn't close, a pause stops it, two accounts kept apart.
- Mac guard: a Python test (no network) against a fake cTrader socket: the same hit/no-hit cases as core, heartbeat, rules
  reload, refused token keeps guarding.
- Never real orders: the mock socket records closes and cancels.

## Open questions for Jas

1. **Mac guard's own phone alerts.** Option A: keep the Telegram bot token in `~/.finder-guard.json` on the Mac (private
   file, mode 600; instant alerts). That bends the rule "the Telegram token lives only in the browser". Option B: the Mac
   guard writes the alert to the store and the cloud watcher sends it (5–20 minutes late; the trades are already closed by
   then, so it's only the news). My pick: A.
2. **Target reached before the minimum trading days.** Blocking until the next phase would stop him taking the small trades
   that count the remaining days. My pick: after the target, allow new trades again from the next day only while trading
   days are still needed, each risking at most 0.25% of the start, and close all if equity falls back to the target line.
3. **Where the heartbeat lives.** The free Upstash Redis plan (added from Vercel; free, not a paid host) takes a heartbeat every
   30 seconds easily, and the keeper already supports it. Without it, the "Mac went quiet" alert can't work from the store.
   My pick: connect free Upstash Redis.
4. **Which challenges he's on now**, so those presets are checked first.

## Calls I made (Jas can overrule)

- MEXC: guarded by The Finder only. The Mac guard could guard MEXC too, but that needs the MEXC keys on the Mac; not now.
- Blocks after a max-loss hit need a typed confirm to lift ("the challenge is over" is the usual case).
- Best day: blocks new orders at the cap, doesn't close open trades (setting, off by default).
- Two reads in a row ≤ 1 s apart, reads older than 5 s ignored.
- Mac heartbeat every 30 s, quiet after 3 minutes.

## Calls made after the builder check (mine; Jas can overrule)

- **The Mac's login doesn't lapse.** `api/journal.js` gets a `renew` action: a token past half its life is swapped for a new
  30-day one (same `gen`). The Mac guard renews daily, so it never expires while the Mac is on; "Log out all devices" still
  ends it. If renewal fails for 3 days, The Finder and the phone say so. This adds one small action to journal Task 1.
- **Store traffic.** The Hobby Blob store's operation quota can't take a 30-second heartbeat or 60-second rule reads (see
  open question 3). Whatever the answer, the Mac guard reads rules only when they change: The Finder bumps a small
  `guard-rev` value on save, and the Mac reads the rules only when that value moves.
- **Presets that can't be checked.** A preset whose numbers couldn't be checked against the firm's own page is marked
  "Not checked yet", and the setup screen makes Jas confirm each number before the guard goes on. Checked ones show the date.

## Left to the builder

- WebSocket client details in Python, reconnect timing, how often to ask for 2187 (target: a reaction within ~2 s).
- Exact store keys and merge rules, following the journal's.
- Panel layout details beyond the mockup; phone layout.
