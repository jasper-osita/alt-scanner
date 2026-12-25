import asyncio, sys, re, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
OPTS = {"secret": "sec", "token": "tok", "live": True}
# Crypto hidden (the default): no coin scan or stream, no crypto pages, picker entries or filter bar; the boards run on the broker's markets; Settings brings it all back.
F = []
def check(name, ok, detail=""):
    print(("   ok " if ok else "   FAIL ") + name + (" · " + str(detail)[:400] if not ok else ""))
    if not ok: F.append(name)
EXCH = re.compile(r"binance|bybit|mexc|coingecko|alternative\.me")
COIN_TAB = """() => { localStorage.setItem('finder-ctrader', JSON.stringify({ clientId: 'cid', clientSecret: 'sec', accessToken: 'tok' }));
  localStorage.setItem('finder-chart-wl', localStorage.getItem('finder-chart-wl') || '[]');
  localStorage.setItem('altscan3', JSON.stringify({ exF: 'mexc', dirF: 'Long' })); localStorage.setItem('finder-markets', 'crypto');
  const ch = sym => ({ sym, symExact: false, tfs: ['4h', '1h', '15m', '5m'], layout: '4g', max: null, views: [null, null, null, null] });
  localStorage.setItem('finder-tabs', JSON.stringify({ list: [{ id: 'btc', kind: 'chart', ch: ch('BTCUSDT') }, { id: 'eur', kind: 'chart', ch: ch('CT:EURUSD') }, { id: 'scr', kind: 'page', page: 'screener' }, { id: 'dayp', kind: 'page', page: 'day' }], active: 'home', home: 'overview', last: 'btc' })); }"""
async def page_for(b, crypto=False, **o):
    ctx = await b.new_context(**o, color_scheme="dark"); await setup(ctx, start=None, crypto=crypto); await setup_mexc(ctx); await setup_extra(ctx); await setup_fund(ctx)
    pg = await ctx.new_page(); errs, reqs = [], []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("request", lambda r: reqs.append(r.url) if EXCH.search(r.url.split("?")[0]) else None)
    pg.on("websocket", lambda w: reqs.append(w.url) if EXCH.search(w.url) else None)
    await pg.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
    await pg.route_web_socket(re.compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), ct_handler(OPTS))
    return ctx, pg, errs, reqs
async def main():
    serve()
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); ctx, pg, errs, reqs = await page_for(b, viewport={"width": 1500, "height": 950}); q = pg.evaluate
        print("1) not connected")
        await pg.goto("http://localhost:8765/#overview"); ok = await ready(pg)
        check("the app starts without a coin scan", ok and "Connect cTrader" in await q("() => document.getElementById('status').textContent"), await q("() => document.getElementById('status').textContent"))
        await q("() => goPage('day')"); t = await q("() => document.getElementById('dayBoard').innerText")
        check("an empty board says to connect cTrader", "Connect cTrader" in t, t)
        print("2) connected, with coin tabs and filters left over")
        await q(COIN_TAB); await pg.goto("http://localhost:8765/"); await pg.reload(); await ready(pg); await pg.wait_for_function("() => MACRO.rows.length > 20", timeout=60000); await asyncio.sleep(1)
        r = await q("() => [page, TB.home, TB.list.map(t => t.id), JSON.parse(localStorage.getItem('finder-tabs-crypto')).map(t => t.id)]")
        check("Home is the forex overview; the coin chart and crypto page tabs are put away", r == ["macroov", "macroov", ["eur", "dayp"], ["btc", "scr"]], r)
        nav = await q("() => [document.getElementById('homeNav').innerText, document.getElementById('navList').innerText]")
        check("the left menu has no crypto", "Crypto" not in nav[0] and "Forex, metals & indices" in nav[0] and "Stronger Market" in nav[0] and "All Coins" not in nav[1] and "Playbook" not in nav[1], nav)
        for p in ["macroov", "macromomo", "macropair", "macro", "day", "swing", "aots", "watch"]:
            await q(f"() => goPage('{p}')"); await asyncio.sleep(0.15)
            r = await q("() => [page, document.querySelector('.pills').getClientRects().length, document.getElementById('liveBadge').getClientRects().length]")
            check(f"no filter bar on {p}", r == [p, 0, 0], r)
        await q("() => goPage('day')"); t = await q("() => document.querySelector('.wrap').innerText"); m = re.search(r".*(crypto|BTC|\bcoins?\b|Binance|MEXC|Quick Views).*", t, re.I); check("the Day trade page names no coins or exchanges", not m and "Pepperstone via cTrader" in t, m and m.group(0))
        for p in ["overview", "playbook", "momentum", "screener", "filters"]:
            await q(f"() => goPage('{p}')"); r = await q("() => [page, document.body.classList.contains('fopen')]"); check(f"{p} lands on Home", r == ["macroov", False], r)
        r = await q("() => [dirSel(), MK.sel, [...document.querySelectorAll('#mktSeg button')].map(b => b.textContent), mkDay().length + mkSwing().length + aotsList(true).length + preList(true).length, [...mkDay(), ...mkSwing()].every(p => p.symbol.startsWith('CT:'))]")
        check("a leftover Longs only doesn't filter; boards use every broker market", r[0] == "Both" and r[1] == "all" and "Crypto" not in r[2] and r[3] > 0 and r[4], r)
        await q("() => goPage('macro')"); st = await q("() => { tbStatPaint(); return document.getElementById('tbStatT').textContent; }"); check("the status counts markets", " markets · read " in st, st)
        await pg.click("#runBtn"); await ready(pg); st = await q("() => document.getElementById('status').textContent"); check("Scan now re-reads the broker", "markets read" in st, st)
        txt = await q("() => claudeText()"); check("Copy for Claude has broker markets only", txt.startswith("MARKET SCREENER") and "BTC" not in txt and "DAY TRADE" in txt, txt[:300])
        print("3) charts, picker, watchlist, Fundamentals")
        r = await q("() => { CHW.push('BTCUSDT'); CH.recent = ['ETHUSDT', ...(CH.recent || [])]; return [pkMarkets('all').filter(m => m.cat === 'crypto').length, pkMarkets('recent').filter(m => m.cat === 'crypto').length, CH_CATS.map(c => c[0]).includes('crypto'), chWLItems().filter(x => isCoin(x.sym)).length, CHW.includes('BTCUSDT'), pkMarkets('all').length > 20]; }")
        check("no coins in the picker or the watchlist (still saved)", r == [0, 0, False, 0, True, True], r)
        await q("() => goPage('charts')"); await asyncio.sleep(2); r = await q("() => [page, isCoin(CH.sym), CH.sym]"); check("Charts opens on a broker market", r[0] == "charts" and not r[1], r)
        await pg.click("#tabPlus"); r = await q("() => document.getElementById('tbMenu').innerText"); await pg.keyboard.press("Escape"); check("the + menu has no crypto", not re.search(r"crypto|coin|Playbook|Filters", r, re.I), r)
        await q("() => goPage('fund')"); await asyncio.sleep(3); t = await q("() => document.querySelector('.fundcard').innerText"); m = re.search(r".*(bitcoin|crypto|btc).*", t, re.I); check("Fundamentals shows no crypto", not m and len(t) > 500, m and m.group(0))
        check("nothing was asked of a crypto exchange or CoinGecko", not reqs, reqs[:5])
        print("4) Settings")
        await q("() => goPage('settings')"); await pg.click('#setPage [data-sa="bma"]'); await ready(pg); await pg.wait_for_function("() => MACRO.ma === 'sma'", timeout=60000); await q("() => setRender()")
        check("the averages switch from Settings", "SMA 20/50/100" in await q("() => document.querySelector('[data-set=boards]').innerText")); await pg.click('#setPage [data-sa="bma"]'); await ready(pg)
        await pg.click('#setPage [data-sa="bopen"]'); await pg.click("#chMenu [data-mk=last]"); v = await q("() => JSON.parse(localStorage.getItem('altscan3')).chartMode"); check("Open charts in is in Settings", v == "last", v)
        await pg.screenshot(path="finder/nocrypto_settings.png"); await q("() => goPage('macroov')"); await asyncio.sleep(1.5); await pg.screenshot(path="finder/nocrypto_home.png")
        await q("() => goPage('day')"); await asyncio.sleep(0.5); await pg.screenshot(path="finder/nocrypto_day.png"); await q("() => goPage('trade')"); await asyncio.sleep(1); await pg.screenshot(path="finder/nocrypto_trade.png")
        await q("() => goPage('settings')")
        async with pg.expect_navigation(): await pg.click('#setPage [data-sa="crypto"]')
        await ready(pg); r = await q("() => [CRYPTO_ON, data.all.length > 0, TB.list.map(t => t.id), !!PAGE_INFO.screener, localStorage.getItem('finder-tabs-crypto')]")
        check("Show crypto brings back the scan, the pages and the tabs put away", r[0] and r[1] and {"btc", "scr", "eur", "dayp"} <= set(r[2]) and r[3] and r[4] is None, r)
        await q("() => goPage('day')"); check("and the filter bar", await q("() => document.querySelector('.pills').getClientRects().length") == 1)
        await ctx.close()
        print("5) phone")
        ctx, pg, e2, reqs = await page_for(b, **pw.devices["iPhone 13"]); q = pg.evaluate
        await pg.goto("http://localhost:8765/"); await q(COIN_TAB); await pg.goto("http://localhost:8765/#screener"); await pg.reload(); await ready(pg); await pg.wait_for_function("() => MACRO.rows.length > 20", timeout=60000)
        r = await q("() => [PH.tab, PH_BOARDS.map(b => b[0]).join(), PH_BOARDS.some(b => b[2] === 'Crypto'), PH_WL_CHIPS.some(c => c[0] === 'crypto'), phMenuList().some(x => x[0] === 'screener'), PH_EX_TILES.map(t => t[0]).join()]")
        check("phone: no crypto boards, chip or menu entry; an old link lands on the Watchlist", r == ["watch", "day,swing,aots,macroov,macromomo,macropair,macrostr", False, False, False, "news,calendar,fund,tday,boards"], r)
        await pg.click('#phBar [data-phtab="explore"]'); await asyncio.sleep(1); await pg.screenshot(path="finder/nocrypto_phone.png")
        await q("() => goPage('day')"); await asyncio.sleep(0.5); check("phone: a board opens without the filter bar", await q("() => page === 'day' && !document.querySelector('.pills').getClientRects().length")); check("phone: no exchange requests", not reqs, reqs[:5])
        print("errors:", (F + errs + e2)[:6] or "none"); await b.close()
asyncio.run(main())
