import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
# Fib level text: left / center / right, above / on / below the line. And the Charts page starts with one 15m chart.
async def main():
    serve()
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); ctx = await b.new_context(viewport={"width": 1500, "height": 900}, color_scheme="dark"); await setup(ctx, grid=False)
        pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
        await pg.goto("http://localhost:8765/"); await pg.evaluate("() => localStorage.clear()"); await pg.reload(); await ready(pg)
        q = pg.evaluate
        await q("() => goPage('charts')")
        for _ in range(60):
            if await q("() => chVis().length > 0 && chVis()[0].t.length > 50 && chVis()[0].t.at(-1) - chVis()[0].t.at(-2) === 9e5"): break
            await asyncio.sleep(0.25)
        one = await q("() => [CH.layout, chVis().map(P => P.tf).join()]"); print("charts start:", one)
        if one != ["1", "15m"]: errs.append("the Charts page doesn't start with one 15m chart")
        await q("""() => { const P = chVis()[0], n = P.t.length, hi = Math.max(...P.h.slice(-60)), lo = Math.min(...P.l.slice(-60));
          chList().push({ id: 'f1', type: 'fib', pts: [{ t: P.t[n - 60], p: lo }, { t: P.t[n - 15], p: hi }] }); chSaveDraw(); chSel = 'f1'; chDrawSettings(chList().find(d => d.id === 'f1')); }""")
        VIEW = "() => { const P = chVis()[0], n = P.t.length; P.chart.timeScale().setVisibleLogicalRange({ from: n - 75, to: n + 5 }); }"
        await q(VIEW); await asyncio.sleep(0.6)
        m = """() => { const P = chVis()[0], h = P.hits.find(h => h.id === 'f1').hits, r = h.filter(x => x.rect).map(x => x.rect)[2], d = chList()[0], xs = d.pts.map(p => chX(P, p.t)), y = (r[1] + r[3]) / 2;
          const segs = h.filter(x => x.seg && x.seg[1] === x.seg[3]).map(x => x.seg), ly = segs.map(s => s[1]).sort((a, b) => Math.abs(a - y) - Math.abs(b - y))[0], c = (r[0] + r[2]) / 2, mid = (xs[0] + xs[1]) / 2;
          return [Math.abs(c - mid) < 2 ? 'center' : c < mid ? 'left' : 'right', Math.abs(ly - y) < 1 ? 'middle' : ly > y ? 'top' : 'bottom', segs.filter(s => s[1] === ly).length]; }"""
        for hz in ["left", "center", "right"]:
            for v in ["top", "middle", "bottom"]:
                await pg.select_option('#chDSB [data-k="lblH"]', hz); await pg.select_option('#chDSB [data-k="lblV"]', v); await asyncio.sleep(0.25)
                got = await q(m); print(hz, v, "→", got)
                if got[:2] != [hz, v] or (v == "middle" and hz == "center" and got[2] != 2): errs.append(f"{hz} {v} drew {got}")
                if (hz, v) in [("center", "middle"), ("right", "bottom")]: await pg.screenshot(path=f"{OUT}/fibpos_{hz}.png")
        # a line too short for the text keeps its line and puts the text above
        await pg.check('#chDSB [data-b="prices"]')             # the longer text
        await pg.select_option('#chDSB [data-k="lblV"]', "middle"); await q("() => { const P = chVis()[0], n = P.t.length; P.chart.timeScale().setVisibleLogicalRange({ from: n - 700, to: n + 5 }); }"); await asyncio.sleep(0.6)
        got = await q(m); print("short line →", got[1:])
        if got[1:] != ["top", 1]: errs.append(f"a short line drew {got}")
        await pg.select_option('#chDSB [data-k="lblV"]', "bottom"); await pg.click("#chDSOk"); s = await q("() => JSON.parse(localStorage.getItem('finder-drawings'))[CH.sym][0].s"); print("saved:", s)
        if (s.get("lblH"), s.get("lblV")) != ("right", "bottom"): errs.append("the position wasn't saved")
        print("errors:", errs or "none"); await b.close()
asyncio.run(main())
