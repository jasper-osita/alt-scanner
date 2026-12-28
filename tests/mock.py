"""Mock market data for testing Alt Scanner offline: Binance futures + spot, CoinGecko, alternative.me.
Every timeframe is aggregated from one hourly path per coin, so 15m/1H/4H/1D candles agree."""
import json, math, random, time, hashlib, os, threading, http.server, socketserver, re, asyncio
from datetime import date
from urllib.parse import urlparse, parse_qs
H = 3600_000
NOW = (int(time.time() * 1000) // H) * H            # top of the current hour; the last hourly candle is still forming
NH = 5600                                           # ~233 days of hourly history
MAJ = ["BTC", "ETH", "SOL"]
NAMED = ["XRP","DOGE","ADA","TRX","AVAX","LINK","DOT","SUI","TON","NEAR","APT","ARB","OP","INJ","TIA","SEI","JUP","WIF","1000PEPE","BONK",
         "FET","RENDER","TAO","UNI","AAVE","LDO","ENA","PENDLE","ZRO","HYPE","ZEC","LTC","BCH","ATOM","FIL","ICP","ETC","XLM","HBAR","STRK",
         "ONDO","WLD","GALA","SAND","MANA","AXS","IMX","PYTH","JTO","RUNE","CRV","DYDX","GMX","ORDI","STX","POPCAT","BRETT","VIRTUAL","KAITO","EIGEN"]
GEN = [f"C{i:03d}" for i in range(1, 100)]
SPECIAL = ["LONGXIA", "COOLX", "RUNX"]                # known shapes for testing the momentum board
BASES = MAJ + NAMED + GEN + SPECIAL
COINS = [b + "USDT" for b in BASES]
# Binance TradFi perpetuals (gold, oil, index ETFs...) plus two that the macro page must ignore
TRADFI = {"XAU": "COMMODITY", "XAG": "COMMODITY", "XPT": "COMMODITY", "XPD": "COMMODITY", "COPPER": "COMMODITY", "CL": "COMMODITY", "BZ": "COMMODITY",
          "NATGAS": "COMMODITY", "SPY": "EQUITY", "QQQ": "EQUITY", "IWM": "EQUITY", "SMH": "EQUITY", "UVXY": "EQUITY", "AAPL": "EQUITY", "USDBRL": "FX"}
TF_SYMS = [b + "USDT" for b in TRADFI]
ALL_SYMS = COINS + TF_SYMS
# drift per hour: BTC steady up, ETH stronger (phase-2-like), large caps mixed, memes hot, generics spread out
def _keep_state(cur, f, of):
    import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import guard_rules; return guard_rules.guardKeepState(cur, f, of)
def drift_of(base):
    if base == "BTC": return 0.00010
    if base == "ETH": return 0.00016
    if base == "SOL": return 0.00012
    if base in ("DOGE","WIF","1000PEPE","BONK","POPCAT","BRETT"): return 0.00022
    if base in NAMED[:20]: return [0.00018,0.00004,-0.00006,0.00012,0.0002,0.00002,-0.0001,0.00015,0.00008,0.00011,
                                    0.00001,0.00009,-0.00003,0.00013,0.00005,0.00007,0.00016,0.0002,0.00021,0.00019][NAMED.index(base)]
    h = int(hashlib.md5(base.encode()).hexdigest(), 16)
    return ((h % 400) - 180) / 1_000_000
def vol_of(base):
    if base == "BTC": return 2.5e9 / 24
    if base == "ETH": return 1.2e9 / 24
    if base in MAJ or base in NAMED[:30]: return (3e8 - NAMED.index(base) * 6e6 if base in NAMED else 5e8) / 24
    h = int(hashlib.md5(base.encode()).hexdigest(), 16)
    return (4e6 + (h % 120) * 1.1e6) / 24
_cache = {}
def special(base):
    rnd = random.Random(int(hashlib.md5(base.encode()).hexdigest(), 16) % (2**32)); rows = []; p = 0.04 if base == "LONGXIA" else 2.0
    for i in range(NH + 1):
        t = NOW - (NH - i) * H; o = p; left = NH - i
        if base == "LONGXIA":                       # weeks of flat chop, then a volume breakout in the last 4 hours
            p = 0.04 * (1 + 0.012 * math.sin(i * 0.9) + rnd.gauss(0, 0.004)) if left > 4 else p * (1.025 + rnd.gauss(0, 0.002))
            qv = 1.4e6 if left > 4 else 6e6
        elif base == "COOLX":                       # steady climb that pushed RSI over 70, then a gentle cool-off over the last 10 hours
            p = p * (1.0018 + rnd.gauss(0, 0.003)) if left > 10 else p * (0.9994 + rnd.gauss(0, 0.0008)); qv = 2e6
        else:                                       # RUNX: a strong, steady run
            p = p * (1.003 + rnd.gauss(0, 0.002)); qv = 3e6
        hi, lo = max(o, p) * (1 + abs(rnd.gauss(0, 0.003))), min(o, p) * (1 - abs(rnd.gauss(0, 0.003)))
        rows.append([t, o, hi, lo, p, qv])
    return rows
def hourly(base):
    if base in _cache: return _cache[base]
    if base in SPECIAL: _cache[base] = special(base); return _cache[base]
    rnd = random.Random(int(hashlib.md5(base.encode()).hexdigest(), 16) % (2**32))
    p = {"BTC": 60000, "ETH": 3000, "SOL": 150, "XAU": 4100, "XAG": 60, "XPT": 1700, "SPY": 780, "QQQ": 760, "CL": 90, "BZ": 94, "NATGAS": 3.1}.get(base, 0.5 + rnd.random() * 50)
    d, sig, vb = drift_of(base), 0.004 if base == "BTC" else 0.007 + rnd.random() * 0.006, vol_of(base)
    rows = []
    for i in range(NH + 1):
        t = NOW - (NH - i) * H
        o = p; regime = math.sin(i / 300 + rnd.random() * 0.01) * 0.0004
        p = max(1e-6, p * math.exp(d + regime + rnd.gauss(0, sig)))
        hi, lo = max(o, p) * (1 + abs(rnd.gauss(0, sig / 2))), min(o, p) * (1 - abs(rnd.gauss(0, sig / 2)))
        qv = vb * (0.6 + rnd.random() * 0.8) * (3 if rnd.random() < 0.02 else 1)
        rows.append([t, o, hi, lo, p, qv])
    _cache[base] = rows; return rows
STEP = {"1m": H // 60, "3m": H // 20, "5m": H // 12, "15m": H // 4, "30m": H // 2, "1h": H, "2h": 2 * H, "4h": 4 * H, "1d": 24 * H, "1w": 168 * H, "1M": 720 * H}   # 1M: 30-day buckets, close enough for a mock
def candles(base, interval):
    hr = hourly(base)
    if interval == "1h": return hr
    if STEP[interval] < H:
        out, n = [], H // STEP[interval]
        for t, o, h, l, c, qv in hr[-(1200 if n <= 4 else 160 if n <= 12 else 40):]:
            pts = [o + (c - o) * k / n for k in range(n + 1)]
            for k in range(n):
                a, b = pts[k], pts[k + 1]
                out.append([t + k * STEP[interval], a, max(a, b) + (h - max(o, c)) * 0.5, min(a, b) - (min(o, c) - l) * 0.5, b, qv / n])
        return out
    step, out, cur = STEP[interval], [], None
    for t, o, h, l, c, qv in hr:
        bt = t - (t % step)
        if not cur or cur[0] != bt:
            if cur: out.append(cur)
            cur = [bt, o, h, l, c, qv]
        else: cur[2] = max(cur[2], h); cur[3] = min(cur[3], l); cur[4] = c; cur[5] += qv
    out.append(cur); return out
def kline_rows(base, interval, limit, start=None, end=None):
    cs = candles(base, interval)
    if start is not None: cs = [x for x in cs if x[0] >= start]
    if end is not None: cs = [x for x in cs if x[0] <= end]
    cs = cs[:limit] if start is not None else cs[-limit:]
    st = STEP[interval]
    return [[t, f"{o:.8g}", f"{h:.8g}", f"{l:.8g}", f"{c:.8g}", f"{qv / max(c, 1e-9):.4f}", t + st - 1, f"{qv:.2f}", 100, "0", f"{qv * 0.52:.2f}", "0"] for t, o, h, l, c, qv in cs]
def ticker(base):
    hr = hourly(base); last, prev = hr[-1][4], hr[-25][4]
    return last, (last / prev - 1) * 100, sum(x[5] for x in hr[-24:])
def binance(url):
    u = urlparse(url); q = {k: v[0] for k, v in parse_qs(u.query).items()}; p = u.path
    if p.endswith("/ping") or p.endswith("/time"): return {}
    if p.endswith("/exchangeInfo"): return {"symbols": [{"symbol": s, "contractType": "PERPETUAL", "status": "TRADING", "quoteAsset": "USDT", "baseAsset": s[:-4]} for s in COINS] +
        [{"symbol": b + "USDT", "contractType": "TRADIFI_PERPETUAL", "status": "TRADING", "quoteAsset": "USDT", "baseAsset": b, "underlyingType": t, "underlyingSubType": ["TradFi"]} for b, t in TRADFI.items()]}
    if p.endswith("/ticker/24hr"):
        out = []
        for s in ([q["symbol"]] if "symbol" in q else ALL_SYMS):
            last, chg, qv = ticker(s[:-4]); out.append({"symbol": s, "lastPrice": str(last), "priceChangePercent": f"{chg:.3f}", "quoteVolume": str(qv), "count": 1000})
        return out[0] if "symbol" in q else out
    if p.endswith("/ticker/price"): return [{"symbol": s, "price": str(ticker(s[:-4])[0])} for s in ALL_SYMS]
    if p.endswith("/premiumIndex"): return [{"symbol": s, "lastFundingRate": "0.0007" if s == "ZROUSDT" else "0.0001"} for s in ALL_SYMS]
    if p.endswith("/klines"):
        base = q["symbol"][:-4]
        if q["symbol"] not in ALL_SYMS: return []
        return kline_rows(base, q["interval"], int(q.get("limit", 500)), int(q["startTime"]) if "startTime" in q else None, int(q["endTime"]) if "endTime" in q else None)
    if "openInterestHist" in p: return [{"sumOpenInterestValue": str(1e7 * (1 + 0.01 * i))} for i in range(25)]
    if "LongShort" in p and "taker" not in p: return [{"longShortRatio": "1.4"}]
    if "takerlongshort" in p: return [{"buyVol": "120", "sellVol": "100"}]
    if p.endswith("/fundingRate"): return [{"fundingRate": "0.0001"} for _ in range(21)]
    return {}
CAP_ORDER = ["BTC","ETH","USDT","XRP","BNB","SOL","USDC","DOGE","ADA","TRX","STETH","WBTC","LINK","AVAX","SUI","TON","XLM","HBAR","BCH","LTC",
             "DOT","HYPE","UNI","NEAR","APT","ICP","ETC","AAVE","TAO","RENDER","FET","ARB","OP","INJ","ATOM","FIL","STX","IMX","SEI","TIA",
             "ONDO","ENA","WLD","JUP","LDO","PEPE","BONK","WIF","GALA","SAND","PENDLE","RUNE","PYTH","MANA","AXS","CRV","ZEC","DYDX","STRK","ZRO",
             "JTO","GMX","ORDI","EIGEN","VIRTUAL","KAITO","POPCAT","BRETT"]
def coingecko(url):
    p = urlparse(url).path
    if p.endswith("/global"): return {"data": {"total_market_cap": {"usd": 2.89e12}, "market_cap_change_percentage_24h_usd": 1.45, "market_cap_percentage": {"btc": 57.8, "eth": 11.3}}}
    if p.endswith("/coins/markets"): return [{"symbol": s.lower(), "market_cap_rank": i + 1, "market_cap": 2e12 / (i + 1) ** 1.3} for i, s in enumerate(CAP_ORDER)]
    return {}
def fng(url): return {"data": [{"value": "68", "value_classification": "Greed"}, {"value": "61", "value_classification": "Greed"}]}
async def route_all(route):
    url = route.request.url
    if "binance" in url: body = binance(url)
    elif "coingecko" in url: body = coingecko(url)
    elif "alternative.me" in url: body = fng(url)
    else: return await route.abort()
    await route.fulfill(status=200, content_type="application/json", body=json.dumps(body), headers={"access-control-allow-origin": "*"})
async def setup(ctx, start="overview", crypto=True, grid=True):
    # The app starts with one 15m chart; the older suites were written for four (grid=False: as a new device starts)
    if grid: await ctx.add_init_script("try { if (/^http/.test(location.protocol) && innerWidth > 760 && localStorage.getItem('finder-charts') === null) localStorage.setItem('finder-charts', JSON.stringify({ layout: '4g', tfs: ['4h', '1h', '15m', '5m'] })); } catch (e) {}")
    # Crypto is hidden in the app unless switched on; the suites written for the coin pages run with it on (crypto=False: as Jas sees it)
    await ctx.add_init_script("try { if (/^http/.test(location.protocol) && localStorage.getItem('finder-crypto') === null) localStorage.setItem('finder-crypto', '%s'); } catch (e) {}" % ("on" if crypto else "off"))
    for pat in ["**/*binance*/**", "**/api.coingecko.com/**", "**/api.alternative.me/**"]: await ctx.route(pat, route_all)
    await ctx.route("**/s3-symbol-logo.tradingview.com/**", lambda r: r.abort())
    # MEXC's live-price socket for every suite (a page's own route_web_socket still wins), so nothing reaches the real contract.mexc.com
    await ctx.route_web_socket(re.compile(r"wss://contract\.mexc\.com/.*"), lambda ws: mx_ws_handler(ws))
    # The app opens on Charts; most tests were written for Overview, so a plain address starts there unless the test asks (start=None)
    if start: await ctx.add_init_script("if (location.pathname === '/' && !location.hash) history.replaceState(null, '', '#%s');" % start)
    # Every suite runs on a logged-in device (the trading UI and cTrader need the login): a fake token is put in once per browser
    # profile, so a test's Log out sticks across reloads, and localStorage.clear() logs back in. An earlier init script can set
    # window.__noAuth to start logged out. /api/journal is faked here; a test can route its own state after setup().
    await ctx.add_init_script("""(() => { try { if (window.__noAuth || !/^http/.test(location.protocol) || localStorage.getItem('finder-auth-seeded')) return;
      localStorage.setItem('finder-auth', JSON.stringify({ token: 'test-token', exp: Date.now() + 20 * 864e5 })); localStorage.setItem('finder-auth-seeded', '1'); } catch (e) {} })();""")
    await route_journal(ctx, journal_state(rules_off=True))
# static server with the app's production headers (from vercel.json)
APP = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
def serve(port=8765):
    cfg = json.load(open(APP + "/vercel.json"))
    class Hd(http.server.SimpleHTTPRequestHandler):
        def __init__(s, *a, **k): super().__init__(*a, directory=APP, **k)
        def end_headers(s):
            for rule in cfg["headers"]:
                if re.match("^" + rule["source"].replace("(.*)", ".*") + "$", s.path.split("?")[0]):
                    for h in rule["headers"]: s.send_header(h["key"], h["value"])
            super().end_headers()
        def guess_type(s, p): return "application/manifest+json" if p.endswith(".webmanifest") else super().guess_type(p)
        def log_message(s, *a): pass
    socketserver.TCPServer.allow_reuse_address = True
    class Srv(socketserver.ThreadingTCPServer):
        def handle_error(s, request, addr):              # the browser hanging up mid-download is not a test failure
            import sys as _s
            if isinstance(_s.exc_info()[1], (BrokenPipeError, ConnectionResetError)): return
            super().handle_error(request, addr)
    srv = Srv(("localhost", port), Hd); threading.Thread(target=srv.serve_forever, daemon=True).start(); return srv
async def ready(pg, secs=150):
    for _ in range(secs * 2):
        if await pg.evaluate("() => !document.getElementById('runBtn').disabled && document.getElementById('copyBtn').disabled === false"):
            # the real calendar must not decide a test: no sit-out windows unless a test brings the real function back (window.__sitReal)
            await pg.evaluate("() => { window.__sitReal = window.__sitReal || window.sitWins; window.sitWins = () => []; }")
            # NBB on 15m runs by the clock (Asia and London): off unless a test brings it back (window.__n15Real)
            await pg.evaluate("() => { window.__n15Real = window.__n15Real || { want: window.n15Want, scan: window.n15Scan }; window.n15Want = () => {}; window.n15Scan = async () => {}; }")
            return True
        await __import__("asyncio").sleep(0.5)
    return False

# ---------------- mock cTrader Open API (JSON over WebSocket) ----------------
CT_FX = ["EURUSD","GBPUSD","USDJPY","USDCHF","USDCAD","AUDUSD","NZDUSD","EURGBP","EURJPY","EURCHF","EURCAD","EURAUD","EURNZD","GBPJPY",
         "GBPCHF","GBPCAD","GBPAUD","GBPNZD","AUDJPY","AUDCHF","AUDCAD","AUDNZD","NZDJPY","NZDCHF","NZDCAD","CADJPY","CADCHF","CHFJPY"]
CT_LIST = CT_FX + ["XAUUSD", "XAGUSD", "US500", "NAS100", "US30", "SpotCrude", "GER40", "AAPL.US", "XPTUSD", "SpotBrent", "NatGas", "JPN225", "HK50", "UK100"] + ["USDCNH", "USDSEK", "USDMXN", "Corn", "Coffee.f"] + ["VIX", "UST2Y", "UST5Y", "UST10Y", "UST30Y", "BUND", "GILT"]     # other dollar pairs, grains and softs; then the VIX and bonds other dollar pairs, grains and softs
_DK = lambda y, m, d: (date(y, m, d) - date(1970, 1, 1)).days
CT_HOL = {"NAS100": [{"holidayId": 1, "name": "Thanksgiving", "holidayDate": _DK(2026, 11, 26), "isRecurring": False, "scheduleTimeZone": "America/New_York"},
                     {"holidayId": 2, "name": "Day after Thanksgiving", "holidayDate": _DK(2026, 11, 27), "isRecurring": False, "startSecond": 46800, "endSecond": 86400, "scheduleTimeZone": "America/New_York"}],
          "UK100": [{"holidayId": 3, "name": "Boxing Day", "holidayDate": _DK(2026, 12, 28), "isRecurring": False, "scheduleTimeZone": "Europe/London"}],
          "XAUUSD": [{"holidayId": 4, "name": "Christmas", "holidayDate": _DK(2025, 12, 25), "isRecurring": True, "scheduleTimeZone": "UTC"}]}   # the broker's holiday list (ProtoOASymbol.holiday)
CT_IV = {1: "1m", 3: "3m", 5: "5m", 7: "15m", 8: "30m", 9: "1h", 10: "4h", 12: "1d", 13: "1w", 14: "1M"}   # 14 = MN1 (seasonality)
CT_LOG = []
CT_ASSET = {"USD": 1, "EUR": 2, "JPY": 3, "XAU": 4, "GBP": 5}
def CT_BASE(n): return 9 if n in CT_QUOTE_FIX else CT_ASSET.get(n[:3], 9) if len(n) == 6 and n.isupper() else 9
CT_QUOTE_FIX = {"VIX": 1, "UST2Y": 1, "UST5Y": 1, "UST10Y": 1, "UST30Y": 1, "BUND": 2, "GILT": 5}
def CT_QUOTE(n): return CT_QUOTE_FIX[n] if n in CT_QUOTE_FIX else CT_ASSET.get(n[3:6], 9) if len(n) == 6 and n.isupper() else (2 if n in ("GER40",) else 3 if n == "JPN225" else 5 if n == "UK100" else 1)
CT_TRADE = {"pos": [], "ord": [], "log": [], "deals": []}      # account 4242 (the Trade page's); optional "balance" (cents), "pnl" {positionId: (gross, net) cents}, "fail" {positionId|orderId: errorCode}
CT_ACCTS = {}                     # other accounts by ctidTraderAccountId, same shape as CT_TRADE (the challenge guard's second account): ct_acct(5555)
CT_SOCKS = []; CT_2102 = []       # every open mock socket (ct_push sends to all); the accounts each 2102 authorised
CT_WS_ACCTS = {}                  # id(socket) → the accounts authorised on it (ct_drop closes the ones carrying an account)
async def ct_drop(aid):
    """The server drops every socket that authorised this account (like a dead line); the page sees the close."""
    for w in list(CT_SOCKS):
        if aid in CT_WS_ACCTS.get(id(w), ()):
            if w in CT_SOCKS: CT_SOCKS.remove(w)
            try: await w.close(code=1006, reason="dropped")
            except Exception:
                try: await w.close()
                except Exception: pass
def ct_acct(aid, balance=10000000):
    CT_ACCTS[aid] = {"pos": [], "ord": [], "log": CT_TRADE["log"], "deals": [], "balance": balance, "pnl": {}, "fail": {}, "reject": {}}; return CT_ACCTS[aid]
def ct_store(aid):
    try: return CT_ACCTS.get(int(aid)) or CT_TRADE
    except Exception: return CT_TRADE
def ct_release(aid):
    S = ct_store(aid); S["hold2121"] = False; held = S.pop("held", [])
    for f in held: f()
def ct_upl(S, x):
    """A position's (gross, net) P&L in cents. "follow": like a broker, at the price it last saw (CT_PX), fee S["fee"]; else the fixed S["pnl"] figures."""
    if not S.get("follow"): return S.get("pnl", {}).get(x["positionId"], (1234, 1200))
    td = x["tradeData"]; bid, ask = CT_PX.get(int(td["symbolId"])) or (round(x["price"] * 1e5), round(x["price"] * 1e5))
    g = round(((bid / 1e5 - x["price"]) if td["tradeSide"] in (1, "BUY") else (x["price"] - ask / 1e5)) * int(td["volume"]))
    return (g, g + S.get("fee", 0))
CT_PX = {}                        # symbolId → (bid, ask) as the broker sees them (1e5 ints): set by pushed spots, read by 2127 and by 2187 in "follow" mode
def ct_push(pt, payload):
    """Send an event (a spot 2131, an execution 2126…) to every open mock cTrader socket. A spot with "_glitch": True reaches the feed only (the broker never priced it)."""
    payload = dict(payload); glitch = payload.pop("_glitch", False)
    if pt == 2131 and not glitch and "symbolId" in payload: CT_PX[int(payload["symbolId"])] = (payload.get("bid"), payload.get("ask"))
    for w in list(CT_SOCKS):
        try: w.send(json.dumps({"payloadType": pt, "payload": payload}))
        except Exception: pass
CT_AUTH = {"access": set(), "refresh": set(), "n": 0}      # opts["rotate"]: like the real service, one live sign-in; each renewal ends the old pair
def ct_handler(opts):
    """opts: {'secret': 'sec', 'token': 'tok', 'live': True} — what the fake server accepts; 'drop': symbol names this broker doesn't list; 'rename': {name: the broker's own name}."""
    def handler(ws):
        CT_SOCKS.append(ws)              # no ws.on_close here: a close handler makes Playwright read a close code the page may not send (KeyError 'code'); ct_push skips dead sockets
        def on(msg):
            m = json.loads(msg); t = m.get("payloadType"); p = m.get("payload") or {}; cid = m.get("clientMsgId")
            if opts.get("names"):
                num = lambda v: int(v) if isinstance(v, str) and v.isdigit() else [num(x) for x in v] if isinstance(v, list) else v
                p = {k: (num(v) if k in ("symbolId", "positionId", "orderId", "volume") else v) for k, v in p.items()}
            CT_LOG.append(t)
            def reply(pt, pl): ws.send(json.dumps({"clientMsgId": cid, "payloadType": pt, "payload": names(pl) if opts.get("names") else pl}))
            if t == 51: return
            if t == 2100:
                return reply(2101, {}) if p.get("clientSecret") == opts["secret"] else reply(2142, {"errorCode": "CH_CLIENT_AUTH_FAILURE", "description": "Client authentication failure"})
            if t == 2173 and opts.get("rotate"):
                if p.get("refreshToken") not in CT_AUTH["refresh"]: return reply(2142, {"errorCode": "CH_ACCESS_TOKEN_INVALID", "description": "Invalid refresh token"})
                CT_AUTH["n"] += 1; n = CT_AUTH["n"]; CT_AUTH["access"] = {f"tok-r{n}"}; CT_AUTH["refresh"] = {f"ref-r{n}"}
                return reply(2174, {"accessToken": f"tok-r{n}", "refreshToken": f"ref-r{n}", "expiresIn": 2628000, "tokenType": "bearer"})
            if t == 2149:
                ok = p.get("accessToken") in (CT_AUTH["access"] if opts.get("rotate") else (opts["token"], "tok-renewed"))
                if not ok: return reply(2142, {"errorCode": "CH_ACCESS_TOKEN_INVALID", "description": "Invalid access token"})
                accts = [{"ctidTraderAccountId": 4242, "isLive": opts["live"], "traderLogin": 5150123, "brokerTitleShort": "Pepperstone"}]
                if opts.get("demo2"): accts.append({"ctidTraderAccountId": 777, "isLive": False, "traderLogin": 900777, "brokerTitleShort": "Demo Broker"})
                if opts.get("guard"): accts.append({"ctidTraderAccountId": 5555, "isLive": False, "traderLogin": 905555, "brokerTitleShort": "Prop Firm"})
                return reply(2150, {"accessToken": p["accessToken"], "permissionScope": opts.get("scope", "SCOPE_VIEW"), "ctidTraderAccount": accts})
            if t == 2102: CT_2102.append(p["ctidTraderAccountId"]); CT_WS_ACCTS.setdefault(id(ws), set()).add(int(p["ctidTraderAccountId"])); return reply(2103, {"ctidTraderAccountId": p["ctidTraderAccountId"]})
            if t == 2114: return reply(2115, {"ctidTraderAccountId": p["ctidTraderAccountId"], "symbol": [{"symbolId": i + 1, "symbolName": opts.get("rename", {}).get(n, n), "enabled": True, "baseAssetId": CT_BASE(n), "quoteAssetId": CT_QUOTE(n)} for i, n in enumerate(CT_LIST) if n not in opts.get("drop", ())]})
            if t == 2137:
                name = CT_LIST[p["symbolId"] - 1]; iv = CT_IV[p["period"]]
                rows = candles(name, iv); rows = [x for x in rows if p["fromTimestamp"] <= x[0] <= p["toTimestamp"]][-p.get("count", 500):]
                sh = (opts.get("acctShift") or {}).get(int(p["ctidTraderAccountId"]), 0)      # another broker's prices: the same candles moved by a fixed amount
                if sh: rows = [(tt, o + sh, h + sh, l + sh, c + sh, qv) for tt, o, h, l, c, qv in rows]
                bars = []
                for tt, o, h, l, c, qv in rows:
                    lo = round(l * 1e5); bars.append({"volume": int(qv / 1000), "period": p["period"], "low": lo, "deltaOpen": round(o * 1e5) - lo,
                                                     "deltaClose": round(c * 1e5) - lo, "deltaHigh": round(h * 1e5) - lo, "utcTimestampInMinutes": tt // 60000})
                return reply(2138, {"ctidTraderAccountId": p["ctidTraderAccountId"], "period": p["period"], "trendbar": bars})
            if t == 2173 and p.get("refreshToken") not in (opts.get("refresh", "ref"), "ref-renewed"): return reply(2142, {"errorCode": "CH_ACCESS_TOKEN_INVALID", "description": "Invalid refresh token"})
            if t == 2173: return reply(2174, {"accessToken": "tok-renewed", "refreshToken": "ref-renewed", "expiresIn": 2628000, "tokenType": "bearer"})
            if t == 2104: return reply(2105, {"version": "mock"})
            if t == 2121:
                a = p.get("ctidTraderAccountId", 4242); S = ct_store(a)
                ans = lambda: reply(2122, {"ctidTraderAccountId": a, "trader": {"ctidTraderAccountId": a, "balance": S.get("balance", 1852034), "moneyDigits": 2, "depositAssetId": 1, "leverageInCents": 50000}})
                if S.get("hold2121"): S.setdefault("held", []).append(ans); return     # answered later by ct_release(aid)
                return ans()
            if t == 2112: return reply(2113, {"ctidTraderAccountId": 4242, "asset": [{"assetId": 1, "name": "USD"}, {"assetId": 2, "name": "EUR"}, {"assetId": 3, "name": "JPY"}, {"assetId": 4, "name": "XAU"}, {"assetId": 5, "name": "GBP"}]})
            if t == 2116:
                out = []
                for sid in p.get("symbolId", []):
                    n = CT_LIST[sid - 1]
                    out.append({"symbolId": sid, "digits": 2 if n.startswith("XAU") or not n.isupper() or n in ("US500","NAS100","US30","GER40","JPN225","HK50","UK100") else 5,
                                "lotSize": 10000 if n == "XAUUSD" else 100 if n in ("US500","NAS100","US30","GER40","JPN225","HK50","UK100") else 10000000, "stepVolume": 100 if n in ("US500","NAS100","US30") else 1000, "minVolume": 100 if n in ("US500","NAS100","US30") else 1000, "pipPosition": 1 if n.startswith("XAU") else 2 if "JPY" in n else 4, **({"holiday": CT_HOL[n]} if n in CT_HOL else {})})
                return reply(2117, {"ctidTraderAccountId": 4242, "symbol": out})
            if t == 2139:                        # expected margin: units × price ÷ the account's 1:500, in cents
                sid = p["symbolId"]; px = candles(CT_LIST[sid - 1], "1h")[-1][4]
                return reply(2140, {"ctidTraderAccountId": p.get("ctidTraderAccountId", 4242), "moneyDigits": 2, "margin": [{"volume": v, "buyMargin": round(v / 100 * px / 500 * 100), "sellMargin": round(v / 100 * px / 500 * 100)} for v in p.get("volume", [])]})
            if t == 2129: CT_LOG.append(("unsub", tuple(p.get("symbolId", [])))); return reply(2130, {})
            if t == 2127:
                reply(2128, {})
                for sid in (p.get("symbolId") or [1])[:40]:
                    last = candles(CT_LIST[sid - 1], "1h")[-1][4]; bid, ask = CT_PX.get(int(sid)) or (round(last * 1.01 * 1e5), round(last * 1.0101 * 1e5))
                    sh = round((opts.get("acctShift") or {}).get(int(p.get("ctidTraderAccountId", 4242)), 0) * 1e5); bid, ask = bid + sh, ask + sh
                    ws.send(json.dumps({"payloadType": 2131, "payload": {"ctidTraderAccountId": p.get("ctidTraderAccountId", 4242), "symbolId": sid, "bid": bid, "ask": ask}}))
                return
            # ---- trading (Trade page) ----
            if t in (2106, 2124, 2187, 2111, 2110, 2108, 2109, 2133): CT_TRADE["log"].append((t, dict(p)))
            S = ct_store(p.get("ctidTraderAccountId", 4242))
            if t == 2111 and str(p.get("positionId")) in S.get("reject", {}):     # cTrader answers the close with a rejected execution (the trade stays open)
                S["reject"].pop(str(p.get("positionId"))); return reply(2126, {"ctidTraderAccountId": p.get("ctidTraderAccountId"), "executionType": 7, "errorCode": "MARKET_CLOSED"})
            if t in (2111, 2108) and str(p.get("positionId", p.get("orderId"))) in S.get("fail", {}):
                code = S["fail"].pop(str(p.get("positionId", p.get("orderId"))))
                if code == "POSITION_NOT_FOUND": S["pos"] = [x for x in S["pos"] if x["positionId"] != int(p.get("positionId"))]     # the other guard closed it first
                return reply(2132, {"errorCode": code, "description": code})
            if t == 2106:
                sid = p["symbolId"]; px = candles(CT_LIST[sid - 1], "1h")[-1][4]
                if p.get("orderType") == 1:
                    pid = 9000 + len(CT_TRADE["pos"]); pos = {"positionId": pid, "tradeData": {"symbolId": sid, "volume": p["volume"], "tradeSide": p["tradeSide"]}, "price": px, "positionStatus": 1}
                    buy = p["tradeSide"] in (1, "BUY")                 # like cTrader: a relative stop sits that far from the fill
                    if p.get("relativeStopLoss"): pos["stopLoss"] = round(px - p["relativeStopLoss"] / 1e5 if buy else px + p["relativeStopLoss"] / 1e5, 5)
                    if p.get("relativeTakeProfit"): pos["takeProfit"] = round(px + p["relativeTakeProfit"] / 1e5 if buy else px - p["relativeTakeProfit"] / 1e5, 5)
                    CT_TRADE["pos"].append(pos); return reply(2126, {"executionType": 3, "position": pos, "deal": {"executionPrice": px}})
                oid = 5000 + len(CT_TRADE["ord"]); o = {"orderId": oid, "tradeData": {"symbolId": sid, "volume": p["volume"], "tradeSide": p["tradeSide"]}, "orderType": p["orderType"], "limitPrice": p.get("limitPrice"), "stopPrice": p.get("stopPrice"), "stopLoss": p.get("stopLoss"), "takeProfit": p.get("takeProfit")}
                CT_TRADE["ord"].append(o); return reply(2126, {"executionType": 2, "order": o})
            if t == 2124: return reply(2125, {"ctidTraderAccountId": p["ctidTraderAccountId"], "position": S["pos"], "order": S["ord"]})
            if t == 2187: return reply(2188, {"ctidTraderAccountId": p["ctidTraderAccountId"], "moneyDigits": 2, "positionUnrealizedPnL": [{"positionId": x["positionId"], "grossUnrealizedPnL": ct_upl(S, x)[0], "netUnrealizedPnL": ct_upl(S, x)[1]} for x in S["pos"]]})
            if t == 2111:
                for x in S["pos"]:
                    if x["positionId"] == p["positionId"]:
                        sid = x["tradeData"]["symbolId"]; px = candles(CT_LIST[sid - 1], "1h")[-1][4]; now = int(time.time() * 1000); side = x["tradeData"]["tradeSide"]
                        S["deals"].append({"dealId": 700 + len(S["deals"]), "positionId": x["positionId"], "symbolId": sid, "volume": x["tradeData"]["volume"], "tradeSide": side, "executionPrice": x["price"], "executionTimestamp": now - 3600e3})
                        S["deals"].append({"dealId": 700 + len(S["deals"]), "positionId": x["positionId"], "symbolId": sid, "volume": x["tradeData"]["volume"], "tradeSide": 3 - side, "executionPrice": px * 1.002, "executionTimestamp": now,
                                                  "closePositionDetail": {"entryPrice": x["price"], "grossProfit": 4520, "swap": -30, "commission": -150, "balance": 1852034, "closedVolume": x["tradeData"]["volume"], "moneyDigits": 2}})
                if S is not CT_TRADE and not any(x["positionId"] == p["positionId"] for x in S["pos"]): return reply(2132, {"errorCode": "POSITION_NOT_FOUND", "description": "Position not found"})
                if S.get("follow"): S["balance"] = S.get("balance", 1852034) + sum(ct_upl(S, x)[1] for x in S["pos"] if x["positionId"] == p["positionId"])     # the close books its P&L
                S["pos"] = [x for x in S["pos"] if x["positionId"] != p["positionId"]]; return reply(2126, {"executionType": 3, "deal": {"executionPrice": 1}})
            if t == 2109:
                for x in CT_TRADE["ord"]:
                    if x["orderId"] == p["orderId"]:
                        for k in ("limitPrice", "stopPrice", "volume"):
                            if k in p: (x["tradeData"] if k == "volume" else x)[k] = p[k]
                        x["stopLoss"] = p.get("stopLoss"); x["takeProfit"] = p.get("takeProfit")      # like cTrader: a level left out is removed
                return reply(2126, {"executionType": 4})
            if t == 2133: return reply(2134, {"ctidTraderAccountId": p["ctidTraderAccountId"], "deal": [d for d in S["deals"] if p["fromTimestamp"] <= d["executionTimestamp"] <= p["toTimestamp"]], "hasMore": False})
            if t == 2110:
                for x in CT_TRADE["pos"]:
                    if x["positionId"] == p["positionId"]: x["stopLoss"] = p.get("stopLoss"); x["takeProfit"] = p.get("takeProfit")
                return reply(2126, {"executionType": 4})
            if t == 2108:
                S["ord"] = [x for x in S["ord"] if x["orderId"] != p["orderId"]]; return reply(2126, {"executionType": 5})
            reply(2142, {"errorCode": "UNSUPPORTED", "description": f"mock has no {t}"})
        ws.on_message(on)
    return handler

EN = {"tradeSide": {1: "BUY", 2: "SELL"}, "orderType": {1: "MARKET", 2: "LIMIT", 3: "STOP", 4: "STOP_LOSS_TAKE_PROFIT", 6: "STOP_LIMIT"},
      "executionType": {2: "ORDER_ACCEPTED", 3: "ORDER_FILLED", 4: "ORDER_REPLACED", 5: "ORDER_CANCELLED", 7: "ORDER_REJECTED"}}
def names(o):                           # like the real JSON feed: enums by name, ids and volumes as strings
    if isinstance(o, list): return [names(v) for v in o]
    if not isinstance(o, dict): return o
    out = {}
    for k, v in o.items():
        if k in EN and v in EN[k]: out[k] = EN[k][v]
        elif k in ("symbolId", "positionId", "orderId", "volume") and isinstance(v, int) and not isinstance(v, bool): out[k] = str(v)
        else: out[k] = names(v)
    return out
# ---------------- mock MEXC (futures contract API + spot v3 + futures WebSocket) ----------------
MX_SPOT_SKIP = {"C001USDT", "C002USDT", "HYPEUSDT"}     # a few coins MEXC lists as futures only
MX_LOG = []
MXF_STEP = {"Min1": "1m", "Min5": "5m", "Min15": "15m", "Min30": "30m", "Min60": "1h", "Hour4": "4h", "Day1": "1d", "Week1": "1w"}
MXS_STEP = {"1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m", "60m": "1h", "4h": "4h", "1d": "1d", "1W": "1w"}
def mx_ok(d): return {"success": True, "code": 0, "data": d}
# MEXC's own TradFi perps (type 2 / "tradfi" plate) — the crypto scan must skip these
MX_TF = {"XAU_USDT": ("Commodities", 1), "SILVER_USDT": ("Commodities", 1), "COPPER_USDT": ("Commodities", 1), "USOIL_USDT": ("OIL", 2), "UKOIL_USDT": ("OIL", 2),
         "NAS100_USDT": ("stockindex", 2), "SPX500_USDT": ("stockindex", 2), "US30_USDT": ("stockindex", 2), "JP225_USDT": ("stockindex", 2),
         "EUR_USDT": ("Forex", 1), "GBP_USDT": ("Forex", 1), "JPY_USDT": ("Forex", 1), "AUD_USDT": ("Forex", 1),
         "AAPLSTOCK_USDT": ("Stock", 2), "NVIDIA_USDT": ("Stock", 2), "TESLA_USDT": ("Stock", 2), "SPY_USDT": ("Stock", 2)}
MX_TF_NAME = {"AAPLSTOCK_USDT": "AAPL_USDT", "NVIDIA_USDT": "NVDA_USDT", "TESLA_USDT": "TSLA_USDT"}
MX_RL = {"tokens": 6.0, "at": time.time(), "hits": 0, "served": 0, "on": True}
MX_WIN = {"start": 0.0, "n": 0}
def mx_limited():                       # like MEXC's contract API (measured): 20 requests per 2-second window
    now = time.time()
    if not MX_RL["on"]: return False
    if now - MX_WIN["start"] >= 2.0: MX_WIN["start"] = now; MX_WIN["n"] = 0
    if MX_WIN["n"] >= 20: MX_RL["hits"] += 1; return True
    MX_WIN["n"] += 1; MX_RL["served"] += 1; return False
def mx_px(base):
    if base == "JPY": return 0.0064
    if base == "EUR": return 1.12
    return None
def mexc(url):
    u = urlparse(url); q = {k: v[0] for k, v in parse_qs(u.query).items()}; p = u.path; MX_LOG.append(p)
    if "contract.mexc.com" in u.netloc or "/proxy/mexc-fut" in p:
        if p.endswith("/contract/ping"): return mx_ok(int(time.time() * 1000))
        if mx_limited(): return {"success": False, "code": 510, "message": "Requests are too frequent, please try again later"}
        if p.endswith("/contract/detail"):
            return mx_ok([{"symbol": s[:-4] + "_USDT", "baseCoin": s[:-4], "quoteCoin": "USDT", "settleCoin": "USDT", "state": 0, "futureType": 1, "contractSize": 0.01} for s in COINS] +
                         [{"symbol": "OLD_USDT", "baseCoin": "OLD", "quoteCoin": "USDT", "settleCoin": "USDT", "state": 4, "futureType": 1}] +
                         [{"symbol": k, "baseCoin": k.split("_")[0], "quoteCoin": "USDT", "settleCoin": "USDT", "state": 0, "futureType": 1, "type": t,
                           "conceptPlate": ["mc-trade-zone-tradfi", "mc-trade-zone-" + pl], "displayNameEn": MX_TF_NAME.get(k, k) + " PERPETUAL"} for k, (pl, t) in MX_TF.items()])
        if p.endswith("/contract/ticker"):
            syms = [q["symbol"]] if "symbol" in q else [s[:-4] + "_USDT" for s in COINS] + list(MX_TF)
            out = []
            for s in syms:
                last, chg, qv = ticker(s.split("_")[0])
                out.append({"symbol": s, "lastPrice": last, "riseFallRate": round(chg / 100, 5), "amount24": qv, "fundingRate": 0.0007 if s == "ZRO_USDT" else 0.0001, "holdVol": 1000000})
            return mx_ok(out[0] if "symbol" in q else out)
        if "/contract/kline/" in p:
            base = p.rsplit("/", 1)[1].split("_")[0]; iv = MXF_STEP[q["interval"]]
            st, en = int(q["start"]) * 1000, int(q["end"]) * 1000
            cs = [x for x in candles(base, iv) if st <= x[0] <= en][:2000]
            return mx_ok({"time": [x[0] // 1000 for x in cs], "open": [x[1] for x in cs], "high": [x[2] for x in cs], "low": [x[3] for x in cs],
                          "close": [x[4] for x in cs], "vol": [x[5] / max(x[4], 1e-9) for x in cs], "amount": [x[5] for x in cs]})
        if p.endswith("/funding_rate/history"): return mx_ok({"pageSize": 21, "totalCount": 21, "resultList": [{"symbol": q.get("symbol"), "fundingRate": 0.0001} for _ in range(21)]})
        return {"success": False, "code": 404, "message": "mock: no " + p}
    # spot v3 (Binance-style)
    spot = [s for s in COINS if s not in MX_SPOT_SKIP]
    if p.endswith("/ping"): return {}
    if p.endswith("/ticker/24hr"):
        def one(s):
            last, chg, qv = ticker(s[:-4]); op = last / (1 + chg / 100)
            return {"symbol": s, "lastPrice": str(last), "openPrice": str(op), "priceChangePercent": f"{chg / 100:.5f}", "quoteVolume": str(qv)}
        return one(q["symbol"]) if "symbol" in q else [one(s) for s in spot]
    if p.endswith("/ticker/price"): return [{"symbol": s, "price": str(ticker(s[:-4])[0])} for s in spot]
    if p.endswith("/klines"):
        if q["symbol"] not in spot: return []
        rows = kline_rows(q["symbol"][:-4], MXS_STEP[q["interval"]], min(1000, int(q.get("limit", 500))), int(q["startTime"]) if "startTime" in q else None, int(q["endTime"]) if "endTime" in q else None)
        return [r[:8] for r in rows]
    return {}
async def route_mexc(route):
    await route.fulfill(status=200, content_type="application/json", body=json.dumps(mexc(route.request.url)), headers={"access-control-allow-origin": "*"})
async def setup_mexc(ctx):
    for pat in ["**/contract.mexc.com/**", "**/api.mexc.com/**", "**/proxy/mexc-*/**"]: await ctx.route(pat, route_mexc)
MXWS_LOG = []
def mx_ws_handler(ws):
    """Fake wss://contract.mexc.com/edge: acks subscriptions, then pushes one ticker batch and two BTC kline updates (second one opens a new candle)."""
    def on(msg):
        m = json.loads(msg); MXWS_LOG.append(m); meth = m.get("method")
        if meth == "ping": return ws.send(json.dumps({"channel": "pong", "data": int(time.time() * 1000)}))
        if meth == "sub.tickers":
            ws.send(json.dumps({"channel": "rs.sub.tickers", "data": "success"}))
            ws.send(json.dumps({"channel": "push.tickers", "data": [{"symbol": "BTC_USDT", "lastPrice": 77777.7, "riseFallRate": 0.0321, "amount24": 9.9e9, "fundingRate": 0.0002}, {"symbol": "XRP_USDT", "lastPrice": 1.2345, "riseFallRate": 0.0432, "amount24": 5.5e9, "fundingRate": 0.0003}, {"symbol": "XAU_USDT", "lastPrice": 4321.5, "riseFallRate": 0.01, "amount24": 3e8}]}))
        if meth == "sub.kline" and m.get("param", {}).get("symbol") == "BTC_USDT":
            iv = m["param"]["interval"]; step = STEP[MXF_STEP[iv]] // 1000; t0 = (int(time.time()) // step) * step
            ws.send(json.dumps({"channel": "push.kline", "symbol": "BTC_USDT", "data": {"symbol": "BTC_USDT", "interval": iv, "t": t0, "o": 77000, "h": 77900, "l": 76900, "c": 77777.7}}))
            ws.send(json.dumps({"channel": "push.kline", "symbol": "BTC_USDT", "data": {"symbol": "BTC_USDT", "interval": iv, "t": t0 + step, "o": 77777.7, "h": 77800, "l": 77700, "c": 77750}}))
    ws.on_message(on)

# ---------------- calendar feeds, Telegram ----------------
def ff_sample():
    import datetime as dt
    now = time.time(); base = int(now // 3600) * 3600
    def iso(ts): return dt.datetime.fromtimestamp(ts, dt.timezone(dt.timedelta(hours=-4))).isoformat()
    ev = [("Core CPI m/m", "USD", "High", 600, "0.2%", "0.3%"), ("CPI y/y", "USD", "High", 600, "3.6%", "3.4%"), ("Unemployment Claims", "USD", "Medium", 2 * 86400, "230K", "226K"),
          ("Fed Chair Powell Speaks", "USD", "High", 3 * 3600, "", ""), ("FOMC Statement", "USD", "High", 86400 + 7200, "", ""), ("10-y Bond Auction", "USD", "Low", 5 * 3600, "", "4.11|2.5"),
          ("ECB Main Refinancing Rate", "EUR", "High", 30 * 3600, "2.15%", "2.15%"), ("German ZEW Economic Sentiment", "EUR", "Medium", -5 * 3600, "39.5", "37.3"),
          ("BOJ Gov Ueda Speaks", "JPY", "Medium", 20 * 3600, "", ""), ("Bank Holiday", "USD", "Holiday", -3 * 3600, "", ""), ("Employment Change", "AUD", "High", 44 * 3600, "20.0K", "39.5K"),
          ("Retail Sales m/m", "USD", "High", 3 * 86400, "0.4%", "0.6%"), ("Pending Home Sales m/m", "USD", "Medium", 4 * 86400, "0.1%", "-0.4%")]
    return [{"title": t, "country": c, "date": iso((int(now // 60) * 60 + 600 if t == "Core CPI m/m" else base + off)), "impact": imp, "forecast": f, "previous": pv} for t, c, imp, off, f, pv in ev]
EARN_ROWS = {"NFLX": ("Netflix, Inc.", "time-after-hours", 520e9, "$6.88"), "TSLA": ("Tesla, Inc.", "time-after-hours", 1.3e12, "$0.55"), "JPM": ("JPMorgan Chase & Co.", "time-pre-market", 820e9, "$5.10"),
             "ASML": ("ASML Holding N.V.", "time-pre-market", 682e9, "$12.47"), "PEP": ("PepsiCo, Inc.", "time-pre-market", 205e9, "$2.30"), "XYZ": ("Small Co", "time-not-supplied", 12e9, "$0.10")}
TG_LOG = []; FF_HITS = {"n": 0}; EARN_HITS = []
async def route_extra(route):
    u = route.request.url; p = urlparse(u)
    if p.path == "/proxy/ff":
        FF_HITS["n"] += 1; return await route.fulfill(status=200, content_type="application/json", body=json.dumps(ff_sample()))
    if p.path == "/proxy/earnings":
        d = parse_qs(p.query).get("date", [""])[0]; EARN_HITS.append(d)
        import datetime as dt
        wd = dt.date.fromisoformat(d).weekday(); keys = list(EARN_ROWS)
        rows = [{"symbol": k, "name": EARN_ROWS[k][0], "time": EARN_ROWS[k][1], "marketCap": "${:,.0f}".format(EARN_ROWS[k][2]), "epsForecast": EARN_ROWS[k][3], "noOfEsts": "5"} for k in keys if hash(k + d) % 3 == 0 or (k == "TSLA" and wd == 2)]
        return await route.fulfill(status=200, content_type="application/json", body=json.dumps({"data": {"asOf": d, "rows": rows}}))
    if "api.telegram.org" in u:
        if u.endswith("/getUpdates"): return await route.fulfill(status=200, content_type="application/json", headers={"Access-Control-Allow-Origin": "*"}, body=json.dumps({"ok": True, "result": [{"update_id": 1, "message": {"message_id": 1, "chat": {"id": 987654321, "first_name": "Jas", "type": "private"}, "text": "hi"}}]}))
        if u.endswith("/sendMessage"):
            if route.request.method == "OPTIONS": return await route.fulfill(status=204, headers={"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type", "Access-Control-Allow-Methods": "POST"})
            TG_LOG.append(json.loads(route.request.post_data or "{}")); return await route.fulfill(status=200, content_type="application/json", headers={"Access-Control-Allow-Origin": "*"}, body=json.dumps({"ok": True, "result": {"message_id": len(TG_LOG)}}))
    return await route.fulfill(status=404, body="")
async def setup_extra(ctx):
    for pat in ["**/proxy/ff*", "**/proxy/earnings*", "**/api.telegram.org/**"]: await ctx.route(pat, route_extra)

# ---------------- fundamentals page: Treasury yield curves, CFTC positioning, FRED, news RSS ----------------
FUND_HITS = []; FUND_SRV = {"key": False, "rates": True}     # key: the relay has its own FRED key (Vercel env / ~/.finder-fred-key)
def ust_csv(real, year):
    import datetime as dt
    hdr = ['Date', '"5 YR"', '"7 YR"', '"10 YR"', '"20 YR"', '"30 YR"'] if real else ['Date', '"1 Mo"', '"1.5 Month"', '"2 Mo"', '"3 Mo"', '"4 Mo"', '"6 Mo"', '"1 Yr"', '"2 Yr"', '"3 Yr"', '"5 Yr"', '"7 Yr"', '"10 Yr"', '"20 Yr"', '"30 Yr"']
    base = [1.42, 1.55, 1.78, 2.05, 2.21] if real else [4.02, 4.0, 3.98, 3.95, 3.9, 3.82, 3.66, 3.52, 3.5, 3.6, 3.82, 4.07, 4.58, 4.65]
    out, d, i = [",".join(hdr)], dt.date.today(), 0
    while len(out) < 45:
        d -= dt.timedelta(days=1)
        if d.weekday() >= 5 or d.year != int(year): continue
        drift = i * 0.004; out.append(",".join([d.strftime("%m/%d/%Y")] + [f"{b + drift:.2f}" for b in base])); i += 1
    return "\n".join(out)
def cot_json():
    import datetime as dt
    codes = {"076651": (-14, 2), "112741": (-22, -1), "002602": (-9, -3), "083731": (35, 4), "088691": (62, 3), "084691": (40, 1), "067651": (12, -6), "085692": (8, 2), "209742": (18, -4), "13874A": (-5, 1), "098662": (10, -2), "099741": (24, 2), "096742": (-8, -3), "097741": (-14, 5), "232741": (-20, 1), "090741": (-30, -2), "092741": (-25, 0), "133741": (-12, 4)}
    rows, d = [], dt.date.today() - dt.timedelta(days=(dt.date.today().weekday() - 1) % 7 + 3)
    for code, (net, chg) in codes.items():
        for w in range(52):
            n = net - chg * (1 if w else 0) - w * 0.4 * (1 if net > 0 else -1); oi = 500000
            lo = int(oi * (0.4 + n / 200)); sh = int(oi * 0.4)
            rows.append({"cftc_contract_market_code": code, "report_date_as_yyyy_mm_dd": (d - dt.timedelta(weeks=w)).isoformat() + "T00:00:00.000", "open_interest_all": str(oi), "noncomm_positions_long_all": str(lo), "noncomm_positions_short_all": str(sh)})
    return rows
def cot_funds_json(kind):                         # hedge funds: leveraged funds (+ asset managers) for financials, managed money for commodities
    import datetime as dt
    codes = {"099741": (18, 3, 22), "097741": (-25, -2, 10), "209742": (6, -1, 30)} if kind == "tff" else {"088691": (45, 2, None), "067651": (-5, -1, None)}
    rows, d = [], dt.date.today() - dt.timedelta(days=(dt.date.today().weekday() - 1) % 7 + 3)
    for code, (net, chg, am) in codes.items():
        for w in range(52):
            n = net - chg * (1 if w else 0) - w * 0.3 * (1 if net > 0 else -1); oi = 400000; lo = int(oi * (0.3 + n / 200)); sh = int(oi * 0.3)
            r = {"cftc_contract_market_code": code, "report_date_as_yyyy_mm_dd": (d - dt.timedelta(weeks=w)).isoformat() + "T00:00:00.000", "open_interest_all": str(oi)}
            if kind == "tff": r.update({"lev_money_positions_long": str(lo), "lev_money_positions_short": str(sh), "asset_mgr_positions_long": str(int(oi * (0.2 + am / 200))), "asset_mgr_positions_short": str(int(oi * 0.2))})
            else: r.update({"m_money_positions_long_all": str(lo), "m_money_positions_short_all": str(sh)})
            rows.append(r)
    return rows
def fred_json(sid):
    import datetime as dt
    vals = {"DFEDTARU": [(0, 3.75), (40, 4.0), (120, 4.25)], "ECBDFR": [(0, 2.0), (130, 2.25)], "CPIAUCSL": None, "UNRATE": [(0, 4.4)], "T10YIE": [(0, 2.31)], "BAMLH0A0HYM2": [(0, 3.12), (1, 3.18)], "VIXCLS": [(0, 16.4), (1, 17.2)], "VXNCLS": [(0, 21.6), (1, 22.4)],
            "GVZCLS": [(0, 31.5), (1, 29.8), (40, 22.0), (200, 17.0)], "OVXCLS": [(0, 34.0), (1, 35.1), (300, 40.0)], "DTWEXBGS": [(0, 121.4), (1, 121.1), (5, 120.2), (60, 123.0)],
            "WALCL": [(0, 6612000), (21, 6590000)], "WTREGEN": [(0, 812000), (21, 905000)], "RRPONTSYD": [(0, 18.5), (25, 42.0)], "DFF": [(0, 3.62), (40, 3.87), (120, 4.12)]}
    obs, today = [], dt.date.today()
    if sid == "CPIAUCSL":
        for m in range(16): obs.append({"date": (today.replace(day=1) - dt.timedelta(days=31 * (m + 1))).replace(day=1).isoformat(), "value": f"{320 - m * 0.75:.3f}"})
    elif sid == "PAYEMS":                          # payrolls in thousands: +150K a month
        for m in range(16): obs.append({"date": (today.replace(day=1) - dt.timedelta(days=31 * (m + 1))).replace(day=1).isoformat(), "value": f"{159500 - m * 150}"})
    elif sid == "ICSA":                            # weekly claims, dated the Saturday each week ends
        sat = today - dt.timedelta(days=(today.weekday() - 5) % 7 or 7)
        for w in range(10): obs.append({"date": (sat - dt.timedelta(weeks=w)).isoformat(), "value": f"{221000 + w * 3000}"})
    else:
        steps = vals.get(sid, [(0, 3.5), (150, 3.75)])
        monthly = sid.startswith("IRSTCI")
        for i in range(60 if not monthly else 18):
            day = today - dt.timedelta(days=(i * 30 if monthly else i))
            v = [x for k, x in steps if i * (30 if monthly else 1) >= k][-1]
            obs.append({"date": day.isoformat(), "value": f"{v}"})
    return {"observations": obs}
def bis_csv():                                    # SDMX-CSV the way BIS can label it: "CODE:Label" headers and "CODE: Label" values
    import datetime as dt
    steps = {"GB": [(0, 4.0), (60, 4.25)], "JP": [(0, 0.75), (100, 0.5)], "AU": [(0, 3.6)], "CA": [(0, 2.25), (300, 2.5)], "CH": [(0, 0.0)], "NZ": [(0, 2.5), (30, 3.0)]}
    names = {"GB": "United Kingdom", "JP": "Japan", "AU": "Australia", "CA": "Canada", "CH": "Switzerland", "NZ": "New Zealand"}
    out, today = ["DATAFLOW:Dataflow,FREQ:Frequency,REF_AREA:Reference area,TIME_PERIOD:Time period or range,OBS_VALUE:Observation Value"], dt.date.today() - dt.timedelta(days=3)
    for a, st in steps.items():
        for i in range(400, -1, -1):
            v = [x for k, x in st if i >= k][-1]
            out.append(f'BIS:WS_CBPOL(1.0): Central bank policy rates,D: Daily,"{a}: {names[a]}",{(today - dt.timedelta(days=i)).isoformat()},{v}')
    return "\n".join(out)
def ecb_csv():                                    # ECB csvdata: euro-area AAA curve, 2Y and 10Y, business days
    import datetime as dt
    out, d, i = ["KEY,FREQ,REF_AREA,CURRENCY,PROVIDER_FM,INSTRUMENT_FM,PROVIDER_FM_ID,DATA_TYPE_FM,TIME_PERIOD,OBS_VALUE,OBS_STATUS,OBS_CONF"], dt.date.today(), 0
    while i < 50:
        d -= dt.timedelta(days=1)
        if d.weekday() >= 5: continue
        for k, b in (("SR_2Y", 2.05 - i * 0.002), ("SR_10Y", 2.62 - i * 0.001)):
            out.append(f"YC.B.U2.EUR.4F.G_N_A.SV_C_YM.{k},B,U2,EUR,4F,G_N_A,SV_C_YM,{k},{d.isoformat()},{b:.6f},A,F")
        i += 1
    return "\n".join(out)
def jgb_csv(full):                               # Ministry of Finance: a title line, then Date,1Y,…,40Y; this month only unless full
    import datetime as dt
    out, d, i, today = ["Interest Rate", "Date,1Y,2Y,3Y,4Y,5Y,6Y,7Y,8Y,9Y,10Y,15Y,20Y,25Y,30Y,40Y"], dt.date.today(), 0, dt.date.today()
    rows = []
    while i < 160:
        d -= dt.timedelta(days=1)
        if d.weekday() >= 5: continue
        if full or (d.year, d.month) == (today.year, today.month):
            y2, y10 = 0.95 - i * 0.003, 1.75 - i * 0.005
            rows.append(f"{d.year}/{d.month}/{d.day},0.7,{y2:.3f},1.0,1.1,1.2,1.3,1.4,1.5,1.6,{y10:.3f},2.2,2.6,2.9,3.1,3.3")
        i += 1
    return "\n".join(out + rows[::-1])
def rss_xml(name):
    import email.utils
    now = time.time(); t = ["Fed's Waller says another cut is appropriate if jobs keep cooling", "Gold climbs as Treasury yields slip", "Nasdaq futures edge higher ahead of Netflix earnings",
         "Oil falls as OPEC+ keeps its output plan", "Bitcoin ETFs take in $412M", "Yen firms as BoJ's Ueda keeps an October hike on the table"]
    items = "".join(f"<item><title>{name}: {x}</title><link>https://example.com/{name}/{i}</link><pubDate>{email.utils.formatdate(now - i * 900 - len(name) * 60)}</pubDate></item>" for i, x in enumerate(t))
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>{name}</title>{items}</channel></rss>'
async def route_fund(route):
    u = route.request.url; p = urlparse(u); FUND_HITS.append(p.path + "?" + p.query)
    if p.path.startswith("/proxy/ust/"):
        _, _, _, typ, year = p.path.split("/")
        return await route.fulfill(status=200, content_type="text/csv", body=ust_csv("real" in typ, year))
    if p.path == "/proxy/cot": return await route.fulfill(status=200, content_type="application/json", body=json.dumps(cot_json()))
    if p.path in ("/proxy/cot-tff", "/proxy/cot-dis"):
        if "$select" in p.query and not FUND_SRV.get("cotsel", True): return await route.fulfill(status=400, content_type="application/json", body=json.dumps({"code": "query.soql.no-such-column", "message": "No such column"}))
        rows = cot_funds_json("tff" if p.path.endswith("tff") else "dis")
        if "$select" not in p.query: rows = sorted(rows, key=lambda r: r["report_date_as_yyyy_mm_dd"], reverse=True)[:int(parse_qs(p.query).get("$limit", ["999"])[0])]   # all columns, newest rows only
        return await route.fulfill(status=200, content_type="application/json", body=json.dumps(rows))
    if p.path.startswith("/proxy/fred/"):
        q = parse_qs(p.query)
        if not q.get("api_key", [""])[0] and not FUND_SRV["key"]: return await route.fulfill(status=400, content_type="application/json", body=json.dumps({"error_message": "no api_key: add FRED_API_KEY in Vercel or paste a key in the app"}))
        if q.get("api_key", [""])[0].startswith("bad"): return await route.fulfill(status=400, content_type="application/json", body=json.dumps({"error_code": 400, "error_message": "Bad Request.  The value for variable api_key is not registered."}))
        return await route.fulfill(status=200, content_type="application/json", body=json.dumps(fred_json(q.get("series_id", [""])[0])))
    if p.path.startswith("/proxy/rss/"): return await route.fulfill(status=200, content_type="application/xml", body=rss_xml(p.path.split("/")[-1]))
    if p.path == "/proxy/eia":                     # EIA v2 seriesid: weekly stocks, last week a 3.1M-barrel crude draw and a 45 Bcf gas build
        import datetime as dt
        q = parse_qs(p.query); sid = q.get("series", [""])[0]
        if not q.get("api_key", [""])[0] and not FUND_SRV.get("eiakey"): return await route.fulfill(status=400, content_type="application/json", body=json.dumps({"error": "no api_key: add EIA_API_KEY in Vercel or paste a key in the app"}))
        base = {"PET.WCESTUS1.W": (421500, 424600, 430000), "PET.WGTSTUS1.W": (209800, 210900, 214000), "PET.WDISTUS1.W": (118200, 117500, 125000),
                "PET.W_EPC0_SAX_YCUOK_MBBL.W": (22100, 22900, 33000), "NG.NW2_EPG0_SWO_R48_BCF.W": (3800, 3755, 3700)}.get(sid)
        if not base: return await route.fulfill(status=400, content_type="application/json", body=json.dumps({"error": "series not allowed"}))
        fri = dt.date.today() - dt.timedelta(days=(dt.date.today().weekday() - 4) % 7 or 7)
        data = [{"period": (fri - dt.timedelta(weeks=w)).isoformat(), "value": base[0] if w == 0 else base[1] if w == 1 else base[2], "units": "MBBL"} for w in range(320)]
        return await route.fulfill(status=200, content_type="application/json", body=json.dumps({"response": {"data": data}}))
    if p.path.startswith("/proxy/rates/"):
        src = p.path.split("/")[-1]
        if not FUND_SRV["rates"]: return await route.fulfill(status=502, content_type="text/csv", body="couldn't reach the source")
        body = {"bis": bis_csv, "ecb": ecb_csv, "jgb": lambda: jgb_csv(False), "jgb-all": lambda: jgb_csv(True)}.get(src)
        return await route.fulfill(status=200 if body else 400, content_type="text/csv", body=body() if body else "unknown source")
    return await route.fulfill(status=404, body="")
async def setup_fund(ctx):
    for pat in ["**/proxy/ust/**", "**/proxy/cot*", "**/proxy/fred/**", "**/proxy/rss/**", "**/proxy/rates/**", "**/proxy/eia*"]: await ctx.route(pat, route_fund)

# ---------------- fake shared-login keeper (/api/ct-keeper) ----------------
def keeper_state():
    return {"pass": "correct horse 42", "login": None, "gets": 0, "seeds": 0, "bads": [], "serve_stale": False, "fail503": False, "junk": False, "err403": None, "token_reqs": 0, "proxy401": False}
async def route_keeper(ctx, st):
    async def handle(route):
        r = route.request
        if r.method == "OPTIONS": return await route.fulfill(status=204, body="")
        if r.method != "POST": return await route.fulfill(status=405, body="")
        p = json.loads(r.post_data or "{}"); send = lambda code, obj: route.fulfill(status=code, content_type="application/json", body=json.dumps(obj))
        if st["fail503"]: return await send(503, {"error": "The shared login isn't set up yet: add the Upstash Redis store to this Vercel project and set FINDER_PASS."})
        if st["junk"]: return await route.fulfill(status=200, content_type="text/html", body="<html>not the keeper</html>")
        if st["proxy401"]: return await send(401, {"error": "Unauthorized"})       # a 401 from something in between (a proxy, the host's own protection), not the keeper
        tok = p.get("token") if not p.get("pass") else None          # a logged-in device shows its login token instead (api/journal.js)
        if tok:
            st["token_reqs"] += 1
            if p.get("action") == "forget": return await send(403, {"error": "Forgetting the shared login needs the passphrase."})
            if tok not in VALID_TOKENS: return await send(401, {"error": "Log in again."})
            if st["err403"]: return await send(403, {"error": st["err403"]})
        elif p.get("pass") != st["pass"]: return await send(403, {"error": st["err403"] or "That passphrase didn't work."})
        if p.get("action") == "seed":
            st["seeds"] += 1; st["login"] = {k: p.get(k) for k in ("clientId", "clientSecret", "accessToken", "refreshToken", "expAt", "scope")}; return await send(200, {"ok": True})
        if p.get("action") == "get":
            st["gets"] += 1
            if not st["login"]: return await send(404, {"error": "Nothing is shared yet."})
            if p.get("bad"):
                st["bads"].append(p["bad"]); st["serve_stale"] = False; st["login"]["accessToken"] = "tok-renewed"
            L = dict(st["login"]); L.pop("refreshToken", None)
            if st["serve_stale"]: L["accessToken"] = "stale"
            return await send(200, L)
        if p.get("action") == "forget": st["login"] = None; return await send(200, {"ok": True})
        return await send(400, {"error": "Unknown action."})
    await ctx.route("**/api/ct-keeper", handle)

# ---------------- fake login + journal store (/api/journal), shaped like api/journal.js ----------------
VALID_TOKENS = {"test-token"}                     # tokens the fake keeper also takes
def journal_state(rules_off=False):
    # rules_off: the journal's trading rules (pair risk, trades open, sessions) don't ask before orders, so a suite's order clicks don't depend on the hour it runs
    st = {"rules": {"pairRisk": 0, "maxOpen": 0, "sessions": [], "sitOut": True}, "_t": {"rules": 1}} if rules_off else {}
    return {"pass": "correct horse 42", "gen": 0, "tokens": set(), "store": {"settings": st, "trades": {}, "days": {}, "open": {}, "cancelled": []}, "pics": {}, "picdown": False,
            "puts": 0, "down": False, "reject": False, "calls": [], "bodies": [], "get_delay": 0, "put_delay": 0, "proxy401": False,
            "guard": {"rules": {}, "state": {}, "rev": 0, "beats": {}, "log": [], "redis": True}}
def _jmerge(cur, fields, now):
    rec = dict(cur or {}); ts = dict(rec.get("_t") or {}); inc = fields.get("_t") or {}
    for f, v in fields.items():
        if f == "_t": continue
        t = inc.get(f) or now
        if not (ts.get(f, 0) > t): rec[f] = v; ts[f] = t
    rec["_t"] = ts; return rec
async def route_journal(ctx, st):
    async def handle(route):
        r = route.request
        if r.method == "OPTIONS": return await route.fulfill(status=204, body="")
        if st["down"]: return await route.abort()
        if r.method != "POST": return await route.fulfill(status=405, body="")
        p = json.loads(r.post_data or "{}"); a = p.get("action"); st["calls"].append(a); now = int(time.time() * 1000)
        send = lambda code, obj: route.fulfill(status=code, content_type="application/json", body=json.dumps(obj))
        if st["proxy401"] and a != "login": return await send(401, {"error": "Unauthorized"})   # not the journal's own answer
        if a == "login":
            if p.get("pass") != st["pass"]: return await send(403, {"error": "That passphrase didn't work."})
            tok = "tok-j-%d-%d" % (st["gen"], len(st["tokens"]) + 1); st["tokens"].add(tok); VALID_TOKENS.add(tok)
            return await send(200, {"token": tok, "exp": now + 30 * 864 * 10**5})
        tk = p.get("token") or ""
        ok = not st["reject"] and ((tk == "test-token" and st["gen"] == 0) or (tk in st["tokens"] and tk.startswith("tok-j-%d-" % st["gen"])))
        if not ok: return await send(401, {"error": "Log in again."})
        S = st["store"]
        if a == "check":
            if st.get("renew"):                       # like the server with fewer than 7 days left: a fresh 30-day token
                tok = "tok-j-%d-%d" % (st["gen"], len(st["tokens"]) + 1); st["tokens"].add(tok); VALID_TOKENS.add(tok)
                return await send(200, {"ok": True, "token": tok, "exp": now + 30 * 864 * 10**5})
            return await send(200, {"ok": True, "exp": now + 20 * 864 * 10**5})
        if a == "logoutAll":
            st["gen"] += 1; VALID_TOKENS.discard("test-token"); [VALID_TOKENS.discard(t) for t in st["tokens"]]; return await send(200, {"ok": True})
        if a == "get":
            if st["get_delay"]: await asyncio.sleep(st["get_delay"])
            ms = set(p.get("months") or [])
            day_month = lambda k: time.strftime("%Y-%m", time.gmtime(int(k) * 86400))
            return await send(200, {"settings": S["settings"], "trades": {k: v for k, v in S["trades"].items() if v.get("month") in ms},
                                    "days": {k: v for k, v in S["days"].items() if day_month(k) in ms}, "open": S["open"], "cancelled": S["cancelled"]})
        if a in ("picPut", "picGet", "picDel"):               # pictures in the notes, like api/journal.js
            if st["picdown"]: return await route.abort()
            if a == "picPut":
                if not re.match(r"^[a-z0-9]{12,40}$", p.get("id") or "") or p.get("type") not in ("image/jpeg", "image/png", "image/webp") or len(p.get("data") or "") > 2 * 10**6: return await send(400, {"error": "That isn't a picture your journal can keep (JPEG, PNG or WebP, up to 1.5 MB)."})
                st["pics"][p["id"]] = {"type": p["type"], "data": p["data"]}; return await send(200, {"ok": True})
            if a == "picGet": return await (send(200, st["pics"][p["id"]]) if p.get("id") in st["pics"] else send(404, {"error": "This picture isn't in your journal."}))
            for i in p.get("ids") or []: st["pics"].pop(i, None)
            return await send(200, {"ok": True})
        G = st["guard"]
        if a == "renew": return await send(200, {"token": tk, "exp": now + 30 * 864 * 10**5})
        if a == "guardRev": return await send(200, {"rev": G["rev"]})
        if a == "guardGet": return await send(200, {"rules": G["rules"], "state": G["state"], "rev": G["rev"], "beats": G["beats"]})
        if a == "guardPut":
            G.setdefault("puts", []).append(json.loads(json.dumps(p.get("rules") or {})))
            for k, f in (p.get("rules") or {}).items():
                if f is None: G["rules"].pop(k, None)
                else: G["rules"][k] = _jmerge(G["rules"].get(k), f, now)
            G["rev"] += 1; return await send(200, {"ok": True, "rev": G["rev"]})
        if a == "guardState":
            for k, f in (p.get("state") or {}).items():
                r = G["rules"].get(k); of = ("%s:%s" % ("mx" if r.get("venue") == "mx" else r.get("acctId"), r.get("start"))) if isinstance(r, dict) else None
                f = _keep_state(G["state"].get(k), dict(f), of)      # like api/journal.js keepState (core guardKeepState)
                if isinstance(f.get("warned"), dict):                # like api/journal.js: both guards' heads-ups, the latest six
                    allw = {**((G["state"].get(k) or {}).get("warned") or {}), **f["warned"]}; f["warned"] = {x: allw[x] for x in sorted(allw)[-6:]}
                if isinstance(f.get("hits"), list):
                    have = {h.get("id"): h for h in (G["state"].get(k) or {}).get("hits") or []}
                    for h in f["hits"]: have.setdefault(h.get("id"), h)
                    f["hits"] = list(have.values())
                G["state"][k] = _jmerge(G["state"].get(k), f, now)
            if any(isinstance(f, dict) and "blocked" in f for f in (p.get("state") or {}).values()): G["rev"] += 1     # like api/journal.js: a block or an unblock moves the rev
            return await send(200, {"ok": True})
        if a == "guardBeat":
            if not G["redis"]: return await send(503, {"error": "The always-on guard needs Upstash Redis."})
            b = {"at": p.get("at") or now}
            if p.get("needsLogin"): b["needsLogin"] = True
            G["beats"][p.get("who")] = b; G["log"] = (G["log"] + [dict(l, by=p.get("who")) for l in (p.get("log") or [])])[-200:]
            return await send(200, {"ok": True})
        if a == "guardLog": return await send(200, {"log": [l for l in G["log"] if l.get("at", 0) > (p.get("since") or 0)]})
        if a == "put":
            if st["put_delay"]: await asyncio.sleep(st["put_delay"])
            st["puts"] += 1; st["bodies"].append(p)
            for k, f in (p.get("trades") or {}).items():
                if not f.get("month"): return await send(400, {"error": "A trade needs its month."})
                S["trades"][k] = _jmerge(S["trades"].get(k), f, now)
            for k, f in (p.get("days") or {}).items(): S["days"][k] = _jmerge(S["days"].get(k), f, now)
            if p.get("settings"): S["settings"] = _jmerge(S["settings"], p["settings"], now)
            for k, f in (p.get("open") or {}).items():
                if f is None: S["open"].pop(k, None)
                else: S["open"][k] = _jmerge(S["open"].get(k), f, now)
            S["cancelled"] += p.get("cancelled") or []
            return await send(200, {"ok": True})
        return await send(400, {"error": "Unknown action."})
    await ctx.route("**/api/journal", handle)

# Central bank reads: real statements and decision lists saved under tests/cb/<bank>/<path on the bank's site> (a path ending in / is <path>index).
# The app asks /proxy/cbpage?bank=<bank>&p=<path>. CB_SRV["swap"]["<bank>/<path>"] = another saved "<bank>/<path>" or raw text to serve instead;
# CB_SRV["status"]["<bank>/<path>"] = HTTP status to force; CB_HITS lists every "<bank>/<path>" asked for.
CB_DIR = os.path.join(APP, "tests", "cb"); CB_SRV = {"swap": {}, "status": {}}; CB_HITS = []
async def route_cb(route):
    u = urlparse(route.request.url); q = parse_qs(u.query); bank, p = q.get("bank", [""])[0], q.get("p", [""])[0]
    if u.path != "/proxy/cbpage" or not re.match(r"^[a-z]+$", bank) or not p: return await route.fulfill(status=400, body='{"error":"not allowed"}')
    key = bank + "/" + p; CB_HITS.append(key)
    if key in CB_SRV["status"]: return await route.fulfill(status=CB_SRV["status"][key], body="")
    sw = CB_SRV["swap"].get(key)
    if sw is not None and ("\n" in sw or "<" in sw): return await route.fulfill(status=200, content_type="text/plain; charset=utf-8", body=sw)
    rel = sw or key
    f = os.path.join(CB_DIR, rel + ("index" if rel.endswith("/") else ""))
    if not os.path.isfile(f): return await route.fulfill(status=404, body="")
    with open(f, "rb") as fh: return await route.fulfill(status=200, content_type="text/plain; charset=utf-8", body=fh.read())
async def setup_cb(ctx):
    await ctx.route("**/proxy/cbpage**", route_cb)
