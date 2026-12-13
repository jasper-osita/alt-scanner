# Forex, metals, indices and bonds from cTrader only — design

Status: approved by Jas (2026-12-12, "okay continue" after the short design and the bond display choice).

## Why

The crypto exchanges (Binance, Bybit, MEXC) should be used for crypto only. Today they still supply gold, oil, indices,
forex and stocks in several places:

- **The macro scan** (`macroScan`) tops up what the broker lacks from Binance TradFi or MEXC perpetuals. Examples: the VIX
  through UVXY, Semiconductors, KOSPI and base metals. If cTrader fails, the scan falls back to those exchanges entirely.
- **The Exchange picker** decides where gold and the indices come from.
- **The chart picker** offers Binance and MEXC gold, oil, indices, forex and MEXC stock contracts. The default watchlist
  starts with Binance gold, silver, oil, Nasdaq and S&P.

Jas wants one source for these markets, his cTrader broker. He also needs the VIX, the dollar index and US Treasuries
(US10Y and the other tenors).

## Goals

1. Forex, metals, energy, indices, the dollar index, the VIX and bonds come only from the connected cTrader account.
2. Binance, Bybit and MEXC are used for crypto only: scans, charts, live streams and the MEXC order ticket.
3. With cTrader not connected, those boards say so ("Connect cTrader to see forex, metals and indices") instead of showing
   exchange prices.
4. A Bonds group: US 2Y, 5Y and 10Y T-Notes, the US 30Y T-Bond, the Euro Bund and the UK Gilt, as the broker lists them.
5. Bonds show the broker's price and, for the US tenors, a live estimated yield, marked "est." (Jas's pick: "both").
6. A symbol check shows which of the app's markets the connected account has and which are missing, so brokers can be
   compared on real lists.
7. Anything saved on an old exchange symbol moves to the matching cTrader market: the watchlist, chart tabs, chart alerts,
   drawings, compare lines and the chart's current market. Anything with no match is listed once.

## Non-goals

- Changing the crypto scan, crypto charts or crypto trading.
- A second broker connection at the same time. One cTrader account supplies the prices. Switching that account to a demo at
  another broker is already possible.
- Official intraday yields. The estimate is only an estimate.

## Anti-goals

- Quietly showing exchange prices for a market that should come from the broker.
- Breaking a saved chart, alert or drawing without saying so.
- Calling the estimated yield the official one.

## Approaches considered

1. **Remove the exchange TradFi sources outright (chosen).** Delete the Binance TradFi and MEXC TradFi/stock code paths and
   migrate saved symbols. This means one source and less code; the cost is a migration.
2. **Hide them behind a setting.** It keeps the code paths. Rejected: Jas wants them gone, and the hidden paths would keep
   costing test time.
3. **Keep the exchanges as a fallback only when cTrader is down.** Rejected: that is the "quiet exchange prices" Jas asked
   to stop.

## The design

### 1. One source

- `macroScan` runs `ctScan` only. `scanMacro`, `mxScanMacro`, `MACRO_INFO`, `MX_INFO`, `MX_INV`/`mxInv*`, `MX_ALIAS` and
  `TRADFI_SYMS` go, along with every branch that only served them (klines, live streams, pickers, tags, `chIsTF`,
  `chSourceOK`'s Binance note).
- The Exchange picker drives crypto only. Its tip and the macro meta line stop naming Binance/MEXC for macro.
- The MEXC stock and TradFi contracts are left out of MEXC's contract list (crypto only). The MEXC ticket, positions and
  scans are crypto only.
- Readers that keyed on exchange bases (`by("SPY")`, `by("QQQ")`, `by("UVXY")`, `CT_ALIAS`) read by market name instead:
  "S&P 500", "Nasdaq 100", "Volatility (VIX)", "Gold", "WTI Crude Oil".

### 2. New broker markets in `CT_CFD`

Matched by full aliases only, as today:

| Name | Aliases | Group |
|---|---|---|
| Volatility (VIX) | VIX, VIXX, USVIX, VOLX | Indices |
| US 2Y T-Note | UST2Y, US2YR, US2YT, TNOTE2Y, USTN2Y | Bonds |
| US 5Y T-Note | UST5Y, US5YR, US5YT, TNOTE5Y, USTN5Y | Bonds |
| US 10Y T-Note | UST10Y, US10YR, US10YT, TNOTE10Y, USTN10Y, TNOTE | Bonds |
| US 30Y T-Bond | UST30Y, US30YR, USTBOND, TBOND, US30YT | Bonds |
| Euro Bund | BUND, EUBUND, GERBUND, BUND10Y, FGBL | Bonds |
| UK Gilt | GILT, UKGILT, UKGILT10Y, LONGGILT | Bonds |

The dollar index stays as is ("US Dollar Index": USDX, DXY, USDINDEX). The symbol check (§4) shows if Pepperstone uses
other names; adding an alias is then a one-line change.

The VIX: the broker's contract usually follows VIX futures, so its level can differ from the spot index. The "fear jumping"
check uses its 24-hour move: +8% gives level 1, +15% gives level 2. Those are the old UVXY thresholds scaled to the VIX:
UVXY moves about 1.5× the VIX, and these are rounded up for a futures-based contract. When the account has no VIX, the
check is off and the Event risk panel says "VIX not on your broker".

### 3. Bonds: price and estimated yield

- **Boards, charts and the market brief** show the broker's price, as quoted.
- **US tenors also carry an estimated live yield**, "US10Y ≈ 4.21% est.":
  - `est = y₀ − (P − P₀) / (P₀ × D) × 100`, where `y₀` is the latest official Treasury yield (the US Treasury curve
    `FUND.ust`, already loaded for Fundamentals) and `P₀` is the bond's daily close on that same date.
  - `D` is fitted from the last 60 paired days: a least-squares slope of the daily % price change against the yield
    change, through the origin. It needs at least 20 pairs. Otherwise a default is used: 2Y 1.9, 5Y 4.3, 10Y 6.3,
    30Y 11.5.
  - The yield appears on the board row, in the chart legend for that market, and on the Fundamentals strip's US10Y cell,
    beside the official daily figure.
- **The Bund and Gilt** show price only (no daily official yield is loaded for them).

### 4. The symbol check

Settings → cTrader gets a "What your broker has" list for the connected account, built from `ctList()` and the account's
full symbol list (2114):

- each app market by group: ✓ with the broker's symbol name, or "missing";
- a count line, e.g. "41 of 47 markets on Pepperstone (demo 5150123)".

This makes it easy to compare a demo at another broker on the same cTrader login.

### 5. Migration (once, on first load of the new version)

Old exchange symbols are mapped to `CT:<broker symbol>` by market name through `ctList()`. That covers:

- `XAUUSDT` and the other TradFi bases (+ "USDT");
- `MX:XAU_USDT` and the other MEXC TradFi contracts;
- `QQQUSDT` → Nasdaq 100;
- `SPYUSDT` → S&P 500;
- `CLUSDT` → WTI Crude Oil.

It applies to:

- `CHW` (the watchlist);
- the chart tabs in `TB` (and `TB.mem`);
- `CH.sym` and the saved chart state;
- chart alerts `CHA`, re-keyed;
- drawings, re-keyed with their storage key;
- the compare lines `CH.cmp`.

It runs when cTrader is ready (it needs the broker's names). Until then, an old symbol shows "Connect cTrader to see this
market". Unmatched items are listed once in the bell as a "System" item: "Moved to your broker: 6 · no match: Semiconductors,
KOSPI". It runs once: `finder-ct-only` marks it done, and it re-runs only for items still unmatched.

## Calls I made (Jas can overrule)

- VIX thresholds +8% / +15% on the broker's VIX.
- Estimated yields for US tenors only; Bund and Gilt price only.
- MEXC stock contracts go too ("focus on just crypto").
- Markets the broker doesn't list simply drop out (no exchange top-up).

## Left to the builder

- Symbol check layout in Settings.
- Exact copy of the migration bell item, within the words above.
