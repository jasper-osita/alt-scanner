import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from t_phone import phone_page
from playwright.async_api import async_playwright
# Your closed trades (trade watch History) marked on the chart: arrows and a thin line always, the price/result tags only while the cursor is on the trade.
errs = []
def check(name, ok, info=""):
    print(("   ok " if ok else "   FAIL ") + name + (f" · {info}" if info != "" else ""))
    if not ok: errs.append(name)

SETUP = """() => { const P = chVis()[0], n = P.t.length, sym = chPS(P), ct = sym.startsWith('CT:');
  TW.hist = [{ venue: ct ? 'cTrader' : 'MEXC', sym: ct ? sym.slice(3) : sym, dir: 'Buy', opened: P.t[n - 30], closed: P.t[n - 12], entry: P.c[n - 30], close: P.c[n - 12], net: -6, id: 'd1', pid: 'p1' }];
  TW.histAt = Date.now(); CHM = null; window.__pill = 0; const f = window.trPill; window.trPill = (...a) => { window.__pill++; return f(...a); }; chDirty = true; return [sym, n]; }"""
PAINT = "async () => { chDirty = true; await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); await new Promise(r => setTimeout(r, 120)); }"

async def main():
    serve()
    async with async_playwright() as pw:
        b, ctx, pg, q, perr = await phone_page(pw, opts={"viewport": {"width": 1440, "height": 900}})
        await q("() => { ncClearToasts(); goPage('charts'); }")
        await pg.wait_for_function("() => typeof chVis === 'function' && chVis()[0] && chVis()[0].t.length > 60 && chVis()[0].cs", timeout=30000)
        await asyncio.sleep(1)
        r = await q(SETUP); print("   chart:", r)
        n = await q("() => chTradeMarkList(chVis()[0]).list.map(c => [c.dir, c.reason, c.pnl, c.hist])")
        check("TM_LIST: a closed trade from History on this market is marked on the chart", n == [["Long", "Closed", -6, True]], n)
        await q("() => { const P = chVis()[0]; P.mouse = { x: 5, y: 5 }; window.__pill = 0; }"); await q(PAINT)
        a = await q("() => [window.__pill, chVis()[0].trHov]")
        check("TM_NO_TAGS: away from the trade, only its arrows and line: no tags", a == [0, None], a)
        await q("""() => { const P = chVis()[0], c = chTradeMarkList(P).list[0], iv = CH_IV[P.tf] || 36e5, s = t => Math.floor(t / iv) * iv;
          const x1 = chX(P, s(c.opened)), x2 = chX(P, s(c.closed)), y1 = chY(P, c.entry), y2 = chY(P, c.exit); P.mouse = { x: (x1 + x2) / 2, y: (y1 + y2) / 2 + 3 }; window.__pill = 0; }""")
        await q(PAINT)
        h = await q("() => [window.__pill, !!chVis()[0].trHov]")
        check("TM_HOVER_TAGS: pointing at the trade's line shows its entry and result tags", h[0] >= 2 and h[1], h)
        await q("() => { const P = chVis()[0]; P.mouse = null; P.trHov = null; window.__pill = 0; }"); await q(PAINT)
        g = await q("() => window.__pill")
        check("TM_LEAVE: the tags go when the cursor leaves", g == 0, g)
        await q("() => { CHM = { tw: true, all: false, i: 0, list: [{ ...chTradeMarkList(chVis()[0]).list[0], hist: false }] }; window.__pill = 0; }"); await q(PAINT)
        c = await q("() => [chTradeMarkList(chVis()[0]).list.length, window.__pill]")
        check("TM_CLICKED: a trade clicked in the trade watch is marked once (not twice) and also keeps its tags for the hover", c == [1, 0], c)
        await q("() => { CHM = null; CH.cs = { ...(CH.cs || {}), trHist: false }; }")
        o = await q("() => chTradeMarkList(chVis()[0]).list.length")
        await q("() => { CH.cs.trHist = true; }")
        lab = await q("() => { chChartSettings('tr'); const t = [...document.querySelectorAll('#chModBg label')].map(l => l.textContent.trim()).find(x => /closed trades/.test(x)); chModalClose(); return t; }")
        check("TM_SWITCH: Chart settings → Trading has 'Your closed trades (History) on the chart'; off hides them", o == 0 and lab == "Your closed trades (History) on the chart", [o, lab])
        check("TM_NO_PAGE_ERRORS", not perr, perr)     # before the next step, which fakes 'cTrader ready' (other timers then miss the account)
        await q("() => { window.__loads = 0; twLoadHist = async () => { window.__loads++; TW.histAt = Date.now(); }; TW.histAt = 0; TW.histTry = 0; CTT.state = 'ready'; }")
        await asyncio.sleep(16)
        l = await q("() => window.__loads")
        await asyncio.sleep(16)
        l2 = await q("() => window.__loads")
        check("TM_AUTOLOAD: History loads by itself while a chart shows, then waits 3 min", l == 1 and l2 == 1, [l, l2])
        await b.close()
    print("errors:", errs if errs else "none")
asyncio.run(main())
