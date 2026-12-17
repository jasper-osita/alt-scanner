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

PARTS = {"part1": part1}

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
