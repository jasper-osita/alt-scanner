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

M1, H1, H4 = 60000, 3600000, 4 * 3600000
def px_at(at, sym="EURUSD"): return next(x for x in reversed(candles(sym, "1m")) if x[0] + M1 <= at)[4]
def mid_h4(): return (NOW // H4) * H4 - H4 + 100 * M1 + 20000          # 1 h 40 min 20 s into the last finished 4-hour candle
SPY = """() => { window.__sv = []; const real = shSVG; shSVG = (t, set, tf, k, d) => { const s = real(t, set, tf, k, d), n = q => s.querySelectorAll(q).length;
  window.__sv.push({ id: t.id, set, tf, last: k[k.length - 1], n: k.length, ma: n('.shma'), entry: n('.shentry'), stop: n('.shstop'), target: n('.shtarget'), exit: n('.shexit'), kinds: [...s.querySelectorAll('[data-shd]')].map(e => e.dataset.shd).sort(),
    texts: [...s.querySelectorAll('text')].map(e => e.textContent) }); return s; }; }"""
GOT = "(id, f) => { const r = jnRec(id); return !!(r && r[f]); }"
async def got(pg, id, f, secs=20):
    for _ in range(secs * 5):
        if await pg.evaluate("([id, f]) => { const r = jnRec(id); return !!(r && r[f]); }", [id, f]): return True
        await asyncio.sleep(0.2)
    return False
async def sent(pg): await wait(pg, "() => !Object.values(JNP.idx).some(x => x.q)", 10); await flush(pg)
SLOTS = ["h1", "h4", "m15"]
ids_of = lambda s: [s[k]["id"] for k in SLOTS if s and k in s]
def draw(id_at, type, pts, **k): return {"id": b36(id_at) + "abcd", "type": type, "pts": pts, **k}
def b36(n):
    s = ""
    while n: n, r = divmod(n, 36); s = "0123456789abcdefghijklmnopqrstuvwxyz"[r] + s
    return s

async def part2(b):
    print("2) the pictures"); fresh(); jst = journal_state(); at = mid_h4(); px = round(px_at(at), 5); D = px * 0.01
    pt = lambda t, p: {"t": t, "p": p}
    dr = [draw(at - 5 * H1, "hline", [pt(at - 5 * H1, px * 1.002)]), draw(at - 5 * H1, "rect", [pt(at - 9 * H1, px * .998), pt(at - 2 * H1, px * 1.004)]), draw(at - 4 * H1, "fib", [pt(at - 8 * H1, px * .99), pt(at - 3 * H1, px * 1.01)]),
          draw(at + 60000, "trend", [pt(at - 9 * H1, px), pt(at, px)]), draw(at - 5 * H1, "ray", [pt(at - 9 * H1, px), pt(at, px)], hid=True), draw(at - 5 * H1, "text", [pt(at - 9 * H1, px)], s={"txt": "note"})]
    ctx, pg = await open_app(b, jst, storage={"finder-drawings": json.dumps({"CT:EURUSD": dr})}); E = pg.evaluate; await E("() => { if (typeof shSVG === 'function') (%s)(); }" % SPY)
    O = add_pos(7101, px=px, sl=round(px - D, 5), tp=round(px + 2 * D, 5), opened=at); await see(pg); ok = await got(pg, O, "shotsIn"); await sent(pg)
    o = jst["store"]["open"].get(O) or {}; si = o.get("shotsIn") or {}
    check("IN: three pictures within seconds of the open", ok and sorted(k for k in si if k != "at") == SLOTS and all(i in jst["pics"] for i in ids_of(si)), o)
    if not ok: await ctx.close(); return
    sv = await E("() => window.__sv"); h4 = next(x for x in sv if x["tf"] == "h4"); start = at - 100 * M1 - 20000
    fine = [x for x in candles("EURUSD", "1m") if x[0] >= start and x[0] + M1 <= at]; full = next(x for x in candles("EURUSD", "4h") if x[0] == start)
    hi, lo = max([px, full[1]] + [x[2] for x in fine]), min([px, full[1]] + [x[3] for x in fine]); l = h4["last"]
    check("IN_NO_FUTURE: the H4 picture's last candle stops at the entry", l[0] == start and l[2] <= hi + 1e-5 and l[3] >= lo - 1e-5 and abs(l[4] - px) < 1e-9 and (l[2] < full[2] - 1e-4 or l[3] > full[3] + 1e-4) and len(fine) > 90, [l, hi, lo, full, len(fine)])
    check("IN_LAST: no picture has a candle from after the entry", all(x["last"][0] <= at and abs(x["last"][4] - px) < 1e-9 for x in sv), [x["last"] for x in sv])
    sizes = [(len(jst["pics"][i]["data"]) * 3 // 4, si[k]["w"]) for k, i in zip(SLOTS, ids_of(si))]; print("      sizes:", sizes)
    check("SIZE: each under 100 KB, 1200 wide or more", len(sizes) == 3 and all(z < 100_000 and w >= 1200 for z, w in sizes), sizes)
    r = {k: h4[k] for k in ("ma", "entry", "stop", "target", "exit")}
    check("DRAWN: averages, entry, stop and target are in it; no exit on the entry set", r == {"ma": 3, "entry": 1, "stop": 1, "target": 1, "exit": 0}, r)
    kinds = next(x for x in sv if x["tf"] == "m15")["kinds"]; check("MY_DRAWINGS: line, box and fib from before the entry are in; a later line, a hidden one and a text are not", kinds == ["fib", "hline", "rect"], kinds)
    if SHOTS:
        import base64
        for k, i in zip(SLOTS, ids_of(si)): open(SHOTS + "/in_%s.%s" % (k, jst["pics"][i]["type"].split("/")[1]), "wb").write(base64.b64decode(jst["pics"][i]["data"]))
    await page(pg, O); await wait(pg, "() => [...document.querySelectorAll('#jnShots img')].filter(i => i.naturalWidth > 0).length === 3", 8)
    r = await E("() => [document.querySelectorAll('#jnShots img').length, (document.getElementById('jnShots') || {}).textContent, document.querySelectorAll('.jned [data-pic]').length]")
    check("SECTION: the page shows the three, outside the notes", r[0] == 3 and "When you got in" in (r[1] or "") and r[2] == 0, r)
    if r[0]: await pg.click("#jnShots [data-shot]"); await asyncio.sleep(0.4); n = await E("() => document.querySelector('.jnbig img') ? document.querySelector('.jnbig img').src.length : 0"); check("BIG: a click opens it large", n > 1000, n); await E("() => chModalClose()")
    before = si; await E("() => { window.__sv = []; }"); await close_pos(pg, 7101, out=round(px + D, 5)); ok = await got(pg, O, "shotsOut"); await sent(pg); t = jst["store"]["trades"][O]; sv = await E("() => window.__sv")
    check("OUT: three more after the close, with the exit; the entry set is untouched", ok and t.get("shotsIn") == before and len(ids_of(t.get("shotsOut"))) == 3 and len(sv) == 3 and all(x["exit"] == 1 and x["set"] == "out" and abs(x["last"][4] - round(px + D, 5)) < 1e-9 for x in sv) and len(jst["pics"]) == 6, [sv, list(jst["pics"])])
    await page(pg, O); await clear(pg); await flush(pg); await E("() => { Object.values(JNP.idx).forEach(x => { if (x.due) x.due = 1; }); return jnpPump(); }"); await asyncio.sleep(0.3)
    check("NOT_IN_NOTES: clearing the page leaves them", len(jst["pics"]) == 6 and not [x for x in jst["store"]["trades"][O].get("page") or [] if x["k"] == "pic"], list(jst["pics"]))
    if SHOTS: await wait(pg, "() => [...document.querySelectorAll('#jnShots img')].filter(i => i.naturalWidth > 0).length === 6", 8); await pg.screenshot(path=SHOTS + "/trade.png", full_page=True)
    await ctx.close()

    fresh(); jst = journal_state(); c1, p1 = await open_app(b, jst); c2, p2 = await open_app(b, jst); O = add_pos(7102, px=px, sl=round(px - D, 5), opened=at)
    await asyncio.gather(see(p1), see(p2)); await got(p1, O, "shotsIn"); await got(p2, O, "shotsIn"); a, z = [ids_of(await p.evaluate("id => jnRec(id).shotsIn", O)) for p in (p1, p2)]; await sent(p1); await sent(p2)
    check("TWO_DEVICES: both capture the same trade, one set of ids", len(a) == 3 and a == z and len(jst["pics"]) == 3, [a, z, list(jst["pics"])]); await c1.close(); await c2.close()

def past(id, opened, closed, **k):
    px = next((x for x in reversed(candles("EURUSD", "1h")) if x[0] <= opened), candles("EURUSD", "1h")[0])[4]
    return {"sym": "CT:EURUSD", "name": "EUR/USD", "venue": "ct", "live": False, "acct": "777", "dir": "buy", "entry": round(px, 5), "exit": round(px * 1.002, 5), "volume": 1000000, "stop": round(px * .998, 5), "net": 20, "R": 1, "best": px, "worst": px, "bestAt": opened, "worstAt": opened,
            "opened": opened, "closed": closed, "month": time.strftime("%Y-%m", time.gmtime((closed + 8 * H1) / 1000)), **k}
async def part3(b):
    print("3) catching up, and trouble"); now = int(time.time() * 1000); DAY = 24 * H1
    fresh(); jst = journal_state(); S = jst["store"]; S["settings"]["shotsFrom"] = now - 40 * DAY; ID = lambda n: "ct:demo:777:%d" % n
    S["trades"][ID(1)] = past(1, now - 2 * DAY - H1, now - 2 * DAY); S["trades"][ID(2)] = past(2, now - 31 * DAY - H1, now - 31 * DAY); S["trades"][ID(3)] = past(3, now - 3 * DAY, now - 3 * DAY + H1, hand=True)
    ctx, pg = await open_app(b, jst); await got(pg, ID(1), "shotsOut", 60); await asyncio.sleep(1); await sent(pg); n = lambda i: len(ids_of(S["trades"][ID(i)].get("shotsIn"))) + len(ids_of(S["trades"][ID(i)].get("shotsOut")))
    r = {"recent": n(1), "old": n(2), "hand": n(3)}; check("CATCH_UP: closed 2 days ago while shut: both sets; 31 days ago or added by hand: none", r == {"recent": 6, "old": 0, "hand": 0}, r); await ctx.close()
    jst = journal_state(); S = jst["store"]; S["trades"][ID(1)] = past(1, now - 2 * DAY - H1, now - 2 * DAY); ctx, pg = await open_app(b, jst); await asyncio.sleep(3); await flush(pg)
    f = S["settings"].get("shotsFrom"); await page(pg, ID(1)); r = await pg.evaluate("() => !!document.getElementById('jnShots')")
    check("BEFORE: trades from before the feature get none, and their page doesn't mention it", n(1) == 0 and f and abs(f - now) < 60000 and r is False, [n(1), f, r])
    await pg.evaluate("() => jnLoad()"); await flush(pg); check("FROM_ONCE: the start mark is written once", S["settings"].get("shotsFrom") == f, [f, S["settings"].get("shotsFrom")]); await ctx.close()

    jst = journal_state(); S = jst["store"]; S["settings"]["shotsFrom"] = now - 40 * DAY
    for i in range(1, 6): S["trades"][ID(i)] = past(i, now - (10 - i) * DAY - H1, now - (10 - i) * DAY)
    ctx, pg = await open_app(b, jst, init="window.__ord = []; window.__on = 0; window.__most = 0; const c = shCandles; shCandles = async (...a) => { __ord.push(a[0].id); __on++; __most = Math.max(__most, __on); try { return await c(...a); } finally { __on--; } };")
    await got(pg, ID(1), "shotsOut", 110); r = await pg.evaluate("() => [window.__ord.slice(0, 2).sort(), window.__most, window.__ord.length]")
    check("TWO_AT_A_TIME: newest first, never more than two trades at once", r == [[ID(4), ID(5)], 2, 10], r); await ctx.close()

    fresh(); jst = journal_state(); ctx, pg = await open_app(b, jst); E = pg.evaluate; at = mid_h4(); px = round(px_at(at), 5); has = await E("() => typeof SHT === 'object'")
    if not has: check("the pictures script is there", False); await ctx.close(); return
    await E("() => { SHT.poll = 300; SHT.wait = 100; window.__st = 'connecting'; Object.defineProperty(CT, 'state', { get: () => window.__st, set: () => {}, configurable: true }); }"); O = add_pos(7201, px=px, sl=round(px * .99, 5), opened=at); await see(pg); await asyncio.sleep(1.2)
    r = await E("id => [SHT.tries, !!jnRec(id).shotsIn]", O); await page(pg, O); say = await E("() => (document.getElementById('jnShots') || {}).textContent"); await E("() => { Object.defineProperty(CT, 'state', { value: 'ready', writable: true, configurable: true, enumerable: true }); }"); ok = await got(pg, O, "shotsIn", 10)
    check("WAITS_FOR_PRICES: price connection down at the open → no try used, pictures arrive once it's back", r == [{}, False] and "Waiting for prices" in (say or "") and ok, [r, say, ok])
    await E("() => { const a = CT.acct; window.__ac = a; Object.defineProperty(CT, 'acct', { get: () => ({ ...a, ctidTraderAccountId: 4242 }), set: () => {}, configurable: true }); }"); OA = add_pos(7204, px=px, sl=round(px * .99, 5), opened=at); await see(pg); await asyncio.sleep(2)
    r = await E("id => [!!jnRec(id).shotsIn, SHT.tries[id] || 0, SHT.on.has(id), SHT.q.includes(id)]", OA); await E("() => { Object.defineProperty(CT, 'acct', { value: window.__ac, writable: true, configurable: true, enumerable: true }); }"); ok = await got(pg, OA, "shotsIn", 10)
    check("OWN_ACCOUNT: prices connected to another account → waits for the trade's own", r == [False, 0, False, True] and ok, [r, ok])
    r = await E("""async ([at, px, id]) => { const seen = [], real = shSVG; shSVG = (t, set, tf, k, d) => { seen.push([set, t.stop]); return real(t, set, tf, k, d); };
      JN.settings.shotsFrom = at - 864e5; jnPut('trades', id, { sym: 'CT:EURUSD', name: 'EUR/USD', venue: 'ct', live: false, acct: '777', dir: 'buy', opened: at, closed: at + 1200e3, month: jnMonth(at), entry: px, exit: px * 1.001, stop: px * .99, edStop: { v: px * .98 } }); shWant(id);
      for (let i = 0; i < 100 && !(jnRec(id) || {}).shotsOut; i++) await new Promise(r => setTimeout(r, 200)); shSVG = real; return seen.filter((x, i) => i % 3 === 0).map(([s, v]) => [s, Math.round(v / px * 1000)]); }""", [at, px, TID(7206)])
    check("LOGGED_OR_YOURS: the entry pictures show the stop as logged, the close ones yours", r == [["in", 990], ["out", 980]], [r])
    await E("() => { window.__k = ctKlines; ctKlines = async () => { throw new Error('no bars'); }; }"); O2 = add_pos(7202, px=px, sl=round(px * .99, 5), opened=at); await see(pg); await page(pg, O2)
    await wait(pg, "() => /Couldn't draw the pictures/.test((document.getElementById('jnShots') || {}).textContent || '')", 10); r1 = await E("() => (document.getElementById('jnShots') || {}).textContent"); tr = await E("id => SHT.tries[id]", O2)
    await E("() => { ctKlines = window.__k; }"); bt = await E("() => { const b = document.querySelector('#jnShots [data-shtry]'); if (b) b.click(); return !!b; }"); ok = await got(pg, O2, "shotsIn", 10)
    check("GIVES_UP_NICELY: no candles three times → says so with Try again, and Try again works", "Couldn't draw the pictures" in (r1 or "") and tr == 3 and bt and ok, [r1, tr, bt, ok])
    await sent(pg); base = len(jst["pics"]); jst["picdown"] = True; O3 = add_pos(7203, px=px, sl=round(px * .99, 5), opened=at); await see(pg); await got(pg, O3, "shotsIn"); await page(pg, O3)
    await wait(pg, "() => [...document.querySelectorAll('#jnShots img')].filter(i => i.naturalWidth > 0).length === 3", 6); shown = await E("() => [...document.querySelectorAll('#jnShots img')].filter(i => i.naturalWidth > 0).length"); n0 = len(jst["pics"]) - base
    jst["picdown"] = False; await E("() => jnpPump()"); await sent(pg); n1 = len(jst["pics"]) - base
    check("OFFLINE: the journal server is away → the pictures show here and are sent later", [shown, n0, n1] == [3, 0, 3], [shown, n0, n1]); await ctx.close()

    fresh(); jst = journal_state(); ctx, pg = await open_app(b, jst); await pg.evaluate("() => { const k = ctKlines; ctKlines = async (...a) => { const r = await k(...a); await new Promise(z => setTimeout(z, 600)); return r; }; }")
    add_pos(7301, px=px, opened=at); await see(pg); await asyncio.sleep(0.3); await pg.evaluate("() => authLogout()"); await asyncio.sleep(3); left = await pg.evaluate("async () => [Object.keys(JNP.idx).length, JNP.mem.size, SHT.q.length, SHT.on.size]")
    check("LOG_OUT: logging out mid-capture writes nothing", jst["pics"] == {} and left == [0, 0, 0, 0], [list(jst["pics"]), left]); await ctx.close()

CK = "() => { const e = document.getElementById('jnCk'); return e ? [e.dataset.score || '', e.dataset.band || '', e.querySelectorAll('[data-jnck]').length] : null; }"
async def part4(b):
    print("4) checklist, confidence, feelings and rules"); fresh(); now = int(time.time() * 1000); DAY = 24 * H1; ID = lambda n: "ct:demo:777:%d" % n
    jst = journal_state(); S = jst["store"]; S["settings"].update({"shotsFrom": now, "myMoods": ["Mine", "fomo"]}); A, N = ID(1), ID(2)
    S["trades"][A] = past(1, now - DAY - H1, now - DAY, setup={"model": "NBB", "grade": "A"}); S["trades"][N] = past(2, now - DAY - 3 * H1, now - DAY - 2 * H1, setup=None)
    ctx, pg = await open_app(b, jst, broker=False); E = pg.evaluate; await page(pg, A); T = S["trades"]
    if not await E(CK): check("the checklist is on the page", False); await ctx.close(); return
    seq = []
    for _ in range(3): await pg.click("[data-jnck='nbb1']"); seq.append((await E(CK))[:2])
    check("CK_TAP: a step goes done, missed, blank; the score follows", seq == [["1/1", "green"], ["0/1", "red"], ["", ""]], seq)
    await flush(pg); check("CK_CLEAR: with every answer taken back the trade keeps nothing", not T[A].get("ck") and not T[A].get("ckSteps"), T[A])
    await pg.click("[data-jnck='nbb1']"); await pg.click("[data-jnck='nbb2']"); await pg.click("[data-jnck='nbb2']"); await flush(pg); t = T[A]; before = await E(CK)
    check("CK_SAVED: answers and the steps used are on the trade", t.get("ck") == {"nbb1": True, "nbb2": False} and t["ckSteps"]["m"] == "NBB" and len(t["ckSteps"]["s"]) == 4 and before[:2] == ["1/2", "amber"], [t.get("ck"), t.get("ckSteps"), before])
    await E("() => { jnPut('settings', null, { 'steps:NBB': [{ id: 'x1', text: 'Only step' }] }); jnChanged(); }"); await asyncio.sleep(0.2); r = await E(CK)
    check("STEPS_KEPT: changing NBB's steps later leaves this trade's list and score", r == before, [r, before])
    await page(pg, N); r0 = await E("() => document.getElementById('jnCk').textContent"); await pg.click("#jnCkPick"); await pg.select_option("#jfSet", "m:V-Trade"); await pg.click("#jfOk"); await asyncio.sleep(0.3); r1 = await E(CK)
    check("NO_SETUP: no setup → 'Pick a setup and its steps show here', and picking one brings its steps", "Pick a setup and its steps show here" in r0 and r1[2] == 3, [r0, r1])
    await page(pg, A); await pg.click("[data-jnconf='high']"); c1 = await E("id => jnRec(id).conf", A); await pg.click("[data-jnconf='high']"); c2 = await E("id => jnRec(id).conf || null", A); await pg.click("[data-jnconf='low']")
    await pg.fill("#jnConfWhy", "Clean base"); await pg.keyboard.press("Tab"); await flush(pg); check("CONF: one of three, a second tap clears it; the why is saved", [c1, c2] == ["high", None] and T[A].get("conf") == "low" and T[A].get("confWhy") == "Clean base", [c1, c2, T[A].get("confWhy")])
    m = await E("() => [...document.querySelectorAll('[data-jnmood]')].map(x => x.dataset.jnmood)")
    check("MOODS: the longer list, your own ones kept, no doubles", "FOMO" in m and "Mine" in m and len(m) == 13 and len(m) == len({x.lower() for x in m}), m)
    await pg.click("[data-rk='r1']"); await pg.click("[data-rk='r3']"); await pg.click("[data-rk='r3']"); await flush(pg); asked = await E("() => document.querySelectorAll('dialog[open], .chmod').length")
    check("RULES: tapped rules are saved, kept or broken, and nothing asks", T[A].get("rulesKept") == {"r1": True, "r3": False} and asked == 0, [T[A].get("rulesKept"), asked])
    r = await E("async () => { const real = ruleGate; return String(real).includes('rulesKept') || String(real).includes('jnMyRules'); }"); check("RULES_NO_GATE: the order check doesn't look at your written rules", r is False, r)
    await E("() => { jnPut('settings', null, { 'steps:V-Trade': [{ id: 'h1', text: '<img src=x onerror=1>', hint: '&gt;<img src=x>' }], myRules: [{ id: 'h2', text: '<img src=x>' }] }); jnChanged(); }"); await page(pg, N)
    imgs = await E("() => document.querySelectorAll('#jnCk img, #jnTaps img').length"); tx = await E("() => document.getElementById('jnCk').textContent"); check("ESC: a step named <img onerror> shows as text", imgs == 0 and "<img src=x onerror=1>" in tx, [imgs, tx]); await ctx.close()

    fresh(); jst = journal_state(); ctx, pg = await open_app(b, jst); E = pg.evaluate; O = add_pos(7401); await see(pg); await E("id => { jnRecPut(id, { edSetup: { v: { model: 'NBB' } } }); }", O); await page(pg, O)
    await pg.click("[data-jnck='nbb1']"); await pg.click("[data-jnconf='medium']"); await pg.fill("#jnConfWhy", "Ok"); await pg.keyboard.press("Tab"); await pg.click("[data-rk='r2']"); await pg.click("[data-jnmood='Patient']"); await flush(pg)
    K = ["ck", "ckSteps", "conf", "confWhy", "rulesKept", "moods"]; a = [jst["store"]["open"][O].get(k) for k in K]; await close_pos(pg, 7401); await flush(pg); z = [jst["store"]["trades"][O].get(k) for k in K]
    check("OPEN_TOO: all of it works on an open trade and is there after the close", a == z and a[0] == {"nbb1": True} and a[2:] == ["medium", "Ok", {"r2": True}, ["Patient"]], [a, z]); await ctx.close()

MODEL = lambda name, rules=(), id=None, **k: {"id": id or name.lower(), "name": name, "icon": "", "tf": "5m", "what": "", "rules": list(rules), "trade": "", "notes": "", **k}
NAMES = "() => MYM.map(m => m.name).sort()"
async def part5(b):
    print("5) setups and rules, your own models on every device"); fresh(); now = int(time.time() * 1000); jst = journal_state(); S = jst["store"]; S["settings"]["shotsFrom"] = now; A = "ct:demo:777:1"; S["trades"][A] = past(1, now - 25 * H1, now - 24 * H1, setup={"model": "Sweep"})
    ctx, pg = await open_app(b, jst, broker=False, storage={"finder-my-models": json.dumps([MODEL("Sweep", ["Asia high taken", "Back inside"])])}); E = pg.evaluate
    if not await E("() => !!document.getElementById('jnSetups')"): check("the Setups and rules button is there", False); await ctx.close(); return
    await pg.click("#jnSetups"); await asyncio.sleep(0.3); SET = "() => [...document.querySelectorAll('#jnPage [data-set]')].map(e => [e.dataset.set, e.querySelectorAll('[data-step]').length])"; TX = "s => [...document.querySelectorAll(`#jnPage [data-set='${s}'] [data-step] [data-f=text]`)].map(e => e.value)"
    r = [await E("() => location.hash"), await E(SET), len(await E("() => [...document.querySelectorAll('#jnMyRules [data-step]')]"))]; check("PAGE: NBB, V-Trade and your own model with their steps, and your three rules", r == ["#journal/setups", [["NBB", 4], ["V-Trade", 3], ["Sweep", 2]], 3], r)
    q = lambda s, i, x: f"#jnPage [data-set='{s}'] [data-step]:nth-of-type({i}) {x}"
    id0 = (await E("() => jnStepsFor('NBB', JN.settings, MYM)[0].id")); await pg.fill(q("NBB", 1, "[data-f=text]"), "1H trend stacked my way (all three)"); await pg.keyboard.press("Tab"); await asyncio.sleep(0.2)
    await pg.fill("[data-set='NBB'] [data-new]", "New first"); await pg.keyboard.press("Enter"); await asyncio.sleep(0.2); foc = await E("() => document.activeElement.hasAttribute('data-new')")
    for i in (5, 4, 3, 2): await pg.click(q("NBB", i, "[data-up]")); await asyncio.sleep(0.1)
    await pg.click(q("NBB", 3, "[data-rm]")); await asyncio.sleep(0.1); await pg.click(q("NBB", 3, "[data-rm]")); await flush(pg); id1 = (S["settings"].get("steps:NBB") or [{}, {}])[1].get("id")
    await pg.reload(); await wait(pg, "() => typeof JN !== 'undefined' && JN.getAt > 0 && document.querySelectorAll('#jnPage [data-set]').length === 3"); texts = await E(TX, "NBB")
    check("EDIT: add, reword, move and remove a step; saved and there after a reload", texts == ["New first", "1H trend stacked my way (all three)", "Stop beyond the far side of the base"] and foc, [texts, foc]); check("ID_STAYS: a reworded step keeps its id", id0 == id1 == "nbb1", [id0, id1])
    await pg.click("[data-set='NBB'] [data-def]"); await asyncio.sleep(0.2); n = len(await E(TX, "NBB")); check("DEFAULTS: Back to the default steps brings the four back", n == 4, n)
    await pg.fill("#jnMyRules [data-new]", "Only two trades a day"); await pg.keyboard.press("Enter"); await asyncio.sleep(0.2); await flush(pg); await page(pg, A); r = await E("() => document.getElementById('jnTaps').textContent"); check("RULES_EDIT: a new rule shows on the trade page", "Only two trades a day" in r, r[:300])
    r = await E("() => [...document.querySelectorAll('[data-jnck]')].map(e => e.textContent)"); check("OWN_ON_TRADE: a trade with your own model shows its rules as steps", [x.strip() for x in r] == ["Asia high taken", "Back inside"], r)
    await E("() => jnRoute('setups')"); await pg.fill("[data-set='Sweep'] [data-new]", "Stop past the high"); await pg.keyboard.press("Enter"); await asyncio.sleep(0.2); await E("() => { goPage('guide'); guideSel = 'my:sweep'; renderGuide(true); }"); guide = await E("() => [...document.querySelectorAll('#guide .gcol ul li')].map(x => x.textContent)")
    await pg.click("#gEdit"); await pg.fill("#gfRules", "Asia high taken\nBack inside\nBack inside\nLess is more"); await pg.click("#gfSave"); await E("() => jnRoute('setups')"); await asyncio.sleep(0.2); steps = await E(TX, "Sweep")
    check("OWN: a step added to your own model is a rule line in the Model Guide, and the other way round", guide == ["Asia high taken", "Back inside", "Stop past the high"] and steps == ["Asia high taken", "Back inside", "Less is more"], [guide, steps]); await flush(pg)
    r = await E("() => { goPage('guide'); guideSel = 'NBB'; document.getElementById('gAdd').click(); return document.querySelector('#guide .pbh3').textContent; }"); check("GUIDE_SAYS: logged in, the form says every device has it", "the same on every device you log in to" in r, r)
    await E("() => jnRoute('setups')"); await pg.click("#jnAddSetup"); await asyncio.sleep(0.2); r = await E("() => [page, !!document.getElementById('gfName')]"); check("ADD_SETUP: opens the Model Guide's form", r == ["guide", True], r); await ctx.close()

    jst = journal_state(); S = jst["store"]; c1, p1 = await open_app(b, jst, broker=False, storage={"finder-my-models": json.dumps([MODEL("Sweep", ["a"])])}); await flush(p1)
    c2, p2 = await open_app(b, jst, broker=False, storage={"finder-my-models": json.dumps([MODEL("Fade", ["b"]), MODEL("sweep", ["other"], id="zz")])}); await flush(p2); await reread(p1); a, z = await p1.evaluate(NAMES), await p2.evaluate(NAMES)
    check("MODELS_MOVE: two devices with different own models end with both on both, once each", a == z == ["Fade", "Sweep"], [a, z, S["settings"].get("myModels")])
    await reread(p1); await reread(p2); n = await p1.evaluate("() => jnQSize(JN.q)"); check("MODELS_QUIET: nothing left to send once both agree", n == 0, n)
    # an edit made while the journal wasn't there (logged out): kept in the browser only
    await p2.evaluate("""() => { const i = MYM.findIndex(m => m.name === 'Fade'), g = JN.getAt; JN.getAt = 0; MYM[i] = { ...MYM[i], what: 'newer', at: Date.now() }; mymSave(); JN.getAt = g; }"""); await reread(p2); await flush(p2); await reread(p1)
    what = await p1.evaluate("() => MYM.find(m => m.name === 'Fade').what"); check("MODELS_LOGGED_OUT: a model edited while logged out keeps the edit after logging in", what == "newer", what)
    p2.on("dialog", lambda d: asyncio.ensure_future(d.accept())); await p2.evaluate("() => { goPage('guide'); guideSel = 'my:' + MYM.find(m => /sweep/i.test(m.name)).id; renderGuide(true); }"); await p2.click("#gDel"); await flush(p2); await reread(p1); await flush(p1); await reread(p2)
    a, z = await p1.evaluate(NAMES), await p2.evaluate(NAMES); check("MODELS_DELETE: deleted on one device, gone on the other after it loads", a == z == ["Fade"], [a, z])
    await p1.evaluate("() => { goPage('guide'); guideSel = 'my:' + MYM[0].id; renderGuide(true); }"); await p1.click("#gEdit"); await p1.fill("#gfName", "Fade the open"); await p1.click("#gfSave"); await flush(p1); await reread(p2); await flush(p2); await reread(p1); a, z = await p1.evaluate(NAMES), await p2.evaluate(NAMES)
    check("MODELS_RENAME: a renamed model isn't there twice", a == z == ["Fade the open"], [a, z])
    await p1.click("#gAdd"); await p1.fill("#gfName", "Sweep"); await p1.click("#gfSave"); await flush(p1); await reread(p2); z = await p2.evaluate(NAMES); check("MODELS_AGAIN: a deleted name can be used again", z == ["Fade the open", "Sweep"], z)
    await c1.close(); await c2.close()

async def part6(b):
    print("6) the phone"); fresh(); jst = journal_state(); ctx, pg = await open_app(b, jst, phone=True); E = pg.evaluate; O = add_pos(7501); await see(pg); await E("id => jnRecPut(id, { edSetup: { v: { model: 'NBB' } } })", O); await got(pg, O, "shotsIn", 60)
    await E("() => { phTab('watch'); phChartOpen('CT:EURUSD'); }"); await asyncio.sleep(1.5); await E("() => { const b = [...document.querySelectorAll('button')].find(b => b.offsetParent && b.id === 'phChMore' || b.dataset.phhub !== undefined); if (b) b.click(); else phSheet('hub'); }"); await asyncio.sleep(0.5)
    await pg.get_by_text("Journal this trade", exact=True).first.click(timeout=5000); await wait(pg, "() => !!document.getElementById('jnCk')", 8)
    await pg.locator("[data-jnconf='high']").tap(); await pg.locator("[data-jnck='nbb1']").tap(); await pg.locator("[data-rk='r1']").tap(); await asyncio.sleep(0.3)
    r = await E("id => { const o = jnRec(id), S = '#jnCk button, #jnTaps .jnpills button, #jnTaps .jntap, #jnShots button'; return { id: JNV.view, conf: o.conf, ck: o.ck, rk: o.rulesKept, scroll: document.documentElement.scrollWidth - innerWidth, n: document.querySelectorAll(S).length, small: [...document.querySelectorAll(S)].filter(b => b.offsetParent && b.getBoundingClientRect().height < 41.5).map(b => b.textContent.trim() + ' ' + b.getBoundingClientRect().height) }; }", O)
    check("PHONE: from the chart's 'Journal this trade' to an open trade's page, taps work, no sideways scroll", r["id"] == O and r["conf"] == "high" and r["ck"] == {"nbb1": True} and r["rk"] == {"r1": True} and r["scroll"] <= 0 and r["n"] > 20 and r["small"] == [], r)
    if SHOTS: await wait(pg, "() => [...document.querySelectorAll('#jnShots img')].filter(i => i.naturalWidth > 0).length === 3", 8); await pg.locator("#jnShots").scroll_into_view_if_needed(); await pg.screenshot(path=SHOTS + "/ph1.png"); await pg.locator("#jnCk").scroll_into_view_if_needed(); await pg.screenshot(path=SHOTS + "/ph2.png"); await pg.locator("#jnTaps").scroll_into_view_if_needed(); await pg.screenshot(path=SHOTS + "/ph3.png")
    await pg.locator("#jnShots [data-shot]").first.tap(); await wait(pg, "() => { const i = document.querySelector('.jnbig img'); return i && i.naturalWidth > 0; }", 5); await asyncio.sleep(0.3); w = await E("() => { const i = document.querySelector('.jnbig img'); return !!i && i.getBoundingClientRect().width >= innerWidth * 0.8 && document.documentElement.scrollWidth <= innerWidth; }")
    if SHOTS: await pg.screenshot(path=SHOTS + "/ph4.png")
    await pg.go_back(); await asyncio.sleep(0.5); still = await E("id => !document.querySelector('.jnbig') && JNV.view === id && page === 'journal'", O); check("PHONE_BIG: a picture opens full width and Back closes only the picture", [w, still] == [True, True], [w, still])
    await E("() => phJnOpen('setups')"); await asyncio.sleep(0.4); r = await E("() => [document.querySelectorAll('#jnPage .jnset').length, document.documentElement.scrollWidth - innerWidth, [...document.querySelectorAll('.jnstep .btn')].filter(b => b.getBoundingClientRect().height < 41.5).length, Math.min(...[...document.querySelectorAll('.jnstep [data-f=text]')].map(i => i.getBoundingClientRect().width))]")
    if SHOTS: await pg.screenshot(path=SHOTS + "/ph5.png"); await pg.set_viewport_size({"width": 1400, "height": 1000}); await asyncio.sleep(0.6); await E("() => jnRoute('setups')"); await asyncio.sleep(0.4); await pg.screenshot(path=SHOTS + "/sets.png")
    check("PHONE_SETUPS: setups and rules fit the phone", r[0] == 3 and r[1] <= 0 and r[2] == 0 and r[3] > 280, r); await ctx.close()

async def part7(b):
    print("7) two devices, half closes, slow saves"); fresh(); jst = journal_state(); c1, pg = await open_app(b, jst); E = pg.evaluate; S = jst["store"]
    T = add_pos(8001); await see(pg); await flush(pg); c2, p2 = await open_app(b, jst, broker=False); await page(p2, T)
    await p2.fill("#jnWhy", "Written on the phone"); await p2.keyboard.press("Tab"); await clear(p2); await p2.keyboard.type("Long note"); await flush(p2); known = await E("id => JN.open[id].why || null", T)
    await wait(pg, "() => !JW.syncing"); await close_pos(pg, 8001); await wait(pg, "() => !JW.syncing"); await flush(pg); t = S["trades"].get(T) or {}
    check("OTHER_DEVICE_NOTE: written on the phone, closed on the Mac that hadn't read it: it's on the closed trade", known is None and t.get("closed") and t.get("why") == "Written on the phone" and (t.get("page") or [{}])[0].get("x") == ["Long note"] and T not in S["open"], [known, t.get("why"), t.get("page"), list(S["open"])])

    T = add_pos(8002); await see(pg); await flush(pg); await reread(p2); await p2.evaluate("id => jnRecPut(id, { why: 'Late phone' })", T); await flush(p2)
    S["trades"][T] = {**{k: v for k, v in S["open"][T].items() if k not in ("why", "_t")}, "closed": int(time.time() * 1000), "exit": 1.081, "net": 5, "month": time.strftime("%Y-%m", time.gmtime(time.time() + 8 * 3600)), "_t": {k: v for k, v in S["open"][T]["_t"].items() if k != "why"}}; del S["open"][T]
    await reread(p2); await flush(p2); check("DELETED_MEANWHILE: the open record was removed with a note in it: this device's copy puts the note on the trade", S["trades"][T].get("why") == "Late phone", S["trades"][T].get("why")); CT_TRADE["pos"].clear(); await reread(pg); await see(pg)

    T = add_pos(8003); await see(pg); await flush(pg); await reread(p2); await p2.evaluate("id => jnRecPut(id, { why: 'While you were offline' })", T); await flush(p2); await wait(pg, "() => !JW.syncing")
    jst["down"] = True; await close_pos(pg, 8003); await wait(pg, "() => !JW.syncing"); await flush(pg); still = await E("id => [!!(JN.trades[id] || {}).closed, !!JN.q.open && JN.q.open[id] === null]", T)
    jst["down"] = False; await flush(pg); await reread(pg); await flush(pg); t = S["trades"].get(T) or {}
    check("CLOSED_OFFLINE: the server couldn't be read at the close: nothing is deleted unread, and the note joins once it's back", still == [True, False] and t.get("closed") and t.get("why") == "While you were offline" and T not in S["open"], [still, t.get("why"), list(S["open"])]); await c2.close()

    T = add_pos(8004); await see(pg); await flush(pg); await got(pg, T, "shotsIn", 60); await sent(pg); await page(pg, T); await clear(pg); await pg.keyboard.type("My note"); await E("() => { jneCommitAll(); document.activeElement.blur(); }")
    jst["put_delay"] = 1.5; await reread(pg); r = await E("() => document.querySelector('.jned').textContent"); jst["put_delay"] = 0; await asyncio.sleep(1.8); await pg.click(".jned"); await pg.keyboard.press("Control+End"); await pg.keyboard.type(" more"); await flush(pg)
    check("SLOW_SAVE: a read that overlaps a save keeps what you just wrote, and typing on adds to it", r == "My note" and S["open"][T]["page"][0]["x"] == ["My note more"], [r, S["open"][T].get("page")])
    jst["get_delay"] = 1; await E("id => { window.__p = jnLoad(); setTimeout(() => { jnRecPut(id, { why: 'During the read' }); jnFlush(); }, 200); }", T); await E("() => window.__p"); r = await E("id => jnRec(id).why", T); jst["get_delay"] = 0
    check("SAVED_DURING_READ: written and saved while a read was under way: it stays on the page", r == "During the read", r)
    CT_TRADE["pos"].clear(); T = add_pos(8005); jst["get_delay"] = 1; await E("() => { window.__p = jnLoad(); }"); await asyncio.sleep(0.3); await see(pg); await E("() => { jnFlush(); return window.__p; }"); jst["get_delay"] = 0; r = await E("id => [!!JN.open[id], jnKind(id), !!JN.trades[id]]", T); await got(pg, T, "shotsIn", 60); await flush(pg); r2 = await E("id => [jnKind(id), !!JN.trades[id]]", T)
    check("NEW_DURING_READ: a trade that opens while a read is under way stays open, and its pictures don't make it a closed one", r == [True, "open", False] and r2 == ["open", False], [r, r2])

    p = next(x for x in CT_TRADE["pos"] if x["positionId"] == 8005); o0 = p["tradeData"]["openTimestamp"]; await wait(pg, "() => !JW.syncing")
    deals(8005, o0, int(time.time() * 1000), vol=5000000, gross=15000, out=1.084); CT_TRADE["deals"][-2]["volume"] = 10000000; p["tradeData"]["volume"] = 5000000
    await E("async () => { await cttRefresh(); await jnSyncClosed(90, true); jnSeeOpen(); }"); await flush(pg); r = [T in S["open"], bool((S["trades"].get(T) or {}).get("closed")), await E("id => !!jnRec(id).shotsOut || SHT.q.includes(id)", T)]
    check("HALF_CLOSE: half closed, the rest still running: the trade stays open", r == [True, False, False], r)
    r = await E("async () => { const P = CTT.positions; CTT.positions = []; await jnSyncClosed(90, true); CTT.positions = P; return 1; }"); r = await E("id => !!(JN.trades[id] || {}).closed", T); check("HALF_CLOSE_BLIND: also before the open positions have loaded", r is False, r)
    await wait(pg, "() => !JW.syncing"); CT_TRADE["pos"].remove(p); CT_TRADE["deals"].append({"dealId": 80059, "positionId": 8005, "symbolId": SID("EURUSD"), "volume": 5000000, "tradeSide": 2, "executionPrice": 1.082, "executionTimestamp": int(time.time() * 1000), "closePositionDetail": {"entryPrice": 1.08, "grossProfit": 10000, "swap": 0, "commission": 0, "balance": 1, "closedVolume": 5000000, "moneyDigits": 2}})
    await E("async () => { await cttRefresh(); await jnSyncClosed(90, true); }"); await flush(pg); t = S["trades"].get(T) or {}
    check("HALF_THEN_REST: once the rest closes it's one trade with both halves", t.get("net") == 250 and abs((t.get("exit") or 0) - 1.083) < 1e-9 and t.get("volume") == 10000000 and T not in S["open"], [t.get("net"), t.get("exit"), t.get("volume"), list(S["open"])])

    # the first half closed long before the window that is read again
    now = int(time.time() * 1000); O = deals(8006, now - 9 * H1, now - 8 * H1, vol=5000000, gross=15000, out=1.084); CT_TRADE["deals"][-2]["volume"] = 10000000; deals(8006, 0, now, vol=5000000, gross=-5000, out=1.079); CT_TRADE["deals"].pop(-2); CT_TRADE["deals"][-1]["dealId"] = 80069
    await E("async now => { jnPut('settings', null, { ['synced:' + jnSrcKey('ct')]: now - 60000 }); TW.dealsC = null; await jnSyncClosed(90, true); }", now); await flush(pg); t = S["trades"].get(O) or {}
    check("HALF_LONG_AGO: a first half closed before the last check still counts", t.get("net") == 100 and t.get("volume") == 10000000, [t.get("net"), t.get("volume")])

    CT_TRADE["pos"].clear(); await reread(pg); await E("() => { SHT.wait = 100; window.__k = ctKlines; ctKlines = async () => { throw new Error('timeout'); }; }"); T = add_pos(8007); await see(pg); await wait(pg, "() => SHT.err.size > 0", 20); await E("() => { ctKlines = window.__k; }"); await wait(pg, "() => !JW.syncing"); await close_pos(pg, 8007); ok = await got(pg, T, "shotsOut", 60); a = await E("id => !!jnRec(id).shotsIn", T)
    check("ERR_THEN_CLOSE: the entry pictures failed, prices are back at the close: both sets are drawn", ok and a, [ok, a])
    r = await E("""async id => { SHT.err.set('x', Date.now() - 31 * 60e3); const f = SHT.err.has('x'); jnPut('open', 'x', { sym: 'CT:EURUSD', name: 'EUR/USD', venue: 'mx', opened: Date.now(), entry: 1 }); shWant('x'); const g = SHT.err.has('x'); jnPut('open', 'x', null); return [f, g]; }""", T); check("ERR_AGAIN: half an hour later it tries again by itself", r == [True, False], r)
    await c1.close()

    jst = journal_state(); S = jst["store"]; c1, a = await open_app(b, jst, broker=False); await flush(a); c2, z = await open_app(b, jst, broker=False)
    await a.evaluate("() => jnSetSave('NBB', [{ id: 'n1', text: 'My NBB step' }])"); await flush(a); await z.evaluate("() => jnSetSave('V-Trade', [{ id: 'v1', text: 'My V step' }])"); await flush(z); await reread(a)
    r = await a.evaluate("() => ['NBB', 'V-Trade'].map(m => jnStepsFor(m, JN.settings, MYM).map(s => s.text))"); check("TWO_SETUPS: NBB edited on one device, V-Trade on another: both edits stay", r == [["My NBB step"], ["My V step"]], r)
    g = await a.evaluate("() => { const g = JN.getAt; jnWipe(); return [g > 0, JN.getAt]; }"); check("WIPE_READ: after a log-out the journal counts as not read yet, so an own model isn't saved over the others", g == [True, 0], g); await c1.close(); await c2.close()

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
