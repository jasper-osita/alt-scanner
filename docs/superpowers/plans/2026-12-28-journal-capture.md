# Journal capture and your side (part 1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every trade gets a journal page the moment it opens, with M15, H1 and H4 pictures at entry and again at close, plus a setup checklist, confidence, feelings and written rules to tap.

**Architecture:** Pure rules go in `<script id="core">` (what a picture may show, picture ids, checklist, merging your own models). A new `<script id="shots">` after the journal script fetches candles, draws the SVG, turns it into a picture and catches up on missed trades. The journal scripts learn that a page can belong to an open trade, and that late notes follow the trade when it closes.

**Tech Stack:** plain JavaScript in `index.html`, the existing journal server (`api/journal.js`, unchanged), Node for core tests, Python Playwright with mocks for app tests.

**Spec:** `docs/superpowers/specs/2026-12-28-journal-capture-review-design.md`, sections 1 and 2. Sections 3 (Claude's reviews) and 4 (table, weekly reviews) get their own plans.

## Global Constraints

- Mocks only. Never a real order, and nothing here blocks or asks before an order. Written rules only remind.
- Entry, exit, size and profit from the broker are never editable.
- Everything typed or pasted is escaped with `jnEsc`, never used as HTML.
- Copy: plain language, sentence case, no jargon without a hint.
- `core` stays DOM-free (it also runs in Node).
- No picture shows a price from after its moment (entry for "in", exit for "out").
- Pictures: under 100 KB each, id matching `/^[a-z0-9]{12,40}$/`, not part of the notes page's 30.
- Catch-up: last 30 days, newest first, two at a time; nothing from before this feature.
- Score = done ÷ answered; green from 80%, amber from 50%.
- Commit as Jas on `claude/loving-gates-wszmnx`; no pull request unless asked.

## Decisions the spec left open

- **`shotsIn` and `shotsOut`, two fields**, not one `shots`: the journal merges field by field, so one shared field would let a second device's save drop the first set. Each is `{ m15, h1, h4, at }` with `{ id, w, h }` per timeframe.
- **`settings.shotsFrom`** (ms) marks when the feature first ran; trades closed before it are not filled in.
- **A drawing's age comes from its id** (`chUid` starts with the time in base 36). A drawing moved later shows where it is now.
- **Your own models' steps are their Rules lines** in the Model Guide: one list, not two. NBB and V-Trade steps live in `settings.setupSteps`.
- **Model edits carry `at`**; the same name on two devices keeps the newer one, a tie keeps the journal's.

## Review Focus

1. The H4 "in" picture holds the finished candle, so it shows the future: the last candle must stop at the entry (Task 1 `CUT_*`, Task 3 `IN_NO_FUTURE`).
2. Notes typed on an open trade as it closes, here or on another device, must end up on the closed trade (Task 2 `TYPE_WHILE_CLOSING`, `LATE_NOTE`).
3. The price connection is down or slow when a trade opens: pictures wait and arrive later, without using up tries (Task 3 `WAITS_FOR_PRICES`).
4. A setup's steps change after a trade was ticked: that trade keeps its own steps and score (Task 1 `STEPS_FROZEN`, Task 4 `STEPS_KEPT`).
5. A model edited while logged out, or on the older device, must not be lost or doubled (Task 1 `MODELS_*`, Task 5 `MODELS_MOVE`).

## Running the tests

The browser suites need Python Playwright at the version of the installed Node one (1.63.0), in a venv outside the repo; use the installed Chromium, never `playwright install`. All suites use port 8765, so run several at once with Task 1's `tests/runpar.sh`. Before this plan: `t_journal`, `t_jnotes` and `t_settings` pass. `t_guide` fails on its last step: it narrows the window to phone width, which now switches to the phone layout. Task 5 fixes that step.

---

### Task 1: Core rules and the parallel runner

**Files:**
- Modify: `index.html` (`<script id="core">`, after `jnEff`)
- Create: `tests/shots_test.mjs` (same loader as `tests/jnotes_test.mjs`), `tests/runpar.sh`, `tests/lo.py`

**Interfaces (produces):**
- `jnCutAt(k, fine, ms, at, px) → [[t,o,h,l,c]]`. `k` are candles of `ms`, `fine` are 1-minute candles. Keeps candles with `t + ms <= at`; the candle holding `at` is rebuilt from its own open, the 1-minute candles that closed by `at`, and `px` as the last price.
- `jnShotView(k, at0, before = 60, most = 400) → { k, ma: { 20: [], 50: [], 100: [] } }`, `at0` = the entry time: from `before` candles ahead of the entry to the end, at most the last `most`. Averages are worked out on all of `k`, then cut to the view.
- `jnShotId(tradeId, set, tf) → string`, `set` "in" | "out", `tf` "m15" | "h1" | "h4".
- `jnDrawnBy(id, at) → boolean`: the drawing existed at `at`; an id with no readable time → false.
- `JN_STEPS = { NBB: [...], "V-Trade": [...] }`, `JN_MYRULES = [...]`: `[{ id, text, hint? }]`.
- `jnStepsFor(model, settings, mine) → [{ id, text, hint? }]`; own models: one step per Rules line, id made from the text.
- `jnCk(t, steps) → { m, rows: [{ id, text, hint, v: true|false|null, by: "you"|"claude"|null }], done, of, pct, band: "green"|"amber"|"red"|null }`. Uses `t.ckSteps = { m, s }` when `m` is still the trade's setup. Reads `t.rv.steps` (part 2: "yes" | "no" | "unclear") under `t.ck`.
- `jnModelsMerge(journal, device) → models[]`.

- [ ] **Step 1: Write the failing tests** in `tests/shots_test.mjs`:

```js
const H4 = 4 * 3600e3, M = 60e3, T0 = Date.UTC(2026, 11, 28), AT = T0 + H4 + 90 * M + 20e3;      // entered 90 min 20 s into the second candle
const K = [[T0, 100, 110, 95, 105], [T0 + H4, 105, 160, 60, 150]];                              // the second one, finished: the future
const F = Array.from({ length: 240 }, (_, i) => [T0 + H4 + i * M, 105, i < 90 ? 107 : 160, i < 90 ? 103 : 60, 106]);
t("CUT_FORMING", () => { const r = need("jnCutAt")(K, F, H4, AT, 106.5); expect(J(r) === J([K[0], [T0 + H4, 105, 107, 103, 106.5]]), J(r)); });
t("CUT_NO_FINE", () => { const r = need("jnCutAt")(K, [], H4, AT, 106.5); expect(J(r[1]) === J([T0 + H4, 105, 106.5, 105, 106.5]), J(r)); });
t("CUT_ON_EDGE", () => { const r = need("jnCutAt")(K, F, H4, T0 + H4, 105); expect(r[0][4] === 105 && r.every(x => x[2] <= 110), J(r)); });
t("CUT_WEEKEND", () => { const r = need("jnCutAt")([K[0]], [], H4, T0 + 60 * 3600e3, 104); expect(r.length === 1 && J(r[0]) === J(K[0]), J(r)); });   // no candle holds the moment
t("VIEW", () => { const k = Array.from({ length: 200 }, (_, i) => [i * M, i, i, i, i]), v = need("jnShotView")(k, 180 * M, 60, 400);
  expect(v.k[0][0] === 120 * M && v.k.length === 80 && v.ma[100].length === 80 && v.ma[20][0] === 110.5, J([v.k[0], v.ma[20][0]])); });
t("ID", () => { const f = need("jnShotId"), a = f("ct:live:900777:9001", "in", "h4"); expect(/^[a-z0-9]{12,40}$/.test(a) && a === f("ct:live:900777:9001", "in", "h4") && !a.includes("900777"), a);
  const all = new Set(); for (let i = 0; i < 2000; i++) for (const s of ["in", "out"]) for (const x of ["m15", "h1", "h4"]) all.add(f("ct:live:900777:" + i, s, x)); expect(all.size === 12000, all.size); });
t("DRAWN_BY", () => { const f = need("jnDrawnBy"), id = T0.toString(36) + "ab12"; expect(f(id, T0) && f(id, T0 + 1) && !f(id, T0 - 1) && !f("", T0) && !f("x", T0)); });
t("STEPS_DEFAULT", () => { const f = need("jnStepsFor");
  expect(J(f("NBB", {}, []).map(s => s.text)) === J(["1H trend stacked my way", "Clean sideways base, 6 to 24 candles", "Strong candle closed out of the base", "Stop beyond the far side of the base"]));
  expect(J(f("V-Trade", {}, []).map(s => s.text)) === J(["Drive, small, then strong reversal candle", "Sits at a swept level or deep pullback", "With the 1H trend"]));
  expect(J(f("Sweep", {}, [{ name: "Sweep", rules: ["Asia high taken", "Back inside"] }]).map(s => s.text)) === J(["Asia high taken", "Back inside"]) && J(f("Gone", {}, [])) === "[]"); });
t("CK_SCORE", () => { const s = need("JN_STEPS").NBB, ids = s.map(x => x.id), T = ck => need("jnCk")({ setup: { model: "NBB" }, ck }, s);
  expect(T({}).pct === null && T({}).band === null, "nothing answered: no score");
  const r = T({ [ids[0]]: true, [ids[1]]: true, [ids[2]]: false }); expect(r.done === 2 && r.of === 3 && r.pct === 67 && r.band === "amber", J(r));
  expect(T({ [ids[0]]: true }).band === "green" && T({ [ids[0]]: false }).band === "red"); });
t("CK_YOURS_WIN", () => { const s = need("JN_STEPS").NBB, [a, b, c] = s.map(x => x.id), r = need("jnCk")({ setup: { model: "NBB" }, rv: { steps: { [a]: "yes", [b]: "yes", [c]: "unclear" } }, ck: { [b]: false } }, s);
  expect(J(r.rows.map(x => [x.v, x.by])) === J([[true, "claude"], [false, "you"], [null, null], [null, null]]), J(r.rows)); });
t("STEPS_FROZEN", () => { const old = { m: "NBB", s: [{ id: "a", text: "Old step" }] }, now = need("JN_STEPS").NBB, C = need("jnCk");
  expect(C({ setup: { model: "NBB" }, ck: { a: true }, ckSteps: old }, now).pct === 100, "keeps the steps it was ticked with");
  expect(C({ setup: { model: "V-Trade" }, ck: { a: true }, ckSteps: old }, need("JN_STEPS")["V-Trade"]).rows.length === 3, "another setup: that setup's steps"); });
t("MODELS_NEWER", () => { const r = need("jnModelsMerge")([{ id: "1", name: "Sweep", what: "old", at: 1 }], [{ id: "9", name: "sweep", what: "new", at: 2 }, { id: "3", name: "Other" }]);
  expect(r.length === 2 && r.find(m => /sweep/i.test(m.name)).what === "new", J(r)); });
t("MODELS_TIE", () => { const r = need("jnModelsMerge")([{ id: "1", name: "Sweep", what: "journal" }], [{ id: "9", name: "Sweep", what: "device" }]); expect(r.length === 1 && r[0].what === "journal", J(r)); });
```

- [ ] **Step 2: Run** `node tests/shots_test.mjs`. Expected: every line FAIL "… is not defined", exit 1.
- [ ] **Step 3: Implement** the functions above in core. `jnShotId` = a 53-bit string hash run with two seeds, in base 36, then `set + tf`. Written rules: "Only A-grade setups", "No trade after two losses in a day", "Never move the stop further away". Hints on NBB and V-Trade steps come from `MODELS[..].rules`, in one short plain sentence each.
- [ ] **Step 4: Run** `node tests/shots_test.mjs && node tests/jnotes_test.mjs && node tests/journal_test.mjs`. Expected: all "ok", exit 0.
- [ ] **Step 5: Write `tests/runpar.sh`**: same arguments as `runall.sh`, up to 4 suites at once, each in its own network (`unshare -n python3 tests/lo.py bash tests/runall.sh <suite>`; `lo.py` switches the loopback on, then runs the command). Output is printed per suite when it ends; exit 1 if any failed. Without `unshare` (the Mac) it calls `runall.sh`.
- [ ] **Step 6: Run** `bash tests/runpar.sh t_jnotes t_settings t_journal`. Expected: three times "errors: none", exit 0, in about the time of the slowest one.
- [ ] **Step 7: Commit** "Journal capture: the rules for pictures and checklists; suites can run side by side".

### Task 2: A page for an open trade, and notes that survive the close

**Files:**
- Modify: `index.html` (`jnotes`: `jnPageBind`, `jnPageSave`, `jnPageOf`, `jnListDlg`, `jnEditDlg`; `journal`: `jnTake`, `jnSyncClosed`, `renderJnTrade`, `renderJournal`)
- Create: `tests/t_shots.py` (parts like `t_jnotes.py`; helpers `open_app`, `wait`, `check` copied in its style)

**Interfaces:**
- Produces: `jnKind(id) → "trades" | "open"` ("trades" whenever that record exists); `jnRec(id) → record | undefined`; `jnRecPut(id, fields)` (looks the kind up at the time of saving); `jnLateNotes()` (an open record whose trade is closed: its fields go into the trade with their own stamps, then the open record is deleted; runs after each server load and at the end of `jnSyncClosed`); `jnLive(id) → { net, R, price } | null` (from `CTT.pnl`, `mxtUpnl`, and `riskMoney`).
- The editor key stays `trades:<id>` for both kinds, so text and undo carry over the close.

- [ ] **Step 1: Write the failing tests** (part1), trades opened and closed through the cTrader mock as in `t_journal` part5 and part6:

```python
check("OPEN_PAGE: a trade you just opened has a page with its live result", r["head"].startswith("EUR/USD") and "Open now" in r["text"] and "How you got out" not in r["text"], r)
check("OPEN_LIST: the journal lists it above the closed trades", r == ["Open now", "EUR/USD"], r)
check("OPEN_SAVED: notes, moods and a tag are saved on the open record", o["why"] == "Base broke" and o["moods"] == ["Calm"] and o["tags"] == ["News"] and o["page"][0]["x"] == ["Saw a base"], o)
check("CLOSE_KEEPS: all of it is on the closed trade, the open record is gone", t["why"] == "Base broke" and t["moods"] == ["Calm"] and t["page"][0]["x"] == ["Saw a base"] and OPEN not in jst["store"]["open"], t)
check("TYPE_WHILE_CLOSING: text typed as it closes lands on the closed trade and the caret stays", t["page"][0]["x"] == ["Saw a base, then more"] and focused == "jned", [t, focused])
# device B's edit reaches the server after device A closed the trade and deleted the open record
check("LATE_NOTE: a note from another device after the close joins the trade", t["next"] == "Wait for the retest" and t["net"] == net0 and OPEN not in jst["store"]["open"], t)
check("LATE_OLD: an older late edit doesn't replace a newer one", t["why"] == "Newer", t)
check("SHUT: a trade that opened and closed while The Finder was shut says what isn't known and asks for the stop", "The Finder was closed during this trade" in r and has_stop_input, r)
```

- [ ] **Step 2: Run** `bash tests/runpar.sh t_shots`. Expected: FAIL on every check above.
- [ ] **Step 3: Implement the helpers** and use `jnRec`/`jnRecPut` in every place that reads or writes one trade's own fields (`put`, `tog`, pills, stars, `jnListDlg`, `jnEditDlg`, `jnPageSave`, the editor's status line).
- [ ] **Step 4: Implement the open page** in `renderJnTrade`: header "Open now" with the live result, refreshed every 15 s in place (no redraw); no "How you got out", "How far it ran" or stop question; the edit box offers setup and session only. `renderJournal` lists open trades (`tr[data-jt]`) under "Open now" for the shown account type. When the trade closes, `JNC` entries for it are dropped so the charts reload up to the exit.
- [ ] **Step 5: Run** `bash tests/runpar.sh t_shots t_journal t_jnotes`. Expected: "errors: none" for all three.
- [ ] **Step 6: Commit** "Journal: open trades have a page, and notes stay with the trade when it closes".

### Task 3: The pictures

**Files:**
- Modify: `index.html` (new `<script id="shots">` after `journal`; `jnotes`: split `jnpChart`, `jnpShrink`; hooks in `jnSeeOpen`, `jnSyncClosed`, `jnLoad`, `jnWipe`; section in `renderJnTrade`; CSS), `tests/mock.py` (candles for 15m, 1h, 4h and 1m that agree with each other), `tests/t_shots.py`

**Interfaces:**
- Consumes: `jnCutAt`, `jnShotView`, `jnShotId`, `jnDrawnBy`, `jnRec`, `jnRecPut`.
- Produces:
  - `jnpShrink(src, w, h, max = 5e5)`; `jnpSvgPic(svg, max) → Promise<{ w, h, type, data }>` (the drawing half of `jnpChart`, which now calls it); `jnpPutAs(id, pic) → { id, w, h }` (store and queue under a given id).
  - `SHT = { q: [], busy: 0, tries: {}, state: {} }`; `shWant(id, set)`; `shPump()` (two at a time); `shCatchUp()` (after a server load and after `jnSyncClosed`); `shWipe()`.
  - `shCandles(t, tf, at, px) → Promise<k>`: enough candles for the 100 average plus 60 before the entry, 1-minute ones for the forming candle only, then `jnCutAt`.
  - `shSVG(t, set, tf, k, draws) → SVGElement` at 1200 × 640; `shDraws(t, at) → drawings`.
  - `shHTML(t) → string`, `shBind(el, t)`: the section "Captured for you".

- [ ] **Step 1: Write the failing tests** (part2 capture, part3 catch-up and trouble):

```python
check("IN: three pictures within seconds of the open", sorted(k for k in o["shotsIn"] if k != "at") == ["h1", "h4", "m15"] and all(o["shotsIn"][k]["id"] in jst["pics"] for k in ("m15", "h1", "h4")), o.get("shotsIn"))
check("IN_NO_FUTURE: the H4 picture's last candle stops at the entry", last["h"] <= hi_by_entry and last["l"] >= lo_by_entry and last["c"] == entry, last)
check("SIZE: each under 100 KB, 1200 wide or more", all(b < 100_000 and w >= 1200 for b, w in sizes), sizes)
check("DRAWN: averages, entry, stop and target are in it; no exit on the entry set", r == {"ma": 3, "entry": 1, "stop": 1, "target": 1, "exit": 0}, r)
check("OUT: three more after the close, with the exit; the entry set is untouched", t["shotsIn"] == before and out == {"m15", "h1", "h4"} and exits == 1, t)
check("MY_DRAWINGS: line, box and fib from before the entry are in; a later line, a hidden one and a text are not", kinds == ["fib", "hline", "rect"], kinds)
check("NOT_IN_NOTES: they aren't in the page, and clearing the page leaves them", ids <= set(jst["pics"]) and not page_pics, page_pics)
check("TWO_DEVICES: both capture the same trade, one set of ids", ids_a == ids_b and len(jst["pics"]) == 3, [ids_a, ids_b])
check("CATCH_UP: closed 2 days ago while shut: both sets; 31 days ago or before the feature: none", got == {"recent": 6, "old": 0, "before": 0}, got)
check("TWO_AT_A_TIME: newest first, never more than two trades at once", order[0] == "newest" and most == 2, [order, most])
check("WAITS_FOR_PRICES: price connection down at the open → no try used, pictures arrive once it's back", tries == {} and len(o["shotsIn"]) == 4, [tries, o.get("shotsIn")])
check("GIVES_UP_NICELY: no candles three times → says so with Try again, and Try again works", "Couldn't draw the pictures" in r1 and len(t["shotsIn"]) == 4, r1)
check("OFFLINE: the journal server is away → the pictures show here and are sent later", shown == 3 and sent_later == 3, [shown, sent_later])
check("LOG_OUT: logging out mid-capture writes nothing", jst["pics"] == {} and errs == [], errs)
```

- [ ] **Step 2: Run** `bash tests/runpar.sh t_shots`. Expected: the new checks FAIL, part1 still ok.
- [ ] **Step 3: Implement capture.** `ct` trades wait until `CT` is ready on the trade's own account; MEXC uses `mxKlinesF`. A failure is retried after 1 minute, three tries per session, then `SHT.state[id + set] = "err"`; the next app start tries again. Eligible: not `hand`, `(closed || now)` later than both `settings.shotsFrom` and 30 days ago. `shotsFrom` is written once, only after the settings came from the server and lack it. The entry set uses `entry`, `stop` and `target` from the record; the close set uses `jnEff`.
- [ ] **Step 4: Implement the drawing.** Same look as `jnChart` (same CSS variables, prices on the right, PHT times along the bottom), plus the averages in the app's 20/50/100 colours, a dashed target, and a title: market, timeframe, Buy or Sell, date and time PHT. Drawing types: `trend`, `ray`, `extl`, `hline`, `hray`, `vline`, `rect`, `fib`, in their own style (`{ ...CH_T[type].sd, ...d.s }`), clipped to the plot and never stretching the price scale. White lines use `var(--strong)`, so they show in the light theme.
- [ ] **Step 5: Implement the section** under the chart: rows "When you got in" and "When it closed", three thumbnails each (M15, H1, H4; `jnpBig` on click), "Drawing the pictures…" while queued, "Couldn't draw the pictures" + Try again. Hidden for hand-added trades and those from before the feature.
- [ ] **Step 6: Run** `bash tests/runpar.sh t_shots t_jnotes t_journal`. Expected: "errors: none" for all three.
- [ ] **Step 7: Look** at one real picture of each timeframe from the test, and the section at 1400 and 390 px: labels don't overlap, no sideways scroll.
- [ ] **Step 8: Commit** "Journal: M15, H1 and H4 pictures when a trade opens and closes".

### Task 4: Checklist, confidence, feelings and rules on the trade

**Files:**
- Modify: `index.html` (`journal`: `JN_MOODS`, `renderJnTrade`; CSS), `tests/t_shots.py`

**Interfaces:**
- Consumes: `jnStepsFor`, `jnCk`, `JN_MYRULES`, `jnRec`, `jnRecPut`.
- Produces: trade fields `ck`, `ckSteps`, `conf`, `confWhy`, `rulesKept`; `jnMyRules() → [{ id, text }]` (`settings.myRules`, else the defaults); `jnCkHTML(t)`, `jnTapsHTML(t)`, `jnTapsBind(el, id)`.

- [ ] **Step 1: Write the failing tests** (part4):

```python
check("CK_TAP: a step goes done, missed, blank; the score follows", seq == [["1/1", "green"], ["0/1", "red"], ["", ""]], seq)
check("CK_SAVED: answers and the steps used are on the trade", t["ck"] == {a: True, b: False} and t["ckSteps"]["m"] == "NBB" and len(t["ckSteps"]["s"]) == 4, t)
check("STEPS_KEPT: changing NBB's steps later leaves this trade's list and score", r == before, r)
check("NO_SETUP: no setup → 'Pick a setup and its steps show here', and picking one brings its steps", r0 and r1 == 3, [r0, r1])
check("CONF: one of three, a second tap clears it; the why is saved", [c1, c2] == ["high", None] and t["confWhy"] == "Clean base", t)
check("MOODS: the longer list, your own ones kept, no doubles", "FOMO" in m and "Mine" in m and len(m) == len({x.lower() for x in m}), m)
check("RULES: tapped rules are saved and nothing asks before an order", t["rulesKept"] == {r1: True} and asked == 0, t)
check("OPEN_TOO: all of it works on an open trade and is there after the close", closed_fields == open_fields, closed_fields)
check("ESC: a step named <img onerror> shows as text", imgs == 0, imgs)
```

- [ ] **Step 2: Run** `bash tests/runpar.sh t_shots`. Expected: part4 FAILS, the rest ok.
- [ ] **Step 3: Implement.** Order on the page: pictures, checklist, "Your notes" (confidence and why, how you felt, rules kept, then the existing quick notes), notes page. `JN_MOODS` = Calm, Confident, Patient, Disciplined, Hesitant, Nervous, Anxious, Bored, Frustrated, FOMO, Revenge, Greedy; `jnOptions` drops doubles that differ only in capitals. Taps are buttons with `aria-pressed`, at least 42 px high on the phone.
- [ ] **Step 4: Run** `bash tests/runpar.sh t_shots t_jnotes t_journal`. Expected: "errors: none".
- [ ] **Step 5: Commit** "Journal: setup checklist, confidence and your rules on each trade".

### Task 5: Setups and rules page, own models on every device

**Files:**
- Modify: `index.html` (`journal`: `JN_SUB.setups`, `jnRoute`, `renderJournal`; Model Guide: `mymSave`, `gfSave`, `gDel`), `tests/t_shots.py`, `tests/t_guide.py`

**Interfaces:**
- Consumes: `jnModelsMerge`, `jnStepsFor`, `JN_STEPS`, `JN_MYRULES`.
- Produces: route `#journal/setups` (`JNV.view = "setups"`), `renderJnSetups(el)`; settings `myModels`, `setupSteps`, `myRules`; `mymPull()` (journal → `MYM` and this browser, on `jn-change`), `mymMove()` (first merge after a server load, and again after edits made while logged out: `finder-my-models-moved` holds the state).

- [ ] **Step 1: Write the failing tests** (part5), and in `t_guide.py` replace the last step's click with `phOpen('guide')` followed by the same width check:

```python
check("PAGE: NBB, V-Trade and your own model with their steps, and your three rules", r == [["NBB", 4], ["V-Trade", 3], ["Sweep", 2], 3], r)
check("EDIT: add, reword, move and remove a step; saved and there after a reload", texts == ["New first", "1H trend stacked my way (all three)", "Stop beyond the far side of the base"], texts)
check("ID_STAYS: a reworded step keeps its id", id0 == id1, [id0, id1])
check("DEFAULTS: Back to the default steps brings the four back", n == 4, n)
check("RULES_EDIT: a new rule shows on the trade page", "Only two trades a day" in r, r)
check("OWN: a step added to your own model is a rule line in the Model Guide, and the other way round", guide == steps, [guide, steps])
check("MODELS_MOVE: two devices with different own models end with both on both, once each", names_a == names_b == ["Fade", "Sweep"], [names_a, names_b])
check("MODELS_LOGGED_OUT: a model edited while logged out keeps the edit after logging in", what == "newer", what)
check("MODELS_DELETE: deleted on one device, gone on the other after it loads", names_b == ["Fade"], names_b)
```

- [ ] **Step 2: Run** `bash tests/runpar.sh t_shots t_guide`. Expected: part5 FAILS; `t_guide` "errors: none" (only its own step was wrong).
- [ ] **Step 3: Implement.** The journal's header gets a "Setups and rules" button. Limits: 12 steps a setup, 12 rules, 80 characters each. "+ Add a setup" opens the Model Guide's form. The Model Guide says "the same on every device you log in to" when logged in, else "kept in this browser until you log in".
- [ ] **Step 4: Run** `bash tests/runpar.sh t_shots t_guide t_jnotes t_journal`. Expected: "errors: none" for all four.
- [ ] **Step 5: Commit** "Journal: setups and rules in one place, your own models on every device".

### Task 6: Phone, notes for later, version

**Files:**
- Modify: `index.html` (CSS under 760 px only where needed), `CLAUDE.md`, `tests/t_shots.py`, version files via `bump-version.sh`

- [ ] **Step 1: Write the failing test** (part6, 390 × 844): 

```python
check("PHONE: from the chart's 'Journal this trade' to an open trade's page, taps work, no sideways scroll", r["id"] == OPEN and r["conf"] == "high" and r["scroll"] <= 0 and r["small"] == [], r)   # small = tap targets under 42 px
check("PHONE_BIG: a picture opens full width and Back closes only the picture", r == [True, True], r)
```

- [ ] **Step 2: Run** `bash tests/runpar.sh t_shots`, fix what fails, run again. Expected: "errors: none".
- [ ] **Step 3: Update `CLAUDE.md`**: a "Journal capture" entry (spec, tests, `SHT`/`sh*` names, `shotsIn`/`shotsOut`/`shotsFrom`, `jnKind`/`jnRec`/`jnRecPut`/`jnLateNotes`, `ck`/`ckSteps`, `settings.setupSteps`/`myRules`/`myModels`), the script list, and `tests/runpar.sh`. Set the spec's status to "part 1 built".
- [ ] **Step 4: Run** `TZ=Asia/Manila bash bump-version.sh`, then the three Node suites (`shots_test`, `jnotes_test`, `journal_test`) and `bash tests/runpar.sh t_shots t_journal t_jnotes t_guide t_phone t_smoke t_settings t_trademarks t_refresh t_guard`. Expected: "errors: none" for every suite.
- [ ] **Step 5: Commit and push** "Journal capture, part 1: version and notes".

## Not in this part

Claude's reviews (the checklist already leaves room for them), the trades table with filters, weekly and monthly reviews, results by confidence or feeling.
