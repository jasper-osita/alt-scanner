# News Sit-out Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tell Jas, per market, when to stand aside for a rate decision, CPI or NFP, until when, and whether price picked a side afterwards. Show it on every screen, in the alerts and in the order ticket.

**Architecture:**
- **One rule in core,** DOM-free:
  - `sitWindows` builds the windows from the calendar plus built-in Fed/ECB/BoE dates;
  - `sitFor` answers for one market;
  - `sitRead` reads the box and chop.
- **Everything else reads that rule:**
  - Event risk (`riskRead`/`riskRender`/`riskTick` in extras);
  - "Today's read";
  - the alerts and the quiet-phone hook;
  - the Focus card, the boards and the chart chip;
  - the three places that make new orders.

**Tech Stack:** a single-file PWA (`index.html`, vanilla JS), plus Playwright tests with mocks (`tests/runall.sh`, `tests/mock.py`).

**Spec:** `docs/superpowers/specs/2026-12-10-news-sitout-design.md`

## Global Constraints

- **Session clock only:**
  - Windows come from `tdKey`/`tdStart`/`fcWeek`.
  - A trading day runs from session 8:00 to the next session 8:00: 8 AM PHT in New York summer time, 9 AM in winter.
  - Never compute session times from plain PHT. Display them with `phtDay`/`phtHM`.
- **Core is DOM-free.** `<script id="core">` also runs in Node (`cloud/watch.mjs`, `vm.runInContext`), so core code must not touch `document`, `MACRO`, `FC` or `CAL` without a `typeof … !== "undefined"` guard.
- **Copy:** plain language and sentence case.
  - "Until" in every message is the end of the window (the next Asia open), not the release time.
  - The release time is named separately.
- **Alerts** use kind `"Event risk"`, which already goes to the phone. The once-per-window store is `RISK_SEEN` (localStorage `finder-risk-seen`).
- **Never block, never slow a close.** "Place anyway" always works. Close, amend and cancel are untouched. Existing pending orders are left alone.
- **No changes to Focus scores or board rankings.**
- **Tests:** mocks only, never a real order. The new test is `tests/t_sitout.py`. It prints `ok`/`FAIL` lines through `check()`, and ends with `print("errors:", F + errs[:4] or "none")`.
- **Commits:**
  - Author: `git -c user.email=jasperosita18@gmail.com -c user.name="Jasper Osita" commit`.
  - The message ends with:
    ```
    Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
    Claude-Session: https://claude.ai/code/session_01LUZ3b8Y1ScjRHnvquC8LYF
    ```
- **Branch:** `claude/loving-faraday-eva9zo`. Push only there.
- **Never read the whole of `index.html`.** Grep for a name, then read that range.

## Review Focus

1. **The week the US and Europe are on different clocks** (mid-March, late October). Example: the ECB on 2027-03-18 at 13:15 UTC, while New York is already on summer time. The window must start Mon 15 Mar at 00:00 UTC (8 AM PHT) and end Fri 19 Mar at 00:00 UTC. Pinned in Task 1, part 1.
2. **The weekend before a Fed week, with only this week's calendar loaded.** The calendar feed covers the current week only, so "Coming up" must still show the Fed week from the built-in dates. Pinned in Task 4 (`SOON`).
3. **A reload in the middle of a window must not re-send its alert.** `RISK_SEEN` lives in localStorage. Pinned in Task 5 (`RELOAD`).
4. **The ticket's arm expires after 5 seconds.** A click 6 seconds later must arm again, not send. Pinned in Task 7 (`EXPIRE`).
5. **A chart on a market that isn't in the scanned rows** (no row, no candles). The chip must still show the sit-out from the symbol and name alone, without a box read and without errors. Pinned in Task 6 (`NOROW`).

---

### Task 1: The windows (core)

**Files:**
- Modify: `index.html`, `<script id="core">`, right after `tdStart`/`fcWeek` (around line 3095–3116), or just before `/* ---- Focus this week` (your choice).
- Modify: `index.html` extras, lines 9923–9926 and 11136. These **move** into core, unchanged: `phtHM`, `phtDay`, `phtDayKey`, `inTxt`, `CB_DECISION` and `CB_NOT_DECISION`. Delete them from extras. Core loads first, so every extras caller keeps working.
- Create: `tests/t_sitout.py`.

**Interfaces:**
- Consumes: `FOMC_DATES`, `fomcAt`, `nyAt`, `ukDst`, `tdKey`, `tdStart`, `fcWeek`, `ffType` (all in core).
- Produces:
  - `ECB_DATES: string[]` and `BOE_DATES: string[]` ("YYYY-MM-DD").
  - `ldnAt(y, m, d, hh, mm) → ms`: London wall clock to UTC ms.
  - `ecbAt(s)` is 13:15 London; `boeAt(s)` is 12:00 London.
  - `SIT_ORDER = ["fed", "ecb", "boe", "cpi", "nfp"]`.
  - `SIT_BANKS = { fed: { ccy: "USD", bank: "Fed", dates, at, cal: RegExp }, ecb: { ccy: "EUR", bank: "ECB", … }, boe: { ccy: "GBP", bank: "BoE", … } }`.
  - `sitWindows(from, to, cal = []) → Win[]`, sorted by `start`, keeping windows that overlap `[from, to]`.
  - `Win` fields:
    - `{ id, kind: "sit" | "opp" | "careful", ev: "fed" | "ecb" | "boe" | "cpi" | "nfp" | "cb" | "data", ccy, at, start, end, opp, from, title, label }`;
    - `opp`: the opportunity day's start (sit and opp windows; `null` for careful);
    - `from`: the sit window's start (the box starts there; careful: `= start`);
    - `id`: `"<kind>:<ev>:<YYYY-MM-DD>"`, where the date is the decision's session date `new Date(tdKey(at) * 864e5).toISOString().slice(0, 10)`. Careful windows use `"careful:<ev>:<ccy>:<at>"`;
    - `title`: "Fed decision", "ECB decision", "BoE decision", "US CPI", "US NFP"; careful bank decisions use `"<bank> decision"` (USD Fed, EUR ECB, GBP BoE, JPY BoJ, AUD RBA, CAD BoC, CHF SNB, NZD RBNZ, otherwise the calendar title); careful data uses the calendar title;
    - `label`: "Fed week" / "ECB week" / "BoE week" / "CPI day" / "NFP day" for sit; "after the Fed" / "after the ECB" / "after the BoE" / "after US CPI" / "after US NFP" for opp; the bank name or calendar title for careful.

**Rules `sitWindows` implements** (copied from the spec):
- **Built-in dates:**
  - Fed: `FOMC_DATES` at `fomcAt`.
  - ECB: `ECB_DATES` at 13:15 London (= 14:15 Frankfurt).
  - BoE: `BOE_DATES` at 12:00 London.
- **The calendar wins:** a calendar item for that bank's currency whose title matches `SIT_BANKS[b].cal`, within 36 h of a built-in date, replaces that date's time. Take the earliest such item that day.
  - `cal` regexes:
    - fed: `/^(Federal Funds Rate|FOMC Statement)$/i`;
    - ecb: `/^(Main Refinancing Rate|Monetary Policy Statement)$/i`;
    - boe: `/^Official Bank Rate$/i`.
- **Calendar-only bank decision** (no built-in date within 36 h):
  - a **sit** when the table has no dates at all for that year (the table isn't published yet);
  - otherwise a **careful** window (unscheduled), with `ev: "cb"`.
- **CPI:** calendar, ccy "USD", impact "High", title `/^(Core )?CPI\b/`. **NFP:** calendar, ccy "USD", impact "High", title `/^Non-Farm Employment Change$/`. Keep one window per trading day, whatever number of items match.
- **The sit window:**
  - rate decisions: from `fcWeek(at).open` to `tdStart(k + 1)`;
  - CPI and NFP: from `tdStart(k)` to `tdStart(k + 1)`;
  - where `k = tdKey(at)`.
- **The opp window:** from `tdStart(j)` to `tdStart(j + 1)`, where `j` is the first key after `k` whose session weekday (`new Date(j * 864e5).getUTCDay()`) isn't 0 or 6.
- **Careful windows:**
  - another bank's decision (`ffType(title) === "Central Bank"`, High, `CB_DECISION` and not `CB_NOT_DECISION`, ccy not USD/EUR/GBP): from `at − 1 h` to `at + 2 h`;
  - any other High item: from `at − 15 min` to `at + 30 min`, `ev: "data"`, skipping items already used as a sit decision, CPI or NFP.
- **Skip calendar items** whose `src` is `"risk"` or `"struct"`, and impacts other than "High".

**Built-in dates, exactly as published** (ecb.europa.eu Governing Council calendar and bankofengland.co.uk "Upcoming MPC dates", read 2026-12-10):

```js
const ECB_DATES = ["2026-12-17", "2027-02-04", "2027-03-18", "2027-04-29", "2027-06-10", "2027-07-22", "2027-09-09", "2027-10-28", "2027-12-16",
  "2028-02-03", "2028-03-23", "2028-05-04", "2028-06-08", "2028-07-20", "2028-09-07", "2028-10-12", "2028-12-07"];
const BOE_DATES = ["2026-02-05", "2026-03-19", "2026-04-30", "2026-06-18", "2026-07-30", "2026-09-17", "2026-11-05", "2026-12-17",
  "2027-02-04", "2027-03-18", "2027-04-29", "2027-06-17", "2027-07-29", "2027-09-16", "2027-11-04", "2027-12-16"];
```

- [ ] **Step 1: Write the failing test.**
  - Create `tests/t_sitout.py` with the same skeleton as `tests/t_focus.py`:
    - `check()` and `F`;
    - `OPTS`;
    - `main()` with `setup(ctx)`, `setup_mexc(ctx)`, the Binance, MEXC and cTrader websocket routes and `ready(pg)`;
    - `PARTS = [part1]`;
    - the `errors:` line.
  - Add `part1`:

```python
CI = "const ci = (ccy, title, at, impact = 'High') => ({ id: ccy + '|' + title + '|' + at, at, ccy, title, impact, type: ffType(title), forecast: '', previous: '' }), iso = t => t == null ? null : new Date(t).toISOString().slice(0, 16), pick = (ws, kind, ev) => ws.find(w => w.kind === kind && w.ev === ev), f = (ws, kind, ev) => { const w = pick(ws, kind, ev); return w ? [iso(w.start), iso(w.at), iso(w.end)] : null; };"
W1 = CI + """const a = sitWindows(Date.UTC(2026, 11, 6), Date.UTC(2026, 11, 13), []), b = sitWindows(Date.UTC(2027, 6, 25), Date.UTC(2027, 7, 1), []);
  return [f(a, 'sit', 'fed'), f(a, 'opp', 'fed'), f(b, 'sit', 'fed'), f(b, 'opp', 'fed'), pick(a, 'sit', 'fed').id, iso(pick(a, 'sit', 'fed').opp), pick(a, 'sit', 'fed').label];"""
W2 = CI + """const a = sitWindows(Date.UTC(2026, 11, 13), Date.UTC(2026, 11, 20), []), g = sitWindows(Date.UTC(2027, 2, 14), Date.UTC(2027, 2, 21), []), s = sitWindows(Date.UTC(2027, 5, 13), Date.UTC(2027, 5, 20), []);
  return [f(a, 'sit', 'ecb'), f(a, 'opp', 'ecb'), f(a, 'sit', 'boe'), f(g, 'sit', 'ecb'), f(s, 'sit', 'boe')];"""
W3 = CI + """const cpi = nyAt(2027, 1, 13, 8, 30), nfp = nyAt(2027, 1, 8, 8, 30), cal = [ci('USD', 'CPI m/m', cpi), ci('USD', 'Core CPI m/m', cpi), ci('USD', 'Non-Farm Employment Change', nfp)];
  const w = sitWindows(Date.UTC(2027, 0, 4), Date.UTC(2027, 0, 16), cal);
  return [f(w, 'sit', 'cpi'), f(w, 'opp', 'cpi'), w.filter(x => x.ev === 'cpi' && x.kind === 'sit').length, pick(w, 'sit', 'cpi').id, f(w, 'sit', 'nfp'), f(w, 'opp', 'nfp')];"""
W4 = CI + """const moved = sitWindows(Date.UTC(2026, 11, 6), Date.UTC(2026, 11, 13), [ci('USD', 'Federal Funds Rate', nyAt(2026, 12, 10, 14, 0))]);
  const emer = sitWindows(Date.UTC(2026, 10, 16), Date.UTC(2026, 10, 21), [ci('USD', 'Federal Funds Rate', nyAt(2026, 11, 18, 10, 0))]);
  const y28 = sitWindows(Date.UTC(2028, 0, 23), Date.UTC(2028, 0, 30), [ci('USD', 'Federal Funds Rate', nyAt(2028, 1, 26, 14, 0))]);
  const boj = sitWindows(Date.UTC(2026, 11, 17), Date.UTC(2026, 11, 19), [ci('JPY', 'BOJ Policy Rate', Date.UTC(2026, 11, 18, 3, 0)), ci('USD', 'Retail Sales m/m', nyAt(2027, 1, 15, 8, 30))]);
  const rs = sitWindows(Date.UTC(2027, 0, 15), Date.UTC(2027, 0, 16), [ci('USD', 'Retail Sales m/m', nyAt(2027, 1, 15, 8, 30)), ci('USD', 'Retail Sales m/m', nyAt(2027, 1, 15, 8, 30), 'Medium')]);
  const c = (ws, ev) => { const x = ws.find(w => w.kind === 'careful' && w.ev === ev); return x ? [iso(x.start), iso(x.end), x.ccy, x.title] : null; };
  return [moved.filter(w => w.kind === 'sit' && w.ev === 'fed').map(w => [iso(w.start), iso(w.at), iso(w.end)]), pick(emer, 'sit', 'fed') || null, c(emer, 'cb'), !!pick(y28, 'sit', 'fed'), c(boj, 'cb'), c(rs, 'data'), rs.filter(w => w.kind === 'careful').length];"""

async def part1(pg, q, wait):
    print("1) windows")
    j = lambda js, _q=q: _q("() => { " + js + " }")
    r = await j(W1); check("Fed week, winter and summer: Monday open to the next Asia open, then the opportunity day", r == [["2026-12-07T01:00", "2026-12-09T19:00", "2026-12-10T01:00"], ["2026-12-10T01:00", "2026-12-09T19:00", "2026-12-11T01:00"], ["2027-07-26T00:00", "2027-07-28T18:00", "2027-07-29T00:00"], ["2027-07-29T00:00", "2027-07-28T18:00", "2027-07-30T00:00"], "sit:fed:2026-12-09", "2026-12-10T01:00", "Fed week"], r)
    r = await j(W2); check("ECB and BoE weeks; the ECB in the clock-gap week; BoE in summer", r == [["2026-12-14T01:00", "2026-12-17T13:15", "2026-12-18T01:00"], ["2026-12-18T01:00", "2026-12-17T13:15", "2026-12-19T01:00"], ["2026-12-14T01:00", "2026-12-17T12:00", "2026-12-18T01:00"], ["2027-03-15T00:00", "2027-03-18T13:15", "2027-03-19T00:00"], ["2027-06-14T00:00", "2027-06-17T11:00", "2027-06-18T00:00"]], r)
    r = await j(W3); check("CPI day (one window for two CPI items) and NFP Friday with Monday as the opportunity day", r == [["2027-01-13T01:00", "2027-01-13T13:30", "2027-01-14T01:00"], ["2027-01-14T01:00", "2027-01-13T13:30", "2027-01-15T01:00"], 1, "sit:cpi:2027-01-13", ["2027-01-08T01:00", "2027-01-08T13:30", "2027-01-09T01:00"], ["2027-01-11T01:00", "2027-01-08T13:30", "2027-01-12T01:00"]], r)
    r = await j(W4); check("calendar beats the table; unscheduled = careful; an unpublished year = sit; careful windows; medium ignored", r == [[["2026-12-07T01:00", "2026-12-10T19:00", "2026-12-11T01:00"]], None, ["2026-11-18T14:00", "2026-11-18T17:00", "USD", "Fed decision"], True, ["2026-12-18T02:00", "2026-12-18T05:00", "JPY", "BoJ decision"], ["2027-01-15T13:15", "2027-01-15T14:00", "USD", "Retail Sales m/m"], 1], r)
```

- [ ] **Step 2: Run it and watch it fail.**
  - Run: `bash tests/runall.sh t_sitout`
  - Expected: `FAIL` lines (with `sitWindows is not defined`), and `!!!!! t_sitout FAILED`.

- [ ] **Step 3: Implement.**
  - Move the six helpers into core.
  - Add `ECB_DATES`, `BOE_DATES`, `ldnAt`, `ecbAt`, `boeAt`, `SIT_ORDER`, `SIT_BANKS` and `sitWindows(from, to, cal = [])` by the rules above.
  - For `ldnAt`, use `ukDst` the way `cbItems` does for the ECB: `Date.UTC(y, m - 1, d, hh, mm)`, minus 1 h when `ukDst` is true at that instant.

- [ ] **Step 4: Run the test, and the core in Node.**
  - Run: `bash tests/runall.sh t_sitout`. Expected: four `ok` lines and `errors: none`.
  - Run:
    ```bash
    node -e 'const fs=require("fs"),vm=require("vm");const h=fs.readFileSync("index.html","utf8"),a=h.indexOf("<script id=\"core\">"),s=h.slice(a+18,h.indexOf("</script>",a));const c={console,URL,Intl,Date,Math,JSON,Promise,setTimeout,clearTimeout,localStorage:{getItem:()=>null,setItem(){},removeItem(){}},document:{querySelectorAll:()=>[]},navigator:{},location:{hostname:"cloud"}};c.window=c;vm.createContext(c);vm.runInContext(s+";this.__n=sitWindows(Date.UTC(2026,11,6),Date.UTC(2026,11,13),[]).length",c);console.log("core ok, windows:",c.__n)'
    ```
    Expected: `core ok, windows: 2`.
  - Run: `bash tests/runall.sh t_risk t_cbread`. Expected: `errors: none` in both, which shows the moved helpers still work.

- [ ] **Step 5: Commit** `index.html` and `tests/t_sitout.py` with the message "News sit-out 1: the windows (Fed, ECB, BoE weeks; CPI and NFP days; careful windows)".

---

### Task 2: Which markets, and the one answer per market (core)

**Files:**
- Modify: `index.html` core, right after `sitWindows`.
- Test: `tests/t_sitout.py` (add `part2`).

**Interfaces:**
- Consumes: `Win`, `SIT_ORDER`, `SIT_BANKS` (Task 1); `FC_GROUPS.metals.names`, `FC_GROUPS.idx.names`, `CT_CFD`, `FX_PAIRS`, `FX_MORE`, `isMX`, `CT_SYMS`, `TRADFI_SYMS`; `phtDay`, `phtHM` (now in core).
- Produces:
  - `sitCcys(m) → string[]`, where `m = { sym?, name? }`.
  - `sitFor(m, now, wins) → { state: "sit" | "careful" | "opp" | null, win, until, msg, short, also: string[] }`. When nothing applies: `{ state: null, win: null, until: null, msg: "", short: "", also: [] }`.
  - `sitNow(now, wins) → [{ win, state: "sit" | "opp", line }]`: one entry per active sit or opp window (not per market), in priority order.
  - `sitSoon(now, wins, days = 7) → { win, line } | null`.
  - `phtWd(ms) → "Thursday"`: the full PHT weekday.
  - `sitBack(win) → "tomorrow" | "Monday" | …`: the `back` word below. Tasks 3, 5 and 7 reuse both.
  - `SIT_SHORT = { USD: "dollar markets", EUR: "euro pairs", GBP: "pound pairs" }` and `SIT_WORDS = { USD: "dollar markets (dollar pairs, metals, US indices, coins)", EUR: "euro pairs", GBP: "pound pairs" }`.

**`sitCcys` rules, in order:**
1. **The name:** `m.name`, or else `MACRO.by[m.sym].name` (guarded), or else the `CT_CFD` name whose aliases include the symbol. The symbol is upper case with `"CT:"`, `"MX:"`, `"_"` and `"/"` removed.
2. **"AAA/BBB" names, or 6-letter symbols** where both halves are in the currency set (the 3-letter codes in `FX_PAIRS` + `FX_MORE`): return `[AAA, BBB]`.
3. **"US Dollar Index"**, metals (`FC_GROUPS.metals.names`) and US indices (`FC_GROUPS.idx.names`): return `["USD"]`.
4. **A coin:** a symbol, after `"_"` is removed, ending in `USDT` or `USDC` that isn't `CT:`, isn't `MX:`, isn't in `TRADFI_SYMS` and has no macro row. Return `["USD"]`.
5. **Anything else:** `[]`.

**`sitFor` rules:**
- Applicable windows are those with `start <= now < end` and `sitCcys(m).includes(win.ccy)`.
- **Priority:** sit, then careful, then opp.
  - Among sits: `SIT_ORDER`.
  - Among careful windows: the earliest `at`.
  - Among opps: `SIT_ORDER`.
- `also`: the other applicable **sit** windows, as `"<bank or US CPI/US NFP> <full weekday of at>"`, for example `"ECB Thursday"`.
- `until`: the chosen window's `end`.

**Exact copy.** `D(t) = phtDay(t).slice(0, 3)`; `HM = phtHM`; `WD(t)` is the full PHT weekday. `back` is "tomorrow" when `win.opp` falls on the PHT day after `at`; otherwise it is `WD(win.opp)`.

| State | `short` | `msg` |
|---|---|---|
| sit, rate | `Sit out · Fed week` | `Fed week: sit out until ${D(end)} ${HM(end)}. The Fed decides ${D(at)} ${HM(at)}; ${WD(opp)} from ${HM(opp)} is the opportunity day.` |
| sit, CPI/NFP | `Sit out · CPI day` | `US CPI day: sit out today. CPI at ${HM(at)}; back ${back} from ${HM(opp)}.` |
| careful, before | `Careful · BoJ 40m` | `BoJ decision in 40 min: careful until ${HM(end)}.` (data: `USD Retail Sales m/m in 10 min: careful until …`) |
| careful, after | `Careful · BoJ` | `BoJ decision 10 min ago: careful until ${HM(end)}.` |
| opp | `Opportunity day` | `Opportunity day after the Fed: trade Asia to New York today.` (`after US CPI` and so on) |

- The careful `short` uses the bank name, or the calendar title for data. Minutes are `Math.round((at − now) / 60e3)`.
- `sitNow` lines:
  - sit rate: `${label}: ${SIT_WORDS[ccy]}. Sit out until ${D(end)} ${HM(end)}.`
  - sit data: `US CPI day: ${SIT_WORDS[ccy]}. Sit out today; back ${back} from ${HM(opp)}.`
  - opp: `Opportunity day ${label}: ${SIT_SHORT[ccy]} are back. Trade Asia to New York today.`
- `sitSoon` line: `Coming up: ${label}, ${SIT_SHORT[ccy]} off from ${phtDay(start)} ${phtHM(start)}`, for the sit window with the earliest `start` in `now < start < now + days` (a tie goes by `SIT_ORDER`).

- [ ] **Step 1: Write the failing test.** Add `part2` to `PARTS`:

```python
M1 = """const c = m => sitCcys(m).join('+');
  return [c({ sym: 'CT:EURUSD', name: 'EUR/USD' }), c({ name: 'EUR/GBP' }), c({ name: 'Gold' }), c({ name: 'Nasdaq 100' }), c({ name: 'US Dollar Index' }), c({ sym: 'BTCUSDT' }),
    c({ name: 'WTI Crude Oil' }), c({ name: 'DAX 40' }), c({ sym: 'NAS100' }), c({ sym: 'XAUUSD' }), c({ sym: 'GBPUSD' }), c({ sym: 'XTIUSD' }), c({ sym: 'UK100' }), c({ sym: 'BTC_USDT' })];"""
F1 = CI + """const w = sitWindows(Date.UTC(2026, 11, 13), Date.UTC(2026, 11, 20), []), ecb = pick(w, 'sit', 'ecb'), fed = { ...ecb, id: 'sit:fed:t', ev: 'fed', ccy: 'USD', title: 'Fed decision', label: 'Fed week' }, ws = [fed, ...w], now = Date.UTC(2026, 11, 16, 4, 0);
  const s = n => { const x = sitFor({ name: n }, now, ws); return [x.state, x.short, x.also.join(',')]; };
  return [s('EUR/USD'), s('EUR/GBP'), s('GBP/JPY'), s('USD/JPY'), s('Gold'), s('Nasdaq 100'), sitFor({ sym: 'BTCUSDT' }, now, ws).short, s('WTI Crude Oil')[0], s('DAX 40')[0], s('AUD/NZD')[0]];"""
F2 = CI + """const a = sitWindows(Date.UTC(2026, 11, 6), Date.UTC(2026, 11, 13), []), g = { name: 'Gold' }, uj = { name: 'USD/JPY' };
  const cal = [ci('USD', 'CPI m/m', nyAt(2027, 1, 13, 8, 30)), ci('USD', 'Non-Farm Employment Change', nyAt(2027, 1, 8, 8, 30)), ci('JPY', 'BOJ Policy Rate', Date.UTC(2026, 11, 18, 3, 0)), ci('USD', 'Retail Sales m/m', nyAt(2027, 1, 15, 8, 30))];
  const b = sitWindows(Date.UTC(2026, 11, 17), Date.UTC(2027, 0, 16), cal), at = t => sitFor(g, t, a), bt = (m, t) => sitFor(m, t, b);
  return [at(Date.UTC(2026, 11, 8, 4, 0)).msg, [at(Date.UTC(2026, 11, 10, 2, 0)).state, at(Date.UTC(2026, 11, 10, 2, 0)).short, at(Date.UTC(2026, 11, 10, 2, 0)).msg],
    [bt(g, Date.UTC(2027, 0, 13, 5, 0)).short, bt(g, Date.UTC(2027, 0, 13, 5, 0)).msg], bt(g, Date.UTC(2027, 0, 8, 5, 0)).msg,
    [bt(uj, Date.UTC(2026, 11, 18, 2, 20)).short, bt(uj, Date.UTC(2026, 11, 18, 2, 20)).msg], [bt(uj, Date.UTC(2026, 11, 18, 3, 10)).short, bt(uj, Date.UTC(2026, 11, 18, 3, 10)).msg],
    [bt(g, Date.UTC(2027, 0, 15, 13, 20)).short, bt(g, Date.UTC(2027, 0, 15, 13, 20)).msg]];"""
F3 = CI + """const w = sitWindows(Date.UTC(2026, 11, 13), Date.UTC(2026, 11, 20), [ci('USD', 'Non-Farm Employment Change', nyAt(2026, 12, 18, 8, 30))]), now = Date.UTC(2026, 11, 18, 2, 0);
  const a = sitWindows(Date.UTC(2026, 11, 6), Date.UTC(2026, 11, 20), []), n = sitNow(Date.UTC(2026, 11, 8, 4, 0), a).map(x => x.line), o = sitNow(Date.UTC(2026, 11, 10, 2, 0), a).map(x => x.line), s = sitSoon(Date.UTC(2026, 11, 11, 4, 0), a);
  return [sitFor({ name: 'EUR/USD' }, now, w).short, sitFor({ name: 'EUR/GBP' }, now, w).state, n, o, s && s.line, sitFor({ name: 'Gold' }, Date.UTC(2026, 11, 8, 4, 0), []).state];"""

async def part2(pg, q, wait):
    print("2) markets and the answer")
    j = lambda js, _q=q: _q("() => { " + js + " }")
    r = await j(M1); check("which currencies each market answers to", r == ["EUR+USD", "EUR+GBP", "USD", "USD", "USD", "USD", "", "", "USD", "USD", "GBP+USD", "", "", "USD"], r)
    r = await j(F1); check("Fed + ECB + BoE week: Fed first, crosses without the dollar follow their own bank, oil and DAX clear", r == [["sit", "Sit out · Fed week", "ECB Thursday"], ["sit", "Sit out · ECB week", "BoE Thursday"], ["sit", "Sit out · BoE week", ""], ["sit", "Sit out · Fed week", ""], ["sit", "Sit out · Fed week", ""], ["sit", "Sit out · Fed week", ""], "Sit out · Fed week", None, None, None], r)
    r = await j(F2); check("the words for each state", r == ["Fed week: sit out until Thu 9:00 AM. The Fed decides Thu 3:00 AM; Thursday from 9:00 AM is the opportunity day.",
        ["opp", "Opportunity day", "Opportunity day after the Fed: trade Asia to New York today."],
        ["Sit out · CPI day", "US CPI day: sit out today. CPI at 9:30 PM; back tomorrow from 9:00 AM."], "US NFP day: sit out today. NFP at 9:30 PM; back Monday from 9:00 AM.",
        ["Careful · BoJ 40m", "BoJ decision in 40 min: careful until 1:00 PM."], ["Careful · BoJ", "BoJ decision 10 min ago: careful until 1:00 PM."],
        ["Careful · Retail Sales m/m 10m", "USD Retail Sales m/m in 10 min: careful until 10:00 PM."]], r)
    r = await j(F3); check("a sit-out beats an opportunity day; one line per event; coming up", r == ["Sit out · NFP day", "opp",
        ["Fed week: dollar markets (dollar pairs, metals, US indices, coins). Sit out until Thu 9:00 AM."],
        ["Opportunity day after the Fed: dollar markets are back. Trade Asia to New York today."],
        "Coming up: ECB week, euro pairs off from Mon Dec 14 9:00 AM", None], r)
```

- [ ] **Step 2: Run it and watch it fail.** Run `bash tests/runall.sh t_sitout`. Expected: `part2` `FAIL` lines (`sitCcys is not defined`).
- [ ] **Step 3: Implement** `SIT_SHORT`, `SIT_WORDS`, `sitCcys`, `sitFor`, `sitNow` and `sitSoon` by the rules and copy above.
- [ ] **Step 4: Run the tests.** Run `bash tests/runall.sh t_sitout`. Expected: every part 1 and part 2 line `ok`, and `errors: none`.
- [ ] **Step 5: Commit** with the message "News sit-out 2: which markets, and one answer per market".

---

### Task 3: The box and chop read (core), and rows carry whole hourly candles

**Files:**
- Modify: `index.html` core, the macro row object (around line 2388). In the same `intra ? { … }` spread, add `k1: { t, o, h, l, c }`: the last 120 values of `k1h.t/o/h/l/c`.
- Modify: `index.html` core, after `sitSoon`: the read functions.
- Test: `tests/t_sitout.py` (add `part3`).

**Interfaces:**
- Consumes: `Win` (with `from`, `at`, `kind`), `fmtPrice`, `phtHM`, `phtWd` (Task 2).
- Produces:
  - `sitBox(k, from, to) → { hi, lo, n } | null`: candles with `from <= t < to`; `null` when `n < 6`.
  - `sitChop(k, to) → { overlap, twoWay, choppy } | null`, from the last 13 candles with `t < to`; `null` with fewer than 13.
  - `sitBreak(k, box, at, price) → "up-held" | "down-held" | "back-inside" | "up-try" | "down-try" | "inside"`.
  - `sitRead(k, win, now, adr, price) → { box, chop, brk, text }`.
  - `r.k1` on forex, metals and index rows.

**Rules:**
- **Overlap**, between a candle and the one before it: `min(h) − max(l) >= 0.5 × min(range a, range b)`. There are 12 checks across the 13 candles.
- **Wicks both ways:** `h > l`, and both `h − max(o, c)` and `min(o, c) − l` are at least `0.25 × (h − l)`. Count it on the last 12 candles.
- **Choppy:** `overlap >= 8 && twoWay >= 4`.
- **`sitBreak`** uses the closes of candles with `t >= at`, then the price:
  1. **up-held:** the last 2 closes are above `hi` and `price > hi`;
  2. **down-held:** the mirror image, below `lo`;
  3. **back-inside:** any close is outside, and the price is inside `[lo, hi]`;
  4. **up-try / down-try:** the price is outside, but neither held nor back inside;
  5. **inside:** anything else.
- **`sitRead`:**
  - For `kind "sit"`: the box is `sitBox(k, win.from, now)`, the chop is `sitChop(k, now)`, and there's no `brk`.
  - For `kind "opp"`: the box is `sitBox(k, win.from, win.at)` (frozen at the release), and `brk = sitBreak(k, box, win.at, price)`.

**Exact text:**
- **Too few candles** (`box` null): `Too early for a box.`
- **Sit:** `Stuck in a box since ${since}: ${fmtPrice(lo)} to ${fmtPrice(hi)}, ${x} of a usual day.`, followed by a space and the chop sentence.
  - `since` is the full weekday of `win.from` for rate weeks ("Monday"), or `phtHM(win.from)` for CPI and NFP.
  - `x = ((hi − lo) / adr).toFixed(1)`. Leave out `, ${x} of a usual day` when `adr` is missing.
  - The chop sentence is `Choppy: candles overlap, wicks both ways.`, or `Drifting: candles mostly don't overlap.`, or nothing when `chop` is null.
- **Opp:**

  | `brk` | Text |
  |---|---|
  | up-held | `Broke above the box and held.` |
  | down-held | `Broke below the box and held.` |
  | back-inside | `Broke out, then came back inside the box.` |
  | up-try | `Above the box, not held yet.` |
  | down-try | `Below the box, not held yet.` |
  | inside | `Still inside the box.` |

- [ ] **Step 1: Write the failing test.** Add `part3`:

```python
# hourly candles from t0: a list of [o, h, l, c]
KH = "const t0 = Date.UTC(2026, 11, 7, 1, 0), kh = a => ({ t: a.map((_, i) => t0 + i * 3600e3), o: a.map(x => x[0]), h: a.map(x => x[1]), l: a.map(x => x[2]), c: a.map(x => x[3]) }), chop = Array.from({ length: 30 }, (_, i) => i % 2 ? [100.6, 100.95, 100.05, 100.4] : [100.4, 100.95, 100.05, 100.6]), trend = Array.from({ length: 30 }, (_, i) => [100 + i, 100.95 + i, 99.98 + i, 100.9 + i]);"
B1 = KH + """const k = kh(chop), end = t0 + 30 * 3600e3, b = sitBox(k, t0, end), c = sitChop(k, end), tr = sitChop(kh(trend), end);
  return [b, [c.overlap, c.twoWay, c.choppy], tr.choppy, sitBox(kh(chop.slice(0, 5)), t0, end), sitChop(kh(chop.slice(0, 12)), end)];"""
B2 = KH + """const pre = chop.slice(0, 20), at = t0 + 20 * 3600e3, box = { hi: 100.95, lo: 100.05, n: 20 }, go = (post, px) => sitBreak(kh([...pre, ...post.map(c => [c, c + 0.05, c - 0.05, c])]), box, at, px);
  return [go([101.5, 101.6, 101.7], 101.8), go([101.5, 100.5], 100.5), go([100.3, 100.6], 100.6), go([99.5, 99.4], 99.3), go([100.5, 101.5], 101.6), go([101.5, 101.6], 100.7)];"""
B3 = KH + """const k = kh(chop), sit = { kind: 'sit', ev: 'fed', from: t0, at: t0 + 60 * 3600e3 }, cpi = { kind: 'sit', ev: 'cpi', from: t0, at: t0 + 12 * 3600e3 }, opp = { kind: 'opp', ev: 'fed', from: t0, at: t0 + 20 * 3600e3 };
  const k2 = kh([...chop.slice(0, 20), [101.4, 101.6, 101.3, 101.5], [101.5, 101.8, 101.4, 101.7]]);
  return [sitRead(k, sit, t0 + 30 * 3600e3, 1.3, 100.5).text, sitRead(kh(chop.slice(0, 12)), cpi, t0 + 12 * 3600e3, null, 100.5).text, sitRead(k2, opp, t0 + 22 * 3600e3, 1.3, 101.8).text, sitRead(kh(chop.slice(0, 3)), sit, t0 + 3 * 3600e3, 1.3, 100.5).text];"""
ROW = "const r = MACRO.rows.find(x => x.k1); return r ? [r.k1.t.length <= 120, ['t', 'o', 'h', 'l', 'c'].every(f => Array.isArray(r.k1[f]) && r.k1[f].length === r.k1.t.length), r.k1.t.at(-1) === r.c1.t.at(-1)] : 'no row with k1';"

async def part3(pg, q, wait):
    print("3) box and chop")
    j = lambda js, _q=q: _q("() => { " + js + " }")
    r = await j(B1); check("the box, choppy against trending, too few candles", r == [{"hi": 100.95, "lo": 100.05, "n": 30}, [12, 12, True], False, None, None], r)
    r = await j(B2); check("after the release: held above, back inside, still inside, held below, not held yet, back inside on price", r == ["up-held", "back-inside", "inside", "down-held", "up-try", "back-inside"], r)
    r = await j(B3); check("the words", r == ["Stuck in a box since Monday: 100.05 to 100.95, 0.7 of a usual day. Choppy: candles overlap, wicks both ways.", "Stuck in a box since 9:00 AM: 100.05 to 100.95.", "Broke above the box and held.", "Too early for a box."], r)
    await q("() => { MACRO.at = 0; macroScan(true); }"); ok = await wait("() => MACRO.rows.some(r => r.k1)", 90)
    r = await j(ROW); check("forex, metals and index rows carry whole hourly candles (k1)", ok and r == [True, True, True], r)
```

- If `macroScan(true)` isn't the force-refresh call, use the forex overview's own refresh: grep `async function macroScan`. Ledger the call you used.
- `fmtPrice(100.05)` gives `"100.05"`, because values of 100 or more use 2 decimals.

- [ ] **Step 2: Run it and watch it fail.** Run `bash tests/runall.sh t_sitout`. Expected: `part3` `FAIL` lines.
- [ ] **Step 3: Implement** `k1` on rows and `sitBox`, `sitChop`, `sitBreak` and `sitRead` by the rules above.
- [ ] **Step 4: Run the tests.**
  - Run `bash tests/runall.sh t_sitout t_focus t_pair`.
  - Expected: `errors: none` in all three. Rows grew a field, and the Focus and Pair Picker tests read rows.
- [ ] **Step 5: Commit** with the message "News sit-out 3: the box and chop read; rows carry whole hourly candles".

---

### Task 4: Inside Event risk — the read, the banner, Today's read, fresh box reads

**Files:**
- Modify: `index.html` extras, the Event risk block (around lines 10340–10405): `riskRead`, `riskRender`, plus new `SIT`, `sitWins`, `sitRows`, `sitBoxLines`.
- Modify: `index.html` extras, `fundCardsData` (line ~10836, the card warnings) and the "Today's read" header bits (line ~10887).
- Test: `tests/t_sitout.py` (add `part4`).

**Interfaces:**
- Consumes: `sitWindows`, `sitFor`, `sitNow`, `sitSoon`, `sitRead`, `adrOf` (core); `calAll`, `klines`, `MACRO`, `FC` (`FC.call.top3`, `FC.day`), `riskPositions`.
- Produces:
  - **`SIT = { wins: null, at: 0, k: {} }`.** `k[sym] = { at, k, err }`.
  - **`sitWins(now = Date.now()) → Win[]`.** It returns `sitWindows(now − 8 × 864e5, now + 8 × 864e5, calAll())`. The cache holds only while `now` is within 60 s of the `now` it was built for. Tests replace `window.sitWins`.
  - **`sitRows(syms, now, needAfter = 0) → Promise<void>`.** For each symbol (at most 4), whose row `k1` is missing, older than 20 minutes (`now − MACRO.at > 20 × 60e3`), or older than `needAfter`:
    - fetch `klines(sym, "1h", 120)` into `SIT.k[sym]`, at most once every 15 minutes per symbol;
    - on failure set `err`;
    - when the fetches land, redraw what's on screen (`riskRender` if `page === "tday"`, plus the chip in Task 6).
  - **`sitKOf(sym, now, needAfter = 0) → k | null`.** It returns fresh row candles, or `SIT.k[sym].k` when that is fresh, or `null`. "Fresh" means no older than 20 minutes and newer than `needAfter`.
  - **`sitBoxLines(now, wins) → string[]`.** At most 4 lines, `"${name}: ${sitRead(...).text}"`.
    - The markets, deduplicated and in this order: the Focus week call's top 3 (`FC.call.top3`), today's top 3 (`FC.day.top`; `FC.day` is `{ top, since }`), then the markets of open positions (`riskPositions()` symbols, mapped to rows by `sitCcys` names).
    - Only markets whose `sitFor` state is `"sit"` or `"opp"` are kept.
    - With no fresh candles the line reads `"${name}: Box read not ready yet."`.
    - Opp reads need candles newer than `win.at`. `sitBoxLines` calls `sitRows` for whatever is missing.
  - **`riskRead(now)`** also returns `sit: sitNow(now, wins)` and `soon: sitSoon(now, wins)`.
    - For each Fed/ECB/BoE/CPI/NFP window whose release is within ±1 h of `now`, it adds the item `{ lvl: 2, id: "rel:" + win.id.slice(4), short: "<Fed decision> in 40m" | "<Fed decision> now", txt, noAlert: true }`. `txt` is `"${title} at ${phtDay(at).slice(0, 3)} ${phtHM(at)}: price can whip both ways around the release."`
    - Sit and opp lines never raise `level` by themselves.

**Screens:**
- **Banner (`riskRender`):** after the existing list, add a "Sit out" part when `R.sit.length || R.soon`. It holds:
  - each `R.sit` line;
  - the `sitBoxLines` lines (smaller, under the sit lines);
  - the `R.soon` line.
  - Element ids: `#rkSit` (the part), `.rksl` (each sit or opp line), `.rkbx` (each box line), `.rksoon`.
  - When nothing else is flagged, the header text stays "✓ No event risk flagged". Sit lines aren't event risk levels.
- **Today's read cards:**
  - Market per card: `{ sym: c.sym, name: c.k === "US dollar" ? "US Dollar Index" : c.k }`.
  - When `sitFor` gives `"sit"`, add the warning `[0, "Sit out: ${label} until ${D(end)} ${HM(end)}"]` first in `L`, before `rkL`.
- **Header bits:** while any sit is active, `bits.unshift('<b class="dn" title="…">⚠ Sit out: ${label}</b>')`. The label is the first `R.sit` entry with `state "sit"`.

- [ ] **Step 1: Write the failing test.** Add `part4`. The JS stubs `sitWins` to a Fed week built for "now", like this:

```python
STUB = """window.__sw = window.__sw || window.sitWins; const now = Date.now(), H = 3600e3, mk = (kind, ev, ccy, at, start, end, title, label) => ({ id: kind + ':' + ev + ':t', kind, ev, ccy, at, start, end, opp: end, from: start, title, label });
  window.__fed = (rel = 30 * H) => [mk('sit', 'fed', 'USD', now + rel, now - 48 * H, now + rel + 6 * H, 'Fed decision', 'Fed week'), mk('opp', 'fed', 'USD', now + rel, now + rel + 6 * H, now + rel + 30 * H, 'Fed decision', 'after the Fed')];
  window.sitWins = () => window.__fed();"""
R1 = STUB + """window.sitWins = () => []; const base = riskRead().level; window.sitWins = () => window.__fed(); const a = riskRead(); window.sitWins = () => window.__fed(40 * 60e3); const b = riskRead(); window.sitWins = () => [];
  return [a.level === base, a.sit.map(x => x.line.slice(0, 22)), a.items.some(x => x.noAlert), b.level, b.items.filter(x => x.noAlert).map(x => x.short), b.items.find(x => x.noAlert).id];"""
SOON = """window.sitWins = window.__sw; CAL.items = []; CAL.weeks = {}; SIT.wins = null; const s = sitSoon(Date.UTC(2026, 11, 5, 4, 0), sitWins(Date.UTC(2026, 11, 5, 4, 0))); return s && s.line;"""

async def part4(pg, q, wait):
    print("4) Event risk, banner, Today's read, fresh reads")
    j = lambda js, _q=q: _q("() => { " + js + " }")
    r = await j(R1); check("sit lines don't raise the level; the release hour is level 2 without an alert", r == [True, ["Fed week: dollar marke"], False, 2, ["Fed decision in 40m"], "rel:fed:t"], r)
    r = await j(SOON); check("the weekend before a Fed week, calendar empty: coming up from the table", r == "Coming up: Fed week, dollar markets off from Mon Dec 7 9:00 AM", r)
```

  Then add these checks, in the same style (each a JS snippet and a `check`):
  - **`BANNER`:**
    - Set the stub, then set `FC.call = { top3: [{ sym: <Gold row sym>, name: 'Gold', k: 'metals' }] }` and `FC.day = { top: [], since: 0 }`.
    - Give the Gold row a `k1` from `kh(chop)` with its times shifted to end now. Set `MACRO.at = Date.now()`.
    - Call `goPage('tday')`, then `riskRender()`.
    - Check: `#rkSit .rksl` text starts with "Fed week: dollar markets", `.rkbx` text starts with "Gold: Stuck in a box since", and the header still says "No event risk flagged".
  - **`READ`:**
    - The Gold card's first `L` line is `"Sit out: Fed week until …"`; the Oil card has no "Sit out" line.
    - `fundReadHTML()` contains `"⚠ Sit out: Fed week"`.
  - **`FRESH`:**
    - Wrap `window.klines` to count calls and return a made-up `k`.
    - Set `MACRO.at = Date.now() − 30 × 60e3`.
    - `await sitRows([goldSym], Date.now())` twice gives exactly 1 fetch.
    - With `klines` rejecting and `SIT.k = {}`, `sitBoxLines` gives `"Gold: Box read not ready yet."`.
    - An opp window whose `at` is newer than `MACRO.at` never uses the row's candles. Check that `sitKOf(goldSym, now, at)` is `null` before the fetch.
  - Restore `window.sitWins = window.__sw`, `klines` and `FC` at the end of the part.

- [ ] **Step 2: Run it and watch it fail.** Run `bash tests/runall.sh t_sitout`. Expected: `part4` `FAIL` lines.
- [ ] **Step 3: Implement** `SIT`, `sitWins`, `sitRows`, `sitKOf`, `sitBoxLines`, the `riskRead` additions, the banner part, the card lines and the header bit, as specified above.
- [ ] **Step 4: Run the tests.** Run `bash tests/runall.sh t_sitout t_risk t_fund t_brief`. Expected: `errors: none` in all four.
- [ ] **Step 5: Commit** with the message "News sit-out 4: Event risk lines, the banner, Today's read, fresh box reads".

---

### Task 5: Alerts — sit-out start, opportunity day, protect your trade, the quiet phone

**Files:**
- Modify: `index.html` extras.
  - `riskTick`: call `sitTick(now)`; skip items with `noAlert` in the general alert loop; merge the protect rule.
  - The Telegram wrapper (line ~10425): call `sitQuiet(n)` before `_ncAdd(n, push)`.
- Modify: `index.html` focus script, `fcNotify` (line ~13531): add `sitSym` to the shift alert.
- Test: `tests/t_sitout.py` (add `part5`).

**Interfaces:**
- Consumes: `sitWins`, `sitFor`, `sitNow`, `sitBoxLines`, `sitRows` (Task 4); `phtWd`, `sitBack`, `SIT_SHORT`, `SIT_WORDS` (Task 2); `riskPositions`, `notify`, `RISK_SEEN`, `lsGet`/`lsSet`.
- Produces:
  - `sitTick(now = Date.now())`, called from `riskTick` once a minute.
  - `sitQuiet(n) → n`.
  - `SIT_QUIET = ["Setups", "Breakouts", "Money flow"]`.

**`sitTick` rules** (every alert has kind `"Event risk"`; ids are stored in `RISK_SEEN` with a timestamp):
- **When a sit-out starts** (id = `win.id`, once per window):
  - title `🚫 ${label}: sit out ${SIT_SHORT[ccy]} until ${D(end)} ${HM(end)}`;
  - body: `Off: ${SIT_WORDS[ccy]}.`, then a space and either `${WD(opp)} from ${HM(opp)} is the opportunity day.` (rate) or `${CPI|NFP} at ${HM(at)}; back ${back} from ${HM(opp)}.` (data), then a space and `You planned to keep risk off the table.`
- **When the opportunity day starts** (id = `win.id`, the `opp:` id):
  - The first tick inside it records `SIT.oppSeen[win.id] = now` and calls `sitRows` for the box markets.
  - It sends when every box line is ready (none reads "not ready"), or 3 minutes after `oppSeen`, whichever comes first.
  - Title: `✅ Opportunity day ${label}: ${SIT_SHORT[ccy]} are back`.
  - Body: the `sitBoxLines` joined with a space, or `Box reads not ready yet.`
- **Protect your trade**, for each `riskPositions()` trade whose market (mapped with `sitCcys({ sym: p.sym })`) is in a sit window:
  - `pos:${p.id}:${win.id}` when the window starts: title `🛡️ You hold a ${name} ${long|short} into a ${label}`, body `Decide before ${D(at)} ${HM(at)}: close it, take partial profit, or move the stop to break-even.`;
  - `pos:${p.id}:rel:${win.id.slice(4)}` from 1 h before the release: title `🛡️ ${bank|US CPI|US NFP} in 1 hour: protect your ${name} ${long|short}`, body `${msg of sitFor}`.
  - The second id is the same id the old 1.5R rule builds from the release-hour item (`"pos:" + p.id + ":" + top.id`). So a trade at 1.5R gets one alert, not two.
- **The general level-2 loop in `riskTick` skips items with `noAlert`.**

**`sitQuiet(n)`**, only when `SIT_QUIET.includes(n.kind)`:
- The market is `{ sym: n.sitSym || n.sym }`, or `null` when neither is set.
- When `sitFor(market, now, sitWins(now)).state === "sit"`: `n.title = f.short + ": " + n.title`, and `n.noTg = true`.
- When `"careful"`: only the title prefix.
- Otherwise: no change.
- `fcNotify` sets `sitSym` on the shift alert to `(FC.live.top3.find(i => i.k === shift.to) || {}).sym`.

- [ ] **Step 1: Write the failing test.** Add `part5`, using Task 4's `STUB` and these checks:
  - **`START`:**
    - Clear `RISK_SEEN` and `NC`, then call `sitTick()` twice.
    - Exactly 1 `"Event risk"` alert whose title starts with `"🚫 Fed week: sit out dollar markets until "`, and whose detail contains `"You planned to keep risk off the table."`.
  - **`RELOAD`:** call `pg.reload()` then `ready(pg)`, set the stub again, call `sitTick()`, and check there is still no second alert with that title (`RISK_SEEN` persisted).
  - **`OPP`:**
    - Stub windows where the opp window started 1 minute ago and the box market's candles aren't ready (`klines` pending forever).
    - The first `sitTick()` sends nothing.
    - Set `SIT.oppSeen[id] = Date.now() − 3 × 60e3 − 1000` and call `sitTick()` again: 1 alert titled `"✅ Opportunity day after the Fed: dollar markets are back"` with `"Box reads not ready yet."`.
  - **`PROTECT`:**
    - Mock a cTrader long position on `GBPUSD`, the same way `t_risk` does (`CTT.state = 'ready'`, `CTT.byId`, `CTT.spots`, `CTT.positions`), plus a long on `XAUUSD` at +5R.
    - With the release 40 min away: GBPUSD gets 2 alerts (start and 1 hour). XAUUSD gets the start alert plus exactly 1 more (not 2) for the release hour.
    - No alert has a title starting `"⚠️ Event risk: Fed decision"`.
  - **`QUIET`:**
    - Set up the Telegram mock: `window.tgOn = () => true`; `lsSet(TG_KEY, { kinds: { Setups: true, Breakouts: true, "Money flow": true } })`; `window.tgSend = t => (window.__tg = (window.__tg || []).concat(t), Promise.resolve({ ok: true }))`.
    - `ncAdd({ kind: "Setups", sym: goldSym, title: "NBB long triggered" })` lands in `NC` with title `"Sit out · Fed week: NBB long triggered"`, and `__tg` stays empty.
    - The same for an EUR/GBP symbol: `__tg` has 1 entry.
    - With the stub switched to the opp window being active: the Gold alert's title is unchanged and it goes to `__tg`.
    - `ncAdd({ kind: "Price", sym: goldSym, … })` during the sit still goes to `__tg`.
- [ ] **Step 2: Run it and watch it fail.** Run `bash tests/runall.sh t_sitout`. Expected: `part5` `FAIL` lines.
- [ ] **Step 3: Implement** `sitTick`, `SIT.oppSeen`, the `riskTick` changes, `SIT_QUIET`/`sitQuiet` (called in the Telegram wrapper before `_ncAdd`), and `sitSym` in `fcNotify`.
- [ ] **Step 4: Run the tests.** Run `bash tests/runall.sh t_sitout t_risk t_nc t_ncset t_focus`. Expected: `errors: none` in all five.
- [ ] **Step 5: Commit** with the message "News sit-out 5: sit-out and opportunity-day alerts, protect your trade, a quiet phone".

---

### Task 6: Tags — the Focus card, the boards, the chart chip

**Files:**
- Modify: `index.html` focus script: `fcTodayHTML` (line ~13580), `fcWeekHTML` (~13608) and `fcWeekLine` (~13662).
- Modify: `index.html` UI script, the board rows:
  - every place that renders `dayTag(r)` (~6088, ~6349);
  - the name line of `renderDay`, `renderSwing`, `renderAots` and `renderPre` for macro rows (`r.macro`);
  - a new `<div id="sitStrip" class="sitstrip" hidden>` directly above `#mktSeg`, drawn by `sitStripRender()` from `renderBoards` and from `riskTick`.
- Modify: `index.html` chart toolbar markup (line ~7909): `<button class="chday" id="chSit" hidden>` right after `#chDay`, plus a `<div id="chSitPop" class="chsitpop" hidden>` popover. They are drawn by `sitChip()`, which runs wherever `tdChip()` is called, and from `riskTick`.
- CSS: `.tag.sit` (red), `.tag.careful` (amber), `.tag.opp` (green), `.sitstrip`, `.chsitpop`. Reuse the existing `.tag`, `.chday.dn/.warn/.up` colours.
- Test: `tests/t_sitout.py` (add `part6`).

**Interfaces:**
- Consumes: `sitFor`, `sitNow`, `sitWins`, `sitKOf`, `sitRead`, `sitRows` (Tasks 2–4); `CH.sym`, `chName`, `rowOf`/`MACRO.by`.
- Produces:
  - `sitTagHTML(m, now = Date.now()) → string`: `""` when `sitFor` gives `null`, otherwise `<span class="tag ${state}" title="${msg}">${short}</span>`.
  - `sitStripRender()`.
  - `sitChip()`.

**Rules:**
- **Focus card:**
  - Every top-3 market (today's rows and the week's chips) gets `sitTagHTML` after its name.
  - When the week call's leader group has a top-3 market whose state is `"sit"`, `fcWeekLine` and the card's call line add ` Sit out until ${D(end)} ${HM(end)} (${label}), then trade it.`
- **Boards:**
  - Macro rows (`r.macro`) get `sitTagHTML(r)` next to `dayTag(r)`. Coin rows don't.
  - `#sitStrip` is shown while `sitNow` has a sit entry for USD, EUR or GBP, with text `Sit out now: ` + entries joined by ` · `. Each entry is `${label} (${SIT_SHORT[ccy]}) until ${D(end)} ${HM(end)}`; the USD entry uses `dollar markets, metals, US indices, coins` for its brackets.
- **The chip:**
  - The market is `{ sym: CH.sym, name: chName(CH.sym) }`.
  - Hidden when `state` is `null`. Its text is `short`. Its class is `chday dn` (sit), `chday warn` (careful) or `chday up` (opp).
  - A click toggles `#chSitPop`, showing `msg`, then the `also` lines, then the box read (from `sitKOf` when there are candles, otherwise nothing; call `sitRows` for the symbol). Escape closes it.
  - The toolbar is shared with the Desk, so the chip shows in desk mode too.

- [ ] **Step 1: Write the failing test.** Add `part6` with Task 4's `STUB` and these checks:
  - **`FOCUS`:**
    - Set `FC.call` with top 3 Gold, Silver and EUR/GBP (leader "metals") and `FC.day = { top: [Gold item], since: 0 }`, then `renderFocus(xRows())` on `macroov`.
    - `#xFocus` has the text "Sit out · Fed week" at least twice, and EUR/GBP's chip has no tag.
    - `fcWeekLine()` contains `"Sit out until "` and `"(Fed week), then trade it."`.
  - **`BOARDS`:**
    - Set `MK.sel = 'all'` (`MK_OPTS` key for crypto plus macro rows), then `renderBoards()` on the boards page.
    - At least one macro row contains `.tag.sit`. No coin row contains `.tag.sit`.
    - `#sitStrip` is visible, with text starting `"Sit out now: Fed week (dollar markets, metals, US indices, coins) until "`.
  - **`CHIP`:**
    - Call `chSetSym(<Gold sym>)`.
    - `#chSit` is visible, with text `"Sit out · Fed week"` and class containing `dn`.
    - A click shows `#chSitPop` with text starting `"Fed week: sit out until "`. Escape hides it.
    - Switch to `<EUR/GBP sym>`: `#chSit` is hidden.
  - **`NOROW`:**
    - Set `CH.sym = 'CT:USDTRY'` with no row, then call `sitChip()`.
    - `#chSit` is hidden (TRY isn't in the currency set, so the market is clear), with no page error.
    - Then call `chSetSym('BTCUSDT')` with its row removed from `bySym`: the chip shows `"Sit out · Fed week"`, and the popover has no box read line and no error.
  - **`DESK`:** turn desk mode on (as `t_desk` does: a chart tab, desktop width), then check `#chSit` is visible.
  - **`PHONE`:** at 390 px wide, check there's no horizontal scroll on the boards page and on Charts.
- [ ] **Step 2: Run it and watch it fail.** Run `bash tests/runall.sh t_sitout`. Expected: `part6` `FAIL` lines.
- [ ] **Step 3: Implement** `sitTagHTML`, the Focus additions, the board tags, `#sitStrip`/`sitStripRender`, `#chSit`/`#chSitPop`/`sitChip`, and the CSS.
- [ ] **Step 4: Run the tests.** Run `bash tests/runall.sh t_sitout t_focus t_mkts t_desk t_charts t_smoke`. Expected: `errors: none` in all six.
- [ ] **Step 5: Commit** with the message "News sit-out 6: tags on the Focus card, the boards and the chart".

---

### Task 7: The ticket's "sure?" step, notes, version, regression

**Files:**
- Modify: `index.html` trade script:
  - `trSubmit` (~12445) and `trPreview`'s button label (~11763);
  - `qtPlace` (~12148) and `qtUpdate`'s message;
  - the position tool's `$("tpGo").onclick` (~12416).
- Modify: `CLAUDE.md`, adding a "News sit-out" bullet after the "Focus this week" bullet.
- Run: `TZ=Asia/Manila bash bump-version.sh`.
- Test: `tests/t_sitout.py` (add `part7`).

**Interfaces:**
- Consumes: `sitFor`, `sitWins` (Tasks 2 and 4).
- Produces: `sitGate(sym) → null | { f, text }`.
  - It is `null` unless `sitFor({ sym, name: trName(sym) }, now, sitWins(now)).state` is `"sit"` or `"careful"`.
  - `text`, for sit: `${f.short.replace("Sit out · ", "")} until ${D(f.until)} ${HM(f.until)}. You planned to keep risk off the table.`
  - `text`, for careful: `${f.msg} Spreads widen and fills slip around releases.`

**Rules (all three places):**
- When `sitGate(sym)` isn't `null`, the order needs an arm, even with `trCfg().confirm` off. Reuse each place's own arm, which expires after 5 seconds:
  - `trSubmit`: `TR.armed`;
  - `qtPlace`: `QT.armed`;
  - the position tool: `dataset.armed`.
- While armed for a sit-out, the label is `Sit out: place anyway?` (careful: `Careful: place anyway?`). The reason (`text`) shows in that place's warning line (`#trWarn`, `QT.err`, `#tpWarn`).
- One arm covers both confirm and the sit-out. The sit-out label wins.
- After a successful send, `trLog` writes `Placed during a sit-out (${label})` or `Placed during a careful window (${title})`.
- Close (2111), amend (2110) and cancel (2108) are never changed.

**The CLAUDE.md bullet** (one bullet, in the file's style, naming):
- `sitWindows`, `SIT_BANKS`, `ECB_DATES`, `BOE_DATES`, `sitCcys`, `sitFor`, `sitNow`, `sitSoon`, `sitRead`;
- extras `SIT`, `sitWins`, `sitRows`, `sitKOf`, `sitBoxLines`, `sitTick`, `sitQuiet`/`SIT_QUIET`;
- `sitTagHTML`, `#sitStrip`, `#chSit`, `sitGate`;
- rows' `k1`;
- the spec path;
- test `t_sitout`.

- [ ] **Step 1: Write the failing test.** Add `part7`, using the cTrader mock as in `t_trade.py` (`CT_TRADE["log"]`, message 2106 = new order). Use Task 4's `STUB` with Gold in a Fed week and `trCfg().confirm` off:
  - **`TICKET`:**
    - Set the Trade page ticket to Gold, market, a valid size, then click `#trGo` (grep the button id).
    - The 2106 count is unchanged; the button text is `"Sit out: place anyway?"`; `#trWarn` contains `"Fed week until "`.
    - Click again: the 2106 count goes up by 1, and the trade log contains `"Placed during a sit-out (Fed week)"`.
  - **`EXPIRE`:** arm, then move `TR.armed` back by 6 s (`TR.armed = Date.now() − 1`) and click. It arms again (no new 2106) instead of sending.
  - **`QUICK`:**
    - On the chart: `qtPlace('buy')` once → no 2106, and `QT.err` contains `"Fed week until "`.
    - `qtPlace('buy')` again → 1 new 2106.
  - **`TOOL`:** draw a long position tool on Gold the way `t_trade.py` does (lines ~140–146).
    - The first `#tpGo` click gives the text `"Sit out: place anyway?"` and no 2106.
    - The second click → 1 new 2106.
  - **`CLEAR`:** with `window.sitWins = () => []` and confirm off, one ticket click sends at once (1 new 2106).
  - **`CLOSE`:** with the stub on and an open Gold position, closing it from the order panel sends 2111 on the first click.
- [ ] **Step 2: Run it and watch it fail.** Run `bash tests/runall.sh t_sitout`. Expected: `part7` `FAIL` lines.
- [ ] **Step 3: Implement** `sitGate` and the three arm changes, the labels, the warnings and the log line.
- [ ] **Step 4: Run the tests.** Run `bash tests/runall.sh t_sitout t_trade t_mexc t_desk`. Expected: `errors: none` in all four.
- [ ] **Step 5: Notes and version.**
  - Add the CLAUDE.md bullet.
  - Run `TZ=Asia/Manila bash bump-version.sh`.
  - Expected: `version.json`, `index.html` and `sw.js` show the new version (`git diff --stat` lists all three).
- [ ] **Step 6: Regression.**
  - Run:
    ```bash
    bash tests/runall.sh t_sitout t_risk t_focus t_td t_dst t_fund t_brief t_cbread t_calview t_nc t_ncset t_trade t_mexc t_desk t_tabs t_mkts t_charts t_smoke t_pair > /tmp/claude-0/-home-user-alt-scanner/13e31430-d692-5c15-b8c0-a12b3c9d5f1a/scratchpad/sitout-regress.txt 2>&1; grep -c "errors: none" /tmp/claude-0/-home-user-alt-scanner/13e31430-d692-5c15-b8c0-a12b3c9d5f1a/scratchpad/sitout-regress.txt
    ```
  - Expected: `19`, and no `FAILED` line (`grep FAILED` on the file prints nothing).
- [ ] **Step 7: Commit** `index.html`, `CLAUDE.md`, `version.json`, `sw.js` and `tests/t_sitout.py` with the message "News sit-out 7: the ticket's sure? step, notes, version".
