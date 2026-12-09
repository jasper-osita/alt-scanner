# Focus this week + top 3 today — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A card on the forex overview that ranks metals, forex and US indices for the week. It keeps a fixed weekly call
plus a live read and a shift alert, lists a top 3 for the week, and shows a live top 3 for today with a new-runner alert.
The Trading day page gets one line in each view.

**Architecture:**
- **The math** (DOM-free, so the cloud watcher can still run core): a "focus" block in `<script id="core">`. It holds the
  week boundary, range vs normal, group, currency and market scores, and the day score. `analyse` gains two small row
  fields, `d1` and `pace24`.
- **Everything with state or DOM:** a new `<script id="focus">` after `<script id="desk">`. It holds the weekly call
  loader and storage, the live read, reasons, shift and runner tracking, the card, the minute tick, and the bell kind.
- **Hooks:** `renderMacro` calls `renderFocus(rows)`. The Trading day views call two line helpers.

**Tech Stack:** Vanilla JS in `index.html`. Tests are Python Playwright with the mocks in `tests/mock.py`, run by
`tests/runall.sh`.

**Spec:** `docs/superpowers/specs/2026-12-04-weekly-focus-design.md` (approved by Jas, 5 Dec, top 3 included).

## Global Constraints
- **Session times:** always through the session clock (`sessD`/`sessH`/`tdKey`/`tdStart`), never plain PHT.
- **The week:** it opens at session Monday 8:00 (8 AM PHT in New York summer time, 9 AM in winter). From Friday's broker
  close (session Saturday 5:00) until then, show **next week's** call.
- **Groups** (exact names):
  - Metals = Gold, Silver, Platinum, Palladium.
  - US indices = S&P 500, Nasdaq 100, Dow Jones, Russell 2000.
  - Forex = rows whose group is "Forex" (or "MEXC Forex" when no broker forex) with the pair in `FX_PAIRS`.
  - Rows come from `xRows()`.
- **Minimums:** 2 metals and 2 indices; for forex, one currency with 5 of its 7 pairs.
- **Week score:**
  - range part 0–60 (50% of normal or less = 0, 100% = 30, 150%+ = 60, straight line);
  - plus 40 × the share trending;
  - market score = range part + 40 if in a clean trend.
- **Day score:**
  - pace 0–50: 1× usual pace = 25, 2×+ = 50; the expected share has a floor of 0.1;
  - momentum 0–35: 1H and 4H the same way = 20, +15 for momo stage "momentum" or AOTS 1H/4H, −10 if `momo.stretched`;
  - room 0–15: day used ≤100% = 15, falling to 0 at 150%.
- **Shift:**
  - it needs a live lead of ≥15 points over the call's group, held ≥60 min;
  - one alert per week per new leader;
  - no alert when the call's group comes back to lead, or when the currency in play changes.
- **Runner alert:** once per market per trading day, only during session 8:00–18:00, never from rows older than 30 min.
- **Bell:** kind "Money flow". On in the app; Phone (Telegram) off by default (`TG_OFF`).
- **Storage:** localStorage `finder-focus`, the last 8 weeks plus today. Not synced.
- **Network:** the only new traffic is the call's fetch, once per week per device (cut at the week's open). A failure
  retries after 10 min. Never start a scan.
- **Copy:** plain language, sentence case. "Normal" gets the hint "the average day over the 4 weeks before".
- **Tests:**
  - Mocks only: no network, never place orders.
  - A test fails on a Traceback or `errors: [...]`.
  - New test file `tests/t_focus.py` with parts `part1…part6` and `check(name, ok, detail)`, as in `tests/t_desk.py`.
- **After each task:**
  - `TZ=Asia/Manila bash bump-version.sh`.
  - Commit as Jas: `git -c user.email=jasperosita18@gmail.com -c user.name="Jasper Osita" commit`, message ending with
    the Co-Authored-By and Claude-Session lines.

## Review Focus
1. **Stale rows passed off as live.** The forex scan refreshes only while a forex page is open. Expected:
   - the card says "as of 2:15 PM" (not "live") once the rows are over 20 min old;
   - no runner alert from rows over 30 min old.

   Tests: Task 5 (label), Task 4 (no alert).
2. **Rows without the new fields** (a scan from before this change, MEXC or exchange rows, missing `d1`/`pace24`).
   Expected: no crash; the market is left out of the score it can't compute. Tests: Task 2 (day), Task 3 (live week).
3. **The week across New York's clock change and the weekend window.** Expected: the open is 9 AM PHT in winter and
   8 AM in summer; Saturday after the broker close shows next week's. Test: Task 1.
4. **The first hour after the daily open** (a tiny expected share would blow up the pace). Expected: the share's floor of
   0.1 keeps pace finite. Test: Task 2.
5. **cTrader not connected, or some fetches fail.** Expected:
   - a call made from the markets that loaded, if the minimums are met;
   - otherwise no call stored, "Couldn't work out this week's call (…)", and a retry in 10 min, with the live read still
     shown.

   Test: Task 3.

---

### Task 1: Week scoring math (core)

**Files:**
- Modify: `index.html`, `<script id="core">`: a new block after `tdStart` (~line 3066), headed
  `/* ---- Focus this week: groups, the week, range vs normal, scores ---- */`.
- Create: `tests/t_focus.py`, holding `part1`, `main()` (served page as in `t_desk.py`: `serve()`, `setup(ctx)`, mocked
  sockets) and `PARTS = [part1]`.

**Interfaces:**
- Produces:
  - `FC_GROUPS = { metals: { label: "Metals", names: [...], min: 2 }, fx: { label: "Forex", min: 5 }, idx: { label: "US indices", names: [...], min: 2 } }`.
  - `fcGroupOf(r) → "metals"|"fx"|"idx"|null`.
  - `fcWeek(ms) → { open: number, key: number, next: boolean }`. `open` = real time of session Monday 8:00 of the week
    shown; `key` = that Monday's `tdKey`.
  - `fcRangeRatio(kd, cut, today = null) → number|null`.
    - `kd = {t,h,l}` daily candles. Uses those with `t + 864e5 <= cut`, stub days left out by `adrOf`'s rule (factor a
      shared helper out of `adrOf` if needed).
    - The mean range of the last 5, divided by the mean of the 20 before them. `null` under 25 usable.
    - `today = {hi, lo}`: when its range beats the mean of the last 5, it replaces the oldest of the 5.
  - `fcRangePts(x) → number` (0–60).
  - `fcTrend(s4h, s1d, a4) → "up"|"down"|null`: both states up/pullback-in-bull = up, both down = down; else
    `a4 && a4.dir` ("Long"→up, "Short"→down); else null.
  - Item shape for all scorers: `{ sym, name, k, pair?, range, trend, chg5 }`.
  - `fcMarketScore(it) → number`.
  - `fcGroupScore(items, min) → { score, range, n, trending, dir: "up"|"down"|"two-way" } | null`.
  - `fcFxScore(items) → { score, range, n, trending, ccy, dir: "stronger"|"weaker", pairs, all } | null`.
    - Per currency: its pairs; trending = the larger of rising and falling shares, the side read from base/quote.
    - The best currency wins; a tie goes to the bigger |5-day move|.
  - `fcRank(items) → { groups: [{ k, label, score|null, … }], leader: k|null, top3: item[] }`.
    - Groups are sorted by score, unranked last.
    - `top3` = the 3 best markets across all groups by `fcMarketScore`.

- [ ] **Step 1: Write the failing test (`part1` in `tests/t_focus.py`).** `pg.evaluate` builds synthetic inputs and
  returns values. The checks:

```python
check("range points", await q("() => [0.3, 0.5, 1, 1.5, 2].map(fcRangePts)") == [0, 0, 30, 60, 60])
# 25 days of range 10, then 5 days of 14 → 1.4; a Monday candle after the cut (range 100) doesn't count; under 25 usable → null
check("range vs normal", await q(RR) == [1.4, 1.4, None, 1.6])   # RR: kd builder; last value: today {range 20} replaces the oldest of the 5 → (14*4+20)/5/10
# the week: winter (Dec 2026) opens Mon 9:00 AM PHT, summer (Jul 2026) 8:00 AM; the weekend after Friday's close shows next week
check("week boundary", await q(WK) == [["2026-12-07T09:00", False], ["2026-12-07T09:00", False], ["2026-12-14T09:00", True], ["2026-07-06T08:00", False]])
#   inputs: Wed 2026-12-09 10:00 PHT, Sat 2026-12-12 05:30 PHT (before the 6:00 winter close), Sat 2026-12-12 06:30 PHT, Wed 2026-07-08 10:00 PHT
check("trend", await q(TR) == ["up", "down", None, "up"])   # Bull stack+Pullback in bull; Bear+Bear; mixed; mixed with a4 {dir:'Long'}
# metals ranges 1.5/1.4/1.3/1.2, 3 of 4 up → median 1.35 → 51 + 30 = 81, dir up; one metal only → null
check("group score", await q(GS) == [81, 1.35, 3, "up", None])
# a yen week: the 7 JPY pairs at 1.4, all XXX/JPY up; the other 21 at 0.8, untrending → JPY weaker, 7 of 7, 54 + 40 = 94
check("forex by the currency in play", await q(FXY) == ["JPY", "weaker", 7, 94])
# ordinary metals (all 1.0, 3 of 4) = 60: the yen week leads; a quiet forex week (all 0.8, EUR/USD and GBP/USD up) doesn't
check("rank: a yen week beats ordinary metals, a quiet forex week doesn't", await q(RK) == ["fx", "metals"])
check("top 3 across groups", await q(T3) == ["Gold", "GBP/JPY", "Silver"])   # by market score, any group
```

- [ ] **Step 2: Run it and see it fail.**
  Run: `bash tests/runall.sh t_focus`. Expected: FAIL (`fcRangePts is not defined`).
- [ ] **Step 3: Implement the Interfaces above in the core block.** No DOM. Use `tdKey`/`tdStart`/`sessD` for `fcWeek`.
  "Next" = session Saturday ≥ 5:00, Sunday, or Monday < 8:00.
- [ ] **Step 4: Run `bash tests/runall.sh t_focus`.** Expected: all `ok`, `errors: none`.
- [ ] **Step 5: Bump and commit:** "Focus: week scoring math (groups, range vs normal, currency in play)".

### Task 2: Day scoring, and rows that carry `d1` and `pace24`

**Files:**
- Modify: `index.html` core.
  - `paceProfile` next to `dayRange` (~2327).
  - `analyse` (~2357): add to the `intra` spread `d1: { t, h, l, c }` (last 30 of `k1d`) and
    `pace24: paceProfile(k1h, k1d)`.
  - `fcDayScore`, `fcDayTop` in the focus block.
- Test: `tests/t_focus.py` `part2`.

**Interfaces:**
- Consumes: `FC_GROUPS`, `fcGroupOf` (Task 1); `dayUsed(r.day, r.price)`; `r.s1h`/`r.s4h` (`.dir` "Long"/"Short"),
  `r.momo` (`.stage`, `.stretched`), `r.aots1h`/`r.aots4h`.
- Produces:
  - `paceProfile(k1h, kd) → number[24] | null`.
    - Over the last 20 full broker days: for hour h after the daily open, the share of that day's high−low reached by
      the end of hour h.
    - The median per hour, made non-decreasing, ending at 1. `null` under 10 days.
  - `fcDayScore(r, now) → { sym, name, k, score, pace, dir, used, parts: { pace, mom, room } } | null`.
    - pace = (range so far ÷ adr) ÷ max(0.1, `pace24[h]`), with h = hours since `r.day.start`, clamped 0–23.
    - `null` when `dayUsed` is null (closed), or when `pace24`/`r.day` is missing.
    - dir = the 1H/4H shared direction, else null.
  - `fcDayTop(rows, now) → item[]`: top 3 of the groups' markets by score; a tie goes to pace.

- [ ] **Step 1: Write the failing test (`part2`).**

```python
# 20 synthetic broker days of 1H candles moving evenly → share ≈ 0.5 by hour 11, non-decreasing, last = 1; 8 days → null
check("usual pace by hour", await q(PP) == [True, True, True, None])
# fast+aligned+momentum, 60% used → 50+35+15 = 100; quiet (0.5×, tangled, 30%) → 27.5; spent (same as fast, 160% used) → 85 < 100;
# closed (day.hi null) → None; first hour with pace24[0] = 0.01 → pace uses 0.1 (finite); no pace24 → None
check("day score", await q(DS) == [100, 27.5, 85, None, True, None])
check("top 3 today: fast before quiet, spent below fresh, closed left out", await q(DT) == ["Gold", "GBP/JPY", "Nasdaq 100"])
# a real mock forex scan: a broker row now carries d1 (30 days) and pace24 (24 numbers)
check("rows carry d1 and pace24", await q(SCAN) == [30, 24])
```

- [ ] **Step 2: Run it and see it fail.**
  Run: `bash tests/runall.sh t_focus`. Expected: part 2 FAILs (`paceProfile is not defined`).
- [ ] **Step 3: Implement the Interfaces above.** Only `intra` rows get `d1`/`pace24` (coins unchanged).
- [ ] **Step 4: Run `bash tests/runall.sh t_focus t_macro t_pair`.** Expected: `errors: none` in each.
- [ ] **Step 5: Bump and commit:** "Focus: day score (pace vs its usual by this hour, momentum, room left)".

### Task 3: The week's call, the live read and the reasons (`<script id="focus">`)

**Files:**
- Modify: `index.html`: a new `<script id="focus">/* ===== Focus this week and top 3 today ===== */` after the
  desk script's `</script>` (~13309), before the service-worker script.
- Test: `tests/t_focus.py` `part3`.

**Interfaces:**
- Consumes: Task 1–2 functions; `xRows()`, `structure`, `aots`, `ctKlines(sym, tf, limit, false, toMs)`, `klines`,
  `CT_SYMS`, `$("maType")` (`sma`/`ema`), `FUND.cotf.rows[code] = { t, chg }`, `COT_MK`.
- Produces:
  - `FC = { call, live, day, err, loading, retryAt }`.
  - `FC_KEY = "finder-focus"`, with `fcStore() → { weeks: { [key]: { call, shift } }, day: { key, since, alerted, top } }`
    and `fcStoreSave(s)`.
  - `async fcLoadCall(force = false, now = Date.now()) → call|null`.
    - `call = { key, open, at, groups, leader, top3, ccy, why }` for `fcWeek(now)`.
    - Taken from the store when present; else fetched and computed, then stored (keep the newest 8 weeks).
    - Fetch: broker symbols `ctKlines(sym, "1d", 130, false, open)` and `ctKlines(sym, "4h", 160, false, open)`.
      Others: `klines`, then drop candles with `t + tf > open`.
    - Items: `range = fcRangeRatio(kd, open)`, `trend = fcTrend(structure(k4), structure(kd), aots(k4, maFn, "4H"))`,
      `chg5` from daily closes.
    - A market whose fetch throws is skipped. If no group meets its minimum: `FC.err` is set, nothing is stored, and
      `FC.retryAt = now + 10 min`.
  - `fcLiveRead(rows, now = Date.now()) → { groups, leader, top3, ccy, why, at: MACRO.at }`, from rows:
    `range = fcRangeRatio(r.d1, Infinity, today)` with today from `dayUsed(r.day, r.price)`,
    `trend = fcTrend(r.s4h, r.s1d, r.aots4h)`.
  - `fcWhy(rank, items, cut) → { metals: { dir, reasons }, fx: {…}, idx: {…} }`, at most 2 reasons each, per the
    spec's "Which way, and why". The funds reason is skipped for the call when the report's
    `t + 3·864e5 + 20.5·3600e3 > cut` (published after the week's open). A reason with no data is left out.

- [ ] **Step 1: Write the failing test (`part3`).** Stub the fetches in the page: assign `window.ctKlines` and
  `window.klines` to functions returning synthetic candles keyed by symbol, honouring `toMs`. Put synthetic rows in
  `MACRO.rows`, and clear `finder-focus` first.

```python
# a giant Monday candle stamped after the week's open doesn't change the call; recomputing gives the identical call; it's stored under the week's key
check("call cut at the week's open, stable, stored", await q(CALL) == [True, True, True])
check("weekend: the call is next week's", await q(WKND) == True)   # fcLoadCall(true, Sat 06:30 PHT) → call.key = next Monday's tdKey
check("one market failing still makes the call", await q(PART) == ["metals", True])
check("every fetch failing: no call, error, retry in 10 min, nothing stored", await q(FAIL) == [None, True, True, False])
check("live read from the rows; a row without d1 is left out", await q(LIVE) == ["fx", "JPY", 7])
check("why: the yen week names the weak yen and GBP/JPY", await q(WHY) == True)   # fx.reasons joined contains 'yen' and 'GBP/JPY'
check("funds published after the week's open are left out of the call", await q(COT) == True)
```

- [ ] **Step 2: Run it and see it fail.**
  Run: `bash tests/runall.sh t_focus`. Expected: part 3 FAILs (`fcLoadCall is not defined`).
- [ ] **Step 3: Implement the Interfaces above.**
- [ ] **Step 4: Run `bash tests/runall.sh t_focus`.** Expected: `errors: none`.
- [ ] **Step 5: Bump and commit:** "Focus: the week's call (cut at the open), the live read and the reasons".

### Task 4: The shift, new runners and the "Money flow" bell kind

**Files:**
- Modify: `index.html`.
  - `NC_KINDS` (~5633) and `NC_TYPES` add "Money flow".
  - `TG_KINDS`/`TG_OFF` (~10296) add "Money flow"; it's off on the phone by default.
  - The bell's click handler (~5733) gets `action === "focus"`, which runs `goPage("macroov")` and then
    `$("xFocus").scrollIntoView()`. Its button label (~5746) is "Open focus".
  - The focus script gets the two checks below.
- Test: `tests/t_focus.py` `part4`.

**Interfaces:**
- Consumes: `FC`, `fcStore`/`fcStoreSave`, a call and a live read (Task 3), `fcDayTop` (Task 2), `ncAdd`, `sessH`,
  `tdKey`.
- Produces:
  - `fcShiftCheck(call, live, now, st) → { to: k|null, alert: boolean }`. `st` = the week's `shift`
    `{ since, alerted: [] }`, mutated.
    - `to` is set only after a ≥15-point live lead held for ≥60 min.
    - `alert` is true once per new leader per week.
    - When the condition stops, `since` resets.
  - `fcDayCheck(top, now, st, rowsAt) → { since: { [sym]: t }, alerts: item[] }`. `st` = the store's `day`, reset when
    `tdKey(now)` changes.
    - A new entrant gets `since = now`.
    - It alerts when `8 ≤ sessH(now) < 18`, it isn't in `st.alerted`, and `now - rowsAt ≤ 30 min`.
  - `fcNotify(shift, dayAlerts)` sends the alerts:
    - shift: `ncAdd({ kind: "Money flow", icon: "🧭", action: "focus", title: "The flow has shifted to US indices", detail: "Live 81 vs metals 62 · this week's call was metals" })`
    - runner: `ncAdd({ kind: "Money flow", icon: "🏃", action: "chart", sym, title: "New in today's top 3: GBP/JPY ↑", detail: "Moving 2.1× its usual pace · 1H and 4H up · 80% of a day used" })`

- [ ] **Step 1: Write the failing test (`part4`).**

```python
check("shift: a 14-point lead isn't a shift", await q(S14) == [None, False])
check("shift: 15 points but only 59 minutes isn't shown yet", await q(S59) == [None, False])
check("shift: after 60 minutes, shown and alerted once", await q(S60) == [["idx", True], ["idx", False]])
check("shift: back to the call's group clears it, no alert", await q(SBACK) == [None, False])
check("runner outside Asia/London: since recorded, no alert", await q(R20) == [True, 0])   # sessH = 20
check("runner during Asia: one alert, not again after a reload", await q(R9) == [1, 0])
check("runner from rows 31 minutes old: no alert", await q(ROLD) == 0)
check("Money flow is a bell kind, on in the app, off on the phone by default", await q(NCK) == [True, True, False])
```

- [ ] **Step 2: Run it and see it fail.**
  Run: `bash tests/runall.sh t_focus`. Expected: part 4 FAILs.
- [ ] **Step 3: Implement the Interfaces above.**
- [ ] **Step 4: Run `bash tests/runall.sh t_focus t_nc t_ncset`.** Expected: `errors: none` in each.
- [ ] **Step 5: Bump and commit:** "Focus: the shift alert, new runners in today's top 3, Money flow bell kind".

### Task 5: The card on the forex overview

**Files:**
- Modify: `index.html`.
  - HTML: before `#xFlow` (~1434), add
    `<section class="card rotcard" id="xFocus" data-page="macroov"><h2>Focus this week</h2><div class="empty">Loading…</div></section>`.
  - `renderMacro` (~6359): the empty branch also fills `#xFocus` with the same message. After the rows,
    `if (typeof renderFocus === "function") renderFocus(rows);`.
  - The focus script gets `renderFocus` and the tick.
  - CSS: reuse `.pbhead`, `.xbars/.xbar/.xtrack`, `.qchip`; new rules only for the top-3 rows.
- Test: `tests/t_focus.py` `part5`.

**Interfaces:**
- Consumes: Tasks 1–4; `openChart(sym)`; `phtHM`; `MACRO.at`.
- Produces:
  - `renderFocus(rows)`: draws "Top 3 today" first, then "Focus this week" (or "Next week: …" when `fcWeek().next`),
    from `FC.call`, `FC.live` and `FC.day`. Starts `fcLoadCall()` when the call is missing.
  - `fcTick()`, every 60 s while `document.visibilityState === "visible"` and rows exist:
    - recompute `FC.live` and `FC.day` from `xRows()`;
    - run both checks and `fcNotify`;
    - redraw only when `page === "macroov"`.
- Copy, exactly:
  - headings "Top 3 today", "Focus this week", "Next week".
  - the call line "Call made Mon 8:00 AM" (the open's day and time); "Working out this week's call…"; "Couldn't work out
    this week's call (<reason>). Trying again in 10 minutes."
  - empty and closed states: "Run a scan to read the week"; "Not enough markets loaded"; "Nothing is open right now"
    (top 3 today with every market closed).
  - "live · 2:15 PM" when the rows are under 20 min old, else "as of 2:15 PM".
  - the shift note "The flow has shifted to US indices since Monday".
  - the "Now" line: "Now: metals still lead (live 81 · 49 · 35)". It adds the live top 3 only when that differs from the
    week's. Hidden in the weekend window.
  - the events line: "This week: Wed 8:30 PM US CPI · …", the next 3 high-impact events from `calAll()` that are still
    ahead this week, not scored. Left out when there are none.
  - the currency change "Forex · now the dollar".
  - a row: "Gold ↑ · moving 1.8× its usual pace · 1H and 4H up · 65% of a day used · since 9:10 AM".
  - group lines as in the spec's sketch. "Normal" has the title hint "the average day over the 4 weeks before".

- [ ] **Step 1: Write the failing test (`part5`).** Set `FC.call`/`FC.live`/`FC.day` and `MACRO.at`, then call
  `renderFocus(xRows())`.

```python
check("card: top 3 today first, then the week, leader named", await q(CARD) == ["Top 3 today", "Focus this week", "Metals"])
check("rows show pace, trend, day used and since", await q(ROWTXT) == True)
check("a top-3 row opens its chart", await q(CLICK) == "CT:XAUUSD")   # openChart stubbed to record its argument
check("old rows say 'as of', fresh ones 'live'", await q(ASOF) == ["as of", "live"])
check("the shift note shows", await q(SHIFT) == True)
check("weekend: Next week, no live line", await q(NEXT) == [True, False])
check("Now line with live scores; the events line lists this week's high-impact events", await q(NOWEV) == [True, True])
check("no rows: run a scan", await q(EMPTY) == True)
check("phone width (390 px): no sideways scroll", await q(PHONE) == True)   # card scrollWidth <= clientWidth
```

- [ ] **Step 2: Run it and see it fail.**
  Run: `bash tests/runall.sh t_focus`. Expected: part 5 FAILs (`#xFocus` missing).
- [ ] **Step 3: Implement the card and the tick as described.**
- [ ] **Step 4: Run `bash tests/runall.sh t_focus t_xov t_macro`.** Expected: `errors: none` in each. Look at one 1440 px
  screenshot of the forex overview for layout.
- [ ] **Step 5: Bump and commit:** "Focus: the card on the forex overview (top 3 today, the week's focus, live read)".

### Task 6: Trading day lines, notes and the regression run

**Files:**
- Modify: `index.html` extras, at the top of `tdTodayHTML` (~10105) and `tdWeekHTML` (~10162).
- Modify: `CLAUDE.md`: one bullet under "Key code areas" naming `FC_GROUPS`, `fcWeek`, `fcRangeRatio`, `fcRank`,
  `fcFxScore`, `fcDayScore`/`fcDayTop`, `paceProfile` (rows `d1`/`pace24`), `fcLoadCall`, `fcLiveRead`, `fcShiftCheck`,
  `fcDayCheck`, `renderFocus`, `finder-focus`, kind "Money flow", test `t_focus`.
- Test: `tests/t_focus.py` `part6`.

**Interfaces:**
- Consumes: `FC` (Tasks 3–5), `openChart`, `goPage`.
- Produces: `fcTodayLine() → html` and `fcWeekLine() → html`.
  - Today: "Top 3 today: Gold ↑ · GBP/JPY ↑ · Nasdaq 100 ↓". Each name is a button that opens its chart.
  - Week: "Focus this week: Metals (Gold, Silver). Since Monday: still metals." or "… shifted to US indices."
    A click runs `goPage("macroov")` and scrolls to `#xFocus`.
  - Both return "" when there's nothing to say.

- [ ] **Step 1: Write the failing test (`part6`).**

```python
check("Trading day Today: the top 3 line, names open charts", await q(TDT) == [True, "CT:XAUUSD"])
check("Trading day This week: the focus line, click goes to the card", await q(TDW) == [True, "macroov"])
check("no focus data: no line", await q(TDNONE) == ["", ""])
```

- [ ] **Step 2: Run it and see it fail.**
  Run: `bash tests/runall.sh t_focus`. Expected: part 6 FAILs.
- [ ] **Step 3: Implement both helpers and call them from the two views.** Update CLAUDE.md.
- [ ] **Step 4: Run the regression set.**
  Run: `bash tests/runall.sh t_focus t_td t_xov t_macro t_pair t_nc t_ncset t_smoke t_mkts`.
  Expected: `errors: none` in each.
- [ ] **Step 5: Bump and commit:** "Focus: Trading day lines, notes".
