"""Tabs and the Home tab: the tab model, the tab row and router, Home, chart tabs sharing the chart, live hidden tabs, board Chart buttons, sync."""
import asyncio, sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
F = []
def check(name, ok, detail=""):
    print(("   ok " if ok else "   FAIL ") + name + (" · " + str(detail) if detail else ""))
    if not ok: F.append(name)

async def part1(q):
    print("1) the tab model")
    check("first open: Home + a chart tab from the current chart + the last page", await q("""() => {
      const r = tbFirst({ sym: 'CT:XAUUSD', tfs: ['15m','1h','4h','1d'], layout: '2c' }, 'momentum');
      return r.list.map(t => t.kind === 'chart' ? 'chart:' + t.ch.sym + ':' + t.ch.layout : 'page:' + t.page).join() === 'chart:CT:XAUUSD:2c,page:momentum'
        && r.active === r.list[0].id && r.home === 'overview'; }"""))
    check("a Home page last time: Home opens on it, no extra tab", await q("() => { const r = tbFirst({ sym: 'BTCUSDT' }, 'tday'); return r.list.length === 1 && r.home === 'tday'; }"))
    check("removed or unknown pages and broken tabs are dropped", await q("""() => { localStorage.setItem('finder-tabs', JSON.stringify({ list: [{ id: 'a', kind: 'page', page: 'nbbwatch' }, { id: 'b', kind: 'page', page: 'sessions' }, { id: 'c', kind: 'chart', ch: {} }, { id: 'd', kind: 'page', page: 'momentum' }, { id: 'e' }], active: 'a', home: 'bots' }));
      tbRead(); return TB.list.map(t => t.id).join() === 'd' && TB.active === 'home' && TB.home === 'overview'; }"""))
    check("a page opens once", await q("() => { const a = tbOpenPage('day'), b = tbOpenPage('day'); return a.id === b.id && TB.list.filter(t => t.page === 'day').length === 1; }"))
    check("12 chart tabs at most", await q("() => { TB.list = TB.list.filter(t => t.kind !== 'chart'); for (let i = 0; i < 12; i++) tbOpenChart('SYM' + i + 'USDT'); return tbOpenChart('ONEMOREUSDT') === null && TB.list.filter(t => t.kind === 'chart').length === 12; }"))
    check("reuse finds a tab already on that market", await q("() => tbOpenChart('SYM3USDT', { reuse: true }).ch.sym === 'SYM3USDT' && TB.list.filter(t => t.kind === 'chart' && t.ch.sym === 'SYM3USDT').length === 1"))
    check("a new chart tab opens one chart, on 15m when the last-used tab shows several", await q("() => { const L = TB.list.find(t => t.kind === 'chart'); L.ch.tfs = ['15m','15m','1h','4h']; L.ch.layout = '2c'; TB.last = L.id; TB.list = TB.list.filter(t => t.kind !== 'chart' || t === L); const n = tbOpenChart('NEWUSDT'); const a = n.ch.tfs.join() === '15m,1h,4h,5m' && n.ch.layout === '1'; L.ch.layout = '1'; L.ch.tfs = ['1h','15m','4h','5m']; TB.list = TB.list.filter(t => t !== n); const k = tbOpenChart('NEWUSDT'); return a && k.ch.tfs.join() === '1h,15m,4h,5m' && k.ch.layout === '1'; }"))
    check("closing the open tab: right neighbour, else left, else Home", await q("""() => { TB.list = [{ id: 'x', kind: 'page', page: 'day' }, { id: 'y', kind: 'page', page: 'swing' }, { id: 'z', kind: 'page', page: 'aots' }];
      const r = [tbNextAfterClose('y'), tbNextAfterClose('z')]; TB.list = [{ id: 'x', kind: 'page', page: 'day' }]; r.push(tbNextAfterClose('x')); return r.join() === 'z,y,home'; }"""))
    check("tabs survive a reload", await q("() => { tbSave(); const keep = JSON.stringify(TB.list); tbRead(); return JSON.stringify(TB.list) === keep; }"))

async def part2(pg, q):
    print("2) the tab row and the router")
    await q("() => { localStorage.removeItem('finder-tabs'); location.hash = ''; }"); await pg.reload(); await ready(pg)
    check("desktop: no sidebar, a tab row with Home first", await q("() => getComputedStyle(document.getElementById('side')).display === 'none' && document.querySelector('#tabRow [data-tab]').dataset.tab === 'home'"))
    check("opens on the chart tab built from the current chart", await q("() => TB.list[0].kind === 'chart' && TB.active === TB.list[0].id && page === 'charts'"))
    await q("() => goPage('day')")
    check("goPage opens a page tab once", await q("() => page === 'day' && TB.list.filter(t => t.page === 'day').length === 1 && TB.active === TB.list.find(t => t.page === 'day').id"))
    await q("() => goPage('fund')")
    check("a Home page goes to Home", await q("() => TB.active === 'home' && TB.home === 'fund' && page === 'fund'"))
    await pg.click('#tabRow [data-tab="' + await q("() => TB.list.find(t => t.page === 'day').id") + '"]')
    check("clicking a tab shows it", await q("() => page === 'day'"))
    await pg.click("#tabPlus"); await pg.keyboard.type("gold")
    txt = await q("() => document.getElementById('tbMenu').innerText")
    check("+ menu search offers a chart for Gold", "New chart: Gold" in txt, txt[:200])
    await pg.keyboard.press("Escape"); await pg.click("#tabPlus")
    groups = await q("() => [...document.querySelectorAll('#tbMenu .tbgrp')].map(g => g.firstChild.textContent.trim())")
    check("+ menu groups", groups == ["Home pages", "Boards", "Forex · metals · indices", "Screener", "My trading", "More"], groups)
    await pg.keyboard.press("Escape"); await pg.keyboard.press("Alt+1")
    check("Alt+1 is the first tab after Home", await q("() => TB.active === TB.list[0].id"))
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(0.3)
    check("phone: the phone bar, no tab row", await q("() => getComputedStyle(document.getElementById('phBar')).display !== 'none' && getComputedStyle(document.getElementById('mTab')).display === 'none' && getComputedStyle(document.getElementById('tabRow')).display === 'none'"))   # the phone shell replaced #mTab
    await pg.set_viewport_size({"width": 1440, "height": 900})
    await pg.wait_for_function("() => !document.body.classList.contains('phone')", timeout=10000)      # leaving phone mode reopens the desktop's tab: opening Home before that would be undone

async def part3(pg, q):
    print("3) the Home tab")
    await q("() => tbActivate('home')")
    rail = await q("() => [...document.querySelectorAll('#homeNav a, #homeNav button')].map(e => e.textContent.trim())")
    check("Home rail", rail == ["Overview", "Crypto", "Forex, metals & indices", "Stronger Market", "Trading day", "Today", "This week", "Calendar", "Fundamentals", "Journal", "Settings"], rail)        # Journal shows when logged in (the mocks are)
    # after part 2's phone-size switch the desktop chrome comes back over a few frames: wait for the rail, and clear toasts that could sit over it
    await pg.wait_for_function("() => !document.body.classList.contains('phone') && document.body.classList.contains('homeon')", timeout=10000)
    await q("() => { if (typeof ncClearToasts === 'function') ncClearToasts(); }")
    await pg.click('#homeNav [data-hp="macrostr"]', timeout=10000)
    check("Stronger Market opens from the left menu, on Home and marked", await q("() => page === 'macrostr' && TB.home === 'macrostr' && TB.active === 'home' && document.querySelector('#homeNav [data-hp=macrostr]').getAttribute('aria-current') === 'page' && document.getElementById('smBody').offsetParent !== null"))
    await pg.locator('#homeNav [data-hp="tday"][data-tdv="week"]').wait_for(state="visible", timeout=10000)
    await pg.click('#homeNav [data-hp="tday"][data-tdv="week"]', timeout=10000)
    check("This week opens Trading day on its week view", await q("() => page === 'tday' && TD_VIEW === 'week' && TB.home === 'tday'"))
    await q("() => goPage('charts')"); await q("() => tbActivate('home')")
    check("Home remembers its section", await q("() => page === 'tday'"))
    await pg.click('[data-page="tday"] [data-owntab="tday"]')
    check("Open in its own tab", await q("() => TB.list.some(t => t.page === 'tday') && TB.active === TB.list.find(t => t.page === 'tday').id && !document.body.classList.contains('homeon')"))
    await q("() => goPage('tday')")
    check("with its own tab open, goPage goes to that tab", await q("() => TB.active === TB.list.find(t => t.page === 'tday').id"))

async def part4(pg, q, wait):
    print("4) chart tabs share the chart")
    await q("() => { TB.list = []; TB.active = 'home'; const a = tbOpenChart('BTCUSDT'), b = tbOpenChart('ETHUSDT'); b.ch.tfs = ['15m','1h','4h','1d']; b.ch.layout = '1'; window.__a = a.id; window.__b = b.id; tbActivate(a.id); }")
    await wait("() => CH.sym === 'BTCUSDT' && chVis()[0].t.length > 50")
    await q("() => { const P = chVis()[0]; P.chart.timeScale().setVisibleLogicalRange({ from: P.t.length - 60, to: P.t.length - 30 }); }")
    await q("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")    # the chart applies a zoom on its next frame; a person never switches tabs within it
    await q("() => tbActivate(window.__b)"); await wait("() => CH.sym === 'ETHUSDT' && CH.layout === '1' && chVis()[0].tf === '15m' && chVis()[0].sym === 'ETHUSDT' && chVis()[0].t.length > 50")
    await q("() => tbActivate(window.__a)"); await wait("() => CH.sym === 'BTCUSDT' && chVis()[0].sym === 'BTCUSDT' && chVis()[0].t.length > 50")
    await asyncio.sleep(0.5)
    v = await q("() => { const P = chVis()[0], r = P.chart.timeScale().getVisibleLogicalRange(); return [Math.round(r.to - (P.t.length - 30))]; }")
    check("each chart tab keeps its market, timeframes, layout and zoom", abs(v[0]) <= 2, v)
    await q("() => { chPush(); chList().push({ id: 'tbd', type: 'hline', pts: [{ t: chVis()[0].t.at(-5), p: chVis()[0].c.at(-1) }] }); chSaveDraw(); }")
    await q("() => tbActivate(window.__b)"); await q("() => tbActivate(window.__a)")
    check("drawings stay on their market", await q("() => chList('BTCUSDT').some(d => d.id === 'tbd') && !chList('ETHUSDT').some(d => d.id === 'tbd')"))
    await q("() => rpEnter()"); await q("() => tbActivate(window.__b)")
    check("replay ends when you leave its tab", await q("() => !RP.on"))
    await q("() => { tbActivate(window.__a); chDraft = { type: 'trend', pts: [] }; tbActivate(window.__b); }")
    check("a half-finished drawing is dropped on switching", await q("() => chDraft === null && chTool === 'cursor'"))
    late = await q("""async () => { tbActivate(window.__a); const P = chVis()[0], tok = P.tok; tbActivate(window.__b); await new Promise(r => setTimeout(r, 1500)); return [CH.sym, chVis()[0].sym, chVis()[0].tok !== tok]; }""")
    check("a chart still loading for the tab you left never lands in this one", late == ["ETHUSDT", "ETHUSDT", True], late)
    await q("() => goPage('overview')"); await wait("() => OVC.on === 'c'"); await q("() => tbActivate(window.__a)")
    check("the overview hands the chart back to the open chart tab", await wait("() => !OVC.on && page === 'charts' && CH.sym === 'BTCUSDT'"))
    await q("() => openInCharts('ETHUSDT')")
    check("open in a chart goes to the tab already on that market", await q("() => TB.active === window.__b && TB.list.filter(t => t.kind === 'chart').length === 2"))

async def part5(pg, q):
    print("5) hidden chart tabs stay live; the labels")
    check("merge: same candle replaced, newer appended, older ignored", await q("""() => { const m = { t: [1, 2], o: [1, 1], h: [2, 2], l: [0, 0], c: [1, 1], v: [1, 1] };
      tbMerge(m, { t: 2, o: 1, h: 3, l: 0, c: 2.5, v: 2 }); tbMerge(m, { t: 3, o: 2.5, h: 3, l: 2, c: 2.8, v: 1 }); tbMerge(m, { t: 1, o: 9, h: 9, l: 9, c: 9, v: 9 });
      return m.t.join() === '1,2,3' && m.c.join() === '1,2.5,2.8'; }"""))
    await q("() => { window.__fb = 0; const f = formingBar; window.formingBar = formingBar = (s, tf) => { if (s === 'BTCUSDT') window.__fb++; return f(s, tf); }; }")
    await q("() => { TB.list = TB.list.filter(t => t.kind !== 'chart'); const ids = []; for (let i = 0; i < 5; i++) { const t = tbOpenChart('BTCUSDT'); t.ch.tfs = ['15m','15m','15m','15m']; t.ch.layout = '1'; ids.push(t.id); } const o = tbOpenChart('ETHUSDT'); o.ch.layout = '1'; tbActivate(o.id); window.__ids = ids; }")
    await asyncio.sleep(1); await q("() => { window.__fb = 0; return tbBgTick(); }")
    check("five tabs on BTC 15m: one fetch per tick", await q("() => window.__fb === 1"), await q("() => window.__fb"))
    last = await q("() => TB.mem.get('BTCUSDT|15m').t.at(-1)")
    await q("() => tbActivate(window.__ids[0])")
    check("switching draws the newest candle at once, from memory", await q(f"() => chVis()[0].t.at(-1) === {last}"))
    lab = await q("() => tbLabel(TB.list.find(t => t.kind === 'chart'))")
    check("the label: market, timeframe, price, change", lab["name"] and lab["tf"] == "15m" and lab["price"] is not None and lab["chg"] is not None, lab)
    await q("() => { tbActivate(TB.list.find(t => t.ch && t.ch.sym === 'ETHUSDT').id); notify('BTC alert', 'x', { sym: 'BTCUSDT', kind: 'Price', icon: '🔔', title: 'BTC crossed your level' }); tbRender(); }")
    check("an alert lights its tab", await q("() => TB.list.filter(t => t.bell).length >= 1 && document.getElementById('tabRow').textContent.includes('🔔')"))
    await q("() => tbActivate(window.__ids[0])")
    check("opening it clears the bell", await q("() => !TB.list.find(t => t.id === window.__ids[0]).bell"))

async def part6(pg, q, wait):
    print("6) board Chart buttons open a chart tab")
    opts = await q("() => [...document.querySelectorAll('#chartMode option')].map(o => o.value + ':' + o.textContent)")
    check("Open charts in", opts == ["here:A chart tab here", "last:The chart tab I used last", "tab:TradingView (browser tab)", "helper:TradingView Helper App", "copy:Copy the TradingView link"], opts)
    await q("() => goPage('day')"); await wait("() => document.querySelector('#dayBoard [data-tv]')")
    s = await q("() => { const b = document.querySelector('#dayBoard [data-tv]'); b.click(); return b.dataset.tv; }")
    check("a board's Chart button opens that market in a chart tab", await wait(f"() => page === 'charts' && CH.sym === '{s}' && TB.list.find(t => t.id === TB.active).kind === 'chart'"))
    check("old 'New Tab' choice moves to a chart tab here once", await q("() => { localStorage.removeItem('finder-chartmode-v2'); $('chartMode').value = 'tab'; tbChartModeMigrate(); return $('chartMode').value === 'here'; }"))

async def part7(pg, q):
    print("7) sync, phones and links")
    g = await q("() => { TB.list = []; const a = tbOpenChart('BTCUSDT'); a.ch.tfs = ['1m','5m','15m','1h']; tbOpenPage('day'); return tbSyncGet(); }")
    check("sync carries markets and pages, not timeframes", g["list"] == [{"kind": "chart", "sym": "BTCUSDT", "symExact": False}, {"kind": "page", "page": "day"}], g)
    r = await q("""() => { window.TB_BOOT = Date.now(); TB.touched = false; tbSyncSet({ list: [{ kind: 'page', page: 'swing' }, { kind: 'chart', sym: 'BTCUSDT', symExact: false }, { kind: 'chart', sym: 'ETHUSDT', symExact: false }], home: 'tday' });
      const b = TB.list.find(t => t.ch && t.ch.sym === 'BTCUSDT'); return [TB.list.map(t => t.page || t.ch.sym).join(), b.ch.tfs.join(), TB.home]; }""")
    check("a list pulled right after opening applies at once and keeps this device's timeframes", r == ["swing,BTCUSDT,ETHUSDT", "1m,5m,15m,1h", "tday"], r)
    r = await q("() => { TB.touched = true; const before = TB.list.map(t => t.page || t.ch.sym).join(); tbSyncSet({ list: [{ kind: 'page', page: 'aots' }], home: 'fund' }); return [TB.list.map(t => t.page || t.ch.sym).join() === before, localStorage.getItem('finder-tabs-in') !== null]; }")
    check("a list pulled later waits for the next open", r == [True, True], r)
    await q("() => { location.hash = '#nbbwatch'; }"); await asyncio.sleep(0.3)
    check("a link to a removed page lands on Home", await q("() => TB.active === 'home'"))
    await pg.set_viewport_size({"width": 390, "height": 844})
    r = await q("() => { const n = TB.list.length; openInCharts('SOLUSDT'); return [TB.list.length === n, CH.sym]; }")
    check("phone: open in a chart changes the open chart tab, no new tab", r == [True, "SOLUSDT"], r)
    r = await q("() => { const before = JSON.stringify(tbSyncGet()); tbSyncSet({ list: [{ kind: 'page', page: 'swing' }], home: 'calendar' }); return [JSON.stringify(tbSyncGet()) !== before, SYNC_PARTS.tabs.quiet(), TB.home !== 'calendar']; }")
    check("phone: a pulled list isn't applied and the phone never sends its own", r == [True, True, True], r)
    await pg.set_viewport_size({"width": 1440, "height": 900})

async def part8(pg, q, wait):
    print("8) fixes from the review")
    async def safe(name, js, want):
        try: r = await q(js)
        except Exception as e: check(name, False, "crash: " + str(e)[:200]); return
        check(name, r == want, r)
    T = "await new Promise(r => setTimeout(r, 250))"
    # C1: a pulled tab list never replaces newer tabs
    await safe("a pulled list is dropped at the next open if you changed your tabs after it came", """() => { TB.list = TB.list.filter(t => t.kind === 'chart').slice(0, 1); tbOpenPage('day'); TB.touched = true; localStorage.removeItem('finder-tabs-in');
      tbSyncSet({ list: [{ kind: 'page', page: 'swing' }], home: 'fund' }); tbOpenPage('aots');
      tbSyncLoad(); return [TB.list.some(t => t.page === 'aots'), TB.list.some(t => t.page === 'swing'), localStorage.getItem('finder-tabs-in')]; }""", [True, False, None])
    await safe("a pulled list with no change here applies at the next open", """() => { localStorage.removeItem('finder-tabs-in'); TB.touched = true; const keep = TB.list.filter(t => t.kind === 'chart').map(t => t.ch.sym);
      tbSyncSet({ list: [{ kind: 'page', page: 'swing' }, { kind: 'chart', sym: keep[0], symExact: false }], home: 'fund' }); const ok = tbSyncLoad();
      return [ok, TB.list.map(t => t.page || t.ch.sym).join() === 'swing,' + keep[0], TB.home]; }""", [True, True, "fund"])
    await safe("the first look at the tab list doesn't count as a change (it would push over another device's tabs)", """() => { const keep = localStorage.getItem('finder-sync'); localStorage.setItem('finder-sync', JSON.stringify({ token: '', at: {}, h: {} }));
      syMark(); const at = SY().at; if (keep === null) localStorage.removeItem('finder-sync'); else localStorage.setItem('finder-sync', keep); return [at.tabs, at.draw > 0]; }""", [0, True])
    await safe("joining sync takes the gist's tab list and doesn't push this device's", """async () => { const keepSync = localStorage.getItem('finder-sync'), keepApi = syApi; let patched = null;
      const remote = { v: 1, parts: { tabs: { at: Date.now() - 60000, v: { list: [{ kind: 'page', page: 'swing' }], home: 'fund' } } } };
      window.syApi = syApi = async (path, opt) => { if (opt && opt.method === 'PATCH') { patched = JSON.parse(JSON.parse(opt.body).files['finder-sync.json'].content); return {}; } return { files: { 'finder-sync.json': { content: JSON.stringify(remote) } } }; };
      localStorage.setItem('finder-sync', JSON.stringify({ token: 't', gist: 'g1', at: {}, h: {}, last: 0 })); TB.touched = true; localStorage.removeItem('finder-tabs-in');
      try { await syNow('quiet'); } finally { window.syApi = syApi = keepApi; if (keepSync === null) localStorage.removeItem('finder-sync'); else localStorage.setItem('finder-sync', keepSync); }
      const pushed = patched && patched.parts.tabs; localStorage.removeItem('finder-tabs-in'); return [JSON.stringify(pushed ? pushed.v.list : null)]; }""", ['[{"kind":"page","page":"swing"}]'])
    # I1: closing the chart tab in bar replay ends replay (orders would be refused)
    await safe("closing the open chart tab in replay ends replay", f"""async () => {{ const t = tbOpenChart('BTCUSDT', {{ reuse: true }}), d = tbOpenPage('day'); TB.list = [t, d]; tbActivate(t.id);
      for (let i = 0; i < 80 && !(chVis()[0] && chVis()[0].sym === 'BTCUSDT' && chVis()[0].t.length > 50); i++) {T};
      rpEnter(); const was = RP.on; tbClose(t.id); return [was, RP.on, page]; }}""", [True, False, "day"])
    # I2: back on a chart tab, its candles are current (memory tops it up)
    await safe("returning to a chart tab shows the candles that formed while you were away", f"""async () => {{ const t = tbOpenChart('BTCUSDT'); t.ch.layout = '1'; t.ch.tfs = ['15m', '1h', '4h', '1d']; tbActivate(t.id);
      for (let i = 0; i < 80 && !(chVis()[0].sym === 'BTCUSDT' && chVis()[0].tf === '15m' && chVis()[0].t.length > 50); i++) {T};
      goPage('swing'); const m = TB.mem.get('BTCUSDT|15m'), L = m.t.length - 1, nt = m.t[L] + 900e3;
      m.t.push(nt); m.o.push(m.c[L]); m.h.push(m.c[L]); m.l.push(m.c[L]); m.c.push(m.c[L]); m.v.push(0); m.chk = m.at = Date.now();
      tbActivate(t.id); return chVis()[0].t.at(-1) === nt; }}""", True)
    # I3: a closed market (last candle hours old) isn't reloaded every tick
    await safe("a hidden tab on a closed market doesn't reload its history every tick", f"""async () => {{ const t = tbOpenChart('ETHUSDT'); t.ch.layout = '1'; t.ch.tfs = ['1h', '1h', '1h', '1h']; tbActivate(tbOpenPage('day').id);
      for (let i = 0; i < 80 && TB.ticking; i++) {T};
      const iv = 3600e3, old = Math.floor(Date.now() / iv) * iv - 20 * iv, n = 50, mk = f => Array.from({{ length: n }}, (_, i) => f(i));
      TB.mem.set('ETHUSDT|1h', {{ t: mk(i => old - (n - 1 - i) * iv), o: mk(() => 1), h: mk(() => 1), l: mk(() => 1), c: mk(() => 1), v: mk(() => 0), at: Date.now(), chk: Date.now() }});
      const fb = formingBar, kl = klines; let nk = 0;
      window.formingBar = formingBar = async (s, tf) => s === 'ETHUSDT' && tf === '1h' ? {{ t: old, o: 1, h: 1, l: 1, c: 1, v: 0 }} : fb(s, tf);
      window.klines = klines = async (...a) => {{ if (a[0] === 'ETHUSDT') nk++; return kl(...a); }};
      try {{ await tbBgTick(); await tbBgTick(); }} finally {{ window.formingBar = formingBar = fb; window.klines = klines = kl; }}
      const m = TB.mem.get('ETHUSDT|1h'); return [nk, !!m && m.t.at(-1) === old]; }}""", [0, True])
    # I4: Alt+number while the coin window has the chart
    await safe("Alt+number under the coin window closes it and leaves every tab on its own market", f"""async () => {{ const b = tbOpenChart('BTCUSDT', {{ reuse: true }}), e = tbOpenChart('ETHUSDT', {{ reuse: true }});
      TB.list = [b, e, ...TB.list.filter(x => x !== b && x !== e)]; tbActivate(b.id);
      for (let i = 0; i < 80 && !(chVis()[0] && chVis()[0].sym === 'BTCUSDT' && chVis()[0].t.length > 50); i++) {T};
      goPage('day'); openDetail(data.all.find(r => !r.macro && r.symbol !== 'ETHUSDT' && r.symbol !== 'BTCUSDT').symbol);
      for (let i = 0; i < 60 && !CHDLG.on; i++) {T};
      document.dispatchEvent(new KeyboardEvent('keydown', {{ code: 'Digit2', key: '2', altKey: true, bubbles: true }})); {T};
      if (document.getElementById('dlg').open) document.getElementById('dlg').close(); {T}; {T};
      return [CHDLG.on, b.ch.sym, e.ch.sym, CH.sym, TB.active === e.id]; }}""", [False, "BTCUSDT", "ETHUSDT", "ETHUSDT", True])
    # M1: a changing label is patched in place, so a click can't fall between two redraws
    await safe("the tab row patches labels in place", """() => { tbRender(); const el = document.querySelector('#tabRow .tbtab'), t = TB.list.find(x => x.id === el.dataset.tab);
      t.bell = !t.bell; tbRender(); const ok = [el.isConnected, el.textContent.includes('🔔') === !!t.bell]; t.bell = false; tbRender(); return ok; }""", [True, True])
    # M2: tabs past the edge are reachable with the mouse wheel
    await q("() => { for (let i = 0; i < 12; i++) tbOpenChart('W' + i + 'USDT'); ['momentum', 'aots', 'swing', 'screener', 'trade', 'watch', 'playbook', 'guide'].forEach(p => tbOpenPage(p)); tbRender(); document.querySelector('#tabRow .tblist').scrollLeft = 0; }")
    box = await q("() => { const r = document.querySelector('#tabRow .tblist').getBoundingClientRect(); return [r.left + 30, r.top + r.height / 2]; }")
    await pg.mouse.move(box[0], box[1]); await pg.mouse.wheel(0, 300); await asyncio.sleep(0.4)
    await safe("the mouse wheel scrolls tabs that don't fit", "() => { const l = document.querySelector('#tabRow .tblist'); return [l.scrollWidth > l.clientWidth, l.scrollLeft > 0]; }", [True, True])
    await q("() => { TB.list = TB.list.filter(t => !(t.ch && /^W\\d+USDT$/.test(t.ch.sym))); tbSave(); }")
    # M4: the Live badge keeps its own explanation
    await safe("the Live badge tooltip keeps its explanation and adds the exchange", """() => { const was = LIVE.state; liveSetState('down'); mirrorSide(); const t = document.getElementById('liveBadge').title; liveSetState(was); mirrorSide(); return [/Click to retry/.test(t), /Binance/.test(t)]; }""", [True, True])
    # M9: page tabs keep their scroll position
    await pg.set_viewport_size({"width": 1440, "height": 420}); await q("() => goPage('screener')"); await asyncio.sleep(0.4)
    y = await q("() => { window.scrollTo(0, Math.min(400, document.documentElement.scrollHeight - innerHeight)); return window.scrollY; }")
    await q("() => goPage('swing')"); await asyncio.sleep(0.3); await q("() => goPage('screener')"); await asyncio.sleep(0.4)
    r = await q("() => window.scrollY"); check("a page tab keeps its scroll position", y > 50 and abs(r - y) < 5, [y, r])
    await pg.set_viewport_size({"width": 1440, "height": 900})
    # C1 (last; reloads): after a pulled list applies at open, the address bar's old page doesn't reopen a tab the other device closed
    await q("""() => { const keep = TB.list.filter(t => t.kind === 'chart').slice(0, 1); TB.list = [...keep, { id: 'dd1', kind: 'page', page: 'day' }]; TB.active = 'dd1'; tbSave();
      localStorage.setItem('finder-tabs-in', JSON.stringify({ v: { list: [{ kind: 'chart', sym: keep[0].ch.sym, symExact: false }], home: 'overview' }, base: syHash(tbSyncGet()) })); history.replaceState(null, '', '#day'); }""")
    await pg.reload(); await ready(pg)
    await safe("after a pulled list applies at open, the old address doesn't reopen a closed page", "() => [TB.list.some(t => t.page === 'day'), page]", [False, "charts"])

PARTS = [part1, part2, part3, part4, part5, part6, part7, part8]

async def main():
    serve()
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); ctx = await b.new_context(viewport={"width": 1440, "height": 900}, color_scheme="dark")
        await setup(ctx, start=None); await setup_mexc(ctx)
        pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
        await pg.route_web_socket("wss://contract.mexc.com/edge", mx_ws_handler)
        await pg.route_web_socket(__import__("re").compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), ct_handler({"secret": "sec", "token": "tok", "live": True}))   # gold comes from the broker
        await pg.goto("http://localhost:8765/"); await pg.evaluate("() => { localStorage.clear(); localStorage.setItem('finder-ctrader', JSON.stringify({ clientId: 'cid', clientSecret: 'sec', accessToken: 'tok' })); }"); await pg.reload(); await ready(pg)
        for _ in range(240):
            if await pg.evaluate("() => CT.state === 'ready' && MACRO.rows.length > 0 && !MACRO.running"): break
            await asyncio.sleep(0.5)
        q = lambda js: pg.evaluate(js)
        async def wait(js, secs=30):
            for _ in range(secs * 2):
                if await q(js): return True
                await asyncio.sleep(0.5)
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
