"""Phone layout: core helpers (price split, order defaults) and, in later parts, the phone shell (index.html)."""
import asyncio, sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
F = []
def check(name, ok, detail=""):
    print(("   ok " if ok else "   FAIL ") + name + (" · " + str(detail) if detail else ""))
    if not ok: F.append(name)
def near(a, b, tol=1e-6): return a is not None and abs(a - b) <= tol

async def part1(pg, q):
    print("1) core: price split and order defaults")
    r = await q("""() => ['47,985.8', '1.07179', '4,318.35', '106.236', '104,210'].map(pxSplit)""")
    check("PX_SPLIT: head, big two digits, small tail", r == [["47,9", "85", ".8"], ["1.07", "17", "9"], ["4,31", "8.3", "5"], ["106.", "23", "6"], ["104,", "21", "0"]], r)
    r = await q("""() => phOrderLevels({ side: 'buy', bid: 47985.8, ask: 47990.2, open: 47954.6, move: 120 })""")
    check("PH_LEVELS_BUY: stop at the open, target the edge", r and near(r["sl"], 47954.6) and near(r["tp"], 48074.6) and r["tpName"] == "edge" and abs(r["rr"] - 2.4) <= 0.05, r)
    r = await q("""() => phOrderLevels({ side: 'sell', bid: 47985.8, ask: 47990.2, open: 47954.6, move: 120 })""")
    check("PH_LEVELS_SELL: stop at halfway above, target halfway below", r and near(r["sl"], 48014.6) and near(r["tp"], 47894.6) and r["tpName"] == "halfway", r)
    r = await q("""() => [phOrderLevels({ side: 'buy', bid: 1, ask: 1, open: null, move: 1 }), phOrderLevels({ side: 'buy', bid: 1, ask: 1, open: 1, move: 0 })]""")
    check("PH_LEVELS_NONE: no forecast gives null", r == [None, None], r)

VIS = "const vis = el => { if (!el) return false; const r = el.getBoundingClientRect(), s = getComputedStyle(el); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };"
async def part2(pg, q):
    print("2) phone shell: bottom bar, tabs, back")
    await q("() => { if (typeof ncClearToasts === 'function') ncClearToasts(); }")
    r = await q("() => [...document.querySelectorAll('#phBar button')].map(b => [b.innerText.trim(), Math.round(b.getBoundingClientRect().height)])")
    check("PH_BAR: five tabs with the five labels, each ≥ 44 px", [x[0] for x in r] == ["Watchlist", "Explore", "Trade", "Journal", "Menu"] and all(x[1] >= 44 for x in r), r)
    await pg.tap('#phBar [data-phtab="trade"]'); await asyncio.sleep(0.3)
    r = await q("() => [PH.tab, [...document.querySelectorAll('#phBar [aria-current=\"page\"]')].map(b => b.innerText.trim())]")
    check("PH_TAB: Trade is the tab, and its button is the current one", r == ["trade", ["Trade"]], r)
    r = await q("() => { " + VIS + " return [vis(document.getElementById('mTab')), vis(document.getElementById('phBar')), document.body.classList.contains('phone')]; }")
    check("PH_MTAB_HIDDEN: the old bar is hidden, the new one shows", r == [False, True, True], r)
    r = await q("() => [phHash('playbook'), phHash('#nope'), phHash('trade'), phHash('journal/abc'), phHash('watch'), phHash('guide'), phHash('macroov'), phHash('charts').tab, phHash('')]")
    check("PH_HASH_MAP: links map to tabs", r[0] == {"tab": "explore", "page": "playbook"} and r[1] == {"tab": "watch", "page": None} and r[2] == {"tab": "trade", "page": None}
          and r[3]["tab"] == "journal" and r[3]["page"] == "journal" and r[4] == {"tab": "menu", "page": "watch"} and r[5] == {"tab": "menu", "page": "guide"}
          and r[6] == {"tab": "explore", "page": "macroov"} and r[7] == "watch" and r[8] == {"tab": "watch", "page": None}, r)
    await q("() => { location.hash = '#playbook'; }"); await asyncio.sleep(0.4)
    r = await q("() => { " + VIS + " return [PH.tab, page, vis(document.getElementById('phTop')), document.getElementById('phTitle').textContent, vis(document.getElementById('phScreen'))]; }")
    check("PH_HASH: #playbook opens Playbook on Explore, with a back button", r[:3] == ["explore", "playbook", True] and r[3] == "Playbook" and r[4] is False, r)
    await pg.tap("#phBack"); await asyncio.sleep(0.3)
    r = await q("() => { " + VIS + " return [PH.tab, PH.stacks.explore.length, vis(document.getElementById('phScreen')), document.getElementById('phScreen').dataset.tab, vis(document.getElementById('phTop'))]; }")
    check("PH_HASH: back returns to the Explore screen", r == ["explore", 0, True, "explore", False], r)
    await q("() => { location.hash = '#nope'; }"); await asyncio.sleep(0.4)
    r = await q("() => { " + VIS + " return [PH.tab, PH.stacks.watch.length, vis(document.getElementById('phScreen'))]; }")
    check("PH_HASH: an unknown link opens Watchlist", r == ["watch", 0, True], r)
    await q("() => { phTab('menu'); phTab('explore'); phTab('explore'); phOpen('playbook'); }"); await asyncio.sleep(0.3)
    await pg.tap('#phBar [data-phtab="menu"]'); await asyncio.sleep(0.3)
    r1 = await q("() => { " + VIS + " return [PH.tab, vis(document.getElementById('phScreen')), document.getElementById('phScreen').dataset.tab]; }")
    await pg.tap('#phBar [data-phtab="explore"]'); await asyncio.sleep(0.3)
    r2 = await q("() => { " + VIS + " return [PH.tab, page, PH.stacks.explore.slice(), vis(document.getElementById('phTop')), vis(document.getElementById('phScreen'))]; }")
    check("PH_STACK: Explore keeps Playbook while you visit Menu", r1 == ["menu", True, "menu"] and r2 == ["explore", "playbook", ["playbook"], True, False], [r1, r2])
    await pg.tap('#phBar [data-phtab="explore"]'); await asyncio.sleep(0.3)
    r = await q("() => { " + VIS + " return [PH.tab, PH.stacks.explore.length, vis(document.getElementById('phScreen')), vis(document.getElementById('phTop'))]; }")
    check("PH_STACK: tapping Explore again goes to its top", r == ["explore", 0, True, False], r)
    await q("() => { phTab('trade'); window.__phClosed = 0; PH.closers.push(() => { window.__phClosed++; return false; }); phTab('menu'); }")
    check("PH_CLOSERS: switching tabs runs the overlay closers", await q("() => window.__phClosed") == 1)
    await pg.set_viewport_size({"width": 1400, "height": 900}); await asyncio.sleep(0.6)
    r = await q("() => { " + VIS + " return [[...document.body.classList].filter(c => c.startsWith('ph')), vis(document.getElementById('phBar')), vis(document.getElementById('tabRow')), vis(document.getElementById('phTop')), vis(document.getElementById('phScreen')), phOn()]; }")
    check("PH_RESIZE: at 1400 px no phone classes, no bar, the tab row is back", r == [[], False, True, False, False, False], r)
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(0.6)
    r = await q("() => { " + VIS + " return [document.body.classList.contains('phone'), vis(document.getElementById('phBar')), PH.tab, phOn()]; }")
    check("PH_RESIZE: back at 390 px the bar returns on the same tab", r == [True, True, "menu", True], r)
    await q("() => { window.__phAuth = localStorage.getItem('finder-auth'); localStorage.removeItem('finder-auth'); try { sessionStorage.removeItem('finder-auth'); } catch (e) {} authApply(); }")
    await pg.tap('#phBar [data-phtab="trade"]'); await asyncio.sleep(0.3)
    r1 = await q("() => { " + VIS + " return [authOn(), vis(document.querySelector('#phScreen .authcard')), (document.querySelector('#phScreen .authcard [data-authlogin]') || {}).textContent]; }")
    await pg.tap('#phBar [data-phtab="journal"]'); await asyncio.sleep(0.3)
    r2 = await q("() => { " + VIS + " return [vis(document.querySelector('#phScreen .authcard')), (document.querySelector('#phScreen .authcard h2') || {}).textContent]; }")
    check("PH_AUTH: logged out, Trade and Journal show the login card", r1 == [False, True, "Log in"] and r2[0] is True, [r1, r2])
    await q("() => { localStorage.setItem('finder-auth', window.__phAuth); authApply(); }"); await asyncio.sleep(0.3)
    r = await q("() => [authOn(), !!document.querySelector('#phScreen .authcard')]")
    check("PH_AUTH: logging back in redraws the tab without the card", r == [True, False], r)
    b = pg.context.browser
    ctx = await b.new_context(viewport={"width": 1400, "height": 950}, color_scheme="dark")
    await setup(ctx); await setup_mexc(ctx); await setup_extra(ctx); await setup_fund(ctx)
    p2 = await ctx.new_page(); e2 = []; p2.on("pageerror", lambda e: e2.append(str(e)))
    await p2.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
    await p2.goto("http://localhost:8765/"); await asyncio.sleep(3)
    r = await p2.evaluate("() => { " + VIS + " return [typeof PH, phOn(), vis(document.getElementById('phBar')), [...document.body.classList].filter(c => c.startsWith('ph')), vis(document.getElementById('tabRow'))]; }")
    check("PH_DESKTOP: a desktop never shows the phone bar", r == ["object", False, False, [], True] and not e2, [r, e2[:2]])
    await ctx.close()

PARTS = {"part1": part1, "part2": part2}

async def phone_page(pw, b=None):
    """A page on an iPhone 13 with the mocks every suite uses; returns (browser, ctx, page, q). Later parts reuse it."""
    b = b or await pw.chromium.launch()
    ctx = await b.new_context(**pw.devices["iPhone 13"], color_scheme="dark")
    await setup(ctx); await setup_mexc(ctx); await setup_extra(ctx); await setup_fund(ctx)
    pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
    await pg.route_web_socket(re.compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), ct_handler({"secret": "sec", "token": "tok", "live": True}))
    await pg.goto("http://localhost:8765/")
    await pg.evaluate("() => { localStorage.clear(); localStorage.setItem('finder-ctrader', JSON.stringify({ clientId: 'cid', clientSecret: 'sec', accessToken: 'tok' })); }")
    await pg.reload(); await ready(pg)
    return b, ctx, pg, (lambda js: pg.evaluate(js)), errs

async def main():
    serve()
    want = [a for a in sys.argv[1:] if a in PARTS] or list(PARTS)
    async with async_playwright() as pw:
        b, ctx, pg, q, errs = await phone_page(pw)
        for name in want:
            try: await PARTS[name](pg, q)
            except Exception as e: check(name + " ran without a crash", False, str(e)[:300])
        print("errors:", F + errs[:4] or "none")
        await b.close()
if __name__ == "__main__": asyncio.run(main())
