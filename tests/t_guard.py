"""Challenge guard: The Finder watches every challenge account (part1), acts at a limit (part2), the panel (part3), the Mac guard's card (part4)."""
import asyncio, sys, os, re, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
OPTS = {"secret": "sec", "token": "tok", "live": False, "scope": "SCOPE_TRADE", "demo2": True, "names": True, "guard": True}
CT_CFG = json.dumps({"clientId": "cid", "clientSecret": "sec", "accessToken": "tok", "refreshToken": "ref", "expAt": 4102444800000, "scope": "trading"})
F = []; ERRS = []
def check(name, ok, detail=""):
    print(("   ok " if ok else "   FAIL ") + name + (" · " + str(detail) if detail else ""))
    if not ok: F.append(name)
NOW = lambda: int(time.time() * 1000)

def chal(cid, acct, on=True, start=100000, target=8000, **kw):
    """A challenge as guardFromPreset makes it (Alpha Pro 8% Phase 1), confirmed."""
    c = {"id": cid, "name": "Test %s" % cid, "venue": "ct", "acctId": acct, "acctLogin": str(acct), "live": False, "on": on, "confirmed": True,
         "firm": "alpha", "program": "pro8", "phase": 1, "payout": None, "presetChecked": "12 Dec 2026", "start": start, "unit": "%",
         "target": target, "daily": {"pct": 4, "amount": None, "pctOf": "dayStart", "basis": "balance", "reset": "17:00", "tz": "America/New_York"},
         "max": {"amount": start * 0.08, "type": "static", "lockAtStart": False}, "minDays": 3, "targetCushion": start * 0.0002, "lossBuffer": start * 0.0005,
         "friClose": {"on": False, "at": "04:50"}, "onHit": {"cancelPending": True, "block": True, "bell": True}, "early": {"lots": 0.01, "holdSec": 300},
         "warnAt": 80, "extras": [], "startedAt": NOW() - 2 * 864 * 10**5}
    c.update(kw); return c

def reset_ct(bal4242=10000000):
    CT_TRADE.update({"pos": [], "ord": [], "deals": [], "balance": bal4242, "pnl": {}, "fail": {}, "hold2121": False}); CT_TRADE["log"].clear()
    CT_ACCTS.clear(); CT_2102.clear(); CT_SOCKS.clear(); CT_WS_ACCTS.clear()

async def open_app(b, rules, hash="trade", opts=None, state=None):
    ctx = await b.new_context(viewport={"width": 1400, "height": 900})
    await setup(ctx)
    jst = journal_state(rules_off=True); jst["guard"]["rules"] = rules
    if state: jst["guard"]["state"] = state
    await route_journal(ctx, jst); kst = keeper_state(); await route_keeper(ctx, kst)
    await ctx.add_init_script("(s => { try { if (localStorage.getItem('__t_seeded')) return; Object.entries(s).forEach(([k, v]) => localStorage.setItem(k, v)); localStorage.setItem('__t_seeded', '1'); } catch (e) {} })(%s);"
                              % json.dumps({"finder-ctrader": CT_CFG}))
    pg = await ctx.new_page(); pg.on("pageerror", lambda e: ERRS.append(str(e)))
    await pg.route_web_socket(re.compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), ct_handler(opts or OPTS))
    await pg.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
    await pg.goto("http://localhost:8765/#" + hash); await asyncio.sleep(1.5)
    return ctx, pg, jst

async def wait(pg, js, secs=20):
    for _ in range(secs * 4):
        try:
            if await pg.evaluate(js): return True
        except Exception: pass
        await asyncio.sleep(0.25)
    return False

POS = lambda pid, sid=1, vol=10000000, side=1, price=1.1, ago=60000: {"positionId": pid, "tradeData": {"symbolId": sid, "volume": vol, "tradeSide": side, "openTimestamp": NOW() - ago}, "price": price, "positionStatus": 1}

async def part1(b):
    print("1) The Finder watches every challenge account")
    reset_ct(); a5 = ct_acct(5555, balance=5000000)
    rules = {"c1": chal("c1", 4242), "c2": chal("c2", 5555, start=50000, target=4000), "c3": chal("c3", 9999), "c4": chal("c4", 777, on=False)}
    ctx, pg, jst = await open_app(b, rules)
    E = pg.evaluate
    ok = await wait(pg, "() => typeof GD !== 'undefined' && GD.acct[4242] && GD.acct[5555] && GD.acct[4242].bal != null && GD.acct[5555].bal != null", 30)
    r = await E("() => typeof GD === 'undefined' ? null : [GD.acct[4242] && GD.acct[4242].bal, GD.acct[5555] && GD.acct[5555].bal]")
    check("TWO_ACCTS: both challenge accounts are watched, each with its own balance", ok and r == [100000, 50000], r)
    # EQ_SUM: a position's broker P&L, then a tick moves it
    CT_TRADE["pos"].append(POS(9100)); CT_TRADE["pnl"][9100] = (1234, 1200)
    ct_push(2126, {"ctidTraderAccountId": 4242, "executionType": 3, "position": POS(9100)})
    ok = await wait(pg, "() => { const A = GD.acct[4242]; return A && A.snap[9100] && A.snap[9100].px > 0 && gdAcct(4242).fresh; }", 15)
    e0 = await E("() => gdAcct(4242).eq")
    ct_push(2131, {"ctidTraderAccountId": 4242, "symbolId": 1, "bid": 112000, "ask": 112010})
    await asyncio.sleep(0.4)
    r = await E("""() => { const A = GD.acct[4242], s = A.snap[9100], live = guardLivePnl({ side: 1, units: 100000, entry: 1.1 }, s, A.ticks[1]);
      return [gdAcct(4242).eq, A.bal + live, A.ticks[1].bid, s.px, A.bal + s.net]; }""")
    # the tick moves equity off the broker's last figure, unless a new 2187 already priced it at the tick (then both agree)
    check("EQ_SUM: equity = balance + the broker's P&L moved by the live tick", ok and abs(r[0] - r[1]) < 1e-6 and r[2] == 1.12 and (r[3] == 1.12 or abs(r[0] - r[4]) > 0.001), [e0] + r)
    # FRESH_TIMEOUT: nothing newer than 6 s → not fresh
    r = await E("() => { const A = GD.acct[4242]; Object.values(A.ticks).forEach(t => t.at -= 6000); Object.values(A.snap).forEach(s => s.at -= 6000); return gdAcct(4242).fresh; }")
    check("FRESH_TIMEOUT: no tick or broker P&L for 6 s → the read isn't fresh", r is False, r)
    # RECONNECT_NO_CLOSE: the socket drops; on the way back positions arrive before the balance
    CT_TRADE["hold2121"] = True; CT_TRADE["pnl"][9100] = (-9000000, -9000000)      # a huge loss on the books if anything read it half-loaded
    n0 = len([x for x in CT_TRADE["log"] if x[0] == 2111])
    await ct_drop(5555)                                    # only the guard authorises 5555: the server drops the guard's demo socket
    ok = await wait(pg, "() => GD.sock[false] && GD.sock[false].state === 'ready' && GD.acct[4242] && GD.acct[4242].pos.length === 1", 20)
    await asyncio.sleep(2.5)
    r = await E("() => [gdAcct(4242).fresh, GD.acct[4242].bal]")
    n1 = len([x for x in CT_TRADE["log"] if x[0] == 2111])
    CT_TRADE["pnl"][9100] = (1234, 1200); ct_release(4242)
    ok2 = await wait(pg, "() => gdAcct(4242).fresh", 15)
    check("RECONNECT_NO_CLOSE: after a reconnect the read stays unfresh until the balance answers; nothing is closed", ok and r[0] is False and n1 == n0 and ok2, [r, n1 - n0, ok2])
    r = await E("() => [gdStatus('c3'), gdStatus('c4'), gdStatus('c1')]")
    check("NOT_WATCHED: a challenge on an account the login doesn't have says so", r[0] == "not watching: this account isn't in your cTrader login", r)
    check("PAUSED: a paused challenge's account is never authorised", 777 not in CT_2102 and r[1] == "paused" and r[2] == "watching", [r, sorted(set(CT_2102))])
    await ctx.close()

PARTS = {"part1": part1}
async def main():
    serve()
    want = [a for a in sys.argv[1:] if a in PARTS] or list(PARTS)
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for name in want:
            try: await PARTS[name](b)
            except Exception as e: check(name + " ran without a crash", False, str(e)[:300])
        print("errors:", F + ERRS[:4] or "none")
        await b.close()
asyncio.run(main())
