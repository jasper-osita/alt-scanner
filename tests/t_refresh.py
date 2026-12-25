import asyncio, sys, re, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
OPTS = {"secret": "sec", "token": "tok", "live": True, "scope": "SCOPE_TRADE"}
# Refreshing the page: the last read of the broker's markets shows at once, cTrader comes back on the right account in one sign-in, and nothing is downloaded again while the read is fresh.
F = []
def check(name, ok, detail=""):
    print(("   ok " if ok else "   FAIL ") + name + (" · " + str(detail)[:500] if not ok else ""))
    if not ok: F.append(name)
async def main():
    serve()
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); ctx = await b.new_context(viewport={"width": 1500, "height": 950}, color_scheme="dark")
        await setup(ctx, start=None, crypto=False); await setup_mexc(ctx); await setup_extra(ctx); await setup_fund(ctx)
        pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); q = pg.evaluate
        await pg.route_web_socket(re.compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), ct_handler(OPTS))
        async def wait(js, secs=120):
            for _ in range(int(secs * 10)):
                try:
                    if await q(js): return True
                except Exception: pass
                await asyncio.sleep(0.1)
            return False
        async def reload():
            CT_LOG.clear(); CT_SOCKS.clear(); CT_2102.clear(); await pg.reload()
        async def fast(): await q("() => { window.ctThrottle = async () => {}; }")       # cTrader's 4-a-second limit, off where timing isn't the point
        bars = lambda: CT_LOG.count(2137)
        await pg.goto("http://localhost:8765/#macroov"); await ready(pg)
        await q("() => { localStorage.setItem('finder-ctrader', JSON.stringify({ clientId: 'cid', clientSecret: 'sec', accessToken: 'tok' })); }")
        print("1) the first read, then a refresh"); await reload(); await fast()
        check("first time: the markets are read", await wait("() => !MACRO.running && MACRO.rows.length > 20")); full = bars(); print("   requests for the first read:", full)
        at = await q("() => MACRO.at"); await asyncio.sleep(1)
        await reload(); check("after a refresh the markets show within 3 s", await wait("() => MACRO.rows.length > 20 && /EUR/.test(document.querySelector('#xMomo, #xStat').innerText + document.body.innerText)", 3), await q("() => [MACRO.rows.length, MACRO.running]"))
        check("and cTrader is connected again, green, with no 'Connecting' left", await wait("() => CT.state === 'ready' && [...document.querySelectorAll('.xctbar')].some(e => e.querySelector('.up') && /Pepperstone live account/.test(e.innerText) && !/onnecting/.test(e.innerText))", 5), await q("() => [CT.state, document.querySelector('.xctbar').innerText]"))
        await asyncio.sleep(3); check("it is the same read, not a new download", await q("() => MACRO.at") == at and bars() < full / 4, [bars(), full])
        check("live prices run again", 2127 in CT_LOG and await wait("() => { const r = MACRO.rows[0], x = (CT.bid || {})[r.symbolId]; return x && x.v === r.price; }", 5), CT_LOG[-5:])
        check("one account opened, once (the other socket is trading's, with live locked)", len(CT_SOCKS) <= 2 and [int(x) for x in CT_2102] == [4242], [len(CT_SOCKS), CT_2102])
        await fast(); await q("() => { document.getElementById('runBtn').click(); }"); check("Scan Now still reads everything", await wait("() => MACRO.at !== %s && !MACRO.running" % at) and bars() >= full, [bars(), full])
        print("2) an older read shows while a new one runs")
        old = "(o) => new Promise(ok => { const d = indexedDB.open('finder-cache', 1); d.onsuccess = () => { const s = d.result.transaction('scan', 'readwrite').objectStore('scan'), g = s.get('macro-last'); g.onsuccess = () => { s.put({ ...g.result, ...o }, 'macro-last').onsuccess = () => ok(true); }; }; })"
        t20 = await q("() => Date.now() - 20 * 60e3"); await q(old, {"at": t20}); await reload()
        check("shown at once, being refreshed", await wait("() => MACRO.rows.length > 20 && MACRO.at === %d && MACRO.running" % t20, 3))
        check("live prices don't wait for it", await wait("() => CT.state === 'ready' && Object.keys(CT.bid || {}).length > 5 && MACRO.running", 5))
        await fast(); check("then the new read lands", await wait("() => !MACRO.running && Date.now() - MACRO.at < 60e3"))
        print("3) what must not be reused")
        for why, o in [("another account's prices", {"acct": "999"}), ("a read from an older version", {"v": "1"}), ("a read over 12 hours old", {"at": await q("() => Date.now() - 13 * 3600e3")})]:
            await q(old, o); await reload(); await wait("() => MACRO.restored", 5); await asyncio.sleep(0.4)
            check(why + " is not shown", await q("() => MACRO.rows.length === 0 && MACRO.running")); await fast(); await wait("() => !MACRO.running && MACRO.rows.length > 20")
        print("4) trading a demo account while the settings' own account is live")
        OPTS["demo2"] = True; await reload(); await wait("() => CT.state === 'ready'"); await fast(); await q("() => cttConnect()"); check("prices follow the trading account", await wait("() => CT.state === 'ready' && String(CT.acct.ctidTraderAccountId) === '777' && !MACRO.running && MACRO.rows.length > 20", 90))
        await asyncio.sleep(1)
        await reload(); check("after a refresh prices open on it directly", await wait("() => CT.state === 'ready'", 6) and await q("() => String(CT.acct.ctidTraderAccountId)") == "777", CT_2102)
        await q("() => cttConnect()"); await asyncio.sleep(6)
        check("two connections (prices, trading), no switch-over", len(CT_SOCKS) == 2 and [int(x) for x in CT_2102] == [777, 777] and all("demo" in w.url for w in CT_SOCKS), [[w.url for w in CT_SOCKS], CT_2102])
        check("and the read was kept", bars() < full / 4 and await q("() => MACRO.rows.length > 20"), bars())
        print("5) can't connect after a refresh")
        OPTS["token"] = "other"; await reload(); check("the last read stays and the problem is named", await wait("() => CT.state === 'error' && !MACRO.running && MACRO.rows.length > 20 && /token/i.test(document.querySelector('.xctbar').innerText)", 15), await q("() => [CT.state, CT.err, MACRO.rows.length, document.querySelector('.xctbar').innerText]"))
        print("errors:", (errs + F) or "none"); await b.close()
asyncio.run(main())
