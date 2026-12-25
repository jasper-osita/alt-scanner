# Stronger Market: which of a related group to trade

**Why.** Jas often has a direction but several related markets to choose from. The page picks the one most likely to run furthest that day, and says how often that kind of pick was right.

**Decided with Jas.** "Stronger" = furthest against the market's own normal day (not plain %). It is its own page; Pair Picker stays as it is.

**Groups.** NAS100, US500, US30 · EUR/USD, GBP/USD · EUR/JPY, GBP/JPY · Gold, Silver.

**Rules**
- Normal day = average high-low range of the 14 full days before. Every move is divided by it.
- Score (fixed up front, never fitted to history): move since the session opened + half the last 24 hourly candles + half the last 3 + 0.1 for each of the 1H and 4H trends, all in the trade's direction; minus half of whatever day range is used beyond 80%.
- Trend = 20/50/100 averages on hourly closes; "4H" = 80/200/400 hourly, so the replay and the live read use one rule. Sessions on the session clock: Asia 8, London 12, New York from the 9 PM hour (hourly candles have no 9:30).
- Direction: Auto = the group's average trend (±0.34), or tap Long / Short (remembered). Auto with no lean shows both answers and no pick.
- Lead under 0.05 of a normal day = too close to call.
- Replay: every past day (~2 years) at the same hour, with the same Auto read and a lead of at least 0.05. Right = the top market moved furthest in the direction from then to the day's end.
- Pick shown only with an edge: 60+ days, 1.64+ standard errors above chance (1/3 or 1/2), it went further than the others on average, and both halves of the history beat chance. Otherwise "No proven edge" with the numbers.
- Closed market, missing market or short history: say so, never a pick.

**Approaches.** (1) Upgrade Pair Picker; (2) own page (picked by Jas); (3) rank by plain % (dropped: Nasdaq and silver would nearly always win).

**Not in scope.** Alerts, orders, fitting the weights, other pairs.
