"""cTrader only: forex, metals, indices, the VIX and bonds come from the broker; the exchanges carry crypto only.
part1: no exchange TradFi, boards from the broker, VIX in Event risk, bonds board."""
import asyncio, sys, re
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
OPTS = {"secret": "sec", "token": "tok", "live": True}
TF_BIN = ("XAUUSDT", "QQQUSDT", "SPYUSDT", "CLUSDT", "UVXYUSDT")
TF_MX = ("XAU_USDT", "NAS100_USDT", "EUR_USDT", "STOCK")
F = []
def check(name, ok, info=""):
    print(("ok   " if ok else "FAIL ") + name, info if not ok else "")
    if not ok: F.append(name)
async def open_app(ctx, opts=OPTS, ct=True):
    pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    reqs = []; pg.on("request", lambda r: reqs.append(r.url))
    def bin_ws(ws): ws.on_message(lambda m: reqs.append("ws:" + str(m)))      # what the page subscribes to on the exchange's live stream
    await pg.route_web_socket("wss://fstream.binance.com/stream", bin_ws)
    await pg.route_web_socket("wss://contract.mexc.com/edge", mx_ws_handler)
    await pg.route_web_socket(re.compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), ct_handler(opts))
    await pg.goto("http://localhost:8765/")
    await pg.evaluate("(ct) => { localStorage.clear(); if (ct) localStorage.setItem('finder-ctrader', JSON.stringify({ clientId: 'cid', clientSecret: 'sec', accessToken: 'tok' })); }", ct)
    await pg.reload(); await ready(pg)
    return pg, errs, reqs
async def wait(pg, js, secs=120):
    for _ in range(secs * 2):
        if await pg.evaluate(js): return True
        await asyncio.sleep(0.5)
    return False
async def macro_fresh(pg):
    await pg.evaluate("() => macroScan(true)"); await asyncio.sleep(0.3)
    return await wait(pg, "() => !MACRO.running && MACRO.at")

async def part1(b):
    ctx = await b.new_context(viewport={"width": 1600, "height": 950}, color_scheme="dark"); await setup(ctx); await setup_mexc(ctx)
    pg, errs, reqs = await open_app(ctx)
    q = lambda js: pg.evaluate(js)
    for ex in ["binance", "bybit", "mexc"]:
        await q(f"() => {{ const s = document.getElementById('exF'); s.value = '{ex}'; s.dispatchEvent(new Event('change')); goPage('overview'); }}"); await asyncio.sleep(2)
        await q("() => goPage('macroov')"); await macro_fresh(pg)
    bad = [u for u in reqs if ("binance" in u and any(s in u for s in TF_BIN)) or ("mexc" in u and any(s in u for s in TF_MX))]
    check("NO_TRADFI_REQ", not bad, bad[:4])
    rows = await q("() => MACRO.rows.map(r => [r.name, !!r.ct, r.group])")
    check("MACRO_CT_ONLY", len(rows) > 20 and all(r[1] for r in rows), [r for r in rows if not r[1]][:4] or len(rows))
    await q("() => goPage('macro')"); await asyncio.sleep(1)
    bonds = await q("() => { const h = [...document.querySelectorAll('#macroBody .board-head h2')].find(h => /^Bonds/.test(h.innerText)); return h ? [...h.closest('.board').querySelectorAll('.row .mname')].map(e => e.textContent) : null; }")
    check("BOND_ROWS", bonds is not None and sorted(bonds) == sorted(["US 2Y T-Note", "US 5Y T-Note", "US 10Y T-Note", "US 30Y T-Bond", "Euro Bund", "UK Gilt"]), bonds)
    # the picker: metals and indices from the broker only
    await q("() => goPage('charts')"); await asyncio.sleep(2)
    cats = await q("() => ['metals', 'indices'].map(c => chCatList(c))")
    check("PICKER_CT_ONLY", all(len(L) > 0 and all(s.startswith("CT:") for s in L) for L in cats), cats)
    # the VIX in Event risk
    r9 = await q("() => { const v = macroRow('Volatility (VIX)'); if (!v) return null; v.chg24h = 9; const R = riskRead(); return R.items.filter(x => x.short === 'fear jumping').map(x => x.lvl); }")
    r16 = await q("() => { const v = macroRow('Volatility (VIX)'); if (!v) return null; v.chg24h = 16; const R = riskRead(); return R.items.filter(x => x.short === 'fear jumping').map(x => x.lvl); }")
    check("VIX_RISK", r9 == [1] and r16 == [2], [r9, r16])
    # MEXC: crypto boards and a BTC chart still work
    await wait(pg, "() => data && data.exchange === 'mexc' && !document.getElementById('runBtn').disabled", 300)
    await q("() => goPage('day')"); await asyncio.sleep(1)
    nrows = await q("() => data && data.exchange === 'mexc' && data.analysed > 50 ? document.querySelectorAll('#dayBoard .row').length : -1")
    await q("() => { goPage('charts'); chSetSym('BTCUSDT'); }"); await asyncio.sleep(3)
    btc = await q("() => chVis()[0] ? [CH.sym, chVis()[0].t.length] : null")
    check("MEXC_CRYPTO_OK", nrows > 0 and btc and btc[0] == "BTCUSDT" and btc[1] > 50, [nrows, btc])
    print("errors part1:", errs[:4] or "none"); F.extend(errs[:4])
    await ctx.close()
    # no cTrader: the message and the Connect button
    ctx = await b.new_context(viewport={"width": 1600, "height": 950}, color_scheme="dark"); await setup(ctx); await setup_mexc(ctx)
    pg, errs, reqs = await open_app(ctx, ct=False)
    q = lambda js: pg.evaluate(js)
    await q("() => goPage('macroov')"); await macro_fresh(pg); await asyncio.sleep(0.5)
    msg = await q("() => [document.getElementById('xStat').innerText, document.querySelector('.xctbar') ? document.querySelector('.xctbar').innerText : '']")
    await q("() => goPage('macro')"); await asyncio.sleep(0.5)
    body = await q("() => document.getElementById('macroBody').innerText + ' | ' + document.getElementById('ctBar').innerText")
    check("NO_CT_MSG", "Connect cTrader to see forex, metals and indices" in msg[0] and "Connect cTrader to see forex, metals and indices" in body and "Connect cTrader" in msg[1], [msg, body])
    check("NO_CT_NO_TRADFI", not [u for u in reqs if "binance" in u and any(s in u for s in TF_BIN)])
    print("errors no-ct:", errs[:4] or "none"); F.extend(errs[:4])
    await ctx.close()
    # a broker without the VIX
    ctx = await b.new_context(viewport={"width": 1600, "height": 950}, color_scheme="dark"); await setup(ctx)
    pg, errs, reqs = await open_app(ctx, opts=dict(OPTS, drop=["VIX"]))
    q = lambda js: pg.evaluate(js)
    await q("() => goPage('macroov')"); await macro_fresh(pg)
    await q("() => goPage('tday')"); await asyncio.sleep(1)
    risk = await q("() => [riskRead().items.map(x => x.txt).join(' | '), document.getElementById('riskBar') ? document.getElementById('riskBar').innerText : '']")
    check("VIX_MISSING", "VIX not on your broker" in risk[0] and "VIX not on your broker" in risk[1], risk)
    print("errors no-vix:", errs[:4] or "none"); F.extend(errs[:4])
    await ctx.close()

EST_SET = """async () => { const k = await ctKlines('CT:UST10Y', '1d', 90), day = t => new Date(t + 12 * 3600e3).toISOString().slice(0, 10);
  const d = day(k.t.at(-1)), [y, m, dd] = d.split('-').map(Number); FUND.ust = { at: Date.now(), rows: [{ t: Date.UTC(y, m - 1, dd), v: { '2yr': 3.9, '5yr': 4.0, '10yr': 4.2, '30yr': 4.6 } }] };
  return { P0: k.c.at(-1), d }; }"""
async def part2(b):
    ctx = await b.new_context(viewport={"width": 1600, "height": 950}, color_scheme="dark"); await setup(ctx)
    pg, errs, reqs = await open_app(ctx)
    q = lambda js: pg.evaluate(js)
    await q("() => goPage('macro')"); await macro_fresh(pg)
    row = lambda name: q(f"() => {{ renderMacro(); const r = macroRow('{name}'); const e = r && document.querySelector('#macroBody .row[data-s=\"' + r.symbol + '\"]'); return e ? e.innerText : null; }}")
    await asyncio.sleep(1); before = await row("US 10Y T-Note")
    check("EST_LATER (before)", before is not None and "est." not in before and "NaN" not in before, before)
    base = await q(EST_SET)
    await q("() => bondEst('US 10Y T-Note')"); await wait(pg, "() => !!bondEst('US 10Y T-Note')", 20)
    want = await q(f"() => {{ const P = macroRow('US 10Y T-Note').price; return 4.2 - (P - {base['P0']}) / ({base['P0']} * 6.3) * 100; }}")
    got = await q("() => bondEst('US 10Y T-Note')")
    after = await row("US 10Y T-Note")
    check("EST_SHOWN", got is not None and abs(got["est"] - want) < 1e-9 and (f"{want:.2f}% est.") in (after or ""), [got, want, after])
    check("EST_LATER (after)", "est." in (after or "") and "NaN" not in (after or ""), after)
    strip = await q("() => { goPage('fund'); return document.getElementById('fundStrip') ? document.getElementById('fundStrip').innerText : ''; }")
    check("STRIP_EST", "US10Y now" in strip and "% est." in strip, strip[:200])
    bund = await row("Euro Bund")
    check("EST_NOT_EU", bund is not None and "est." not in bund and await q("() => bondEst('Euro Bund') === null"), bund)
    await q("() => { goPage('charts'); chSetSym('CT:UST10Y'); }"); await asyncio.sleep(3)
    await q("() => chVis().forEach(P => chLegend(P))")
    leg = await q("() => [...document.querySelectorAll('[id^=chLeg]')].map(e => e.innerText).join(' | ')")
    check("LEGEND_EST", "est." in leg, leg[:300])
    await q("() => openCTSettings()"); await asyncio.sleep(1)
    has = await q("() => document.body.innerText")
    check("HAS_LIST", "What your broker has" in has and "✓ XAUUSD" in has and re.search(r"\d+ of \d+ markets on", has) is not None, re.findall(r"What your broker has[\s\S]{0,200}", has)[:1])
    print("errors part2:", errs[:4] or "none"); F.extend(errs[:4])
    await ctx.close()
    ctx = await b.new_context(viewport={"width": 1600, "height": 950}, color_scheme="dark"); await setup(ctx)
    pg, errs, reqs = await open_app(ctx, opts=dict(OPTS, rename={"UST10Y": "US10YNOTE"}))
    q = lambda js: pg.evaluate(js)
    await q("() => goPage('macro')"); await macro_fresh(pg)
    await q("() => openCTSettings()"); await asyncio.sleep(1)
    line = await q("() => { const t = document.body.innerText, i = t.indexOf('US 10Y T-Note', t.indexOf('What your broker has')); return i < 0 ? '' : t.slice(i, i + 40); }")
    check("ALIAS_MISS", "missing" in line and not errs, [line, errs[:2]])
    print("errors part2b:", errs[:4] or "none"); F.extend(errs[:4])
    await ctx.close()

SEED3 = """() => { localStorage.setItem('finder-chart-wl', JSON.stringify(['BTCUSDT', 'XAUUSDT', 'MX:NAS100_USDT', 'MX:KOSPI_USDT']));
  localStorage.setItem('finder-drawings', JSON.stringify({ XAUUSDT: [{ id: 'd1', type: 'hline', pts: [{ t: Date.now() - 864e5, p: 4000 }], s: {} }] }));
  localStorage.setItem('altscan-watch', JSON.stringify({ coins: { XAUUSDT: { note: '', added: 1, setupAlert: true, seen: [] } }, alerts: [{ id: 'p1', sym: 'MX:XAU_USDT', price: 1, dir: 'above', created: 1, fired: false }] }));
  localStorage.setItem('finder-chart-alerts', JSON.stringify([{ id: 'a1', sym: 'QQQUSDT', tf: '1h', L: { k: 'price' }, op: 'cross', R: { k: 'val', v: 1 }, trig: 'once', on: true, n: 0, fired: 0, created: 1 }])); }"""
MIG = """() => ({ wl: CHW, draw: Object.keys(CHD).filter(k => CHD[k].length), d: (CHD['CT:XAUUSD'] || []).map(d => d.id), a: CHA.map(a => a.sym),
  tabs: TB.list.filter(t => t.kind === 'chart').map(t => t.ch.sym), bell: NC.filter(n => /^Moved to your broker/.test(n.title)).map(n => n.title) })"""
async def part3(b):
    ctx = await b.new_context(viewport={"width": 1600, "height": 950}, color_scheme="dark"); await setup(ctx)
    pg, errs, reqs = await open_app(ctx, ct=False)
    q = lambda js: pg.evaluate(js)
    await q(SEED3); await pg.reload(); await ready(pg)
    await q("() => { const id = tbOpenChart('ETHUSDT'); const t = TB.list.find(t => t.kind === 'chart' && t.ch.sym === 'ETHUSDT'); t.ch.sym = 'XAUUSDT'; tbSave(); }")   # a tab saved before the move
    await pg.reload(); await ready(pg); reqs.clear()
    await q("() => tbActivate(TB.list.find(t => t.kind === 'chart' && t.ch.sym === 'XAUUSDT').id)"); await asyncio.sleep(3)
    msg = await q("() => CHP.filter(P => P.chart && !P.msg.hidden).map(P => P.msg.textContent).join(' | ')")
    bad = [u for u in reqs if ("binance" in u and "XAUUSDT" in u) or (u.startswith("ws:") and "xauusdt" in u.lower())]
    check("OLD_TAB_NO_CT", "Connect cTrader to see this market" in msg and not bad and not errs, [msg[:160], bad[:2], errs[:2]])
    await q("() => localStorage.setItem('finder-ctrader', JSON.stringify({ clientId: 'cid', clientSecret: 'sec', accessToken: 'tok' }))")
    await pg.reload(); await ready(pg)
    ok = await wait(pg, "() => CT.state === 'ready' && !!localStorage.getItem('finder-ct-only')", 90)
    m = await q(MIG)
    check("MIGRATE", ok and m["wl"] == ["BTCUSDT", "CT:XAUUSD", "CT:NAS100"] and m["draw"] == ["CT:XAUUSD"] and m["d"] == ["d1"] and m["a"] == ["CT:NAS100"] and m["tabs"] == ["BTCUSDT", "CT:XAUUSD"], m)
    check("MIGRATE_BELL", m["bell"] == ["Moved to your broker: 6 · no match: KOSPI"], m["bell"])
    await wait(pg, "() => !!MACRO.by['CT:XAUUSD']", 120)
    w = await q("() => checkPrices().then(() => ({ coins: Object.keys(WL.coins), a: WL.alerts.map(a => a.sym), fired: !!WL.alerts[0].fired, saved: JSON.parse(localStorage.getItem('altscan-watch')).alerts[0].sym }))")
    check("WATCH_MIGRATES", w["coins"] == ["CT:XAUUSD"] and w["a"] == ["CT:XAUUSD"] and w["saved"] == "CT:XAUUSD" and w["fired"], w)
    await pg.reload(); await ready(pg); await wait(pg, "() => CT.state === 'ready'", 90); await asyncio.sleep(2)
    m2 = await q(MIG)
    check("MIGRATE_ONCE", len(m2["bell"]) == 1 and m2["wl"] == m["wl"], m2["bell"])
    t4 = await q("""async () => { const calls = [], keep = window.mxtReq; window.mxtReq = async (...a) => { calls.push(a); return {}; };   // a stub: nothing leaves the page
      let err = ''; try { await mxtPlace({ sym: 'XAUUSDT', side: 'buy', type: 'market', contracts: 1, price: 4000 }); } catch (e) { err = e.message; }
      window.mxtReq = keep;
      return { v: [trVenue('XAUUSDT'), trVenue('MX:XAU_USDT'), trVenue('BTCUSDT')], typed: trResolveSym('XAU'), err, calls: calls.length }; }""")
    check("TICKET_CRYPTO_ONLY", t4["v"] == ["ct", "ct", "mx"] and t4["typed"] == "CT:XAUUSD" and "broker" in t4["err"] and t4["calls"] == 0, t4)
    await q("() => SYNC_PARTS.draw.set({ ...CHD, 'MX:XAU_USDT': [{ id: 'd2', type: 'hline', pts: [{ t: Date.now() - 864e5, p: 4010 }], s: {} }] })")
    s3 = await q("() => ({ keys: Object.keys(CHD).filter(k => CHD[k].length), d: (CHD['CT:XAUUSD'] || []).map(d => d.id), saved: Object.keys(JSON.parse(localStorage.getItem('finder-drawings'))) })")
    check("SYNC_IN_MIGRATES", "MX:XAU_USDT" not in s3["keys"] and "MX:XAU_USDT" not in s3["saved"] and "d2" in s3["d"], s3)
    check("JOIN_DRAWINGS", sorted(s3["d"]) == ["d1", "d2"], s3)
    print("errors part3:", errs[:4] or "none"); F.extend(errs[:4])
    await ctx.close()
    ctx = await b.new_context(viewport={"width": 1600, "height": 950}, color_scheme="dark"); await setup(ctx)
    pg, errs, reqs = await open_app(ctx)
    await wait(pg, "() => CT.state === 'ready' && !!localStorage.getItem('finder-ct-only')", 90)
    wl = await pg.evaluate("() => CHW")
    check("WL_DEFAULT", wl == ["BTCUSDT", "ETHUSDT", "SOLUSDT", "CT:XAUUSD", "CT:XAGUSD", "CT:SpotCrude", "CT:NAS100", "CT:US500"], wl)
    print("errors part3b:", errs[:4] or "none"); F.extend(errs[:4])
    await ctx.close()

async def main():
    serve()
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        parts = sys.argv[1:] or ["part1", "part2", "part3"]
        if "part1" in parts: await part1(b)
        if "part2" in parts: await part2(b)
        if "part3" in parts: await part3(b)
        await b.close()
    print("errors:", F or "none")
asyncio.run(main())
