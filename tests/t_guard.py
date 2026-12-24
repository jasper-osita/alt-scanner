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
    CT_TRADE.update({"pos": [], "ord": [], "deals": [], "balance": bal4242, "pnl": {}, "fail": {}, "reject": {}, "hold2121": False, "follow": False, "fee": 0}); CT_TRADE["log"].clear()
    CT_ACCTS.clear(); CT_2102.clear(); CT_SOCKS.clear(); CT_WS_ACCTS.clear(); CT_PX.clear()

async def open_app(b, rules, hash="trade", opts=None, state=None, log=None, beats=None, port=8765, init=None):
    ctx = await b.new_context(viewport={"width": 1400, "height": 900})
    await setup(ctx)
    jst = journal_state(rules_off=True); jst["guard"]["rules"] = rules
    if state: jst["guard"]["state"] = state
    if log: jst["guard"]["log"] = log
    if beats: jst["guard"]["beats"] = beats
    await route_journal(ctx, jst); kst = keeper_state(); await route_keeper(ctx, kst)
    await ctx.add_init_script("(s => { try { if (localStorage.getItem('__t_seeded')) return; Object.entries(s).forEach(([k, v]) => localStorage.setItem(k, v)); localStorage.setItem('__t_seeded', '1'); } catch (e) {} })(%s);"
                              % json.dumps({"finder-ctrader": CT_CFG}))
    if init: await init(ctx)
    pg = await ctx.new_page(); pg.on("pageerror", lambda e: ERRS.append(str(e)))
    await pg.route_web_socket(re.compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), ct_handler(opts or OPTS))
    await pg.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
    await pg.goto("http://localhost:%d/#%s" % (port, hash)); await asyncio.sleep(1.5)
    await pg.evaluate("() => { window.__sitReal = window.__sitReal || window.sitWins; window.sitWins = () => []; }")    # the real calendar must not decide a test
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
    # EQ_SUM: the broker's P&L (2187) at 1.1010, then a tick to 1.1200 moves equity before the broker's next figure
    CT_TRADE["follow"] = True; CT_TRADE["fee"] = -30
    ct_push(2131, {"ctidTraderAccountId": 4242, "symbolId": 1, "bid": 110100, "ask": 110102})
    CT_TRADE["pos"].append(POS(9100)); ct_push(2126, {"ctidTraderAccountId": 4242, "executionType": 3, "position": POS(9100)})
    ok = await wait(pg, "() => { const A = GD.acct[4242]; return A && A.snap[9100] && A.snap[9100].px > 0 && gdAcct(4242).fresh; }", 15)
    e0 = await E("() => gdAcct(4242).eq")
    ct_push(2131, {"ctidTraderAccountId": 4242, "symbolId": 1, "bid": 112000, "ask": 112010})
    await asyncio.sleep(0.3)
    r = await E("() => [gdAcct(4242).eq, GD.acct[4242].bal, GD.acct[4242].ticks[1].bid]")
    check("EQ_SUM: equity = balance + the broker's P&L (fees kept), moved by the live tick", ok and abs(e0 - (r[1] + 99.7)) < 0.01 and abs(r[0] - (r[1] + 1999.7)) < 0.01 and r[2] == 1.12, [e0] + r)
    # FRESH_TIMEOUT: nothing newer than 6 s → not fresh
    r = await E("() => { const A = GD.acct[4242]; Object.values(A.ticks).forEach(t => t.at -= 6000); Object.values(A.snap).forEach(s => s.at -= 6000); return gdAcct(4242).fresh; }")
    check("FRESH_TIMEOUT: no tick or broker P&L for 6 s → the read isn't fresh", r is False, r)
    # RECONNECT_NO_CLOSE: the socket drops; on the way back positions arrive before the balance
    CT_TRADE["hold2121"] = True; CT_TRADE["follow"] = False; CT_TRADE["pnl"][9100] = (-9000000, -9000000)      # a huge loss on the books if anything read it half-loaded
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

# ---------------- part 2: the Finder acts ----------------
# Account 4242 ($100,000, start 100,000): P1 buy 1 lot EURUSD at 1.1 (equity = 100,000 + (bid − 1.1) × 100,000), P2 sell 0.5 lot GBPUSD at its ask, O1 a limit order.
# Lines (Alpha Pro 8%): daily 96,000 + buffer 50; max 92,000 + 50; target 108,000 + cushion 20.
def tick(sid, bid, acct=4242, glitch=False, spread=2):
    ct_push(2131, {"ctidTraderAccountId": acct, "symbolId": sid, "bid": int(round(bid * 1e5)), "ask": int(round(bid * 1e5)) + spread, **({"_glitch": True} if glitch else {})})
def add_pos(pos, acct=4242):
    (ct_store(acct))["pos"].append(pos); ct_push(2126, {"ctidTraderAccountId": acct, "executionType": 3, "position": pos})
def seed42(orders=True):
    reset_ct(); CT_TRADE["follow"] = True
    CT_PX[1] = (110000, 110002); CT_PX[2] = (127000, 127002)
    CT_TRADE["pos"] = [POS(9101, 1, 10000000, 1, 1.1), POS(9102, 2, 5000000, 2, 1.27002)]
    CT_TRADE["ord"] = [{"orderId": 5101, "tradeData": {"symbolId": 1, "volume": 1000000, "tradeSide": 1}, "orderType": 2, "limitPrice": 1.05}] if orders else []
L = lambda t, acct=None: [p for tt, p in CT_TRADE["log"] if tt == t and (acct is None or int(p.get("ctidTraderAccountId", 0)) == acct)]
IDS = lambda t, k: [int(p.get(k)) for p in L(t)]
BELL = "(t => NC.filter(n => n.kind === 'Challenge' && n.title.includes(t)).length)"
FRESH = "(id => { const a = gdAcct(id); return a.fresh && GD.state && Object.values(GD.state).length >= 0; })"

async def part2a(b):
    print("2a) Loss limits, the gate, orders from elsewhere, both guards closing, a closed market, two accounts")
    seed42(); a5 = ct_acct(5555, balance=5000000); a5["follow"] = True; CT_PX[3] = (15000000, 15000100)
    a5["pos"] = [POS(9201, 3, 1000000, 1, 150.0)]
    rules = {"c1": chal("c1", 4242, minDays=0), "c2": chal("c2", 5555, start=50000, target=4000, minDays=0)}
    ctx, pg, jst = await open_app(b, rules)
    E = pg.evaluate
    ok = await wait(pg, "() => typeof gdAcct === 'function' && gdAcct(4242).fresh && gdAcct(5555).fresh && GD.acct[4242].pos.length === 2", 30)
    check("2a ready: both accounts read fresh", ok, await E("() => typeof gdAcct === 'function' && [gdAcct(4242), gdAcct(5555).eq]"))
    # WARN_ONCE_APP
    tick(1, 1.0670); await asyncio.sleep(0.3); tick(1, 1.0671); await asyncio.sleep(1.5)
    n = await E(BELL + "('daily loss limit is')")
    check("WARN_ONCE_APP: 80% of the daily loss twice → one alert", n == 1, [n, await E("() => NC.filter(n => n.kind === 'Challenge').map(n => n.title)")])
    tick(1, 1.1000); await asyncio.sleep(0.8)
    # LOSS_ONE_BAD_TICK: one feed glitch under the line, then a normal tick
    n0 = len(L(2111)); tick(1, 1.0590, glitch=True); tick(1, 1.1000); await asyncio.sleep(2)
    r = await E("() => [!!(GD.state.c1 || {}).blocked, gdAcct(4242).eq]")
    check("LOSS_ONE_BAD_TICK: one bad tick and a normal one → nothing closed", len(L(2111)) == n0 and r[0] is False, [len(L(2111)) - n0, r])
    # LOSS_TWO_TICKS
    tick(1, 1.0590); await asyncio.sleep(0.3); tick(1, 1.0580)
    ok = await wait(pg, "() => (GD.state.c1 || {}).blocked && !GD.acct[4242].pos.length && !GD.acct[4242].ord.length", 6)
    r = await E("() => [((GD.state.c1 || {}).blocked || {}).why, ((GD.state.c1 || {}).blocked || {}).until]")
    check("LOSS_TWO_TICKS: under the daily line twice → all closed and cancelled, blocked", ok and r[0] == "daily" and sorted(IDS(2111, "positionId")) == [9101, 9102] and IDS(2108, "orderId") == [5101]
          and await E(BELL + "('Daily loss limit on Test c1: closed 2 trades')") == 1 and (jst["guard"]["state"].get("c1") or {}).get("blocked", {}).get("why") == "daily", [r, IDS(2111, "positionId"), IDS(2108, "orderId")])
    # BLOCK_GATE
    await E("() => openTrade('CT:EURUSD')"); await wait(pg, "() => CTT.state === 'ready'", 15)
    r = await E("() => cttPlace({ x: cttSym('CT:EURUSD'), side: 'buy', type: 'market', lots: 0.01 }).then(() => 'placed', e => e.message)")
    await pg.fill("#trSize", "0.01"); await pg.click("#trGo"); await asyncio.sleep(0.2); await pg.click("#trGo"); await asyncio.sleep(1)
    w = await E("() => document.getElementById('trWarn').innerText")
    check("BLOCK_GATE: blocked → cttPlace refuses, the ticket says why, no 2106", r == "Challenge guard: this account is blocked (daily loss limit)" and "Challenge guard: this account is blocked" in w and not L(2106), [r, w, len(L(2106))])
    # ELSEWHERE
    add_pos(POS(9103, 1, 1000000)); ok = await wait(pg, "() => true", 1)
    for _ in range(24):
        if 9103 in IDS(2111, "positionId") and not any(x["positionId"] == 9103 for x in CT_TRADE["pos"]): break
        await asyncio.sleep(0.25)
    check("ELSEWHERE: a trade opened in the cTrader app while blocked is closed", 9103 in IDS(2111, "positionId") and not any(x["positionId"] == 9103 for x in CT_TRADE["pos"]), IDS(2111, "positionId"))
    # BOTH_CLOSE: the Mac got there first
    CT_TRADE["fail"]["9104"] = "POSITION_NOT_FOUND"; add_pos(POS(9104, 1, 1000000)); await asyncio.sleep(3)
    r = await E("() => [NC.filter(n => n.kind === 'Challenge' && n.title.startsWith(\"Couldn't close\")).length, GD.state.c1.hits.length, GD.acct[4242].pos.map(p => p.positionId)]")
    check("BOTH_CLOSE: 'position not found' counts as closed: no alert, one hit", 9104 in IDS(2111, "positionId") and r[0] == 0 and r[1] == 1 and 9104 not in r[2], r)
    # MARKET_CLOSED
    CT_TRADE["fail"]["9105"] = "MARKET_CLOSED"; add_pos(POS(9105, 1, 1000000)); t0 = time.time()
    ok1 = await wait(pg, "() => " + BELL + "(\"Couldn't close EURUSD: market closed. Trying every 5 seconds.\") === 1", 6)
    for _ in range(48):
        if not any(x["positionId"] == 9105 for x in CT_TRADE["pos"]): break
        await asyncio.sleep(0.25)
    gone = not any(x["positionId"] == 9105 for x in CT_TRADE["pos"]); tries = IDS(2111, "positionId").count(9105)
    check("MARKET_CLOSED: the alert, then a retry 5 s later closes it", ok1 and gone and tries == 2 and time.time() - t0 >= 4.5, [ok1, gone, tries, round(time.time() - t0, 1)])
    # TWO_KEPT_APART
    mark = len(CT_TRADE["log"]); tick(3, 150.50, acct=5555)
    ok = await wait(pg, "() => (GD.state.c2 || {}).blocked && !GD.acct[5555].pos.length", 6)
    after = [(t, int(p.get("ctidTraderAccountId", 0))) for t, p in CT_TRADE["log"][mark:] if t in (2111, 2108)]
    check("TWO_KEPT_APART: a hit on 5555 sends nothing for 4242", ok and after and all(a == 5555 for _, a in after), after)
    # CONFIRM_FAST: one read under the line, no more ticks → the broker's figure (asked at once) confirms it
    CT_TRADE["balance"] = 10000000; tick(1, 1.1000)
    await E("() => { GD.state.c1 = {}; GD.mem.c1 = {}; }"); add_pos(POS(9106, 1, 10000000, 1, 1.1))
    ok = await wait(pg, "() => gdAcct(4242).fresh && GD.acct[4242].pos.some(p => p.positionId === 9106) && GD.acct[4242].bal === 100000 && !(GD.state.c1 || {}).blocked", 10)
    await asyncio.sleep(0.5); t0 = time.time(); tick(1, 1.0560)                  # the earlier closes count toward today, so the line sits near 95,833
    hit = await wait(pg, "() => (GD.state.c1 || {}).blocked", 3); dt = time.time() - t0
    check("CONFIRM_FAST: a single read under the line is confirmed by the broker within 1 s", ok and hit and dt <= 1.0 and 9106 in IDS(2111, "positionId"), [ok, hit, round(dt, 2)])
    # NO_TG
    await E("() => { ncShow(true); ncSetView(true); }")
    r = await E("() => [NC.filter(n => n.kind === 'Challenge').length, NC.filter(n => n.kind === 'Challenge').every(n => n.noTg), !!document.querySelector('[data-ncrow=\"Challenge\"]'), !!document.querySelector('[data-ncrow=\"Challenge\"] [data-ncw=\"phone\"]')]")
    check("NO_TG: guard alerts are in-app only; the Challenge row has no Phone box", r[0] > 0 and r[1] and r[2] and not r[3], r)
    await ctx.close()

async def part2b(b):
    print("2b) Paused does nothing, the Friday close, the target in one tick")
    seed42(); fc = {"on": True, "at": "04:50"}
    ctx, pg, jst = await open_app(b, {"c1": chal("c1", 4242, minDays=0, friClose=fc)})
    E = pg.evaluate
    ok = await wait(pg, "() => typeof gdAcct === 'function' && gdAcct(4242).fresh && GD.acct[4242].pos.length === 2", 30)
    # PAUSE_STOPS
    await E("() => { GD.rules.c1.on = false; gdSync(); }"); tick(1, 1.1810); await asyncio.sleep(1.5)
    check("PAUSE_STOPS: paused → crossing the target does nothing", ok and not L(2111) and not L(2108) and await E("() => !(GD.state.c1 || {}).blocked"), [len(L(2111)), len(L(2108))])
    tick(1, 1.1000); await E("() => { GD.rules.c1.on = true; gdSync(); }")
    ok = await wait(pg, "() => gdAcct(4242).fresh && GD.acct[4242].pos.length === 2", 15)
    # FRIDAY
    await E("() => gdFriday(gdCh('c1'), Date.parse('2026-12-19T04:55:00+08:00'))")
    ok2 = await wait(pg, "() => !GD.acct[4242].pos.length && !GD.acct[4242].ord.length", 6)
    check("FRIDAY: Saturday 04:55 PHT with the close at 04:50 → all closed, no block", ok and ok2 and sorted(IDS(2111, "positionId")) == [9101, 9102] and IDS(2108, "orderId") == [5101]
          and await E("() => !(GD.state.c1 || {}).blocked") and await E(BELL + "('closed 2 trades before the weekend')") == 1, [IDS(2111, "positionId"), IDS(2108, "orderId")])
    # TARGET_ONE_TICK
    CT_TRADE["balance"] = 10000000; CT_TRADE["pos"] = [POS(9111, 1, 10000000, 1, 1.1), POS(9112, 2, 5000000, 2, 1.27002)]
    CT_TRADE["ord"] = [{"orderId": 5111, "tradeData": {"symbolId": 1, "volume": 1000000, "tradeSide": 1}, "orderType": 2, "limitPrice": 1.05}]
    ct_push(2126, {"ctidTraderAccountId": 4242, "executionType": 2})
    ok = await wait(pg, "() => gdAcct(4242).fresh && GD.acct[4242].pos.length === 2 && GD.acct[4242].ord.length === 1 && GD.acct[4242].bal === 100000", 15)
    await E("""() => { const ws = GD.sock[false].ws, io = window.__io = [], snd = ws.send.bind(ws);
      ws.send = d => { io.push(["out", JSON.parse(d).payloadType]); snd(d); }; ws.addEventListener("message", ev => io.push(["in", JSON.parse(ev.data).payloadType])); }""")
    n0 = len(CT_TRADE["log"]); t0 = time.time(); tick(1, 1.1810)
    hit = await wait(pg, "() => (GD.state.c1 || {}).blocked", 3); dt = time.time() - t0
    await wait(pg, "() => !GD.acct[4242].pos.length", 3)
    io = await E("() => window.__io"); outs = [i for i, x in enumerate(io) if x[0] == "out" and x[1] in (2111, 2108)]; ins = [i for i, x in enumerate(io) if x[0] == "in" and x[1] in (2126, 2132)]
    check("TARGET_ONE_TICK: one tick over the line → every close and cancel in one burst within 1 s, blocked", ok and hit and dt <= 1.0 and len(outs) == 3 and ins and max(outs) < min(ins)
          and sorted(IDS(2111, "positionId"))[-2:] == [9111, 9112] and 5111 in IDS(2108, "orderId") and await E("() => GD.state.c1.blocked.why") == "target"
          and await E(BELL + "('Target reached on Test c1')") == 1, [hit, round(dt, 2), io[:12]])
    await ctx.close()

async def part2c(b):
    print("2c) Early-target mode")
    seed42(orders=False); CT_TRADE["pos"] = [POS(9101, 1, 10000000, 1, 1.1)]
    day = NOW() - 3 * 864 * 10**5; CT_TRADE["deals"] = [
        {"dealId": 801, "positionId": 8001, "symbolId": 1, "volume": 1000000, "tradeSide": 1, "executionPrice": 1.1, "executionTimestamp": day - 60000},
        {"dealId": 802, "positionId": 8001, "symbolId": 1, "volume": 1000000, "tradeSide": 2, "executionPrice": 1.101, "executionTimestamp": day,
         "closePositionDetail": {"entryPrice": 1.1, "grossProfit": 10000, "swap": 0, "commission": 0, "balance": 10000000, "closedVolume": 1000000, "moneyDigits": 2}}]
    ctx, pg, jst = await open_app(b, {"c1": chal("c1", 4242, minDays=3, startedAt=NOW() - 10 * 864 * 10**5)})
    E = pg.evaluate
    ok = await wait(pg, "() => typeof gdAcct === 'function' && gdAcct(4242).fresh && GD.acct[4242].dealsAt > 0", 30)
    tick(1, 1.1810)
    hit = await wait(pg, "() => (GD.state.c1 || {}).blocked && !GD.acct[4242].pos.length", 5)
    r = await E("() => [GD.state.c1.blocked.why, GD.state.c1.blocked.early, guardDayKey(gdCh('c1'), Date.now()), guardGate(4242, { lots: 0.01, sym: 'EURUSD' })]")
    check("EARLY_MODE: target with 1 of 3 days → 'days still needed: 2', small trades from the next firm day", ok and hit and r[0] == "target" and r[1] and r[1]["from"] > r[2]
          and await E(BELL + "('Target reached · days still needed: 2')") == 1 and r[3] and "blocked" in r[3]["text"], r)
    await E("() => { GD.state.c1.blocked.early.from = guardDayKey(gdCh('c1'), Date.now()); }")      # the next firm day
    g = await E("() => [guardGate(4242, { lots: 0.01, sym: 'EURUSD' }), guardGate(4242, { lots: 0.02, sym: 'EURUSD' })]")
    check("EARLY_MODE gate: 0.01 lots pass, 0.02 are refused", g[0] is None and g[1] and g[1]["text"] == "Challenge guard: only 0.01 lots until the days are done", g)
    add_pos(POS(9301, 1, 100000, 1, 1.18, ago=301000)); add_pos(POS(9302, 1, 100000, 1, 1.18, ago=10000))
    for _ in range(24):
        if 9301 in IDS(2111, "positionId"): break
        await asyncio.sleep(0.25)
    await asyncio.sleep(1.5)
    check("EARLY_MODE: a 0.01 trade held 300 s is closed, a newer one stays", 9301 in IDS(2111, "positionId") and 9302 not in IDS(2111, "positionId"), [IDS(2111, "positionId"), await E("() => gdAcct(4242)")])
    await ctx.close()

async def part2d(b):
    print("2d) A firm that bans closing around news")
    nb = [{"kind": "newsBan", "value": {"mins": 0.1, "closeBanned": True}, "enforce": "block"}]
    WIN = "(ms => { window.calAll = () => [{ id: 't1', at: Date.now() + ms, ccy: 'EUR', title: 'Test release', impact: 'High' }]; GD.winsAt = {}; GD.wins = {}; })"
    for kind in ("target", "max"):
        seed42(orders=False); CT_TRADE["pos"] = [POS(9101, 1, 10000000, 1, 1.1)]
        ctx, pg, jst = await open_app(b, {"c1": chal("c1", 4242, minDays=0, extras=nb)})
        E = pg.evaluate
        ok = await wait(pg, "() => typeof gdAcct === 'function' && gdAcct(4242).fresh", 30)
        await E(WIN + "(2000)"); t0 = time.time()                       # a window from 4 s ago to 8 s from now
        if kind == "target":
            tick(1, 1.1810); hit = await wait(pg, "() => (GD.state.c1 || {}).blocked", 3); await asyncio.sleep(2)
            held = 9101 not in IDS(2111, "positionId")
            for _ in range(60):
                if 9101 in IDS(2111, "positionId"): break
                await asyncio.sleep(0.25)
            check("NEWS_HOLD: the target close waits for the window, then runs", ok and hit and held and 9101 in IDS(2111, "positionId") and time.time() - t0 >= 7, [hit, held, round(time.time() - t0, 1)])
        else:
            tick(1, 1.0190); hit = await wait(pg, "() => (GD.state.c1 || {}).blocked", 3)
            check("NEWS_HOLD: a max-loss hit in the window closes at once", ok and hit and 9101 in IDS(2111, "positionId") and time.time() - t0 < 2.5 and await E("() => GD.state.c1.blocked.why") == "max", [hit, round(time.time() - t0, 1)])
        await ctx.close()

# ---------------- part 3: the panel ----------------
PANEL_TXT = "() => (document.getElementById('gdPanel') || {}).innerText || ''"
async def part3(b):
    print("3) The Challenge guard panel on the Trade page")
    reset_ct(); ct_acct(5555, balance=10000000)
    T = NOW()
    rules = {"c1": chal("c1", 4242), "c2": chal("c2", 5555, name="Second"),
             "c3": chal("c3", 7777, name="Third", phase=1), "c4": chal("c4", 7778, name="Fourth")}
    state = {"c3": {"blocked": {"why": "target", "until": "nextPhase", "at": T - 3600000}, "hits": [{"id": "c3:target:2026-12-14", "at": T - 3600000, "why": "target", "eq": 108100, "by": "finder"}]},
             "c4": {"blocked": {"why": "max", "until": "manual", "at": T - 3600000}, "hits": [{"id": "c4:max:2026-12-14", "at": T - 3600000, "why": "max", "eq": 91900, "by": "mac"}]}}
    ctx, pg, jst = await open_app(b, rules, state=state, log=[{"at": T - 3600000, "id": "c3", "text": "Target reached at $108,100.00: closing everything", "by": "finder"}])
    E = pg.evaluate; G = jst["guard"]
    # PANEL
    ok = await wait(pg, "() => (" + PANEL_TXT + ")().includes('YOUR CHALLENGES') && (" + PANEL_TXT + ")().includes('Second')", 30)
    txt = await E(PANEL_TXT)
    await pg.locator("#gdPanel").scroll_into_view_if_needed(); await pg.wait_for_timeout(300); await pg.locator("#gdPanel").screenshot(path="guard_panel.png")
    check("PANEL: the Trade page shows the panel, its header and the seeded challenges", ok and "Challenge guard" in txt and "Test c1" in txt and "Second" in txt and "Other rules on this challenge" in txt and "What it did" in txt, txt[:300])
    # TOGGLES: the master switch pauses every challenge; each challenge has its own switch
    await pg.click("[data-gd=master]"); await asyncio.sleep(1.6)
    r = await E("() => [gdMasterOn(), gdStatus('c1'), document.querySelector('[data-gd=master]').getAttribute('aria-checked')]")
    put_all = any("_all" in x and x["_all"].get("on") is False for x in G.get("puts", []))
    await pg.click("[data-gd=master]"); await asyncio.sleep(0.3)
    await pg.click("[data-gdon=c2]"); await asyncio.sleep(1.6)
    r2 = await E("() => [gdMasterOn(), GD.rules.c2.on, gdStatus('c2'), document.querySelector('[data-gdon=c2]').getAttribute('aria-checked')]")
    check("TOGGLES: the master switch pauses all and is saved; a challenge's own switch turns it off", r == [False, "paused", "false"] and put_all and r2 == [True, False, "paused", "false"]
          and (G["rules"].get("c2") or {}).get("on") is False, [r, put_all, r2])
    await pg.click("[data-gdon=c2]")
    # PRESET_FILL: a new challenge from Alpha Capital, Pro 8%, Phase 1, start 100,000
    await pg.click("[data-gd=new]"); await wait(pg, "() => GDV.sel && !['c1','c2','c3','c4'].includes(GDV.sel)", 5)
    nid = await E("() => GDV.sel")
    for sel in ["[data-gdfirm=alpha]", "[data-gdprog=pro8]", "[data-gdph='1']"]:
        await pg.click(sel); await asyncio.sleep(0.2)
    await pg.fill("#gdF_start", "100000"); await pg.press("#gdF_start", "Tab"); await asyncio.sleep(0.3)
    await pg.click("[data-gdunit='$']"); await asyncio.sleep(0.2); v_usd = await pg.input_value("#gdF_target")
    await pg.click("[data-gdunit='%']"); await asyncio.sleep(0.2); v_pct = await pg.input_value("#gdF_target")
    basis = await E("() => { const s = document.getElementById('gdF_basis'); return s.options[s.selectedIndex].text; }")
    check("PRESET_FILL: Alpha Pro 8% phase 1 on 100,000 → target 8,000 ($) and 8 (%); daily from the start-of-day balance", v_usd == "8,000" and v_pct == "8" and basis == "start-of-day balance", [v_usd, v_pct, basis])
    # FUNDED_PAYOUT
    await pg.click("[data-gdph=funded]"); await asyncio.sleep(0.3)
    has_pay = await E("() => !!document.querySelector('[data-gdpay]')")
    await pg.click("[data-gdpay=onDemand]"); await asyncio.sleep(0.3); od = await E(PANEL_TXT)
    await pg.click("[data-gdpay=biWeekly]"); await asyncio.sleep(0.3); bw = await E(PANEL_TXT)
    check("FUNDED_PAYOUT: funded shows PAYOUTS; on-demand lists the best day 40%, bi-weekly doesn't", has_pay and "PAYOUTS" in od and "Best day" in od and "40%" in od and "Best day" not in bw, [has_pay, "Best day" in od, "Best day" in bw])
    # CONFIRM_REQUIRED
    await pg.click("[data-gdph='1']"); await asyncio.sleep(0.3)
    boxes = await E("() => [...document.querySelectorAll('[data-gdconf]')].map(x => x.dataset.gdconf)")
    d0 = await E("() => document.getElementById('gdTurnOn').disabled")
    for k in boxes[:-1]: await pg.check("[data-gdconf='%s']" % k)
    d1 = await E("() => document.getElementById('gdTurnOn').disabled")
    sw_blocked = await E("() => { const b = document.querySelector('[data-gdon=\"%s\"]'); return !b || b.disabled; }" % nid)
    await pg.check("[data-gdconf='%s']" % boxes[-1]); await asyncio.sleep(0.1)
    d2 = await E("() => document.getElementById('gdTurnOn').disabled")
    await pg.click("#gdTurnOn"); await asyncio.sleep(1.6)
    r = await E("() => [GD.rules['%s'].on, GD.rules['%s'].confirmed]" % (nid, nid))
    check("CONFIRM_REQUIRED: a new challenge can't be turned on until every number is ticked", len(boxes) >= 4 and d0 and d1 and sw_blocked and not d2 and r == [True, True]
          and (G["rules"].get(nid) or {}).get("confirmed") is True, [boxes, d0, d1, sw_blocked, d2, r])
    # SAVE_PUT: typing a new target sends one guardPut, a second after the last key
    await pg.click("[data-gdsel=c1]"); await asyncio.sleep(0.3); await pg.click("[data-gdunit='$']"); await asyncio.sleep(0.2)
    mark = len(G.get("puts", [])); await pg.fill("#gdF_target", ""); await pg.type("#gdF_target", "9000", delay=120); await asyncio.sleep(0.4)
    early = [x for x in G.get("puts", [])[mark:] if "c1" in x]
    await asyncio.sleep(1.4); puts = [x for x in G.get("puts", [])[mark:] if "c1" in x]
    check("SAVE_PUT: editing the target sends one guardPut (debounced) with the new value", not early and len(puts) == 1 and puts[0]["c1"].get("target") == 9000 and G["rules"]["c1"]["target"] == 9000, [len(early), puts])
    # NEXT_PHASE
    await pg.click("[data-gdsel=c3]"); await asyncio.sleep(0.3); await pg.click("#gdNext"); await asyncio.sleep(0.3)
    await pg.select_option("#gdNxPh", "2"); await pg.select_option("#gdNxAcct", "5555"); await pg.fill("#gdNxStart", "100000"); await pg.click("#gdNxGo")
    ok = await wait(pg, "() => GD.rules.c3.acctId == 5555 && !(GD.state.c3 || {}).blocked", 5); await asyncio.sleep(1.6)
    r = await E("() => [GD.rules.c3.target, GD.rules.c3.acctId, GD.rules.c3.phase, (GD.state.c3 || {}).blocked || null, (GD.state.c3.hits || []).length]")
    st3 = G["state"].get("c3") or {}; txt = await E(PANEL_TXT)
    check("NEXT_PHASE: phase 2 on 5555 with 100,000 → target 5,000, the block lifted, the old hit and log kept", ok and r == [5000, 5555, 2, None, 1] and G["rules"]["c3"]["target"] == 5000
          and st3.get("blocked") is None and len(st3.get("hits") or []) == 1 and "Target reached at $108,100.00" in txt, [r, st3.get("blocked"), "Target reached at $108,100.00" in txt])
    # UNBLOCK_TYPED
    await pg.click("[data-gdsel=c4]"); await asyncio.sleep(0.3)
    await pg.fill("#gdUnb", "nope"); await pg.click("#gdUnbGo"); await asyncio.sleep(0.5)
    still = await E("() => !!(GD.state.c4 || {}).blocked")
    await pg.fill("#gdUnb", "unblock"); await pg.click("#gdUnbGo"); await asyncio.sleep(0.8)
    r = await E("() => (GD.state.c4 || {}).blocked || null")
    check("UNBLOCK_TYPED: anything but UNBLOCK keeps the max-loss block; 'unblock' (any case) lifts it", still and r is None and (G["state"].get("c4") or {}).get("blocked") is None, [still, r])
    # CHIP: the nearest limit in the Trade watch
    await E("() => openTrade('CT:EURUSD')"); await wait(pg, "() => CTT.state === 'ready'", 15)
    tk = await wait(pg, "() => (document.getElementById('trGdChip') || {}).innerText && document.getElementById('trGdChip').innerText.includes('to go')", 10)
    await E("() => goPage('charts')")
    ok = await wait(pg, "() => document.getElementById('trWatch') && document.getElementById('trWatch').innerText.includes('to go')", 15)
    check("CHIP: the nearest limit shows in the Trade watch and on the ticket", ok and tk, [await E("() => (document.getElementById('trWatch') || {}).innerText.slice(0, 160)"), tk])
    await ctx.close()
    # PHONE
    reset_ct()
    ctx = await b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    await setup(ctx); jst2 = journal_state(rules_off=True); jst2["guard"]["rules"] = {"c1": chal("c1", 4242)}
    await route_journal(ctx, jst2); await route_keeper(ctx, keeper_state())
    await ctx.add_init_script("(s => { try { if (localStorage.getItem('__t_seeded')) return; Object.entries(s).forEach(([k, v]) => localStorage.setItem(k, v)); localStorage.setItem('__t_seeded', '1'); } catch (e) {} })(%s);" % json.dumps({"finder-ctrader": CT_CFG}))
    pg = await ctx.new_page(); pg.on("pageerror", lambda e: ERRS.append(str(e)))
    await pg.route_web_socket(re.compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), ct_handler(OPTS))
    await pg.goto("http://localhost:8765/#trade"); await asyncio.sleep(1.5)
    # phones: #trade is the Trade tab's own screen; the panel opens from Menu › Challenge guard (the Trade page on the Menu tab)
    await wait(pg, "() => typeof PH === 'object' && PH.on && !!document.querySelector('#phBar')", 30)
    await pg.evaluate("() => { phTab('menu'); phTab('menu'); document.querySelector('#phScreen [data-mi=\"guard\"]').click(); }"); await asyncio.sleep(0.5)
    ok = await wait(pg, "() => (" + PANEL_TXT + ")().includes('YOUR CHALLENGES')", 30)
    r = await pg.evaluate("() => { const p = document.getElementById('gdPanel'), g = p.querySelector('.gdgrid'); return [getComputedStyle(g).gridTemplateColumns.split(' ').length, p.scrollWidth <= p.clientWidth + 1, document.documentElement.scrollWidth <= 391]; }")
    check("PHONE: at 390×844 the panel is one column with no sideways scroll", ok and r == [1, True, True], r)
    await ctx.close()

MAC_TXT = "() => (document.getElementById('gdMac') || {}).innerText || ''"
MACBELL = "(t => NC.filter(n => n.kind === 'Challenge' && n.title.includes(t)))"
async def part4(b):
    print("4) The Mac guard's status in The Finder")
    reset_ct(); T = NOW(); R = {"c1": chal("c1", 4242)}
    # MAC_RUNNING
    ctx, pg, jst = await open_app(b, R, beats={"mac": {"at": T - 10000, "ver": "mac-1"}})
    ok = await wait(pg, MAC_TXT + "().includes('Running on your Mac')", 30); txt = await pg.evaluate(MAC_TXT)
    check("MAC_RUNNING: a 10-second-old Mac beat → Running on your Mac, last check, login OK, never-sleep line",
          ok and "seconds ago" in txt and "renews by itself" in txt and "never sleep while plugged in" in txt, txt[:300])
    # MAC_LOG_TO_BELL: two new Mac lines → two bell items, not again after a reload
    jst["guard"]["log"] = [{"at": T - 5000, "id": "c1", "text": "Closed EURUSD (target)", "by": "mac"}, {"at": T - 4000, "id": "c1", "text": "target reached at $108,100.00: closing everything", "by": "mac"},
                           {"at": T - 3000, "id": "c1", "text": "Finder line", "by": "finder"}]
    await pg.evaluate("() => gdMacWatch()"); await asyncio.sleep(1)
    n1 = await pg.evaluate("() => " + MACBELL + "('Mac guard: ').length")
    await pg.reload(); await asyncio.sleep(2); await pg.evaluate("() => gdMacWatch()"); await asyncio.sleep(1)
    n2 = await pg.evaluate("() => " + MACBELL + "('Mac guard: ').length")
    check("MAC_LOG_TO_BELL: two Mac log lines → two bell items, not repeated after a reload", n1 == 2 and n2 == 2, [n1, n2])
    # MAC_QUIET: the beat is 4 minutes old → the card says quiet, one bell item (warn: no open trades)
    jst["guard"]["beats"] = {"mac": {"at": T - 240000}}
    await pg.evaluate("() => gdMacWatch()"); await asyncio.sleep(1); await pg.evaluate("() => gdMacWatch()"); await asyncio.sleep(1)
    await wait(pg, MAC_TXT + "().includes('quiet since')", 10); txt = await pg.evaluate(MAC_TXT)
    q = await pg.evaluate("() => " + MACBELL + "('Mac guard quiet since').map(n => n.tone)")
    check("MAC_QUIET: a 4-minute-old beat → the card shows 'Mac guard quiet since' and one bell item", "Mac guard quiet since" in txt and q == ["warn"], [txt[:160], q])
    # MAC_NEEDS_LOGIN
    jst["guard"]["beats"] = {"mac": {"at": NOW() - 5000, "needsLogin": True}}
    await pg.evaluate("() => gdMacWatch()")
    ok = await wait(pg, MAC_TXT + "().includes('needs you to log in again')", 10)
    check("MAC_NEEDS_LOGIN: a beat carrying needsLogin → the card asks to log in again on the Mac", ok, (await pg.evaluate(MAC_TXT))[:200])
    # on the test's own port there's no setup button
    jst["guard"]["beats"] = {}; await pg.evaluate("() => gdMacWatch()"); await asyncio.sleep(1)
    absent = await pg.evaluate("() => !document.querySelector('[data-gd=macsetup]') && (" + MAC_TXT + ")().includes('localhost:8787')")
    await ctx.close()
    # MAC_QUIET_OPEN_TRADES: the same with an open position → tone down
    reset_ct(); CT_TRADE["pos"].append(POS(101))
    ctx, pg, jst = await open_app(b, R, beats={"mac": {"at": T - 240000}})
    await wait(pg, "() => GD.acct[4242] && GD.acct[4242].pos.length === 1", 30)
    await pg.evaluate("() => gdMacWatch()"); await asyncio.sleep(1)
    q = await pg.evaluate("() => " + MACBELL + "('Mac guard quiet since').map(n => n.tone)")
    check("MAC_QUIET_OPEN_TRADES: quiet with an open trade on a guarded account → tone down", q == ["down"], q)
    await ctx.close()
    # SETUP_BUTTON: served on 8787, the button POSTs /guard/setup with the session token
    serve(8787); posts = []
    async def init(ctx):
        async def guard_route(route):
            r = route.request
            if r.url.endswith("/guard/setup"): posts.append(json.loads(r.post_data or "{}")); return await route.fulfill(status=200, content_type="application/json", body='{"ok":true}')
            if r.url.endswith("/guard/status"): return await route.fulfill(status=200, content_type="application/json", body=json.dumps({"on": bool(posts), "needsLogin": False, "watching": {}, "lastBeat": None}))
            return await route.fulfill(status=204, body="")
        await ctx.route("**/guard/*", guard_route)
        # the site address points at this test server: the fake journal answers same-origin (the real site sends CORS headers)
        await ctx.add_init_script("try { localStorage.setItem('finder-keeper', JSON.stringify({ pass: '', url: 'http://localhost:8787' })); } catch (e) {}")
    ctx, pg, jst = await open_app(b, R, port=8787, init=init)
    ok = await wait(pg, "() => !!document.querySelector('[data-gd=macsetup]')", 30)
    if ok: await pg.click("[data-gd=macsetup]"); await asyncio.sleep(1.5)
    check("SETUP_BUTTON: on port 8787 'Turn on always-on guard' POSTs /guard/setup with the token; absent on other ports",
          ok and absent and len(posts) == 1 and posts[0].get("token") == "test-token" and str(posts[0].get("site", "")).startswith("http"), [ok, absent, posts])
    await ctx.close()

# ---------------- part 5: the final review's findings ----------------
OF = "4242:100000"
async def part5a(b):
    print("5a) Reads: money per price unit, a fill mid-read, closes made while away, the shared day start and peak")
    reset_ct(); CT_TRADE["follow"] = True; CT_PX[1] = (110000, 110002); CT_PX[2] = (127000, 127002)
    CT_TRADE["pos"] = [POS(9101, 1, 10000000, 1, 1.1)]
    ctx, pg, jst = await open_app(b, {"c1": chal("c1", 4242, minDays=0)})
    E = pg.evaluate
    ok = await wait(pg, "() => typeof gdAcct === 'function' && gdAcct(4242).fresh && GD.acct[4242].pos.length === 1 && GD.acct[4242].dealsAt > 0", 30)
    # K_MISMATCH: the feed's price at the broker's figure is off by 2 points while the trade is 3 points in → k must not lock in at 3×
    tick(1, 1.10010, glitch=True); await asyncio.sleep(0.6)
    CT_PX[1] = (110030, 110032); await E("() => gdPnl(4242)"); await asyncio.sleep(0.6)
    tick(1, 1.1031); await asyncio.sleep(2.6); tick(1, 1.1032); await asyncio.sleep(0.4)
    r = await E("() => [gdAcct(4242).eq - GD.acct[4242].bal, GD.acct[4242].kOf[9101]]")
    check("K_MISMATCH: a k learnt from a price 2 points off doesn't stick: the live P&L follows the broker", ok and r[0] is not None and abs(r[0] - 320) < 15, r)
    # STATE_OF: the day start and peak the Finder writes say which account they belong to
    await asyncio.sleep(6)
    sv = jst["guard"]["state"].get("c1") or {}
    check("STATE_OF: day start and peak are written with their account", (sv.get("dayStart") or {}).get("of") == OF and (sv.get("peak") or {}).get("of") == OF, [sv.get("dayStart"), sv.get("peak")])
    # ADOPT_PEAK: the Mac saw a higher peak; the Finder takes it on its next read of the store
    jst["guard"]["state"]["c1"]["peak"] = {"eodBal": 100000, "bal": 103000, "eq": 103000, "of": OF}
    await E("() => gdMacWatch()"); await asyncio.sleep(0.5)
    r = await E("() => (GD.state.c1.peak || {}).bal")
    check("ADOPT_PEAK: a higher peak in the store is taken by the Finder", r == 103000, r)
    await ctx.close()
    reset_ct(); CT_TRADE["follow"] = True; CT_PX[1] = (110000, 110002); CT_PX[2] = (127000, 127002); CT_TRADE["pos"] = [POS(9101, 1, 10000000, 1, 1.1)]
    ctx, pg, jst = await open_app(b, {"c1": chal("c1", 4242, minDays=0)})
    E = pg.evaluate
    ok = await wait(pg, "() => typeof gdAcct === 'function' && gdAcct(4242).fresh && GD.acct[4242].pos.length === 1 && GD.acct[4242].dealsAt > 0", 30)
    # SYNC_NO_FALSE_TARGET: a loser's stop fills; the book answers, the balance is late; a winner's tick in the gap mustn't read as the target
    CT_TRADE["pos"].append(POS(9102, 2, 10000000, 1, 1.27)); ct_push(2126, {"ctidTraderAccountId": 4242, "executionType": 3, "position": POS(9102, 2, 10000000, 1, 1.27)})
    tick(2, 1.2500); tick(1, 1.1700)
    ok = await wait(pg, "() => gdAcct(4242).fresh && GD.acct[4242].pos.length === 2 && Math.abs(gdAcct(4242).eq - 105000) < 20", 10)
    CT_TRADE["hold2121"] = True; CT_TRADE["pos"] = [x for x in CT_TRADE["pos"] if x["positionId"] != 9102]; CT_TRADE["balance"] = 9800000
    ct_push(2126, {"ctidTraderAccountId": 4242, "executionType": 3, "position": {**POS(9102, 2, 10000000, 1, 1.27), "positionStatus": 2},
                   "deal": {"dealId": 990, "positionId": 9102, "closePositionDetail": {"grossProfit": -200000, "balance": 9800000, "moneyDigits": 2}}})
    await asyncio.sleep(0.9); tick(1, 1.1810); await asyncio.sleep(1.5)
    r1 = [9101 in IDS(2111, "positionId"), await E("() => !!(GD.state.c1 || {}).blocked")]
    ct_release(4242); await asyncio.sleep(1.5)
    r2 = await E("() => [!!(GD.state.c1 || {}).blocked, gdAcct(4242).fresh, gdAcct(4242).eq]")
    check("SYNC_NO_FALSE_TARGET: between the book and the balance nothing is judged; no false target", ok and r1 == [False, False] and r2[0] is False and r2[1] and abs(r2[2] - 106100) < 20, [ok, r1, r2])
    await ctx.close()
    reset_ct(); CT_TRADE["follow"] = True; CT_PX[1] = (110000, 110002); CT_PX[2] = (127000, 127002); CT_TRADE["pos"] = [POS(9101, 1, 10000000, 1, 1.1)]
    ctx, pg, jst = await open_app(b, {"c1": chal("c1", 4242, minDays=0)})
    E = pg.evaluate
    ok = await wait(pg, "() => typeof gdAcct === 'function' && gdAcct(4242).fresh && GD.acct[4242].pos.length === 1 && GD.acct[4242].dealsAt > 0", 30)
    # RECONNECT_DEALS: away (socket down) while a trade closed at a $2,500 loss; back on a new firm day → the day start counts it
    CT_TRADE["hold2121"] = True
    at = max(await E("() => gdDayStartAt(gdCh('c1'), Date.now())") + 1000, NOW() - 60000)
    CT_TRADE["deals"] += [{"dealId": 991, "positionId": 9301, "symbolId": 1, "volume": 1000000, "tradeSide": 1, "executionPrice": 1.1, "executionTimestamp": at - 500},
                          {"dealId": 992, "positionId": 9301, "symbolId": 1, "volume": 1000000, "tradeSide": 2, "executionPrice": 1.075, "executionTimestamp": at,
                           "closePositionDetail": {"entryPrice": 1.1, "grossProfit": -250000, "swap": 0, "commission": 0, "balance": 9750000, "closedVolume": 1000000, "moneyDigits": 2}}]
    CT_TRADE["balance"] = 9750000
    await ct_drop(4242)
    await E("() => { GD.state.c1 = { ...(GD.state.c1 || {}), dayStart: { key: '2000-01-01', at: 0, balance: 1, equity: 1 } }; }")
    ok = await wait(pg, "() => GD.sock[false] && GD.sock[false].state === 'ready' && GD.acct[4242] && GD.acct[4242].pos.length === 1", 20)
    await asyncio.sleep(1.5); ct_release(4242)
    ok2 = await wait(pg, "() => gdAcct(4242).fresh && (GD.state.c1.dayStart || {}).key !== '2000-01-01'", 15)
    r = await E("() => GD.state.c1.dayStart")
    check("RECONNECT_DEALS: after a reconnect the closed trades are read again before the day start is taken", ok and ok2 and abs(r["balance"] - 100000) < 0.01, [ok, ok2, r])
    await ctx.close()

def deal_pair(pid, days_ago, net_cents, did):
    at = NOW() - days_ago * 864 * 10**5
    return [{"dealId": did, "positionId": pid, "symbolId": 1, "volume": 1000000, "tradeSide": 1, "executionPrice": 1.1, "executionTimestamp": at - 60000},
            {"dealId": did + 1, "positionId": pid, "symbolId": 1, "volume": 1000000, "tradeSide": 2, "executionPrice": 1.11, "executionTimestamp": at,
             "closePositionDetail": {"entryPrice": 1.1, "grossProfit": net_cents, "swap": 0, "commission": 0, "balance": 10000000, "closedVolume": 1000000, "moneyDigits": 2}}]

async def part5b(b):
    print("5b) Best day, the 'when a limit is hit' switches, an estimated day start")
    for enforce in ("warn", "block"):
        reset_ct(); CT_TRADE["follow"] = True; CT_PX[1] = (110000, 110002); CT_TRADE["pos"] = [POS(9101, 1, 10000000, 1, 1.1)]; CT_TRADE["deals"] = deal_pair(8101, 2, 100000, 801)
        bd = [{"kind": "bestDay", "value": 40, "enforce": enforce}]
        ctx, pg, jst = await open_app(b, {"c1": chal("c1", 4242, minDays=0, extras=bd, startedAt=NOW() - 10 * 864 * 10**5)})
        E = pg.evaluate
        ok = await wait(pg, "() => typeof gdAcct === 'function' && gdAcct(4242).fresh && GD.acct[4242].dealsAt > 0", 30)
        tick(1, 1.1070); await asyncio.sleep(2.5)                     # today +$700 against a cap of $666.67 (40% of the total)
        r = await E("() => [((GD.state.c1 || {}).blocked || {}).why || null, guardGate(4242, { lots: 0.01, sym: 'EURUSD' }), NC.filter(n => n.kind === 'Challenge' && /best-day/i.test(n.title)).length]")
        closed = 9101 in IDS(2111, "positionId")
        if enforce == "warn":
            check("BESTDAY_WARN: a reminder-only best day closes nothing, blocks nothing, says so once", ok and not closed and r[0] is None and r[1] is None and r[2] == 1, [ok, closed, r])
        else:
            check("BESTDAY_BLOCK: the cap blocks new orders and leaves the open trade alone", ok and not closed and r[0] == "bestDay" and r[1] and "best-day" in r[1]["text"], [ok, closed, r])
        await ctx.close()
    # ONHIT_SWITCHES: pending orders kept, no bell, when those are off
    seed42()
    ctx, pg, jst = await open_app(b, {"c1": chal("c1", 4242, minDays=0, onHit={"cancelPending": False, "block": True, "bell": False})})
    E = pg.evaluate
    ok = await wait(pg, "() => typeof gdAcct === 'function' && gdAcct(4242).fresh && GD.acct[4242].pos.length === 2", 30)
    tick(1, 1.0590); await asyncio.sleep(0.3); tick(1, 1.0580)
    hit = await wait(pg, "() => (GD.state.c1 || {}).blocked && !GD.acct[4242].pos.length", 6); await asyncio.sleep(2)
    n = await E("() => NC.filter(n => n.kind === 'Challenge' && n.title.startsWith('Daily loss limit on')).length")
    check("ONHIT_SWITCHES: 'Cancel pending orders' and 'Show it in the bell' off → the order stays, no bell item", ok and hit and 5101 not in IDS(2108, "orderId") and n == 0, [ok, hit, IDS(2108, "orderId"), n])
    # DAY_EST: an estimated day start says so on the daily meter
    await E("() => { const s = GD.state.c1; s.blocked = null; s.dayStart = { ...(s.dayStart || {}), key: guardDayKey(gdCh('c1'), Date.now()), approx: true }; gdPaint(true); }")
    await asyncio.sleep(0.5)
    t = await E(PANEL_TXT)
    check("DAY_EST: the panel says when the day start is estimated", "Day start estimated" in t, t[:400])
    await ctx.close()

async def part5c(b):
    print("5c) A MEXC challenge's loss limit")
    reset_ct()
    async def init(ctx): await ctx.add_init_script("try { localStorage.setItem('finder-mexc-trade', JSON.stringify({ key: 'k', secret: 's' })); } catch (e) {}")
    ctx, pg, jst = await open_app(b, {"m1": chal("m1", None, venue="mx", minDays=0)}, init=init)
    E = pg.evaluate
    await E(r"""() => { window.__mxEq = 100000; window.__mxCalls = [];
      window.mxtRefresh = async () => { await new Promise(r => setTimeout(r, 150)); const e = window.__mxEq;
        MXT.asset = { equity: e, unrealized: e - 100000 }; MXT.orders = []; MXT.err = null;
        MXT.positions = window.__mxShut ? [] : [{ positionId: 77, symbol: 'BTC_USDT', positionType: 1, holdVol: 10, openType: 1, unrealised: e - 100000, createTime: Date.now() - 60000 }]; };
      window.mxtReq = async (m, p, body) => { window.__mxCalls.push([m, p]); if (/order\/create/.test(p)) window.__mxShut = true; return {}; }; }""")
    ok = await wait(pg, "() => typeof GD !== 'undefined' && GD.on && GD.mx.at > 0 && gdStatus('m1') === 'watching'", 30)
    await E("() => { window.__mxEq = 95900; }")
    hit = await wait(pg, "() => ((GD.state.m1 || {}).blocked || {}).why === 'daily'", 8)
    r = await E(r"() => window.__mxCalls.filter(c => /order\/create/.test(c[1])).length")
    check("MX_LOSS: a MEXC challenge under its daily line is confirmed at once and closed", ok and hit and r >= 1, [ok, hit, r])
    await ctx.close()

async def part5d(b):
    print("5d) No challenges, no store traffic")
    reset_ct()
    ctx, pg, jst = await open_app(b, {})
    E = pg.evaluate
    await wait(pg, "() => typeof GD !== 'undefined' && GD.on", 20)
    n0 = len(jst["calls"]); await E("() => { gdMacWatch(); gdBeat(Date.now()); }"); await asyncio.sleep(1)
    calls = [c for c in jst["calls"][n0:] if str(c).startswith("guard")]
    check("IDLE_NO_TRAFFIC: with no challenges the Mac check and the beat ask the store nothing", not calls, calls)
    await ctx.close()

# ---------------- part 6: the final review's minor findings ----------------
NEWS = {"kind": "newsBan", "value": {"mins": 2, "closeBanned": True}, "enforce": "block"}
async def ready42(pg, n=None):
    return await wait(pg, "() => typeof gdAcct === 'function' && gdAcct(4242).fresh && GD.acct[4242].dealsAt > 0" + ("" if n is None else " && GD.acct[4242].pos.length === %d" % n), 30)

async def part6a(b):
    print("6a) The Mac card on Blob, 'not found', a missing balance, a rejected close, a second hit the same day")
    seed42(orders=False); CT_TRADE["reject"] = {"9101": 1}
    ctx, pg, jst = await open_app(b, {"c1": chal("c1", 4242, minDays=0)})
    E = pg.evaluate
    ok = await ready42(pg, 2)
    # MAC_NEEDS_REDIS: the store answers the beat with 503 (Blob) → the Mac card says the always-on guard needs Upstash Redis
    jst["guard"]["redis"] = False
    await E("() => gdBeat(Date.now())"); await asyncio.sleep(0.6); await E("() => gdPaint(true)")
    t = await E("() => (document.getElementById('gdMac') || {}).innerText || ''")
    check("MAC_NEEDS_REDIS: on a Blob store the Mac card says the always-on guard needs Upstash Redis", "needs Upstash Redis" in t, t[:300])
    # GONE_NARROW: only a missing position or order counts as closed
    r = await E("""() => [gdGone({ code: 'POSITION_NOT_FOUND' }), gdGone({ message: 'Position not found' }), gdGone({ code: 'ORDER_NOT_FOUND' }),
      gdGone({ code: 'TRADING_ACCOUNT_NOT_FOUND', message: 'Trading account not found' }), gdGone({ code: 'SYMBOL_NOT_FOUND', message: 'Symbol not found' })]""")
    check("GONE_NARROW: 'not found' is closed only for a position or an order", r == [True, True, True, False, False], r)
    # BAL_MISSING: a 2121 answer with no balance leaves the last one
    CT_TRADE["balance"] = None; await E("() => gdBal(4242).catch(() => {})"); await asyncio.sleep(0.3)
    r = await E("() => GD.acct[4242].bal"); CT_TRADE["balance"] = 10000000
    check("BAL_MISSING: a balance answer without a balance isn't read as $0", ok and r == 100000, r)
    # REJECTED_CLOSE: the daily limit; cTrader rejects the first close → logged as couldn't close, not closed
    sym = await E("() => GD.acct[4242].pos.find(p => p.positionId === 9101).sym")
    tick(1, 1.0590); await asyncio.sleep(0.3); tick(1, 1.0580)
    await wait(pg, "() => (GD.state.c1 || {}).blocked", 6); await asyncio.sleep(1.5)
    lines = await E("() => GD.log.map(l => l.text)")
    i_bad = next((i for i, l in enumerate(lines) if l.startswith("Couldn't close " + sym)), None); i_ok = next((i for i, l in enumerate(lines) if l.startswith("Closed " + sym)), None)
    check("REJECTED_CLOSE: a close cTrader rejects is 'couldn't close', not 'closed'", i_bad is not None and (i_ok is None or i_ok > i_bad), lines[-8:])
    # REHIT_ALERT: unblocked by you, the same limit again the same day → a second bell item
    await wait(pg, "() => !GD.acct[4242].pos.length", 12)
    n1 = await E(BELL + "('Daily loss limit on Test c1')")
    await E("() => gdUnblock('c1', 'UNBLOCK')")
    CT_TRADE["pos"].append(POS(9105, 1, 1000000, 1, 1.06)); ct_push(2126, {"ctidTraderAccountId": 4242, "executionType": 3, "position": POS(9105, 1, 1000000, 1, 1.06)})
    tick(1, 1.0590); await asyncio.sleep(0.3); tick(1, 1.0580)
    await wait(pg, "() => (GD.state.c1 || {}).blocked", 8); await asyncio.sleep(1.5)
    n2 = await E(BELL + "('Daily loss limit on Test c1')"); mx = await E(BELL + "('Max loss limit')")
    check("REHIT_ALERT: the same limit again after Unblock rings again", n1 == 1 and n2 == 2 and mx == 0, [n1, n2, mx])
    await ctx.close()

async def part6b(b):
    print("6b) A block lifted elsewhere, a held trade still guarded against the loss lines")
    reset_ct(); CT_TRADE["follow"] = True; CT_PX[1] = (110000, 110002)
    st = {"c1": {"blocked": {"why": "daily", "until": NOW() + 3600e3, "at": NOW() - 60000}}}
    ctx, pg, jst = await open_app(b, {"c1": chal("c1", 4242, minDays=0)}, state=st)
    E = pg.evaluate
    ok = await wait(pg, "() => typeof gdAcct === 'function' && GD.acct[4242] && GD.acct[4242].posAt > 0 && (GD.state.c1 || {}).blocked", 30)
    # STALE_BLOCK: lifted on another device; a trade opened after it isn't closed by this device's old block
    jst["guard"]["state"]["c1"].update(blocked=None, lift=NOW()); jst["guard"]["rev"] += 1
    add_pos(POS(9150, ago=1000)); await asyncio.sleep(3)
    r = await E("() => [!!(GD.state.c1 || {}).blocked, GD.acct[4242].pos.length]")
    check("STALE_BLOCK: a block lifted elsewhere doesn't close a trade opened after it", ok and 9150 not in IDS(2111, "positionId") and r == [False, 1], [ok, IDS(2111, "positionId"), r])
    await ctx.close()
    reset_ct(); CT_TRADE["follow"] = True; CT_PX[1] = (110000, 110002)
    st = {"c1": {"blocked": {"why": "target", "until": "nextPhase", "at": NOW() - 120000}}}
    ctx, pg, jst = await open_app(b, {"c1": chal("c1", 4242, minDays=0, extras=[NEWS])}, state=st)
    E = pg.evaluate
    await wait(pg, "() => typeof gdAcct === 'function' && GD.acct[4242] && GD.acct[4242].posAt > 0 && GD.acct[4242].dealsAt > 0", 30)
    await E("() => { const n = Date.now(); GD.newsAt.c1 = n; GD.wins.c1 = [{ from: n - 60000, to: n + 3600e3, ccys: ['USD', 'EUR'], title: 'test' }]; GD.winsAt.c1 = n + 1e9; }")
    add_pos(POS(9101, 1, 10000000, 1, 1.1))                    # opened in the news window, while the target block holds
    ok = await wait(pg, "() => gdAcct(4242).fresh && GD.acct[4242].pos.length === 1", 15)
    tick(1, 1.1000); await asyncio.sleep(2)
    held = 9101 not in IDS(2111, "positionId")
    # HELD_LOSS: a trade held back by the firm's news window still closes at a loss line
    tick(1, 1.0590); await asyncio.sleep(0.3); tick(1, 1.0580)
    closed = await wait(pg, "() => !GD.acct[4242].pos.length", 8)
    check("HELD_LOSS: a trade held for the news window closes anyway at the daily loss line", ok and held and closed and 9101 in IDS(2111, "positionId"), [ok, held, closed, IDS(2111, "positionId")])
    await ctx.close()

async def part6c(b):
    print("6c) Early-target mode ends when the days are done; other rules and a next phase need confirming")
    reset_ct(); CT_TRADE["follow"] = True; CT_PX[1] = (110000, 110002)
    CT_TRADE["deals"] = deal_pair(8101, 1, 1000, 801) + deal_pair(8102, 2, 1000, 811) + deal_pair(8103, 3, 1000, 821)
    st = {"c1": {"blocked": {"why": "target", "until": "nextPhase", "at": NOW() - 4 * 864 * 10**5, "early": {"from": "2000-01-01"}}}}
    ctx, pg, jst = await open_app(b, {"c1": chal("c1", 4242, minDays=3, startedAt=NOW() - 10 * 864 * 10**5)}, state=st)
    E = pg.evaluate
    ok = await wait(pg, "() => typeof gdAcct === 'function' && GD.acct[4242] && GD.acct[4242].dealsAt > 0 && GD.acct[4242].deals.length === 3", 30)
    done = await wait(pg, "() => !((GD.state.c1 || {}).blocked || {}).early", 6)
    r = await E("() => [guardGate(4242, { lots: 0.01, sym: 'EURUSD' }), NC.filter(n => n.kind === 'Challenge' && /next phase/i.test(n.title)).length]")
    check("EARLY_DONE: with the minimum days done, early-target mode becomes the plain 'start the next phase' block",
          ok and done and r[0] and "blocked" in r[0]["text"] and r[1] == 1, [ok, done, r])
    await ctx.close()
    reset_ct()
    R = {"c1": chal("c1", 4242, confirmed=False, on=False, extras=[NEWS]), "c2": chal("c2", 4242, minDays=0)}
    ctx, pg, jst = await open_app(b, R, state={"c2": {"blocked": {"why": "target", "until": "nextPhase", "at": NOW() - 60000}}})
    E = pg.evaluate
    ok = await wait(pg, "() => !!document.querySelector('#gdTurnOn')", 30)
    await E("() => document.querySelectorAll('[data-gdconf]').forEach(x => { if (x.dataset.gdconf !== 'extras' && !x.checked) x.click(); })"); await asyncio.sleep(0.3)
    r1 = await E("() => [!!document.querySelector('[data-gdconf=extras]'), document.getElementById('gdTurnOn').disabled]")
    await E("() => { const x = document.querySelector('[data-gdconf=extras]'); if (x) x.click(); }"); await asyncio.sleep(0.3)
    r2 = await E("() => document.getElementById('gdTurnOn').disabled")
    check("CONFIRM_EXTRAS: the firm's other rules need their own confirm before the guard turns on", ok and r1 == [True, True] and r2 is False, [ok, r1, r2])
    await E("() => gdNextPhase('c2', 2, '4242', 100000)"); await asyncio.sleep(0.3)
    r = await E("() => [gdCh('c2').confirmed, gdCh('c2').on]")
    check("NEXT_PHASE_CONFIRM: a next phase's numbers need confirming before the guard acts on them", r == [False, False], r)
    await ctx.close()

async def part6d(b):
    print("6d) No empty news windows for the Mac, a guard that can't start here, the 80% heads-up after a reload")
    reset_ct(); CT_TRADE["follow"] = True; CT_PX[1] = (110000, 110002)
    good = [{"from": NOW() + 3600e3, "to": NOW() + 3900e3, "ccys": ["USD"], "title": "CPI"}]
    ctx, pg, jst = await open_app(b, {"c1": chal("c1", 4242, minDays=0, extras=[NEWS])}, state={"c1": {"newsWin": good}})
    E = pg.evaluate
    ok = await wait(pg, "() => typeof gdStatus === 'function' && gdStatus('c1') === 'watching'", 30)
    await E("() => { CAL.items = []; CAL.weeks = {}; GD.newsAt = {}; gdTimer(); }"); await asyncio.sleep(1)
    r = (jst["guard"]["state"].get("c1") or {}).get("newsWin")
    check("NEWS_NO_EMPTY: before the calendar has loaded, the Mac's news windows aren't wiped", ok and r == good, [ok, r])
    await ctx.close()
    for mac in (False, True):
        reset_ct()
        async def init(ctx): await ctx.add_init_script("try { localStorage.removeItem('finder-ctrader'); } catch (e) {}")
        ctx, pg, jst = await open_app(b, {"c1": chal("c1", 4242)}, init=init, beats={"mac": {"at": NOW()}} if mac else None)
        E = pg.evaluate
        await wait(pg, "() => typeof gdMinute === 'function'", 20)
        await E("() => gdMinute()"); await asyncio.sleep(1.5)
        n = await E("() => NC.filter(n => n.kind === 'Challenge' && /isn't running here/i.test(n.title)).length")
        if mac: check("NO_START_QUIET: with the Mac guard running, a device that can't run the guard says nothing", n == 0, n)
        else: check("NO_START_BELL: a device that can't run the guard, with nothing else watching, says so in the bell", n == 1, n)
        await ctx.close()
    seed42(orders=False)
    ctx, pg, jst = await open_app(b, {"c1": chal("c1", 4242, minDays=0)})
    E = pg.evaluate
    ok = await ready42(pg, 2)
    tick(1, 1.0670); await asyncio.sleep(1.5)
    n1 = await E(BELL + "('daily loss limit is')"); await asyncio.sleep(6)
    saved = json.loads(json.dumps(jst["guard"]["state"]))
    await ctx.close()
    seed42(orders=False)
    ctx, pg, jst = await open_app(b, {"c1": chal("c1", 4242, minDays=0)}, state=saved)
    E = pg.evaluate
    ok2 = await ready42(pg, 2)
    tick(1, 1.0670); await asyncio.sleep(1.5); tick(1, 1.0671); await asyncio.sleep(1.5)
    n2 = await E(BELL + "('daily loss limit is')")
    check("WARN_PERSIST: the 80% heads-up isn't repeated after a reload", ok and ok2 and n1 == 1 and n2 == 0 and (saved.get("c1") or {}).get("warned"), [ok, ok2, n1, n2, (saved.get("c1") or {}).get("warned")])
    await ctx.close()

PARTS = {"part1": part1, "part2a": part2a, "part2b": part2b, "part2c": part2c, "part2d": part2d, "part3": part3, "part4": part4, "part5a": part5a, "part5b": part5b, "part5c": part5c, "part5d": part5d,
         "part6a": part6a, "part6b": part6b, "part6c": part6c, "part6d": part6d}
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
