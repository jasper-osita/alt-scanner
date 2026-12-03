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

async def part2(pg, q, wait):
    print("2) header timeframe buttons and the bottom bar")
    check("session text, summer", await q("() => dkSessText(Date.UTC(2026, 6, 15, 5, 0))") == "London · 5h 00m left")
    check("session text, New York winter (an hour later in PHT)", await q("() => dkSessText(Date.UTC(2026, 11, 15, 5, 0))") == "London · 6h 00m left")
    check("between sessions", await q("() => dkSessText(Date.UTC(2026, 6, 15, 21, 30))") == "Next: Asia in 2h 30m")
    r = await q("""() => { const now = Date.UTC(2026, 10, 28, 4, 0), H = 3600e3, t = []; for (let i = 240; i >= 0; i--) { const x = now - i * H, d = sessD(x).getUTCDay(); if (d !== 0 && d !== 6) t.push(x); }
      const keys = [...new Set(t.map(tdKey))];
      return [dkRangeStart('1D', now, t) === tdStart(tdKey(now)), dkRangeStart('5D', now, t) === tdStart(keys.at(-5)), dkRangeStart('5D', now, t.slice(-30)) === null,
        dkRangeStart('1M', now, t) === Date.UTC(2026, 9, 28, 4, 0), dkRangeStart('YTD', now, t) === Date.UTC(2025, 11, 31, 16, 0), dkRangeStart('1Y', now, t) === Date.UTC(2025, 10, 28, 4, 0), dkRangeStart('All', now, t) === t[0]]; }""")
    check("range starts", r == [True] * 7, r)
    await q("() => { CH.layout = '1'; chApplyLayout(); chSetSym('BTCUSDT'); }"); await wait("() => chVis()[0].sym === 'BTCUSDT' && chVis()[0].t.length > 50")
    await pg.click('#dkTf [data-dtf="15m"]'); await wait("() => chActP().tf === '15m' && chActP().t.length > 50")
    check("timeframe button sets the active chart", await q("() => chActP().pane.querySelector('.chtf').value === '15m' && document.querySelector('#dkTf [data-dtf=\"15m\"]').getAttribute('aria-pressed') === 'true'"))
    await pg.click('#dkBar [data-dr="1M"]'); await wait("() => chActP().t.length >= 2800", 60); await asyncio.sleep(0.5)
    check("1M loads older candles and shows the month", await q("() => { const P = chActP(), r = P.chart.timeScale().getVisibleLogicalRange(), s = dkRangeStart('1M', Date.now(), P.t); return Math.abs(P.t[Math.max(0, Math.ceil(r.from))] - s) <= 900e3 && r.to >= P.t.length - 2; }"))
    n = await q("() => chActP().t.length"); await pg.click('#dkBar [data-dr="All"]'); await asyncio.sleep(1.5)
    st = "() => { const P = chActP(), r = P.chart.timeScale().getVisibleLogicalRange(); return [P.t.length, Math.round(r.from * 10) / 10, Math.round(r.to * 10) / 10]; }"
    r = await q(st)
    check("All on 15m shows everything loaded and loads no more", r[0] < n + 50 and r[1] <= 0.5 and r[2] >= r[0] - 2, [n] + r)
    await pg.click('#dkBar [data-dsc="log"]'); await asyncio.sleep(0.8); await pg.click('#dkBar [data-dsc="log"]'); await asyncio.sleep(1.2)
    r1 = await q(st)
    check("log on and off after All: no more loaded, the first candle still in view", r1[0] == r[0] and r1[1] <= 0, [r[0]] + r1)
    box = await pg.locator(f"#chCv{await q('() => chActP().i')}").bounding_box(); x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    await pg.mouse.click(x, y); await asyncio.sleep(0.3)
    await q("() => { const P = chActP(), n = P.t.length, c = P.c[n - 1]; chBar(P, { t: P.t[n - 1] + CH_IV[P.tf], o: c, h: c * 1.001, l: c * 0.999, c, v: 1 }); }"); await asyncio.sleep(1.5)
    r2 = await q(st)
    check("a plain click, then a new candle: still no more loaded", r2[0] == r[0] + 1 and r2[1] <= 1.5, [r[0]] + r2)
    await pg.mouse.move(x, y); await pg.mouse.down(); await pg.mouse.move(x + 150, y, steps=5); await pg.mouse.up()
    check("after you scroll, older candles load as before", await wait(f"() => chActP().t.length >= {r2[0]} + 400", 15), [r2[0], await q(st)])
    await pg.click('#dkTf [data-dtf="1m"]'); await wait("() => chActP().tf === '1m' && chActP().t.length > 50")
    done = await q("() => Promise.race([dkRange('1Y').then(() => true), new Promise(r => setTimeout(() => r(false), 90000))])")
    check("a range past the 5000-candle cap stops and shows everything", done and await q("() => { const P = chActP(), r = P.chart.timeScale().getVisibleLogicalRange(); return P.t.length <= 5000 && r.from <= 0.5; }"))
    c1 = await q("() => document.getElementById('dkClock').textContent"); await asyncio.sleep(1.2); c2 = await q("() => document.getElementById('dkClock').textContent")
    check("clock ticks", bool(re.match(r"^\d\d:\d\d:\d\d PHT$", c1)) and c1 != c2, [c1, c2])
    await pg.click('#dkBar [data-dsc="log"]'); check("log scale", await q("() => chCS().scMode === 1"))
    await pg.click('#dkBar [data-dsc="log"]'); check("log off again", await q("() => chCS().scMode === 0"))
    await pg.click('#dkTf [data-dtf="15m"]')

async def part3(pg, q, wait):
    print("3) Sell and Buy always on (Quick trade, one compact line)")
    sent = lambda: [p for t, p in CT_TRADE["log"] if t == 2106]
    await q("() => { document.getElementById('exF').value = 'mexc'; trSave({ ...trCfg(), acct: '777' }); goPage('macro'); macroScan(true); }")
    await wait("() => !MACRO.running && MACRO.rows.some(r => r.ct)", 200)
    await q("() => { tbActivate(tbOpenChart('CT:XAUUSD', { reuse: true }).id); CH.layout = '1'; chApplyLayout(); }")
    check("Sell/Buy show by themselves", await wait("() => CTT.state === 'ready' && !!document.getElementById('qtBox')", 40))
    await wait("() => { const x = cttSym('CT:XAUUSD'); return x && (CTT.spots[x.symbolId] || {}).bid > 0; }", 20); await asyncio.sleep(1)
    r = await q("() => { const b = document.getElementById('qtBox'); return [b.classList.contains('compact'), !!(document.getElementById('qtSpread').textContent.trim()), /demo/i.test(document.getElementById('qtVenue').textContent)]; }")
    check("one compact line with the spread and where the order goes", r == [True, True, True], r)
    # the indicator legend (20/50/100) and the OHLC line stay in sight and clickable below the box: elementFromPoint isn't the box
    CLEAR = lambda i: q(f"""() => {{ const P = chVis()[{i}], row = P && P.wrap.querySelector('.chind > .chil:not(.osc) .chir'); if (!row) return 'no legend row';
      const pt = el => {{ const b = el.getBoundingClientRect(), e = document.elementFromPoint(b.left + Math.min(8, b.width / 2), b.top + b.height / 2); return !!e && !e.closest('#qtBox') && el.contains(e); }};
      return [pt(row), pt(document.getElementById('chLeg' + P.i))]; }}""")
    async def hover_ctl(i):                         # hover the first legend row: its hide / settings / remove buttons show and are on top
        xy = await q(f"() => {{ const r = chVis()[{i}].wrap.querySelector('.chind > .chil:not(.osc) .chir').getBoundingClientRect(); return [r.left + 10, r.top + r.height / 2]; }}")
        await pg.mouse.move(xy[0], xy[1]); await asyncio.sleep(0.3)
        ok = await q(f"() => {{ const b = chVis()[{i}].wrap.querySelector('.chind > .chil:not(.osc) .chir .chia button'), r = b.getBoundingClientRect(), e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return r.width > 0 && !!e && b.contains(e); }}")
        await pg.mouse.move(5, 5); return ok
    r = await CLEAR(0); check("compact: the indicator legend and the OHLC line aren't under the box", r == [True, True], r)
    check("compact: the legend's hover controls show and can be clicked", await hover_ctl(0))
    QL = "() => [qtLines(CH.sym, chCS()).map(l => l.role).join(), (chVis()[0].bk || []).filter(b => b.key.startsWith('qt:')).map(b => b.key).join()]"
    r = await q(QL); check("no Quick trade lines on the chart while compact (none to drag)", r == ["", ""], r)
    check("demo asks twice from now on", await q("() => QT.cfDemo === true && localStorage.getItem('finder-qt-cfdemo-v1') !== null"))
    n = len(sent()); await q("() => document.querySelector('#qtBox [data-qs=\"buy\"]').click()"); await asyncio.sleep(1)
    check("first click only arms (no order), the box opens up", len(sent()) == n and await q("() => !!QT.armed && !document.getElementById('qtBox').classList.contains('compact')"))
    ok = await wait("() => qtLines(CH.sym, chCS()).map(l => l.role).join() === 'entry,sl,tp' && (chVis()[0].bk || []).some(b => b.key === 'qt:entry')", 3)
    check("after the first Buy click the entry, stop and target lines show; still no order", ok and len(sent()) == n, await q(QL))
    r = await CLEAR(0); check("full box: the indicator legend and the OHLC line aren't under it", r == [True, True], r)
    await q("() => { QT.armed = null; document.getElementById('qtGear').click(); }"); await asyncio.sleep(0.4)
    r = await CLEAR(0); check("gear open (full box): legend and OHLC line clear, controls work", r == [True, True] and await hover_ctl(0), r)
    await q("() => document.getElementById('qtGear').click()")
    await q("() => { QT.armed = null; qtUpdate(); }")
    await q("() => { CH.layout = '2c'; chApplyLayout(); }"); await wait("() => chVis().length === 2 && chVis().every(P => P.t.length > 20)", 30); await asyncio.sleep(1.5)
    r = await q("() => chVis().map(P => { const r = P.wrap.querySelector('.chind > .chil:not(.osc) .chir'); return r ? Math.round(r.getBoundingClientRect().top - P.wrap.getBoundingClientRect().top) : null; })")
    r0 = await CLEAR(0)
    check("two charts: the legend under the box moves down, the other chart's stays put", r0 == [True, True] and r[1] is not None and r[1] < 12 and r[0] > 40, [r0, r])
    check("two charts: the other chart's legend controls work", await hover_ctl(1))
    await q("() => { CH.layout = '1'; chApplyLayout(); }"); await wait("() => chVis().length === 1 && chVis()[0].t.length > 20", 30)
    await q("() => document.getElementById('chQtBtn').click()"); check("toolbar button hides it, remembered", await q("() => !document.getElementById('qtBox') && CH.qtHide === true && lsGet('finder-charts').qtHide === true"))
    await q("() => document.getElementById('chQtBtn').click()"); await wait("() => !!document.getElementById('qtBox')")
    await q("() => rpEnter()"); check("not in replay", await wait("() => !document.getElementById('qtBox')", 5)); await q("() => rpExit()")
    await wait("() => !!document.getElementById('qtBox')", 10); await q("() => document.getElementById('qtX').click()"); await asyncio.sleep(1.5)
    check("the box's × hides it too, and it stays hidden", await q("() => !document.getElementById('qtBox') && CH.qtHide === true"))
    await q("() => document.getElementById('chQtBtn').click()"); await wait("() => !!document.getElementById('qtBox')")
    await q("() => goPage('macroov')"); await asyncio.sleep(1); check("not on the Overview chart", await q("() => !document.getElementById('qtBox')"))
    check("outside desk mode no legend is moved", await q("() => CHP.every(P => !P.wrap || !P.wrap.style.getPropertyValue('--dkqt'))"))
    await q("() => { QT.cfDemo = false; qtSave(); }"); await pg.reload(); await ready(pg)
    check("turning demo confirm off sticks", await q("() => QT.cfDemo === false"))

PARTS = [part1, part2, part3]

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
