# Journal: trades captured with pictures, reviewed by Claude, a few notes from you

Status: approved by Jas on 28 Dec 2026; part 1 built (capture and your side, sections 1 and 2). Builds on `2026-12-11-trading-journal-design.md` and `2026-12-27-journal-notes-design.md`. It replaces one line of the first: "No AI analysis".
Mockup: https://claude.ai/artifact/ENRmkS7X5Nu3tmmQ9Fc3cv (private to Jas).

## Why
Jas wants the way of journaling from Atomic Crown (setup checklist, confidence, feelings, weekly reviews) inside The Finder, with the work done for him: the trade and its M15, H1 and H4 charts are captured when he gets in and when it closes, Claude reviews how it went and what to improve, and he only adds some notes.

## What it does
1. **Captured for you.** A new trade gets its journal page straight away, with M15, H1 and H4 pictures. When it closes, three more, plus the result.
2. **Claude's review** of each closed trade: how it performed, what went well, what to improve, one thing for next time. It also fills in the setup checklist from the chart.
3. **Your notes**: the existing notes page, confidence (high, medium, low, and why), how you felt, your written rules ticked, any checklist step corrected. All optional. "Update with my notes" asks for the review again with them.
4. **Trades table** with search and filters, and results by confidence, checklist and feeling.
5. **Weekly and monthly reviews**, drafted by Claude, edited by you: went well, to improve, next focus, mental state 1 to 10, "last week's focus: did you do it?".
6. **Setups and rules**: each setup's steps and your written rules, edited in one place, the same on every device.

Not in this: habits, goals, the notebook, copying Atomic Crown's old trades, trade ideas or signals from Claude.

## Never
- Claude never places, changes or closes an order, and nothing here blocks one. Written rules only remind.
- The broker's entry, exit, size and profit are never changed by Claude or by hand.
- Claude never works out the statistics. The app does, and hands them over as facts.
- What you wrote or ticked is never overwritten by a review.
- No API key and no extra bill: only the Claude Code login on Jas's Mac.

## Approaches
How the reviews are written (Jas is on the Pro plan):
- **Chosen: Claude Code on Jas's Mac**, started by The Finder's Mac helper with Jas's own login. No extra bill; counts toward his Pro limits. Works only while the Mac is on and awake; reviews wait until then.
- An API key on Vercel: works with the Mac off, but is billed separately. Pro has no included API credits.
- Copy and paste into a Claude chat: free, but by hand for every trade.
- Cloud scheduled tasks: still a preview, and each run would need a login to the journal.

When The Finder is closed while a trade opens or closes:
- **Chosen: catch up the next time it opens**, on any device connected to that account. The pictures are drawn from the broker's past candles, cut at the entry and exit times, so they show what the chart showed then.
- The Mac helper recording trades live: more to build, and the Mac must be on. Can be added later.

## 1. Capture
- **When**: `jnSeeOpen` (new position) and `jnSyncClosed` (closed trade) queue the pictures. Catch-up: any trade of the last 30 days without them, newest first, two at a time, using the shared request limit. Trades from before this feature are not filled in.
- **Picture**: core/journal drawing on the candles from `jnCandles`, not a screen grab, so it works from any page. Candles, 20/50/100, entry, stop, target; the close set adds the exit. About 60 candles before the entry. Your own drawings on that market (`finder-drawings`) are drawn in when they are lines, boxes or fibs and existed by then; other drawing types are left out.
- "In" pictures stop at the entry: the forming candle is built from smaller candles up to that minute, never the finished one. This matters most on H4, where the finished candle would show the future.
- **Stored** as `shots: { in: {m15, h1, h4}, out: {m15, h1, h4} }` on the trade, through the existing picture queue (`picPut`). The id is made from the trade id and the slot, so two devices capturing the same trade write the same picture, not two. They are outside the notes page: they don't count toward its 30 pictures, and removing a page picture never touches them. Aim: under 100 KB each.
- **Open trades** get a page (`#journal/<id>` reads `JN.open` too): live result, the "in" pictures, your notes. On closing, notes and pictures move to the closed record. What you wrote on the open trade must survive the move.
- **Not known**: a trade that opened and closed while The Finder was shut has no stop, risk or R. The page says so and offers "Add your stop" (the existing `edStop`). The review leaves out anything that needs it.

## 2. Setups, checklist and the quick taps
- Setups = `MODELS` (NBB, V-Trade) plus your own models. Your own models move from this browser's `finder-my-models` to the journal's settings, merged once by name, so every device has them. Each setup gets `steps: [{id, text, hint}]`. Defaults for NBB and V-Trade are as in the mockup.
- On the trade: `ck: {stepId: true | false}` (yours), `conf` ("high" | "medium" | "low"), `confWhy`, `rulesKept: {ruleId: bool}`. Feelings stay in `moods`. The mockup's extra feelings join the built-in list.
- Shown checklist = Claude's answers with yours on top; yours always win. A step Claude can't tell is left blank. Score = done ÷ answered. Green from 80%, amber from 50%.
- The steps used are saved with the trade, so editing a setup later doesn't change old scores.

## 3. The review
**The request.** The device that finishes the close pictures writes one request to the journal store. New actions in `api/journal.js`, all behind the login:
- `reviewAsk {id, kind, facts, shots}`: adds or replaces the request for that trade or week. `kind`: trade, week, month.
- `reviewNext`: the oldest waiting request, held for 10 minutes so it isn't done twice.
- `reviewDone {id, at, review}` or `{id, at, error}`. An answer to an older request than the latest one is dropped.
The queue is one small file; a counter tells the Mac whether anything changed. The Mac checks every 2 minutes (at once when The Finder is open on that Mac), which is fine on both stores.

**Facts** = plain numbers and words made by core `rvFacts`: market, side, times, session, prices, R, risk %, best and worst reached, how much was kept, the six plan checks, news window, the 20/50/100 state per timeframe, setup and steps, your notes, taps and rules, and counts from your last trades with their sample size. Never: account number, balance, money amounts, login, email.

**On the Mac**: `coach.py`, started by `server.py` beside `guard.py`.
- Finds `claude` in the usual install places (the background service has a short PATH) and runs `claude -p` once per request, one at a time, 5 minutes at most, in an empty temporary folder that is removed after.
- Runs without tools, plugins, MCP servers, saved sessions or Jas's own Claude settings, with a fixed instruction and a JSON schema for the answer. Notes and facts go in as data. If pictures can't be passed in without tools, only file reading inside that one folder is allowed. **First build step: prove this on the Mac with one real review.**
- API key variables are removed from its environment first, so a run can only use the plan login. `--bare` is not used: it skips that login.
- Its own switch and its own `~/.finder-coach.json` (mode 600: site and session token only), set up like the guard but separate, so turning one off never stops the other. Setup accepts pages served by the Mac app only.
- A failed run is tried twice, then marked "couldn't write it" with a Try again button. When the plan limit is reached, everything waits and it tries again each hour. At most 20 reviews a day.

**The answer**: `{line, well[0-3], improve[0-3], next, steps: {stepId: yes | no | unclear}, unknown[]}`, short strings. Checked and cut to length by the helper and again by the server, saved as `rv` on the trade, always shown as plain text.

**The instruction** tells Claude to: use only the facts and pictures; say when something isn't known; judge the decisions, not the result (a loss that followed the plan is a good trade); never give a next trade or a price prediction; flag any count under 10 as a small sample; write plain, short sentences to "you".

**What you see** on the trade: "Waiting for the review" → the review → or "Your Mac is off. It will be written when it's back" (nothing heard for 10 minutes), "Claude Code isn't logged in on your Mac", "Your Claude plan limit is reached, trying again at 4 PM". Settings gets a row "Claude's reviews": on or off, last review, and a set-up button (on the Mac's own page).

**Privacy**: facts, notes and pictures go to Anthropic through Claude Code, under the privacy settings of Jas's Claude account. Said once at set-up.

## 4. Table and reviews
- Tabs: Overview, Trades, Reviews, Setups and rules. Overview is today's journal page.
- Table columns and filters as in the mockup, plus "without your notes". On the phone, the current list with the same filters in a sheet.
- "What it tells you": average R and win rate by confidence, checklist (all steps, missed one, no setup) and feeling, always with the number of trades. Core `jnSplits` grows these three.
- Weekly review: numbers by core for the trading week (session clock); the draft is asked for on the first opening after the week ends, monthly likewise. Stored as `reviews.json`: `{well, improve, focus, mine, mental, focusDone, draft}`. Your edits are separate fields, so a new draft never replaces them. No trades that week = no draft.

## Order of building
Three pieces, each finished, tested and usable on its own:
1. **Capture + your side** (sections 1 and 2).
2. **Claude's reviews** (section 3).
3. **Table and weekly reviews** (section 4).

## Tests
- Core in Node: `rvFacts` (nothing private in it, unknown stays unknown), the picture's cut at the entry (no candle from later), checklist merge and score, the new splits, week and month edges in New York winter and summer time.
- Server: queue (add, replace, hold, late answer dropped, login needed, size limits), review never touching your fields.
- Mac: `coach.py` with a fake `claude`: good answer, bad JSON, timeout, not logged in, limit reached, key variables removed, no tools, folder cleaned up.
- App (mocks only, never real orders): open → pictures → close → pictures → review; two devices at once; catch-up; notes on an open trade kept after closing; phone.

## Most likely to bite
- The H4 picture showing candles from after the entry.
- Notes typed on an open trade lost when it closes.
- Claude Code updated or logged out on the Mac without anyone noticing: the state must show on the trade and in Settings.
- Reviews eating the Pro limits Jas needs for coding: one at a time, a daily cap, an off switch.
- Picture storage: six a trade, about 25 MB a month at 40 trades.

## My calls, to check while reading
- Catch-up on opening, not the Mac recording trades live.
- Pictures are drawn from the broker's candles, not grabbed from the screen.
- Reviews judge decisions over results.
- At most 20 reviews a day.
- Your own models become shared between your devices.
