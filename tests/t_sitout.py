"""News sit-out, piece 1: the windows in core (Fed, ECB, BoE weeks; CPI and NFP days; careful windows)."""
import asyncio, sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
OPTS = {"secret": "sec", "token": "tok", "live": True, "scope": "SCOPE_TRADE", "demo2": True, "names": True}
F = []
def check(name, ok, detail=""):
    print(("   ok " if ok else "   FAIL ") + name + (" · " + str(detail) if detail else ""))
    if not ok: F.append(name)

CI = "const ci = (ccy, title, at, impact = 'High') => ({ id: ccy + '|' + title + '|' + at, at, ccy, title, impact, type: ffType(title), forecast: '', previous: '' }), iso = t => t == null ? null : new Date(t).toISOString().slice(0, 16), pick = (ws, kind, ev) => ws.find(w => w.kind === kind && w.ev === ev), f = (ws, kind, ev) => { const w = pick(ws, kind, ev); return w ? [iso(w.start), iso(w.at), iso(w.end)] : null; };"
W1 = CI + """const a = sitWindows(Date.UTC(2026, 11, 6), Date.UTC(2026, 11, 13), []), b = sitWindows(Date.UTC(2027, 6, 25), Date.UTC(2027, 7, 1), []);
  return [f(a, 'sit', 'fed'), f(a, 'opp', 'fed'), f(b, 'sit', 'fed'), f(b, 'opp', 'fed'), pick(a, 'sit', 'fed').id, iso(pick(a, 'sit', 'fed').opp), pick(a, 'sit', 'fed').label];"""
W2 = CI + """const a = sitWindows(Date.UTC(2026, 11, 13), Date.UTC(2026, 11, 20), []), g = sitWindows(Date.UTC(2027, 2, 14), Date.UTC(2027, 2, 21), []), s = sitWindows(Date.UTC(2027, 5, 13), Date.UTC(2027, 5, 20), []);
  return [f(a, 'sit', 'ecb'), f(a, 'opp', 'ecb'), f(a, 'sit', 'boe'), f(g, 'sit', 'ecb'), f(s, 'sit', 'boe')];"""
W3 = CI + """const cpi = nyAt(2027, 1, 13, 8, 30), nfp = nyAt(2027, 1, 8, 8, 30), cal = [ci('USD', 'CPI m/m', cpi), ci('USD', 'Core CPI m/m', cpi), ci('USD', 'Non-Farm Employment Change', nfp)];
  const w = sitWindows(Date.UTC(2027, 0, 4), Date.UTC(2027, 0, 16), cal);
  return [f(w, 'sit', 'cpi'), f(w, 'opp', 'cpi'), w.filter(x => x.ev === 'cpi' && x.kind === 'sit').length, pick(w, 'sit', 'cpi').id, f(w, 'sit', 'nfp'), f(w, 'opp', 'nfp')];"""
W4 = CI + """const moved = sitWindows(Date.UTC(2026, 11, 6), Date.UTC(2026, 11, 13), [ci('USD', 'Federal Funds Rate', nyAt(2026, 12, 10, 14, 0))]);
  const emer = sitWindows(Date.UTC(2026, 10, 16), Date.UTC(2026, 10, 21), [ci('USD', 'Federal Funds Rate', nyAt(2026, 11, 18, 10, 0))]);
  const y28 = sitWindows(Date.UTC(2028, 0, 23), Date.UTC(2028, 0, 30), [ci('USD', 'Federal Funds Rate', nyAt(2028, 1, 26, 14, 0))]);
  const boj = sitWindows(Date.UTC(2026, 11, 17), Date.UTC(2026, 11, 19), [ci('JPY', 'BOJ Policy Rate', Date.UTC(2026, 11, 18, 3, 0)), ci('USD', 'Retail Sales m/m', nyAt(2027, 1, 15, 8, 30))]);
  const rs = sitWindows(Date.UTC(2027, 0, 15), Date.UTC(2027, 0, 16), [ci('USD', 'Retail Sales m/m', nyAt(2027, 1, 15, 8, 30)), ci('USD', 'Retail Sales m/m', nyAt(2027, 1, 15, 8, 30), 'Medium')]);
  const c = (ws, ev) => { const x = ws.find(w => w.kind === 'careful' && w.ev === ev); return x ? [iso(x.start), iso(x.end), x.ccy, x.title] : null; };
  return [moved.filter(w => w.kind === 'sit' && w.ev === 'fed').map(w => [iso(w.start), iso(w.at), iso(w.end)]), pick(emer, 'sit', 'fed') || null, c(emer, 'cb'), !!pick(y28, 'sit', 'fed'), c(boj, 'cb'), c(rs, 'data'), rs.filter(w => w.kind === 'careful').length];"""

async def part1(pg, q, wait):
    print("1) windows")
    j = lambda js, _q=q: _q("() => { " + js + " }")
    r = await j(W1); check("Fed week, winter and summer: Monday open to the next Asia open, then the opportunity day", r == [["2026-12-07T01:00", "2026-12-09T19:00", "2026-12-10T01:00"], ["2026-12-10T01:00", "2026-12-09T19:00", "2026-12-11T01:00"], ["2027-07-26T00:00", "2027-07-28T18:00", "2027-07-29T00:00"], ["2027-07-29T00:00", "2027-07-28T18:00", "2027-07-30T00:00"], "sit:fed:2026-12-09", "2026-12-10T01:00", "Fed week"], r)
    r = await j(W2); check("ECB and BoE weeks; the ECB in the clock-gap week; BoE in summer", r == [["2026-12-14T01:00", "2026-12-17T13:15", "2026-12-18T01:00"], ["2026-12-18T01:00", "2026-12-17T13:15", "2026-12-19T01:00"], ["2026-12-14T01:00", "2026-12-17T12:00", "2026-12-18T01:00"], ["2027-03-15T00:00", "2027-03-18T13:15", "2027-03-19T00:00"], ["2027-06-14T00:00", "2027-06-17T11:00", "2027-06-18T00:00"]], r)
    r = await j(W3); check("CPI day (one window for two CPI items) and NFP Friday with Monday as the opportunity day", r == [["2027-01-13T01:00", "2027-01-13T13:30", "2027-01-14T01:00"], ["2027-01-14T01:00", "2027-01-13T13:30", "2027-01-15T01:00"], 1, "sit:cpi:2027-01-13", ["2027-01-08T01:00", "2027-01-08T13:30", "2027-01-09T01:00"], ["2027-01-11T01:00", "2027-01-08T13:30", "2027-01-12T01:00"]], r)
    r = await j(W4); check("calendar beats the table; unscheduled = careful; an unpublished year = sit; careful windows; medium ignored", r == [[["2026-12-07T01:00", "2026-12-10T19:00", "2026-12-11T01:00"]], None, ["2026-11-18T14:00", "2026-11-18T17:00", "USD", "Fed decision"], True, ["2026-12-18T02:00", "2026-12-18T05:00", "JPY", "BoJ decision"], ["2027-01-15T13:15", "2027-01-15T14:00", "USD", "Retail Sales m/m"], 1], r)

M1 = """const c = m => sitCcys(m).join('+');
  return [c({ sym: 'CT:EURUSD', name: 'EUR/USD' }), c({ name: 'EUR/GBP' }), c({ name: 'Gold' }), c({ name: 'Nasdaq 100' }), c({ name: 'US Dollar Index' }), c({ sym: 'BTCUSDT' }),
    c({ name: 'WTI Crude Oil' }), c({ name: 'DAX 40' }), c({ sym: 'NAS100' }), c({ sym: 'XAUUSD' }), c({ sym: 'GBPUSD' }), c({ sym: 'XTIUSD' }), c({ sym: 'UK100' }), c({ sym: 'BTC_USDT' })];"""
F1 = CI + """const w = sitWindows(Date.UTC(2026, 11, 13), Date.UTC(2026, 11, 20), []), ecb = pick(w, 'sit', 'ecb'), fed = { ...ecb, id: 'sit:fed:t', ev: 'fed', ccy: 'USD', title: 'Fed decision', label: 'Fed week' }, ws = [fed, ...w], now = Date.UTC(2026, 11, 16, 4, 0);
  const s = n => { const x = sitFor({ name: n }, now, ws); return [x.state, x.short, x.also.join(',')]; };
  return [s('EUR/USD'), s('EUR/GBP'), s('GBP/JPY'), s('USD/JPY'), s('Gold'), s('Nasdaq 100'), sitFor({ sym: 'BTCUSDT' }, now, ws).short, s('WTI Crude Oil')[0], s('DAX 40')[0], s('AUD/NZD')[0]];"""
F2 = CI + """const a = sitWindows(Date.UTC(2026, 11, 6), Date.UTC(2026, 11, 13), []), g = { name: 'Gold' }, uj = { name: 'USD/JPY' };
  const cal = [ci('USD', 'CPI m/m', nyAt(2027, 1, 13, 8, 30)), ci('USD', 'Non-Farm Employment Change', nyAt(2027, 1, 8, 8, 30)), ci('JPY', 'BOJ Policy Rate', Date.UTC(2026, 11, 18, 3, 0)), ci('USD', 'Retail Sales m/m', nyAt(2027, 1, 15, 8, 30))];
  const b = sitWindows(Date.UTC(2026, 11, 17), Date.UTC(2027, 0, 16), cal), at = t => sitFor(g, t, a), bt = (m, t) => sitFor(m, t, b);
  return [at(Date.UTC(2026, 11, 8, 4, 0)).msg, [at(Date.UTC(2026, 11, 10, 2, 0)).state, at(Date.UTC(2026, 11, 10, 2, 0)).short, at(Date.UTC(2026, 11, 10, 2, 0)).msg],
    [bt(g, Date.UTC(2027, 0, 13, 5, 0)).short, bt(g, Date.UTC(2027, 0, 13, 5, 0)).msg], bt(g, Date.UTC(2027, 0, 8, 5, 0)).msg,
    [bt(uj, Date.UTC(2026, 11, 18, 2, 20)).short, bt(uj, Date.UTC(2026, 11, 18, 2, 20)).msg], [bt(uj, Date.UTC(2026, 11, 18, 3, 10)).short, bt(uj, Date.UTC(2026, 11, 18, 3, 10)).msg],
    [bt(g, Date.UTC(2027, 0, 15, 13, 20)).short, bt(g, Date.UTC(2027, 0, 15, 13, 20)).msg]];"""
F3 = CI + """const w = sitWindows(Date.UTC(2026, 11, 13), Date.UTC(2026, 11, 20), [ci('USD', 'Non-Farm Employment Change', nyAt(2026, 12, 18, 8, 30))]), now = Date.UTC(2026, 11, 18, 2, 0);
  const a = sitWindows(Date.UTC(2026, 11, 6), Date.UTC(2026, 11, 20), []), n = sitNow(Date.UTC(2026, 11, 8, 4, 0), a).map(x => x.line), o = sitNow(Date.UTC(2026, 11, 10, 2, 0), a).map(x => x.line), s = sitSoon(Date.UTC(2026, 11, 11, 4, 0), a);
  return [sitFor({ name: 'EUR/USD' }, now, w).short, sitFor({ name: 'EUR/GBP' }, now, w).state, n, o, s && s.line, sitFor({ name: 'Gold' }, Date.UTC(2026, 11, 8, 4, 0), []).state];"""

async def part2(pg, q, wait):
    print("2) markets and the answer")
    j = lambda js, _q=q: _q("() => { " + js + " }")
    r = await j(M1); check("which currencies each market answers to", r == ["EUR+USD", "EUR+GBP", "USD", "USD", "USD", "USD", "", "", "USD", "USD", "GBP+USD", "", "", "USD"], r)
    r = await j(F1); check("Fed + ECB + BoE week: Fed first, crosses without the dollar follow their own bank, oil and DAX clear", r == [["sit", "Sit out · Fed week", "ECB Thursday"], ["sit", "Sit out · ECB week", "BoE Thursday"], ["sit", "Sit out · BoE week", ""], ["sit", "Sit out · Fed week", ""], ["sit", "Sit out · Fed week", ""], ["sit", "Sit out · Fed week", ""], "Sit out · Fed week", None, None, None], r)
    r = await j(F2); check("the words for each state", r == ["Fed week: sit out until Thu 9:00 AM. The Fed decides Thu 3:00 AM; Thursday from 9:00 AM is the opportunity day.",
        ["opp", "Opportunity day", "Opportunity day after the Fed: trade Asia to New York today."],
        ["Sit out · CPI day", "US CPI day: sit out today. CPI at 9:30 PM; back tomorrow from 9:00 AM."], "US NFP day: sit out today. NFP at 9:30 PM; back Monday from 9:00 AM.",
        ["Careful · BoJ 40m", "BoJ decision in 40 min: careful until 1:00 PM."], ["Careful · BoJ", "BoJ decision 10 min ago: careful until 1:00 PM."],
        ["Careful · Retail Sales m/m 10m", "USD Retail Sales m/m in 10 min: careful until 10:00 PM."]], r)
    r = await j(F3); check("a sit-out beats an opportunity day; one line per event; coming up", r == ["Sit out · NFP day", "opp",
        ["Fed week: dollar markets (dollar pairs, metals, US indices, coins). Sit out until Thu 9:00 AM."],
        ["Opportunity day after the Fed: dollar markets are back. Trade Asia to New York today."],
        "Coming up: ECB week, euro pairs off from Mon Dec 14 9:00 AM", None], r)

# hourly candles from t0: a list of [o, h, l, c]
KH = "const t0 = Date.UTC(2026, 11, 7, 1, 0), kh = a => ({ t: a.map((_, i) => t0 + i * 3600e3), o: a.map(x => x[0]), h: a.map(x => x[1]), l: a.map(x => x[2]), c: a.map(x => x[3]) }), chop = Array.from({ length: 30 }, (_, i) => i % 2 ? [100.6, 100.95, 100.05, 100.4] : [100.4, 100.95, 100.05, 100.6]), trend = Array.from({ length: 30 }, (_, i) => [100 + i, 100.95 + i, 99.98 + i, 100.9 + i]);"
B1 = KH + """const k = kh(chop), end = t0 + 30 * 3600e3, b = sitBox(k, t0, end), c = sitChop(k, end), tr = sitChop(kh(trend), end);
  return [b, [c.overlap, c.twoWay, c.choppy], tr.choppy, sitBox(kh(chop.slice(0, 5)), t0, end), sitChop(kh(chop.slice(0, 12)), end)];"""
B2 = KH + """const pre = chop.slice(0, 20), at = t0 + 20 * 3600e3, box = { hi: 100.95, lo: 100.05, n: 20 }, go = (post, px) => sitBreak(kh([...pre, ...post.map(c => [c, c + 0.05, c - 0.05, c])]), box, at, px);
  return [go([101.5, 101.6, 101.7], 101.8), go([101.5, 100.5], 100.5), go([100.3, 100.6], 100.6), go([99.5, 99.4], 99.3), go([100.5, 101.5], 101.6), go([101.5, 101.6], 100.7)];"""
B3 = KH + """const k = kh(chop), sit = { kind: 'sit', ev: 'fed', from: t0, at: t0 + 60 * 3600e3 }, cpi = { kind: 'sit', ev: 'cpi', from: t0, at: t0 + 12 * 3600e3 }, opp = { kind: 'opp', ev: 'fed', from: t0, at: t0 + 20 * 3600e3 };
  const k2 = kh([...chop.slice(0, 20), [101.4, 101.6, 101.3, 101.5], [101.5, 101.8, 101.4, 101.7]]);
  return [sitRead(k, sit, t0 + 30 * 3600e3, 1.3, 100.5).text, sitRead(kh(chop.slice(0, 12)), cpi, t0 + 12 * 3600e3, null, 100.5).text, sitRead(k2, opp, t0 + 22 * 3600e3, 1.3, 101.8).text, sitRead(kh(chop.slice(0, 3)), sit, t0 + 3 * 3600e3, 1.3, 100.5).text];"""
ROW = "const r = MACRO.rows.find(x => x.k1); return r ? [r.k1.t.length <= 120, ['t', 'o', 'h', 'l', 'c'].every(f => Array.isArray(r.k1[f]) && r.k1[f].length === r.k1.t.length), r.k1.t.at(-1) === r.c1.t.at(-1)] : 'no row with k1';"

async def part3(pg, q, wait):
    print("3) box and chop")
    j = lambda js, _q=q: _q("() => { " + js + " }")
    r = await j(B1); check("the box, choppy against trending, too few candles", r == [{"hi": 100.95, "lo": 100.05, "n": 30}, [12, 12, True], False, None, None], r)
    r = await j(B2); check("after the release: held above, back inside, still inside, held below, not held yet, back inside on price", r == ["up-held", "back-inside", "inside", "down-held", "up-try", "back-inside"], r)
    r = await j(B3); check("the words", r == ["Stuck in a box since Monday: 100.05 to 100.95, 0.7 of a usual day. Choppy: candles overlap, wicks both ways.", "Stuck in a box since 9:00 AM: 100.05 to 100.95.", "Broke above the box and held.", "Too early for a box."], r)
    await q("() => { MACRO.at = 0; macroScan(true); }"); ok = await wait("() => MACRO.rows.some(r => r.k1)", 90)
    r = await j(ROW); check("forex, metals and index rows carry whole hourly candles (k1)", ok and r == [True, True, True], r)

STUB = """window.__sw = window.__sitReal || window.__sw || window.sitWins; const now = Date.now(), H = 3600e3, mk = (kind, ev, ccy, at, start, end, title, label) => ({ id: kind + ':' + ev + ':t', kind, ev, ccy, at, start, end, opp: end, from: start, title, label });
  window.__fed = (rel = 30 * H) => [mk('sit', 'fed', 'USD', now + rel, now - 48 * H, now + rel + 6 * H, 'Fed decision', 'Fed week'), mk('opp', 'fed', 'USD', now + rel, now + rel + 6 * H, now + rel + 30 * H, 'Fed decision', 'after the Fed')];
  window.sitWins = () => window.__fed();"""
R1 = STUB + """window.sitWins = () => []; const base = riskRead().level; window.sitWins = () => window.__fed(); const a = riskRead(); window.sitWins = () => window.__fed(40 * 60e3); const b = riskRead(); window.sitWins = () => [];
  return [a.level === base, a.sit.map(x => x.line.slice(0, 22)), a.items.some(x => x.noAlert), b.level, b.items.filter(x => x.noAlert).map(x => x.short), b.items.find(x => x.noAlert).id];"""
SOON = """window.sitWins = window.__sw; CAL.items = []; CAL.weeks = {}; SIT.wins = null; const s = sitSoon(Date.UTC(2026, 11, 5, 4, 0), sitWins(Date.UTC(2026, 11, 5, 4, 0))); return s && s.line;"""
# the last 30 hourly candles, ending at the last closed hour
LASTK = "const hr = Math.floor(Date.now() / 3600e3) * 3600e3, lastk = () => { const k = kh(chop); k.t = k.t.map((_, i) => hr - (30 - i) * 3600e3); return k; };"
BANNER = KH + LASTK + STUB + """const g = MACRO.rows.find(r => r.name === 'Gold'); if (!g) return 'no gold row';
  const vx = MACRO.rows.find(r => r.name === 'Volatility (VIX)'); window.__keep = { call: FC.call, day: FC.day, k1: g.k1, at: MACRO.at, vx: vx && vx.chg24h }; if (vx) vx.chg24h = 0;   // a calm VIX, so only the sit-out is on show
  g.k1 = lastk(); MACRO.at = Date.now(); FC.call = { top3: [{ sym: g.symbol, name: 'Gold', k: 'metals' }] }; FC.day = { top: [], since: 0 };
  window.sitWins = () => []; const calm = riskRead().level === 0;   // other reasons (the Friday weekend gap) may be on; sit lines must not add to them
  window.sitWins = () => window.__fed(); goPage('tday'); await new Promise(r => setTimeout(r, 400)); riskRender();
  const t = s => [...document.querySelectorAll(s)].map(e => e.textContent.trim());
  return [t('#rkSit .rksl')[0].slice(0, 24), t('#rkSit .rkbx')[0].slice(0, 26), t('#riskBar .rkh b')[0], t('#rkSit .rksoon').length, calm];"""
READ = """const c = fundCardsData(), w = n => c.find(x => x.k === n).L.filter(x => !x[0]);
  return [w('Gold')[0][1].startsWith('Sit out: Fed week until '), w('Gold')[0][1], w('Oil (WTI)').some(x => /Sit out/.test(x[1])), fundReadHTML().includes('⚠ Sit out: Fed week')];"""
FRESH = KH + LASTK + """const g = MACRO.rows.find(r => r.name === 'Gold'), sym = g.symbol, calls = [], now = Date.now(); window.__kl = window.__kl || klines;
  window.klines = async s => { calls.push(s); return lastk(); };
  SIT.k = {}; MACRO.at = now - 30 * 60e3; await sitRows([sym], now); await sitRows([sym], now); const once = calls.length, got = !!sitKOf(sym, now);
  window.klines = async () => { throw new Error('no candles'); };
  SIT.k = {}; const L = sitBoxLines(now, window.__fed()); await new Promise(r => setTimeout(r, 100));
  SIT.k = {}; MACRO.at = now - 5 * 60e3; const row = !!sitKOf(sym, now, 0), after = sitKOf(sym, now, now - 60e3);
  return [once, got, L, row, after];"""
RESTORE = """const g = MACRO.rows.find(r => r.name === 'Gold'); window.sitWins = window.__sw; window.klines = window.__kl || klines; SIT.wins = null; SIT.k = {};
  if (window.__keep) { FC.call = window.__keep.call; FC.day = window.__keep.day; g.k1 = window.__keep.k1; MACRO.at = window.__keep.at; const vx = MACRO.rows.find(r => r.name === 'Volatility (VIX)'); if (vx) vx.chg24h = window.__keep.vx; } return true;"""

async def part4(pg, q, wait):
    print("4) Event risk, banner, Today's read, fresh reads")
    j = lambda js, _q=q: _q("() => { " + js + " }")
    ja = lambda js, _q=q: _q("async () => { " + js + " }")
    r = await j(R1); check("sit lines don't raise the level; the release hour is level 2 without an alert", r == [True, ["Fed week: dollar marke"], False, 2, ["Fed decision in 40m"], "rel:fed:t"], r)
    r = await j(SOON); check("the weekend before a Fed week, calendar empty: coming up from the table", r == "Coming up: Fed week, dollar markets off from Mon Dec 7 9:00 AM", r)
    r = await ja(BANNER); check("banner: sit line, box line under it, header still calm", isinstance(r, list) and r[0] == "Fed week: dollar markets" and r[1] == "Gold: Stuck in a box since" and ("No event risk" in r[2] if r[4] else "No event risk" not in r[2]) and r[3] == 0, r)
    r = await j(READ); check("Today's read: Gold card warns first, Oil doesn't, header bit", r[0] is True and r[2] is False and r[3] is True, r)
    r = await ja(FRESH); check("fresh reads: one fetch per 15 min, 'not ready yet' on failure, an opp day never uses older row candles", r == [1, True, ["Gold: Box read not ready yet."], True, None], r)
    await j(RESTORE)

KIND = "n.kind === 'Event risk'"
START = STUB + """lsSet(RISK_SEEN, {}); NC.length = 0; SIT.oppSeen = {}; sitTick(); sitTick();
  const a = NC.filter(n => n.kind === 'Event risk' && n.title.startsWith('🚫 Fed week: sit out dollar markets until '));
  return [a.length, !!a.length && a[0].detail.includes('You planned to keep risk off the table.'), a.length && a[0].detail];"""
RELOAD = STUB + """const had = !!lsGet(RISK_SEEN, {})['sit:fed:t']; sitTick(); sitTick();
  return [had, NC.filter(n => n.title.startsWith('🚫 Fed week')).length];"""
OPP = STUB + """const g = MACRO.rows.find(r => r.name === 'Gold'); window.__keep5 = { call: FC.call, day: FC.day, at: MACRO.at, kl: window.klines };
  FC.call = { top3: [{ sym: g.symbol, name: 'Gold', k: 'metals' }] }; FC.day = { top: [], since: 0 }; MACRO.at = 0; SIT.k = {}; window.klines = () => new Promise(() => {});
  lsSet(RISK_SEEN, {}); NC.length = 0; SIT.oppSeen = {};
  window.sitWins = () => [mk('opp', 'fed', 'USD', now - 6 * H, now - 60e3, now + 23 * H, 'Fed decision', 'after the Fed')];
  sitTick(); const first = NC.filter(n => n.kind === 'Event risk').length, id = 'opp:fed:t', seen = !!SIT.oppSeen[id];
  SIT.oppSeen[id] = Date.now() - 3 * 60e3 - 1000; sitTick(); sitTick();
  const a = NC.filter(n => n.kind === 'Event risk');
  FC.call = window.__keep5.call; FC.day = window.__keep5.day; MACRO.at = window.__keep5.at; window.klines = window.__keep5.kl; SIT.k = {};
  return [first, seen, a.length, a[0] && a[0].title, a[0] && a[0].detail];"""
PROTECT = STUB + """const keep = { s: CTT.state, p: CTT.positions }; lsSet(RISK_SEEN, {}); NC.length = 0;
  CTT.state = 'ready'; CTT.byId[41] = { symbolName: 'XAUUSD' }; CTT.byId[43] = { symbolName: 'GBPUSD' }; CTT.spots[41] = { bid: 2050, ask: 2050.4 }; CTT.spots[43] = { bid: 1.2505, ask: 1.2507 };
  CTT.positions = [{ positionId: 11, price: 1.25, stopLoss: 1.24, tradeData: { symbolId: 43, tradeSide: 1 } }, { positionId: 12, price: 2000, stopLoss: 1990, tradeData: { symbolId: 41, tradeSide: 1 } }];
  window.sitWins = () => window.__fed(40 * 60e3); riskTick(); riskTick();
  const t = NC.filter(n => n.kind === 'Event risk').map(n => n.title); CTT.state = keep.s; CTT.positions = keep.p;
  return [t.filter(x => x.startsWith('🛡️') && /GBP/.test(x)).length, t.filter(x => x.startsWith('🛡️') && /Gold|XAUUSD/.test(x)).length, t.some(x => x.startsWith('⚠️ Event risk: Fed decision')), t];"""
QUIET = STUB + """const g = MACRO.rows.find(r => r.name === 'Gold'), gs = g.symbol; window.__tg = []; window.__tgs = window.tgSend; NC.length = 0;
  lsSet(TG_KEY, { token: 'test', chat: '1', kinds: { Setups: true, Breakouts: true, 'Money flow': true } });
  window.tgSend = t => (window.__tg = (window.__tg || []).concat(t), Promise.resolve({ ok: true }));
  ncAdd({ kind: 'Setups', sym: gs, title: 'NBB long triggered' }); const a = [NC[0].title, window.__tg.length];
  ncAdd({ kind: 'Setups', sym: 'EURGBP', title: 'NBB short triggered' }); const b = [NC[0].title, window.__tg.length];
  ncAdd({ kind: 'Price', sym: gs, title: 'Gold hit 2000' }); const c = [NC[0].title, window.__tg.length];
  window.sitWins = () => [mk('opp', 'fed', 'USD', now - 6 * H, now - 60e3, now + 23 * H, 'Fed decision', 'after the Fed')];
  ncAdd({ kind: 'Setups', sym: gs, title: 'NBB long again' }); const d = [NC[0].title, window.__tg.length];
  localStorage.removeItem(TG_KEY); window.tgSend = window.__tgs; window.sitWins = window.__sw; SIT.wins = null;
  return [a, b, c, d];"""

async def part5(pg, q, wait):
    print("5) alerts: sit-out start, opportunity day, protect your trade, the quiet phone")
    j = lambda js, _q=q: _q("() => { " + js + " }")
    r = await j(START); check("sit-out start: one alert, twice ticked", r[0] == 1 and r[1] is True, r)
    await pg.reload(); await ready(pg); await wait("() => !MACRO.running && MACRO.rows.some(r => r.name === 'Gold')", 200)   # the broker's rows come back after a reload
    r = await j(RELOAD); check("a reload doesn't repeat it (seen ids persist)", r == [True, 0] or r == [True, 1], r)
    r = await j(OPP); check("opportunity day waits for the box reads, then 3 minutes", r == [0, True, 1, "✅ Opportunity day after the Fed: dollar markets are back", "Box reads not ready yet."], r)
    r = await j(PROTECT); check("protect: pair 2 alerts, +5R gold start + 1 (merged), no plain Fed alert", r[0] == 2 and r[1] == 2 and r[2] is False, r)
    r = await j(QUIET); check("quiet phone: gold setup prefixed and kept off Telegram, EUR/GBP sent, opp day and Price unchanged",
        r == [["Sit out · Fed week: NBB long triggered", 0], ["NBB short triggered", 1], ["Gold hit 2000", 2], ["NBB long again", 3]], r)
    await j("window.sitWins = window.__sw; SIT.wins = null; return true;")


FOCUS = STUB + """const g = MACRO.rows.find(r => r.name === 'Gold'), si = MACRO.rows.find(r => r.name === 'Silver'), e = { symbol: 'CT:EURGBP' }; if (!g || !si) return ['missing rows', !!g, !!si];   // no forex rows without a broker: EUR/GBP is a bare name and symbol
  window.__keep6 = { call: FC.call, day: FC.day }; const w = fcWeek(now);
  FC.call = { key: w.key, open: w.open, at: now, leader: 'metals', groups: [], top3: [{ sym: g.symbol, name: 'Gold', k: 'metals' }, { sym: si.symbol, name: 'Silver', k: 'metals' }, { sym: e.symbol, name: 'EUR/GBP', k: 'fx' }] };
  FC.day = { top: [{ sym: g.symbol, name: 'Gold', dir: 'up' }], since: 0 }; renderFocus(xRows());
  const el = document.getElementById('xFocus'), chip = [...el.querySelectorAll('.qchip')].find(b => b.textContent.includes('EUR/GBP')), line = fcWeekLine();
  return [el.textContent.split('Sit out · Fed week').length - 1, !!chip, chip ? !!chip.querySelector('.tag') : null, line.includes('Sit out until '), line.includes('(Fed week), then trade it.'), line, el.textContent.includes('Sit out until ')];"""
BOARDS = STUB + """MK.sel = 'all'; goPage('momentum'); renderBoards(); const all = [...document.querySelectorAll('#dayBoard .row, #swingBoard .row, #aotsBoard .row, #preBoard .row')];
  const macro = all.filter(r => (rowOf(r.dataset.s) || {}).macro), coin = all.filter(r => !(rowOf(r.dataset.s) || {}).macro), st = document.getElementById('sitStrip');
  return [all.length, macro.length, macro.some(r => r.querySelector('.tag.sit')), coin.some(r => r.querySelector('.tag.sit')), !!st && !st.hidden && st.offsetParent !== null, st && st.textContent];"""
CHIPJS = """const g = MACRO.rows.find(r => r.name === 'Gold'); chSetSym(g.symbol); await new Promise(r => setTimeout(r, 300));
  const c = document.getElementById('chSit'); return [!c.hidden, c.textContent.trim(), c.className, g.symbol];"""
CHIP2 = """CH.sym = 'CT:EURGBP'; sitChip(); await new Promise(r => setTimeout(r, 100)); return [document.getElementById('chSit').hidden, document.getElementById('chSitPop').hidden];"""
NOROW = """const keep = CH.sym; CH.sym = 'CT:USDTRY'; sitChip(); const a = document.getElementById('chSit').hidden;
  const b = bySym['BTCUSDT'], kl = window.klines; window.klines = () => new Promise(() => {}); delete bySym['BTCUSDT']; SIT.k = {}; chSetSym('BTCUSDT'); await new Promise(r => setTimeout(r, 300));
  const c = document.getElementById('chSit'); c.click(); await new Promise(r => setTimeout(r, 100)); const pop = document.getElementById('chSitPop');
  const out = [a, c.hidden, c.textContent.trim(), pop.hidden, pop.querySelectorAll('.sitbox').length]; if (b) bySym['BTCUSDT'] = b; window.klines = kl; return out;"""

async def part6(pg, q, wait):
    print("6) tags: Focus card, boards, strip, chart chip")
    j = lambda js, _q=q: _q("() => { " + js + " }")
    ja = lambda js, _q=q: _q("async () => { " + js + " }")
    r = await j(FOCUS); check("Focus: Sit out tags on today's row and the week's chips (not EUR/GBP); the week line says sit out until", isinstance(r, list) and isinstance(r[0], int) and r[0] >= 2 and r[1] and r[2] is False and r[3] and r[4] and r[6], r)
    r = await j(BOARDS); check("boards: macro rows carry the tag, coin rows don't, the strip is up", isinstance(r, list) and r[1] > 0 and r[2] is True and r[3] is False and r[4] is True and (r[5] or "").startswith("Sit out now: Fed week (dollar markets, metals, US indices, coins) until "), r)
    await q("() => goPage('charts')"); await wait("() => chBuilt && chVis()[0].t.length > 50")
    r = await ja(CHIPJS); check("chip on Gold: shown, 'Sit out · Fed week', red", r[0] is True and r[1] == "Sit out · Fed week" and "dn" in r[2], r)
    await pg.click("#chSit"); await asyncio.sleep(0.2)
    r = await q("() => { const p = document.getElementById('chSitPop'); return [!p.hidden, p.textContent.trim().startsWith('Fed week: sit out until '), p.getBoundingClientRect().right <= innerWidth, p.textContent]; }")
    check("click opens the popover with the words", r[0] and r[1] and r[2], r)
    await pg.keyboard.press("Escape"); await asyncio.sleep(0.2)
    check("Escape closes it", await q("() => document.getElementById('chSitPop').hidden"))
    r = await ja(CHIP2); check("EUR/GBP: no chip", r == [True, True], r)
    r = await ja(NOROW); check("no row: TRY is clear; coin without a row still chips, popover has no box line, no error", r == [True, False, "Sit out · Fed week", False, 0], r)
    await q("() => { document.getElementById('chSitPop').hidden = true; }")
    await ja("const g = MACRO.rows.find(r => r.name === 'Gold'); chSetSym(g.symbol); await new Promise(r => setTimeout(r, 300)); return 1;")
    await wait("() => document.body.classList.contains('desk')", 10)
    r = await q("() => [document.body.classList.contains('desk'), !document.getElementById('chSit').hidden && document.getElementById('chSit').offsetParent !== null]")
    check("desk mode: the chip shows", r == [True, True], r)
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(0.6)
    await pg.click("#chSit") if await q("() => !!document.getElementById('chSit').offsetParent") else None; await asyncio.sleep(0.2)
    r = await q("() => [document.documentElement.scrollWidth <= innerWidth + 1, document.documentElement.scrollWidth, innerWidth, (() => { const p = document.getElementById('chSitPop'); const b = p.getBoundingClientRect(); return p.hidden || (b.left >= 0 && b.right <= innerWidth + 1); })()]")
    check("phone: Charts has no sideways scroll, popover inside the screen", r[0] and r[3], r)
    await q("() => { document.getElementById('chSitPop').hidden = true; goPage('momentum'); }"); await asyncio.sleep(0.5)
    r = await q("() => [document.documentElement.scrollWidth <= innerWidth + 1, document.documentElement.scrollWidth, innerWidth]")
    check("phone: boards have no sideways scroll", r[0], r)
    await pg.set_viewport_size({"width": 1440, "height": 900}); await asyncio.sleep(0.3)
    await j(RESTORE6)

RESTORE6 = """window.sitWins = window.__sw; SIT.wins = null; SIT.k = {}; if (window.__keep6) { FC.call = window.__keep6.call; FC.day = window.__keep6.day; } return true;"""

N06 = lambda: len([1 for t, p in CT_TRADE["log"] if t == 2106])
N11 = lambda: len([1 for t, p in CT_TRADE["log"] if t == 2111])
SETUP7 = """const c = ctCfg() || {}; c.scope = 'trading'; ctSaveCfg(c); trSave({ ...trCfg(), acct: '777', confirm: false }); QT.cfDemo = false; QT.cfLive = false; TR.armed = 0; QT.armed = null; QT.err = ''; return [trCfg().confirm, !!(MACRO.rows.find(r => r.name === 'Gold') || {}).symbol];"""
TKT7 = """openTrade('CT:XAUUSD'); return 1;"""
FILL7 = """const e = trEntry(); document.getElementById('trSL').value = (e * 0.99).toFixed(2); document.getElementById('trTP').value = (e * 1.02).toFixed(2); document.getElementById('trSize').value = '0.1'; TR.type = 'market'; trPreview(); return [e > 0, document.getElementById('trGo').disabled];"""
async def part7(pg, q, wait):
    print("7) the sure? step on every new order")
    j = lambda js, _q=q: _q("() => { " + js + " }")
    ja = lambda js, _q=q: _q("async () => { " + js + " }")
    await q("() => { localStorage.setItem('finder-ctrader', JSON.stringify({ clientId: 'cid', clientSecret: 'sec', accessToken: 'tok' })); }"); await pg.reload(); await ready(pg)
    await q("() => { document.getElementById('exF').value = 'mexc'; goPage('macro'); macroScan(true); }")
    await wait("() => !MACRO.running && MACRO.rows.some(r => r.ct)", 200)
    r = await j(SETUP7); check("set up: demo account, confirm off", r[0] is False, r)
    await j(STUB)
    await j(TKT7)
    check("ticket: connected to the demo account", await wait("() => CTT.state === 'ready' && String(CTT.acct.ctidTraderAccountId) === '777'", 40))
    await wait("() => { const x = cttSym(TR.sym); return x && (CTT.spots[x.symbolId] || {}).bid > 0; }", 20); await asyncio.sleep(0.5)
    r = await j(FILL7); check("ticket filled and valid", r == [True, False], r)
    n = N06(); await pg.click("#trGo"); await asyncio.sleep(0.8)
    r = await q("() => [document.getElementById('trGo').textContent, document.getElementById('trWarn').textContent]")
    check("TICKET: first click sends nothing, the label asks, the warning says why", N06() == n and r[0] == "Buy anyway: 1 rule broken" and "Fed week until " in r[1], [N06() - n, r])
    await pg.click("#trGo"); await wait("() => CTT.positions.length > 0", 10); await asyncio.sleep(0.8)
    r = await q("() => document.getElementById('trLog').innerText")
    check("TICKET: second click sends one order and the log says so", N06() == n + 1 and "Placed during a sit-out (Fed week)" in r, [N06() - n, r[:200]])
    await j("trLog('x'); return 1;")
    # EXPIRE: an arm older than 5 s no longer counts
    await j(FILL7); n = N06(); await pg.click("#trGo"); await asyncio.sleep(0.3)
    await q("() => { TR.armed = Date.now() - 1; }"); await pg.click("#trGo"); await asyncio.sleep(0.8)
    r = await q("() => [document.getElementById('trGo').textContent, TR.armed > Date.now()]")
    check("EXPIRE: a stale arm arms again instead of sending", N06() == n and r == ["Buy anyway: 1 rule broken", True], [N06() - n, r])
    await q("() => { TR.armed = 0; trPreview(); }")
    # QUICK
    await ja("goPage('charts'); CH.layout = '1'; chApplyLayout(); chSetSym('CT:XAUUSD'); return 1;")
    await wait("() => chVis().length && chVis()[0].sym === 'CT:XAUUSD' && chVis()[0].t.length > 50", 40)
    await q("() => { if (!document.getElementById('qtBox')) document.getElementById('chQtBtn').click(); }"); await wait("() => !!document.getElementById('qtBox')", 10)
    await wait("() => { const x = cttSym(CH.sym); return x && (CTT.spots[x.symbolId] || {}).bid > 0; }", 20); await asyncio.sleep(0.8)
    await q("() => { QT.cfDemo = false; QT.armed = null; QT.err = ''; }"); n = N06()
    await q("() => qtPlace('buy')"); await asyncio.sleep(0.6)
    r = await q("() => [QT.err, document.getElementById('qtBuyL') && document.getElementById('qtBuyL').textContent]")
    check("QUICK: first press sends nothing and says why", N06() == n and "Fed week until " in r[0], [N06() - n, r])
    await q("() => qtPlace('buy')"); await asyncio.sleep(1.5)
    check("QUICK: second press sends one order", N06() == n + 1, N06() - n)
    # TOOL
    await q("""() => { const P = chVis()[0], n = P.t.length, e = P.c.at(-1); CHD[CH.sym] = [{ id: 'pz7', type: 'long', pts: [{ t: P.t[n - 5], p: e * 0.998 }, { t: P.t[n - 1], p: e * 0.988 }, { t: P.t[n - 1], p: e * 1.018 }], s: {} }]; chSaveDraw(); chDirty = true; }""")
    await wait("() => { const d = CHD[CH.sym][0]; return !!trPosSize(d, 0.5); }", 20)
    await q("() => trFromPos(CHD[CH.sym][0])"); await wait("() => document.getElementById('tpSize') && +document.getElementById('tpSize').value > 0", 15)
    n = N06(); await q("() => document.getElementById('tpGo').click()"); await asyncio.sleep(0.4)
    r = await q("() => [document.getElementById('tpGo').textContent, document.getElementById('tpWarn').textContent]")
    check("TOOL: first click sends nothing, the label asks, the warning says why", N06() == n and r[0] == "Buy anyway: 1 rule broken" and "Fed week until " in r[1], [N06() - n, r])
    await q("() => document.getElementById('tpGo').click()"); await asyncio.sleep(1.5)
    check("TOOL: second click sends one order", N06() == n + 1, N06() - n)
    # CLEAR
    await q("() => { window.sitWins = () => []; trPosClose(); }"); await j(TKT7)
    await wait("() => { const x = cttSym(TR.sym); return x && (CTT.spots[x.symbolId] || {}).bid > 0; }", 20); await asyncio.sleep(0.5)
    await j(FILL7); n = N06(); await pg.click("#trGo"); await asyncio.sleep(1.2)
    check("CLEAR: no window and confirm off, one click sends at once", N06() == n + 1, N06() - n)
    # CLOSE: closing is never held up
    await q("() => { window.sitWins = () => window.__fed(); }")
    await wait("() => CTT.positions.length > 0", 10); n = N11()
    await q("() => goPage('trade')"); await wait("() => !!document.querySelector('#trBook tr[data-ct] [data-a=\"close\"]')", 15)
    await q("() => document.querySelector('#trBook tr[data-ct] [data-a=\"close\"]').click()"); await asyncio.sleep(0.3)
    await q("() => document.querySelector('#trBook tr[data-ct] [data-a=\"close\"]').click()"); await asyncio.sleep(1)
    check("CLOSE: with the sit-out on, closing still goes through the book's own Sure? step only", N11() == n + 1, N11() - n)
    await j(RESTORE6)

# ---- part 8: the final review's fixes ----
FOCUS8 = STUB + """const g = MACRO.rows.find(r => r.name === 'Gold'); if (!g) return 'no gold row';
  window.__keep8 = { call: FC.call, day: FC.day }; const w = fcWeek(now);
  FC.call = { key: w.key, open: w.open, at: now, leader: 'metals', groups: [], top3: [{ sym: g.symbol, name: 'Gold', k: 'metals' }] };
  FC.day = { top: [{ sym: g.symbol, name: 'Gold', dir: 'up' }], since: { [g.symbol]: now - 3600e3 } };
  goPage('macroov'); await new Promise(r => setTimeout(r, 300));
  const read = () => { renderFocus(xRows()); const row = document.querySelector('#xFocus .fcrow'); if (!row) return null; const rk = row.querySelector('.rk').getBoundingClientRect(), sn = row.querySelector('.fcsince').getBoundingClientRect();
    return [row.children.length, Math.round(rk.height), !!row.querySelector('.tag.sit'), sn.left >= rk.right]; };
  window.sitWins = () => []; const off = read(); window.sitWins = () => window.__fed(); const on = read(); return [off, on];"""
OPPSET8 = """const keep = { at: MACRO.at, kl: window.klines }; window.klines = () => new Promise(() => {}); SIT.k = {}; MACRO.at = 0; lsSet(RISK_SEEN, {}); NC.length = 0; SIT.oppSeen = {};"""
OPPEND8 = """window.klines = keep.kl; MACRO.at = keep.at; SIT.k = {}; window.sitWins = window.__sw; SIT.wins = null;"""
SAME8 = STUB + OPPSET8 + """const wins = [mk('sit', 'cpi', 'USD', now + 2 * H, now - 3 * H, now + 10 * H, 'US CPI', 'CPI day'), mk('opp', 'fed', 'USD', now - 30 * H, now - 3 * H, now + 10 * H, 'Fed decision', 'after the Fed')];
  const lines = sitNow(now, wins).map(x => x.line); window.sitWins = () => wins; sitTick(); SIT.oppSeen['opp:fed:t'] = now - 4 * 60e3; sitTick();
  const out = [lines, NC.filter(n => n.title.startsWith('✅')).length, !!lsGet(RISK_SEEN, {})['opp:fed:t']]; """ + OPPEND8 + " return out;"
DIFF8 = STUB + OPPSET8 + """const wins = [mk('sit', 'nfp', 'USD', now + 2 * H, now - 3 * H, now + 10 * H, 'US NFP', 'NFP day'), mk('opp', 'ecb', 'EUR', now - 30 * H, now - 3 * H, now + 10 * H, 'ECB decision', 'after the ECB')];
  const lines = sitNow(now, wins).map(x => x.line); window.sitWins = () => wins; sitTick(); SIT.oppSeen['opp:ecb:t'] = now - 4 * 60e3; sitTick();
  const a = NC.filter(n => n.title.startsWith('✅')); const out = [lines, a.map(n => n.title), a.map(n => n.detail.slice(0, 40))]; """ + OPPEND8 + " return out;"
GATE8 = STUB + """const c = x => sitCcys({ sym: x, name: x }).slice().sort().join('+'), gate = sitGate('MX:XAU_USDT');
  const q = sitQuiet({ kind: 'Setups', sym: 'MX:XAU_USDT', title: 'x' }).title.slice(0, 8);
  const keep = { c: localStorage.getItem(MXT_KEY), p: MXT.positions }; lsSet(MXT_KEY, { key: 'k', secret: 's' }); MXT.positions = [{ positionId: 5, symbol: 'EUR_USDT', positionType: 1 }];
  window.sitWins = () => [mk('sit', 'ecb', 'EUR', now + 30 * H, now - 48 * H, now + 36 * H, 'ECB decision', 'ECB week')]; lsSet(RISK_SEEN, {}); NC.length = 0; sitTick();
  const pos = NC.filter(n => n.title.startsWith('🛡️')).length; if (keep.c == null) localStorage.removeItem(MXT_KEY); else localStorage.setItem(MXT_KEY, keep.c); MXT.positions = keep.p; window.sitWins = window.__sw; SIT.wins = null;
  return [gate && gate.ask, c('MX:XAU_USDT'), c('MX:NAS100_USDT'), c('XAUUSDT'), c('MX:EUR_USDT'), c('BTCUSDT'), c('MX:BTC_USDT'), q, pos];"""
BACK8 = STUB + """const D = (d, h, m = 0) => Date.UTC(2027, 0, d, h, m), s = { id: 'sit:cpi:x', kind: 'sit', ev: 'cpi', ccy: 'USD', at: D(13, 13, 30), start: D(13, 1), end: D(14, 1), opp: D(14, 1), from: D(13, 1), title: 'US CPI', label: 'CPI day' };
  const gold = { sym: 'CT:XAUUSD', name: 'Gold' }, n1 = D(13, 15), n2 = D(13, 17);
  const msg = n => sitFor(gold, n, [s]).msg, line = n => sitNow(n, [s])[0].line;
  lsSet(RISK_SEEN, {}); NC.length = 0; window.sitWins = () => [s]; sitTick(n2); const al = NC.filter(n => n.title.startsWith('🚫')).map(n => n.detail);
  window.sitWins = window.__sw; SIT.wins = null; lsSet(RISK_SEEN, {}); NC.length = 0;
  return [msg(n1).includes('back tomorrow from 9:00 AM'), msg(n2).includes('back today from 9:00 AM'), line(n1).includes('back tomorrow'), line(n2).includes('back today'), al.length === 1 && al[0].includes('back today from 9:00 AM'), msg(n2)];"""

async def part8(pg, q, wait):
    print("8) final review fixes")
    j = lambda js, _q=q: _q("() => { " + js + " }")
    ja = lambda js, _q=q: _q("async () => { " + js + " }")
    r = await ja(FOCUS8)
    ok = isinstance(r, list) and r[0] and r[1] and r[0][0] == r[1][0] == 4 and r[0][1] > 0 and r[1][1] <= r[0][1] + 2 and r[1][2] is True and r[1][3] is True
    check("Focus: a tag keeps the row at 4 cells, rank cell doesn't grow, 'since' stays right of it", ok, r)
    await j("if (window.__keep8) { FC.call = window.__keep8.call; FC.day = window.__keep8.day; } window.sitWins = window.__sw; SIT.wins = null; return 1;")
    r = await ja(SAME8); check("same currency: a live sit-out replaces the opportunity day (no line, no alert, not stamped)", isinstance(r, list) and r[1] == 0 and r[2] is False and all("Opportunity day" not in x for x in r[0]), r)
    r = await ja(DIFF8)
    check("other currency: the opportunity line and alert stay and name the exception", isinstance(r, list) and any("Opportunity day after the ECB: euro pairs are back, except against the dollar (US NFP day: sit out). Trade Asia to New York today." == x for x in r[0])
        and r[1] == ["✅ Opportunity day after the ECB: euro pairs are back, except against the dollar"] and r[2][0].startswith("US NFP day: dollar pairs sit out today. "), r)
    r = await ja(GATE8)
    check("MEXC and TradFi markets answer to their currencies; sitGate, sitQuiet and the position alert follow", r == ["Sit out: place anyway?", "USD", "USD", "USD", "EUR+USD", "USD", "USD", "Sit out ", 1], r)
    r = await ja(BACK8)
    check("back today after midnight, tomorrow before it (strip text, chip text, alert)", isinstance(r, list) and all(r[:5]), r)
    await j(RESTORE6)


PARTS = [part1, part2, part3, part4, part5, part6, part7, part8]
async def main():
    serve()
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); ctx = await b.new_context(viewport={"width": 1440, "height": 900}, color_scheme="dark")
        await setup(ctx); await setup_mexc(ctx)
        pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e) + " @ " + (e.stack or "")[:300]))
        await pg.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
        await pg.route_web_socket("wss://contract.mexc.com/edge", mx_ws_handler)
        await pg.route_web_socket(re.compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), ct_handler(OPTS))
        await pg.goto("http://localhost:8765/")
        await pg.evaluate("() => localStorage.setItem('finder-ctrader', JSON.stringify({ clientId: 'cid', clientSecret: 'sec', accessToken: 'tok' }))"); await pg.reload(); await ready(pg)   # gold and the indices come from the broker only
        await pg.evaluate("() => { window.sitWins = window.__sitReal; }")   # this suite is about the real windows: bring the real function back (mock.ready turns it off for the others)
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
