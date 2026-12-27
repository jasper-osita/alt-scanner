"""NBB on 15m in the app: the scan after a 15m close, the bell once, the chart box and chip, the Overview card, row tag and Desk board,
stale answers, another account, phone. The rules themselves: tests/n15_test.mjs."""
import asyncio, sys, re, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
OPTS = {"secret": "sec", "token": "tok", "live": True}
F = []
def check(name, ok, detail=""):
    print(("   ok " if ok else "   FAIL ") + name + (" · " + str(detail) if detail and not ok else ""))
    if not ok: F.append(name)
# a fixed clock (Wed 16 Dec 2026, 2:00:30 PM PHT = London) and made-up candles: Gold breaks out, EUR/USD bases, GBP/USD broke out a candle ago, the rest just run
SEED = """() => { const T0 = Date.parse('2026-12-16T06:00:30Z'), p0 = performance.now(); window.__off = 0; Date.now = () => T0 + __off + Math.floor(performance.now() - p0);
  window.__req = []; const KIND = { XAUUSD: 'brk', EURUSD: 'base', GBPUSD: 'miss' }; window.__fail1h = false; window.__late = {};
  const rows = kind => { const R = []; let p = 1000; const add = d => { R.push([p, p + d]); p += d; };
    for (let i = 0; i < 280; i++) add(kind === 'run' ? 2 : i % 4 === 3 ? -0.6 : 1.4); if (kind !== 'run') { for (let i = 0; i < 10; i++) add(i % 2 ? 0.5 : -0.5); if (kind !== 'base') add(3); if (kind === 'miss') add(3); } return R; };
  const IV = { '1m': 6e4, '5m': 3e5, '15m': 9e5, '30m': 18e5, '1h': 36e5, '4h': 144e5, '1d': 864e5 };
  window.ctKlines = async (sym, tf, limit) => { __req.push(sym + ' ' + tf); if (tf === '1h' && __fail1h) throw new Error('no 1h'); const iv = IV[tf] || 36e5; let end = Math.floor(Date.now() / iv) * iv; if (tf === '15m' && __late[sym]) { __late[sym]--; end -= iv; }
    const R = tf === '15m' ? rows(KIND[sym.slice(3)] || 'run') : Array.from({ length: 300 }, (_, i) => [1250 - (300 - i), 1250.2 - (300 - i)]), w = tf === '1d' ? 60 : 0.4, L = R.slice(-limit);
    const K = { t: [], o: [], h: [], l: [], c: [], qv: [] }; L.forEach(([o, c], i) => { K.t.push(end - (L.length - i) * iv); K.o.push(o); K.c.push(c); K.h.push(Math.max(o, c) + w); K.l.push(Math.min(o, c) - w); K.qv.push(1); }); return K; };
  window.n15Want = __n15Real.want; window.n15Scan = __n15Real.scan; n15Reset(); NC = []; localStorage.removeItem('finder-n15'); }"""
async def main():
    serve()
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); ctx = await b.new_context(viewport={"width": 1500, "height": 950}, color_scheme="dark"); await setup(ctx, crypto=False)
        pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if "NBB on 15m" in m.text else None)
        await pg.route_web_socket(re.compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), ct_handler(OPTS))
        await pg.goto("http://localhost:8765/"); await pg.evaluate("() => localStorage.setItem('finder-ctrader', JSON.stringify({ clientId: 'cid', clientSecret: 'sec', accessToken: 'tok' }))"); await pg.reload(); await ready(pg)
        q = pg.evaluate
        async def wait(js, secs=60):
            for _ in range(secs * 4):
                if await q(js): return True
                await asyncio.sleep(0.25)
            return False
        check("broker markets load", await wait("() => !MACRO.running && CT.state === 'ready' && MACRO.rows.some(r => r.symbol === 'CT:XAUUSD')", 200))
        print("1) the scan and the bell")
        await q(SEED); await q("() => { goPage('macroov'); n15Tick(); }")
        check("the scan reads every forex, metal, energy and index market", await wait("() => N15.bar === n15Bar() && !N15.busy"), await q("() => [N15.bar, N15.busy, Object.keys(N15.by).length]"))
        r = await q("() => ({ n: n15Rows().length, by: Object.keys(N15.by).length, skip: Object.keys(N15.by).some(s => /VIX|UST|BUND/.test(s)), h1: Object.keys(N15.h1).length, m15: __req.filter(x => / 15m$/.test(x)).length })")
        check("1H is read only for the 3 markets with a shape; bonds and the VIX stay out", r["by"] == r["n"] and r["n"] > 30 and not r["skip"] and r["h1"] == 3, r)
        g = await q("() => N15.by['CT:XAUUSD']"); check("Gold: a breakout long that passes all 7", g["full"] and g["dir"] == "Long" and g["n"] == 7, g)
        e = await q("() => [N15.by['CT:EURUSD'].state, N15.by['CT:EURUSD'].ready, N15.by['CT:GBPUSD'].state, N15.by['CT:USDJPY'].state]"); check("EUR/USD base ready, GBP/USD missed, USD/JPY not NBB", e == ["Basing", True, "Missed", "Not NBB"], e)
        nc = await q("() => NC.filter(n => /15m/.test(n.title)).map(n => [n.kind, n.title, n.detail, n.action, n.sym])")
        check("one alert, for Gold only, in plain words", len(nc) == 1 and nc[0][0] == "Setups" and nc[0][1] == "Gold: NBB long on 15m, all 7 checks pass" and "Matches your rules; not tested" in nc[0][2] and nc[0][3] == "chart", nc)
        await q("() => { N15.by = {}; N15.bar = 0; return n15Scan(); }"); check("a second read of the same candle doesn't ring again", await q("() => NC.filter(n => /15m/.test(n.title)).length") == 1)
        print("2) the Overview card, the tag and the Desk board")
        await q("() => n15Views()"); t = await q("() => document.getElementById('x15').innerText"); print("  ", t.replace("\n", " | "))
        names = await q("() => [...document.querySelectorAll('#x15 .fcnm')].map(e => e.textContent)"); check("the card: Gold first, then EUR/USD; misses stay out", names == ["Gold", "EUR/USD"], names)
        check("no odds claimed", "not tested" in t and "probab" not in t.lower(), t)
        await q("() => ncClearToasts()"); await (await pg.query_selector("#x15")).screenshot(path="n15_card.png")
        await q("() => goPage('macro')"); tags = await q("() => ['CT:XAUUSD','CT:EURUSD','CT:GBPUSD'].map(s => (document.querySelector(`#macroBody [data-s=\"${s}\"]`).innerText.match(/NBB 15m[^\\n]*/) || [''])[0])")
        check("tags on the market rows", "7/7" in tags[0] and "base ready" in tags[1] and tags[2] == "", tags)
        bl = await q("() => dkBoardRows('nbb15').map(x => [x.sym, x.play])"); check("Desk board, best first", [x[0] for x in bl] == ["CT:XAUUSD", "CT:EURUSD"] and "matches your rules" in bl[0][1], bl)
        print("3) the chart")
        await q("() => openInCharts('CT:XAUUSD')"); await wait("() => page === 'charts' && chActP() && chActP().t.length > 100"); await q("() => dkSetTf('15m')")
        ok = await wait("() => { chDirty = true; const P = chActP(); return P.tf === '15m' && P.t.length > 100 && P.n15Drawn; }"); d = await q("() => chActP().n15Drawn"); check("the base is boxed with one label", ok and d["txt"] == "NBB 15m · Breakout long · 7/7" and d["x1"] > d["x0"] and d["y1"] > d["y0"], d)
        geo = await q("() => { const P = chActP(), r = N15.by['CT:XAUUSD']; return [Math.round((P.n15Drawn.x1 - P.n15Drawn.x0) / (chX(P, P.t.at(-1)) - chX(P, P.t.at(-2)))), r.len, Math.abs(chY(P, r.hi) - P.n15Drawn.y0) < 1]; }"); check("the box is as wide as the base", geo[0] == geo[1] and geo[2], geo)
        await pg.click("#chN15"); t = await q("() => document.getElementById('chN15Pop').innerText"); print("  ", t.replace("\n", " | ")); check("the chip opens the 7 checks", await q("() => document.querySelectorAll('#chN15Pop .obchk li.ok').length") == 7 and "Entry" in t and "no odds" in t, t)
        await pg.screenshot(path="n15_chart.png")
        await pg.click("[data-n15on]"); check("the box can be hidden, and stays hidden", await wait("() => { chDirty = true; return chActP().n15Drawn === null; }", 5) and await q("() => JSON.parse(localStorage.getItem('finder-n15')).on") is False)
        await pg.click("[data-n15on]"); await pg.keyboard.press("Escape"); check("Escape closes it", await q("() => document.getElementById('chN15Pop').hidden"))
        await q("() => dkSetTf('1h')"); check("no box on 1H", await wait("() => { chDirty = true; const P = chActP(); return P.tf === '1h' && P.t.length > 50 && P.n15Drawn === null; }", 15)); await q("() => dkSetTf('15m')")
        await q("() => chSetSym('CT:USDJPY')"); check("not the pattern: it says so, with why", await wait("() => document.getElementById('chN15').textContent === 'Not NBB' && /base/.test(document.getElementById('chN15').title)", 15), await q("() => document.getElementById('chN15').textContent"))
        print("4) time passes, things fail")
        await q("() => { chSetSym('CT:XAUUSD'); window.n15Want = () => {}; window.n15Scan = async () => {}; window.__off = 900e3; n15Tick(); }")
        check("the next candle: the old answer stops showing everywhere", await q("() => document.getElementById('chN15').textContent === 'NBB 15m …' && n15List().length === 0 && n15Tag('CT:XAUUSD') === ''"), await q("() => document.getElementById('chN15').textContent"))
        await q("() => { window.n15Want = __n15Real.want; window.n15Scan = __n15Real.scan; window.__fail1h = true; N15.h1 = {}; NC = []; }"); r = await q("async () => { const r = await n15Load('CT:XAUUSD'); return [r.state, r.full, r.items.find(i => i.k === '1H trend').ok, NC.length]; }")
        check("1H couldn't be read: unknown, not a pass, no alert", r == ["Breakout", False, None, 0], r)
        r = await q("async () => { window.__fail1h = false; window.__off = 2 * 900e3; N15.by = {}; N15.h1 = {}; window.sleep; window.__late = { 'CT:XAUUSD': 1 }; const s0 = window.setTimeout; window.setTimeout = (f, ms, ...a) => s0(f, ms === 15e3 ? 50 : ms, ...a); await n15Scan(); window.setTimeout = s0; return [n15Fresh(N15.by['CT:XAUUSD']), N15.by['CT:XAUUSD'].full, NC.length]; }")
        check("the broker's candle arrives late: read again, and it rings", r == [True, True, 1], r)
        r = await q("async () => { window.sitWins = () => [{ kind: 'sit', ccy: 'USD', ev: 'cpi', label: 'CPI day', start: Date.now() - 36e5, end: Date.now() + 36e5, at: Date.now(), opp: Date.now() + 36e5 }]; N15.by = {}; localStorage.removeItem('finder-n15'); NC = []; const r = await n15Load('CT:XAUUSD'); window.sitWins = () => []; return [r.full, r.items.find(i => i.k === 'News').ok, NC.length]; }")
        check("a news sit-out: no pass, no alert", r == [False, False, 0], r)
        r = await q("async () => { const g = n15Load('CT:EURGBP'); n15Reset(); return [await g, Object.keys(N15.by).length]; }"); check("another account mid-read: the old prices are dropped", r == [None, 0], r)
        r = await q("async () => { window.__off = 6 * 36e5; const bar = N15.bar, n = Object.keys(N15.by).length; await n15Scan(); goPage('macroov'); renderN15(); return [N15.bar === bar && Object.keys(N15.by).length === n ? 0 : 1, document.getElementById('x15').innerText]; }"); check("outside Asia and London: no scan, and the card says when", r[0] == 0 and "Runs in Asia and London (9:00 AM – 7:00 PM PHT)" in r[1], r)
        print("5) phone")
        await q("async () => { window.__off = 3 * 900e3; await n15Scan(); n15Views(); }"); await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(1)
        await q("() => { goPage('macroov'); renderN15(); }"); await asyncio.sleep(0.5); check("the card fits", await q("() => [...document.querySelectorAll('#x15, #x15 *')].every(e => e.getBoundingClientRect().right <= innerWidth + 1)"))
        await q("() => { document.getElementById('x15').scrollIntoView({ block: 'center' }); ncClearToasts(); }"); await asyncio.sleep(0.4); await pg.screenshot(path="n15_ph_card.png")
        await q("() => phChartOpen('CT:XAUUSD')"); await wait("() => !document.getElementById('chN15').hidden && /7\\/7/.test(document.getElementById('chN15').textContent)", 20); await pg.click("#chN15"); await asyncio.sleep(0.3)
        box = await q("() => { const r = document.getElementById('chN15Pop').getBoundingClientRect(); return [r.left, r.right, r.top, r.bottom, innerWidth, innerHeight]; }"); check("the checks fit the screen", box[0] >= 0 and box[1] <= box[4] and box[2] >= 0 and box[3] <= box[5], box)
        check("and stay clear of the drawing strip", await q("() => { const s = document.getElementById('phStrip').getBoundingClientRect(); return !s.width || document.getElementById('chN15Pop').getBoundingClientRect().left >= s.right; }")); await q("() => ncClearToasts()")
        await pg.screenshot(path="n15_ph_chart.png")
        print("errors:", (errs + F) or "none"); await b.close()
asyncio.run(main())
