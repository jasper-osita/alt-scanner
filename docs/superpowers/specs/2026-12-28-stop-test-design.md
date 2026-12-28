# Which stop works best, and "stopped out, then it worked"

**Why.** Jas watched SMB Capital's "Once I Understood This About Stops, I Finally Broke Through" (one stop habit for every trade shakes you out; the trade type, break, curl or turn, decides the stop). YouTube couldn't be read from the cloud: the stop places come from the video's description and a second-hand summary (break = back inside the range, turn = just under the level, curl = past the failed bounce). Before changing any stop: test it, and see how often the journal's own stops were followed by the target.

## 1. Stop test (Model Guide)
- Signals: the live detectors on the same 400 closed 1H candles. Every fresh signal, not only A-grade. Entry at the close, out at the stop, the target or after 48 candles.
- Places, fixed before any result was seen. NBB: far side of the base (now), middle, 0.1 ATR back inside the broken edge (the video's), 1.5 ATR for every trade. V-Trade: beyond the tip (now, already the video's), 0.5 ATR more room, 1.5 ATR. Each with its own 3R / 2R target, and with the target kept at today's price.
- A candle holding both stop and target = the stop. An open past the stop = out at the open. Costs per round trip: forex, indices and bonds 0.01%, metals and the rest 0.02%, crypto 0.1%.
- "Better" or "worse" needs 60+ signals, a gap over twice its error (errors by week, since markets move together) and the same direction in both halves. If it goes away without its best 1% of trades it reads "rests on a few trades". That last rule was added after the study below, and only makes the test stricter.
- Runs on the watchlist's broker markets (`tdMarkets`, `tdHist`), about two years; the result is kept in `finder-stop-test`.

## 2. Stopped out, then it worked (journal)
- Stopped = the exit is at the stop first seen, or past it (within 0.1R). A stop moved up to the entry doesn't count.
- Price is followed for the next 24 hours of trading (288 five-minute candles, so weekends don't count). Reached the target (+2R if none was set) = "then it worked". Kept on the trade as `aft`.
- No R figure: a wider stop would also have cost more on the trades that kept going.

## What the study found (28 Dec 2026, run in the cloud, fills on 5-minute candles)
Stand-ins from Binance's public files, not the broker's prices: gold, silver, platinum, oil, EUR/USD, QQQ, SPY (some under a year; weekends removed) and 20 coins, Dec 2024 to Nov 2026.

| 1H signals | Stop | n | Won | Per trade | Against now |
|---|---|---|---|---|---|
| Metals, oil, EUR, indices · NBB | now | 1,327 | 35% | +0.02R | |
| | just back inside, 3R | | 29% | +0.00R | −0.02 ± 0.08, no difference |
| | just back inside, same target price | | 14% | +0.26R | +0.24 ± 0.11, rests on 5 trades (+0.10 ± 0.10 without them; −0.12 with wins capped at 10R; losing runs up to 33) |
| Same markets · V-Trade | now | 184 | 41% | +0.16R | nothing clearly better |
| Coins · NBB | now | 9,623 | 36% | +0.03R | |
| | just back inside, 3R | | 27% | −0.18R | −0.22 ± 0.04, worse |
| Coins · V-Trade | now | 1,288 | 35% | −0.06R | nothing clearly better |

- Stopped, then the target inside the same 48 hours: NBB 5% of stop-outs on both sets; V-Trade 28% and 23%. More room on V-Trade didn't pay for itself.
- The same rules on 15m candles (metals, oil, EUR, indices): 30% of NBB stop-outs reached the target afterwards, and NBB made −0.03 ± 0.05R a trade. Just back inside the base was worse there too (−0.23 ± 0.04R).
- Decision: keep both stops as they are.

**Tests.** `tests/stop_test.mjs` (rules), `tests/t_stops.py` (panel, journal). **Not in scope.** Trade types on the order ticket, last three trades in the daily journal.
