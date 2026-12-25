import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
# The chart follows the account you trade on: with the trading account (Demo Broker, 777) at another broker than the price account (Pepperstone, 4242),
# a cTrader chart's candles, scroll-back and ticks come from the trading account; the scanner stays on the price account. The mock moves 777's prices by +0.5.
SHIFT = 0.5
OPTS = {"secret": "sec", "token": "tok", "live": True, "scope": "SCOPE_TRADE", "demo2": True, "acctShift": {777: SHIFT}}
errs = []
def check(name, ok, info=""):
    print(("   ok " if ok else "   FAIL ") + name + (f" · {info}" if info != "" else ""))
    if not ok: errs.append(name)

# a closed candle five back: the chart's close minus the price account's close at the same time (live ticks only move the forming one)
GAP = """async () => { const P = chVis()[0], t = P.t.at(-5), k = await ctKlines('CT:GBPUSD', P.tf, 30), j = k.t.indexOf(t);
  return [P.feed || 'd', j >= 0 ? +(P.c.at(-5) - k.c[j]).toFixed(5) : 'no candle at ' + t, P.c.length]; }"""

async def main():
    serve()
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); ctx = await b.new_context(viewport={"width": 1440, "height": 900}, color_scheme="dark")
        await setup(ctx); await setup_mexc(ctx); await setup_extra(ctx); await setup_fund(ctx)
        pg = await ctx.new_page(); perr = []; pg.on("pageerror", lambda e: perr.append(str(e)))
        await pg.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
        await pg.route_web_socket(re.compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), ct_handler(OPTS))
        await pg.goto("http://localhost:8765/")
        await pg.evaluate("() => { localStorage.clear(); localStorage.setItem('finder-ctrader', JSON.stringify({ clientId: 'cid', clientSecret: 'sec', accessToken: 'tok' })); }")
        await pg.reload(); await ready(pg)
        q = lambda js: pg.evaluate(js)
        async def wait(js, secs=30):
            for _ in range(secs * 4):
                if await q(js): return True
                await asyncio.sleep(0.25)
            return False

        await q("() => { window.__pick = CT.pick; CT.pick = () => null; }")     # part 1: prices pinned to Pepperstone, so the chart-level follow (the fallback) is what's tested
        await q("() => { ncClearToasts(); goPage('charts'); CH.layout = '1'; chApplyLayout(); chSetSym('CT:GBPUSD'); }")
        await wait("() => CT.state === 'ready' && chVis()[0].sym === 'CT:GBPUSD' && chVis()[0].t.length > 20", 60)
        await q("() => cttConnect().catch(e => window.__ce = e.message)")
        await wait("() => CTT.state === 'ready'", 30)
        print("   accounts: price", await q("() => [CT.acct.ctidTraderAccountId, CT.broker]"), "· trading", await q("() => [CTT.acct.ctidTraderAccountId, CTT.acct.brokerTitleShort, window.__ce || '']"))
        ok = await wait("() => { const P = chVis()[0]; return P.feed && P.feed[0] === 't' && P.msg.hidden && P.t.length > 20; }", 40)
        await asyncio.sleep(1.2)
        a = await q(GAP)
        check("FD_FOLLOW: the chart's candles come from the trading account", ok and a[0].startswith("t777:") and a[1] == SHIFT, a)
        lab = await q("() => [chFeed(CH.sym).s, chFeed(CH.sym).l, document.querySelector('#chSymPx .chsrcb')?.className || '', document.querySelector('#chSymPx .chsrcb')?.textContent || '']")
        check("FD_LABEL: the chip names the trading account's broker", "Demo Broker" in lab[0] and "chfollow" in lab[2] and "warn" not in lab[2] and "Pepperstone" in lab[1], lab)
        sk = await q("async () => { const P = chVis()[0], t = P.t.at(-5), k = await klines('CT:GBPUSD', P.tf, 50), d = await ctKlines('CT:GBPUSD', P.tf, 30); return +(k.c[k.t.indexOf(t)] - d.c[d.t.indexOf(t)]).toFixed(5); }")
        check("FD_SCANNER: the scanner's candles stay on the price account", sk == 0, sk)

        old = await q("async () => { const P = chVis()[0], k = await chOlderBars('CT:GBPUSD', P.tf, P.t[0], 20), d = await ctKlines('CT:GBPUSD', P.tf, 20, false, P.t[0] - 1); return [k.c.length, +(k.c.at(-1) - d.c.at(-1)).toFixed(4)]; }")
        check("FD_SCROLLBACK: older candles come from the trading account too", old[0] > 0 and abs(old[1] - SHIFT) < 1e-3, old)

        tk = await q("""() => { const P = chVis()[0], x = cttSym('CT:GBPUSD'), y = CT.symbols.GBPUSD, before = P.c.at(-1);
          chCtSpot(y, before - 0.3); const afterData = P.c.at(-1);
          chTtSpot(x, before + 0.001); const afterTrade = P.c.at(-1); return [+before.toFixed(5), +afterData.toFixed(5), +afterTrade.toFixed(5)]; }""")
        check("FD_TICKS: trading-account ticks paint the candle, price-account ticks don't", tk[1] == tk[0] and abs(tk[2] - tk[0] - 0.001) < 1e-6, tk)
        sub = await q("() => { const x = cttSym('CT:GBPUSD'); return !!(x && CTT.spots[x.symbolId]); }")
        check("FD_SUB: the chart's market is subscribed on the trading socket", sub)

        sh = await wait("() => Math.abs(dfShift('CT:GBPUSD') - 0.5) < 0.02", 15)
        lv = await q("() => { const r = { sym: 'CT:GBPUSD', lv: [{ id: 'o', p: 1.25, k: 0 }, { id: 'e+', p: 1.26, k: 1 }] }; return [+dfShift('CT:GBPUSD').toFixed(4), dfLv(r).map(l => +l.p.toFixed(4)), r.lv.map(l => l.p)]; }")
        check("FD_FORECAST: forecast levels move onto the trading account's prices", sh and abs(lv[1][0] - 1.25 - SHIFT) < 0.02 and lv[2] == [1.25, 1.26], lv)

        await q("() => { CH.cs = { ...(CH.cs || {}), feedFollow: false }; }")
        ok = await wait("() => chVis()[0].feed === 'd' && chVis()[0].msg.hidden", 40); await asyncio.sleep(1)
        a = await q(GAP)
        check("FD_SWITCH_OFF: Chart settings switch off → back on the price account", ok and a[1] == 0 and await q("() => !chFeed(CH.sym).cls && dfShift('CT:GBPUSD') === 0"), a)
        await q("() => { chChartSettings(); }"); await asyncio.sleep(0.3)
        await q("() => document.querySelectorAll('.chsgtab, [data-cstab]').forEach(t => /trad|feed|data/i.test(t.textContent) && 0)")
        has = await q("() => document.body.innerHTML.includes('All prices follow the account you trade on')")
        await q("() => { const d = document.querySelector('dialog[open]'); if (d) d.close(); CH.cs = { ...(CH.cs || {}), feedFollow: true }; }")
        check("FD_SETTING: Chart settings has the switch", has)

        ok = await wait("() => chVis()[0].feed && chVis()[0].feed[0] === 't' && chVis()[0].msg.hidden", 40)
        await q("() => { delete CTT.symbols.GBPUSD; }")
        ok2 = await wait("() => chVis()[0].feed && chVis()[0].feed[0] === 'm' && chVis()[0].msg.hidden", 40); await asyncio.sleep(1)
        a = await q(GAP)
        lab = await q("() => [chFeed(CH.sym).s, chFeed(CH.sym).cls || '', chFeed(CH.sym).l]")
        check("FD_MISSING: a market the trading broker lacks says so and shows the price account", ok and ok2 and a[1] == 0 and "not at Demo Broker" in lab[0] and "warn" in lab[1] and "doesn't have GBPUSD" in lab[2], [a, lab])
        y = await q("() => { const P = chVis()[0], b = P.c.at(-1); chCtSpot(CT.symbols.GBPUSD, b + 0.0007); return +(P.c.at(-1) - b).toFixed(5); }")
        check("FD_MISSING_TICKS: there the price account's ticks still paint", abs(y - 0.0007) < 1e-6, y)

        mem = await q("() => { TB.mem.set('CT:GBPUSD|' + chVis()[0].tf, { t: [1, 2], o: [1, 1], h: [1, 1], l: [1, 1], c: [1, 1], v: [0, 0], chk: Date.now() }); CTT.symbols.GBPUSD = cttSym('CT:EURUSD') && Object.values(CTT.byId).find(x => x.symbolName === 'GBPUSD'); const r = [chFeedKey('CT:GBPUSD'), !!tbMemFor('CT:GBPUSD', chVis()[0].tf)]; TB.mem.delete('CT:GBPUSD|' + chVis()[0].tf); return r; }")
        check("FD_TAB_MEMORY: a following chart doesn't take the price account's candles from tab memory", mem[0].startswith("t777:") and mem[1] is False, mem)
        al = await q("async () => { const tf = chVis()[0].tf, other = tf === '1h' ? '4h' : '1h'; delete CHA_K['CT:GBPUSD|' + other]; const k = await chaCandles('CT:GBPUSD', other), d = await ctKlines('CT:GBPUSD', other, 30), t = d.t.at(-3); return k ? +(k.c[k.t.indexOf(t)] - d.c.at(-3)).toFixed(5) : null; }")
        check("FD_ALERTS: chart alerts on a hidden timeframe read the trading account too", al == SHIFT, al)
        same = await q("() => { const a = CTT.acct; CTT.acct = CT.acct; const r = [chFollowAcct(), chFeedKey('CT:GBPUSD'), chFeed('CT:GBPUSD').s]; CTT.acct = a; return r; }")
        check("FD_SAME_ACCOUNT: trading on the price account changes nothing", same[0] is False and same[1] == "d" and "· cTrader" in same[2], same)
        crypto = await q("() => [chFeedKey('BTCUSDT'), chFeed('BTCUSDT').cls || '']")
        check("FD_CRYPTO: exchange markets are untouched", crypto == ["d", ""], crypto)

        # part 2: all prices follow: the price connection itself opens the trading account
        await q("() => macroScan(true)"); await wait("() => !MACRO.running && MACRO.by['CT:GBPUSD'] && MACRO.by['CT:GBPUSD'].price", 90)
        T = await q("async () => { const k = await ctKlines('CT:GBPUSD', '1h', 10), P = chVis()[0], c = await ctKlines('CT:GBPUSD', P.tf, 10); return [k.t.at(-3), k.c.at(-3), c.t.at(-3), c.c.at(-3)]; }")
        p0 = await q("() => chQuote('CT:GBPUSD').price")
        await q("() => { CHW = [...new Set([...CHW, 'CT:XAUUSD.raw', 'CT:ZZZ1'])]; chSaveWL(); CT.pick = window.__pick; CT.swAt = 0; }")
        ok = await wait("() => CT.state === 'ready' && String(CT.acct.ctidTraderAccountId) === '777'", 30)
        own = await q("() => [String(ctCfg().accountId), CT.broker, String(CTT.acct.ctidTraderAccountId)]")
        check("FD_ALL_SWITCH: prices reopen on the account you trade on; the settings keep their own account", ok and own == ["4242", "Demo Broker", "777"], own)
        k1 = await q(f"async () => {{ const k = await ctKlines('CT:GBPUSD', '1h', 10), i = k.t.indexOf({T[0]}); return i < 0 ? null : +(k.c[i] - {T[1]}).toFixed(5); }}")
        check("FD_ALL_SCANNER: the scanner's candles come from the trading account", k1 == SHIFT, k1)
        okw = await wait("() => !MACRO.running && MACRO.by['CT:GBPUSD'] && chQuote('CT:GBPUSD')", 90); await asyncio.sleep(1)
        p1 = await q("() => chQuote('CT:GBPUSD').price")
        check("FD_ALL_WATCHLIST: watchlist and board prices come from the trading account", okw and abs(p1 - p0 - SHIFT) < 0.02, [p0, p1])
        okc = await wait("() => chVis()[0].feed === 'd' && chVis()[0].msg.hidden && chVis()[0].t.length > 20", 40)
        cc = await q(f"() => {{ const P = chVis()[0], i = P.t.indexOf({T[2]}); return [P.tf, i < 0 ? 'no candle' : +(P.c[i] - {T[3]}).toFixed(5), chFollowAcct(), chFeed(CH.sym).s, chFeed(CH.sym).cls || '']; }}")
        check("FD_ALL_CHART: the chart reads the same account directly", okc and cc[1] == SHIFT and cc[2] is False and cc[3] == "Demo Broker · cTrader" and cc[4] == "", cc)
        rn = await q("() => [CHW.includes('CT:XAUUSD'), CHW.includes('CT:XAUUSD.raw'), CHW.includes('CT:ZZZ1')]")
        check("FD_ALL_RENAME: saved markets take the new broker's names; one it lacks keeps its name", rn == [True, False, True], rn)
        bell = await q("() => (NC.find(n => /Prices now from Demo Broker/.test(n.title)) || {}).detail || ''")
        check("FD_ALL_BELL: the bell says where prices come from now", "ZZZ1" in bell, bell)
        tdk = await q("() => { const f = tdHist.toString(); return /CT\.acct/.test(f); }")
        check("FD_ALL_TD_CACHE: the two-year history cache is kept per account", tdk)
        await q("() => { CH.cs = { ...(CH.cs || {}), feedFollow: false }; CT.swAt = 0; }")
        okb = await wait("() => CT.state === 'ready' && String(CT.acct.ctidTraderAccountId) === '4242'", 30)
        k2 = await q(f"async () => {{ const k = await ctKlines('CT:GBPUSD', '1h', 10), i = k.t.indexOf({T[0]}); return i < 0 ? null : +(k.c[i] - {T[1]}).toFixed(5); }}")
        check("FD_ALL_OFF: switch off → prices go back to the cTrader settings' account", okb and k2 == 0, [okb, k2])
        await q("() => { CH.cs = { ...(CH.cs || {}), feedFollow: true }; }")

        pk = await q("() => { const L = pkMarkets('all'), i = L.findIndex(m => m.cat === 'crypto'); return [L.slice(0, 3).map(m => m.syms[0]), i, L.slice(0, Math.max(i, 0)).every(m => m.syms[0].startsWith('CT:')), CH_CATS.map(c => c[0]).join(',')]; }")
        check("FD_PICKER_ORDER: the market picker lists your broker's markets before crypto", pk[0][0].startswith("CT:") and pk[1] > 10 and pk[2] and pk[3] == "all,fx,indices,metals,bonds,crypto,recent", pk)
        check("FD_NO_PAGE_ERRORS", not perr, perr[:3])
        print("errors:", errs or "none"); await b.close()

asyncio.run(main())
