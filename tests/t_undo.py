import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
# Ctrl+Z / Ctrl+Y take back and redo the recent chart actions (drawings, indicators, settings, type, timeframe, market, layout, watchlist), per chart tab.
# Also: the fib defaults (white, text right on the line, no prices) and the line style picker with previews.
async def main():
    serve()
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); ctx = await b.new_context(viewport={"width": 1600, "height": 950}, color_scheme="dark"); await setup(ctx, grid=False)
        pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
        await pg.goto("http://localhost:8765/"); await pg.evaluate("() => localStorage.clear()"); await pg.reload(); await ready(pg)
        q = pg.evaluate
        def check(name, ok, info=""):
            print("   ok" if ok else "   FAIL", name, "" if ok else f"· {info}")
            if not ok: errs.append(name)
        async def until(js, secs=15):
            for _ in range(int(secs * 5)):
                if await q(js): return True
                await asyncio.sleep(0.2)
            return False
        LOADED = "() => { const P = chVis()[0]; return P && P.sym === CH.sym && P.t.length > 50 && P.t.at(-1) - P.t.at(-2) === CH_IV[P.tf]; }"
        await q("() => goPage('charts')"); await until(LOADED, 20); await asyncio.sleep(0.5)
        await q("() => { ncClearToasts && ncClearToasts(); }")
        z = lambda: pg.keyboard.press("Control+z"); y = lambda: pg.keyboard.press("Control+y")
        STATE = "() => JSON.stringify([CH.sym, CH.tfs, CH.layout, CH.max ?? null, CH.ind, CH.ctype || 'candles', CH.cs || {}, CHW, (CHD[CH.sym] || []).map(d => [d.id, d.pts, d.s || null])])"
        async def cycle(name, act, want=None):
            """one action, then undo (back to exactly where it was) and redo (exactly the action's result)"""
            a = await q(STATE); await act(); await asyncio.sleep(0.5); c = await q(STATE)
            if want: check(f"{name}: the action ran", await until(want), await q("() => document.getElementById('toast').textContent"))
            await z(); await asyncio.sleep(0.4); u = await q(STATE); tip = await q("() => document.getElementById('chRedoB').title")
            await y(); await asyncio.sleep(0.4); d = await q(STATE)
            check(f"{name}: undo, then redo · {tip}", a != c and u == a and d == c, [a == c, u == a, d == c, a[:300], u[:300]])
        box = await pg.locator("#chCv0").bounding_box(); X = lambda f: box["x"] + box["width"] * f; Y = lambda f: box["y"] + box["height"] * f
        check("nothing to undo at first: both arrows grey", await q("() => document.getElementById('chUndoB').disabled && document.getElementById('chRedoB').disabled"))

        print("1) one action at a time")
        async def fib():
            await q("() => chPickTool('fib')"); await pg.mouse.click(X(0.3), Y(0.55)); await pg.mouse.move(X(0.6), Y(0.2), steps=4); await pg.mouse.click(X(0.6), Y(0.2))
        await cycle("a drawing", fib, "() => chList().length === 1")
        async def drag():
            p = await q("() => { const P = chVis()[0], d = chList()[0], r = P.cv.getBoundingClientRect(); return [r.left + chX(P, d.pts[1].t), r.top + chY(P, d.pts[1].p)]; }")
            await q("() => { chSel = chList()[0].id; chDirty = true; }"); await asyncio.sleep(0.2)
            await pg.mouse.move(*p); await pg.mouse.down(); await pg.mouse.move(p[0] + 40, p[1] + 30, steps=5); await asyncio.sleep(0.6); await pg.mouse.up()
        await cycle("a dragged point", drag)
        async def tf(): await pg.click('#dkTf [data-tf="1h"]') if await pg.locator('#dkTf [data-tf="1h"]').count() else await pg.locator("#chPane0 .chtf").select_option("1h")
        await cycle("the timeframe", tf, "() => CH.tfs[0] === '1h'")
        async def tfsel(): await pg.locator("#chPane0 .chtf").focus(); await pg.locator("#chPane0 .chtf").select_option("4h")
        await cycle("the timeframe, with its picker still focused", tfsel, "() => CH.tfs[0] === '4h'")
        async def mk(): await pg.locator('#chWL [data-s="ETHUSDT"]').click()
        await cycle("the market", mk, "() => CH.sym === 'ETHUSDT'")
        async def lay(): await pg.click("#chLayBtn"); await pg.click('#chLayPop [data-lay="2c"]')
        await cycle("the layout", lay, "() => CH.layout === '2c'")
        async def typ(): await pg.click("#chTypeBtn"); await pg.click('#chMenu [data-mk="ha"]' if await pg.locator('#chMenu [data-mk="ha"]').count() else '#chMenu button:nth-child(4)')
        await cycle("the chart type", typ)
        async def rmi(): await pg.locator("#chPane0 [data-ia='rm']").first.dispatch_event("click")
        await cycle("a removed indicator", rmi)
        async def cs():
            await q("() => chChartSettings('sc')"); await asyncio.sleep(0.6); await pg.locator('#csBody [data-ck]').nth(0).click(); await asyncio.sleep(0.6); await pg.locator('#csBody [data-ck]').nth(1).click(); await asyncio.sleep(0.6); await pg.click("#csOk")
        n0 = await q("() => HS.st[hsCtx()].u.length"); await cycle("chart settings (two boxes, one step)", cs)
        check("   one dialog is one step", await q("() => HS.st[hsCtx()].u.length") == n0 + 1)
        async def wl(): await pg.locator('#chWL [data-rm="SOLUSDT"]').dispatch_event("click")
        await cycle("a market taken off the watchlist", wl, "() => !CHW.includes('SOLUSDT')")

        print("2) all the way back and forward")
        end = await q(STATE); n = await q("() => HS.st[hsCtx()].u.length")
        for _ in range(n): await z(); await asyncio.sleep(0.25)
        check("every step undone: one 15m chart, no drawings", await q("() => CH.sym === 'BTCUSDT' && CH.tfs[0] === '15m' && CH.layout === '1' && chList().length === 0 && document.getElementById('chUndoB').disabled"), await q(STATE))
        await z(); check("one more says so", "Nothing to undo" in await q("() => document.getElementById('toast').textContent"))
        for _ in range(n): await y(); await asyncio.sleep(0.25)
        check("every step done again", await q(STATE) == end)
        check("the chart on screen follows", await until("() => chVis().length === 2 && chVis().every(P => P.sym === 'ETHUSDT' && P.t.length > 50)"))

        print("3) what isn't a step")
        n = await q("() => HS.st[hsCtx()].u.length")
        await q("() => chChartSettings('sc')"); await asyncio.sleep(0.3); await pg.locator('#csBody [data-ck]').nth(0).click(); await pg.click("#csCancel"); await asyncio.sleep(0.6)
        check("a cancelled dialog", await q("() => HS.st[hsCtx()].u.length") == n)
        await q("() => { HS.at = Date.now(); SYNC_PARTS.wl.set(['BTCUSDT', 'ETHUSDT', 'XRPUSDT']); SYNC_PARTS.draw.set({ ...CHD, ETHUSDT: [{ id: 'other', type: 'hline', pts: [{ t: 1, p: 1 }] }] }); }"); await asyncio.sleep(0.6)
        check("another device's changes (sync)", await q("() => HS.st[hsCtx()].u.length") == n)
        await z(); await asyncio.sleep(0.4)
        check("undo after a sync takes back only your own step", await q("() => CHW.includes('SOLUSDT') && CHW.includes('XRPUSDT') && chList('ETHUSDT').some(d => d.id === 'other')"), await q("() => CHW"))
        await q("() => { HS.at = Date.now(); CH.cs = { ...(CH.cs || {}), feedFollow: false }; chSave(); }"); await asyncio.sleep(0.6); n = await q("() => HS.st[hsCtx()].u.length")
        check("the price connection's switch", not await q("() => (HS.st[hsCtx()].u.at(-1).cs || { ch: {} }).ch.feedFollow")); await q("() => { delete CH.cs.feedFollow; chSave(); }")

        print("4) each tab has its own history")
        ids = await q("() => { const a = TB.active, t = tbOpenChart('BTCUSDT'); tbActivate(t.id); return [a, t.id]; }"); await until(LOADED); await asyncio.sleep(0.6)
        check("a new tab starts empty", await q("() => document.getElementById('chUndoB').disabled"))
        await q("() => { CHD.BTCUSDT = []; chSaveDraw(); }"); await asyncio.sleep(0.5); await fib(); await asyncio.sleep(0.5)
        await q(f"() => tbActivate('{ids[0]}')"); await asyncio.sleep(0.8); u = await q("() => HS.st[hsCtx()].u.length")
        await q(f"() => tbActivate('{ids[1]}')"); await until(LOADED); await asyncio.sleep(0.6); await z(); await asyncio.sleep(0.4)
        check("back on a tab, its last step can still be undone", await q("() => chList('BTCUSDT').length === 0") and await q(f"() => HS.st['tab:{ids[0]}'].u.length") == u, await q("() => chList('BTCUSDT').length"))
        await y(); await asyncio.sleep(0.4)

        print("5) fib defaults and the line style picker")
        f = await q("() => { const d = chList().find(d => d.type === 'fib'), s = chDS(d); return [s.lblH, s.lblV, s.prices, s.fon, s.c, s.ls, [...new Set(CH_FIBR_LV.map(L => L.c))].join()]; }")
        check("a new fib: white, text right on the line, no prices, no shading", f == ["right", "middle", False, False, "#ffffff", 0, "#ffffff"], f)
        await q("() => { chSel = null; chSelBar(); chDirty = true; ncClearToasts && ncClearToasts(); }"); await asyncio.sleep(0.4); await pg.screenshot(path=f"{OUT}/undo_fib.png")
        await q("() => chDrawSettings(chList().find(d => d.type === 'fib'))"); await asyncio.sleep(0.2); await pg.click("#chDSB .chlsb"); await asyncio.sleep(0.2)
        m = await q("() => [...document.querySelectorAll('#chMenu button')].map(b => b.textContent.trim() + '|' + b.querySelector('line').getAttribute('stroke-dasharray'))"); print("  ", m)
        check("five styles, each drawn", len(m) == 5 and len({x.split("|")[1] for x in m}) == 5)
        await pg.screenshot(path=f"{OUT}/undo_ls.png")
        await pg.click('#chMenu [data-mk="4"]'); await asyncio.sleep(0.2)
        check("dash-dot is saved", await q("() => chList().find(d => d.type === 'fib').s.ls === 4")); await pg.click("#chDSOk"); await asyncio.sleep(0.5)
        await z(); await asyncio.sleep(0.4); check("and undone", await q("() => !((chList().find(d => d.type === 'fib').s || {}).ls)"))
        print("errors:", errs or "none"); await b.close()
asyncio.run(main())
