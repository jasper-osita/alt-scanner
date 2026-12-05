"""Focus this week, piece 1: the scoring math in core (groups, the week, range vs normal, currency in play)."""
import asyncio, sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
OPTS = {"secret": "sec", "token": "tok", "live": True, "scope": "SCOPE_TRADE", "demo2": True, "names": True}
F = []
def check(name, ok, detail=""):
    print(("   ok " if ok else "   FAIL ") + name + (" · " + str(detail) if detail else ""))
    if not ok: F.append(name)

# synthetic daily candles: n days of range 10 then the given ranges; cut = the close of the last of them
KD = "const kd = rs => ({ t: rs.map((_, i) => 1e12 + i * 864e5), h: rs.map(r => 100 + r), l: rs.map(() => 100) }), cut = k => k.t.at(-1) + 864e5, r2 = v => v == null ? v : Math.round(v * 100) / 100;"
RR = KD + """
  const base = [...Array(25).fill(10), ...Array(5).fill(14)], k = kd(base), c = cut(k), k2 = kd([...base, 100]);
  return [r2(fcRangeRatio(k, c)), r2(fcRangeRatio(k2, c)), fcRangeRatio(kd(base.slice(6)), cut(kd(base.slice(6)))), r2(fcRangeRatio(k, c, { hi: 120, lo: 100 }))];"""
WK = """const f = ms => { const w = fcWeek(ms); return [new Date(w.open + 8 * 3600e3).toISOString().slice(0, 16), w.next]; };
  return [f(Date.UTC(2026, 11, 9, 2, 0)), f(Date.UTC(2026, 11, 11, 21, 30)), f(Date.UTC(2026, 11, 11, 22, 30)), f(Date.UTC(2026, 6, 8, 2, 0))];"""
TR = """const s = x => ({ state: x });
  return [fcTrend(s("Bull stack"), s("Pullback in bull"), null), fcTrend(s("Bear stack"), s("Bear stack"), null), fcTrend(s("Bull stack"), s("Bear stack"), null), fcTrend(s("Bull stack"), s("Bear stack"), { dir: "Long" })];"""
ITEM = "const it = (sym, name, k, range, trend, chg5 = 0, pair) => ({ sym, name, k, range, trend, chg5, pair });"
GS = ITEM + """
  const m = [it("XAU", "Gold", "metals", 1.5, "up"), it("XAG", "Silver", "metals", 1.4, "up"), it("XPT", "Platinum", "metals", 1.3, "up"), it("XPD", "Palladium", "metals", 1.2, null)];
  const g = fcGroupScore(m, 2); return [g.score, r2(g.range), g.trending, g.dir, fcGroupScore(m.slice(0, 1), 2)];"""
# forex items: the 7 JPY pairs at 1.4 trending up (JPY is second in each, so it is falling), the other 21 at 0.8 with no trend
FXI = ITEM + """
  const fx = (jpy, other, tr = null, over = {}) => FX_PAIRS.map(p => { const j = p.endsWith("JPY") || p.startsWith("JPY"), n = p.slice(0, 3) + "/" + p.slice(3);
    return Object.assign(it("CT:" + p, n, "fx", j ? jpy : other, j ? "up" : tr, 0, p), over[p] || {}); });"""
FXY = FXI + """
  const x = fcFxScore(fx(1.4, 0.8)); return [x.ccy, x.dir, x.trending, x.score];"""
RK = FXI + """
  const met = (r = 1) => [it("XAU", "Gold", "metals", r, "up"), it("XAG", "Silver", "metals", r, "up"), it("XPT", "Platinum", "metals", r, "up"), it("XPD", "Palladium", "metals", r, null)];
  const a = fcRank([...fx(1.4, 0.8), ...met()]), q = fx(0.8, 0.8).map(i => (i.sym === "CT:EURUSD" || i.sym === "CT:GBPUSD") ? Object.assign(i, { trend: "up" }) : Object.assign(i, { trend: null }));
  const b = fcRank([...q, ...met()]);
  return [a.groups.map(g => g.k).slice(0, 2), a.groups.at(-1).score, a.leader, b.leader];"""
T3 = FXI + """
  const items = [it("XAU", "Gold", "metals", 1.5, "up", 4), it("XAG", "Silver", "metals", 1.45, "up", 1), it("XPT", "Platinum", "metals", 1.0, "up"), ...fx(1.4, 0.8, null, { GBPJPY: { range: 1.5, chg5: -3 } })];
  return fcRank(items).top3.map(i => i.name);"""
async def part1(pg, q, wait):
    print("1) the scoring math: range, week, trend, groups, forex by currency")
    q = lambda js, _q=q: _q("() => { " + js + " }")
    check("range points", await q("return [0.3, 0.5, 1, 1.5, 2].map(fcRangePts);") == [0, 0, 30, 60, 60])
    check("range vs normal", await q(RR) == [1.4, 1.4, None, 1.52])
    check("week boundary", await q(WK) == [["2026-12-07T09:00", False], ["2026-12-07T09:00", False], ["2026-12-14T09:00", True], ["2026-07-06T08:00", False]])
    check("trend", await q(TR) == ["up", "down", None, "up"])
    check("group score", await q(GS) == [81, 1.35, 3, "up", None])
    check("forex by the currency in play", await q(FXY) == ["JPY", "weaker", 7, 94])
    r = await q(RK)
    check("rank: a yen week beats ordinary metals, a quiet forex week doesn't", r[0] == ["fx", "metals"] and r[2] == "fx" and r[3] == "metals", r)
    check("unranked group last", r[1] is None, r)
    check("top 3 across groups", await q(T3) == ["Gold", "GBP/JPY", "Silver"])
    check("groups of a row", await q("return [fcGroupOf({ name: 'Gold', group: 'Metals' }), fcGroupOf({ name: 'Nasdaq 100', group: 'Indices' }), fcGroupOf({ name: 'EURUSD', group: 'Forex', pair: 'EURUSD' }), fcGroupOf({ name: 'USDMXN', group: 'Forex', pair: 'USDMXN' }), fcGroupOf({ name: 'Copper', group: 'Metals' })];") == ["metals", "idx", "fx", None, None])

# 1H candles of n broker days (24 a day), each hour a step of 1 up from 100: by the end of hour 11, 12 of 24 steps are done
PP = """const mk = n => { const t = [], h = [], l = []; for (let d = 0; d < n; d++) for (let i = 0; i < 24; i++) { t.push(1e12 + (d * 24 + i) * 3600e3); l.push(100 + d * 24 + i); h.push(101 + d * 24 + i); }
    return { t, h, l, o: l, c: h }; },
    dk = n => ({ t: Array.from({ length: n }, (_, d) => 1e12 + d * 864e5), h: [], l: [] });
  const p = paceProfile(mk(20), dk(20)), q = paceProfile(mk(8), dk(8));
  return [p.length === 24 && Math.abs(p[11] - 0.5) < 0.03, p.every((x, i) => !i || x >= p[i - 1]), p[23] === 1, q];"""
# a row on its 12th hour of the day, 100 a day on average; pace24 flat at pace24 so the pace is (used ÷ pace24)
DROW = """const N = Date.UTC(2026, 11, 8, 4, 30), H = 3600e3, r2 = v => v == null ? v : Math.round(v * 100) / 100;
  const row = (name, group, ratio, o = {}) => { const used = o.used == null ? 0.6 : o.used, al = o.al !== false;
    return { name, symbol: name, group, pair: o.pair, price: 100 + used * 50, day: { adr: 100, start: N - 11.5 * H, hi: o.closed ? null : 100 + used * 100, lo: 100 },
      pace24: o.noPace ? null : Array(24).fill(used / ratio), s1h: { dir: "Long" }, s4h: { dir: al ? "Long" : "Short" },
      momo: { stage: o.mom === false ? "awaiting" : "momentum", stretched: false }, aots1h: null, aots4h: null }; };"""
DS = DROW + """
  const sc = r => { const x = fcDayScore(r, N); return x && x.score; };
  const first = fcDayScore(Object.assign(row("Gold", "Metals", 2), { day: { adr: 100, start: N - 0.5 * H, hi: 160, lo: 100 }, pace24: Array(24).fill(0.01) }), N);
  return [sc(row("Gold", "Metals", 2)), sc(row("X", "Metals", 0.5, { used: 0.3, al: false, mom: false })), sc(row("X", "Metals", 2, { used: 1.6 })),
    sc(row("X", "Metals", 2, { closed: true })), !!first && isFinite(first.pace) && Math.abs(first.pace - 6) < 1e-9, sc(row("X", "Metals", 2, { noPace: true }))];"""
DT = DROW + """
  const rows = [row("Silver", "Metals", 2, { used: 1.6, mom: false }), row("Nasdaq 100", "Indices", 1.2, { used: 0.6 }), row("Dow Jones", "Indices", 3, { closed: true }),
    row("S&P 500", "Indices", 0.5, { used: 0.3, al: false, mom: false }), row("GBP/JPY", "Forex", 1.5, { pair: "GBPJPY", mom: true }), row("Gold", "Metals", 2), Object.assign(row("BTC", "Coins", 3), { group: "Coins" })];
  rows[1].aots1h = { dir: "Long" };
  return fcDayTop(rows, N).map(i => i.name);"""
SCAN = """const r = MACRO.rows.find(r => r.ct && r.d1 && r.pace24) || MACRO.rows.find(r => r.ct); return [r.d1 && r.d1.t.length, r.pace24 && r.pace24.length];"""
async def part2(pg, q, wait):
    print("2) day score: pace vs its usual by this hour, momentum, room left")
    j = lambda js, _q=q: _q("() => { " + js + " }")
    check("usual pace by hour", await j(PP) == [True, True, True, None])
    r = await j(DS); check("day score", r == [100, 27.5, 85, None, True, None], r)
    check("top 3 today: fast before quiet, spent below fresh, closed left out", await j(DT) == ["Gold", "GBP/JPY", "Nasdaq 100"])
    await wait("() => !MACRO.running", 90)
    await q("() => { localStorage.setItem('finder-ctrader', JSON.stringify({ clientId: 'cid', clientSecret: 'sec', accessToken: 'tok' })); goPage('macropair'); macroScan(true); }")
    ok = await wait("() => !MACRO.running && MACRO.rows.some(r => r.ct)", 90)
    got = await j(SCAN) if ok else await q("() => [MACRO.running, MACRO.src, MACRO.rows.length, (MACRO.rows[0] || {}).group, CT.state]")
    check("rows carry d1 and pace24", bool(ok and got and got[1] == 24 and 0 < (got[0] or 0) <= 40), [ok, got])

PARTS = [part1, part2]
async def main():
    serve()
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); ctx = await b.new_context(viewport={"width": 1440, "height": 900}, color_scheme="dark")
        await setup(ctx); await setup_mexc(ctx)
        pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e) + " @ " + (e.stack or "")[:300]))
        await pg.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
        await pg.route_web_socket("wss://contract.mexc.com/edge", mx_ws_handler)
        await pg.route_web_socket(re.compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), ct_handler(OPTS))
        await pg.goto("http://localhost:8765/"); await ready(pg)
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
