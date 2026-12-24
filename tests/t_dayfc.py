"""Day forecast: the core model on made-up candles with known answers, gauges and loading, the band on the chart, the panel and
Trading day section, the trade plan, take-profit, ticket and alerts, and the journal's exit line (index.html)."""
import asyncio, sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
F = []
def check(name, ok, detail=""):
    print(("   ok " if ok else "   FAIL ") + name + (" · " + str(detail) if detail else ""))
    if not ok: F.append(name)

# made-up candles in the page: a day = 24 hourly candles from session 8:00, built from a price path (25 points) or given bars
HELP = r"""() => {
  window.dfPath = (key, pts) => {                       // pts: [[hour, price], …] from hour 0 to 24, straight lines between
    const p = []; for (let h = 0; h <= 24; h++) { const j = pts.findIndex(x => x[0] >= h), b = pts[j], a = pts[Math.max(0, j - 1)];
      p.push(b[0] === h || j === 0 ? b[1] : a[1] + (b[1] - a[1]) * (h - a[0]) / (b[0] - a[0])); }
    return { key, bars: p.slice(0, 24).map((v, b) => [v, Math.max(v, p[b + 1]), Math.min(v, p[b + 1]), p[b + 1]]) };
  };
  window.dfRaw = (key, bars) => ({ key, bars });        // bars: [[o, h, l, c] × 24]
  window.dfK = days => { const K = { t: [], o: [], h: [], l: [], c: [], qv: [] };
    days.forEach(d => d.bars.forEach(([o, h, l, c], b) => { K.t.push(tdStart(d.key) + b * 3600e3); K.o.push(o); K.h.push(h); K.l.push(l); K.c.push(c); K.qv.push(1); }));
    return K; };
  window.dfWeekdays = (from, n) => { const out = []; for (let k = from; out.length < n; k++) if (!tdWeekend(k)) out.push(k); return out; };
  return true;
}"""

async def part1(q):
    print("1) the core model on made-up candles")
    await q(HELP)
    r = await q("() => [dfMk('CT:XAUUSD'), dfMk('USOIL'), dfMk('BTCUSDT'), dfMk('DOGEUSDT'), dfMk('CT:EURUSD'), dfMk('NAS100')]")
    check("DF_MK: gold, oil, bitcoin and forex have a forecast, other coins don't", r == ["Gold", "Oil", "BTC", None, "EURUSD", "NAS100"], r)
    # own move: 22 days whose closes alternate ±1% → σ of the 20 returns before day 21 ≈ 1%
    r = await q("""() => { const ks = dfWeekdays(hdKey(2026, 9, 1), 22); let c = 100;
      const days = ks.map((k, i) => { const o = c; c = i % 2 ? c * 1.01 : c / 1.01; return dfPath(k, [[0, o], [24, c]]); });
      const D = dfDaysOHLC(dfK(days)), a = dfMoveFor(D, 21, null), b = dfMoveFor(D, 20, null);
      return [D.length, a && a.src, a && +a.pct.toFixed(3), b]; }""")
    check("DF_OWN_MOVE: 21 closes give the 20-day σ (about 1%), 20 give none", r[0] == 22 and r[1] == "own" and 0.9 <= r[2] <= 1.1 and r[3] is None, r)
    r = await q("""() => { const ks = dfWeekdays(hdKey(2026, 9, 1), 3), D = dfDaysOHLC(dfK(ks.map(k => dfPath(k, [[0, 100], [24, 100]])))), K = D[2].key;
      const a = dfMoveFor(D, 2, [{ day: K - 3, v: 40 }, { day: K - 1, v: 16 }]), b = dfMoveFor(D, 2, [{ day: K - 1, v: 16 }, { day: K, v: 32 }]);
      return [a.src, a.pct, a.g, b.pct]; }""")
    check("DF_GAUGE_MOVE: the gauge ÷ 16 from before today's open; today's own close isn't used", r == ["gauge", 1, 16, 1], r)
    r = await q("() => Object.fromEntries(dfLevels(100, 2).map(l => [l.id, l.p]))")
    check("DF_LEVELS: open ± halfway, edge, stretch", r == {"s+": 103, "e+": 102, "h+": 101, "o": 100, "h-": 99, "e-": 98, "s-": 97}, r)
    # the test: a gauge of 16 (1%) on an open of 100 → M = 1, edges 101 / 99, halfway 100.5 / 99.5
    r = await q("""() => { const ks = dfWeekdays(hdKey(2026, 9, 1), 3), g = [{ day: ks[0] - 1, v: 16 }];
      const days = [dfPath(ks[0], [[0, 100], [12, 100.4], [24, 100.2]]),                       // inside all day
        dfPath(ks[1], [[0, 100], [5, 101.05], [10, 100.4], [24, 100.3]]),                       // touched the top edge, came back to halfway, closed inside
        dfPath(ks[2], [[0, 100], [6, 101.1], [24, 101.3]])];                                     // touched and closed beyond
      return dfTest(dfDaysOHLC(dfK(days)), g, 3); }""")
    ok = r["n"] == 3 and r["insidePct"] == 67 and r["touchPct"] == 67 and r["backPct"] == 50 and r["beyondPct"] == 50 and r["reach"]["e+"] == 67 and r["reach"]["h+"] == 67 and r["reach"]["s+"] == 0
    check("DF_TEST: inside, touched and back, closed beyond", ok, r)
    r = await q("""() => { const k = dfWeekdays(hdKey(2026, 9, 1), 1)[0], bars = Array(24).fill(0).map(() => [100, 100.2, 99.9, 100.1]);
      bars[5] = [100.1, 101.1, 100.3, 100.7]; for (let b = 6; b < 24; b++) bars[b] = [100.7, 100.9, 100.6, 100.7];
      return dfTest(dfDaysOHLC(dfK([dfRaw(k, bars)])), [{ day: k - 1, v: 16 }], 1); }""")
    check("DF_TEST_SAME_HOUR: an hour that touches the edge and halfway counts as touched, not back", r["touchPct"] == 100 and r["backPct"] == 0, r)
    r = await q("""() => [dfTrust({ n: 100, insidePct: 70, backPct: 50 }), dfTrust({ n: 300, insidePct: 70, backPct: 45 }), dfTrust({ n: 300, insidePct: 85, backPct: 20 }),
      dfTrust({ n: 300, insidePct: 40, backPct: 60 }), dfTrust({ n: 300, insidePct: 95, backPct: 60 })]""")
    check("DF_TRUST: the cut-offs", r == ["Not tested yet", "Holds up well", "Mixed", "Not reliable here", "Not reliable here"], r)
    r = await q("""() => [hdKey(2026, 7, 15), hdKey(2026, 12, 15)].map(k => { const t = dfTill({ bins: Array(24).fill(1), day: 24 }, k, { range: 12 });
      return [(t.at80 - tdStart(k)) / 3600e3, t.used, t.sess.find(s => s.name === 'Asia').w, t.sess.find(s => s.name === 'London').w, new Date(t.at80 + 8 * 3600e3).getUTCHours()]; })""")
    check("DF_TILL_DST: 80% of a flat day is done 19.2 h after the Asia open, one hour later in PHT in winter", r[0][:4] == [19.2, 0.5, 17, 25] and r[1][:4] == [19.2, 0.5, 17, 25] and r[1][4] == (r[0][4] + 1) % 24, r)
    r = await q("""() => { const lv = dfLevels(100, 2), t = { reach: { 'h+': 48, 'e+': 31, 's+': 9, 'h-': 47, 'e-': 30, 's-': 8 }, backPct: 55, beyondPct: 35 };
      const a = dfPlan(lv, 'buy', 100, 99, 99.5, t), b = dfPlan(lv, 'buy', 100, 99, 101.5, t), c = dfPlan(lv, 'sell', 100, 101, 100.2, t), d = dfPlan(lv, 'buy', 100, null, 99.5, t);
      return [a.map(s => [s.p, s.r]), b.map(s => s.p), c.map(s => [s.p, s.r]), d.map(s => s.r)]; }""")
    check("DF_PLAN: halfway, edge, runner; past halfway it starts at the edge; shorts mirror; no stop, no R", r == [[[101, 1], [102, 2], [102, None]], [102, 103, 103], [[99, 1], [98, 2], [98, None]], [None, None, None]], r)
    r = await q("() => [dfExitWhere(100, 2, 'buy', 100.5), dfExitWhere(100, 2, 'buy', 101.5), dfExitWhere(100, 2, 'buy', 102.4), dfExitWhere(100, 2, 'buy', 103.2), dfExitWhere(100, 2, 'sell', 97.6)]")
    check("DF_EXIT: where an exit landed against the day's band", r == ["before halfway", "between halfway and the edge", "past the edge", "past the stretch", "past the edge"], r)
    r = await q("""() => { const ks = dfWeekdays(hdKey(2026, 9, 1), 30); let c = 100;
      const days = ks.map((k, i) => { const o = c; c = i % 2 ? c * 1.004 : c / 1.004; return dfPath(k, [[0, o], [24, c]]); });
      const K = dfK(days), key = ks.at(-1), D = tdDays(K), prof = tdProfile(D, null, key, 20), x = dfCalc('EURUSD', K, null, key, tdStart(key) + 5 * 3600e3, prof, null);
      const w = dfCalc('EURUSD', K, null, hdKey(2026, 10, 10), tdStart(hdKey(2026, 10, 10)), prof, null);
      return [x.err, x.src, x.lv.length, x.o === days.at(-1).bars[0][0], x.test.n, typeof x.trust, w.err]; }""")
    check("DF_CALC: one market's day from its candles; a weekend day is closed", r[0] is None and r[1] == "own" and r[2] == 7 and r[3] and r[4] == 8 and r[5] == "string" and r[6] == "closed", r)

# a market's forecast from made-up days around a price: 200 weekdays up to today, closes ±0.4%, each day up 0.3% by midday
FAKE = r"""([sym, mk, base]) => { const key = tdKey(Date.now()), ks = []; for (let k = key; ks.length < 200; k--) if (!tdWeekend(k)) ks.unshift(k);
  let c = base; const days = ks.map((k, i) => { const o = c; c = o * (i % 2 ? 1.004 : 1 / 1.004); return dfPath(k, [[0, o], [12, o * 1.003], [24, c]]); });
  const r = dfStore(sym, mk, dfK(days), null, null, key); dfViews(); return r; }"""
WEEKEND = "() => tdWeekend(tdKey(Date.now()))"

async def part2(pg, q):
    print("2) gauges and loading")
    await pg.wait_for_function("() => typeof CT !== 'undefined' && CT.state === 'ready'", timeout=30000)
    FUND_SRV["key"] = True
    r = await q("() => dfLoad('CT:XAUUSD', true).then(r => r && [r.err, r.src, r.gName, r.lv.length, r.test && r.test.n > 0, r.g], e => 'err ' + e.message)")
    if await q(WEEKEND): check("DF_LOAD (a weekend: the market is closed)", r and r[0] == "closed", r)
    else: check("DF_LOAD: Gold's band from GVZ, 7 levels, tested on its history", r and r[0] is None and r[1] == "gauge" and r[2] == "GVZ" and r[3] == 7 and r[4], r)
    FUND_SRV["key"] = False
    r = await q("""async () => { await scTx('kl', 'readwrite', st => st.delete('df|GVZCLS')); DF.g = {}; const r = await dfLoad('CT:XAUUSD', true);
      return [r && r.err, r && r.src, /No GVZ value to use today/.test(dfCardHTML(r))]; }""")
    if not await q(WEEKEND): check("DF_FALLBACK: without the gauge Gold uses its own last 20 days and says so", r == [None, "own", True], r)
    FUND_SRV["key"] = True
    r = await q("() => tdLoad(true).then(T => T.markets.filter(m => m.sym && !m.err).map(m => [m.mk, !!DF.by[m.mk]]))")
    check("DF_TD: Trading day's load gives every market with candles its forecast", r and all(x[1] for x in r), r)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    srv, api = open(os.path.join(root, "server.py")).read(), open(os.path.join(root, "api", "fred.js")).read()
    check("DF_FRED_ALLOW: the Nasdaq gauge is allowed by both relays", '"VXNCLS"' in srv and '"VXNCLS"' in api)

async def chart(q, sym="CT:XAUUSD"):
    await q(f"() => {{ goPage('charts'); chSetSym('{sym}', true); }}")
    for _ in range(60):
        if await q(f"() => typeof chBuilt !== 'undefined' && chBuilt && chActP() && chActP().sym === '{sym}' && chActP().t.length > 50"): break
        await asyncio.sleep(0.25)
    await q("() => dkSetTf('15m')"); await asyncio.sleep(1)

async def paint(q):
    await q("() => { chDirty = true; }"); await asyncio.sleep(0.4)

async def part3(pg, q):
    print("3) the band on the chart")
    if await q(WEEKEND): print("   (a weekend: no band today, skipped)"); return
    await q(HELP); await chart(q)
    await q("() => dfCfgSet({ on: true })")
    await q(f"() => ({FAKE})(['CT:XAUUSD', 'Gold', chActP().c.at(-1)])")
    await q("() => { DF.by.Gold.trust = 'Mixed'; }"); await paint(q)         # made-up days always stay inside the band (too wide to trust); drawing is what's tested here
    r = await q("() => { const P = chActP(); return [P.dfDrawn, chX(P, P.t.at(-1))]; }")
    check("DF_BAND_DRAWN: 7 lines and the band from Now to the right", r[0] and r[0]["lines"] == 7 and r[0]["shade"] and abs(r[0]["x0"] - r[1]) < 1, r)
    await pg.click("#chFc"); await paint(q)
    r = await q("() => [dfCfg().on, chActP().dfDrawn, document.getElementById('chFc').textContent]")
    check("DF_SWITCH: the Forecast switch hides lines, band and labels", r[0] is False and r[1] is None and r[2] == "Forecast off", r)
    await pg.click("#chFc"); await q("() => dkSetTf('4h')"); await asyncio.sleep(1); await paint(q)
    check("DF_TF4H: no band on a 4-hour chart", await q("() => chActP().tf === '4h' && chActP().dfDrawn === null"))
    await q("() => dkSetTf('15m')"); await asyncio.sleep(1); await q("() => { DF.by.Gold.trust = 'Not reliable here'; }"); await paint(q)
    check("DF_UNRELIABLE: a band that didn't hold up isn't drawn", await q("() => chActP().dfDrawn === null"))
    await q("() => { DF.by.Gold.trust = 'Mixed'; }")

async def part4(pg, q):
    print("4) the Desk panel and Trading day")
    if await q(WEEKEND): print("   (a weekend: skipped)"); return
    await q(HELP); await chart(q)
    await q(f"() => ({FAKE})(['CT:XAUUSD', 'Gold', chActP().c.at(-1)])")
    await q("() => dkOpen('fc')"); await asyncio.sleep(0.5)
    t = await q("() => (document.getElementById('chWL') || {}).innerText || ''")
    check("DF_PANEL: levels, how it held up, till when and the day used so far", all(s in t for s in ["Today's levels", "How it held up", "Till when", "Day's move used so far", "No GVZ value to use today"]), t[:400])
    check("DF_NO_TRADE: with no position the card says so", "No open trade on" in t)
    FUND_SRV["key"] = True; await q("() => tdLoad(true)"); await q("() => goPage('tday')"); await asyncio.sleep(0.5)
    r = await q("() => { const s = document.getElementById('dfSec'); return s ? [s.querySelectorAll('.dfrow').length, dfTdMarkets().length, dfTdMarkets().filter(m => m.mk !== 'BTC').length === (TD.markets || []).filter(m => m.sym && dfMk(m.sym)).length] : null; }")
    check("DF_TD_SECTION: a row per Trading day market (plus Bitcoin when it's on the watchlist)", r and r[0] == r[1] and r[0] > 0 and r[2], r)
    await q("() => { const b = document.querySelector('#dfSec .dfrow[data-mk=\"Gold\"]') || document.querySelector('#dfSec .dfrow'); b.click(); }"); await asyncio.sleep(0.4)
    t = await q("() => (document.getElementById('dfSel') || {}).innerText || ''")
    check("DF_TD_CARD: clicking a market shows its card", "Today's levels" in t or "No forecast for" in t or "closed today" in t, t[:200])

STUB = r"""([o, M, price]) => {                         // a long on Gold from the day open, 1R = the move; nothing leaves the page
  window.__calls = []; CTT.state = 'ready'; CTT.acct = { ctidTraderAccountId: 9 };
  CTT.positions = [{ positionId: 77, price: o, stopLoss: o - M, tradeData: { symbolId: 41, tradeSide: 1, volume: 100 } }];
  window.cttSym = () => ({ symbolId: 41, symbolName: 'XAUUSD' }); CTT.specs = CTT.specs || {}; CTT.specs[41] = { digits: 2 }; window.__px = price;
  window.trLivePrice = () => ({ bid: window.__px, ask: window.__px }); window.cttReq = (t, p) => { if ([2106, 2108, 2110, 2111].includes(t)) window.__calls.push([t, p]); return Promise.resolve({}); }; window.cttRefresh = async () => {};
  return true; }"""

async def part5(pg, q):
    print("5) the trade plan, take-profit, ticket and alerts")
    if await q(WEEKEND): print("   (a weekend: skipped)"); return
    await q(HELP); await chart(q)
    r = await q(f"() => ({FAKE})(['CT:XAUUSD', 'Gold', chActP().c.at(-1)])")
    o, M = r["o"], r["M"]
    await q(f"() => ({STUB})([{o}, {M}, {o}])"); await q("() => dkOpen('fc')"); await asyncio.sleep(0.4)
    t = await q("() => document.getElementById('chWL').innerText")
    check("DF_PLAN_SHOWN: halfway, edge and runner with R", "Take some off near the halfway line" in t and "(+0.5R)" in t and "Most of the rest near the edge" in t and "(+1R)" in t and "runner" in t, t[t.find("With your trade"):][:300])
    pg.once("dialog", lambda d: asyncio.ensure_future(d.dismiss()))
    await q("() => document.querySelector('#chWL [data-dftp]').click()"); await asyncio.sleep(0.4)
    n0 = await q("() => window.__calls.length")
    pg.once("dialog", lambda d: asyncio.ensure_future(d.accept()))
    await q("() => document.querySelector('#chWL [data-dftp]').click()"); await asyncio.sleep(0.6)
    r = await q("() => window.__calls")
    half = round(o + M / 2, 2)
    check("DF_SET_TP: one amend to the halfway line after you say yes, nothing when you say no", n0 == 0 and len(r) == 1 and r[0][0] == 2110 and r[0][1]["takeProfit"] == half and r[0][1]["positionId"] == 77, [n0, r, half])
    await q("() => { TR.sym = 'CT:XAUUSD'; TR.side = 'buy'; dfTicket(); }")
    t = await q("() => { const e = document.getElementById('trDf'); return e && !e.hidden ? e.innerText : null; }")
    await q("() => { document.getElementById('trTP').value = ''; document.querySelector('#trDf [data-dffill=\"e+\"]').click(); }")
    r = await q("() => [document.getElementById('trTP').value, window.__calls.length]")
    check("DF_TICKET: the ticket shows halfway and edge; a click fills the take-profit, nothing is sent", t and "halfway" in t and "edge" in t and float(r[0]) == round(o + M, 2) and r[1] == 1, [t, r, round(o + M, 2)])
    await q("() => { NC.splice(0); dfAlertSet(DF.by.Gold, true); }")
    await q(f"() => {{ window.__px = {o - 1.05 * M}; dfTick(); }}"); n1 = await q("() => NC.filter(n => n.kind === 'Forecast').length")
    await q("() => dfTick()"); n2 = await q("() => NC.filter(n => n.kind === 'Forecast').length")
    await q(f"() => {{ dfAlertSet(DF.by.Gold, false); window.__px = {o - 1.6 * M}; dfTick(); }}"); n3 = await q("() => NC.filter(n => n.kind === 'Forecast').length")
    titles = await q("() => NC.filter(n => n.kind === 'Forecast').map(n => n.title)")
    check("DF_ALERT_ONCE: halfway and edge below ring once each; nothing with the alert off", [n1, n2, n3] == [2, 2, 2] and all(x.startswith("Gold reached the") for x in titles), [n1, n2, n3, titles])
    check("DF_KIND: Forecast is a bell kind with its own settings", await q("() => NC_KINDS.includes('Forecast') && NC_TYPES.some(t => t[0] === 'Forecast') && NC_NOPHONE.includes('Forecast')"))

async def part6(pg, q):
    print("6) the journal's exit line")
    await q(HELP); FUND_SRV["key"] = False
    await q("async () => { await scTx('kl', 'readwrite', st => st.delete('df|GVZCLS')); DF.g = {}; }")
    r = await q(r"""async () => { const key = tdKey(Date.now()) - 7, ks = []; for (let k = key; ks.length < 60; k--) if (!tdWeekend(k)) ks.unshift(k);
      let c = 2400; const days = ks.map((k, i) => { const o = c; c = o * (i % 2 ? 1.004 : 1 / 1.004); return dfPath(k, [[0, o], [24, c]]); });
      window.tdHist = async () => dfK(days);
      const D = dfDaysOHLC(dfK(days)), i = D.length - 1, mv = dfMoveFor(D, i, null), M = D[i].o * mv.pct / 100;
      const t = { sym: 'CT:XAUUSD', name: 'Gold', dir: 'buy', entry: D[i].o, exit: D[i].o + 1.2 * M, opened: tdStart(D[i].key) + 3600e3, closed: tdStart(D[i].key) + 5 * 3600e3, net: 50, best: D[i].o + 1.3 * M, worst: D[i].o, kept: 0.9 };
      const w = await dfBandFor(t); JN.trades.dfx = t; const el = document.createElement('div'); document.body.appendChild(el); renderJnTrade('dfx', el);
      for (let n = 0; n < 40 && !/Exit vs the day's band/.test(el.innerText); n++) await new Promise(r => setTimeout(r, 100));
      const s = (el.innerText.match(/Exit vs the day's band[^\n]*/) || [""])[0]; el.remove(); return [w, s]; }""")
    check("DF_JOURNAL: the trade page says where the exit landed against that day's band", r[0] == "past the edge" and r[1] == "Exit vs the day's band: past the edge", r)

async def part7(pg, q):
    print("7) review fixes")
    await q(HELP); FUND_SRV["key"] = False
    # the journal stores the broker's bare name (XAUUSD): the band must come from cTrader's CT:XAUUSD
    r = await q(r"""async () => { await scTx('kl', 'readwrite', st => st.delete('df|GVZCLS')); DF.g = {};
      const key = tdKey(Date.now()) - 7, ks = []; for (let k = key; ks.length < 60; k--) if (!tdWeekend(k)) ks.unshift(k);
      let c = 2400; const days = ks.map((k, i) => { const o = c; c = o * (i % 2 ? 1.004 : 1 / 1.004); return dfPath(k, [[0, o], [24, c]]); });
      const asked = []; window.tdHist = async s => { asked.push(s); return s === 'CT:XAUUSD' ? dfK(days) : null; };
      const D = dfDaysOHLC(dfK(days)), i = D.length - 1, mv = dfMoveFor(D, i, null), M = D[i].o * mv.pct / 100;
      const t = { sym: 'XAUUSD', venue: 'ct', dir: 'buy', entry: D[i].o, exit: D[i].o + 1.2 * M, opened: tdStart(D[i].key) + 3600e3, closed: tdStart(D[i].key) + 5 * 3600e3 };
      const w = await dfBandFor(t).catch(e => 'threw ' + e.message); return [w, asked]; }""")
    check("RV_JOURNAL_BARE: a cTrader trade saved as XAUUSD gets its band from CT:XAUUSD", r == ["past the edge", ["CT:XAUUSD"]], r)
    r = await q("() => [dfMk('CT:XTIUSD'), dfMk('CT:XBRUSD'), dfMk('CT:SpotBrent'), dfMk('BTCUSDT'), dfMk('CT:BTCUSD'), dfMk('BTCDOMUSDT'), DF_GAUGE.Brent]")
    check("RV_OIL_SPLIT: Brent is its own market, Bitcoin dominance isn't Bitcoin", r == ["Oil", "Brent", "Brent", "BTC", "BTC", None, "OVXCLS"], r)
    if await q(WEEKEND): print("   (a weekend: the chart checks are skipped)"); return
    await chart(q); await q("() => dfCfgSet({ on: true })")
    await q(f"() => ({FAKE})(['CT:XAUUSD', 'Gold', chActP().c.at(-1)])")
    await q("() => { DF.by.Gold.trust = 'Mixed'; DF.by.Gold.sym = 'XAUUSD.other'; DF.tried = {}; DF.p = {}; window.__dfLoads = []; window.__dfLoad0 = window.__dfLoad0 || dfLoad; window.dfLoad = async s => { window.__dfLoads.push(s); return null; }; }")
    await paint(q)
    r = await q("() => [chActP().dfDrawn, window.__dfLoads]")
    check("RV_OTHER_SOURCE: a forecast made for another symbol isn't drawn; this chart's own is asked for", r[0] is None and r[1] == ["CT:XAUUSD"], r)
    await q("() => { DF.by.Gold.sym = 'CT:XAUUSD'; DF.by.Gold.at = Date.now() - 16 * 60e3; DF.tried = {}; window.__dfLoads = []; }"); await paint(q)
    r = await q("() => [!!chActP().dfDrawn, window.__dfLoads]")
    check("RV_REFRESH: a forecast older than 15 minutes is still drawn and is reloaded", r == [True, ["CT:XAUUSD"]], r)
    await q("() => { DF.tried = {}; window.__dfLoads = []; dfCfgSet({ alert: {} }); dfAlertSet(DF.by.Gold, true); DF.by = {}; dfTick(); }")
    r = await q("() => [dfCfg().alert.Gold, window.__dfLoads]")
    check("RV_TICK_RELOAD: after a reload an alert market with no forecast yet is loaded", r == ["CT:XAUUSD", ["CT:XAUUSD"]], r)
    await q("() => { window.dfLoad = window.__dfLoad0; dfCfgSet({ alert: {} }); }")
    FUND_SRV["key"] = False
    r = await q("async () => { await scTx('kl', 'readwrite', st => st.delete('df|VIXCLS')); DF.g = {}; return Promise.all([dfGauge('VIXCLS'), dfGauge('VIXCLS')]).then(v => v, e => 'threw'); }")
    check("RV_GAUGE_SHARED: when the gauge fails, a second market asking at the same time gets nothing (and falls back), not an error", r == [None, None], r)
    r = await q("""() => { let n = 0; const f = window.dfChip; window.dfChip = () => { n++; }; const P = chActP(), g = document.createElement('canvas').getContext('2d');
      const Q = Object.assign(Object.create(Object.getPrototypeOf(P)), P, { psym: 'CT:EURUSD' });
      for (let i = 0; i < 6; i++) dfChartPaint(i % 2 ? Q : P, g, 800, 400); window.dfChip = f; return n; }""")
    check("RV_CHIP_ONCE: two panes with different markets don't rewrite the Forecast switch on every paint", r == 0, r)

async def part8(pg, q):
    print("8) leftovers: Bitcoin on weekends, one gauge reading a day, replay, trailing stops, the gauge's date")
    await q(HELP)
    r = await q(r"""() => { const sat = (() => { let k = tdKey(Date.now()) - 7; while (new Date(k * 864e5).getUTCDay() !== 6) k--; return k; })();
      const ks = []; for (let k = sat - 40; k <= sat; k++) ks.push(k);                     // every day, weekends too (Bitcoin trades them)
      let c = 100; const days = ks.map((k, i) => { const o = c; c = o * (i % 2 ? 1.004 : 1 / 1.004); return dfPath(k, [[0, o], [24, c]]); });
      const K = dfK(days), b = dfCalc('BTC', K, null, sat, tdStart(sat) + 5 * 3600e3, null, null), g = dfCalc('Gold', K, null, sat, tdStart(sat) + 5 * 3600e3, null, null);
      return [b.err, b.src, b.lv.length, b.o === days.at(-1).bars[0][0], g.err]; }""")
    check("DF_BTC_WEEKEND: Bitcoin has a forecast on a Saturday; Gold is closed", r == [None, "own", 7, True, "closed"], r)
    r = await q(r"""() => { const key = tdKey(Date.now()), ks = []; for (let k = key; ks.length < 60; k--) if (!tdWeekend(k)) ks.unshift(k);
      let c = 2400; const days = ks.map((k, i) => { const o = c; c = o * (i % 2 ? 1.004 : 1 / 1.004); return dfPath(k, [[0, o], [24, c]]); });
      const K = dfK(days), g1 = ks.map(k => ({ day: k - 2, v: 20 })), g2 = [...g1, { day: key - 1, v: 32 }];
      dfCfgSet({ pick: {} }); delete DF.by.Gold;
      const a = dfStore('CT:XAUUSD', 'Gold', K, g1, null, key), b = dfStore('CT:XAUUSD', 'Gold', K, g2, null, key);
      delete DF.by.Gold; const c2 = dfStore('CT:XAUUSD', 'Gold', K, g2, null, key);                 // a page reload: the day's pick is remembered
      dfCfgSet({ pick: {} }); const d = dfStore('CT:XAUUSD', 'Gold', K, g2, null, key);              // a new day (no pick yet) takes the newest
      return [a.g, b.g, c2.g, d.g, a.gDay === key - 2]; }""")
    check("DF_GAUGE_ONCE: the gauge reading is picked once a day, so the levels don't move when last night's close arrives late", r == [20, 20, 20, 32, True], r)
    r = await q(r"""() => { const key = tdKey(Date.now()), r = { mk: 'Gold', name: 'Gold', key, o: 2400, M: 24, pct: 1, src: 'gauge', g: 16, gId: 'GVZCLS', gName: 'GVZ', lv: dfLevels(2400, 24), test: null, trust: 'Mixed', till: null, today: null };
      const a = dfCardHTML({ ...r, gDay: key - 1 }), b = dfCardHTML({ ...r, gDay: key - 4 });
      return [/last night/.test(a), /last night/.test(b), /close on /.test(b)]; }""")
    check("DF_GAUGE_DATE: an older gauge close is named by its day, not 'last night'", r == [True, False, True], r)
    if await q(WEEKEND): print("   (a weekend: the chart and trade checks are skipped)"); return
    await chart(q); await q("() => dfCfgSet({ on: true, pick: {} })")
    r = await q(f"() => ({FAKE})(['CT:XAUUSD', 'Gold', chActP().c.at(-1)])")
    o, M = r["o"], r["M"]
    await q("() => { DF.by.Gold.trust = 'Mixed'; RP.on = true; }"); await paint(q)
    r = await q("() => { const d = chActP().dfDrawn; RP.on = false; return d; }")
    check("DF_REPLAY: no band while bar replay is on", r is None, r)
    await q(f"() => ({STUB})([{o}, {M}, {o}])")
    await q("() => { CTT.positions[0].trailingStopLoss = true; dfViews(); dkOpen('fc'); }"); await asyncio.sleep(0.4)
    pg.once("dialog", lambda d: asyncio.ensure_future(d.accept()))
    await q("() => document.querySelector('#chWL [data-dftp]').click()"); await asyncio.sleep(0.6)
    r = await q("() => window.__calls")
    check("DF_TRAIL: setting the take-profit keeps a trailing stop trailing", len(r) == 1 and r[0][1].get("trailingStopLoss") is True and "stopLoss" in r[0][1], r)
    r = await q("() => { const f = window.chWLItems; window.chWLItems = () => [{ sym: 'BTCUSDT' }, { sym: 'ETHUSDT' }]; const h = dfMarketsHTML(); window.chWLItems = () => [{ sym: 'ETHUSDT' }]; const h2 = dfMarketsHTML(); window.chWLItems = f; return [/data-mk=\"BTC\"/.test(h), /data-mk=\"BTC\"/.test(h2)]; }")
    check("DF_BTC_TD: Bitcoin joins the Trading day table when it's on your watchlist", r == [True, False], r)
    FUND_SRV["key"] = True; await q("() => tdLoad(true)"); await q("() => { window.__had = CHW.slice(); CHW.push('BTCUSDT'); goPage('tday'); }"); await asyncio.sleep(0.5)
    await q("() => { const b = document.querySelector('#dfSec .dfrow[data-mk=\"BTC\"]'); b && b.click(); }"); await asyncio.sleep(0.4)
    r = await q("() => { const s = document.getElementById('dfSel'); const t = s ? s.querySelector('h4').textContent : null; CHW.splice(0, CHW.length, ...window.__had); return [TD_SEL, t]; }")
    check("DF_BTC_TD_PICK: clicking Bitcoin there shows its card", r == ["BTC", "Bitcoin"], r)

async def part9(pg, q):
    print("9) the day's first 15 minutes: no closed candle yet")
    await q(HELP)
    if await q(WEEKEND): check("DF_FIRST15 (a weekend: skipped)", True); return
    r = await q(r"""async () => { const key = tdKey(Date.now()), ks = []; for (let k = key - 1; ks.length < 200; k--) if (!tdWeekend(k)) ks.unshift(k);
      let c = 4300; const days = ks.map((k, i) => { const o = c; c = o * (i % 2 ? 1.004 : 1 / 1.004); return dfPath(k, [[0, o], [12, o * 1.003], [24, c]]); });
      const K = dfK(days), open = +(c * 1.001).toFixed(2), t0 = tdStart(key);           // history ends yesterday; today has only its forming candle
      const th = window.tdHist, kl = window.klines, ck = window.ctKlines, asked = [];
      window.tdHist = async () => K; window.klines = async () => K;
      window.ctKlines = async (sym, tf, n, keep) => { asked.push([tf, !!keep]); return keep ? { t: [t0 - 900e3, t0], o: [c, open], h: [c, open + 1], l: [c, open - 1], c: [c, open + 0.5], qv: [1, 1] } : K; };
      try { const r = await dfLoad('CT:XAUUSD', true); return [r && r.err, r && r.o, open, r && r.lv.length, asked]; }
      finally { window.tdHist = th; window.klines = kl; window.ctKlines = ck; delete DF.by.Gold; } }""")
    check("DF_FIRST15: in the first 15 minutes the band starts from the forming candle's open (7 levels), not 'No candles for today yet'", r[0] is None and r[1] == r[2] and r[3] == 7 and ["15m", True] in r[4], r)

PARTS = {"part1": part1, "part2": part2, "part3": part3, "part4": part4, "part5": part5, "part6": part6, "part7": part7, "part8": part8, "part9": part9}
async def main():
    serve()
    want = [a for a in sys.argv[1:] if a in PARTS] or list(PARTS)
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); ctx = await b.new_context(viewport={"width": 1400, "height": 950}, color_scheme="dark")
        await setup(ctx); await setup_mexc(ctx); await setup_extra(ctx); await setup_fund(ctx)
        pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
        await pg.route_web_socket(re.compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), ct_handler({"secret": "sec", "token": "tok", "live": True}))
        await pg.goto("http://localhost:8765/"); await pg.evaluate("() => { localStorage.clear(); localStorage.setItem('finder-ctrader', JSON.stringify({ clientId: 'cid', clientSecret: 'sec', accessToken: 'tok' })); }"); await pg.reload(); await ready(pg)
        q = lambda js: pg.evaluate(js)
        for name in want:
            try: await PARTS[name](q) if name == "part1" else await PARTS[name](pg, q)
            except Exception as e: check(name + " ran without a crash", False, str(e)[:300])
        print("errors:", F + errs[:4] or "none")
        await b.close()
if __name__ == "__main__": asyncio.run(main())
