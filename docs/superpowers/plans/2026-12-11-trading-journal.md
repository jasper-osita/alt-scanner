# Trading Journal Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A login that keeps Jas's trading (accounts, positions, orders, history, the journal) to his own devices. His rules ask once more at the order. A journal reads his habits from his real trades and his short notes.

**Architecture:**
- **Server:** a new Vercel function `api/journal.js` holds:
  - the login (passphrase → signed 30-day token);
  - the journal data, in the same private store the keeper uses.

  `api/_lib/` holds the shared token and store code. The keeper accepts the token in place of the passphrase.
- **App:**
  - `finder-auth` gates the trading UI and the cTrader/MEXC connections;
  - core gets DOM-free journal math;
  - a new `<script id="journal">` holds the journal state, the trade watcher, the three journal pages and the reminders;
  - the trade script gets `ruleGate` beside `sitGate`.

**Tech Stack:**
- the single-file PWA `index.html` (vanilla JS);
- Vercel Node functions (`@vercel/blob`, or Upstash Redis over REST);
- Playwright tests with mocks (`tests/runall.sh`, `tests/mock.py`);
- Node tests (`tests/*.mjs`).

**Spec:** `docs/superpowers/specs/2026-12-11-trading-journal-design.md`. Mockups: the design canvas artboards Journal, Journal-trade,
Journal-guard and Journal-day (https://claude.ai/artifact/CzLyyYsAivYdgtDQdWykv8). Read the spec's "Approved as written" and
"Calls made after the builder check" sections: they override earlier text.

## Global Constraints

- **Never read the whole of `index.html`** (~850 KB). Grep for a name, then read that range.
- **Core is DOM-free.** `<script id="core">` also runs in Node (`cloud/watch.mjs`). New core code touches no `document`,
  `localStorage`, `CTT`, `MXT` or `data` without a `typeof … !== "undefined"` guard.
- **Session clock only:**
  - session names come from `sessNameAt(ms)` (Task 5), built on `sessD`;
  - trading days come from `tdKey`;
  - display times with `phtHM`/`phtDay`;
  - never compare session times with plain PHT.
  - Reminder times are the one exception: plain PHT clock times, by spec.
- **Secrets:**
  - never log or print `FINDER_PASS`, session tokens, cTrader tokens or MEXC keys;
  - no secrets in code or commits;
  - test values are obvious fakes.
- **Orders:**
  - `ruleGate` and every journal hook never throw and never block or slow an order. Each is wrapped in try/catch.
  - "Place anyway" always works. Close (2111), amend (2110) and cancel (2108) are never asked.
  - Tests never place real orders.
- **Logged-out wipe:** credentials are wiped only by Log out, or when the server rejects the token (401). A device that
  simply has no token (fresh install, or Jas's devices before their first login) hides trading and doesn't connect
  cTrader/MEXC, but leaves stored credentials alone.
- **Store writes:** fit Vercel Hobby Blob limits:
  - at most one write per record per 5 s (debounced), flushed on `pagehide`;
  - requests with a valid token skip the attempt counters;
  - target under 50 writes on a busy day.
- **Copy:** plain language, sentence case, no jargon without a hint. Exact strings the spec fixes are quoted in the tasks.
- **Rules defaults:** `{pairRisk: 2, maxOpen: 2, sessions: ["Asia", "London"], sitOut: true}`.
- **Reminders defaults:** `{before: {on: false, at: "07:45"}, after: {on: false, at: "18:30"}}`.
- **Tests:**
  - Browser tests print `ok`/`FAIL` lines through `check()` and end with `print("errors:", F + errs[:4] or "none")`, like
    `tests/t_sitout.py`.
  - The new browser test is `tests/t_journal.py`. The Node tests are `tests/journal_test.mjs` and additions to
    `tests/keeper_test.mjs`; they print `ok <name>` / `FAIL <name>: why`.
- **Commits:**
  - Author: `git -c user.email=jasperosita18@gmail.com -c user.name="Jasper Osita" commit`.
  - The message ends with:
    ```
    Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
    Claude-Session: https://claude.ai/code/session_01LUZ3b8Y1ScjRHnvquC8LYF
    ```
- **Branch:** `claude/loving-faraday-eva9zo`. Push only there.

## Review Focus

1. **Every existing suite must still pass while logged in by default.** The mocks seed a valid `finder-auth` and fake
   `/api/journal` for all suites (Task 3); otherwise hiding trading breaks `t_trade`, `t_desk`, `t_qt` and others. Pinned in
   Task 3 (`DEFAULT_IN`) and in Task 13's regression.
2. **Offline, or the server down, while logged in.** The device stays logged in, the trading UI stays, and journal writes
   queue and send later. Pinned in Task 3 (`OFFLINE`) and Task 4 (`QUEUE`).
3. **A trade the app never saw open** (opened and closed while shut). It has no stop, so `R` and the plan score stay blank,
   and it is left out of R averages, but its money counts. Pinned in Task 5 (`NOSTOP`) and Task 9 (`NOSTOP_AVG`).
4. **A New York winter-time date** (December): an entry at 8:30 AM PHT is still "Off-hours", because Asia opens at 9 AM PHT.
   Pinned in Task 5 (`WINTER`).
5. **Two devices editing the same trade's different fields at once:** neither edit is lost. Pinned in Task 1 (`MERGE`).

---

### Task 1: The login and journal server (`api/journal.js`)

**Files:**
- Create: `api/_lib/auth.js` (pass check, token sign/verify, origin check).
- Create: `api/_lib/store.js` (generic store over Blob or Redis).
- Create: `api/journal.js`.
- Test: `tests/journal_test.mjs` (pattern of `tests/keeper_test.mjs`: fake Redis via `globalThis.fetch`, fake Blob via a
  test hook).

**Interfaces:**
- Produces, in `api/_lib/auth.js`:
  - `samePass(a, b) → bool`, timing-safe over sha256, as in `ct-keeper.js`;
  - `signToken(pass, {gen, days = 30, now = Date.now()}) → string`: base64url JSON `{iat, exp, gen}` + "." + base64url
    HMAC-SHA256. The key is `sha256(pass + ":finder-session")`;
  - `readToken(pass, token, now = Date.now()) → {iat, exp, gen} | null`: null when the signature is bad or the token
    expired;
  - `okOrigin(req) → bool`: the same rule as `ct-keeper.js` (same host, or `http://localhost:8787` /
    `http://127.0.0.1:8787`).
- Produces, in `api/_lib/store.js`: `storeFor(prefix = "journal/") → null | {kind, read(path) → {v, etag}, write(path, v,
  etag) → bool, change(path, fn) → next | null, count(k) → n, uncount(k)}`.
  - Blob: the same create-only / `ifMatch` semantics as `ct-keeper.js` `blobStore`. The test hook is
    `globalThis.__JOURNAL_BLOB__`.
  - Redis: keys `prefix + path`. `change` does compare-and-set with a Lua script on a `_rev` counter stored inside the JSON.
  - Env vars are the same as the keeper (`KV_REST_API_URL`/`UPSTASH_REDIS_REST_URL` + token, else `BLOB_STORE_ID` /
    `BLOB_READ_WRITE_TOKEN`).
- Produces, the HTTP API: `POST /api/journal` with JSON body.
  - `{action: "login", pass}` → `200 {token, exp}`.
    - Counted per IP and overall like the keeper: 10 per IP, 100 overall per hour, then 429 "Too many wrong passphrases.
      Try again in an hour.".
    - A wrong passphrase → 403 "That passphrase didn't work.".
  - Every other action carries `token`. A missing, bad, expired or old-`gen` token → 401 "Log in again.".
    - `check` → `{ok: true, exp}`.
    - `logoutAll` → adds 1 to `gen` in `auth/gen.json` → `{ok: true}`.
    - `get {months: ["2026-12", …]}` → `{settings, trades: {id: rec}, days: {key: rec}, open: {…}}`.
    - `put {trades?: {id: fields}, days?: {key: fields}, settings?: fields, open?: {id: fields|null}, cancelled?: [entries]}`
      → `{ok: true}`. This is one batched write path; the app sends everything queued in one call.
  - Field-wise merge: each record keeps `_t: {field: ms}`. An incoming field wins only if its `t` (sent as
    `fields._t[field]`, else the server's now) is ≥ the stored one. `open[id] = null` deletes. Trades are filed by `month`
    (`fields.month`, `"YYYY-MM"`, required on first write) into `trades-YYYY-MM.json`; days by `key` month into
    `days-YYYY-MM.json`.
  - 503 with the keeper's set-up messages when there's no store or `FINDER_PASS` is under 12 characters. 405 for non-POST,
    except OPTIONS (204 for an allowed origin). `Cache-Control: no-store` always.

- [ ] **Step 1: Write the failing tests** in `tests/journal_test.mjs`:
  - `LOGIN_OK` (token returned; `readToken` gives `gen` 0, `exp` ≈ now + 30 days);
  - `LOGIN_BAD` (403);
  - `LOGIN_LIMIT` (the 11th wrong try from one IP → 429; a right one after 3 wrong ones succeeds and gives back the count);
  - `TOKEN_EXPIRED` (a token signed 31 days ago → 401);
  - `TOKEN_OTHER_PASS` (a token signed with another pass → 401);
  - `LOGOUT_ALL` (after `logoutAll`, the old token → 401 and a new login works);
  - `PUT_GET` (put a trade with `month` "2026-12" and a day "20800" → `get {months: ["2026-12"]}` returns both);
  - `MERGE` (two puts racing on the same trade, one setting `why`, the other `stars`, both persist; an older `_t.why`
    doesn't overwrite a newer one);
  - `OPEN_DELETE` (`open[id] = null` removes it);
  - `NO_COUNTER_ON_TOKEN` (100 `check` calls with a valid token make 0 counter writes);
  - `ORIGIN` (`Origin: https://evil.example` → 403);
  - `REDIS_AND_BLOB` (`PUT_GET` and `MERGE` pass on both stores).
- [ ] **Step 2: Run** `node tests/journal_test.mjs`. Expected: fails (`Cannot find module '../api/journal.js'`).
- [ ] **Step 3: Implement** `api/_lib/auth.js`, `api/_lib/store.js` and `api/journal.js` to the interfaces above.
- [ ] **Step 4: Run** `node tests/journal_test.mjs`. Expected: every line `ok`, no `FAIL`.
- [ ] **Step 5: Commit** "Journal 1: login and journal server".

### Task 2: The keeper takes the token

**Files:**
- Modify: `api/ct-keeper.js`, the handler only (from `module.exports = async (req, res) =>`); renewal and storage are
  untouched.
- Test: `tests/keeper_test.mjs` (add cases).

**Interfaces:**
- Consumes: `readToken`, `samePass` from `api/_lib/auth.js`; `storeFor("journal/")` from `api/_lib/store.js` (to read
  `auth/gen.json`).
- Produces:
  - `get` and `seed` accept `{token}` in place of `{pass}`, valid when `readToken` succeeds and its `gen` equals the stored
    `gen` (missing file = 0).
  - A token request skips `count`/`uncount`.
  - `forget` still requires `pass`.
  - A bad token → 401 "Log in again.".

- [ ] **Step 1: Write the failing tests:**
  - `KEEPER_TOKEN_GET` (a valid token borrows the login);
  - `KEEPER_TOKEN_SEED`;
  - `KEEPER_TOKEN_OLD_GEN` (401 after `gen` goes up);
  - `KEEPER_TOKEN_FORGET_REFUSED` (403/401: `forget` needs the passphrase);
  - `KEEPER_TOKEN_NO_COUNT` (no `ct:fail:*` keys written).
- [ ] **Step 2: Run** `node tests/keeper_test.mjs`. Expected: the new names `FAIL`, the old ones `ok`.
- [ ] **Step 3: Implement** the token branch in the handler.
- [ ] **Step 4: Run** `node tests/keeper_test.mjs && node tests/journal_test.mjs`. Expected: all `ok`.
- [ ] **Step 5: Commit** "Journal 2: the keeper takes the login token".

### Task 3: Logging in and out on a device

**Files:**
- Modify: `index.html`:
  - UI script, near the keeper client (`KP_KEY` ~2560): auth state and client;
  - the top bar (`.topbar .actions` ~1281): a Log in / account button;
  - the Connect cTrader dialog (~6700): keeper calls use the token.
- Modify: `tests/mock.py`:
  - `journal_state()` + `route_journal(ctx, st)` in the style of `route_keeper`;
  - `setup()` seeds a logged-in device and routes the fake journal for every suite.
- Test: `tests/t_journal.py` `part1`.

**Interfaces:**
- Produces:
  - `AUTH_KEY = "finder-auth"`;
  - `authGet() → {token, exp} | null`, read from localStorage, else from sessionStorage when "keep me logged in" was off;
  - `authOn() → bool` (a token exists and `exp > now`);
  - `jnApiUrl() → string`: `kpUrl()`'s base + `/api/journal`, so the Mac app reaches the Vercel site the same way;
  - `async authApi(action, body = {}) → json`. It adds `token` and throws `{status}` on non-2xx. On 401 it calls
    `authLogout({server: true})`;
  - `async authLogin(pass, keep = true) → void`: login → store the token → `ctKeeperJoin` by token when the device borrows
    the shared login → `authApply()`;
  - `async authLogout({all = false, server = false} = {}) → void`. With `all` it first calls `logoutAll`. It removes
    `AUTH_KEY`, `CT_KEY`, `CT_OAUTH`, `CT_AUTO`, `KP_KEY`, `MXT_KEY` and `TR_KEY`'s log; clears the journal cache (Task 4's
    `jnWipe()`) and the trade watch history; closes the price and trading sockets; and reloads;
  - `authApply() → void`: sets `body.authoff` when `!authOn()` and calls Task 4's hide hooks. Called on start and after login/logout;
  - `authCheckLoop()`: `check` on start and every 60 min while open. A network error leaves the device as it is; 401 logs
    out.
- The keeper client:
  - `ctKeeper()` sends `{token}` instead of `{pass}` when `authOn()`;
  - after login, `KP().pass` is removed (the device no longer keeps the passphrase).
- Copy:
  - top bar when logged out: button "Log in";
  - logged in: "Logged in · N days left" with a menu: "Log out", "Log out all devices";
  - dialog title "Log in to your trading"; field "Passphrase"; checkbox "Keep this device logged in for 30 days" (ticked);
    button "Log in"; hint "The passphrase you set as FINDER_PASS in Vercel.";
  - phones: the same control sits in the top bar and as an item in the More sheet ("Log in" / "Log out").
- The mocks:
  - `journal_state()` = `{"pass": "correct horse 42", "gen": 0, "tokens": set(), "store": {"settings": {}, "trades": {},
    "days": {}, "open": {}, "cancelled": []}, "puts": 0, "down": False}`;
  - the fake answers `login`/`check`/`logoutAll`/`get`/`put` like Task 1; `down` → abort the request (network error);
  - `setup()` adds an init script that sets `localStorage["finder-auth"] = {"token": "test-token", "exp": now + 20 days}`
    unless `window.__noAuth` was set by an earlier init script, and routes `**/api/journal`. The fake accepts `"test-token"`.

- [ ] **Step 1: Write the failing test** `part1` in `tests/t_journal.py`. `setup_nofake_auth` = an init script that sets
  `window.__noAuth = true` before `setup()`.
  - `DEFAULT_IN`: with the default mocks, `authOn()` is true and `body.authoff` is absent.
  - `LOGGED_OUT`: with `__noAuth`, `body.authoff` is set and the top bar shows "Log in".
  - `LOGIN`: type "correct horse 42" → `authOn()`; `localStorage["finder-keeper"]` holds no `pass`; the keeper fake got a
    request with `token`.
  - `LOGIN_BAD`: a wrong passphrase shows "That passphrase didn't work." and stays logged out.
  - `NOKEEP`: unticked → the token is in sessionStorage, not localStorage.
  - `LOGOUT`: Log out → after the reload, none of `finder-auth`, `finder-ctrader`, `finder-keeper`, `finder-mexc-trade`
    exist.
  - `LOGOUT_ALL`: the fake's `gen` is 1 afterwards.
  - `REJECTED`: the fake rejects the token at `check` → the device logs out (keys gone).
  - `OFFLINE`: `down = True` at start → still logged in, keys kept.
  - `NOTOKEN_KEEPS`: `__noAuth` with a `finder-ctrader` value preset → after load the value is still there, and no cTrader
    socket was opened.
- [ ] **Step 2: Run** `bash tests/runall.sh t_journal`. Expected: `FAIL` lines for part 1.
- [ ] **Step 3: Implement** the auth state, dialog, top bar control, keeper token use, the check loop and the mocks.
- [ ] **Step 4: Run** `bash tests/runall.sh t_journal t_keeper t_keeper_ui t_ctkeep t_smoke`. Expected: `errors: none` in
  all.
- [ ] **Step 5: Commit** "Journal 3: logging in and out".

### Task 4: What a logged-out device hides and stops

**Files:**
- Modify: `index.html`:
  - CSS: `body.authoff` rules;
  - `renderNav`/`PAGES` (Trade hidden);
  - `goPage` (redirect to a login card);
  - `twMount`, `trAcctChip`/`trAcctPop`, the Sell/Buy buttons (`dkQtWant`/`dkQtSync`), the position tool's order buttons,
    the desk ticket (`dkTicketHost`), `riskPositions`/`sitTick` checks of real positions;
  - the connection starters (`ctConnect`, `cttConnect`, `mxtRefresh`);
  - the Connect cTrader / MEXC key settings;
  - the macro boards' empty state;
  - phones: the bottom bar and More sheet entries for Trade and Journal.
- Test: `tests/t_journal.py` `part2`.

**Interfaces:**
- Consumes: `authOn()`, `authApply()` (Task 3).
- Produces:
  - `authGate(what) → bool`: true when logged in. When not, it returns false; the callers above return early or render a
    `authCardHTML(title)` card;
  - `authCardHTML(title) → string`: the title (e.g. "Your trading is private"), the line "Log in to see your accounts,
    trades and journal.", and a "Log in" button.
- Rules:
  - logged out: `ctConnect`, `cttConnect` and `mxtRefresh` return without connecting;
  - the forex/metals/indices boards show "Log in to see forex, metals and indices." instead of their scan;
  - crypto boards, Charts (crypto), the calendar, Fundamentals and the market brief work as before.

- [ ] **Step 1: Write the failing test** `part2` (with `__noAuth`):
  - `HIDDEN`: there's no nav button `[data-go=trade]`; `#trWatch` is absent on Charts; the account chip and Sell/Buy
    (grep their ids) are absent; `goPage('trade')` shows the card text "Log in to see your accounts, trades and journal.".
  - `NO_SOCKETS`: the cTrader mock saw 0 connections; no `/proxy/mexc-priv` requests.
  - `MACRO_MSG`: the forex overview shows "Log in to see forex, metals and indices.".
  - `PUBLIC_OK`: Overview crypto boards render rows; Calendar renders.
  - `NO_RISK_POS`: `riskPositions()` returns `[]`.
  - `BACK_IN`: log in → the Trade nav appears and the cTrader mock sees a connection.
- [ ] **Step 2: Run** `bash tests/runall.sh t_journal`. Expected: part 2 `FAIL`s.
- [ ] **Step 3: Implement** `authGate`, `authCardHTML`, the CSS and the early returns.
- [ ] **Step 4: Run** `bash tests/runall.sh t_journal t_trade t_desk t_qt t_risk t_sitout t_macro t_smoke`. Expected:
  `errors: none` in all.
- [ ] **Step 5: Commit** "Journal 4: logged out hides your trading".

### Task 5: Journal math in core

**Files:**
- Modify: `index.html` `<script id="core">`, after `tdKey` (~3097).
- Test: `tests/t_journal.py` `part3` (page.evaluate on synthetic input, no network).

**Interfaces:**
- Produces (all pure, DOM-free):
  - `SESS_NAMES = [["Asia", 8, 12], ["London", 12, 18], ["London lunch", 18, 19.5], ["Pre-NY", 19.5, 21.5], ["NY AM", 21.5,
    24], ["NY PM", 0, 4]]`, in session-clock hours;
  - `sessNameAt(ms) → string`: one of those names, or "Off-hours" (4–8).
    - Move `DK_SESS` in the desk script to use `SESS_NAMES` (same values; desk behaviour unchanged).
  - `jnR(net, riskMoney) → number | null`: null when `!(riskMoney > 0)`.
  - `jnExcursion(k, dir, entry, risk, opened, closed) → {best, bestAt, worst, worstAt, mfeR, maeR} | null`:
    - `k` = candles `[t, o, h, l, c]` (ms open times);
    - only candles overlapping `[opened, closed]` count;
    - `dir` "buy"/"sell";
    - `risk` = |entry − stop| in price, or null → R fields null;
    - `best` = the highest high (buy) or lowest low (sell); `worst` the opposite; times are the candle open time;
    - `mfeR = (best − entry)/risk` for a buy (sign flipped for a sell); `maeR` ≤ 0 likewise.
  - `jnKept(R, mfeR) → number | null`: `R / mfeR` when `mfeR > 0`, else null.
  - `jnChecks(rec, rules) → [{k, ok: true|false|null, text}]`, the six checks in this order:
    1. `setup`: `rec.setup` object → ok; `null` → false; `"unknown"` → null.
    2. `session` in `rules.sessions`.
    3. `pairRiskPct ≤ rules.pairRisk` (null when unknown).
    4. `openAtEntry + 1 ≤ rules.maxOpen`.
    5. `stopSrc === "placed"`, or `"seen"` with `stopAt − opened ≤ 60e3`; null when there's no stop.
    6. `news.state` not "sit"/"careful" (when `rules.sitOut`; else ok).

    Texts:
    - "A scanner setup: NBB, A-grade" / "No scanner setup" / "Scanner not running: setup unknown";
    - "Entered in London" / "Entered in Pre-NY, outside Asia and London";
    - "Risk 1.0%: under your 2% limit" / "Risk 2.6% on EUR/USD: over your 2% limit";
    - "No more than 2 trades open" / "3 trades open at entry";
    - "Stop set before the trade" / "Stop added later" / "No stop known";
    - "No sit-out or careful window" / "Placed during a sit-out (Fed week)".
  - `jnPlanScore(checks) → {score: 0–100 | null, of: n}`: `round(100 × passed / known)`, where `known` = checks whose `ok`
    isn't null; `null` when `known` is 0.
  - `jnDayKey(ms, box) → number`:
    - `box === "after"` → `tdKey(ms)`;
    - `box === "before"` → `tdKey(ms + 4 × 3600e3)` when the session-clock hour of `ms` is in [4, 8), else `tdKey(ms)`.
  - `jnStreak(daysDone, todayKey, isClosedDay) → number`: count back from today (or yesterday, if today isn't done yet)
    over consecutive day keys. A key with After done counts. A weekend key (from `tdKey` → session-clock weekday Sat/Sun),
    or one where `isClosedDay(key)` is true, is skipped. Anything else ends the streak.

- [ ] **Step 1: Write the failing test** `part3`:
  - `SESS_SUMMER`: `sessNameAt` of 2026-07-15 at 08:30 PHT → "Asia"; 18:30 → "London lunch"; 03:00 → "NY PM".
  - `WINTER`: 2026-12-11 08:30 PHT → "Off-hours"; 09:30 → "Asia"; 19:00 → "London"; 01:30 → "NY AM".
  - `EXC_BUY`: candles where the high 4104.6 is at t3 and the low 4089.3 at t1. Entry 4091.2, risk 4.8 → `mfeR` 2.79 (±0.01),
    `maeR` −0.40, `bestAt` t3.
  - `EXC_SELL`: the mirror → the signs flip.
  - `EXC_NORISK`: risk null → `mfeR` null, `best` set.
  - `NOSTOP`: `jnR(25, null)` → null; `jnChecks` with no stop → check 5 `ok` null and `jnPlanScore` `of` 5.
  - `SCORE`: all ok → 100; 4 of 6 → 67; setup "unknown" with the other 5 ok → 100 of 5.
  - `DAYKEY`: `jnDayKey(2026-12-11 08:45 PHT, "before")` = `tdKey` of 2026-12-11 10:00 PHT. In winter, 08:45 is session
    hour 7:45, in [4, 8), so it is pushed into today. `jnDayKey(2026-12-12 03:00 PHT, "after")` = `tdKey(2026-12-11 12:00
    PHT)`.
  - `STREAK`: done Mon–Fri; today is Mon (not done yet) → 5; the weekend is skipped; a Wednesday missing → 2.
- [ ] **Step 2: Run** `bash tests/runall.sh t_journal`. Expected: part 3 `FAIL`s.
- [ ] **Step 3: Implement** the functions in core.
- [ ] **Step 4: Run** `bash tests/runall.sh t_journal t_desk t_dst` and
  `node -e "require('./cloud/watch.mjs')" 2>&1 | head -3` (or the repo's existing core-in-Node check, if `cloud/watch.mjs`
  needs args: grep `runInContext` and evaluate core alone). Expected: `errors: none`, and core loads in Node without errors.
- [ ] **Step 5: Commit** "Journal 5: journal math in core".

### Task 6: The journal's state, cache and batched saving

**Files:**
- Modify: `index.html`: add `<script id="journal">` after `<script id="focus">` and before the SW registration.
- Test: `tests/t_journal.py` `part4`.

**Interfaces:**
- Consumes: `authApi`, `authOn` (Task 3).
- Produces:
  - `JN = {settings, trades: {}, days: {}, open: {}, cancelled: [], loaded: new Set(), q: {trades: {}, days: {}, settings:
    null, open: {}, cancelled: []}, qAt: 0, err: ""}`;
  - `JN_RULES_DEF` and `JN_REM_DEF` (the Global Constraints defaults);
  - `jnRules() → rules`, `jnRem() → reminders` (settings merged over the defaults);
  - `async jnLoad(months: string[]) → void`: IndexedDB `finder-cache` key `jn|<month>` first, then the server, then saved
    back; the month of `Date.now()` plus the ones asked for;
  - `jnPut(kind, id, fields) → void`. `kind` is "trades", "days", "settings", "open" or "cancelled". It updates `JN` at once,
    stamps `fields._t[f] = Date.now()` for each field, merges into `JN.q`, and schedules `jnFlush()` in 5 s (one timer);
  - `async jnFlush() → void`: one `put` with all of `JN.q`. On a network error it keeps the queue in IndexedDB (`jn|queue`)
    and retries after 60 s and on `online`. On success it clears it. `pagehide` → `navigator.sendBeacon` of the queue,
    falling back to a `fetch` with `keepalive`;
  - `jnWipe() → void`: clears `JN` and every `jn|*` cache key (used by `authLogout`);
  - `jnTradeId(venue, live, acct, positionId) → string`: `${venue}:${live ? "live" : "demo"}:${acct}:${positionId}`;
  - `jnMonth(ms) → "YYYY-MM"` in PHT.

- [ ] **Step 1: Write the failing test** `part4`:
  - `BATCH`: 10 `jnPut("trades", id, {why: …})` calls inside 1 s → after 6 s the fake saw exactly 1 `put`, carrying the
    last value.
  - `QUEUE`: `down = True`, put, then wait 6 s → 0 puts arrived and `jn|queue` exists; `down = False` + dispatch `online` →
    1 put, and the queue is cleared.
  - `RELOAD_CACHE`: put and flush, reload with the fake's `get` delayed 5 s → `JN.trades[id].why` is present before the
    `get` returns.
  - `PAGEHIDE`: put, then dispatch `pagehide` → the fake receives the queued data.
  - `RULES_DEF`: `jnRules()` deep-equals the default rules.
- [ ] **Step 2: Run** `bash tests/runall.sh t_journal`. Expected: part 4 `FAIL`s.
- [ ] **Step 3: Implement** the script.
- [ ] **Step 4: Run** `bash tests/runall.sh t_journal t_cache t_smoke`. Expected: `errors: none`.
- [ ] **Step 5: Commit** "Journal 6: journal state, cache and batched saving".

### Task 7: Seeing trades: open positions, closes, history, best and worst

**Files:**
- Modify: `index.html` `<script id="journal">`.
- Modify: the trade script: `cttPlace` (~11892), `mxtPlace` (~11936), `qtPlace` (~12438). After a successful send, each
  records `jnPlaced(sym, order)`, wrapped in try/catch.
- Test: `tests/t_journal.py` `part5`, using the cTrader trading mock as `t_trade.py` does (positions, deals 2133, spots) and
  `setup_mexc`.

**Interfaces:**
- Consumes:
  - `jnPut`, `jnTradeId`, `jnMonth` (Task 6);
  - core `sessNameAt`, `jnExcursion`, `jnR` (Task 5);
  - `sitFor`/`sitWins`, `trName`;
  - `CTT.positions`, `CTT.info.balance`, `CTT.acct`, `CTT.live`, `cttSpec`, `MXT.positions`, `mxtDetail`, `ctKlines`, the
    crypto klines function used by Charts for MEXC (grep `mxKlines` or `klinesNet`);
  - `data.all` rows' `models` and `data.at`, `MACRO.rows`/`MACRO.at`, `FC` (Focus top groups and day top 3).
- Produces:
  - `jnPlaced(sym, o) → void`: remembers `{sym, side, sl, at}` for 2 minutes, so the next new position on `sym` gets
    `stopSrc: "placed"`;
  - `jnRiskMoney(sym, venue, entry, stop, volume) → number | null`: |entry − stop| × size × value per price unit. cTrader
    uses `cttSpec` (lot size, pip value); MEXC uses contract size.
  - `jnOpenCount(live) → number`: real open trades, cTrader live + MEXC when `live`; demo counts cTrader demo only (spec
    call);
  - `jnPairRisk(sym, venue, excludeId) → {pct, unknown: bool}`: the sum over open trades on the same symbol of the risk they
    carry now (current stop; a stop at breakeven or better = 0). A trade with no stop sets `unknown`.
  - `jnSetupAt(sym, at) → {model, grade} | null | "unknown"`:
    - `"unknown"` unless this device has a scan covering `sym` (in `data.all` or `MACRO.rows`) whose `at` is within 2 h
      before `at`;
    - `null` when covered with no model;
    - else the first `r.models` entry of NBB/V-Trade (A-grade first).
  - `jnSeeOpen() → void` (every 15 s while logged in): for each new position, `jnPut("open", id, {…})` with `sym, name,
    venue, live, acct, dir, opened, entry, volume, stop, stopSrc, stopAt, balance, riskMoney, riskPct, pairRiskPct, session,
    openAtEntry, setup, aots, news: {state, label}, focus, askedOnce` (from Task 8's pending ask, if any).
    - A stop that first appears, or widens, updates `stop`/`stopAt` once (first appearance only) or sets `stopMoved: true`.
    - A position present at the first look after start, with no `open` entry, gets `stopSrc: "seen"` and its current
      values.
  - `async jnSyncClosed(days = 90) → void` (on start, after `twLoadHist`, and every 60 s while a position is open):
    - reads cTrader deals (2133, a week per request, like `twLoadHist`; reuse its parsing, extracted into
      `twDealRows(deals)` if needed) and MEXC history since `JN.settings.syncedTo` (else `days` back);
    - for each closed trade, merges `open[id]` (if any) with the close (`closed, exit, net, ccy, R`), writes
      `jnPut("trades", id, {...rec, month: jnMonth(closed)})`, deletes `open[id]`, and queues it for `jnCalcRan`;
    - sets `syncedTo`;
    - never fetches deals twice in one minute: it shares `twLoadHist`'s result when that is under 60 s old.
  - `async jnCalcRan(id) → void`: fetches 1m candles over `[opened, closed]` (5m when longer than 3 days), runs
    `jnExcursion`, and writes `best, bestAt, worst, worstAt, mfeR, maeR, kept`. At most 2 in flight; failures retry on the
    next sync.

- [ ] **Step 1: Write the failing test** `part5`:
  - `OPEN_PLACED`: place a buy on EURUSD with SL through `cttPlace` (mock) → the position appears → `JN.open[id].stopSrc`
    is "placed" and `stop` equals the SL; `riskPct` is 1.0 ±0.05 for the mock's balance and size (set them so that's
    true); `session` = `sessNameAt(opened)`.
  - `OPEN_SEEN`: a position present at start with SL → `stopSrc` "seen".
  - `MOVED`: widen the mock position's stop → `stopMoved` true, `stop` unchanged.
  - `PAIR_RISK`: two open EURUSD trades, one with its stop at breakeven → `jnPairRisk` counts only the other; a third with
    no stop → `unknown` true.
  - `OPEN_COUNT`: one cTrader live trade + one MEXC trade → `jnOpenCount(true)` = 2; a demo-only trade isn't counted in
    live.
  - `SETUP_UNKNOWN`: no scan rows → `jnSetupAt` "unknown"; a row with an A-grade NBB scanned 30 min before → `{model:
    "NBB", grade: "A"}`.
  - `CLOSE`: the mock closes the position (deal with `closePositionDetail`) → after `jnSyncClosed`, `JN.trades[id]` has
    `R` = net ÷ `riskMoney` and `month`; `JN.open[id]` is gone.
  - `HISTORY_ONLY`: a deal pair with no `open` entry → a record with `stop` null and `R` null, with `net` set.
  - `RAN`: mock 1m candles around the trade → `mfeR`/`maeR` match `jnExcursion` on the same candles.
  - `NEVER_THROWS`: with `jnPut` replaced by a throwing stub, `cttPlace` still sends 2106.
- [ ] **Step 2: Run** `bash tests/runall.sh t_journal`. Expected: part 5 `FAIL`s.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `bash tests/runall.sh t_journal t_trade t_mexc t_qt`. Expected: `errors: none`.
- [ ] **Step 5: Commit** "Journal 7: seeing trades open and closed".

### Task 8: Your rules ask once more (`ruleGate`)

**Files:**
- Modify: `index.html` trade script:
  - beside `sitGate` (~11781): `ruleGate`;
  - every place `sitGate` is consulted for a new order: `trSubmit` (~12052, ~12747), `qtUpdate`/`qtPlace` (~12421,
    ~12451), the position tool (~12678, ~12710), and the desk ticket, which is the same `trSubmit`.
- Test: `tests/t_journal.py` `part6`.

**Interfaces:**
- Consumes: `sitGate`, `jnRules`, `jnPairRisk`, `jnOpenCount`, `jnRiskMoney`, `sessNameAt`, `trSizeCalc`'s risk, `jnPut`
  (for `cancelled`).
- Produces: `ruleGate(sym, o) → null | {rules: [{k, text}], ask, note}`. It never throws. `o = {side, lots|contracts,
  price, sl, venue}`.
  - `pair`:
    - "Over your 2% limit on EUR/USD: 1.5% here + 1.1% open = 2.6%";
    - "EUR/USD already has a trade with no stop, so its risk is unknown";
    - "No stop on this order".
  - `open`: "2 trades already open (your limit is 2)".
  - `session`: "Outside Asia and London (now: Pre-NY)". The names come from `rules.sessions` joined with " and ".
  - `news`: `sitGate(sym).text`.
  - `ask`: `"Sell anyway: 3 rules broken"` / `"Buy anyway: 1 rule broken"`.
  - `note`: `"Asked once more: " + keys`.
- Wiring:
  - wherever `sitGate` arms today, `ruleGate` arms instead. Its rules include the sit-out, and the label is `ask`;
  - the warning area lists each rule on its own line;
  - a second click within the arm places, and stores `{sym, rules: keys, at}` as the pending ask that `jnSeeOpen` attaches
    as `askedOnce: {rules, placed: true}`;
  - an arm that expires, or a Cancel, writes `jnPut("cancelled", …, {sym, rules, at, day: tdKey(at)})`.
- Rules from `jnRules()`. With `rules.sitOut` false, the sit-out isn't asked.

- [ ] **Step 1: Write the failing test** `part6`, with the cTrader mock and `trCfg().confirm` off. Set the session clock with
  the page clock (as `t_sitout` does) to a Pre-NY time; 2 positions open (one EURUSD at 1.1% risk); a ticket on EURUSD at
  1.5% risk:
  - `ASK3`: the first click → no 2106; the button reads "Buy anyway: 3 rules broken"; the warning contains all three lines
    above.
  - `PLACE`: the second click → 1 new 2106; the new position's `JN.open[id].askedOnce.placed` is true with 3 rules.
  - `CANCEL`: arm, let it expire (move the arm time back) → `JN.q.cancelled` has 1 entry with the rules.
  - `CLEAN`: London time, 0 open, 1% risk → one click sends.
  - `QUICK`: `qtPlace('buy')` asks the same way.
  - `TOOL`: the position tool asks the same way.
  - `NOSITOUT`: `jnPut("settings", "s", {rules: {...JN_RULES_DEF, sitOut: false}})` with a sit-out stub → no news rule.
  - `CLOSE_FREE`: closing a position sends 2111 on the first click.
  - `THROWS_SAFE`: with `jnPairRisk` throwing, a clean order still sends.
- [ ] **Step 2: Run** `bash tests/runall.sh t_journal`. Expected: part 6 `FAIL`s.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `bash tests/runall.sh t_journal t_sitout t_trade t_qt t_desk t_mexc`. Expected: `errors: none`.
- [ ] **Step 5: Commit** "Journal 8: your rules ask once more".

### Task 9: Reading the habits (core)

**Files:**
- Modify: `index.html` `<script id="core">`, after Task 5's functions.
- Test: `tests/t_journal.py` `part7` (a synthetic set of ~40 trades and ~15 days with known answers, like `t_pair`).

**Interfaces:**
- Consumes: `jnChecks`, `jnPlanScore`, `jnKept`.
- Produces (pure):
  - `jnFilter(trades, {from, to, live}) → trades[]`.
  - `jnStats(trades) → {n, nR, netR, net, winRate, avgWinR, avgLossR, perTradeR, plan, maxPairRisk, curveAll: [[t, cumR]],
    curvePlan: [[t, cumR]]}`.
    - R averages use only trades with `R != null` (`nR`); money uses all.
    - `curvePlan` = trades with plan score 100.
  - `jnHabits(trades, days, rules) → [{k, title, n, costR, cost, line, ids}]`, sorted by `costR` ascending (the most
    costly first). Shown only with n ≥ 5, else `{k, title, line: "Not enough trades yet", n}`. Keys and titles:
    - `risk` "Over your risk limit on a pair": `pairRiskPct > rules.pairRisk`. `costR` = Σ R − Σ (R × limit ÷ pairRiskPct),
      i.e. the same trades sized at the limit.
    - `open` "Too many trades open": `openAtEntry + 1 > rules.maxOpen`. `costR` = their Σ R − n × the others' average R.
    - `exit` "Getting out": `line` = "You keep N% of the best move on average". Its `costR` = Σ over trades with `mfeR ≥
      2` and `R < 1` of (R − 1), i.e. the R given back against a 1R floor.
    - `journal` "Journaling": `line` = "Notes on N% of trades · review streak S days" (`costR` 0, always last).
    - `gamble` "Trading without a setup": `setup === null` (not "unknown"), or the market not in that day's
      `days[key].markets`, or opened within 30 min of a losing close. `costR` vs setup trades' average.
    - `session` "Outside your sessions": `session` not in `rules.sessions`. `costR` vs the others' average.
    - `click` "Placed after your rules asked": `askedOnce.placed`. `line` adds "You cancelled N times", from the cancelled
      list.
  - `jnWorking(trades, rules) → [{title, line}]`: up to 4 splits from `jnSplits` with n ≥ 5 and avg R above the overall
    average, plus "Plan-only trades: +X R against +Y R for all".
  - `jnSplits(trades, by) → [{label, n, winRate, avgR, totR}]`. `by` is "session", "setup" (model + grade, "No setup",
    "Unknown"), "market", "dow" (session-clock weekday), "riskBand" ("Under 1%", "1–2%", "Over 2%"), "openBand" ("1",
    "2", "3+": `openAtEntry + 1`) or "mood" (trade moods ∪ that day's `feel`).
  - `jnNoteReads(days, trades) → string[]` (≤ 4). Each needs ≥ 5 days on each side:
    - "On days you ticked Tired or Rushed you made {a}R a day on average, and broke a rule on {b} of {c} of them. On Rested
      days: {d}R."
    - "Days with a plan written before Asia scored {p1} on plan, against {p0} on days without one."
    - "You did your one thing on {y} of {n} days."
    - "\"{tag}\" is your most common mistake ({n} trades, {r}R)."

- [ ] **Step 1: Write the failing test** `part7` with the synthetic set (build it in the test so each answer is countable
  by hand):
  - `STATS`: `netR`, `winRate`, `perTradeR` as built.
  - `NOSTOP_AVG`: 2 trades with `R` null → `nR` = n − 2, and `net` includes their money.
  - `CURVE_PLAN`: the last point of `curvePlan` = the Σ R of the plan-100 trades.
  - `RISK`: 6 trades at `pairRiskPct` 3 with R −1 each → `costR` = −6 − (−6 × 2/3) = −2.
  - `MIN5`: a habit with 4 trades → "Not enough trades yet".
  - `GAMBLE_UNKNOWN`: `setup` "unknown" trades don't count as gambling.
  - `SPLIT_SESS`: the session split counts match.
  - `SORT`: habits ordered by `costR`.
  - `NOTE_READS`: the Tired/Rushed sentence with the built numbers; under 5 days on a side → that sentence is absent.
- [ ] **Step 2: Run** `bash tests/runall.sh t_journal`. Expected: part 7 `FAIL`s.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `bash tests/runall.sh t_journal`. Expected: `errors: none`.
- [ ] **Step 5: Commit** "Journal 9: reading the habits".

### Task 10: The Journal page

**Files:**
- Modify: `index.html`:
  - `PAGES` "MY TRADING": add `["journal", "Journal"]`;
  - `TB_HOME_NAV`: add `["journal", "Journal", 1]`;
  - page markup `data-page="journal"`;
  - `<script id="journal">`: `renderJournal`.
- Test: `tests/t_journal.py` `part8`.

**Interfaces:**
- Consumes: `jnLoad`, `JN`, `jnFilter`, `jnStats`, `jnHabits`, `jnWorking`, `jnSplits`, `jnRules`, `jnPut`, `authGate`.
- Produces:
  - `renderJournal() → void`;
  - state `JNV = {range: "month", live: true, split: "session"}` (localStorage `finder-jn-view`);
  - `jnOpenTrade(id)` → route `journal` with the hash `#journal/<id>` (Task 11);
  - `jnOpenDay(key?)` → `#journal/day` (Task 12).
- Layout follows mockup Journal:
  - header chip "Logged in · N days left" + Log out;
  - range pills (Week, Month, 3 months, All); Live/Demo;
  - 6 tiles with labels exactly: "NET RESULT", "WIN RATE", "AVERAGE WIN / LOSS", "PER TRADE", "PLAN SCORE", "BIGGEST RISK
    ON ONE PAIR";
  - the equity curve (SVG; two lines: blue all, green plan-only; legend "All trades" / "Only trades that followed your
    plan");
  - the month calendar (Mon-first; each day's R; weekends greyed; "Daily review: N-day streak"; "Review today" →
    `jnOpenDay()`);
  - "What's costing you" (from `jnHabits`; a row click filters the Trades list to its `ids`);
  - "What's working";
  - "Break it down" (split pills Session, Setup, Market, Day, Risk, Open trades, How you felt);
  - the Trades list (date, market, side, R, plan score, flags; a row → `jnOpenTrade`);
  - a "Your rules" card: risk per pair %, trades open, sessions (checkboxes of the `SESS_NAMES` names), "News sit-out"
    on/off. Saved with `jnPut("settings", "s", {rules})`.
  - Logged out: `authCardHTML("Your journal is private")`.
  - Empty: "No trades yet in this range."

- [ ] **Step 1: Write the failing test** `part8`: seed the fake store with the Task 9 synthetic set for "2026-12".
  - `PAGE`: `goPage('journal')` renders the 6 tile labels; "NET RESULT" shows `jnStats(...).netR` formatted with sign and
    "R".
  - `RANGE`: Week → fewer trades in the list.
  - `LIVE_DEMO`: Demo shows only demo trades.
  - `COSTING`: the first row's title equals `jnHabits(...)[0].title`; clicking it filters the list to `ids.length` rows.
  - `SPLIT`: the Session pill → the table rows equal `jnSplits(..., "session").length`.
  - `RULES`: change trades open to 3 → after the flush the fake store's settings have `maxOpen` 3, and `ruleGate` uses 3.
  - `EMPTY`: an empty store → "No trades yet in this range."
  - `PHONE`: in the phone viewport the page has no horizontal scroll (`scrollWidth <= innerWidth`).
- [ ] **Step 2: Run** `bash tests/runall.sh t_journal`. Expected: part 8 `FAIL`s.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `bash tests/runall.sh t_journal t_tabs t_mob`. Expected: `errors: none`.
- [ ] **Step 5: Commit** "Journal 10: the Journal page".

### Task 11: One trade

**Files:**
- Modify: `index.html` `<script id="journal">`: `renderJnTrade(id)` and the chart drawer `jnChart`.
- Test: `tests/t_journal.py` `part9`.

**Interfaces:**
- Consumes:
  - `JN.trades`, `jnChecks`, `jnPlanScore`, `jnRules`, `jnPut`;
  - `ctKlines(sym, tf, limit, keepForming, toMs)` (cTrader) and the MEXC klines function from Task 7;
  - `twShow` (open on the chart).
- Produces:
  - `jnChart(el, {k, trade, ran, small}) → void`: an SVG read-only drawer. It shows:
    - candles, the in-trade shading and the stop line;
    - a dashed white trade line from entry (blue dot) to exit (green dot if R ≥ 0, else red);
    - entry/exit labels (not when `small`);
    - with `ran`: a gold vertical from the entry price to `best` at `bestAt`'s candle, a red one to `worst` at `worstAt`,
      dotted levels at entry, best and worst, and labels "Ran up to {best} · +{mfeR}R · {time}" / "Went against you to
      {worst} · {maeR}R · {time}" (not when `small`).
    - At least 30 candles before the entry and 15 after the exit, as the timeframe allows.
  - `jnCandles(trade, tf) → Promise<k>`: cached per trade and timeframe for the session.
  - `jnTfRead(k, trade) → string`: one sentence from the candles. It names the 20/50/100 stack state at entry ("Price above
    the 20/50/100, stacked: AOTS" / "Moving averages mixed"), and whether entry was in the top or bottom 20% of the visible
    range ("Entered near the high of this view").
  - View state: `JNT = {tf: "15m", minis: ["1H", "4H", "Daily"]}` (localStorage `finder-jn-trade`). `ran` is not stored:
    it is true each time a trade opens.
- Layout follows mockup Journal-trade:
  - header (market, side, R, plan score chip, date and times in PHT, venue/account, previous/next by close time);
  - main chart (timeframe buttons 5m/15m/1H/4H/Daily, "How far it ran" toggle, "Open on the chart");
  - "Other timeframes" (3 minis, each with its own buttons and a `jnTfRead` line);
  - "How you got out" (BEST IT GOT, WORST IT GOT, YOU KEPT with "your average is N%", and the sentence — the partial-close
    part only when `mfeR ≥ 2`);
  - "Logged for you" (setup, session, risk, size, trades open at entry, moving averages, news, held);
  - "Plan check" (the six checks, ✓/✕/–; "score from 5 checks" when one is unknown);
  - "Your notes on this trade":
    - "Why you took it" and "Next time, I'll" (one-line inputs);
    - mistakes: Closed too early, Moved my stop, Chased the entry, Too big, Revenge trade. "Moved my stop" is shown
      highlighted, not selected, when `stopMoved`;
    - how you felt: Calm, Confident, Nervous, Bored, Frustrated;
    - the 1–5 rating and "Anything else (optional)";
    - each saves on change via `jnPut`;
  - with no stop: a field "What was your stop?". Saving sets `stop`, `stopSrc: "typed"`, `riskMoney`, `R` and `riskPct`,
    and queues `jnCalcRan`.

- [ ] **Step 1: Write the failing test** `part9`, with a seeded trade and mocked candles for each timeframe:
  - `OPEN`: `jnOpenTrade(id)` shows the market, R and the plan score.
  - `LINE`: the main SVG has a dashed path from the entry point to the exit point (the coordinates match the entry and exit
    prices on the drawn scale within 2 px).
  - `RAN_DEFAULT`: the "How far it ran" button `aria-pressed="true"` and the gold path present; click → absent; open
    another trade → present again.
  - `TF`: click 1H → the candles requested at 1H; reload → still 1H.
  - `MINIS`: 3 minis titled 1H, 4H, Daily by default; changing the middle one to 5m is saved.
  - `NOTES`: type in "Why you took it" → after the flush the fake has `why`.
  - `TYPED_STOP`: a trade without a stop shows "What was your stop?"; typing one → `R` and the plan score appear.
  - `PARTIAL_LINE`: `mfeR` 1.5 → no "partial close" sentence.
  - `OPEN_CHART`: "Open on the chart" calls `twShow` with the trade.
- [ ] **Step 2: Run** `bash tests/runall.sh t_journal`. Expected: part 9 `FAIL`s.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `bash tests/runall.sh t_journal t_charts`. Expected: `errors: none`.
- [ ] **Step 5: Commit** "Journal 11: one trade".

### Task 12: The daily journal and reminders

**Files:**
- Modify: `index.html`:
  - `<script id="journal">`: `renderJnDay`, `jnRemTick`;
  - `NC_KINDS` (~5908): add `"Journal"`;
  - `ncAdd` action routing: `action: "journal-day"` opens the daily journal.
- Test: `tests/t_journal.py` `part10`.

**Interfaces:**
- Consumes:
  - `jnDayKey`, `jnStreak`, `jnNoteReads`, `jnPut`, `jnRem`;
  - `sitFor`/`sitWins` (today's windows);
  - `FC` (Focus markets), `holEntries`/`brokerHolidays` (closed days), `ncAdd`, `phtHM`.
- Produces:
  - `renderJnDay(key?) → void`;
  - `jnRemTick() → void` (every minute, logged in only). For each reminder that is on: when PHT `HH:MM` ≥ `at` and that
    day's box isn't done and not yet sent today, it calls `ncAdd({kind: "Journal", title: "Fill in Before you trade" |
    "Fill in After you trade", body: "About 2 minutes." | "About 3 minutes.", action: "journal-day"})`. The once-per-day
    mark is localStorage `finder-jn-rem` `{before: key, after: key}`, so it is shared across tabs.
- Day record fields:
  - Before: `feel: []`, `markets: []`, `plan`, `pledge`, `beforeAt`;
  - After: `stuck: "Yes"|"Mostly"|"No"`, `did: "Yes"|"Partly"|"No"`, `well`, `fix`, `stars`, `afterAt`.
  - `beforeAt`/`afterAt` are set on the first edit of that box.
- Layout follows mockup Journal-day:
  - title "Daily journal · {day}"; "{N} days in a row"; previous/next day;
  - the banner "YOUR ONE THING FROM YESTERDAY" (yesterday's `fix`; hidden when empty);
  - **Before you trade** ("About 2 minutes, before Asia opens"; "Done at {time}" once `beforeAt`):
    - HOW ARE YOU TODAY? (Rested, Tired, Calm, Stressed, Rushed, Bored);
    - MARKETS YOU'LL WATCH (pre-ticked from Focus this week; + Add opens the market picker);
    - NEWS TODAY (the day's sit and careful windows as "Sit out · …" / "Careful · …"; "Nothing to sit out today." when
      none);
    - YOUR PLAN, IN ONE LINE;
    - YOUR RULES (from `jnRules()`) and "I've read my rules for today";
  - **After you trade** ("About 3 minutes, when you're done for the day"):
    - TRADES, RESULT, PLAN SCORE, ASKED ONCE MORE (from that day's trades and cancelled list);
    - DID YOU STICK TO YOUR PLAN?, DID YOU DO YESTERDAY'S ONE THING?, WHAT WENT WELL;
    - ONE THING TO FIX TOMORROW ("shows at the top tomorrow");
    - RATE HOW WELL YOU TRADED, NOT WHAT YOU MADE;
  - **Reminders**: "Off unless you switch them on. Sent to the bell, and to your phone if Telegram is on." Two switches with
    time inputs, saved in `settings.reminders`;
  - **What your notes are telling you**: `jnNoteReads`, or "Keep going: this fills in after a week of notes.".
  - The Before box writes to `jnDayKey(now, "before")`, the After box to `jnDayKey(now, "after")`. The page shows the After
    day; when the two differ (early morning), the Before card says "For today, {day}".

- [ ] **Step 1: Write the failing test** `part10`:
  - `RENDER`: `jnOpenDay()` shows both boxes; the banner shows yesterday's `fix` from the store.
  - `BEFORE_KEY`: at a page clock of 2026-12-11 08:45 PHT, ticking Rested writes to the day `jnDayKey(that time,
    "before")`, which isn't `tdKey(that time)`.
  - `FOCUS_PRETICK`: with a stubbed `FC.call` naming Gold → Gold is ticked.
  - `AFTER_NUMBERS`: the seeded trades for that day → TRADES and RESULT match.
  - `REM_OFF`: defaults → 0 Journal notifications after `jnRemTick()` at 08:00.
  - `REM_ON`: turn Before on at 07:45, clock at 07:46, box not done → 1 Journal notification; a second tick → still 1;
    Before already done → 0.
  - `NC_KIND`: "Journal" is listed in Notification settings.
  - `STREAK`: the seeded days → the chip shows `jnStreak`'s value.
- [ ] **Step 2: Run** `bash tests/runall.sh t_journal`. Expected: part 10 `FAIL`s.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `bash tests/runall.sh t_journal t_nc t_ncset`. Expected: `errors: none`.
- [ ] **Step 5: Commit** "Journal 12: daily journal and reminders".

### Task 13: Notes, version, regression

**Files:**
- Modify: `CLAUDE.md`: one "Trading journal and login" bullet after the "News sit-out" bullet, naming:
  - `api/journal.js`, `api/_lib/auth.js`/`store.js`, the token in the keeper;
  - `finder-auth`, `authOn`/`authApi`/`authLogin`/`authLogout`/`authGate`/`authCardHTML`;
  - core `SESS_NAMES`/`sessNameAt`, `jnExcursion`, `jnChecks`/`jnPlanScore`, `jnDayKey`/`jnStreak`, `jnStats`/`jnHabits`/
    `jnWorking`/`jnSplits`/`jnNoteReads`;
  - `<script id="journal">` `JN`/`jnLoad`/`jnPut`/`jnFlush`, `jnSeeOpen`/`jnSyncClosed`/`jnCalcRan`, `ruleGate`;
  - pages `journal`, `#journal/<id>`, `#journal/day`; `jnRemTick`, NC kind "Journal";
  - the spec path; tests `t_journal`, `journal_test.mjs`.
  - Also update the "Files" line: script order now includes `<script id="journal">`.
- Run: `TZ=Asia/Manila bash bump-version.sh`.

- [ ] **Step 1: Write the notes**, then run the version bump. Expected: `git diff --stat` lists `version.json`, `index.html`,
  `sw.js` and `CLAUDE.md`.
- [ ] **Step 2: Node tests.** Run `node tests/journal_test.mjs && node tests/keeper_test.mjs`. Expected: all `ok`.
- [ ] **Step 3: Regression.** Run:
  ```bash
  bash tests/runall.sh t_journal t_smoke t_charts t_trade t_mexc t_qt t_desk t_tabs t_mob t_keeper t_keeper_ui t_ctkeep t_ctrenew t_ctsignin t_sitout t_risk t_nc t_ncset t_td t_dst t_focus t_macro t_mkts t_cache > /tmp/claude-0/-home-user-alt-scanner/13e31430-d692-5c15-b8c0-a12b3c9d5f1a/scratchpad/journal-regress.txt 2>&1; grep -c "errors: none" /tmp/claude-0/-home-user-alt-scanner/13e31430-d692-5c15-b8c0-a12b3c9d5f1a/scratchpad/journal-regress.txt; grep FAILED /tmp/claude-0/-home-user-alt-scanner/13e31430-d692-5c15-b8c0-a12b3c9d5f1a/scratchpad/journal-regress.txt
  ```
  Expected: `24`, and no `FAILED` line.
- [ ] **Step 4: Commit** "Journal 13: notes and version".
