# Challenge Guard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close every trade on a prop firm challenge account the moment it reaches the profit target or nears a loss limit,
then block new orders, from The Finder and from an always-on guard on Jas's Mac. Both use the same saved rules, filled from
firm presets (Alpha Capital first).

**Architecture:**
- **Rule math in core.** It is DOM-free, so the browser runs it and Node can test it.
- **Rules and state on the server.** They live in the journal store (free Upstash Redis) behind new `api/journal.js` actions.
- **The Finder's guard.** A new `<script id="guard">`, placed after `<script id="trade">`, watches every challenge account on
  its own cTrader sockets. It closes all at a hit and gates `cttPlace`/`mxtPlace`.
- **The Mac guard.** `guard.py` (Python standard library) is started by `server.py`. It runs a Python port of the rule math,
  which a shared case file pins to core, and borrows the cTrader login from the keeper in memory.

**Tech Stack:**
- `index.html` (vanilla JS);
- Vercel Node functions (`api/journal.js`, `api/_lib/*`);
- Python 3 standard library (`server.py`, `guard.py`, `guard_rules.py`);
- tests: Playwright Python with `tests/mock.py`, Node (`tests/*.mjs`), plain Python (`tests/guard_py_test.py`).

**Spec:** `docs/superpowers/specs/2026-12-11-challenge-guard-design.md` (approved 2026-12-12). Mockup: design canvas board
"Challenge guard" (https://claude.ai/artifact/CzLyyYsAivYdgtDQdWykv8). The journal plan
`docs/superpowers/plans/2026-12-11-trading-journal.md` Tasks 1–4 must be built first. This plan consumes their interfaces.

## Global Constraints

**Code rules**
- **Never read the whole of `index.html`** (~850 KB). Grep for a name, then read that range.
- **Core is DOM-free.** New core code touches no `document`, `localStorage`, `CTT`, `MXT` or `GD` without a
  `typeof … !== "undefined"` guard. `cloud/watch.mjs` and `tests/guard_test.mjs` load core by slicing `<script id="core">`.
- **Time zones:** a firm's day reset is computed in its own IANA zone with `Intl.DateTimeFormat`, never with fixed offsets.
  Display times use `phtHM`.
- **Python:** `guard.py` and `guard_rules.py` use the standard library only. Time zones use `zoneinfo`.

**Never trade, never leak**
- **Orders:** neither guard ever sends an order other than close (2111), cancel (2108) or the MEXC close/cancel calls.
  Tests never place real orders; the mock records closes and cancels.
- **Secrets:**
  - no cTrader or Telegram token, MEXC key or session token in code, commits, logs or chat;
  - the Mac keeps the cTrader login in memory only;
  - `~/.finder-guard.json` (mode 600) holds only the session token and the site address.
- **Telegram:** none. Every guard alert is `ncAdd({kind: "Challenge", noTg: true, …})`.

**Spec values (verbatim)**

| Setting | Value |
|---|---|
| Target cushion | default 0.02% of start, can be 0. Trigger `eq ≥ start + target + targetCushion` on the first fresh reading. |
| Loss buffer | default 0.05% of start. Hit when `eq ≤ floor + lossBuffer` on two readings in a row ≤ 1 s apart. |
| Fresh reading | socket up, and each open position's price (tick or broker P&L) under 5 s old. |
| Early-target mode | `{lots: 0.01, holdSec: 300}`. Each trade is closed after 300 s and before the firm's day ends. Close all if equity falls to `start + target`. |
| Heads-up | `warnAt` 80 (% of the way to any limit), once per limit per firm day. |
| Mac guard | heartbeat every 30 s, "quiet" after 3 minutes. Rules re-read when `guard-rev` moves (checked every 60 s, or at once on `/guard/poke`). |
| Max risk per market | enforced at the limit − 0.1% of start. Losing trades on one market in the same direction, opened within 10 minutes of each other, add up. |

**Alpha Capital table** (checked on alphacapitalgroup.uk, 12 Dec 2026). Reset `17:00 America/New_York`. Daily loss is a %
of the day-start amount.

| Program | Targets | Daily loss | Max loss | Min days |
|---|---|---|---|---|
| Pro 8% | 8% / 5% | 4% of the day-start balance | 8% static | 3 per phase |
| Pro 10% | 10% / 5% | 5% of the day-start balance | 10% static | 3 per phase |
| Pro 6% | 6% / 6% | 3% of the higher of balance or equity | 6% static | 3 per phase |
| One 6% | 6% | 3% (4% funded), higher | 4% trailing the highest balance, locks at the start | 1 |
| One 10% | 10% | 4%, higher | 6% trailing the highest balance, locks at the start | 1 |
| One 12% | 12% | 5%, higher | 8% trailing the highest balance, locks at the start | 1 |

Alpha extras:
- **Every stage:** `shortTrades` (average over 2 min; profit from trades of 2 minutes or less under 50% of the target, or
  of gross profit when funded) and `inactiveDays` 30 (reminder on day 25).
- **Funded only:**
  - `maxRiskPerMarket`: 2% for $50k–$200k, 3% for $5k–$25k;
  - `newsBan`: ±5 minutes, closing banned too;
  - `weekendFlat`: Pro only;
  - `maxLots` 40: only when start = 100,000;
  - `bestDay` 40%: only when `payout` is "onDemand".

**Copy:** plain language, sentence case. The exact strings are the mockup's and the spec's, quoted in the tasks.

**Tests**
- Browser tests print `ok`/`FAIL` through `check()` and end with `print("errors:", F + errs[:4] or "none")`, like
  `tests/t_sitout.py`.
- Node and Python tests print `ok <name>` / `FAIL <name>: why`.

**Commits and branch**
- Author: `git -c user.email=jasperosita18@gmail.com -c user.name="Jasper Osita" commit`. The message ends with:
  ```
  Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
  Claude-Session: https://claude.ai/code/session_01LUZ3b8Y1ScjRHnvquC8LYF
  ```
- Branch: `claude/loving-faraday-eva9zo`. Push only there.

## Review Focus

1. **A reconnect or half-loaded account looks like a crash to zero.** The socket comes back, positions arrive before the
   balance (2121), or 2187 returns an empty list while positions exist. The equity sum would read far below the floor. A
   reasonable person expects nothing to close. Pinned in Task 3 (`STALE_PARTIAL`) and Task 4 (`RECONNECT_NO_CLOSE`).
2. **Both guards fire at once.** The Finder and the Mac send 2111 for the same position. The loser gets "position not
   found". That must count as closed: no "couldn't close" alert, and one hit record, not two. Pinned in Task 5
   (`BOTH_CLOSE`) and Task 8 (`PY_ALREADY_CLOSED`).
3. **A challenge account the login can't reach.** Another cTID, a login without trading permission, or an account missing
   from the list. The guard must say "Not watching: …" on the challenge and in the bell, never stay silent. Pinned in Task 4
   (`NOT_WATCHED`).
4. **The firm's day across a New York clock change.** On 8 Mar 2026 and 1 Nov 2026, the 17:00 New York reset moves by an
   hour in PHT. Core and the Python port must give the same day key. Pinned in Task 3 (`DAY_DST`) and Task 7 (shared
   cases).
5. **Starting the next phase on a new account.** Alpha's Phase 2 is a new account with its own id. Jas picks the new
   account and balance, the target block lifts, and the old hits stay in the log. Pinned in Task 6 (`NEXT_PHASE`).

---

### Task 1: Store actions for the guard (`api/journal.js`)

**Files:**
- Modify: `api/journal.js` (journal Task 1), the action switch only.
- Test: `tests/journal_test.mjs` (add cases, same fakes).

**Interfaces:**
- Consumes: `readToken`, `signToken` (`api/_lib/auth.js`); `storeFor("journal/")` (`api/_lib/store.js`).
- Produces, as `POST /api/journal` actions (all need `token`; 401 "Log in again." as journal Task 1):
  - `renew`:
    - a token past half its life → `{token, exp}`, a new 30-day token with the same `gen`;
    - otherwise `{token: same, exp}`.
  - `guardGet` → `{rules: {id: challenge}, state: {id: state}, rev, beats: {finder?, mac?}}`.
  - `guardRev` → `{rev}`. This is one small read; the Mac calls it every 60 s.
  - `guardPut {rules: {id: fields | null}}`: a field-wise `_t` merge into `guard.json`, like the journal's `put`.
    `null` deletes. Adds 1 to `rev` in `guard-rev.json` → `{ok: true, rev}`.
  - `guardState {state: {id: fields}}`: a field-wise merge into `guard-state.json`. The `hits` array is merged by `hit.id`
    (no duplicates) → `{ok: true}`.
  - `guardBeat {who: "finder" | "mac", at, log?: [{at, id, text}]}`:
    - stores `beats[who] = {at, ver?}` in `guard-beat.json`;
    - appends `log` lines (keeps the last 200) to `guard-log.json` → `{ok: true}`;
    - on a Blob store → 503 "The always-on guard needs Upstash Redis."
  - `guardLog {since}` → `{log: [...]}`: lines with `at > since`.

- [ ] **Step 1: Write the failing tests** in `tests/journal_test.mjs`:
  - `RENEW_OLD` (a token signed 16 days ago → a new token, `exp` ≈ now + 30 d, same `gen`);
  - `RENEW_FRESH` (a 1-day-old token comes back unchanged);
  - `RENEW_OLD_GEN` (401 after `logoutAll`);
  - `GUARD_PUT_GET` (put a challenge, `guardGet` returns it, `rev` is 1);
  - `GUARD_MERGE` (two puts on different fields of one challenge both persist);
  - `GUARD_DELETE`;
  - `GUARD_STATE_HITS` (the same `hit.id` sent twice is stored once);
  - `GUARD_BEAT_LOG` (a beat with 3 log lines → `guardLog {since: 0}` has 3; 250 lines → the last 200 are kept);
  - `GUARD_BEAT_BLOB_503`;
  - `GUARD_REV_ONLY` (`guardRev` makes one store read, no write).
- [ ] **Step 2: Run** `node tests/journal_test.mjs`. Expected: the new names `FAIL`, the journal's own `ok`.
- [ ] **Step 3: Implement** the actions above.
- [ ] **Step 4: Run** `node tests/journal_test.mjs && node tests/keeper_test.mjs`. Expected: every line `ok`.
- [ ] **Step 5: Commit** "Guard 1: store actions and token renewal".

### Task 2: Firm presets (core)

**Files:**
- Modify: `index.html` `<script id="core">`, at its end: `GUARD_PRESETS`, `guardFromPreset`, `guardExtrasFor`.
- Create: `tests/guard_test.mjs` (loads core like `cloud/watch.mjs`).
- Fetch the other firms' rules with `curl` from their own sites, already allowed in this environment:
  - ftmo.com;
  - fundednext.com and help.fundednext.com;
  - fundingpips.com and help.fundingpips.com;
  - the5ers.com and help.the5ers.com.

  Keep the extracted text in the plan workspace, not in the repo.

**Interfaces:**
- Produces:
  - `GUARD_PRESETS`: an array, Alpha Capital first, then FTMO, FundedNext, Funding Pips, The5ers, Blank. Each preset is
    `{id, firm, checked: "12 Dec 2026" | null, src: url, reset: "17:00", tz, programs: [{id, label, phases: [{phase: 1 | 2 | "funded",
    target: pct | null, daily: {pct, pctOf, basis}, max: {pct, type, lockAtStart}, minDays, extras: [{kind, value, enforce,
    when?: {phase?, payout?, startMin?, startMax?}}]}]}]}`.
  - `guardFromPreset(firmId, programId, phase, {start, payout = "onDemand", acctId, acctLogin, venue = "ct", live = false})
    → challenge`:
    - returns a challenge in the spec §1 shape, with the money amounts worked out from `start`;
    - defaults: `targetCushion` = 0.02% of start, `lossBuffer` = 0.05% of start, `warnAt` 80, `early {lots: 0.01, holdSec: 300}`,
      `onHit {cancelPending: true, block: true, bell: true}`;
    - `friClose.on` = true when an extra `weekendFlat` applies;
    - `presetChecked` = the preset's `checked`;
    - `confirmed: false` (the setup screen sets it after Jas confirms each number).
    - `startedAt` = now (deals are read from here), `live` from the account list.
  - `guardExtrasFor(preset, phase, {start, payout}) → extras[]`: only the extras whose `when` matches.
- Alpha programs, ids and values: as in the Global Constraints table. The ids are `pro8`, `pro10`, `pro6`, `one6`, `one10`,
  `one12`.
  - Pro: phases 1, 2, funded.
  - One: phases 1, funded.
- Other firms:
  - FTMO: `2step`, `1step`;
  - FundedNext: `stellar2`, `stellar1`;
  - Funding Pips: `2step`, `1step`;
  - The5ers: `hs` (High Stakes).

  Use the numbers read from each firm's own page, with `checked` set to the date read. A firm whose page could not be read
  keeps the program list with `checked: null` and its numbers from the firm's public rules as best known. The setup screen
  (Task 6) then shows "Not checked yet".

- [ ] **Step 1: Fetch and read** the firms' rule pages. For each firm, record in the ledger the URL and the numbers used,
  or the failure.
- [ ] **Step 2: Write the failing tests** in `tests/guard_test.mjs`:
  - `PRESET_ORDER` (the first id is `alpha`, the last is `blank`);
  - `ALPHA_PRO8_P1` (start 100000 → `target` 8000, `daily` `{pct: 4, pctOf: "dayStart", basis: "balance"}`,
    `max` `{amount: 8000, type: "static"}`, `targetCushion` 20, `lossBuffer` 50, reset `17:00 America/New_York`, `minDays` 3);
  - `ALPHA_PRO8_P2` (`target` 5000);
  - `ALPHA_PRO6` (basis `higher`);
  - `ALPHA_ONE10` (max type `trailBalance`, `lockAtStart` true, `minDays` 1);
  - `ALPHA_ONE6_FUNDED_DAILY` (daily 4%);
  - `ALPHA_FUNDED_ONDEMAND` (extras include `bestDay` 40, `newsBan` ±5 with closing banned, `maxRiskPerMarket` 2,
    `weekendFlat` on Pro, `friClose.on` true; `target` null);
  - `ALPHA_FUNDED_BIWEEKLY` (no `bestDay`);
  - `ALPHA_ONE_FUNDED` (no `weekendFlat`);
  - `ALPHA_RISK_SMALL` (start 25000 → `maxRiskPerMarket` 3);
  - `ALPHA_MAXLOTS` (40 at 100000, absent at 50000);
  - `ALPHA_ALL_STAGES` (`shortTrades` and `inactiveDays` 30 on phase 1);
  - `EVERY_PRESET_LOADS` (each firm × program × phase gives a challenge with numeric `start`, `daily.amount` or `daily.pct`,
    `max.amount`, and a valid IANA `tz`);
  - `UNCHECKED_FLAG` (a preset with `checked: null` gives `presetChecked: null`).
- [ ] **Step 3: Run** `node tests/guard_test.mjs`. Expected: `FAIL`s (`GUARD_PRESETS is not defined`).
- [ ] **Step 4: Implement** the presets and both functions.
- [ ] **Step 5: Run** `node tests/guard_test.mjs`. Expected: every line `ok`.
- [ ] **Step 6: Commit** "Guard 2: firm presets".

### Task 3: The rule math (core) and the shared case file

**Files:**
- Modify: `index.html` `<script id="core">`, after Task 2's code.
- Create: `tests/guard_cases.json`. The Node test (here) and the Python test (Task 7) both run every case. Each case is
  `{name, fn, args, want}`, with `now` as an epoch ms.
- Modify: `tests/guard_test.mjs` (runs the case file plus the cases below).

**Interfaces:**
- Consumes: the challenge shape from Task 2.
- Produces (all pure):
  - `guardDayKey(ch, now) → "YYYY-MM-DD"`: the firm's day, starting at `daily.reset` in `daily.tz`.
  - `guardDayEnd(ch, now) → ms`: when the current firm day ends.
  - `guardFloors(ch, st, acct) → {daily, max, dailyAmt}`:
    - `st` = the state (`dayStart {balance, equity}`, `peak {eodBal, bal, eq}`); `acct` = `{bal, eq}`;
    - daily: basis per `daily.basis` (the higher of balance and equity for "higher") minus `dailyAmt`;
    - `dailyAmt` = `daily.amount` when set, else `pct/100 ×` (the day-start basis when `pctOf` is "dayStart", else `start`);
    - max per `max.type`: static `start − amount`; `trailEod` `peak.eodBal − amount`; `trailBalance` `peak.bal − amount`;
      `trailLive` `peak.eq − amount`. With `lockAtStart` the max floor never rises above `start`.
  - `guardDayStart(ch, st, acct, deals, now) → {key, at, balance, equity, approx}`, on the first read of a new firm day:
    - `balance` = `acct.bal` − the net of deals closed since the reset;
    - `equity` = `acct.eq` when the read is within 60 s of the reset; otherwise `balance`, with `approx: true` (the panel
      shows "Day start estimated").
  - `guardPeak(ch, st, acct, now) → peak`: `eodBal` is raised at each day roll; `bal` and `eq` are raised on every read.
  - `guardRead(ch, st, acct, now) → {eq, bal, floors, targetAt, dist: {target, daily, max}, pct: {target, daily, max}, fresh}`:
    - `targetAt` = `start + target + targetCushion`, or null;
    - `dist` is in money;
    - `pct` = how far along each limit is, 0–100;
    - `fresh` = `acct.fresh` (set by the venue, Task 4).
  - `guardJudge(ch, st, read, mem, now) → {act: null | "target" | "daily" | "max" | "warn", which?, mem}`:
    - `mem = {lossAt?, lossWhich?, warned: {"YYYY-MM-DD:which": 1}}`;
    - an unfresh read → `{act: null}` and leaves `mem` unchanged;
    - the target acts on the first fresh read at or past `targetAt`;
    - a loss acts only when the previous fresh read was past the same line ≤ 1000 ms earlier;
    - `warn` once per limit per firm day at `warnAt`;
    - when blocked, nothing acts except the early-mode checks.
  - `guardLivePnl(pos, snap, tick) → number | null`:
    - `pos` = `{side: 1 | 2, units, entry}`;
    - `snap` = the last broker reading `{gross, net, px}`, where `px` is the close-side price when it was taken;
    - `tick` = `{bid, ask}`;
    - `k = gross / ((px − entry) × units × s)`, with `s` = +1 for a buy, −1 for a sell;
    - live = `k × (close − entry) × units × s + (net − gross)`, where the close price is the bid for buys and the ask for
      sells;
    - returns null when `|px − entry|` < 1e-9 (no rate known), so the caller falls back to the broker's number.
  - `guardBestDay(ch, deals, todayPnl, now) → {cap, used, hit}`: `cap = p/(1−p) ×` the closed profit before today's firm
    day. When the `bestDay` extra doesn't apply (no extra, or `when` not met), `{cap: null}`.
  - `guardDays(ch, deals, now) → {done, need, profitDays, lastAt, idleDays}`:
    - a firm day counts when a trade was opened and closed in it;
    - `lastAt` is the last trade's close;
    - `idleDays` counts days since then.
  - Shapes: positions `{positionId, sym, side: 1 | 2, lots, openAt}`; deals `{positionId, openAt, closeAt, net, gross}`.
  - `guardEarly(ch, st, acct, positions, now) → [{positionId, why: "size" | "held" | "dayEnd" | "fellBack"}]`:
    - which positions early-target mode must close;
    - `dayEnd` = under 120 s left in the firm day;
    - `fellBack` closes all when `eq ≤ start + target`.
  - `guardRiskChain(ch, positions, pnlById) → [{sym, side, loss, limit, close: [positionId]}]`: groups losing trades per
    market and direction, chained when each opened within 600 s of the previous. A group closes at `limit − 0.1% × start`.
  - `guardShort(deals, target) → {avgSec, shortProfit, shortShare, warn}`: `warn` at 80% of the 50% share.
  - `guardNewsHold(ch, now, sym, why, windows) → bool`:
    - `windows = [{from, to, ccys: [..]}]`; The Finder builds them from `sitWins()` and `sitCcys`;
    - true when the challenge has a `newsBan` extra with closing banned, a window covers `now` and one of `sym`'s
      currencies, and `why` is "target", "friday" or "early";
    - always false for "daily", "max" and "risk".
- Case names in `tests/guard_cases.json`, one or more each:
  - `MAX_STATIC`;
  - `MAX_TRAIL_EOD`;
  - `MAX_TRAIL_BAL_LOCK` (start 100,000, amount 6,000: peak 103,000 → floor 97,000; peak 108,000 → floor 100,000);
  - `DAYSTART_SEEN`;
  - `DAYSTART_LATE` (a read 3 h after the reset with +500 closed since → `balance` = bal − 500, `approx` true);
  - `PEAK_EOD` (`eodBal` moves only at the day roll);
  - `IDLE_DAYS`;
  - `MAX_TRAIL_LIVE`;
  - `DAILY_BAL`, `DAILY_EQ`, `DAILY_HIGHER`;
  - `DAILY_PCT_DAYSTART` (4% of a 104,000 day start = 4,160);
  - `DAILY_PCT_START`;
  - `DAY_PRAGUE` (reset 00:00 Europe/Prague);
  - `DAY_DST` (17:00 America/New_York on 7, 8 and 9 Mar 2026 and on 31 Oct, 1 and 2 Nov 2026);
  - `TARGET_FIRST_READ`, `TARGET_CUSHION_ZERO`;
  - `LOSS_TWO_READS`, `LOSS_GAP_TOO_LONG` (1.2 s apart → no act);
  - `STALE_IGNORED`;
  - `STALE_PARTIAL` (a missing balance → not fresh → no act);
  - `BUFFER_LOSS` (acts at floor + 50, not at floor + 51);
  - `FUNDED_NO_TARGET`;
  - `WARN_ONCE`;
  - `LIVE_PNL_BUY`, `LIVE_PNL_SELL`, `LIVE_PNL_NO_RATE`;
  - `BEST_DAY_CAP` (40%, 6,000 before today → cap 4,000);
  - `BEST_DAY_BIWEEKLY_OFF`;
  - `DAYS_COUNT`;
  - `EARLY_SIZE`, `EARLY_HELD`, `EARLY_DAYEND`, `EARLY_FELLBACK`;
  - `RISK_CHAIN` (two sells 8 min apart chain, a third 12 min later doesn't);
  - `SHORT_SHARE`;
  - `NEWS_HOLD_TARGET`, `NEWS_NO_HOLD_LOSS`.

- [ ] **Step 1: Write the case file and the failing test runner.** `tests/guard_test.mjs` runs each case as
  `fn(...args)` and compares with `want` (deep equal, numbers to 1e-6).
- [ ] **Step 2: Run** `node tests/guard_test.mjs`. Expected: the new cases `FAIL`.
- [ ] **Step 3: Implement** the functions above.
- [ ] **Step 4: Run** `node tests/guard_test.mjs && bash tests/runall.sh t_dst`. Expected: all `ok`; `errors: none`.
- [ ] **Step 5: Commit** "Guard 3: rule math and shared cases".

### Task 4: The Finder watches every challenge account

**Files:**
- Modify: `index.html`. Create `<script id="guard">` right after `<script id="trade">`'s closing tag.
- Modify: `tests/mock.py`:
  - accounts: `CT_ACCTS = {4242: {...}, 5555: {...}}`, each `{"live": False, "balance": cents, "pos": [], "ord": [],
    "pnl": {positionId: {"gross", "net"}}}`;
  - 2121, 2124, 2187, 2111 and 2108 answer per `ctidTraderAccountId`. Account 4242 keeps today's `CT_TRADE` values, so the
    old suites don't change;
  - `ct_push(pt, payload)` sends to every open mock socket;
  - 2149 lists account 5555 when `opts["guard"]`.
- Test: `tests/t_guard.py` `part1`.

**Interfaces:**
- Consumes: `authOn`, `authApi` (journal Task 3); `ctCfg`, `ctOpen`, `CT_HOST`, `ctKeeperPull` (UI script); Task 3's
  functions.
- Produces:
  - `GD = {rules: {}, state: {}, rev, acct: {acctId: A}, mem: {id: mem}, log: [], on: false}`;
  - `A = {live, sock, syms: {symbolId: {name, lotSize, digits}}, bal, md, pos: [], ord: [], deals: [], snap: {positionId:
    {gross, net, px, at}}, ticks: {symbolId: {bid, ask, at}}, balAt, err}`. `deals` come from 2133, from the challenge's
    `startedAt`, at watch time and again after each close;
  - day start and peak: each fresh read runs `guardDayStart`/`guardPeak`, and changes are written through `guardState`;
  - the drift check: when the broker's 2187 total differs from the summed live P&L by more than 0.02% of start, log "Equity
    check off by $<n>" (at most once per 10 min);
  - `async gdLoad()`: `authApi("guardGet")` → `GD.rules`/`GD.state`. Called at start, then every 60 s when `rev` moves;
  - `async gdSock(live) → ws`: one guard socket per host, opened with `ctOpen(CT_HOST(live))`, then 2100 with `ctCfg()`.
    It reconnects after 3 s while any challenge is on;
  - `async gdWatch(acctId, live)`, in order:
    1. 2102;
    2. symbols (2114, 2116 for held symbols);
    3. 2124, 2121;
    4. 2127 for held symbols;
    5. 2187 every 2 s while positions are open (every 15 s otherwise);
    6. 2124 and 2121 again after every 2126 for that account.
  - `gdOnMsg(acctId, m)`: spots 2131 and executions 2126, routed by `payload.ctidTraderAccountId`;
  - `gdAcct(acctId) → {bal, eq, fresh, positions, orders}`:
    - `eq` = `bal` + the sum of `guardLivePnl` per position, else the snapshot `net`;
    - `fresh` = the socket is ready, `balAt` is set, and every position has a tick or a snapshot under 5 s old;
    - right after a reconnect, `fresh` stays false until 2121, 2124 and the first 2187 have all answered;
  - `gdStatus(id) → "watching" | "paused" | "not watching: <reason>"`. The reasons:
    - "log in to cTrader with trading allowed";
    - "this account isn't in your cTrader login";
    - "connection down".
- Rules:
  - the guard starts only when `authOn()` and `ctCfg()` is set;
  - it never touches `CTT` (the Trade page's socket) or `CT` (prices).

- [ ] **Step 1: Write the failing test** `part1` in `tests/t_guard.py`, with `opts["guard"]` on and two challenges seeded
  in the fake journal (`route_journal` from journal Task 3 also answers `guardGet`):
  - `TWO_ACCTS`: `GD.acct` has 4242 and 5555, each with its own balance.
  - `EQ_SUM`: a position with snapshot net 1200, then a pushed tick → `gdAcct(4242).eq` = balance + `guardLivePnl`.
  - `FRESH_TIMEOUT`: no tick or snapshot for 6 s (clock moved with `page.clock`) → `fresh` false.
  - `RECONNECT_NO_CLOSE`: the mock drops the socket; on reconnect 2124 answers before 2121 → `fresh` stays false until
    2121; no 2111 is logged.
  - `NOT_WATCHED`: a challenge on account 9999 → `gdStatus` is "not watching: this account isn't in your cTrader login".
  - `PAUSED`: `on: false` → no 2102 for it.
- [ ] **Step 2: Run** `bash tests/runall.sh t_guard`. Expected: `FAIL`s.
- [ ] **Step 3: Implement** the script, the mocks and the functions above.
- [ ] **Step 4: Run** `bash tests/runall.sh t_guard t_trade t_ct t_smoke`. Expected: `errors: none` in all.
- [ ] **Step 5: Commit** "Guard 4: the Finder watches challenge accounts".

### Task 5: The Finder acts: close all, block, gates

**Files:**
- Modify: `index.html` `<script id="guard">`.
- Modify: `cttPlace` (~11892) and `mxtPlace` (~11936): one line each, at the top, before the network call.
- Modify: `NC_KINDS` (~5908): add "Challenge". `ncPhoneHook`'s Phone column skips it (`noTg` on every item).
- Test: `tests/t_guard.py` `part2`.

**Interfaces:**
- Consumes: Task 4 (`GD`, `gdAcct`, the guard sockets); Task 3 (`guardRead`, `guardJudge`, `guardEarly`, `guardRiskChain`,
  `guardBestDay`, `guardNewsHold`); `authApi("guardState"/"guardBeat")` (Task 1).
- Produces:
  - `gdTick(acctId)`: runs on every spot, snapshot and execution for that account. It reads, judges, then acts.
  - `async gdCloseAll(id, why) → {closed: [], left: [{positionId, sym, err}]}`:
    - all 2111 (full volume) and 2108 requests go out in one burst (`Promise.allSettled`, no await between sends);
    - re-reads with 2124;
    - left positions are retried every 5 s until gone;
    - an error that says the position or order is gone counts as closed.
  - `gdHit(id, why)`:
    - writes the hit `{id: "<chId>:<why>:<dayKey>", at, why, eq, by: "finder"}` and `blocked {why, until}` through
      `guardState`;
    - `until`: target → "nextPhase"; daily and best day → `guardDayEnd`; max → "manual";
    - alerts once.
  - `guardGate(acctId | "mexc", o) → null | {text}`. `o = {lots | contracts, sym}`. It is checked first in `cttPlace` and
    `mxtPlace`: a gate result throws `new Error(text)`, and there is no "place anyway". The texts:
    - blocked: "Challenge guard: this account is blocked (<reason>)";
    - early mode, too big: "Challenge guard: only 0.01 lots until the days are done";
    - max lots: "Challenge guard: that would take open lots over <n>";
    - news window with `newsBan`: "Challenge guard: news window on <sym>";
    - best day: "Challenge guard: today's profit is at the best-day cap".
  - Orders from elsewhere: while blocked, `gdTick` cancels any pending order and closes any position. In early mode it
    closes what `guardEarly` lists.
  - Friday close: `friClose.on` at `friClose.at` PHT Saturday (`phtHM`) → `gdCloseAll(id, "friday")`. No block.
  - `guardNewsHold` true → the close waits for the window's end, polled every 10 s. Loss hits never wait.
  - Max risk per market: `guardRiskChain` closes just that group's positions.
  - News windows for the Mac: once an hour, `state.newsWin` (the next 7 days of windows for the challenge's markets) is
    written through `guardState`.
  - Inactivity: when `guardDays(...).idleDays` reaches 25, one alert per day: "<name>: no trade for <n> days. The firm
    closes the account at 30.".
  - MEXC: a venue adapter, The Finder only.
    - Equity comes from `MXT.asset`.
    - Positions are closed with the existing close path in `trCloseIt("mexc", r)`'s request (not the UI).
    - Orders are cancelled with the existing MEXC cancel request.
  - Alerts (`ncAdd`, kind "Challenge", `noTg: true`, banner and sound):
    - target: "Target reached on <name>: closed <n> trades at <equity>";
    - loss: "<Daily|Max> loss limit on <name>: closed <n> trades";
    - "Couldn't close <sym>: market closed. Trying every 5 seconds.";
    - "<name>: <limit> is <pct>% of the way";
    - "Target reached · days still needed: <n>";
    - "Not watching <name>: <reason>" (once per reason per day).
  - The log: each action is appended to `GD.log` and sent with the next `guardBeat {who: "finder", log}`. The beat runs every
    30 s while The Finder is open and logged in.

- [ ] **Step 1: Write the failing test** `part2`, all on demo account 4242 with the mock:
  - `TARGET_ONE_TICK`: start 100000, target 8000, cushion 20. Push a tick that takes equity to 108,020 → within 1 s the log
    holds 2108 for each order and 2111 for each position; every request was sent before the first reply; then `blocked.why`
    is "target". The bell has "Target reached on".
  - `LOSS_ONE_BAD_TICK`: a single tick below the daily floor followed by a normal one → no 2111.
  - `LOSS_TWO_TICKS`: two ticks 300 ms apart below the floor + buffer → closes all; `blocked.why` is "daily".
  - `CONFIRM_FAST`: one read below the line with no more ticks → the guard asks 2187 at once, and the answer confirms the hit
    within 1 s.
  - `BLOCK_GATE`: while blocked, `cttPlace` rejects with "Challenge guard: this account is blocked"; the ticket shows it; no
    2106 is logged.
  - `ELSEWHERE`: while blocked, the mock adds a position (as from the cTrader app) and pushes 2126 → the guard closes it.
  - `BOTH_CLOSE`: the mock answers 2111 with "POSITION_NOT_FOUND" → counted as closed, no "Couldn't close" alert, one hit.
  - `MARKET_CLOSED`: 2111 for one symbol fails with "MARKET_CLOSED" → the alert, then a retry after 5 s (clock moved)
    succeeds.
  - `WARN_ONCE_APP`: equity at 80% of the daily loss twice → one alert.
  - `FRIDAY`: the clock at Saturday 04:55 PHT with `friClose.at` "04:50" → closes all, no block.
  - `EARLY_MODE`: target hit with `minDays` 3 and 1 day done → "Target reached · days still needed: 2".
    - The next firm day: a 0.01-lot order passes the gate; 0.02 lots is refused.
    - The 0.01 position is closed 300 s after its open (clock moved).
  - `NEWS_HOLD`: a funded challenge with `newsBan` (closing banned) and a window covering EURUSD (`window.sitWins` back to
    a fake window) → the target close waits and then runs after the window; a max-loss hit in the window closes at once.
  - `TWO_KEPT_APART`: a hit on 5555 sends no request for 4242.
  - `PAUSE_STOPS`: `on: false` → crossing the target does nothing.
  - `NO_TG`: the "Challenge" items have `noTg`, and Notification settings shows no Phone checkbox for "Challenge".
- [ ] **Step 2: Run** `bash tests/runall.sh t_guard`. Expected: the part-2 checks `FAIL`.
- [ ] **Step 3: Implement** the functions and the two gate lines above.
- [ ] **Step 4: Run** `bash tests/runall.sh t_guard t_trade t_qt t_desk t_mexc t_sitout t_nc t_ncset t_smoke`. Expected:
  `errors: none` in all.
- [ ] **Step 5: Commit** "Guard 5: close all, block and gate".

### Task 6: The Challenge guard panel on the Trade page

**Files:**
- Modify: `index.html` `<script id="guard">` (render and bind), the CSS block (`.gd*` classes), the Trade page's sections.
  The chip goes into the Trade watch header (`twMount`) and the desk ticket (`dkTicketHost`).
- Test: `tests/t_guard.py` `part3`.

**Interfaces:**
- Consumes: Tasks 2–5 and the mockup board "Challenge guard".
- Produces:
  - `gdRender()` draws the panel `#gdPanel`, below the order ticket on the Trade page, with:
    - **Header:** "Challenge guard"; "Trade page · closes everything at your limits, so you don't have to".
    - **"YOUR CHALLENGES" list:** name, account, `gdStatus`, and the nearest limit's meter; "+ New challenge".
    - **The three meters (target, daily, max):** the money to each line, and the percent.
    - **"Rules for this challenge":**
      - chips for firm, program, phase and "PAYOUTS" (funded only), which fill the fields with `guardFromPreset`;
      - fields: "STARTING BALANCE", "PROFIT TARGET", "DAILY LOSS LIMIT" (with its basis select, "DAY RESETS AT" and the
        zone), "MAX LOSS" (Static / Trailing (end of day) / Trailing (highest balance) / Trailing (live)), "CLOSE AT THE
        TARGET", "CLOSE BEFORE A LOSS LIMIT", "TARGET BEFORE THE MINIMUM DAYS", "ALSO CLOSE ALL" (Fridays at …), "WHEN A
        LIMIT IS HIT", "WARN ME AT";
      - the unit switch % / $.
    - **"Other rules on this challenge":** one line per extra, from `guardExtrasFor`, with `guardDays`, `guardShort` and
      `guardBestDay` filled in.
    - **"Always-on guard" card:** Task 9 fills it; here it shows "Guard on in The Finder" and its last check.
    - **"What it did":** `GD.log` merged with `guardLog` lines, newest first, times with `phtHM`.
  - `gdSaveRules(id, fields)` → `authApi("guardPut")`, debounced 1 s; then `fetch("/guard/poke", {method: "POST"})` when
    `location.port === "8787"` (errors ignored).
  - Confirming a preset:
    - a challenge with `confirmed: false` shows each number with a "Confirm" tick;
    - "Turn the guard on" is disabled until all are ticked;
    - `presetChecked` null shows "Not checked yet" beside the firm chip; a date shows "Checked on <src host>, <date>".
  - "Start the next phase" (target block): asks for the phase, the account (from the cTrader account list) and the starting
    balance → new rules from `guardFromPreset`; the block is lifted; hits and log are kept.
  - Unblocking after a max-loss hit: a field "Type UNBLOCK to lift the block".
  - `gdChipHTML(acctId)`: the nearest limit, e.g. "Daily −$1,240 to go", in the Trade watch header and the desk ticket.
  - Phones: the panel stacks into one column under 700 px.
- Copy is the mockup's strings (see the spec and the canvas). Exact strings tested: "Challenge guard", "YOUR CHALLENGES",
  "Other rules on this challenge", "What it did", "Not checked yet".

- [ ] **Step 1: Write the failing test** `part3`:
  - `PANEL`: the Trade page shows `#gdPanel` with "YOUR CHALLENGES" and both seeded challenges.
  - `PRESET_FILL`: pick Alpha Capital, Pro 8%, Phase 1, start 100000 → the target field reads 8,000 (and 8% in % mode),
    and the daily basis reads "start-of-day balance".
  - `FUNDED_PAYOUT`: phase "funded" shows the PAYOUTS switch. On-demand lists the best day 40%; Bi-weekly doesn't.
  - `CONFIRM_REQUIRED`: a new challenge can't be turned on until every number is ticked.
  - `SAVE_PUT`: editing the target sends one `guardPut` (debounced) with the new value.
  - `NEXT_PHASE`: from a target block, start phase 2 on account 5555 with 100000 → `target` 5000, `acctId` 5555, `blocked`
    null, the old hit still in the log.
  - `UNBLOCK_TYPED`: after a max hit, typing "unblock" (any case) lifts it; anything else doesn't.
  - `CHIP`: `#trWatch` shows the chip text with "to go".
  - `PHONE`: at 390×844 the panel is one column and has no horizontal scroll.
- [ ] **Step 2: Run** `bash tests/runall.sh t_guard`. Expected: the part-3 checks `FAIL`.
- [ ] **Step 3: Implement** the panel, CSS and binds.
- [ ] **Step 4: Run** `bash tests/runall.sh t_guard t_trade t_desk t_mob t_smoke`. Expected: `errors: none` in all.
- [ ] **Step 5: Commit** "Guard 6: the Challenge guard panel".

### Task 7: The rule math in Python, pinned to core

**Files:**
- Create: `guard_rules.py` at the repo root, beside `server.py`.
- Create: `tests/guard_py_test.py`, run with `python3 tests/guard_py_test.py`.

**Interfaces:**
- Consumes: `tests/guard_cases.json` (Task 3), and Task 2's preset JSON shape.
- Produces Python functions with the same names, arguments and results as core, using dicts:
  - `guardDayKey(ch, now)`, `guardDayEnd`, `guardFloors`, `guardRead`, `guardJudge`, `guardLivePnl`;
  - `guardDayStart`, `guardPeak`, `guardDays`, `guardEarly`, `guardRiskChain`, `guardNewsHold`;
  - the Mac passes `state.newsWin` (written by The Finder, Task 5) as `guardNewsHold`'s `windows`.
  - Best day and short trades are not ported: the Mac doesn't gate orders.
- Rules: the standard library only (`zoneinfo`, `json`, `math`). Day keys use `zoneinfo.ZoneInfo(tz)`.

- [ ] **Step 1: Write the failing test** `tests/guard_py_test.py`:
  - it runs every case in `tests/guard_cases.json` whose `fn` is ported, prints `ok <name>` / `FAIL <name>`, and exits 1
    on any `FAIL`;
  - `PY_COVERS_ALL`: every case `fn` is either ported or in the not-ported list (`guardBestDay`, `guardShort`).
- [ ] **Step 2: Run** `python3 tests/guard_py_test.py`. Expected: `FAIL` (`No module named guard_rules`).
- [ ] **Step 3: Implement** `guard_rules.py`.
- [ ] **Step 4: Run** `python3 tests/guard_py_test.py && node tests/guard_test.mjs`. Expected: every line `ok` in both.
- [ ] **Step 5: Commit** "Guard 7: the rule math for the Mac, checked against core".

### Task 8: The always-on guard on the Mac

**Files:**
- Create: `guard.py`, imported by `server.py`.
- Modify: `server.py`:
  - `do_POST` handles `/guard/setup`, `/guard/poke` and `/guard/off`; `do_GET` handles `/guard/status`. All four take
    localhost origins only, like `/api/ct-token`;
  - `__main__` starts `guard.start()` in a daemon thread;
  - `auto_update_loop` restarts the server when `server.py`, `guard.py` or `guard_rules.py` changed.
- Test: `tests/guard_py_test.py` (add the engine cases, which use a fake socket and a fake site).

**Interfaces:**
- Consumes:
  - `guard_rules` (Task 7);
  - the journal actions `guardRev`, `guardGet`, `guardState`, `guardBeat`, `renew` (Task 1);
  - the keeper `get` by token (journal Task 2) → `{clientId, clientSecret, accessToken, expAt}`.
- Produces, in `guard.py`:
  - `class Ws`: a minimal WebSocket client over `ssl` + `socket` (text frames, masking, ping/pong, close), with
    `send(obj)`, `recv(timeout) → obj | None` and `close()`;
  - `class CtSession(ws_factory)`: 2100 → 2102 per account → 2124/2121/2127 → 2187 every 2 s with positions, plus the
    request/response matching by `clientMsgId`. The `ws_factory(host) → Ws`-like object lets tests inject a fake;
  - `class Guard(site, token_file="~/.finder-guard.json", http=urllib_post, ws_factory=Ws.open, clock=time.time)`, with:
    - `load_setup()` / `save_setup({site, token})`: writes the file with mode 600, holding only those two keys;
    - `api(action, body)`: POSTs to `site + "/api/journal"`. On 401 it sets `self.needs_login = True` and keeps the last
      rules;
    - `keeper()`: POSTs to `site + "/api/ct-keeper"` `{action: "get", token}` and keeps the login in memory only. On a
      cTrader "invalid token" error it calls again with `bad`;
    - `step()`: one loop pass:
      - beat every 30 s;
      - `guardRev` every 60 s, or at once after a poke, then `guardGet` when it moved;
      - read, judge and act for each `on` challenge with `venue == "ct"`, with the same rules as Task 5: the close burst,
        retries, "already gone" counting as closed, the news hold (from `state.newsWin`), closing positions and cancelling
        orders while blocked, early mode (`guardEarly`), Friday close (`friClose.at` in `Asia/Manila`), max risk per market
        (`guardRiskChain`), and day start and peak updates;
      - write hits and blocks through `guardState`, and log lines in the next beat;
      - `renew` once a day; after 3 failed days, log "Mac guard couldn't renew its login".
    - `poke()`, `status() → {on, needsLogin, lastBeat, watching: {id: status}, err}`.
  - `start()`: reads `~/.finder-guard.json`; with no file it idles and checks for one every 10 s.
  - The endpoints:
    - `/guard/setup {site, token}`: checks the token with `api("check")` → 200 `{ok: true}`, or 401;
    - `/guard/poke`: 204;
    - `/guard/off`: deletes the file and stops → 204;
    - `/guard/status`: the `status()` JSON. It never includes the token or cTrader values.
- Rules: no cTrader value or token is ever written to disk or printed. Log lines name accounts by `acctLogin`.

- [ ] **Step 1: Write the failing tests** in `tests/guard_py_test.py`. A `FakeCt` answers like `tests/mock.py`'s account
  handler (two accounts, settable balance and P&L, records 2111/2108). A `FakeSite` answers the journal and keeper actions.
  - `PY_WS_FRAMES`: a masked text frame round-trips through the encoder and decoder; sizes 10, 200 and 70000 bytes.
  - `PY_TARGET`: equity reaches target + cushion → one burst of 2108 and 2111, `blocked` "target" sent, a log line in the
    next beat.
  - `PY_LOSS_TWO_READS`: one read below the line → nothing; a second within 1 s → closes.
  - `PY_ALREADY_CLOSED`: 2111 answers "POSITION_NOT_FOUND" → counted as closed, one hit.
  - `PY_HEARTBEAT`: with the fake clock moved 95 s, 3 beats are sent with `who` "mac".
  - `PY_RULES_RELOAD`: `rev` moves → `guardGet` once; `rev` unchanged → no `guardGet`.
  - `PY_POKE`: `poke()` → `guardRev` on the next `step()`.
  - `PY_TOKEN_REFUSED`: `guardRev` answers 401 → `needs_login` true, and the target still closes with the old rules.
  - `PY_NO_DISK_SECRETS`: after a run, `~/.finder-guard.json` (in a temp HOME) has only `site` and `token`, mode 600. No
    file in the temp HOME contains the fake access token.
  - `PY_RENEW`: a day later → one `renew` call; the new token is saved.
  - `PY_EARLY`: early mode closes a 0.02-lot position, and a 0.01-lot one after 300 s.
  - `PY_FRIDAY`: the fake clock at Saturday 04:55 PHT with `friClose.at` "04:50" → closes all, no block.
  - `PY_BLOCKED_ELSEWHERE`: blocked, then a new position appears in the fake → closed on the next `step()`.
  - `PY_SERVER_ENDPOINTS`: start `server.py`'s Handler on a free port in a thread. Then:
    - `/guard/status` → 200 JSON without "token";
    - `/guard/setup` with `Origin: https://evil.example` → 403;
    - `/guard/poke` → 204.
- [ ] **Step 2: Run** `python3 tests/guard_py_test.py`. Expected: the new names `FAIL`.
- [ ] **Step 3: Implement** `guard.py` and the `server.py` changes.
- [ ] **Step 4: Run** `python3 tests/guard_py_test.py && python3 -c "import ast,sys;ast.parse(open('server.py').read())"`.
  Expected: every line `ok`, then no output.
- [ ] **Step 5: Commit** "Guard 8: the always-on guard on the Mac".

### Task 9: The Mac guard's status in The Finder

**Files:**
- Modify: `index.html` `<script id="guard">` (the "Always-on guard" card, the bell).
- Modify: `tests/mock.py`: `route_journal` beats and log (from Task 1's shapes); `**/guard/*` routes for `part4`.
- Test: `tests/t_guard.py` `part4`.

**Interfaces:**
- Consumes: `guardGet`'s `beats`, `guardLog` (Task 1); `/guard/setup`, `/guard/status` (Task 8).
- Produces:
  - `gdMacCard() → html`:
    - **running** (a `mac` beat under 3 min old): "Running on your Mac", "Last check" with the age (e.g. "2 seconds ago"),
      "cTrader login" "OK · renews by itself", "Up to date (changed <time>)";
    - **quiet**: red, "Mac guard quiet since <phtHM time>";
    - **needs login** (`status.needsLogin`, or the beat carrying `needsLogin`): "Mac guard needs you to log in again on the
      Mac";
    - **never set up**: the button "Turn on always-on guard", shown only when `location.port === "8787"` (The Finder opened
      on the Mac). Elsewhere: "Open The Finder on your Mac at localhost:8787 to turn it on";
    - always the line "Your Mac needs to stay on and online: set it to never sleep while plugged in.";
  - `gdMacSetup()`: POST `/guard/setup {site: kpUrl() base, token: authGet().token}` → success → the card goes to running
    after the next beat;
  - `gdMacWatch()`, every 30 s with `guardGet`:
    - a beat older than 3 min → one bell alert "Mac guard quiet since …". It is "warn" tone, or "down" with sound when a
      guarded account has open positions;
    - new Mac log lines since the last seen (`finder-guard-seen` in localStorage) → bell items "Mac guard: <text>";
    - a "couldn't renew" line → the card says so.

- [ ] **Step 1: Write the failing test** `part4`:
  - `MAC_RUNNING`: the fake `mac` beat is 10 s old → "Running on your Mac".
  - `MAC_QUIET`: the beat is 4 min old → the card shows "Mac guard quiet since", and one bell item.
  - `MAC_QUIET_OPEN_TRADES`: the same with an open position → the item's tone is "down".
  - `MAC_LOG_TO_BELL`: two Mac log lines → two bell items, not repeated after a reload.
  - `MAC_NEEDS_LOGIN`: the needs-login text.
  - `SETUP_BUTTON`: served on port 8787 (a test server on that port), clicking "Turn on always-on guard" POSTs `/guard/setup`
    with the token; on the test's default port the button is absent.
- [ ] **Step 2: Run** `bash tests/runall.sh t_guard`. Expected: the part-4 checks `FAIL`.
- [ ] **Step 3: Implement** the card, setup and watch.
- [ ] **Step 4: Run** `bash tests/runall.sh t_guard t_nc t_smoke`. Expected: `errors: none` in all.
- [ ] **Step 5: Commit** "Guard 9: the Mac guard's status in The Finder".

### Task 10: Notes, version, regression

**Files:**
- Modify: `CLAUDE.md`. Add a "Challenge guard" bullet under Key code areas, in the file's style, naming:
  - `GUARD_PRESETS`, `guardFromPreset`, `guardRead`, `guardJudge`, `guardLivePnl`;
  - `GD`, `gdWatch`, `gdCloseAll`, `guardGate`, `gdRender`, `gdMacCard`;
  - `guard.py`, `guard_rules.py`, `/guard/*`;
  - the tests `t_guard`, `tests/guard_test.mjs`, `tests/guard_py_test.py`;
  - the rule that the Mac never writes the cTrader login to disk.
- Modify: `tests/README.md`, if it lists suites.
- Run: `TZ=Asia/Manila bash bump-version.sh`.

- [ ] **Step 1: Update the notes**, then bump the version.
- [ ] **Step 2: Run** `node tests/guard_test.mjs && node tests/journal_test.mjs && node tests/keeper_test.mjs && python3 tests/guard_py_test.py`.
  Expected: every line `ok`.
- [ ] **Step 3: Run** `bash tests/runall.sh t_guard t_journal t_trade t_qt t_desk t_mexc t_sitout t_risk t_nc t_ncset t_ct t_keeper t_keeper_ui t_dst t_mob t_smoke`.
  Expected: `errors: none` in all.
- [ ] **Step 4: Commit** "Guard 10: notes and version", then push to `claude/loving-faraday-eva9zo`.
