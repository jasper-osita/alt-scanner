# NBB check on 15m: is this the pattern?

**Why.** Jas trades NBB on 15m on his broker's markets. The scanner only reads NBB on 1H, and its A-grade (built on Bitcoin's trend)
is never worked out for forex, metals or indices. He asked for "pattern recognition if it's the pattern we are looking for".

**What (approved 2026-12-27).** Every broker market's 15m chart gets one answer: Basing, Breakout, Missed or Not NBB (with why), and 7 checks:

| Check | Passes when |
|---|---|
| 1H trend | 1H 20/50/100 stacked the trade's way (full or pullback) |
| Base | 6–24 candles, ≤ 2.5 ATR, sideways (the scanner's own base), and the 1st or 2nd in the move: counted from the lowest low (highest high for shorts) of the 100 candles before it, counting only bases left on a strong close |
| Breakout | the candle that just closed left the base with a body ≥ 1.5× the base's average (waiting while basing); 1–2 candles later it's Missed, even if a second candle runs on |
| Time | the breakout closes in Asia or London: session clock 8:00–18:00 (the lunch hour doesn't count) |
| Room | the next real swing is ≥ 2R away: 1H swings, and 15m ones that held 2 hours on each side |
| Day's range | under 90% of an average day used (the same line as the "Day range" tag) |
| News | no sit-out for that market (a "careful" window passes, and says so) |

- **Chart** (15m and lower): the base boxed with one label; a chip in the header opens the checks. The box can be hidden.
- **Overview card, tag on the market rows, and a Desk board "NBB on 15m":** all 7 first, then a base with everything else ready.
- **Bell:** kind "Setups", once per breakout candle, only when all 7 pass. During a sit-out it can't pass.
- **Words:** "matches your rules", never "high probability": not tested on 15m yet.

**Not in this:** placing orders, a page of its own or a rules editor (NBB Watch was removed on purpose), crypto, a backtest, the journal's setup field,
changes to the 1H models. An unknown check (candles missing) is never a pass.

**Approaches.** (1) *A 15m reader reusing the scanner's base and breakout detector* (picked: one definition of NBB). (2) Run the 1H model on 15m inside the
scan: too slow (~220 requests) and stale between scans. (3) An AI reading chart pictures: costs per read, can't be tested or explained.

**How.** Core (pure): `n15Shape(k15)` → the shape or why not; `n15Read(k15, k1h, x)` → shape + checks. Extras: `N15`, `n15Load(sym)` (15m every candle; 1H and daily only
when there is a shape), `n15Scan` after each 15m close in Asia and London, `n15Alert`, `n15ChartPaint`, `n15Chip`, `renderN15`. State `finder-n15` ({ on, seen }).

**Build order (each with its test):** 1. core + `tests/n15_test.mjs`; 2. loading, scan and alert; 3. chart box, chip and checks; 4. card, tag, Desk board, Model Guide; test `t_n15`.

**Watch for:** a weekend's last candle must not read as a live breakout; a read from an older candle must not show as current; another broker account clears
everything; the broker's last candle can arrive late (one retry); a failed 1H read leaves checks unknown, not passed.

**Next, separately:** replay these rules on the broker's own 15m history once, and drop any check that doesn't help.
