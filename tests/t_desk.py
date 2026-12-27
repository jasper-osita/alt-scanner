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
    check("icon strip", icons == ["Watchlist", "Alerts", "Scanner boards", "Economic calendar", "News and fundamentals", "Day forecast", "Order ticket"], icons)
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
    # the watchlist's › (and the Data tab's) closes the panel in desk mode; the old "hide the watchlist" setting (CH.wl) is left as it was
    WLS = "() => [DK.panel, CH.wl, (lsGet('finder-charts') || {}).wl, !!document.getElementById('chWLOpen'), !!document.querySelector('#chWL .chwr')]"
    wl0 = await q(WLS); await pg.click('#chWLHide'); await asyncio.sleep(0.3); a = await q(WLS)
    await pg.click('#dkStrip [data-dkp="wl"]'); await pg.click('#chWL [data-side="data"]'); await pg.click('#chSideHide'); await asyncio.sleep(0.3); b = await q(WLS)
    await pg.click('#dkStrip [data-dkp="wl"]'); await pg.click('#chWL [data-side="wl"]')
    check("the watchlist's › closes the panel and leaves CH.wl alone", wl0[:2] == ["wl", True] and a == [None, True, wl0[2], False, False] and b == a, [wl0, a, b])
    async def drag_grip(dx):
        g = await q("() => { const r = document.getElementById('dkGrip').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }")
        await pg.mouse.move(g[0], g[1]); await pg.mouse.down(); await pg.mouse.move(g[0] + dx, g[1], steps=8); await pg.mouse.up(); await asyncio.sleep(0.3)
        return await q("() => [DK.w, lsGet('finder-desk').w, Math.round(document.getElementById('chWL').getBoundingClientRect().width)]")
    w1 = await q("() => DK.w"); wide = await drag_grip(-500); narrow = await drag_grip(450)
    check("the panel width stops at 600 and 240 px", wide[:2] == [600, 600] and abs(wide[2] - 600) <= 2 and narrow[:2] == [240, 240] and abs(narrow[2] - 240) <= 2, [w1, wide, narrow])
    await q(f"() => {{ DK.w = {w1}; dkSave(); dkSync(); }}")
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
    # the full box and its lines stay from the first click until the market changes, × or the order is sent; after 5 s the confirm only un-arms
    FULL = "() => { const b = document.getElementById('qtBox'); return b ? [!b.classList.contains('compact'), qtLines(CH.sym, chCS()).map(l => l.role).join(), (chVis()[0].bk || []).some(b => b.key === 'qt:sl')] : 'no box'; }"
    await asyncio.sleep(5.3)
    a = await q("() => [!(QT.armed && QT.armed.until > Date.now()), document.getElementById('qtBuyL').textContent]"); f = await q(FULL)
    check("5 s later the confirm has un-armed, but the full box and its lines stay (no order)", a[0] and "again" not in a[1] and f == [True, "entry,sl,tp", True] and len(sent()) == n, [a, f])
    await q("() => { const L = qtLevels(CH.sym, QT.side); window.__slD = L.slD; qtDrop('sl', L.buy ? L.e - L.slD * 1.5 : L.e + L.slD * 1.5); }"); await asyncio.sleep(0.6)
    f = await q(FULL); d = await q("() => +(qtLevels(CH.sym, QT.side).slD / window.__slD).toFixed(2)")
    check("after a stop line is dragged and let go, the full box and its lines stay, at the new stop", f == [True, "entry,sl,tp", True] and d == 1.5 and len(sent()) == n, [f, d])
    EUR = "() => CH.sym === 'CT:EURUSD' && chVis()[0].sym === 'CT:EURUSD' && chVis()[0].t.length > 20 && !!document.getElementById('qtBox')"   # loaded: its lines (if any) drawn
    await q("() => chSetSym('CT:EURUSD')"); await wait(EUR, 30); await asyncio.sleep(0.8); a = await q(FULL)
    await q("() => chSetSym('CT:XAUUSD')"); await wait("() => chVis()[0].sym === 'CT:XAUUSD' && chVis()[0].t.length > 20", 30); await asyncio.sleep(0.8); b = await q(FULL)
    check("a new market: back to one compact line with no lines, and still compact back on the first market", a == [False, "", False] and b == [False, "", False], [a, b])
    tid = await q("() => TB.active"); await q("() => document.querySelector('#qtBox [data-qs=\"buy\"]').click()"); await asyncio.sleep(0.3); f0 = await q(FULL)
    t2 = await q("() => { const t = tbOpenChart('CT:EURUSD'); tbActivate(t.id); return t.id; }"); await wait(EUR, 30); await asyncio.sleep(0.8); a = await q(FULL)
    await q(f"() => {{ tbActivate('{tid}'); tbClose('{t2}'); }}"); await wait("() => CH.sym === 'CT:XAUUSD' && chVis()[0].sym === 'CT:XAUUSD' && chVis()[0].t.length > 20", 30); await asyncio.sleep(0.8); b = await q(FULL)
    check("a chart tab with another market: compact there, and compact back on the first tab", f0[0] and a == [False, "", False] and b == [False, "", False] and len(sent()) == n, [f0, a, b])
    await q("() => document.querySelector('#qtBox [data-qs=\"buy\"]').click()"); await asyncio.sleep(5.3); a = await q(FULL)
    await q("() => document.getElementById('qtX').click()"); await asyncio.sleep(0.6)
    await q("() => document.getElementById('chQtBtn').click()"); await wait("() => !!document.getElementById('qtBox')", 10); await asyncio.sleep(0.6); b = await q(FULL)
    check("× closes it; shown again it's one compact line", a == [True, "entry,sl,tp", True] and b == [False, "", False] and len(sent()) == n, [a, b])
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

async def part4(pg, q, wait):
    print("4) Today's read, and the Alerts, Calendar and News panels")
    if not await q("() => MACRO.rows.some(r => r.ct)"): await q("() => { if (!MACRO.running) macroScan(true); }")    # part 3's reload: the forex scan again
    await wait("() => !MACRO.running && MACRO.rows.some(r => r.ct)", 200)
    await q("() => tbActivate(tbOpenChart('CT:XAUUSD', { reuse: true }).id)"); await wait("() => document.body.classList.contains('desk') && chVis()[0].sym === 'CT:XAUUSD' && chVis()[0].t.length > 20", 40)
    g = await q("() => { const c = fundCardsData().find(c => c.k === 'Gold'); return c && c.sym ? [c.sym, c.v[1]] : null; }")
    check("Today's read for Gold", bool(g) and g[1] in await q(f"() => dkReadHTML('{g[0]}')"), g)
    check("nothing for a market Fundamentals and Trading day don't cover", await q("() => dkReadHTML('ZZZUSDT') === ''"))
    check("Today's read at the foot of the Watchlist", await q("() => { dkOpen('wl'); chWLRender(); const r = document.querySelector('#chWL .dkread'); return !!r && !r.nextElementSibling && /Today's read/i.test(r.textContent); }"))
    await q("() => { CHA = [{ id: 'a1', sym: 'ETHUSDT', tf: '15m', L: { k: 'price' }, op: 'cross', R: { k: 'val', v: 1 }, trig: 'once', on: true }, { id: 'a2', sym: CH.sym, tf: '15m', L: { k: 'price' }, op: 'cross', R: { k: 'val', v: 2 }, trig: 'once', on: true }]; chaSave(); dkOpen('alerts'); }")
    check("Alerts: this market's first, with on/off and delete", await q("() => { const rows = [...document.querySelectorAll('#chWL [data-caid]')]; return rows[0].dataset.caid === 'a2' && !!document.querySelector('#chWL [data-ca=\"tog\"]') && !!document.querySelector('#chWL [data-ca=\"rm\"]'); }"))
    check("the column is labelled for the open panel", await q("() => document.getElementById('chWL').getAttribute('aria-label') === 'Alerts'"))
    await q("() => document.querySelector('#chWL [data-caid=\"a2\"] [data-ca=\"tog\"]').click()")
    check("on/off from the panel", await q("() => CHA.find(a => a.id === 'a2').on === false && document.querySelector('#chWL [data-caid=\"a2\"]').classList.contains('off')"))
    await q("() => document.querySelector('#chWL [data-caid=\"a1\"] [data-ca=\"rm\"]').click()")
    check("delete from the panel", await q("() => !CHA.some(a => a.id === 'a1') && !document.querySelector('#chWL [data-caid=\"a1\"]')"))
    check("the Chart alerts dialog still lists and binds its rows", await q("() => { chaList(); const ok = !!document.querySelector('#chaListB [data-aid=\"a2\"] [data-ca=\"tog\"]'); chModalClose(); return ok; }"))
    r = await q("""() => { window.__calOrig = CAL.items; const now = Date.now(), day = 864e5, k = ms => phtDayKey(ms); CAL.items = [{ id: 'e1', at: now + 2 * 3600e3, ccy: 'USD', title: 'GDP', impact: 'High', forecast: '2%', previous: '1%' }, { id: 'e2', at: now + 3600e3, ccy: 'USD', title: 'Low thing', impact: 'Low' },
      { id: 'e3', at: now + day, ccy: 'EUR', title: 'CPI', impact: 'Medium' }, { id: 'e4', at: now + 3 * day, ccy: 'JPY', title: 'Later', impact: 'High' }];
      return dkCalItems(now).map(x => x.id).filter(id => id.startsWith('e')); }""")
    check("Calendar: today and tomorrow, medium and high, in time order", r == ["e1", "e3"], r)
    await q("() => dkOpen('cal')")
    r = await q("() => { const t = document.getElementById('chWL').innerText; return [/GDP/.test(t), /CPI/.test(t), !/Low thing/.test(t), /Forecast 2%/.test(t), /in (2h 0m|1h 59m)/.test(t), !!document.querySelector('#chWL [data-dkcal]')]; }")
    check("Calendar panel: events with forecast and countdown, and Open the calendar", r == [True] * 6, r)
    await q("() => { window.__fbOrig = fbOpen; window.__newsOrig = FUND.news; FUND.news = { at: Date.now(), items: [{ title: 'Gold jumps on Fed cut bets', link: 'https://x/1', t: Date.now() - 60e3, src: 'T', tag: 'GOLD' }, { title: 'Older story', link: 'https://x/2', t: Date.now() - 3600e3, src: 'T', tag: '' }] }; window.__fb = null; window.fbOpen = fbOpen = k => { window.__fb = k; }; dkOpen('news'); }")
    check("News: newest first", await q("() => document.querySelector('#chWL .dknews').innerText.indexOf('Gold jumps') < document.querySelector('#chWL .dknews').innerText.indexOf('Older story')"))
    await q("() => document.querySelector('#chWL .dknews [data-ni=\"0\"]').click()"); check("a headline opens its market's brief", await q("() => window.__fb === 'Gold'"))
    # each tag opens its own market's brief; the chart's own market's brief first when its tags include the headline's; MACRO: the chart's market's brief, else the story
    HL = """tag => { window.__fb = null; window.__open = null; FUND.news = { at: Date.now(), items: [{ title: 'A story', link: 'https://x/' + tag, t: Date.now() - 60e3, src: 'T', tag }] }; dkPanelRender();
      document.querySelector('#chWL .dknews [data-ni="0"]').click(); return [window.__fb, window.__open]; }"""
    await q("() => { window.__wo = window.open; window.open = u => { window.__open = u; return null; }; tbActivate(tbOpenChart('ETHUSDT', { reuse: true }).id); }")
    await wait("() => tbSameMkt(CH.sym, 'ETHUSDT') && !!document.querySelector('#chWL .dknews')", 20)
    T = {"GOLD": "Gold", "NDX": "Nasdaq 100", "OIL": "WTI crude", "JPY": "USD/JPY", "EUR": "EUR/USD", "GBP": "GBP/USD", "USD": "US dollar", "FED": "US dollar", "CRYPTO": "Bitcoin"}
    r = {t: await pg.evaluate(HL, t) for t in list(T) + ["MACRO", ""]}
    check("each tag opens its market's brief (a chart with no brief of its own)", all(r[t] == [T[t], None] for t in T), r)
    check("a USD headline doesn't open Gold", r["USD"][0] != "Gold", r["USD"])
    check("MACRO, or no tag, on a market without a brief: the story opens", r["MACRO"] == [None, "https://x/MACRO"] and r[""] == [None, "https://x/"], [r["MACRO"], r[""]])
    await q("() => tbActivate(tbOpenChart('CT:XAUUSD', { reuse: true }).id)"); await wait("() => CH.sym === 'CT:XAUUSD' && !!document.querySelector('#chWL .dknews')", 20)
    r = {t: await pg.evaluate(HL, t) for t in ["MACRO", "FED", "OIL", "EUR"]}
    check("on a Gold chart: MACRO and FED open Gold's brief, OIL and EUR their own", r == {"MACRO": ["Gold", None], "FED": ["Gold", None], "OIL": ["WTI crude", None], "EUR": ["EUR/USD", None]}, r)
    await q("() => { window.open = window.__wo; FUND.news = { at: Date.now(), items: [{ title: 'Older story', link: 'https://x/2', t: Date.now() - 3600e3, src: 'T', tag: '' }] }; dkPanelRender(); }")
    # carry-overs: dkSync doesn't redraw an unchanged panel; a redraw (the 15 s refresh) keeps the scroll and the focused control
    check("dkSync leaves an unchanged panel alone", await q("() => { const n = document.querySelector('#chWL .dknews'); n.dataset.keep = '1'; dkSync(); return document.querySelector('#chWL .dknews').dataset.keep === '1'; }"))
    r = await q("""() => { FUND.news.items = Array.from({ length: 30 }, (_, i) => ({ title: 'Story ' + i, link: 'https://x/' + i, t: Date.now() - i * 60e3, src: 'T', tag: '' })); dkPanelRender();
      const el = document.getElementById('chWL'); el.scrollTop = 200; const a = el.querySelector('[data-ni="12"]'); a.focus({ preventScroll: true }); dkPanelRender();
      return [el.scrollTop, document.activeElement && document.activeElement.dataset.ni, el.scrollHeight > el.clientHeight + 200]; }""")
    check("a redraw keeps the panel's scroll and focus", r == [200, "12", True], r)
    await q("() => { dkOpen('wl'); const b = tbOpenChart('BTCUSDT', { reuse: true }); tbActivate(b.id); }")
    check("the panel follows the chart tab's market", await q("() => { const d = document.createElement('div'); d.innerHTML = dkReadHTML(CH.sym); const el = document.querySelector('#chWL .dkread'); return CH.sym === 'BTCUSDT' && (el ? el.textContent : '') === d.textContent; }"))
    check("the Watchlist gets its own label back", await q("() => document.getElementById('chWL').getAttribute('aria-label') === 'Chart watchlist'"))
    await q("() => { dkOpen('alerts'); chaAdd({ id: 'a3', sym: 'BTCUSDT', tf: '15m', L: { k: 'price' }, op: 'cross', R: { k: 'val', v: 3 }, trig: 'once', on: false }); }")
    check("a new alert shows at once, this market's first", await q("() => document.querySelector('#chWL [data-caid]').dataset.caid === 'a3'"))
    await q("() => tbActivate(tbOpenChart('CT:XAUUSD', { reuse: true }).id)")
    check("Alerts follow the tab's market", await q("() => CH.sym === 'CT:XAUUSD' && document.querySelector('#chWL [data-caid]').dataset.caid === 'a2'"))
    tid = await q("() => TB.active"); await q("() => document.querySelector('#chWL .chaRow.dkgo[data-caid=\"a3\"]').click()")
    check("a click on another market's alert opens it in this tab", await wait(f"() => TB.active === '{tid}' && tbSameMkt(CH.sym, 'BTCUSDT') && tbFind('{tid}').ch.sym === CH.sym", 5))
    check("…and the panel follows", await q("() => document.querySelector('#chWL [data-caid]').dataset.caid === 'a3'"))
    await q("() => { window.fbOpen = fbOpen = window.__fbOrig; CAL.items = window.__calOrig; FUND.news = window.__newsOrig; }")    # later parts see the real ones again
    check("the brief, calendar and headlines are back", await q("() => fbOpen === window.__fbOrig && !CAL.items.some(x => /^e\\d$/.test(x.id))"))

async def part5(pg, q, wait):
    print("5) The Boards panel, Scanner hits in the drawer, and Show beside a chart instead")
    await q("() => { DK.panel = null; data = null; dkOpen('boards'); }"); await asyncio.sleep(0.3)
    check("no scan yet: a plain note", "Run a scan" in await q("() => document.getElementById('chWL').innerText"))
    await q("() => run()"); await wait("() => !document.getElementById('runBtn').disabled && data && data.all.length", 200)
    await q("() => goPage('day')"); await asyncio.sleep(0.5); n = await q("() => document.querySelectorAll('#dayBoard .row').length")
    check("Day trade rows match the board", await q("() => dkBoardRows('day').length") == n and n > 0, n)
    await q("() => goPage('charts')"); await q("() => { DK.board = 'day'; dkOpen('boards'); }")
    s = await q("() => { const r = document.querySelector('#chWL [data-dks]'); r.click(); return r.dataset.dks; }"); n0 = await q("() => TB.list.length")
    check("a click changes this tab's market", await q(f"() => CH.sym === '{s}' && TB.list.length === {n0}"))
    await pg.click("#chWL [data-dks] >> nth=1", modifiers=["Control"])
    check("Ctrl-click opens a new chart tab", await q(f"() => TB.list.length === {n0} + 1"))
    await q("() => { twSave({ tab: 'hits', open: true }); twRender(); }")
    check("Scanner hits in the drawer", await q("() => !!document.querySelector('#trWatch [data-twt=\"hits\"]') && document.querySelectorAll('#twBody [data-dks]').length === dkHits().length && dkHits().length > 0"))
    s = await q("() => document.querySelectorAll('#twBody [data-dks]')[2].dataset.dks")
    await pg.click("#twBody [data-dks] >> nth=2"); await q("() => { document.getElementById('twSum').textContent = 'STALE'; }"); await asyncio.sleep(1.5)
    r = await q(f"""() => {{ const f = document.querySelector('#twBody [data-dks]'), on = document.querySelector('#twBody tr.on');
      return [CH.sym === '{s}', !!f && f.dataset.dks === CH.sym, !!on && on.dataset.dks === CH.sym, document.getElementById('twSum').textContent !== 'STALE']; }}""")
    check("a click on a hit: this market first and highlighted, and the drawer keeps refreshing", r == [True] * 4, r)
    n1 = await q("() => TB.list.length")
    other = lambda sel: q(f"() => [...document.querySelectorAll('{sel}')].map(x => x.dataset.dks).filter(x => !tbSameMkt(x, CH.sym))[1]")
    for how, n in [("double-click", 2), ("triple-click", 3)]:          # cTrader habit: double-click a symbol to open it; no mouse press may leave the drawer paused
        s = await other("#twBody [data-dks]"); sel = f'#twBody [data-dks="{s}"]'
        if n == 2: await pg.dblclick(sel)
        else: await pg.click(sel, click_count=3)
        await q("() => { document.getElementById('twSum').textContent = 'STALE'; }"); await asyncio.sleep(1.5)
        r = await q(f"() => [CH.sym, TB.list.length === {n1}, !document.getElementById('trWatch').contains(document.activeElement), document.getElementById('twSum').textContent !== 'STALE']")
        check(f"a {how} on a hit picks it once, no extra tab, and the drawer keeps refreshing", r == [s, True, True, True], [s, r])
    s = await other("#chWL [data-dks]"); await pg.dblclick(f'#chWL [data-dks="{s}"]'); await asyncio.sleep(1.5)
    r = await q(f"() => [CH.sym, TB.list.length === {n1}]")
    check("a double-click on a Boards panel row ends on that market, no extra tab", r == [s, True], [s, r])
    await pg.focus('#trWatch [data-twt="hits"]')
    for _ in range(12):
        if await q("() => document.activeElement.matches('#twBody [data-dks]') && !tbSameMkt(document.activeElement.dataset.dks, CH.sym)"): break
        await pg.keyboard.press("Tab")
    s = await q("() => document.activeElement.matches('#twBody [data-dks]') ? document.activeElement.dataset.dks : null")
    await pg.keyboard.press("Enter"); await asyncio.sleep(0.5)
    check("keyboard: Tab to a hit and Enter picks it", bool(s) and await q(f"() => CH.sym === '{s}'"), s)
    await q("() => document.activeElement.blur()")
    # Scanner hits take forex, metals and index momentum hits whatever tab the Forex momentum page was left on; the Boards panel keeps following that tab
    r = await q("""() => { const was = XMOMO_TAB; XMOMO_TAB = 'all'; const all = dkBoardList('xmomo') || [], per = {}; all.forEach(x => { const k = xClassOf(x.r); per[k] = (per[k] || 0) + 1; });
      XMOMO_TAB = 'cmd'; const H = dkHits(), one = dkBoardList('xmomo') || []; DK.board = 'xmomo'; dkOpen('boards'); dkPanelRender(); twSave({ tab: 'hits', open: true }); twRender();
      const panel = [...document.querySelectorAll('#chWL [data-dks]')].map(r => r.dataset.dks), drawer = [...document.querySelectorAll('#twBody [data-dks]')].map(r => r.dataset.dks);
      const out = [per, all.filter(x => xClassOf(x.r) !== 'cmd').length > 0, all.every(x => H.some(h => tbSameMkt(h.sym, x.sym))), all.every(x => drawer.some(s => tbSameMkt(s, x.sym))),
        one.length === (per.cmd || 0) && one.every(x => xClassOf(x.r) === 'cmd'), panel.length === one.length && panel.every(s => one.some(x => x.sym === s))];
      XMOMO_TAB = was; dkPanelRender(); return out; }""")
    check("Forex momentum left on Commodities: Scanner hits still have its forex and index hits; the Boards panel shows Commodities only", r[1:] == [True] * 5, r)
    await q("() => { window.__mr = MACRO.rows; MACRO.rows = []; DK.board = 'xmomo'; dkPanelRender(); }")
    check("forex board before the forex scan: a note", "Open Forex, metals" in await q("() => document.getElementById('chWL').innerText"))
    await q("() => { MACRO.rows = window.__mr; MACRO.by = Object.fromEntries(MACRO.rows.map(r => [r.symbol, r])); }")
    await q("() => goPage('day')"); await pg.click('[data-page="day"] [data-beside="day"]')
    check("Show beside a chart instead", await q("() => page === 'charts' && !TB.list.some(t => t.page === 'day') && DK.panel === 'boards' && DK.board === 'day'"))
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(0.6)
    r = await q("() => { twSave({ tab: 'hits', open: true }); const el = twMount(); twRender(); return el ? [...el.querySelectorAll('[data-twt]')].map(b => b.dataset.twt + (b.classList.contains('on') ? '*' : '')) : null; }")
    check("phones: the Trade watch keeps its three tabs, a saved Scanner hits shows Positions", r == ["pos*", "ord", "hist"], r)
    await pg.set_viewport_size({"width": 1440, "height": 900}); await asyncio.sleep(0.6)

async def part6(pg, q, wait):
    print("6) The order ticket in the panel (the Trade page's own, moved; never a copy)")
    sent = lambda: [p for t, p in CT_TRADE["log"] if t == 2106]; n = len(sent())
    IN = "() => !!document.querySelector('#chWL .trticket') && document.querySelectorAll('.trticket').length === 1 && DK.ticketIn"
    HOME = "() => !!document.querySelector('#tradePage .trticket') && !document.querySelector('#chWL .trticket') && !DK.ticketIn && !document.getElementById('dkTkHome')"
    await q("() => { tbActivate(tbOpenChart('CT:XAUUSD', { reuse: true }).id); dkOpen('ticket'); }"); await asyncio.sleep(0.5)
    check("the ticket sits in the panel on the chart's market", await q(IN + " && TR.sym === 'CT:XAUUSD'"))
    check("the Trade page says the ticket is beside your chart", await q("() => /beside your chart/i.test(document.getElementById('tradePage').textContent)"))
    tid = await q("() => TB.active")
    await q("() => chSetSym('CT:EURUSD')"); check("it follows the chart's market", await wait("() => TR.sym === 'CT:EURUSD'", 10))
    # carry-over: the 15 s refresh never redraws or re-hosts the ticket (a caret in it stays put)
    r = await q("""() => { const t = document.querySelector('#chWL .trticket'), i = document.getElementById('trSize'); i.value = '0.37'; i.focus(); i.setSelectionRange(2, 2); dkPanelTick(); dkSync();
      return [document.querySelector('#chWL .trticket') === t, document.activeElement === i, i.selectionStart, i.value, DK_TICK.has('ticket')]; }""")
    check("the 15 s refresh leaves the ticket alone (focus and caret kept)", r == [True, True, 2, "0.37", False], r)
    await q("() => { document.activeElement.blur(); document.getElementById('trSize').value = ''; }")
    await q("() => tbActivate(tbOpenChart('CT:XAUUSD', { reuse: true }).id)")
    check("another chart tab: the ticket follows its market at once", await q(IN + " && TR.sym === 'CT:XAUUSD' && CH.sym === 'CT:XAUUSD'"))
    await q(f"() => tbActivate('{tid}')"); check("…and back", await q(IN + " && TR.sym === 'CT:EURUSD'"))
    await q("() => { document.getElementById('trPrice').value = '1.2345'; }")
    await q("() => goPage('trade')"); await asyncio.sleep(0.3)
    check("on the Trade page it's back there, half-typed order kept", await q(HOME + " && page === 'trade' && document.getElementById('trPrice').value === '1.2345'"))
    await q("() => goPage('charts')"); await asyncio.sleep(0.3); check("back to the chart: back in the panel", await q(IN + " && document.getElementById('trPrice').value === '1.2345'"))
    await q("() => goPage('overview')"); await asyncio.sleep(0.5); check("the Overview borrowing the chart never keeps the ticket", await q(HOME))
    await q("() => goPage('charts')"); await wait("() => DK.ticketIn", 5)
    await q("() => dkOpen('alerts')"); check("another panel: the ticket goes home", await q(HOME))
    await q("() => dkOpen('ticket')"); check("the ticket panel again: back beside the chart", await q(IN))
    await q("() => chFocus(true)"); check("focus mode: the ticket goes home", await q(HOME))
    await q("() => chFocus(false)"); check("leaving focus mode: back in the panel", await q(IN))
    await q("() => openDetail(data.all[0].symbol)"); ok = await wait("() => CHDLG.on", 15)
    check("the coin window borrowing the chart never takes the ticket", ok and await q(HOME + " && !document.querySelector('#dlg .trticket')"))
    # desk frame (here, not in part 1: the coin window needs a scanned row): desk mode is off while the coin window has the chart, and on again after
    DESK = "() => [document.body.classList.contains('desk'), getComputedStyle(document.getElementById('dkStrip')).display !== 'none', getComputedStyle(document.getElementById('dkBar')).display !== 'none']"
    r = await q(DESK); check("the coin window turns desk mode off (no strip, no bar)", ok and r == [False, False, False], r)
    await q("() => document.getElementById('dlg').close()"); await wait("() => !CHDLG.on && DK.ticketIn", 10)
    check("the coin window closed: back in the panel", await q(IN))
    r = await q(DESK); check("…and desk mode is back on", r == [True, True, True], r)
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(0.5); check("phones: the ticket stays on the Trade page", await q(HOME))
    await pg.set_viewport_size({"width": 1440, "height": 900}); await asyncio.sleep(0.5); check("desktop again: back in the panel", await q(IN))
    await q("() => { const i = document.getElementById('trSym'); i.value = 'XAUUSD'; i.dispatchEvent(new Event('change', { bubbles: true })); }")
    check("a market chosen in the ticket changes the chart", await wait("() => CH.sym === TR.sym && /XAU/.test(CH.sym)", 10))
    await wait("() => chVis()[0].sym === CH.sym && chVis()[0].t.length > 20", 30)
    # the Long position tool's drawing as chPosFinish stores it: entry, stop (below for a long), target (on the drawing's list, or trFromPos's timer closes the panel)
    POS = """() => { const P = chVis()[0], p = P.c.at(-1), d = { id: 'lp1', type: 'long', pts: [{ t: P.t.at(-5), p }, { t: P.t.at(-1), p: p * 0.99 }, { t: P.t.at(-1), p: p * 1.02 }] };
      CHD[CH.sym] = [...chList().filter(x => x.id !== 'lp1'), d]; trFromPos(d); }"""
    GEO = """() => { const a = document.getElementById('trPosPanel'), s = document.getElementById('dkStrip').getBoundingClientRect(), g = document.getElementById('chGrid').getBoundingClientRect(), k = document.getElementById('dkGrip');
      if (!a) return 'no order panel'; const r = a.getBoundingClientRect(), kr = k.getBoundingClientRect(), kOn = getComputedStyle(k).display !== 'none';
      return [r.right <= s.left + 1, r.left >= g.right - 1, r.width > 200, !kOn || kr.right <= r.left + 1, document.documentElement.scrollWidth <= innerWidth + 1]; }"""
    await q(POS); await wait("() => !!document.getElementById('trPosPanel')", 5); await asyncio.sleep(0.5)
    r = await q(GEO); check("the Long/Short order panel opens in the panel's place (strip and grip clear of it)", r == [True] * 5, r)
    await q("() => trPosClose()"); check("closed: the ticket is back in sight", await q(IN + " && getComputedStyle(document.getElementById('chWL')).visibility === 'visible'"))
    w0 = await q("() => { dkOpen(null); return document.getElementById('chGrid').getBoundingClientRect().width; }"); await asyncio.sleep(0.3)
    await q(POS); await wait("() => !!document.getElementById('trPosPanel')", 5); await asyncio.sleep(0.5)
    r = await q(GEO); check("with the panel closed the order panel opens the column", r == [True] * 5, r)
    await q("() => trPosClose()"); await asyncio.sleep(0.4)
    check("…and gives the chart its width back", await q(f"() => DK.panel === null && Math.abs(document.getElementById('chGrid').getBoundingClientRect().width - {w0}) < 2"))
    await q("() => dkOpen('ticket')"); await pg.set_viewport_size({"width": 1000, "height": 800}); await asyncio.sleep(0.5)
    await q(POS); await wait("() => !!document.getElementById('trPosPanel')", 5); await asyncio.sleep(0.5)
    r = await q("""() => { const a = document.getElementById('trPosPanel').getBoundingClientRect(), g = document.getElementById('chGrid').getBoundingClientRect();
      return [a.top >= g.bottom - 1, a.width > 400, a.height >= g.height - 4, g.width >= 600, document.documentElement.scrollWidth <= innerWidth + 1]; }""")
    check("narrow window: the order panel takes the panel's place under the chart (the height shared with the chart, as the panel)", r == [True] * 5, r)
    await q("() => trPosClose()"); await pg.set_viewport_size({"width": 1440, "height": 900}); await asyncio.sleep(0.5)
    await q("() => { CHD[CH.sym] = chList().filter(x => x.id !== 'lp1'); chSaveDraw(); chDirty = true; }")
    check("no order was sent", len(sent()) == n, len(sent()) - n)
    # with the ticket beside the chart, a new chart market clears a half-typed order and disarms an armed confirm (as a new market does on the Trade page)
    ARM = "() => [TR.sym, document.getElementById('trPrice').value, document.getElementById('trSize').value, TR.armed > Date.now(), /^Confirm/.test(document.getElementById('trGo').textContent.trim())]"
    pre = await q(IN); await pg.click('#trSide [data-side="buy"]'); await pg.click('#trType [data-type="limit"]')
    px = await q("() => { const x = cttSym(TR.sym), s = x && CTT.spots[x.symbolId]; return (((s && s.bid) || chVis()[0].c.at(-1)) * 0.99).toFixed(2); }")
    await pg.fill("#trPrice", px); await pg.fill("#trSize", "0.1"); await pg.click("#trGo"); a = await q(ARM)
    await q("() => chSetSym('CT:EURUSD')"); await wait("() => TR.sym === 'CT:EURUSD'", 10); b = await q(ARM)
    check("ticket in the panel: a new chart market clears the typed price and size and disarms the confirm", pre and a[1:] == [px, "0.1", True, True] and b == ["CT:EURUSD", "", "", False, False] and len(sent()) == n, [a, b])
    # …and two clicks on the ticket in the panel send exactly one order to the mocked cTrader socket: the ticket's market, side and size, on the demo account
    await pg.click('#trSide [data-side="sell"]'); await pg.click('#trType [data-type="market"]'); await pg.fill("#trSize", "0.1")
    n1 = len(sent()); await pg.click("#trGo"); await asyncio.sleep(0.5)
    a = await q("() => [TR.armed > Date.now(), document.getElementById('trGo').textContent.trim()]"); first = len(sent()) - n1
    await pg.click("#trGo")
    for _ in range(40):
        if len(sent()) > n1: break
        await asyncio.sleep(0.25)
    await asyncio.sleep(1.5); S = sent()[n1:]; sid = await q("() => cttSym('CT:EURUSD').symbolId")
    check("the first click on the hosted ticket only arms it", first == 0 and a[0] and a[1].startswith("Confirm sell 0.1"), [first, a])
    got = {k: S[0].get(k) for k in ("symbolId", "tradeSide", "orderType", "volume")} | {"acct": str(S[0].get("ctidTraderAccountId"))} if S else None
    check("the second click sends exactly one order: the ticket's market, side and size, on the demo account", len(S) == 1 and got == {"symbolId": int(sid), "tradeSide": 2, "orderType": 1, "volume": 1000000, "acct": "777"}, [len(S), got])

async def part7(pg, q, wait):
    print("7) Daily-use polish: the ticket beside the chart, panels that keep still, the drawer's P&L, the 1D hint")
    sent = lambda: [p for t, p in CT_TRADE["log"] if t == 2106]; n = len(sent())
    IN = "() => !!document.querySelector('#chWL .trticket') && DK.ticketIn && page === 'charts'"
    await q("() => { goPage('charts'); dkOpen('ticket'); }"); await wait(IN, 10); await wait("() => chVis()[0].t.length > 20 && CTT.state === 'ready'", 30)
    # the ticket's activity shows beside it (on the Trade page it's the Activity card)
    await q("() => trLog('Part 7: a line for the ticket beside the chart')")
    check("the ticket beside the chart shows its latest activity", await q("() => { const e = document.getElementById('dkTkLog'); return !!e && /Part 7: a line/.test(e.textContent) && document.getElementById('chWL').contains(e); }"))
    # a click while cTrader is connecting only connects: nothing is sent, and the ticket says so (two clicks: the old code armed on the first and sent on the second)
    await pg.click('#trSide [data-side="buy"]'); await pg.click('#trType [data-type="market"]'); await pg.fill("#trSize", "0.1")
    await q("() => { CTT.state = 'closed'; document.getElementById('trGo').click(); setTimeout(() => document.getElementById('trGo').click(), 300); }")
    ok = await wait("() => CTT.state === 'ready'", 30); await asyncio.sleep(2.5)
    check("the ticket while cTrader is connecting: it connects and sends nothing", ok and len(sent()) == n and await q("() => /Nothing was sent/.test(document.getElementById('dkTkLog').textContent)"),
          [ok, len(sent()) - n, await q("() => [CTT.state, TR.log.slice(0, 2).map(l => l.msg)]")])
    await q("() => { TR.armed = 0; trPreview(); }")
    # Trade settings → Save keeps you on the chart while the ticket is beside it
    await q("() => trSettings()"); await wait("() => document.getElementById('dlg').open && !!document.getElementById('tsSave')", 5)
    await q("() => document.getElementById('tsSave').click()"); await asyncio.sleep(0.6)
    check("Trade settings → Save keeps you on the chart (ticket beside it)", await q(IN), await q("() => [page, DK.ticketIn]"))
    # "Open in ticket" on the Long/Short panel fills the ticket beside the chart instead of going to the Trade page:
    # a planned buy limit below the price, on a ticket set to sell at market and armed for that order
    await pg.click('#trSide [data-side="sell"]'); await pg.click('#trType [data-type="market"]')
    await q("""() => { const P = chVis()[0], p = P.c.at(-1), d = { id: 'lp7', type: 'long', pts: [{ t: P.t.at(-5), p: p * 0.98 }, { t: P.t.at(-1), p: p * 0.97 }, { t: P.t.at(-1), p: p * 1.01 }] };
      CHD[CH.sym] = [...chList().filter(x => x.id !== 'lp7'), d]; trFromPos(d); }""")
    await wait("() => !!document.getElementById('tpTicket')", 5); await asyncio.sleep(0.5)
    pt = await q("() => { const s = document.getElementById('tpType'); s.value = 'limit'; s.dispatchEvent(new Event('change')); return s.value; }")
    await q("() => { TR.armed = Date.now() + 5000; }")   # the ticket beside the chart was armed for another order: "Open in ticket" must not keep that confirm
    await q("() => document.getElementById('tpTicket').click()"); await asyncio.sleep(0.6)
    r = await q("() => [page, DK.panel, DK.ticketIn, TR.side, !!document.getElementById('trPosPanel'), document.getElementById('trSL').value !== '', TR.sym === CH.sym, !(TR.armed > Date.now()), !/^Confirm/.test(document.getElementById('trGo').textContent.trim())]")
    check("Open in ticket: the ticket beside the chart, filled from the position, not armed", r == ["charts", "ticket", True, "buy", False, True, True, True, True], r)
    r = await q("() => [TR.type, document.querySelector('#trSide .on')?.dataset.side, document.querySelector('#trType .on')?.dataset.type, document.getElementById('trPrice').disabled]")
    check("Open in ticket copies the plan's order type (a buy limit stays a limit) and redraws the ticket's buttons", pt == "limit" and r == ["limit", "buy", "limit", False], [pt, r])
    await q("() => { TR.type = 'market'; trRender(); }")
    await q("() => { CHD[CH.sym] = chList().filter(x => x.id !== 'lp7'); chSaveDraw(); chDirty = true; ['trPrice', 'trSL', 'trTP', 'trSize'].forEach(i => document.getElementById(i).value = ''); trPreview(); }")
    # in focus mode the ticket isn't beside the chart: "Open in ticket" goes to the Trade page on this market, as before
    await q("""() => { chFocus(true); TR.side = 'sell'; const P = chVis()[0], p = P.c.at(-1), d = { id: 'lp7f', type: 'long', pts: [{ t: P.t.at(-5), p }, { t: P.t.at(-1), p: p * 0.99 }, { t: P.t.at(-1), p: p * 1.02 }] };
      CHD[CH.sym] = [...chList().filter(x => x.id !== 'lp7f'), d]; trFromPos(d); }""")
    await wait("() => !!document.getElementById('tpTicket')", 5); await asyncio.sleep(0.3); sym7 = await q("() => CH.sym")
    await q("() => document.getElementById('tpTicket').click()"); await asyncio.sleep(0.6)
    r = await q(f"() => [page, TR.sym === '{sym7}', TR.side, document.getElementById('trSL').value !== '']")
    check("Open in ticket in focus mode: the Trade page on this market", r == ["trade", True, "buy", True], r)
    await q("() => { goPage('charts'); chFocus(false); CHD[CH.sym] = chList().filter(x => x.id !== 'lp7f'); chSaveDraw(); ['trPrice', 'trSL', 'trTP', 'trSize'].forEach(i => document.getElementById(i).value = ''); trPreview(); }")
    await wait(IN, 10)
    # the Alerts panel follows a market change even when its rows keep the same order (one alert): the row for another market opens it
    await q("() => { window._dk7c = CHA.splice(0); window._dk7w = WL.alerts; WL.alerts = [{ id: 'dk7a', sym: 'CT:XAUUSD', dir: 'above', price: 1, fired: false, created: Date.now() }]; chSetSym('CT:XAUUSD'); dkOpen('alerts'); }"); await asyncio.sleep(0.5)
    a = await q("() => { const r = document.querySelector('#chWL [data-paid=\"dk7a\"]'); return r && r.classList.contains('dkgo'); }")
    await q("() => chSetSym('CT:EURUSD')"); await wait("() => CH.sym === 'CT:EURUSD'", 10); await asyncio.sleep(0.5)
    b = await q("() => { const r = document.querySelector('#chWL [data-paid=\"dk7a\"]'); return r && r.classList.contains('dkgo') && /Gold|XAU/.test(r.title); }")
    await q("() => { WL.alerts = window._dk7w; CHA.push(...window._dk7c); dkPanelRender(); }")
    check("the Alerts panel follows a market change with one alert (its row opens Gold)", a is False and b is True, [a, b])
    # a panel's 15 s refresh leaves it alone when nothing changed (a click across a redraw was lost), and redraws when something did
    await q("() => dkOpen('alerts')"); await asyncio.sleep(0.3)
    r = await q("""() => { const h = document.querySelector('#chWL .chwh'); dkPanelTick(); const kept = document.querySelector('#chWL .chwh') === h;
      const f = DK_RENDER.alerts; DK_RENDER.alerts = () => f() + '<i id="dk7m"></i>'; dkPanelTick(); const changed = !!document.getElementById('dk7m'); DK_RENDER.alerts = f; dkPanelTick(); return [kept, changed]; }""")
    check("an unchanged panel isn't redrawn by the 15 s refresh; a changed one is", r == [True, True], r)
    # the Boards panel shows a new scan within a second or two (not on the next 15 s refresh)
    await q("() => dkOpen('boards')"); await asyncio.sleep(0.3)
    await q("() => { window._dk7b = DK_RENDER.boards; DK_RENDER.boards = () => window._dk7b() + '<i id=\"dk7b\"></i>'; MACRO.at = Date.now(); }")
    ok = await wait("() => !!document.getElementById('dk7b')", 3)
    await q("() => { DK_RENDER.boards = window._dk7b; dkPanelRender(); }")
    check("the Boards panel shows a new scan at once", ok)
    # picking a market lower down the Boards panel (keyboard) keeps the list where it was and the focus on the picked row
    await q("() => { window.sitWins = () => []; sitChip(); window.n15Chip = () => {}; document.getElementById('chN15').hidden = true; }"); await asyncio.sleep(0.3)   # the chart toolbar chips depend on the real date and on the market (NBB on 15m: broker markets only); settle them first, this test is about the panel scroll
    s0 = await q("() => CH.sym"); o7 = "CT:XAUUSD" if s0 != "CT:XAUUSD" else "CT:EURUSD"
    await q(f"""() => {{ window._dk7b = DK_RENDER.boards; DK_RENDER.boards = () => '<div class="dkbl"><div style="height:2400px"></div>' +
        ['{s0}', '{o7}'].map(s => `<div class="dkbr${{dkHere(s) ? ' on' : ''}}" data-dks="${{s}}" role="button" tabindex="0">${{s}}</div>`).join('') + '</div>'; dkPanelRender(); }}""")
    await q(f"() => {{ const el = document.getElementById('chWL'); el.scrollTop = el.scrollHeight; el.querySelector('[data-dks=\"{o7}\"]').focus(); }}")
    top = await q("() => document.getElementById('chWL').scrollTop")
    await pg.keyboard.press("Enter"); ok = await wait(f"() => CH.sym === '{o7}'", 10); await asyncio.sleep(0.6)
    r = await q("() => [document.getElementById('chWL').scrollTop, document.activeElement && document.activeElement.dataset.dks]")
    await q("() => { DK_RENDER.boards = window._dk7b; dkPanelRender(); }")
    check("a pick lower down the Boards panel keeps its place and focus", ok and top > 1000 and r == [top, o7], [ok, top, r])
    # the drawer's P&L keeps updating with focus left on one of its buttons (the hide/show button after a click)
    marked = await q("() => { twSave({ tab: 'pos', open: true }); twRender(); document.getElementById('twToggle').focus(); const t = document.querySelector('#twBody table'); if (t) t.dataset.dk7 = '1'; return !!t; }")
    await asyncio.sleep(2.2)
    r = await q("() => [document.activeElement && document.activeElement.id, !document.querySelector('#twBody table[data-dk7]')]")
    check("the drawer keeps refreshing with focus on its hide/show button", marked and r == ["twToggle", True], [marked, r])
    await q("() => document.activeElement.blur()")
    # the 1D button says when the trading day starts in PHT today (9 AM in New York winter time)
    r = await q("() => [document.querySelector('#dkBar [data-dr=\"1D\"]').title, sessLbl(8)]")
    check("the 1D hint names today's start in PHT", r[1] in r[0] and "PHT" in r[0], r)
    check("part 7 sent no order", len(sent()) == n, len(sent()) - n)

PARTS = [part1, part2, part3, part4, part5, part6, part7]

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
