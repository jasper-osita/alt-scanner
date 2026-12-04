import asyncio, sys, re
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
OPTS = {"secret": "sec", "token": "tok", "live": True, "scope": "SCOPE_TRADE", "demo2": True, "names": True}
OUT = __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "out")
# Quick trade on the chart: market buy/sell with SL/TP lines you can switch off, a locked reward : risk, and dragging the
# entry off the price turns it into a limit or stop order. Orders go to the mocked cTrader demo account only.
async def main():
    serve()
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); ctx = await b.new_context(viewport={"width": 1500, "height": 1000}, color_scheme="dark"); await setup(ctx); await setup_mexc(ctx)
        pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e) + " @ " + (e.stack or "")[:300]))
        await pg.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
        await pg.route_web_socket("wss://contract.mexc.com/edge", mx_ws_handler)
        await pg.route_web_socket(re.compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), ct_handler(OPTS))
        await pg.goto("http://localhost:8765/")
        await pg.evaluate("() => { localStorage.clear(); localStorage.setItem('finder-qt-cfdemo-v1', '1'); localStorage.setItem('finder-ctrader', JSON.stringify({ clientId: 'cid', clientSecret: 'sec', accessToken: 'tok' })); }")
        await pg.reload(); await ready(pg)
        q = lambda js: pg.evaluate(js)
        async def wait(js, secs=60):
            for _ in range(secs * 4):
                if await q(js): return True
                await asyncio.sleep(0.25)
            return False
        sent = lambda: [p for t, p in CT_TRADE["log"] if t == 2106]
        def check(name, ok, detail=""):
            print(("   ok " if ok else "   FAIL ") + name + (" · " + str(detail) if detail else ""))
            if not ok: errs.append("check: " + name)
        await q("() => { document.getElementById('exF').value = 'mexc'; trSave({ ...trCfg(), acct: '777' }); goPage('macro'); macroScan(true); }")
        print("loaded:", await wait("() => !MACRO.running && MACRO.rows.some(r => r.ct)", 200))
        await q("() => { goPage('charts'); CH.layout = '1'; chApplyLayout(); chSetSym('CT:XAUUSD'); }")
        await wait("() => chVis()[0].sym === 'CT:XAUUSD' && chVis()[0].t.length > 50", 60)
        await q("() => { if (!document.getElementById('qtBox')) document.getElementById('chQtBtn').click(); }")
        print("box:", await wait("() => !!document.getElementById('qtBox')", 10), "| account:", await wait("() => CTT.state === 'ready' && String(CTT.acct.ctidTraderAccountId) === '777'", 30))
        await wait("() => { const x = cttSym('CT:XAUUSD'); return x && (CTT.spots[x.symbolId] || {}).bid > 0; }", 20); await asyncio.sleep(1)
        box = "() => document.getElementById('qtBox').innerText.replace(/\\s+/g, ' ').slice(0, 230)"
        lines = "() => { const L = qtLines(CH.sym, chCS()), q = trLivePrice(CH.sym), e = L.find(l => l.role === 'entry'), sl = L.find(l => l.role === 'sl'), tp = L.find(l => l.role === 'tp'); return { keys: L.map(l => l.key).join(','), entryIsAsk: e && Math.abs(e.p - q.ask) < 1e-9, rr: sl && tp ? +(Math.abs(tp.p - e.p) / Math.abs(e.p - sl.p)).toFixed(3) : null, entry: e && e.txt }; }"
        print("1) box:", await q(box))
        await q("() => document.getElementById('qtGear').click()")   # desk mode: the full box and its lines show with the gear open (one compact line otherwise)
        print("2) lines:", await q(lines))
        await q("() => document.querySelector('#qtBox [data-qt=\"sl\"]').click()"); await asyncio.sleep(0.6)
        print("3) SL off:", await q(lines), "|", await q("() => document.getElementById('qtWarn').innerText"))
        await q("() => document.querySelector('#qtBox [data-qt=\"sl\"]').click()")
        await q("() => document.querySelector('#qtBox [data-rr=\"3\"]').click()"); await asyncio.sleep(0.3)
        print("4) lock 1:3:", await q(lines))
        # market buy, no confirm on demo
        n = len(sent()); await q("() => document.querySelector('#qtBox [data-qs=\"buy\"]').click()")
        await wait(f"() => true", 1); await asyncio.sleep(2.5)
        s = sent()[n:]; print("5) market buy sent:", len(s), {k: s[-1].get(k) for k in ("orderType", "tradeSide", "volume")} if s else None, "| sl/tp relative:", bool(s and s[-1].get("relativeStopLoss") and s[-1].get("relativeTakeProfit")))
        check("5b) desk mode: once the order is sent the box no longer stays open for it (QT.full cleared)", len(s) == 1 and await q("() => dkOn() && QT.full === null"), await q("() => [dkOn(), QT.full]"))
        # drag the entry below the price: buy limit (and the sell side would be a sell stop); SL/TP move with it
        await q("() => { const L = qtLevels(CH.sym, 'buy'); window._slD = L.slD; qtDrop('entry', L.live - 40 * L.tick); }"); await asyncio.sleep(0.6)
        print("6) entry below:", await q("() => [document.getElementById('qtBuyL').innerText, document.getElementById('qtSellL').innerText, document.getElementById('qtPendT').innerText]"))
        n = len(sent()); await q("() => document.querySelector('#qtBox [data-qs=\"buy\"]').click()"); await asyncio.sleep(2.5)
        s = sent()[n:]; lv = await q("() => QT._last || null")
        print("7) buy limit sent:", {k: s[-1].get(k) for k in ("orderType", "tradeSide", "limitPrice", "stopLoss", "takeProfit")} if s else None)
        print("   bracket kept:", await q(f"() => {{ const o = {s[-1] if s else {}}; return o.limitPrice ? [+(o.limitPrice - o.stopLoss).toFixed(2) === +window._slD.toFixed(2), +((o.takeProfit - o.limitPrice) / (o.limitPrice - o.stopLoss)).toFixed(2)] : null; }}"), "| back to market after send:", await q("() => qtLevels(CH.sym, 'buy').type"))
        # entry above the price, placed as a sell: sell limit
        await q("() => { const L = qtLevels(CH.sym, 'sell'); qtDrop('entry', L.live + 40 * L.tick); }"); await asyncio.sleep(0.6)
        print("8) entry above:", await q("() => [document.getElementById('qtBuyL').innerText, document.getElementById('qtSellL').innerText]"))
        n = len(sent()); await q("() => { QT.side = 'sell'; document.querySelector('#qtBox [data-qs=\"sell\"]').click(); }"); await asyncio.sleep(2.5)
        s = sent()[n:]; print("9) sell limit sent:", {k: s[-1].get(k) for k in ("orderType", "tradeSide", "limitPrice", "stopLoss", "takeProfit")} if s else None)
        # within 2 ticks of the price it stays a market order; "Back to market" snaps back
        await q("() => { QT.side = 'buy'; const L = qtLevels(CH.sym, 'buy'); qtDrop('entry', L.live + L.tick); }")
        print("10) 1 tick off:", await q("() => qtLevels(CH.sym, 'buy').type"))
        await q("() => { const L = qtLevels(CH.sym, 'buy'); qtDrop('entry', L.live + 30 * L.tick); }")
        t1 = await q("() => qtLevels(CH.sym, 'buy').type"); await q("() => document.getElementById('qtMkt').click()")
        print("11) above price:", t1, "→ back to market:", await q("() => qtLevels(CH.sym, 'buy').type"))
        # a real mouse drag of the entry line down the chart
        await q("() => { QT.side = 'buy'; chDirty = true; }"); await asyncio.sleep(0.5)
        pt = await q("() => { const P = chVis()[0], b = P.bk.find(b => b.key === 'qt:entry'), r = P.cv.getBoundingClientRect(); return [r.left + b.pr[0] + 30, r.top + b.y]; }")
        await pg.mouse.move(pt[0], pt[1]); await asyncio.sleep(0.2); await pg.mouse.down(); await pg.mouse.move(pt[0], pt[1] + 70, steps=8); await asyncio.sleep(0.2)
        mid = await q("() => qtLines(CH.sym, chCS()).map(l => l.key + (l.show ? '*' : '')).join(',')")
        await pg.mouse.up(); await asyncio.sleep(0.6)
        print("12) mouse drag:", mid, "→", await q("() => [qtLevels(CH.sym, 'buy').type, document.getElementById('qtBuyL').innerText]"))
        await q("() => document.getElementById('qtMkt').click()")
        # ask to confirm on demo: first click arms, second sends
        await q("() => { QT.cfDemo = true; }"); n = len(sent())
        await q("() => document.querySelector('#qtBox [data-qs=\"buy\"]').click()"); await asyncio.sleep(0.4)
        print("13) armed:", await q("() => document.getElementById('qtBuyL').innerText"), "| sent yet:", len(sent()) - n)
        await q("() => document.querySelector('#qtBox [data-qs=\"buy\"]').click()"); await asyncio.sleep(2.5)
        print("    after second click sent:", len(sent()) - n)
        # an armed click belongs to its market: armed on Gold, the market changes at once (before the 400 ms check), and Buy only arms on the new market; a second click sends once, there
        LIVE = lambda s: f"() => QT.sym === '{s}' && chVis()[0].sym === '{s}' && chVis()[0].t.length > 20 && (CTT.spots[cttSym('{s}').symbolId] || {{}}).ask > 0 && !!CTT.specs[cttSym('{s}').symbolId]"
        await q("() => chSetSym('CT:EURUSD')"); w1 = await wait(LIVE("CT:EURUSD"), 30)     # EUR/USD's live price and spec first, so a send there would go through
        await q("() => chSetSym('CT:XAUUSD')"); w2 = await wait(LIVE("CT:XAUUSD"), 30); await asyncio.sleep(0.5)
        await q("() => { QT.side = 'buy'; QT.armed = null; }"); n = len(sent()); sid = await q("() => cttSym('CT:EURUSD').symbolId")
        r = await q("""() => { const b = () => document.querySelector('#qtBox [data-qs="buy"]'); b().click(); const a = !!QT.armed && QT.armed.side === 'buy' && QT.sym === 'CT:XAUUSD';
          chSetSym('CT:EURUSD'); b().click(); return [a, CH.sym, QT.armed && QT.armed.sym, !!QT.armed && QT.armed.until > Date.now(), document.getElementById('qtBuyL').textContent]; }""")
        await asyncio.sleep(1.5); first = len(sent()) - n
        check("13b) armed on Gold, then a new market: Buy only arms there, nothing sent", w1 and w2 and r[:4] == [True, "CT:EURUSD", "CT:EURUSD", True] and r[4] == "Click again to send" and first == 0, [w1, w2, r, first, await q("() => QT.err")])
        await q("() => document.querySelector('#qtBox [data-qs=\"buy\"]').click()")
        for _ in range(40):
            if len(sent()) > n: break
            await asyncio.sleep(0.25)
        await asyncio.sleep(1.5); S = sent()[n:]
        check("13c) a second click within 5 s sends exactly one order, on the new market", len(S) == 1 and int(S[0].get("symbolId")) == int(sid), [len(S), [s.get("symbolId") for s in S], sid, await q("() => QT.err")])
        # ...and to its account: armed on the demo account (777), then the account turns live (4242, "Allow live" on) on the same market: Buy only arms there, nothing sent (mocks only)
        await q("() => { QT.side = 'buy'; QT.armed = null; QT.cfLive = true; }"); n = len(sent())
        r = await q("""() => { const b = () => document.querySelector('#qtBox [data-qs="buy"]'); window._keep = { acct: CTT.acct, live: CTT.live, cfg: trCfg() };
          b().click(); const a = !!QT.armed && String(CTT.acct.ctidTraderAccountId) === '777' && !CTT.live;
          CTT.acct = CTT.accounts.find(x => String(x.ctidTraderAccountId) === '4242') || { ...CTT.acct, ctidTraderAccountId: 4242 }; CTT.live = true; trSave({ ...window._keep.cfg, live: true });
          b().click(); return [a, !!QT.armed && QT.armed.until > Date.now(), document.getElementById('qtBuyL').textContent]; }""")
        await asyncio.sleep(1.5); got = len(sent()) - n
        await q("() => { const k = window._keep; CTT.acct = k.acct; CTT.live = k.live; trSave(k.cfg); QT.armed = null; }")
        check("13d) armed on demo, then the account turns live on the same market: Buy only arms there, nothing sent", r[0] and r[1] and r[2] == "Click again to send" and got == 0, [r, got, await q("() => QT.err")])
        # ...and while cTrader is (re)connecting: a click only connects and sends nothing, even with demo confirm off and the account turning out live ("Allow live" on);
        # no stop or target, so the old code's send would go through after the reconnect (mocks only)
        await q("() => { QT.side = 'buy'; QT.armed = null; QT.cfDemo = false; QT.cfLive = true; window._sltp = [QT.sl, QT.tp]; QT.sl = false; QT.tp = false; window._cfg = trCfg(); trSave({ ...window._cfg, live: true, acct: '4242' }); }"); n = len(sent())
        await q("() => { const b = document.querySelector('#qtBox [data-qs=\"buy\"]'); CTT.state = 'closed'; b.click(); }")   # one step: the desk clock removes the box once the connection isn't ready
        cn = await wait("() => CTT.state === 'ready' && String(CTT.acct.ctidTraderAccountId) === '4242' && CTT.live", 30); await asyncio.sleep(2); got = len(sent()) - n
        check("13e) a click while cTrader is connecting only connects: nothing sent, even when the account turns out live", cn and got == 0 and "Nothing was sent" in await q("() => QT.err"), [cn, got, await q("() => [CTT.state, CTT.live, QT.err]")])
        await q("() => { trSave(window._cfg); [QT.sl, QT.tp] = window._sltp; QT.armed = null; QT.err = ''; CTT.state = 'closed'; cttConnect().catch(() => {}); }")   # back on the demo account for the rest
        check("13f) back on the demo account for the rest of the test", await wait("() => CTT.state === 'ready' && String(CTT.acct.ctidTraderAccountId) === '777' && !CTT.live", 30), await q("() => [CTT.state, CTT.acct && CTT.acct.ctidTraderAccountId, CTT.live]"))
        await q("() => { QT.cfDemo = false; chSetSym('CT:XAUUSD'); }")
        await wait("() => chVis()[0].sym === 'CT:XAUUSD' && chVis()[0].t.length > 50 && QT.sym === 'CT:XAUUSD'", 30)
        await wait("() => { const x = cttSym('CT:XAUUSD'); return x && (CTT.spots[x.symbolId] || {}).bid > 0; }", 20); await asyncio.sleep(0.5)
        # size from risk %
        await q("() => { document.getElementById('qtGear').click(); document.querySelector('#qtBox [data-sb=\"risk\"]').click(); }")
        await wait("() => QT.sz && QT.sz.val > 0", 15)
        print("14) risk sizing:", await q("() => [QT.sizeBy, QT.sz && QT.sz.val, document.getElementById('qtSize').value, document.getElementById('qtSzL').innerText]"))
        await q("() => { document.querySelector('#qtBox [data-sb=\"lots\"]').click(); document.getElementById('qtGear').click(); }")
        print("15) saved:", await q("() => JSON.stringify(lsGet('finder-qt'))"))
        el = await pg.query_selector("#chPage .chbody"); await el.screenshot(path=f"{OUT}/qt_chart.png")
        # the Trade panel from a Long position hovers top-left of its chart, beside the quick trade box (3 charts, like Jas's layout)
        await q("() => { CH.layout = '3L'; chApplyLayout(); }"); await wait("() => chVis().length === 3 && chVis().every(P => P.t.length > 20)", 30); await asyncio.sleep(1)
        await q("() => { const P = chVis()[0], n = P.t.length, e = P.c.at(-1); CHD[CH.sym] = [{ id: 'lp', type: 'long', pts: [{ t: P.t[n - 6], p: e * 0.998 }, { t: P.t[n - 1], p: e * 0.988 }, { t: P.t[n - 1], p: e * 1.018 }], s: {} }]; chSelPane = 0; chSaveDraw(); chDirty = true; trFromPos(CHD[CH.sym][0]); }")
        await wait("() => !!document.getElementById('trPosPanel')", 10); await asyncio.sleep(1.5)
        print("15b) order panel:", await q("() => { const a = document.getElementById('trPosPanel').getBoundingClientRect(), panes = chVis().map(P => P.cv.getBoundingClientRect()), b = document.getElementById('qtBox').getBoundingClientRect(); return { overlapsChart: panes.some(p => a.left < p.right && a.right > p.left && a.top < p.bottom && a.bottom > p.top), overlapsQuickTrade: a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top }; }"))
        el = await pg.query_selector("#chPage"); await el.screenshot(path=f"{OUT}/qt_panels.png")
        await q("() => trPosClose()"); await asyncio.sleep(0.3)
        print("15c) closed:", await q("() => [document.querySelector('#chPage .chbody').classList.contains('trdock'), getComputedStyle(document.getElementById('chWL')).visibility]"))
        # close the box: lines gone
        await q("() => document.getElementById('qtX').click()"); await asyncio.sleep(0.6)
        print("16) closed:", await q("() => [!!document.getElementById('qtBox'), qtLines(CH.sym, chCS()).length, document.getElementById('chQtBtn').getAttribute('aria-pressed')]"))
        print("errors:", errs or "none")
        await b.close()
asyncio.run(main())
