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

# ---- part 3: the week's call, the live read and the reasons (stubbed fetches; synthetic rows) ----
# candles end at the week's open; a giant Monday candle (stamped at the open) is added unless G is off. JPY pairs rise (GBP/JPY fastest), the rest sit flat.
F3 = """const NOW = Date.UTC(2026, 11, 9, 2, 0), O = { ck: window.ctKlines, k: window.klines, rows: MACRO.rows, ct: new Set(CT_SYMS) }, W = { n: 0, to: [], G: true, bad: new Set(), all: false };
  const SL = { UVXY: 5, GBPJPY: 2, XAU: 1, XAG: 1, SPX: 1, NDX: 1 }, RG = { UVXY: 200, XAU: 15, XAG: 15, SPX: 12, NDX: 12 };
  const nm = s => s.replace(/^CT:/, "");
  const slope = s => SL[nm(s)] != null ? SL[nm(s)] : /JPY/.test(nm(s)) ? 1 : 0, rng = s => RG[nm(s)] || (/JPY/.test(nm(s)) ? 14 : 10);
  const gen = (sym, tf, limit, toMs) => { if (W.all || W.bad.has(sym)) throw new Error("no candles"); W.n++;
    const ms = tf === "1d" ? 864e5 : 144e5, open = fcWeek(NOW).open, k = { t: [], o: [], h: [], l: [], c: [], qv: [] }, n = limit;
    for (let i = 0; i <= n; i++) { const giant = i === n, t = open - (n - i) * ms; if (giant && !W.G) break;
      const c = giant ? 1 : 100 + slope(sym) * i * (tf === "1d" ? 1 : 0.2), r = giant ? 1e6 : tf === "1d" ? (i >= n - 5 ? rng(sym) : 10) : 1;
      k.t.push(t); k.o.push(c); k.c.push(c); k.h.push(c + r / 2); k.l.push(c - r / 2); k.qv.push(1); }
    return toMs > 0 ? (() => { const m = k.t.filter(t => t + ms <= toMs).length; Object.keys(k).forEach(x => k[x] = k[x].slice(0, m)); return k; })() : k; };
  const rowsOf = (extra = {}) => [...FX_PAIRS.map(p => ({ symbol: "CT:" + p, name: p.slice(0, 3) + "/" + p.slice(3), group: "Forex", pair: p, ct: true })),
    { symbol: "XAU", name: "Gold", group: "Metals", ct: true }, { symbol: "XAG", name: "Silver", group: "Metals", ct: true },
    { symbol: "SPX", name: "S&P 500", group: "Indices", ct: true }, { symbol: "NDX", name: "Nasdaq 100", group: "Indices", ct: true }];
  const prep = () => { localStorage.removeItem("finder-focus"); Object.assign(FC, { call: null, live: null, day: null, err: null, loading: null, retryAt: 0 });
    W.n = 0; W.to = []; W.G = true; W.bad = new Set(); W.all = false; MACRO.rows = rowsOf(); CT_SYMS.clear(); MACRO.rows.forEach(r => { if (!/^X|^S|^N/.test(r.symbol) || r.symbol.startsWith("CT:")) CT_SYMS.add(r.symbol); });
    window.ctKlines = async (sym, tf, limit, keep, toMs) => { W.to.push(toMs); return gen(sym, tf, limit, toMs); };
    window.klines = async (sym, tf, limit) => gen(sym, tf, limit, 0); };      // non-broker: ignores the cut, the page must do it
  const done = () => { window.ctKlines = O.ck; window.klines = O.k; MACRO.rows = O.rows; CT_SYMS.clear(); O.ct.forEach(x => CT_SYMS.add(x)); localStorage.removeItem("finder-focus"); Object.assign(FC, { call: null, live: null, err: null, loading: null, retryAt: 0 }); };
  const strip = c => JSON.stringify(Object.assign({}, c, { at: 0 }));"""
CALL = F3 + """
  prep(); try { const c1 = await fcLoadCall(true, NOW); W.G = false; const c2 = await fcLoadCall(true, NOW); const n0 = W.n, c3 = await fcLoadCall(false, NOW);
    const st = JSON.parse(localStorage.getItem("finder-focus")).weeks[fcWeek(NOW).key];
    return [!!c1 && strip(c1) === strip(c2), !!c1 && c1.key === fcWeek(NOW).key && c1.groups.length === 3 && c1.top3.length === 3, !!st && st.call.leader === c1.leader && c3.leader === c1.leader && W.n === n0]; } finally { done(); }"""
WKND = F3 + """
  prep(); try { const sat = Date.UTC(2026, 11, 11, 22, 30), c = await fcLoadCall(true, sat); return !!c && c.key === tdKey(Date.UTC(2026, 11, 14, 2, 0)) && c.key === fcWeek(sat).key && fcWeek(sat).next; } finally { done(); }"""
PART = F3 + """
  prep(); try { W.bad.add("CT:EURUSD"); const c = await fcLoadCall(true, NOW); return [c && c.leader, !!c && c.groups.find(g => g.k === "fx").n >= 1]; } finally { done(); }"""
FAIL = F3 + """
  prep(); try { W.all = true; const c = await fcLoadCall(false, NOW); const s = JSON.parse(localStorage.getItem("finder-focus") || "{}");
    return [c, !!FC.err, FC.retryAt === NOW + 600e3, !!(s.weeks || {})[fcWeek(NOW).key]]; } finally { done(); }"""
LIVE = F3 + """
  prep(); try { const d1 = sym => { const k = gen(sym, "1d", 40, fcWeek(NOW).open); return { t: k.t, h: k.h, l: k.l, c: k.c }; };
    const st = s => ({ state: s }), rows = rowsOf().map(r => { const up = slope(r.symbol) > 0;
      return Object.assign({}, r, { price: 150, day: null, s4h: st(up ? "Bull stack" : "Mixed"), s1d: st(up ? "Bull stack" : "Mixed"), aots4h: null, d1: r.name === "Gold" ? undefined : d1(r.symbol) }); });
    const lv = fcLiveRead(rows, NOW), fx = lv.groups.find(g => g.k === "fx"); return [lv.leader, lv.ccy, fx.trending]; } finally { done(); }"""
WHY = F3 + """
  prep(); try { const c = await fcLoadCall(true, NOW), t = c.why.fx.reasons.join(" | "); console.log("fx why:", t, c.why.fx.dir, "| metals:", c.why.metals.reasons.join(" | "), "| idx:", c.why.idx.reasons.join(" | "));
    return /yen/i.test(t) && t.includes("GBP/JPY") && c.why.fx.dir === "weaker" && c.why.fx.reasons.length <= 2 && c.why.idx.reasons.length >= 1; } finally { done(); }"""
COT = """const cut = Date.UTC(2026, 11, 6, 1, 0), D = 864e5, it = (sym, name, k, range, trend, chg5 = null, pair) => ({ sym, name, k, range, trend, chg5, pair }), was = FUND.cotf;
  const items = [it("XAU", "Gold", "metals", 1.5, "up"), it("XAG", "Silver", "metals", 1.4, "up")], rk = fcRank(items);
  const w = (t, chg) => { FUND.cotf = { rows: { "088691": { t, chg } } }; return fcWhy(rk, items, cut).metals.reasons.join("|"); };
  try { const a = w(cut - 5 * D, 4000), b = w(cut - 1 * D, 4000), c = w(cut - 5 * D, -2000), live = (FUND.cotf = { rows: { "088691": { t: cut - D, chg: 4000 } } }, fcWhy(rk, items, Infinity).metals.reasons.join("|"));
    const vol = fcWhy(fcRank([it("SPX", "S&P 500", "idx", 1, "up", 1), it("NDX", "Nasdaq 100", "idx", 1, "up", 2), it("VIX", "Volatility (VIX)", "vol", null, null, 12)]), [it("VIX", "Volatility (VIX)", "vol", null, null, 12)], cut).idx.reasons.join("|");
    return [/gold/i.test(a) && /added/i.test(a), b === "", /cut/i.test(c), /gold/i.test(live), /olatility/.test(vol)]; } finally { FUND.cotf = was; }"""
async def part3(pg, q, wait):
    print("3) the week's call, the live read and the reasons")
    j = lambda js, _q=q: _q("async () => { " + js + " }")
    r = await j(CALL); check("call cut at the week's open, stable, stored", r == [True, True, True], r)
    r = await j(WKND); check("weekend: the call is next week's", r == True, r)
    r = await j(PART); check("one market failing still makes the call", r == ["metals", True], r)
    r = await j(FAIL); check("every fetch failing: no call, error, retry in 10 min, nothing stored", r == [None, True, True, False], r)
    r = await j(LIVE); check("live read from the rows; a row without d1 is left out", r == ["fx", "JPY", 7], r)
    r = await j(WHY); check("why: the yen week names the weak yen and GBP/JPY", r == True, r)
    r = await j(COT); check("funds published after the week's open are left out of the call", r == [True, True, True, True, True], r)

EMPTY = F3 + """
  prep(); try { MACRO.rows = []; const a = await fcLoadCall(false, NOW), idle = FC.loading === null, err = !!FC.err && FC.retryAt === NOW + 600e3;
    MACRO.rows = rowsOf(); const b = await fcLoadCall(true, NOW), n1 = W.n; localStorage.removeItem("finder-focus"); W.n = 0;
    const p1 = fcLoadCall(true, NOW), p2 = fcLoadCall(false, NOW), [x, y] = await Promise.all([p1, p2]);
    return [a === null, idle, err, !!b && !!b.leader, !!x && x === y && W.n === n1, FC.loading === null]; } finally { done(); }"""
LIVEVIX = F3 + """
  prep(); try { const d1 = sym => { const k = gen(sym, "1d", 40, fcWeek(NOW).open); return { t: k.t, h: k.h, l: k.l, c: k.c }; };
    const st = s => ({ state: s }), mk = r => { const up = slope(r.symbol) > 0; return Object.assign({}, r, { price: 150, day: null, s4h: st(up ? "Bull stack" : "Mixed"), s1d: st(up ? "Bull stack" : "Mixed"), aots4h: null, d1: d1(r.symbol) }); };
    const base = rowsOf().map(mk), vix = mk({ symbol: "UVXY", name: "Volatility (VIX)", group: "Indices" });
    const a = fcLiveRead(base, NOW), b = fcLiveRead([...base, vix], NOW);
    return [!b.top3.some(i => /VIX|UVXY/.test(i.name + i.sym)), JSON.stringify(a.groups) === JSON.stringify(b.groups), JSON.stringify(a.top3) === JSON.stringify(b.top3)]; } finally { done(); }"""
TOMS = F3 + """
  prep(); const dn = Date.now; try { Date.now = () => NOW; await fcLoadCall(true, NOW); const wk = W.to.length > 0 && W.to.every(t => t === fcWeek(NOW).open);
    W.to = []; const sat = Date.UTC(2026, 11, 11, 22, 30); Date.now = () => sat; await fcLoadCall(true, sat); const we = W.to.length > 0 && W.to.every(t => t <= Date.now() && t > 0);
    return [wk, we]; } finally { Date.now = dn; done(); }"""
async def part3b(pg, q, wait):
    print("3b) fix round 1: empty pool, VIX out of the ranking, no future toMs")
    j = lambda js, _q=q: _q("async () => { " + js + " }")
    r = await j(EMPTY); check("empty pool: error + retry, not stuck; a forced call after rows arrive works; one load in flight", r == [True, True, True, True, True, True], r)
    r = await j(LIVEVIX); check("VIX row is kept out of the live ranking", r == [True, True, True], r)
    r = await j(TOMS); check("toMs is the open on a weekday and not in the future on a weekend", r == [True, True], r)

PARTS = [part1, part2, part3, part3b]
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
