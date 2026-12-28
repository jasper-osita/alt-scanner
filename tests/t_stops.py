"""The stop test on the Model Guide (part1) and the journal's "Stopped out, then it worked" (part2). The maths: tests/stop_test.mjs."""
import asyncio, sys, os, re, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
OPTS = {"secret": "sec", "token": "tok", "live": True, "scope": "SCOPE_TRADE", "demo2": True, "names": True}
CT_CFG = json.dumps({"clientId": "cid", "clientSecret": "sec", "accessToken": "tok", "refreshToken": "ref", "expAt": 4102444800000, "scope": "trading"})
F = []; ERRS = []
def check(name, ok, detail=""):
    print(("   ok " if ok else "   FAIL ") + name + (" · " + str(detail) if detail else ""))
    if not ok: F.append(name)

async def open_app(b, noauth=False, storage=None, jst=None, kst=None, hash="macro"):
    """A fresh browser profile. noauth: no seeded login (a fresh device). storage: keys set once before the app first loads."""
    ctx = await b.new_context(viewport={"width": 1400, "height": 900})
    if noauth: await ctx.add_init_script("window.__noAuth = true;")
    await setup(ctx)
    jst = jst if jst is not None else journal_state(); await route_journal(ctx, jst)
    kst = kst if kst is not None else keeper_state(); await route_keeper(ctx, kst)
    if storage:
        await ctx.add_init_script("(s => { try { if (localStorage.getItem('__t_seeded')) return; Object.entries(s).forEach(([k, v]) => localStorage.setItem(k, v)); localStorage.setItem('__t_seeded', '1'); } catch (e) {} })(%s);" % json.dumps(storage))
    pg = await ctx.new_page(); pg.on("pageerror", lambda e: ERRS.append(str(e)))
    socks = []
    def on_ct(ws): socks.append(ws.url); ct_handler(OPTS)(ws)
    await pg.route_web_socket(re.compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), on_ct)
    await pg.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
    await pg.goto("http://localhost:8765/#" + hash); await asyncio.sleep(1.5)
    return ctx, pg, jst, kst, socks

async def wait(pg, js, secs=20):
    for _ in range(secs * 4):
        try:
            if await pg.evaluate(js): return True
        except Exception: pass                      # the page is reloading
        await asyncio.sleep(0.25)
    return False
WALK = """() => { window.__td = []; window.tdHist = async sym => { window.__td.push(sym); if (window.__tdFail && window.__tdFail(sym)) throw new Error('no data');      // known two-year candles: trends, pauses and Vs
  let s = [...sym].reduce((a, c) => a * 31 + c.charCodeAt(0) | 0, 7) >>> 0 || 1; const r = () => (s = s * 16807 % 2147483647) / 2147483647, K = { t: [], o: [], h: [], l: [], c: [], qv: [] }, T0 = Math.floor(Date.now() / 3600e3) * 3600e3 - 3000 * 3600e3;
  let p = 1000, d = 0, v = 1; for (let i = 0; i < 3000; i++) { if (r() < 0.04) d = (r() - 0.5) * 1.6; if (r() < 0.12) v = r() < 0.6 ? 0.5 : 2.2; const o = p, c = o + d + (r() + r() + r() - 1.5) * 2.4 * v; p = c;
    K.t.push(T0 + i * 3600e3); K.o.push(o); K.c.push(c); K.h.push(Math.max(o, c) + r() * 0.7 * v); K.l.push(Math.min(o, c) - r() * 0.7 * v); K.qv.push(1); } return K; }; }"""
async def guide(b):
    print("1) the stop test on the Model Guide")
    ctx, pg, *_ = await open_app(b, hash="guide"); E = pg.evaluate
    await wait(pg, "() => !!document.getElementById('gStopRun')", 20); await E("() => { MACRO.rows = []; renderGuide(true); }")
    await pg.click("#gStopRun"); await wait(pg, "() => !STP.busy", 10); t = await E("() => document.getElementById('gStop').innerText")
    check("NO_CT: without cTrader it says what's needed, and no table", "Connect cTrader first" in t and not await E("() => !!document.querySelector('#gStop table')"), t)
    await ctx.close()
    ctx, pg, *_ = await open_app(b, storage={"finder-ctrader": CT_CFG}, hash="guide"); E = pg.evaluate
    check("broker markets load", await wait(pg, "() => !MACRO.running && MACRO.rows.some(r => r.ct) && tdMarkets().some(m => String(m.sym).startsWith('CT:'))", 200))
    await E("() => goPage('guide')"); await E(WALK); await E("() => { const m = tdMarkets().filter(m => String(m.sym).startsWith('CT:')); window.__bad = m[m.length - 1]; window.__tdFail = s => s === window.__bad.sym; renderGuide(true); }")
    await pg.click("#gStopRun"); mid = await E("() => [document.getElementById('gStopRun').disabled, document.getElementById('gStop').innerText]")
    check("RUNNING: the button waits and says so", mid[0] and "Testing" in mid[1], mid)
    await E("() => renderGuide(true)"); await wait(pg, "() => !STP.busy", 60)
    r = await E("""async () => { const M = tdMarkets().filter(m => String(m.sym).startsWith('CT:') && m.sym !== window.__bad.sym), by = new Map(xRows().map(r => [r.symbol, r])), T = [];
      for (const m of M) { const K = await tdHist(m.sym); T.push(...stpTrades(K, stpSignals(K, $("maType").value === 'sma' ? sma : ema), stpCost(by.get(m.sym).group))); }
      const w = stpRead(T, 'NBB'), g = STP.res.rows.NBB; return { same: JSON.stringify(w) === JSON.stringify(g), n: w[0].n, rows: document.querySelectorAll('#gStop tbody tr').length, t: document.getElementById('gStop').innerText, bad: window.__bad.name, err: STP.err }; }""")
    check("TABLE: every stop, the same numbers as the rules give", r["same"] and r["n"] >= 60 and r["rows"] == 7 and "yours" in r["t"], {k: r[k] for k in ("same", "n", "rows", "err")}); print("  ", r["t"].replace("\n", " | ")[:1500])
    check("HONEST: says what it covers and which market it couldn't read", f"{r['n']} signals" in r["t"] and f"Left out (no candles): {r['bad']}" in r["t"], r["bad"])
    await (await pg.query_selector("#guide")).screenshot(path="stops_guide.png")
    await pg.click("#guide .gchip[data-m='V-Trade']"); await asyncio.sleep(0.2); t = await E("() => [document.querySelectorAll('#gStop tbody tr').length, document.getElementById('gStop').innerText]")
    check("V-Trade has its own table", t[0] == 5 and "Just beyond the V tip" in t[1], t[0])
    await pg.reload(); await asyncio.sleep(1.5); await wait(pg, "() => !!document.querySelector('#gStop table')", 20); check("KEPT: the last result is there after a refresh", await E("() => document.querySelectorAll('#gStop tbody tr').length") == 7)
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(1); await E("() => goPage('guide')"); await asyncio.sleep(0.5)
    check("phone: no sideways scroll", await E("() => !!document.querySelector('#gStop table') && document.documentElement.scrollWidth <= innerWidth + 1")); await pg.screenshot(path="stops_phone.png"); await ctx.close()
async def journal(b):
    print("2) stopped out, then it worked")
    now = int(time.time() * 1000); jst = journal_state(); day = 86400000
    base = {"sym": "CT:EURUSD", "name": "EUR/USD", "venue": "ct", "live": True, "acct": "900777", "dir": "buy", "entry": 1.08, "exit": 1.079, "stop": 1.079, "target": 1.083, "stopSrc": "placed", "riskMoney": 100, "net": -100, "R": -1,
            "volume": 1000000, "session": "London", "setup": {"model": "NBB"}, "pairRiskPct": 1, "openAtEntry": 0, "news": None, "best": 1.0803, "bestAt": now, "worst": 1.079, "worstAt": now, "mfeR": 0.3, "maeR": -1, "kept": None}
    def add(i, ago, **k):
        t = {**base, "opened": now - int(ago * day) - 7200000, "closed": now - int(ago * day), **k}; t["month"] = time.strftime("%Y-%m", time.gmtime((t["closed"] + 8 * 3600000) / 1000)); jst["store"]["trades"][f"ct:L:900777:{i}"] = t
    for i in range(6): add(7000 + i, 6 + i * 0.2)
    add(7010, 6, exit=1.0815, net=150, R=1.5); add(7011, 0.3)
    ctx, pg, *_ = await open_app(b, jst=jst, hash="overview"); E = pg.evaluate; await wait(pg, "() => JN.loaded.size > 0", 15)
    # after an even-numbered trade price dips 0.4R past the stop, then reaches the target; after an odd one it doesn't
    await E("""() => { window.__calls = []; window.ctKlines = async (sym, iv, limit, keep, toMs) => { window.__calls.push([sym, iv, limit]); const ms = 300e3, K = { t: [], o: [], h: [], l: [], c: [], qv: [] }, end = Math.floor(toMs / ms) * ms;
      const x = Object.entries(JN.trades).filter(([, t]) => t.exit === t.stop).sort((a, b) => Math.abs(toMs - 5 * 864e5 - a[1].closed) - Math.abs(toMs - 5 * 864e5 - b[1].closed))[0], even = +x[0].split(':').pop() % 2 === 0;
      for (let i = limit - 1; i >= 0; i--) { const t = end - i * ms, a = (t - x[1].closed) / 3600e3, p = a < 0 ? 1.0792 : a < 4 ? 1.0787 : even ? 1.0832 : 1.0805; K.t.push(t); K.o.push(p); K.c.push(p); K.h.push(p + 0.0001); K.l.push(p - 0.0001); K.qv.push(0); } return K; }; }""")
    await E("() => jnAftPump()")
    r = await E("() => Object.fromEntries(Object.entries(JN.trades).map(([id, t]) => [id.split(':').pop(), t.aft ? jnShaken(jnEff(t, id)) : null]))")
    check("FOLLOWED: only stopped trades, only once their 24 hours are over", r == {**{str(7000 + i): i % 2 == 0 for i in range(6)}, "7010": None, "7011": None}, r)
    n = len(await E("() => window.__calls")); await E("() => jnAftPump()"); check("ONCE: a trade isn't asked about again", n == 6 and len(await E("() => window.__calls")) == 6, n)
    await E("() => jnFlush && jnFlush()"); await asyncio.sleep(1); sv = jst["store"]["trades"]["ct:L:900777:7000"].get("aft"); check("SAVED to the journal", bool(sv) and abs(sv["tp"] - 1.083) < 1e-9, sv)
    await E("() => { JNV.range = 'all'; goPage('journal'); }"); await wait(pg, "() => !!document.querySelector('[data-jnh=shaken]')", 15); t = await E("() => document.querySelector('[data-jnh=shaken]').innerText")
    check("HABIT: counted under What's costing you", "Stopped out, then it worked" in t and "3 of 6 stopped trades reached the target within 24 hours" in t, t); await pg.screenshot(path="stops_journal.png")
    await E("() => document.querySelector('[data-jnh=shaken]').click()"); await asyncio.sleep(0.3); check("…a click lists those three trades", await E("() => document.querySelectorAll('tr[data-jt]').length") == 3)
    async def say(i):
        await E("id => jnOpenTrade(id)", f"ct:L:900777:{i}"); await wait(pg, "() => /YOU KEPT/i.test(document.getElementById('jnPage').innerText)", 15); return await E("() => (document.getElementById('jnAft') || {}).innerText || ''")
    a, c, d, w = await say(7000), await say(7001), await say(7010), await say(7011); print("  ", a, "|", c, "|", w)
    check("TRADE: says it would have worked, when, and how far past the stop it went first", "Stopped out, then price reached your target of 1.083" in a and "4 h" in a and "0.4R past your stop" in a, a)
    check("…a stop that did its job, a winner, and one still too fresh", "did its job" in c and d == "" and "Tomorrow" in w, [c, d, w]); await ctx.close()
async def main():
    serve(); which = sys.argv[1:]
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for k, f in (("part1", guide), ("part2", journal)):
            if which and k not in which: continue
            try: await f(b)
            except Exception as e: check(k + " finished", False, f"{type(e).__name__}: {e}")
        await b.close()
    print("errors:", (F + ERRS) or "none")
asyncio.run(main())
