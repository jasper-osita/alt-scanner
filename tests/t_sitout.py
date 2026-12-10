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
