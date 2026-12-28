"""Journal capture (spec 2026-12-28-journal-capture-review-design.md): a page for an open trade and notes that survive the close (part1), the pictures (part2),
catching up and trouble (part3), checklist, confidence and rules (part4), setups and your own models (part5), the phone (part6). Mocks only."""
import asyncio, sys, os, re, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
OPTS = {"secret": "sec", "token": "tok", "live": True, "scope": "SCOPE_TRADE", "demo2": True, "names": True}
CT_CFG = json.dumps({"clientId": "cid", "clientSecret": "sec", "accessToken": "tok", "refreshToken": "ref", "expAt": 4102444800000, "scope": "trading"})
F = []; ERRS = []; SHOTS = os.environ.get("SHOTS")
def check(name, ok, detail=""):
    print(("   ok " if ok else "   FAIL ") + name + (" · " + str(detail)[:700] if detail and not ok else ""))
    if not ok: F.append(name)
async def wait(pg, js, secs=20):
    for _ in range(secs * 5):
        try:
            if await pg.evaluate(js): return True
        except Exception: pass
        await asyncio.sleep(0.2)
    return False
async def open_app(b, jst, broker=True, phone=False, storage=None, init=None, hash="journal"):
    """One device: its own browser profile on the shared journal server jst. broker=False: no cTrader (a device that only reads the journal)."""
    ctx = await (b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True) if phone else b.new_context(viewport={"width": 1400, "height": 1000}))
    await setup(ctx); await route_journal(ctx, jst); await route_keeper(ctx, keeper_state())
    st = {**({"finder-ctrader": CT_CFG} if broker else {}), **(storage or {})}
    await ctx.add_init_script("(s => { try { if (localStorage.getItem('__t_seeded')) return; Object.entries(s).forEach(([k, v]) => localStorage.setItem(k, v)); localStorage.setItem('__t_seeded', '1'); } catch (e) {} })(%s);" % json.dumps(st))
    if init: await ctx.add_init_script("window.addEventListener('DOMContentLoaded', () => { %s });" % init)
    pg = await ctx.new_page(); pg.on("pageerror", lambda e: ERRS.append(str(e)))
    await pg.route_web_socket(re.compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), ct_handler(OPTS))
    await pg.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
    await pg.goto("http://localhost:8765/#" + hash)
    ok = await wait(pg, "() => typeof JN !== 'undefined' && JN.loaded.size > 0 && JN.getAt > 0")
    if broker: await pg.evaluate("() => cttConnect()"); ok = await wait(pg, "() => CTT.state === 'ready' && CT.state === 'ready'", 30) and ok
    if broker: PRE[0] = await pg.evaluate("() => { JNV.live = !!CTT.live; jnSaveView(); renderJournal(); return jnTradeId('ct', CTT.live, CTT.acct.ctidTraderAccountId, ''); }")
    if not ok: check("the app opened", False)
    return ctx, pg
PRE = ["ct:demo:777:"]            # the trading account the app picks, read once it's connected
TID = lambda pid: PRE[0] + str(pid)
SID = lambda n: CT_LIST.index(n) + 1
def fresh(): CT_TRADE.update({"pos": [], "ord": [], "log": [], "deals": []}); CT_TRADE.pop("pnl", None)
def add_pos(pid, sym="EURUSD", px=1.08, sl=1.078, tp=1.086, side=1, opened=None, vol=10000000):
    p = {"positionId": pid, "tradeData": {"symbolId": SID(sym), "volume": vol, "tradeSide": side, "openTimestamp": opened or int(time.time() * 1000)}, "price": px, "positionStatus": 1}
    if sl: p["stopLoss"] = sl
    if tp: p["takeProfit"] = tp
    CT_TRADE["pos"].append(p); return TID(pid)
def deals(pid, opened, closed, sym="EURUSD", entry=1.08, out=1.083, side=1, vol=10000000, gross=30000):
    """A closed trade in the broker's history. gross in cents."""
    CT_TRADE["deals"] += [{"dealId": pid * 10, "positionId": pid, "symbolId": SID(sym), "volume": vol, "tradeSide": side, "executionPrice": entry, "executionTimestamp": opened},
        {"dealId": pid * 10 + 1, "positionId": pid, "symbolId": SID(sym), "volume": vol, "tradeSide": 3 - side, "executionPrice": out, "executionTimestamp": closed,
         "closePositionDetail": {"entryPrice": entry, "grossProfit": gross, "swap": 0, "commission": 0, "balance": 1852034, "closedVolume": vol, "moneyDigits": 2}}]
    return TID(pid)
SEE = "async () => { await cttRefresh(); jnSeeOpen(); }"
async def see(pg): await pg.evaluate(SEE)
async def close_pos(pg, pid, **k):
    """Stopped out at the broker: the position is gone, its deals are in the history; the app finds out by itself."""
    p = next(x for x in CT_TRADE["pos"] if x["positionId"] == pid); CT_TRADE["pos"].remove(p); td = p["tradeData"]
    deals(pid, td["openTimestamp"], int(time.time() * 1000), entry=p["price"], side=td["tradeSide"], vol=td["volume"], **k)
    await pg.evaluate("async () => { await cttRefresh(); await jnSyncClosed(90, true); }")
async def flush(pg): await pg.evaluate("async () => { jneCommitAll(); await jnFlush(); await jnFlush(); }"); await asyncio.sleep(0.1)
async def reread(pg): await pg.evaluate("async () => { await jnLoad(); }"); await asyncio.sleep(0.2)
async def page(pg, id): await pg.evaluate("id => jnOpenTrade(id)", id); await wait(pg, "() => !!document.querySelector('.jned .jnl')", 8)
async def clear(pg): await pg.click(".jned"); await pg.keyboard.press("Control+a"); await pg.keyboard.press("Backspace")

async def part1(b):
    print("1) a page for an open trade, and notes that survive the close"); fresh(); jst = journal_state(); ctx, pg = await open_app(b, jst); E = pg.evaluate
    OPEN = add_pos(7001); await see(pg); await wait(pg, "() => !!document.querySelector('#jnOpenNow tr[data-jt]')", 5)
    r = await E("() => { const e = document.getElementById('jnOpenNow'); return e ? [e.querySelector('h3').textContent, e.querySelector('tr[data-jt] b').textContent] : null; }")
    check("OPEN_LIST: the journal lists it above the closed trades", r == ["Open now", "EUR/USD"], r)
    await page(pg, OPEN); await wait(pg, "() => /R/.test((document.getElementById('jnLive') || {}).textContent || '')", 12)
    r = await E("() => { const e = document.getElementById('jnPage'); return { head: e.querySelector('.jnhead h2') ? e.querySelector('.jnhead h2').textContent : '', live: (document.getElementById('jnLive') || {}).textContent, text: e.textContent, stop: !!document.getElementById('jnStop'), ran: !!document.getElementById('jnRan') }; }")
    check("OPEN_PAGE: a trade you just opened has a page with its live result", r["head"] == "EUR/USD" and re.search(r"[-+−][\d.]+R", r["live"] or "") and "Open now" in r["text"] and "How you got out" not in r["text"] and not r["stop"] and not r["ran"], {**r, "text": r["text"][:300]})
    await pg.wait_for_timeout(300)
    if await E("() => !!document.getElementById('jnWhy')"):
        await pg.fill("#jnWhy", "Base broke"); await pg.keyboard.press("Tab"); await pg.click("[data-jnmood='Calm']")
        await E("id => jnListDlg('tags', id)", OPEN); await pg.fill("#jnNew", "News"); await pg.click("#jnNewOk"); await pg.click(".chmjn .chmf [data-close]")
        await clear(pg); await pg.keyboard.type("Saw a base"); await flush(pg)
    o = jst["store"]["open"].get(OPEN) or {}
    check("OPEN_SAVED: notes, moods and a tag are saved on the open record", o.get("why") == "Base broke" and o.get("moods") == ["Calm"] and o.get("tags") == ["News"] and (o.get("page") or [{}])[0].get("x") == ["Saw a base"] and OPEN not in jst["store"]["trades"], o)
    await E("id => jnEditDlg(id)", OPEN); r = await E("() => ['jfSet', 'jfSession', 'jfStop', 'jfTarget'].map(k => !!document.getElementById(k))")
    check("OPEN_EDIT: setup and session can be edited, the broker's stop and target can't", r == [True, True, False, False], r)
    if r[0]: await pg.select_option("#jfSet", "m:NBB"); await pg.click("#jfOk"); await flush(pg)
    # typing as it closes
    await page(pg, OPEN); await pg.click(".jned"); await pg.keyboard.press("Control+End"); await pg.keyboard.type(", then"); await close_pos(pg, 7001); await pg.keyboard.type(" more"); await asyncio.sleep(1.2)
    focused = await E("() => document.activeElement.className"); await flush(pg); t = jst["store"]["trades"].get(OPEN) or {}
    check("TYPE_WHILE_CLOSING: text typed as it closes lands on the closed trade and the caret stays", (t.get("page") or [{}])[0].get("x") == ["Saw a base, then more"] and focused == "jned", [t.get("page"), focused])
    check("CLOSE_KEEPS: all of it is on the closed trade, the open record is gone", t.get("why") == "Base broke" and t.get("moods") == ["Calm"] and t.get("tags") == ["News"] and (t.get("edSetup") or {}).get("v", {}).get("model") == "NBB" and t.get("closed") and OPEN not in jst["store"]["open"], [t, jst["store"]["open"]])
    await E("() => document.activeElement.blur()"); await asyncio.sleep(0.4); r = await E("() => document.getElementById('jnPage').textContent")
    check("CLOSED_PAGE: after the close the same page shows the result", "How you got out" in r and "Open now" not in r, r[:200])

    # another device, without the broker, writes on a trade this one has just closed
    P2 = add_pos(7002); await see(pg); await flush(pg); ctx2, pg2 = await open_app(b, jst, broker=False); await page(pg2, P2)
    r = await pg2.evaluate("() => (document.getElementById('jnLive') || {}).textContent"); check("NO_BROKER: a device without the account says where the live result shows", "connected to this account" in (r or ""), r)
    await E("id => jnRecPut(id, { why: 'Newer', _t: { why: Date.now() + 60e3 } })", P2) if await E("() => typeof jnRecPut === 'function'") else None
    await close_pos(pg, 7002); await flush(pg); net0 = jst["store"]["trades"][P2]["net"]
    await pg2.evaluate("id => { jnPut('open', id, { next: 'Wait for the retest', why: 'Older', net: 999 }); }", P2); await flush(pg2)
    check("(set-up) the late note reached the server as a stray open record", P2 in jst["store"]["open"], jst["store"]["open"])
    await reread(pg); await flush(pg); t = jst["store"]["trades"][P2]
    check("LATE_NOTE: a note from another device after the close joins the trade", t.get("next") == "Wait for the retest" and t["net"] == net0 and P2 not in jst["store"]["open"], [t.get("next"), t["net"], net0, jst["store"]["open"]])
    check("LATE_OLD: an older late edit doesn't replace a newer one", t.get("why") == "Newer", t.get("why"))
    await ctx2.close()

    now = int(time.time() * 1000); S = deals(7003, now - 3 * 3600000, now - 2 * 3600000); await E("() => jnSyncClosed(90, true)"); await page(pg, S)
    r = await E("() => document.getElementById('jnPage').textContent"); st = await E("() => !!document.getElementById('jnStop')")
    check("SHUT: a trade that opened and closed while The Finder was shut says what isn't known and asks for the stop", "The Finder was closed during this trade" in r and st, r[:200])
    await ctx.close()

PARTS = {k: v for k, v in list(globals().items()) if re.match(r"part\d+$", k)}
async def main():
    serve(); want = [a for a in sys.argv[1:] if a in PARTS] or list(PARTS)
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for name in want:
            try: await PARTS[name](b)
            except Exception as e: check(name + " ran without a crash", False, str(e)[:600])
        print("errors:", F + ERRS[:4] or "none"); await b.close()
asyncio.run(main())
