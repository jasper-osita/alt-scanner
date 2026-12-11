# Day forecast — brainstorm notes (not yet a design)

Date: 2026-12-11 · Status: being explored with Jas; no design approved, nothing to build yet.
Mockup: design canvas "The Finder chart-first layouts", artboard Forecast (https://claude.ai/artifact/CzLyyYsAivYdgtDQdWykv8#artboard-Forecast).

## Why
Jas: "adding a forecast where price could go for the day? so I would have expectation till when I hold." He wants a level to
take some off and a sense of how long a move usually lasts. This ties into his habit "not knowing when to get out".
Reference: SMB Capital, "How to Forecast Targets With Surprising Accuracy" (YouTube jMVFbjt3w9s). Its idea: the VIX ÷ 16 ≈
the S&P's expected daily move in %, used for targets, entries and size. It also looks at what happens when price reaches the
edge. Only the chapter list was read; YouTube blocks cloud servers, so the transcript wasn't available.

## What Jas has said so far
- He wants to see how it looks: "forecast where could price pivot or target price for that day". The mockup was built and he
  reacted to it.
- The band lines and shading start at "Now" and run to the right only, not across the whole chart.
- A switch turns the whole forecast on and off (lines, band, labels, day open).

## Proposed so far (mine, not yet agreed)
- **Band from the day open:**
  - edges ± the expected move (about 2 days in 3 stay inside);
  - halfway lines at ±½;
  - stretch lines at ±1½.
- **Sources:**
  - fear gauges from FRED, already relayed: Nasdaq 100 ← VXN (`VXNCLS`), Gold ← GVZ (`GVZCLS`), Oil ← OVX (`OVXCLS`),
    S&P ← VIX (`VIXCLS`);
  - forex and crypto ← their own last 20 days, widened on sit-out news days.
- **Tested on Jas's own history** (about 2 years of cached 1H candles):
  - stayed inside;
  - touched an edge, then turned back to halfway or closed beyond it;
  - how often each level was reached.

  Each market gets a trust label: "Holds up well", "Mixed" or "Not reliable here". Where it doesn't hold up, the band isn't
  shown.
- **"Till when":** the Trading day profile's share of a normal day's move by session, plus day range used.
- **With your trade:**
  - take some off at halfway, most of the rest at the edge, a small runner past it;
  - an alert when price reaches a level;
  - set take-profit at the halfway line.
- **The journal** can later show whether each exit was before, at or past the band.

## Still open
- Where it lives: its own page, a panel beside the chart, or both. Also whether it's in the ticket, the alerts and the
  journal; Claude suggested all three.
- Whether the day-open line stays full width as a reference.
- Order of work: the trading journal plan (`docs/superpowers/plans/2026-12-11-trading-journal.md`) is ready and waiting for
  Jas's go.
