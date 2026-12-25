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
  const prep = () => { window.sitWins = () => [];   // these tests are about the focus card itself, not the news sit-out (which depends on the real date)
  localStorage.removeItem("finder-focus"); Object.assign(FC, { call: null, live: null, day: null, err: null, loading: null, retryAt: 0 });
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
    await wait("() => !FC.loading", 120)                  # the card drawn after part 2's scan may have started this week's call: let it end before the stubbed fetches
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


# ---- part 4: the shift, new runners, the Money flow bell kind (clock passed in; nothing is sent anywhere) ----
# Dec 2026 is New York winter time: the session clock is PHT - 1h, so 13:00 UTC = sessH 20 and 02:00 UTC = sessH 9
F4 = """const M = 60e3, T0 = Date.UTC(2026, 11, 8, 13, 0), call = { leader: "metals" };
  const lv = (idx, met = 62, leader = "idx") => ({ leader, groups: [{ k: "idx", score: idx }, { k: "metals", score: met }, { k: "fx", score: 40 }] });
  const chk = (l, t, st) => { const r = fcShiftCheck(call, l, T0 + t * M, st); return [r.to, r.alert]; };"""
S14 = F4 + """
  const st = { since: null, alerted: [] }; chk(lv(76), 0, st); return chk(lv(76), 120, st);"""
S59 = F4 + """
  const st = { since: null, alerted: [] }; chk(lv(77), 0, st); chk(lv(77), 30, st); return chk(lv(77), 59, st);"""
S60 = F4 + """
  const st = { since: null, alerted: [] }; chk(lv(77), 0, st); chk(lv(77), 30, st); const a = chk(lv(77), 60, st), b = chk(lv(77), 90, st); return [a, b];"""
SBACK = F4 + """
  const st = { since: null, alerted: [] }; chk(lv(77), 0, st); chk(lv(77), 30, st); chk(lv(77), 60, st); const a = chk(lv(55, 62, "metals"), 70, st);
  const b = chk(lv(77), 80, st), c = chk(lv(77), 100, st);   // back again: the clock restarts at 80, so 20 minutes is not shown yet
  return [a, b, c].every(x => x[0] === null && x[1] === false) ? [null, false] : [a, b, c];"""
R4 = """const M = 60e3, H = 3600e3, T9 = Date.UTC(2026, 11, 8, 2, 0), T20 = Date.UTC(2026, 11, 8, 13, 0);
  const it = (sym, o = {}) => Object.assign({ sym, name: sym, dir: "up", pace: 2.1, used: 80 }, o), top = (...a) => a.map(x => it(x));
  const fresh = () => ({ key: null, since: {}, alerted: [], top: [] });"""
R20 = R4 + """
  if (sessH(T20) !== 20) return "clock " + sessH(T20); const st = fresh(); fcDayCheck(top("A", "B", "C"), T20, st, T20);
  const r = fcDayCheck(top("A", "B", "D"), T20 + 5 * M, st, T20 + 5 * M); return [r.since.D === T20 + 5 * M, r.alerts.length];"""
R9 = R4 + """
  if (sessH(T9) !== 9) return "clock " + sessH(T9); let st = fresh(); fcDayCheck(top("A", "B", "C"), T9, st, T9);
  const r = fcDayCheck(top("A", "B", "D"), T9 + 5 * M, st, T9 + 5 * M);
  st = JSON.parse(JSON.stringify(st));                            // a reload
  fcDayCheck(top("A", "B", "C"), T9 + 10 * M, st, T9 + 10 * M);   // D drops out ...
  const again = fcDayCheck(top("A", "B", "D"), T9 + 15 * M, st, T9 + 15 * M);   // ... and comes back: new since, no second alert
  return [r.alerts.length + (r.alerts[0] && r.alerts[0].sym === "D" ? 0 : 99), again.alerts.length + (again.since.D === T9 + 15 * M ? 0 : 99)];"""
ROLD = R4 + """
  const mk = ago => { const st = fresh(); fcDayCheck(top("A", "B", "C"), T9, st, T9); const n = T9 + 40 * M; return fcDayCheck(top("A", "B", "D"), n, st, n - ago * M).alerts.length; };
  const old = mk(31), edge = mk(30); return old === 0 && edge === 1 ? 0 : [old, edge];"""
NCK = """return [NC_KINDS.includes("Money flow"), ncPref("Money flow").on, tgKind(null, "Money flow")];"""
NOTE = """const O = ncAdd, got = []; window.ncAdd = n => { got.push(n); return n; };
  try { fcNotify({ to: "idx", alert: true, score: 81, vs: 62, from: "metals" }, [{ sym: "GBPJPY", name: "GBP/JPY", dir: "up", pace: 2.14, used: 80.4 }, { sym: "XAU", name: "Gold", dir: null, pace: 1.5, used: null }]);
    fcNotify({ to: "idx", alert: false }, []); return got.map(n => [n.kind, n.action, n.sym || null, n.title, n.detail]); } finally { window.ncAdd = O; }"""
async def part4(pg, q, wait):
    print("4) the shift, new runners, the Money flow bell kind")
    j = lambda js, _q=q: _q("() => { " + js + " }")
    r = await j(S14); check("shift: a 14-point lead isn't a shift", r == [None, False], r)
    r = await j(S59); check("shift: 15 points but only 59 minutes isn't shown yet", r == [None, False], r)
    r = await j(S60); check("shift: after 60 minutes, shown and alerted once", r == [["idx", True], ["idx", False]], r)
    r = await j(SBACK); check("shift: back to the call's group clears it, no alert", r == [None, False], r)
    r = await j(R20); check("runner outside Asia/London: since recorded, no alert", r == [True, 0], r)
    r = await j(R9); check("runner during Asia: one alert, not again after a reload", r == [1, 0], r)
    r = await j(ROLD); check("runner from rows 31 minutes old: no alert", r == 0, r)
    r = await j(NCK); check("Money flow is a bell kind, on in the app, off on the phone by default", r == [True, True, False], r)
    r = await j(NOTE); check("the alerts read plainly", r == [["Money flow", "focus", None, "The flow has shifted to US indices", "Live 81 vs metals 62 \u00b7 this week's call was metals"],
        ["Money flow", "chart", "GBPJPY", "New in today's top 3: GBP/JPY \u2191", "Moving 2.1\u00d7 its usual pace \u00b7 1H and 4H up \u00b7 80% of a day used"],
        ["Money flow", "chart", "XAU", "New in today's top 3: Gold", "Moving 1.5\u00d7 its usual pace"]], r)

# ---- part 5: the card on the forex overview, drawn from FC (Wed 9 Dec 2026, 2:15 PM PHT: London; New York winter time, so the week opened Mon 9:00 AM) ----
F5 = """const NOW = Date.UTC(2026, 11, 9, 6, 15), M = 60e3, w = fcWeek(NOW), dn = Date.now, O = { oc: window.openChart, ca: window.calAll, at: MACRO.at, rows: MACRO.rows };
  const g = (k, score, range, n, trending, dir, ccy = null) => ({ k, label: FC_GROUPS[k].label, score, range, n, trending, dir, ccy, move: null });
  const t3 = [{ sym: "CT:XAUUSD", name: "Gold", k: "metals", range: 1.52, trend: "up" }, { sym: "CT:XAGUSD", name: "Silver", k: "metals", range: 1.41, trend: "up" }, { sym: "CT:GBPJPY", name: "GBP/JPY", k: "fx", pair: "GBPJPY", range: 1.33, trend: "up" }];
  const why = { metals: { dir: "up", reasons: ["Dollar −0.9% on the week", "Funds added to gold longs"] }, fx: { dir: "weaker", ccy: "USD", reasons: [] }, idx: { dir: "two-way", reasons: [] } };
  const call = (o = {}) => Object.assign({ key: w.key, open: w.open, at: w.open, groups: [g("metals", 78, 1.4, 4, 3, "up"), g("idx", 52, 1.05, 4, 2, "two-way"), g("fx", 31, 0.8, 7, 3, "weaker", "USD")], leader: "metals", top3: t3, ccy: "USD", why }, o);
  const live = (o = {}) => Object.assign({ at: NOW - 5 * M, groups: [g("metals", 81, 1.45, 4, 3, "up"), g("idx", 49, 1.0, 4, 2, "two-way"), g("fx", 35, 0.85, 7, 3, "weaker", "USD")], leader: "metals", top3: t3, ccy: "USD", why }, o);
  const it = (sym, name, k, pace, dir, used) => ({ sym, name, k, score: 80, pace, dir, used });
  const day = () => ({ top: [it("CT:XAUUSD", "Gold", "metals", 1.8, "up", 65), it("CT:GBPJPY", "GBP/JPY", "fx", 2.1, "up", 80), it("CT:US100", "Nasdaq 100", "idx", 1.3, "down", 40)],
    since: { "CT:XAUUSD": Date.UTC(2026, 11, 9, 1, 10), "CT:GBPJPY": Date.UTC(2026, 11, 9, 4, 40), "CT:US100": Date.UTC(2026, 11, 9, 0, 0) } });
  const EV = [{ id: "a", at: Date.UTC(2026, 11, 9, 2, 0), ccy: "USD", title: "Already out", impact: "High", type: "Misc" }, { id: "b", at: Date.UTC(2026, 11, 9, 12, 30), ccy: "USD", title: "CPI y/y", impact: "High", type: "Inflation" },
    { id: "c", at: Date.UTC(2026, 11, 9, 13, 0), ccy: "USD", title: "Crude Oil Inventories", impact: "Medium", type: "Misc" }, { id: "d", at: Date.UTC(2026, 11, 9, 19, 0), ccy: "USD", title: "Federal Funds Rate", impact: "High", type: "Central Bank" },
    { id: "e", at: Date.UTC(2026, 11, 9, 21, 0), ccy: "", title: "NVDA · Nvidia earnings", impact: "High", type: "Earnings" }, { id: "f", at: Date.UTC(2026, 11, 11, 13, 30), ccy: "USD", title: "Non-Farm Employment Change", impact: "High", type: "Jobs" },
    { id: "g", at: Date.UTC(2026, 11, 11, 15, 0), ccy: "USD", title: "UoM Consumer Sentiment", impact: "High", type: "Misc" }, { id: "h", at: Date.UTC(2026, 11, 14, 13, 30), ccy: "USD", title: "Next week's", impact: "High", type: "Misc" }];
  const rows = () => xRows().length ? xRows() : [{ symbol: "CT:XAUUSD", name: "Gold", group: "Metals", ct: true }];
  const el = () => document.getElementById("xFocus"), tx = e => e ? e.textContent.replace(/\\s+/g, " ").trim() : null;
  const prep = (now = NOW) => { const r = rows(); Date.now = () => now; window.sitWins = () => []; localStorage.removeItem("finder-focus"); window.calAll = () => [];
    Object.assign(FC, { call: call(), live: live(), day: day(), err: null, loading: null, retryAt: 0, shift: null }); MACRO.at = NOW - 5 * M; return r; };
  const full = () => { FC.shift = { key: w.key, to: "idx", alert: false, score: 81, vs: 62, from: "metals" }; window.calAll = () => EV;
    FC.live = live({ top3: [t3[0], t3[1], { sym: "CT:US100", name: "Nasdaq 100", k: "idx", range: 1.3, trend: "down" }] }); };
  let R = null; const draw = () => { renderFocus(R || (R = rows())); return el(); };
  const done = () => { Date.now = dn; window.openChart = O.oc; window.calAll = O.ca; MACRO.at = O.at; MACRO.rows = O.rows; localStorage.removeItem("finder-focus");
    Object.assign(FC, { call: null, live: null, day: null, err: null, loading: null, retryAt: 0, shift: null }); };"""
CARD = F5 + """
  prep(); try { const e = draw(); return [...e.querySelectorAll("h2")].map(tx).concat(tx(e.querySelector(".fclead"))); } finally { done(); }"""
ROWTXT = F5 + """
  prep(); try { const r = [...draw().querySelectorAll(".fcrow")], t = r.map(tx);
    const ok = r.length === 3 && r[0].getAttribute("aria-label") === "Gold ↑ · moving 1.8× its usual pace · 1H and 4H up · 65% of a day used · since 9:10 AM"
      && /moving 1\\.8× its usual pace/.test(t[0]) && /1H and 4H up/.test(t[0]) && /65% of a day used/.test(t[0]) && /since 9:10 AM/.test(t[0])
      && /since 12:40 PM/.test(t[1]) && /1H and 4H down/.test(t[2]) && /since 8:00 AM/.test(t[2]) && /^1 ?Gold ↑/.test(t[0]);
    return ok || r.map(x => x.getAttribute("aria-label") + " | " + tx(x)); } finally { done(); }"""
CLICK = F5 + """
  prep(); let got = null; window.openChart = s => { got = s; }; try { draw().querySelector(".fcrow").click(); return got; } finally { done(); }"""
CHIP = F5 + """
  prep(); let got = null; window.openChart = s => { got = s; }; try { [...draw().querySelectorAll(".fct3 [data-fs]")].at(-1).click(); return got; } finally { done(); }"""
GROUPS = F5 + """
  prep(); try { const e = draw(), hint = e.querySelector(".fcg [title]");
    return [[...e.querySelectorAll(".fcg .fcw")].map(tx), hint && tx(hint), hint && hint.title, tx(e.querySelector(".fcwhyl")), [...e.querySelectorAll(".fct3 [data-fs]")].map(tx)]; } finally { done(); }"""
ASOF = F5 + """
  prep(); try { const at = a => { MACRO.at = NOW - a; return tx(draw().querySelector(".fcwhen")); }; return [at(20 * M), at(20 * M - 1000)]; } finally { done(); }"""
SHIFT = F5 + """
  prep(); try { const a = tx(draw()); full(); const n = draw().querySelector(".fcshift"), s = tx(n);
    FC.shift = Object.assign({}, FC.shift, { key: w.key - 7 }); const old = tx(draw());
    const ok = !/shifted/.test(a) && !!n && s.startsWith("The flow has shifted to US indices since Monday") && /81/.test(s) && /62/.test(s) && !/shifted/.test(old);
    return ok || [a.slice(0, 80), s, old.slice(0, 80)]; } finally { done(); }"""
NEXT = F5 + """
  const sat = Date.UTC(2026, 11, 12, 2, 0), ws = fcWeek(sat); prep(sat); try { full(); FC.call = call({ key: ws.key, open: ws.open, at: sat }); FC.shift.key = ws.key; MACRO.at = sat - 5 * M;
    const e = draw(), h = [...e.querySelectorAll("h2")].map(tx); return [ws.next && h.includes("Next week"), /Now:/.test(tx(e)) || /shifted/.test(tx(e))]; } finally { done(); }"""
NOWEV = F5 + """
  prep(); window.calAll = () => EV; try { const e = draw(), n1 = tx(e.querySelector(".fcnow")), ev = tx(e.querySelector(".fcev"));
    full(); const n2 = tx(draw().querySelector(".fcnow")); window.calAll = () => []; const none = draw().querySelector(".fcev");
    const a = n1 === "Now: metals still lead (live 81 · 49 · 35)" && n2.startsWith(n1) && /Nasdaq 100 ↓/.test(n2);
    const b = ev === "This week: Wed 8:30 PM US CPI y/y · Thu 3:00 AM US Federal Funds Rate · Fri 9:30 PM US Non-Farm Employment Change" && !none;
    return a && b ? [true, true] : [n1, n2, ev, !!none]; } finally { done(); }"""
FXCCY = F5 + """
  prep(); try { FC.call = call({ leader: "fx", ccy: "JPY", groups: [g("fx", 94, 1.4, 7, 7, "weaker", "JPY"), g("metals", 60, 1.0, 4, 3, "up"), g("idx", 40, 0.9, 4, 1, "up")] });
    FC.live = live({ leader: "fx", ccy: "USD", groups: [g("fx", 90, 1.3, 7, 6, "weaker", "USD"), g("metals", 62, 1.0, 4, 3, "up"), g("idx", 41, 0.9, 4, 1, "up")] });
    const e = draw(); return [tx(e.querySelector(".fcnow")), tx(e.querySelector(".fcg .fcw"))]; } finally { done(); }"""
STATES = F5 + """
  prep(); try { FC.call = null; FC.loading = new Promise(() => {}); const a = tx(draw());
    FC.loading = null; FC.err = "Not enough candles to read this week yet"; FC.retryAt = NOW + 10 * M; const b = tx(draw()), bars = el().querySelectorAll(".fcg").length;
    FC.day = { top: [], since: {} }; const c = tx(draw().querySelector(".fctoday"));
    return [a.includes("Working out this week's call…") && /Metals/.test(a), b.includes("Couldn't work out this week's call (not enough candles to read this week yet). Trying again in 10 minutes."), bars, /Nothing is open right now|Not enough markets loaded/.test(c)]; } finally { done(); }"""
DRAWQ = F5 + """
  const na = window.ncAdd, got = []; prep(); window.ncAdd = n => { got.push(n); return n; };
  try { FC.live = null; FC.day = null; const seed = JSON.stringify({ weeks: { [w.key]: { call: FC.call, shift: { since: NOW - 61 * M, alerted: [], lead: "metals" } } }, day: { key: tdKey(NOW), since: { X: NOW - 60 * M }, alerted: [], top: ["X"] } });
    localStorage.setItem("finder-focus", seed); const e = draw();
    return [got.length, localStorage.getItem("finder-focus") === seed, !!FC.live, !!e.querySelector(".fctoday")]; } finally { window.ncAdd = na; done(); }"""
EMPTY5 = F5 + """
  prep(); try { renderFocus([]); return tx(el().querySelector("h2")) === "Focus this week" && tx(el()).includes("Run a scan to read the week"); } finally { done(); }"""
TICK = F5 + """
  const O2 = { na: window.ncAdd, lr: window.fcLiveRead, dt: window.fcDayTop, rf: window.renderFocus, lc: window.fcLoadCall, pg: page }, got = [], drawn = [], loads = [];
  const LV = live({ leader: "idx", groups: [g("idx", 81, 1.5, 4, 4, "up"), g("metals", 62, 1.2, 4, 2, "up"), g("fx", 35, 0.85, 7, 3, "weaker", "USD")] }), TOP = day().top, h3 = NOW - 180 * M;
  const seed = (key, at) => localStorage.setItem("finder-focus", JSON.stringify({ weeks: { [key]: { call: FC.call, shift: { since: at - 61 * M, seen: at - M, alerted: [], lead: "idx" } } },
    day: { key: tdKey(at), since: { "CT:XAUUSD": at - 180 * M, "CT:GBPJPY": at - 180 * M, "CT:XAGUSD": at - 180 * M }, alerted: [], top: ["CT:XAUUSD", "CT:GBPJPY", "CT:XAGUSD"] } }));
  const st = () => JSON.parse(localStorage.getItem("finder-focus"));
  prep(); MACRO.rows = [{ symbol: "CT:XAUUSD", name: "Gold", group: "Metals", ct: true }];
  Object.assign(window, { ncAdd: n => { got.push(n.title); return n; }, fcLiveRead: () => LV, fcDayTop: () => TOP, renderFocus: () => drawn.push(page), fcLoadCall: () => { loads.push(1); return Promise.resolve(null); } });
  try { seed(w.key, NOW); page = "fund"; __fcTick(); const s1 = st(), a1 = got.slice(), d1 = drawn.length;
    page = "macroov"; __fcTick(); const a2 = got.length - a1.length, d2 = drawn.slice(d1), l0 = loads.length;
    FC.call = null; __fcTick(); const ld = loads.length - l0;
    return [a1, s1.weeks[w.key].shift.alerted, s1.day.alerted, s1.day.since["CT:US100"] === NOW, !!FC.day && FC.day.top === TOP && FC.day.since["CT:US100"] === NOW && FC.live === LV, FC.shift && FC.shift.to, d1, a2, d2, l0, ld]; }
  finally { Object.assign(window, { ncAdd: O2.na, fcLiveRead: O2.lr, fcDayTop: O2.dt, renderFocus: O2.rf, fcLoadCall: O2.lc }); page = O2.pg; done(); }"""
STALE = F5 + """
  const O2 = { na: window.ncAdd, lr: window.fcLiveRead, dt: window.fcDayTop, rf: window.renderFocus, pg: page }, got = [], sat = Date.UTC(2026, 11, 12, 2, 0), ws = fcWeek(sat);
  const LV = live({ leader: "idx", groups: [g("idx", 81, 1.5, 4, 4, "up"), g("metals", 62, 1.2, 4, 2, "up"), g("fx", 35, 0.85, 7, 3, "weaker", "USD")] });
  const seed = (key, at) => localStorage.setItem("finder-focus", JSON.stringify({ weeks: { [key]: { call: FC.call, shift: { since: at - 61 * M, seen: at - M, alerted: [], lead: "idx" } } }, day: { key: null, since: {}, alerted: [], top: [] } }));
  const sh = key => JSON.parse(localStorage.getItem("finder-focus")).weeks[key].shift;
  prep(); MACRO.rows = [{ symbol: "CT:XAUUSD", name: "Gold", group: "Metals", ct: true }];
  Object.assign(window, { ncAdd: n => { got.push(n.title); return n; }, fcLiveRead: () => LV, fcDayTop: () => day().top, renderFocus: () => {} }); page = "fund";
  try { seed(w.key, NOW); MACRO.at = NOW - 31 * M; __fcTick(); const a = [got.length, sh(w.key).since === NOW - 61 * M, sh(w.key).alerted.length];
    Date.now = () => sat; FC.call = call({ key: ws.key, open: ws.open }); seed(ws.key, sat); MACRO.at = sat - 5 * M; __fcTick(); const b = [got.length, sh(ws.key).since === sat - 61 * M, sh(ws.key).alerted.length];
    return [a, b]; }
  finally { Object.assign(window, { ncAdd: O2.na, fcLiveRead: O2.lr, fcDayTop: O2.dt, renderFocus: O2.rf }); page = O2.pg; done(); }"""
GO = """() => { window.__siv = []; window.__sivO = Element.prototype.scrollIntoView; Element.prototype.scrollIntoView = function () { window.__siv.push(this.id); };
  const n = ncAdd({ kind: "Money flow", icon: "\U0001F9ED", action: "focus", title: "The flow has shifted to US indices", detail: "test" }); ncGo(n.id); return !!n.id; }"""
GO2 = """() => { const r = [page, !!document.getElementById("xFocus"), window.__siv.includes("xFocus")]; Element.prototype.scrollIntoView = window.__sivO; return r; }"""
PHONE = F5 + """
  prep(); try { full(); const e = draw(); e.scrollIntoView();             // the card stays drawn for the screenshot
    const B = e.getBoundingClientRect(), bad = [...e.querySelectorAll("*")].filter(x => x.getBoundingClientRect().right > B.right + 0.5);
    const ok = e.offsetWidth > 0 && e.scrollWidth <= e.clientWidth && document.documentElement.scrollWidth <= innerWidth && !bad.length;
    return ok || [e.offsetWidth, e.scrollWidth, e.clientWidth, document.documentElement.scrollWidth, innerWidth, bad.map(x => x.className).slice(0, 6)]; } finally { done(); }"""
async def shot(pg, path):                                # the card from the full page, so the sticky header doesn't cover it
    b = await pg.evaluate("() => { scrollTo(0, 0); const r = document.getElementById('xFocus').getBoundingClientRect(); return { x: r.left + scrollX, y: r.top + scrollY, width: r.width, height: r.height }; }")
    await pg.screenshot(path=path, full_page=True, clip={"x": max(0, b["x"] - 8), "y": max(0, b["y"] - 8), "width": b["width"] + 16, "height": b["height"] + 16})
async def part5(pg, q, wait):
    print("5) the card on the forex overview: top 3 today, the week's focus, the live read")
    j = lambda js, _q=q: _q("() => { " + js + " }")
    r = await j(CARD); check("card: top 3 today first, then the week, leader named", r == ["Top 3 today", "Focus this week", "Metals"], r)
    r = await j(ROWTXT); check("rows show pace, trend, day used and since", r == True, r)
    r = await j(CLICK); check("a top-3 row opens its chart", r == "CT:XAUUSD", r)
    r = await j(CHIP); check("a top 3 this week chip opens its chart", r == "CT:GBPJPY", r)
    r = await j(GROUPS); check("group lines, why and top 3 this week read as the sketch", r == [["ranges 140% of normal · 3 of 4 trending up", "ranges 105% · 2 of 4 trending, mixed", "the dollar, weaker: ranges 80% · 3 of 7 USD pairs trending"],
        "normal", "the average day over the 4 weeks before", "Why metals, leaning up: Dollar −0.9% on the week · Funds added to gold longs", ["Gold ↑ 152%", "Silver ↑ 141%", "GBP/JPY ↑ 133%"]], r)
    r = await j(ASOF); check("old rows say 'as of', fresh ones 'live'", r == ["as of 1:55 PM", "live · 1:55 PM"], r)
    r = await j(SHIFT); check("the shift note shows", r == True, r)
    r = await j(NEXT); check("weekend: Next week, no live line", r == [True, False], r)
    r = await j(NOWEV); check("Now line with live scores; the events line lists this week's high-impact events", r == [True, True], r)
    r = await j(FXCCY); check("forex leads both, the currency changed: Forex · now the dollar", r == ["Now: Forex · now the dollar (live 90 · 62 · 41)", "the yen, weaker: ranges 140% of normal · 7 of 7 JPY pairs trending"], r)
    r = await j(STATES); check("no call yet: working out, then the error line, with the live ranking; nothing running today", r == [True, True, 3, True], r)
    r = await j(EMPTY5); check("no rows: run a scan", r == True, r)
    r = await j(DRAWQ); check("drawing alone (before any tick) reads the rows but never alerts or saves", r == [0, True, True, True], r)
    r = await j(TICK); check("the tick runs the checks, saves the store and redraws only on the overview",
        r == [["The flow has shifted to US indices", "New in today's top 3: Nasdaq 100 ↓"], ["idx"], ["CT:US100"], True, True, "idx", 0, 0, ["macroov"], 0, 1], r)
    r = await j(STALE); check("no shift check on rows over 30 minutes old or in the weekend window", r == [[0, True, 0], [0, True, 0]], r)
    await q(GO); await asyncio.sleep(0.6)
    r = await q(GO2); check("the bell's Open focus goes to the forex overview and scrolls to the card", r == ["macroov", True, True], r)
    await wait("() => !MACRO.running && !FC.loading", 120)
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(0.5)
    await q("() => { phTab('explore'); phOpen('macroov'); }"); await asyncio.sleep(0.5)   # on a phone the forex overview shows once opened from the phone's own navigation
    r = await j(PHONE); check("phone width (390 px): no sideways scroll", r == True, r)
    await shot(pg, "focus_390.png")
    await pg.set_viewport_size({"width": 1440, "height": 900}); await asyncio.sleep(0.5)
    r = await j(PHONE); check("desktop width (1440 px): nothing sticks out", r == True, r)
    r = await q("() => { const a = document.getElementById('xFocus'), b = document.getElementById('xFlow'); return [a.offsetWidth > 600 && Math.abs(a.offsetWidth - b.offsetWidth) <= 1, !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING)]; }")
    check("desktop: full width like Money Flow, just above it", r == [True, True], r)
    await shot(pg, "focus_1440.png")

# ---- part 6: the Trading day lines (Wed 9 Dec 2026, 2:15 PM PHT, the same call and day as part 5) ----
LN = F5 + """
  const box = h => { const d = document.createElement("div"); d.innerHTML = h; fcLineBind(d); return d; };"""
TDT = LN + """
  prep(); let got = null; window.openChart = s => { got = s; };
  try { const d = box(fcTodayLine()), t = tx(d), ok = t === "Top 3 today: Gold ↑ · GBP/JPY ↑ · Nasdaq 100 ↓" && d.querySelectorAll("button").length === 3 && tdTodayHTML().startsWith(fcTodayLine());
    d.querySelector("button").click(); return [ok || t, got]; } finally { done(); }"""
TDW = LN + """
  prep(); page = "fund"; FC.shift = { key: w.key, to: null }; try { const d = box(fcWeekLine()), t = tx(d), b = d.querySelector("button");
    const s0 = FC.shift; FC.shift = { key: w.key, to: "idx", alert: false, score: 81, vs: 62, from: "metals" }; const t2 = tx(box(fcWeekLine())); FC.shift = s0;
    const ok = t === "Focus this week: Metals (Gold, Silver). Since Monday: still metals." && t2 === "Focus this week: Metals (Gold, Silver). Since Monday: shifted to US indices." && tdWeekHTML().startsWith(fcWeekLine());
    b.click(); return ok || [t, t2]; } finally { done(); }"""
TDNONE = LN + """
  prep(); try { FC.day = { top: [], since: {} }; FC.call = null; const a = [fcTodayLine(), fcWeekLine()]; FC.day = null; MACRO.rows = []; return a.concat([fcTodayLine()]); } finally { done(); }"""
TDWK = LN + """
  const sat = Date.UTC(2026, 11, 12, 2, 0), ws = fcWeek(sat); prep(sat); try { full(); FC.call = call({ key: ws.key, open: ws.open, at: sat }); FC.shift.key = ws.key;
    return tx(box(fcWeekLine(sat))); } finally { done(); }"""
STORED = LN + """
  const O2 = { na: window.ncAdd, dt: window.fcDayTop, lc: window.fcLoadCall }, got = [], loads = []; prep(); MACRO.rows = [{ symbol: "CT:XAUUSD", name: "Gold", group: "Metals", ct: true }];
  Object.assign(window, { ncAdd: n => { got.push(n.title); return n; }, fcDayTop: () => day().top, fcLoadCall: () => { loads.push(1); return Promise.resolve(null); } });
  try { FC.call = FC.day = null; localStorage.setItem("finder-focus", JSON.stringify({ weeks: { [w.key]: { call: call() } }, day: { key: null, since: {}, alerted: [], top: [] } }));
    FC.shift = { key: w.key, to: null }; const a = tx(box(fcTodayLine())), b = tx(box(fcWeekLine())), saved = localStorage.getItem("finder-focus");
    return [a, b, got.length, loads.length, FC.call, FC.day, fcStore().weeks[w.key] && !!fcStore().weeks[w.key].call]; } finally { Object.assign(window, { ncAdd: O2.na, fcDayTop: O2.dt, fcLoadCall: O2.lc }); done(); }"""
async def part6(pg, q, wait):
    print("6) Trading day: the top 3 line and the week's focus line")
    j = lambda js, _q=q: _q("() => { " + js + " }")
    r = await j(TDT); check("Trading day Today: the top 3 line, names open charts", r == [True, "CT:XAUUSD"], r)
    r = await j(TDW); await asyncio.sleep(0.5); pgn = await q("() => page")
    check("Trading day This week: the focus line, click goes to the card", [r, pgn] == [True, "macroov"], [r, pgn])
    r = await j(TDNONE); check("no focus data: no line", r == ["", "", ""], r)
    r = await j(STORED); check("Trading day lines fill from the stored call and the rows without the overview", r == ["Top 3 today: Gold ↑ · GBP/JPY ↑ · Nasdaq 100 ↓", "Focus this week: Metals (Gold, Silver). Since Monday: still metals.", 0, 0, None, None, True], r)
    r = await j(TDWK); check("weekend: the week line says Next week, without Since Monday", r == "Next week: Metals (Gold, Silver).", r)

# ---- part 7: the final review fixes ----
D1 = DROW + """
  const old = row("Silver", "Metals", 2); old.day.start = N - 25 * H; const edge = row("Edge", "Metals", 2); edge.day.start = N - 23.9 * H;
  return [fcDayTop([old, row("Gold", "Metals", 2)], N).map(i => i.name), fcDayScore(old, N), !!fcDayScore(edge, N)];"""
L1 = F5 + """
  prep(); try { const f = ago => { MACRO.at = NOW - ago * M; return tx(box(fcTodayLine(NOW))); }, box = h => { const d = document.createElement("div"); d.innerHTML = h; return d; };
    return [f(25), f(5)]; } finally { done(); }"""
P2 = DROW + """
  const t = N - 4.5 * H + 7 * H + 5 * 60e3, x = 7 + 5 / 60, flat = Array(24).fill(0.5), steep = Array.from({ length: 24 }, (_, i) => i < 7 ? 0.02 * (i + 1) : 0.5 + 0.5 * (i - 7) / 16);
  const mk = (pace24) => { const e = pace24[6] + (pace24[7] - pace24[6]) * (x - 7); return { name: "M", symbol: "M", group: "Metals", price: 100, day: { adr: 100, start: t - x * 3600e3, hi: 100 + e * 100, lo: 100 }, pace24 }; };
  const a = fcDayScore(mk(flat), t), b = fcDayScore(mk(steep), t); return [r2(a.pace), r2(b.pace), Math.abs(a.pace - b.pace) < 0.01];"""
G3 = F3 + """
  prep(); try { W.bad.add("SPX"); W.bad.add("NDX"); const c = await fcLoadCall(false, NOW), s = JSON.parse(localStorage.getItem("finder-focus") || "{}");
    return [c, /US indices/.test(FC.err || ""), FC.retryAt === NOW + 600e3, !!(s.weeks || {})[fcWeek(NOW).key]]; } finally { done(); }"""
G3B = F3 + """
  prep(); try { MACRO.rows = MACRO.rows.filter(r => r.group !== "Forex"); const c = await fcLoadCall(false, NOW), s = JSON.parse(localStorage.getItem("finder-focus") || "{}");
    return [!!c, !!(s.weeks || {})[fcWeek(NOW).key], FC.err]; } finally { done(); }"""
H4 = F4 + """
  const st = { since: null, alerted: [] }; chk(lv(77), 0, st); const a = chk(lv(77), 180, st); chk(lv(77), 210, st); const b = chk(lv(77), 240, st); return [a, b];"""
W5 = LN + """
  prep(); try { return [tx(box(fcWeekLine())), FC.shift]; } finally { done(); }"""
async def part7(pg, q, wait):
    print("7) final review fixes")
    j = lambda js, _q=q: _q("async () => { " + js + " }")
    r = await j(D1); check("a broker day over 24 h old isn't ranked", r == [["Gold"], None, True], r)
    r = await j(L1); check("the Top 3 line carries the rows' time when they are over 20 minutes old", ["as of" in r[0], "as of" in r[1]] == [True, False], r)
    r = await j(P2); check("pace is read within the hour, not from its start", r[2], r)
    r = await j(G3); check("a whole group failing to load: no call stored, a plain reason, retry in 10 min", r == [None, True, True, False], r)
    r = await j(G3B); check("a group that wasn't in the pool never blocks the call", r == [True, True, None], r)
    r = await j(H4); check("a gap in the checks restarts the 60-minute hold", r == [[None, False], ["idx", True]], r)
    r = await j(W5); check("the week line says nothing about Monday before the shift was read", r[0] == "Focus this week: Metals (Gold, Silver)." and r[1] is None, r)

PARTS = [part1, part2, part3, part3b, part4, part5, part6, part7]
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
        await q("() => { window.__fcTick = window.fcTick; window.fcTick = () => {}; }")   # the minute tick would load a call during the stubbed fetches; part 5 calls the real one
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
