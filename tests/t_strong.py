import asyncio, sys, re
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
OPTS = {"secret": "sec", "token": "tok", "live": True}
# Stronger Market page (macrostr) on the mock broker: menu, loading, cards with known candles, direction switch, honest empty states, phone. The maths: tests/strong_test.mjs.
F = []
def check(name, ok, detail=""):
    print(("   ok " if ok else "   FAIL ") + name + (" · " + str(detail) if detail and not ok else ""))
    if not ok: F.append(name)
# known candles: every market follows the day's direction; the first of each group always runs furthest, from the first hour to the last
SEED = """(o) => { const H = 3600e3, now = Date.parse('2026-12-16T09:40:00Z'); window.__smNow = now; SM.memo = {};
  SM_GROUPS.forEach(g => smRows(g).forEach((x, q) => { const K = { t: [], o: [], h: [], l: [], c: [] }; let p = 1000, sd = 7 + q; const rnd = () => (sd = sd * 16807 % 2147483647) / 2147483647;
    for (let k = tdKey(now) - 700; k <= tdKey(now); k++) { if (tdWeekend(k)) continue; for (let b = 0; b < 24; b++) { const t = tdStart(k) + b * H; if (t + H > now) break;
      const a = p; p += (rnd() - 0.5) * 2 + (o.edge ? [0.45, 0.2, 0.05][q] : 0); K.t.push(t); K.o.push(a); K.c.push(p); K.h.push(Math.max(a, p)); K.l.push(Math.min(a, p)); } }
    x.r.price = p; SM.by[x.r.symbol] = { K, S: smPrep(K), key: tdKey(now), acct: CT.acct ? CT.acct.ctidTraderAccountId : null, at: Date.now() + 9e6 }; })); }"""
async def main():
    serve()
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); ctx = await b.new_context(viewport={"width": 1500, "height": 950}, color_scheme="dark"); await setup(ctx)
        pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
        await pg.route_web_socket(re.compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), ct_handler(OPTS))
        await pg.goto("http://localhost:8765/"); await pg.evaluate("() => localStorage.clear()"); await pg.reload(); await ready(pg)
        q = pg.evaluate
        async def wait(js, secs=200):
            for _ in range(secs * 2):
                if await q(js): return True
                await asyncio.sleep(0.5)
            return False
        check("in the menu and the + menu", await q("() => [...document.querySelectorAll('#navList .nav')].some(e => /Stronger Market/.test(e.innerText)) && TB_GROUPS.some(g => g[1].some(i => i[0] === 'macrostr'))"))
        await q("() => { goPage('macrostr'); }"); await asyncio.sleep(1)
        t = await q("() => document.getElementById('smBody').innerText"); check("without cTrader it says what's needed", "cTrader" in t, t)
        await q("() => { localStorage.setItem('finder-ctrader', JSON.stringify({ clientId: 'cid', clientSecret: 'sec', accessToken: 'tok' })); macroScan(true); }")
        check("broker markets load", await wait("() => !MACRO.running && MACRO.rows.some(r => r.ct && r.name === 'Dow Jones')"))
        check("four cards, none left loading", await wait("() => !SM.busy && Object.keys(SM.by).length === 9 && document.querySelectorAll('#smBody .ppcard').length === 4 && !/Reading two years/.test(document.getElementById('smBody').innerText)"), await q("() => document.getElementById('smBody').innerText + JSON.stringify(Object.entries(SM.by).map(([k, v]) => [k, v.err]))"))
        print("   live read on the mock:", (await q("() => document.getElementById('smBody').innerText"))[:500].replace("\n", " | "))
        # known answers, at a fixed moment
        await q("(s) => { window.__real = smCardHTML; }", ""); await q(SEED, {"edge": True})
        await q("() => { const r = smCardHTML; window.smCardHTML = (g) => r(g, window.__smNow); renderSM(); }")
        c = await q("() => { const x = smCalc(SM_GROUPS[0], __smNow); return x.err || [x.auto, x.d, x.M[x.sides[0].rank.order[0]].l, x.sides[0].T, !!x.sides[0].pick]; }"); print("  ", c)
        await q("() => { document.querySelector('[data-smd=\"idx:1\"]').click(); }")
        r = await q("() => { const x = smCalc(SM_GROUPS[0], __smNow), T = x.sides[0].T; return [SM.dir.idx, localStorage.getItem('finder-sm'), T.n, T.edge, document.querySelector('[data-smd=\"idx:1\"]').getAttribute('aria-pressed'), document.querySelector('[data-sm=idx]').innerText]; }")
        check("Long is remembered and marked", r[0] == 1 and r[1] == '{"idx":1}' and r[4] == "true", r)
        check("a market that keeps leading becomes the pick, with its record", r[3] and "Pick" in r[5].title() and "similar days (chance is 33%)" in r[5], r)
        check("three index rows", await q("() => document.querySelectorAll('[data-sm=idx] .smrow').length === 3"))
        await q(SEED, {"edge": False}); await q("() => { SM.dir = {}; renderSM(); }")
        t = await q("() => [...document.querySelectorAll('#smBody .ppcard')].map(c => c.innerText.replace(/\\s+/g, ' '))"); print("  ", t)
        check("random markets: every card gives a verdict in words", all(re.search(r"No proven edge|Too close to call|not enough to prove|similar days", x) for x in t), t)
        check("no direction: both answers, never a silent pick", await q("() => SM_GROUPS.every(g => { const x = smCalc(g, __smNow); return x.d || x.sides.length === 2; })"))
        await q("() => { window.__smNow += 9 * 3600e3; renderSM(); }"); t = await q("() => document.getElementById('smBody').innerText")
        check("stale prices: not trading, no pick", t.count("trading right now") == 4 and "Pick" not in t, t)
        await q("() => { window.__smNow -= 9 * 3600e3; }"); await q(SEED, {"edge": True}); await q("() => { SM.dir = { idx: 1, usd: -1 }; renderSM(); }")
        await q("() => MACRO.rows = MACRO.rows.filter(r => r.name !== 'Silver')"); await q("() => renderSM()")
        check("a market the broker lacks is named", "has no Silver" in await q("() => document.querySelector('[data-sm=met]').innerText"))
        await (await pg.query_selector("[data-page='macrostr'].ppwrap")).screenshot(path="strong.png")
        await q("() => document.querySelector('[data-sm=idx] .pppick').click()"); check("the pick opens the details", await q("() => document.getElementById('dlg').open")); await q("() => document.getElementById('dlg').close()")
        await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(1); await q("() => { goPage('macrostr'); renderSM(); }"); await asyncio.sleep(0.5)
        check("phone: no side scroll, switches ≥ 44 px", await q("() => document.documentElement.scrollWidth <= innerWidth + 1 && [...document.querySelectorAll('.smsw button')].every(b => b.getBoundingClientRect().height >= 44) && [...document.querySelectorAll('#smBody *')].every(e => e.getBoundingClientRect().right <= innerWidth + 1)"))
        await pg.screenshot(path="strong_ph.png")
        print("errors:", (errs + F) or "none"); await b.close()
asyncio.run(main())
