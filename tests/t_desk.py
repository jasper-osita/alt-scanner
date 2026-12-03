"""Desk mode on chart tabs (layout A): the icon strip and the right panel beside the chart."""
import asyncio, sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
OPTS = {"secret": "sec", "token": "tok", "live": True, "scope": "SCOPE_TRADE", "demo2": True, "names": True}
F = []
def check(name, ok, detail=""):
    print(("   ok " if ok else "   FAIL ") + name + (" · " + str(detail) if detail else ""))
    if not ok: F.append(name)

async def part1(pg, q, wait):
    print("1) desk mode, the icon strip and the panel")
    await q("() => goPage('charts')"); await wait("() => chBuilt && chVis()[0].t.length > 50")
    check("desk mode in a chart tab", await q("() => document.body.classList.contains('desk')"))
    icons = await q("() => [...document.querySelectorAll('#dkStrip [data-dkp]')].map(b => b.getAttribute('aria-label'))")
    check("icon strip", icons == ["Watchlist", "Alerts", "Scanner boards", "Economic calendar", "News and fundamentals", "Order ticket"], icons)
    check("Watchlist keeps Objects and Data", await q("() => DK.panel === 'wl' && !!document.querySelector('#chWL [data-side=\"obj\"]') && !!document.querySelector('#chWL [data-side=\"data\"]')"))
    r = await q("() => { const a = document.getElementById('chGrid').getBoundingClientRect().width; document.body.classList.remove('desk'); const b = document.getElementById('chGrid').getBoundingClientRect().width; dkSync(); return [Math.round(a), Math.round(b)]; }")
    check("no less chart than before at 1440 px", r[0] >= r[1] - 1, r)
    w0 = await q("() => document.getElementById('chGrid').getBoundingClientRect().width")
    await pg.click('#dkStrip [data-dkp="alerts"]'); await asyncio.sleep(0.3)
    check("another panel replaces the watchlist", await q("() => DK.panel === 'alerts' && !document.querySelector('#chWL .chwr')"))
    await pg.click('#dkStrip [data-dkp="alerts"]'); await asyncio.sleep(0.4)
    check("the open icon closes the panel; the chart gets the width", await q(f"() => DK.panel === null && document.getElementById('chGrid').getBoundingClientRect().width > {w0} + 200"))
    await pg.click('#dkStrip [data-dkp="wl"]'); g = await q("() => { const r = document.getElementById('dkGrip').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }")
    await pg.mouse.move(g[0], g[1]); await pg.mouse.down(); await pg.mouse.move(g[0] - 100, g[1], steps=5); await pg.mouse.up()
    check("drag the edge to widen the panel", await q("() => DK.w >= 350 && DK.w <= 370 && lsGet('finder-desk').w === DK.w"))
    await pg.reload(); await ready(pg); await wait("() => document.body.classList.contains('desk') && chBuilt")
    check("open panel and width remembered", await q("() => DK.panel === 'wl' && DK.w >= 350"))
    await q("() => goPage('overview')"); await wait("() => OVC.on === 'c'")
    check("no desk chrome on the Overview chart", await q("() => !document.body.classList.contains('desk') && getComputedStyle(document.getElementById('dkStrip')).display === 'none'"))
    await q("() => goPage('charts')"); await wait("() => document.body.classList.contains('desk')")
    await q("() => chFocus(true)"); check("focus mode hides strip and panel", await q("() => getComputedStyle(document.getElementById('dkStrip')).display === 'none' && getComputedStyle(document.getElementById('chWL')).display === 'none'")); await q("() => chFocus(false)")
    await pg.set_viewport_size({"width": 1000, "height": 800}); await asyncio.sleep(0.5)
    check("narrow window: chart ≥ 600 px, no sideways scroll", await q("() => document.getElementById('chGrid').getBoundingClientRect().width >= 600 && document.documentElement.scrollWidth <= innerWidth + 1"))
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(0.5)
    check("phones: no desk mode", await q("() => !document.body.classList.contains('desk')"))
    await pg.set_viewport_size({"width": 1440, "height": 900}); await q("() => { DK.w = 260; dkSave(); dkSync(); }")

PARTS = [part1]

async def main():
    serve()
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); ctx = await b.new_context(viewport={"width": 1440, "height": 900}, color_scheme="dark")
        await setup(ctx, start=None); await setup_mexc(ctx)
        pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e) + " @ " + (e.stack or "")[:300]))
        await pg.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
        await pg.route_web_socket("wss://contract.mexc.com/edge", mx_ws_handler)
        await pg.route_web_socket(re.compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), ct_handler(OPTS))
        await pg.goto("http://localhost:8765/")
        await pg.evaluate("() => { localStorage.clear(); localStorage.setItem('finder-ctrader', JSON.stringify({ clientId: 'cid', clientSecret: 'sec', accessToken: 'tok' })); }")
        await pg.reload(); await ready(pg)
        q = lambda js: pg.evaluate(js)
        async def wait(js, secs=60):
            for _ in range(secs * 4):
                if await q(js): return True
                await asyncio.sleep(0.25)
            return False
        try:
            for p in PARTS:
                n = p.__code__.co_varnames[:p.__code__.co_argcount]
                await p(*[{"pg": pg, "q": q, "wait": wait}[a] for a in n])
        except Exception as e:
            check("ran without a crash", False, str(e)[:300])
        print("errors:", F + errs[:4] or "none")
        await b.close()
asyncio.run(main())
