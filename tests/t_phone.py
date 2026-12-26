"""Phone layout: core helpers (price split, order defaults) and, in later parts, the phone shell (index.html)."""
import asyncio, sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
F = []
def check(name, ok, detail=""):
    print(("   ok " if ok else "   FAIL ") + name + (" · " + str(detail) if detail else ""))
    if not ok: F.append(name)
def near(a, b, tol=1e-6): return a is not None and abs(a - b) <= tol

async def part1(pg, q):
    print("1) core: price split and order defaults")
    r = await q("""() => ['47,985.8', '1.07179', '4,318.35', '106.236', '104,210'].map(pxSplit)""")
    check("PX_SPLIT: head, big two digits, small tail", r == [["47,9", "85", ".8"], ["1.07", "17", "9"], ["4,31", "8.3", "5"], ["106.", "23", "6"], ["104,", "21", "0"]], r)
    r = await q("""() => phOrderLevels({ side: 'buy', bid: 47985.8, ask: 47990.2, open: 47954.6, move: 120 })""")
    check("PH_LEVELS_BUY: stop at the open, target the edge", r and near(r["sl"], 47954.6) and near(r["tp"], 48074.6) and r["tpName"] == "edge" and abs(r["rr"] - 2.4) <= 0.05, r)
    r = await q("""() => phOrderLevels({ side: 'sell', bid: 47985.8, ask: 47990.2, open: 47954.6, move: 120 })""")
    check("PH_LEVELS_SELL: stop at halfway above, target halfway below", r and near(r["sl"], 48014.6) and near(r["tp"], 47894.6) and r["tpName"] == "halfway", r)
    r = await q("""() => [phOrderLevels({ side: 'buy', bid: 1, ask: 1, open: null, move: 1 }), phOrderLevels({ side: 'buy', bid: 1, ask: 1, open: 1, move: 0 })]""")
    check("PH_LEVELS_NONE: no forecast gives null", r == [None, None], r)

VIS = "const vis = el => { if (!el) return false; const r = el.getBoundingClientRect(), s = getComputedStyle(el); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };"
async def part2(pg, q):
    print("2) phone shell: bottom bar, tabs, back")
    await q("() => { if (typeof ncClearToasts === 'function') ncClearToasts(); }")
    r = await q("() => [...document.querySelectorAll('#phBar button')].map(b => [b.innerText.trim(), Math.round(b.getBoundingClientRect().height)])")
    check("PH_BAR: five tabs with the five labels, each ≥ 44 px", [x[0] for x in r] == ["Watchlist", "Explore", "Trade", "Journal", "Menu"] and all(x[1] >= 44 for x in r), r)
    await pg.tap('#phBar [data-phtab="trade"]'); await asyncio.sleep(0.3)
    r = await q("() => [PH.tab, [...document.querySelectorAll('#phBar [aria-current=\"page\"]')].map(b => b.innerText.trim())]")
    check("PH_TAB: Trade is the tab, and its button is the current one", r == ["trade", ["Trade"]], r)
    r = await q("() => { " + VIS + " return [vis(document.getElementById('mTab')), vis(document.getElementById('phBar')), document.body.classList.contains('phone')]; }")
    check("PH_MTAB_HIDDEN: the old bar is hidden, the new one shows", r == [False, True, True], r)
    r = await q("() => [phHash('playbook'), phHash('#nope'), phHash('trade'), phHash('journal/abc'), phHash('watch'), phHash('guide'), phHash('macroov'), phHash('charts').tab, phHash('')]")
    check("PH_HASH_MAP: links map to tabs", r[0] == {"tab": "explore", "page": "playbook"} and r[1] == {"tab": "watch", "page": None} and r[2] == {"tab": "trade", "page": None}
          and r[3]["tab"] == "journal" and r[3]["page"] == "journal" and r[4] == {"tab": "menu", "page": "watch"} and r[5] == {"tab": "menu", "page": "guide"}
          and r[6] == {"tab": "explore", "page": "macroov"} and r[7] == "watch" and r[8] == {"tab": "watch", "page": None}, r)
    await q("() => { location.hash = '#playbook'; }"); await asyncio.sleep(0.4)
    r = await q("() => { " + VIS + " return [PH.tab, page, vis(document.getElementById('phTop')), document.getElementById('phTitle').textContent, vis(document.getElementById('phScreen'))]; }")
    check("PH_HASH: #playbook opens Playbook on Explore, with a back button", r[:3] == ["explore", "playbook", True] and r[3] == "Playbook" and r[4] is False, r)
    r = await q("() => { " + VIS + " return [...document.querySelectorAll('#phBar button, #phTop button')].filter(vis).map(b => [b.id || b.innerText.trim(), Math.round(b.getBoundingClientRect().height)]); }")
    check("PH_TOUCH: every visible bar and header button is ≥ 44 px tall", len(r) >= 8 and all(x[1] >= 44 for x in r), r)
    await pg.tap("#phBack"); await asyncio.sleep(0.3)
    r = await q("() => { " + VIS + " return [PH.tab, PH.stacks.explore.length, vis(document.getElementById('phScreen')), document.getElementById('phScreen').dataset.tab, vis(document.getElementById('phTop'))]; }")
    check("PH_HASH: back returns to the Explore screen", r == ["explore", 0, True, "explore", False], r)
    await q("() => { location.hash = '#nope'; }"); await asyncio.sleep(0.4)
    r = await q("() => { " + VIS + " return [PH.tab, PH.stacks.watch.length, vis(document.getElementById('phScreen'))]; }")
    check("PH_HASH: an unknown link opens Watchlist", r == ["watch", 0, True], r)
    await q("() => { phTab('menu'); phTab('explore'); phTab('explore'); phOpen('playbook'); }"); await asyncio.sleep(0.3)
    await pg.tap('#phBar [data-phtab="menu"]'); await asyncio.sleep(0.3)
    r1 = await q("() => { " + VIS + " return [PH.tab, vis(document.getElementById('phScreen')), document.getElementById('phScreen').dataset.tab]; }")
    await pg.tap('#phBar [data-phtab="explore"]'); await asyncio.sleep(0.3)
    r2 = await q("() => { " + VIS + " return [PH.tab, page, PH.stacks.explore.slice(), vis(document.getElementById('phTop')), vis(document.getElementById('phScreen'))]; }")
    check("PH_STACK: Explore keeps Playbook while you visit Menu", r1 == ["menu", True, "menu"] and r2 == ["explore", "playbook", ["playbook"], True, False], [r1, r2])
    await pg.tap('#phBar [data-phtab="explore"]'); await asyncio.sleep(0.3)
    r = await q("() => { " + VIS + " return [PH.tab, PH.stacks.explore.length, vis(document.getElementById('phScreen')), vis(document.getElementById('phTop'))]; }")
    check("PH_STACK: tapping Explore again goes to its top", r == ["explore", 0, True, False], r)
    await q("() => phOpen('playbook')"); await asyncio.sleep(0.4)
    await pg.go_back(); await asyncio.sleep(0.6)
    r = await q("() => { " + VIS + " return [typeof PH, PH.tab, page !== 'playbook' || !vis(document.getElementById('phTop')), PH.stacks.explore.length, vis(document.getElementById('phScreen')), document.getElementById('phScreen').dataset.tab, PH.hist]; }")
    check("PH_HWBACK: the phone's Back leaves Playbook for the Explore screen", r == ["object", "explore", True, 0, True, "explore", 0], r)
    await q("() => phOpen('playbook')"); await asyncio.sleep(0.4)
    h1 = await q("() => [PH.hist, history.length]")
    await pg.tap('#phBack'); await asyncio.sleep(0.6)
    r = await q("() => [PH.tab, PH.stacks.explore.length, PH.hist, history.length]")
    check("PH_HWBACK: the header's back walks the same entry (no double pop)", h1[0] == 1 and r[:3] == ["explore", 0, 0], [h1, r])
    await q("() => phOpen('playbook')"); await asyncio.sleep(0.4)
    await pg.tap('#phBar [data-phtab="menu"]'); await asyncio.sleep(0.8)
    r1 = await q("() => [PH.tab, PH.hist, (PH.popTarget == null ? 0 : 1), PH.stacks.explore.slice()]")
    await pg.go_back(); await asyncio.sleep(0.8)
    r2 = await q("() => { " + VIS + " return [typeof PH, PH.tab, PH.stacks.menu.slice(), PH.tab === 'menu' && vis(document.getElementById('phTop')) && page === 'playbook']; }")   # the Menu screen may sit over the old page, hidden
    check("PH_HWBACK: after switching to Menu, Back doesn't reopen Playbook inside Menu", r1 == ["menu", 0, 0, ["playbook"]] and r2[0] == "object" and "playbook" not in r2[2] and r2[3] is False, [r1, r2])
    await q("() => { phTab('explore'); }"); await asyncio.sleep(0.6)
    r = await q("() => [PH.tab, page, PH.hist, PH.stacks.explore.slice()]")
    check("PH_HWBACK: back on Explore, Playbook is still there with its entry", r == ["explore", "playbook", 1, ["playbook"]], r)
    await q("() => { phTab('explore'); }"); await asyncio.sleep(0.6)
    r = await q("() => [PH.stacks.explore.length, PH.hist, (PH.popTarget == null ? 0 : 1)]")
    check("PH_HWBACK: a re-tap drops the tab's entries", r == [0, 0, 0], r)
    await q("() => { phTab('watch'); phTab('watch'); }"); await asyncio.sleep(0.6)
    h0 = await q("() => [history.length, phLv()]")
    await q("() => ncShow(true)"); await asyncio.sleep(0.4)
    r1 = await q("() => [PH.hist, phLv(), document.getElementById('ncDrawer').classList.contains('open')]")
    await pg.go_back(); await asyncio.sleep(0.6)
    r2 = await q("() => { " + VIS + " return [typeof PH, document.getElementById('ncDrawer').classList.contains('open'), PH.tab, vis(document.getElementById('phScreen')), PH.hist, phLv()]; }")
    check("PH_HWBACK_OVERLAY: Back on the Watchlist screen closes the bell drawer and stays", h0[1] == 0 and r1 == [1, 1, True] and r2 == ["object", False, "watch", True, 0, 0], [h0, r1, r2])
    await q("() => ncShow(true)"); await asyncio.sleep(0.4)
    await pg.tap("#ncClose"); await asyncio.sleep(0.6)
    r = await q("() => [document.getElementById('ncDrawer').classList.contains('open'), PH.hist, phLv(), PH.popTarget, PH.tab]")
    check("PH_HWBACK_OVERLAY: closing the drawer by tap drops its entry (no dead Back press)", r == [False, 0, 0, None, "watch"], r)
    await q("() => { location.hash = '#calendar'; }"); await asyncio.sleep(0.5)
    r = await q("() => [PH.tab, page, PH.hist]")
    check("PH_HWBACK_OVERLAY: a link right after a Back that changed no address still routes", r == ["explore", "calendar", 1], r)
    await q("() => phOpen('playbook')"); await asyncio.sleep(0.4)
    await q("() => ncShow(true)"); await asyncio.sleep(0.4)
    await pg.go_back(); await asyncio.sleep(0.6)
    r = await q("() => [document.getElementById('ncDrawer').classList.contains('open'), page, location.hash, PH.stacks.explore.slice(), PH.hist, phLv()]")
    check("PH_HWBACK_OVERLAY: Back over a page closes the drawer, keeps the page and its address", r == [False, "playbook", "#playbook", ["calendar", "playbook"], 2, 2], r)
    await q("() => { phTab('explore'); }"); await asyncio.sleep(0.6)
    r = await q("() => [PH.stacks.explore.length, PH.hist, phLv(), PH.popTarget]")
    check("PH_HWBACK_OVERLAY: a re-tap drops two entries in one go and lands", r == [0, 0, 0, None], r)
    await q("() => { PH.tab = 'trade'; phTab('menu'); PH.stacks.trade = ['trade']; phTab('trade'); }"); await asyncio.sleep(0.6)
    await q("() => goPage('trade')"); await asyncio.sleep(0.3)
    r = await q("() => [PH.tab, PH.stacks.trade.slice()]")
    check("PH_GOTRADE: goPage('trade') on the Trade tab keeps its stack", r == ["trade", ["trade"]], r)
    await q("() => { phTab('trade'); }"); await asyncio.sleep(0.6)
    await q("() => { phTab('trade'); window.__phClosed = 0; phLayer('t', () => { window.__phClosed++; }); }"); await asyncio.sleep(0.3)
    r1 = await q("() => [PH.hist, phLv()]")
    await q("() => phTab('menu')"); await asyncio.sleep(0.6)
    r = await q("() => [window.__phClosed, PH.layers.length, PH.hist, phLv(), PH.popTarget]")
    check("PH_LAYER: an overlay gets an entry; switching tabs closes it once and drops the entry", r1 == [1, 1] and r == [1, 0, 0, 0, None], [r1, r])
    await q("() => { window.__phClosed = 0; phLayer('t', () => { window.__phClosed++; }); }"); await asyncio.sleep(0.3)
    await pg.go_back(); await asyncio.sleep(0.6)
    r = await q("() => { " + VIS + " return [typeof PH, window.__phClosed, PH.layers.length, PH.tab, vis(document.getElementById('phScreen')), PH.hist]; }")
    check("PH_LAYER: Back on a tab's own screen closes the overlay and stays", r == ["object", 1, 0, "menu", True, 0], r)
    await q("() => { phTab('explore'); phTab('explore'); phOpen('playbook'); }"); await asyncio.sleep(0.5)
    await q("() => { window.__phClosed = 0; phLayer('t', () => { window.__phClosed++; }); }"); await asyncio.sleep(0.3)
    await pg.go_back(); await asyncio.sleep(0.6)
    r = await q("() => [window.__phClosed, PH.layers.length, page, PH.stacks.explore.slice(), PH.hist, phLv(), location.hash]")
    check("PH_LAYER: one Back over a page closes only the overlay", r == [1, 0, "playbook", ["playbook"], 1, 1, "#playbook"], r)
    await q("() => { PH.sheet = 'tf'; }"); await asyncio.sleep(0.3)
    r1 = await q("() => [PH.sheet, PH.layers.map(l => l.name), PH.hist]")
    await pg.go_back(); await asyncio.sleep(0.6)
    r = await q("() => [PH.sheet, PH.layers.length, page, PH.hist]")
    check("PH_SHEET: PH.sheet goes through the layers and Back closes it", r1 == ["tf", ["sheet:tf"], 2] and r == [None, 0, "playbook", 1], [r1, r])
    await q("() => pillsOpen(true)"); await asyncio.sleep(0.3)
    r1 = await q("() => PH.hist")
    await pg.go_back(); await asyncio.sleep(0.6)
    r = await q("() => [document.body.classList.contains('pillsopen'), page, PH.hist]")
    check("PH_BUILTINS: open scan settings count as an overlay; Back folds them first", r1 == 2 and r == [False, "playbook", 1], [r1, r])
    await q("() => chMenu(document.getElementById('phMore'), [{ k: 'a', l: 'A' }])"); await asyncio.sleep(0.3)
    r1 = await q("() => [!!document.getElementById('chMenu'), PH.hist]")
    await q("() => document.body.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))"); await asyncio.sleep(0.6)
    r2 = await q("() => [!!document.getElementById('chMenu'), PH.hist, phLv()]")
    await q("() => chMenu(document.getElementById('phMore'), [{ k: 'a', l: 'A' }])"); await asyncio.sleep(0.3)
    await pg.keyboard.press("Escape"); await asyncio.sleep(0.6)
    r3 = await q("() => [!!document.getElementById('chMenu'), PH.hist, phLv(), page]")
    check("PH_MENU_GONE: a menu closed by a touch outside or Escape drops its entry", r1 == [True, 2] and r2 == [False, 1, 1] and r3 == [False, 1, 1, "playbook"], [r1, r2, r3])
    await q("() => phTab('menu')"); await asyncio.sleep(0.6)
    await pg.set_viewport_size({"width": 1400, "height": 900}); await asyncio.sleep(0.6)
    r = await q("() => { " + VIS + " return [[...document.body.classList].filter(c => c.startsWith('ph')), vis(document.getElementById('phBar')), vis(document.getElementById('tabRow')), vis(document.getElementById('phTop')), vis(document.getElementById('phScreen')), phOn()]; }")
    check("PH_RESIZE: at 1400 px no phone classes, no bar, the tab row is back", r == [[], False, True, False, False, False], r)
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(0.6)
    r = await q("() => { " + VIS + " return [document.body.classList.contains('phone'), vis(document.getElementById('phBar')), PH.tab, phOn()]; }")
    check("PH_RESIZE: back at 390 px the bar returns on the same tab", r == [True, True, "menu", True], r)
    await q("() => { window.__phAuth = localStorage.getItem('finder-auth'); localStorage.removeItem('finder-auth'); try { sessionStorage.removeItem('finder-auth'); } catch (e) {} authApply(); }")
    await pg.tap('#phBar [data-phtab="trade"]'); await asyncio.sleep(0.3)
    r1 = await q("() => { " + VIS + " return [authOn(), vis(document.querySelector('#phScreen .authcard')), (document.querySelector('#phScreen .authcard [data-authlogin]') || {}).textContent]; }")
    await pg.tap('#phBar [data-phtab="journal"]'); await asyncio.sleep(0.3)
    r2 = await q("() => { " + VIS + " return [vis(document.querySelector('#phScreen .authcard')), (document.querySelector('#phScreen .authcard h2') || {}).textContent]; }")
    check("PH_AUTH: logged out, Trade and Journal show the login card", r1 == [False, True, "Log in"] and r2[0] is True, [r1, r2])
    await q("() => { localStorage.setItem('finder-auth', window.__phAuth); authApply(); }"); await asyncio.sleep(0.3)
    r = await q("() => [authOn(), !!document.querySelector('#phScreen .authcard')]")
    check("PH_AUTH: logging back in redraws the tab without the card", r == [True, False], r)
    await q("() => { phTab('explore'); phTab('explore'); phOpen('playbook'); phLayer('t', () => {}); }"); await asyncio.sleep(0.4)
    m0 = await q("() => [phMark() - PH.base, PH.hist, phMark()]")       # over a page: the test's start-on-Overview init script only touches a bare address
    await pg.reload(); await pg.wait_for_function("() => typeof PH === 'object' && PH.on"); await q("() => { window.__phOnce = 1; }"); await asyncio.sleep(2)
    r = await q("() => [window.__phOnce, PH.base, phLv(), PH.popTarget, PH.tab, page, PH.layers.length]")
    check("PH_RELOAD: a reload with an overlay open loads once and counts from the entry it's on", m0[:2] == [2, 2] and r == [1, m0[2], 1, None, "explore", "playbook", 0], [m0, r])
    b = pg.context.browser
    ctx = await b.new_context(viewport={"width": 1400, "height": 950}, color_scheme="dark")
    await setup(ctx); await setup_mexc(ctx); await setup_extra(ctx); await setup_fund(ctx)
    p2 = await ctx.new_page(); e2 = []; p2.on("pageerror", lambda e: e2.append(str(e)))
    await p2.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
    await p2.goto("http://localhost:8765/"); await asyncio.sleep(3)
    r = await p2.evaluate("() => { " + VIS + " return [typeof PH, phOn(), vis(document.getElementById('phBar')), [...document.body.classList].filter(c => c.startsWith('ph')), vis(document.getElementById('tabRow'))]; }")
    check("PH_DESKTOP: a desktop never shows the phone bar", r == ["object", False, False, [], True] and not e2, [r, e2[:2]])
    await ctx.close()

async def part3(pg, q):
    print("3) Watchlist: Sell/Buy prices, chips, a row opened in place")
    await q("() => { if (typeof ncClearToasts === 'function') ncClearToasts(); }")
    await q("() => { if (!MACRO.running && !MACRO.rows.some(r => r.ct)) macroScan(true); }")
    for _ in range(400):
        if await q("() => !MACRO.running && MACRO.rows.some(r => r.ct) && !CTT.connecting"): break
        await asyncio.sleep(0.5)
    print("   (forex rows:", await q("() => MACRO.rows.length"), ")")
    await q("""() => { window.__ct0 = { state: CTT.state, cttSym: window.cttSym, spots: CTT.spots, specs: CTT.specs, acct: CTT.acct, phOrder: window.phOrder, chw: CHW.slice() };
      CTT.state = 'ready'; CTT.acct = CTT.acct || { ctidTraderAccountId: 9 };
      window.cttSym = n => /XAU|Gold/.test(n) ? { symbolId: 9041, symbolName: 'XAUUSD' } : /EURUSD|EUR\\/USD/.test(n) ? { symbolId: 9001, symbolName: 'EURUSD' } : null;
      CTT.spots = { 9041: { bid: 4318.35, ask: 4318.65, at: Date.now() }, 9001: { bid: 1.07177, ask: 1.07181, at: Date.now() } };
      CTT.specs = Object.assign({}, CTT.specs, { 9041: { digits: 2, pip: 2 }, 9001: { digits: 5, pip: 4 } });
      CHW = ['BTCUSDT', 'CT:XAUUSD', 'CT:EURUSD']; PH.wl.chip = 'my'; PH.wl.open = null; PH.wl.q = ''; phTab('watch'); phTab('watch'); }""")
    await asyncio.sleep(0.4)
    G = "document.querySelector('#phScreen .phrow[data-sym=\"CT:XAUUSD\"]')"
    r = await q("() => { const g = " + G + "; if (!g) return null; const t = c => (g.querySelector(c) || {}).textContent || ''; return [t('.phsell').replace(/\\s/g, ''), t('.phbuy').replace(/\\s/g, ''), t('.phsell .phbig'), t('.phbuy .phbig'), !!g.querySelector('.phone1')]; }")
    check("WL_BOXES: Gold has Sell and Buy boxes with the bid and ask, big digits in .phbig", r == ["4,318.35", "4,318.65", "8.3", "8.6", False], r)
    r = await q("() => [...document.querySelectorAll('#phScreen .phsell, #phScreen .phbuy')].map(b => [b.tagName, Math.round(b.getBoundingClientRect().height), Math.round(b.getBoundingClientRect().width)])")
    check("WL_TOUCH: price boxes are buttons ≥ 44 px tall (52 here) and 110 px wide", len(r) >= 4 and all(x[0] == "BUTTON" and x[1] >= 52 and x[2] == 110 for x in r), r)
    r = await q("() => { const b = document.querySelector('#phScreen .phrow[data-sym=\"BTCUSDT\"]'); return b ? [!!b.querySelector('.phone1'), !!b.querySelector('.phsell, .phbuy')] : null; }")
    check("WL_ONE: Bitcoin shows one price and no boxes", r == [True, False], r)
    r = await q("() => phWlRows('my').map(x => [x.sym, !!x.one])")
    check("WL_ROWS: phWlRows('my') lists your markets, one price only for Bitcoin", r == [["BTCUSDT", True], ["CT:XAUUSD", False], ["CT:EURUSD", False]], r)
    await q("() => { CTT.state = 'closed'; phTick(); }"); await asyncio.sleep(0.3)
    r = await q("() => [...document.querySelectorAll('#phScreen .phrow')].map(x => [x.dataset.sym, !!x.querySelector('.phone1'), !!x.querySelector('.phsell')])")
    check("WL_NOCT: no trading connection, every row shows one price", len(r) == 3 and all(x[1] and not x[2] for x in r), r)
    await q("() => { CTT.state = 'ready'; phTick(); }"); await asyncio.sleep(0.3)
    r = await q("() => [...document.querySelectorAll('#phScreen .phchips button')].map(b => [b.textContent.trim(), Math.round(b.getBoundingClientRect().height)])")
    check("WL_CHIPS: the six chips in order, each ≥ 44 px", [x[0] for x in r] == ["My list", "Forex", "Metals & energy", "Indices", "Crypto", "Bonds"] and all(x[1] >= 44 for x in r), r)
    await pg.tap('#phScreen .phchips [data-chip="fx"]'); await asyncio.sleep(0.3)
    r = await q("() => [...document.querySelectorAll('#phScreen .phrow')].map(x => [x.dataset.sym, chGroup(x.dataset.sym), (MACRO.by[x.dataset.sym] || {}).group])")
    check("WL_CHIPS: Forex lists only forex markets", len(r) >= 20 and all(x[1] == "Forex & CFDs" and x[2] in ("Forex", "Other Forex") for x in r), [len(r), r[:3], [x for x in r if x[2] not in ("Forex", "Other Forex")][:3]])
    await pg.tap('#phScreen .phchips [data-chip="idx"]'); await asyncio.sleep(0.3)
    r = await q("() => [...document.querySelectorAll('#phScreen .phrow')].map(x => chGroup(x.dataset.sym))")
    check("WL_CHIPS: Indices lists only indices", len(r) >= 3 and set(r) == {"Indices"}, r)
    await pg.tap('#phScreen .phchips [data-chip="my"]'); await asyncio.sleep(0.3)
    await pg.tap("#phScreen .phrow[data-sym=\"CT:XAUUSD\"] .phname"); await asyncio.sleep(0.3)
    r = await q("() => { const m = document.querySelector('#phScreen .phrow[data-sym=\"CT:XAUUSD\"] .phmore'); if (!m || m.hidden) return null; return [m.textContent, [...m.querySelectorAll('button')].map(b => b.textContent.trim())]; }")
    check("WL_EXPAND: the row opens with low/high, spread, range used and Chart / Market brief / New order",
          r and all(w in r[0] for w in ["Low", "High", "Spread", "range used"]) and r[1] == ["Chart", "Market brief", "New order"], r)
    await q("() => { window.scrollTo(0, 0); phTick(); phTick(); }"); await asyncio.sleep(0.3)
    r = await q("() => { const m = document.querySelector('#phScreen .phrow[data-sym=\"CT:XAUUSD\"] .phmore'); return [!!m && !m.hidden, PH.wl.open]; }")
    check("WL_KEEP: the opened row stays open across refreshes", r == [True, "CT:XAUUSD"], r)
    await q("() => { CTT.spots[9041] = { bid: 4320.15, ask: 4320.45, at: Date.now() }; window.__wlNode = document.querySelector('#phScreen .phrow[data-sym=\"CT:XAUUSD\"]'); phTick(); }"); await asyncio.sleep(0.2)
    r = await q("() => { const g = document.querySelector('#phScreen .phrow[data-sym=\"CT:XAUUSD\"]'); return [g === window.__wlNode, g.querySelector('.phsell').textContent.replace(/\\s/g, '')]; }")
    check("WL_TICK: a new price updates the row in place", r == [True, "4,320.15"], r)
    await q("() => { window.__po = null; window.phOrder = (s, side) => { window.__po = [s, side]; }; }")
    await pg.tap("#phScreen .phrow[data-sym=\"CT:XAUUSD\"] .phbuy"); await asyncio.sleep(0.2)
    r1 = await q("() => window.__po")
    await q("() => { window.__po = null; }")
    await pg.tap("#phScreen .phrow[data-sym=\"CT:XAUUSD\"] .phmore [data-wla=\"order\"]"); await asyncio.sleep(0.2)
    r2 = await q("() => window.__po")
    check("WL_BOX_TAP: Buy opens the order page on that side (phOrder), and so does New order", r1 == ["CT:XAUUSD", "buy"] and r2 == ["CT:XAUUSD", "buy"], [r1, r2])
    await q("() => { window.__po = null; }")
    await pg.tap("#phScreen .phrow[data-sym=\"CT:XAUUSD\"] .phsell"); await asyncio.sleep(0.2)
    r = await q("() => window.__po")
    check("WL_BOX_TAP: Sell opens the order page on the sell side", r == ["CT:XAUUSD", "sell"], r)
    r = await q("""() => { const c0 = window.cttConnect; window.__cc = 0; window.cttConnect = () => { window.__cc++; return Promise.resolve(); };
      const k0 = CTT.scopeOk; CTT.scopeOk = true; CTT.state = 'closed'; PH.ctTry = 0; phTick(); const a = window.__cc; phTick(); phTick(); const b = window.__cc;
      PH.ctTry = Date.now() - 31e3; phTick(); const c = window.__cc;
      PH.ctTry = Date.now() - 6e3; document.dispatchEvent(new Event('visibilitychange')); const d = window.__cc;
      document.dispatchEvent(new Event('visibilitychange')); const e = window.__cc;
      window.cttConnect = c0; CTT.state = 'ready'; CTT.scopeOk = k0; return [a, b, c, d, e]; }""")
    check("WL_RECONNECT: after a drop the tick reconnects once, not again within 30 s; coming back on screen tries once more", r == [1, 1, 2, 3, 3], r)
    r = await q("""() => { const s0 = window.cttSpec, ws0 = CTT.ws, a0 = CTT.acct; window.__cs = []; window.cttSpec = x => { window.__cs.push(x.symbolId); return Promise.reject(new Error('no')); };
      CTT.ws = {}; delete CTT.specs[9041]; phTick(); phTick(); const a = window.__cs.length;
      CTT.acct = Object.assign({}, a0, { ctidTraderAccountId: 31337 }); phTick(); const b = window.__cs.length;
      window.cttSpec = s0; CTT.ws = ws0; CTT.acct = a0; CTT.specs[9041] = { digits: 2, pip: 2 }; return [a, b, window.__cs]; }""")
    check("WL_SPEC: a symbol's spec is asked once per account (a failure waits), a new account asks again", r == [1, 2, [9041, 9041]], r)
    await pg.tap("#phBell"); await asyncio.sleep(0.4)
    r = await q("() => [document.getElementById('ncDrawer').classList.contains('open'), Math.round(document.getElementById('phBell').getBoundingClientRect().height)]")
    check("WL_BELL: the bell opens the notification drawer", r[0] is True and r[1] >= 44, r)
    await q("() => ncShow(false)"); await asyncio.sleep(0.4)
    r = await q("() => { const b = document.getElementById('phAcct'); return b ? [b.tagName, Math.round(b.getBoundingClientRect().height), /Demo|Live/.test(b.textContent)] : null; }")
    await pg.tap("#phAcct"); await asyncio.sleep(0.3)
    r2 = await q("() => PH.tab")
    check("WL_ACCT: the account chip shows the account and goes to Trade", r and r[0] == "BUTTON" and r[1] >= 44 and r[2] and r2 == "trade", [r, r2])
    r = await q("""() => { const o = { info: CTT.info, pos: CTT.positions, pnl: CTT.pnl };
      CTT.info = { balance: 10374.5, md: 2, ccy: 'USD', at: Date.now() }; CTT.positions = [{ positionId: 1, tradeData: { symbolId: 9041, tradeSide: 1, volume: 10 } }]; CTT.pnl = { 1: 72.5 }; phTab('watch'); phTab('watch');
      const h = document.querySelector('#phScreen .phwlhead h1'), a = document.getElementById('phAcct'), s = document.getElementById('phWlFind'), hr = h.getBoundingClientRect(), ar = a.getBoundingClientRect(), sr = s.getBoundingClientRect();
      const out = [h.scrollWidth <= h.clientWidth, hr.right <= ar.left, ar.right <= sr.left, [...a.querySelectorAll('span')].every(x => x.scrollWidth <= x.clientWidth), a.innerText.replace(/\\s+/g, ' ').trim(), a.getAttribute('aria-label')];
      CTT.info = o.info; CTT.positions = o.pos; CTT.pnl = o.pnl; phTab('watch'); return out; }""")
    check("WL_HEAD_FIT: at 390 px the title, the one-line account chip (equity in whole units; its label has the cents and the open P&L) and search sit side by side, nothing covered", r[:4] == [True, True, True, True] and "10,447" in r[4] and "10,447.00" in (r[5] or "") and "+72.50" in (r[5] or ""), r)
    await q("""() => { const o = window.__ct0; CTT.state = o.state; window.cttSym = o.cttSym; CTT.spots = o.spots; CTT.specs = o.specs; CTT.acct = o.acct; window.phOrder = o.phOrder; CHW = o.chw; phTab('watch'); }""")

async def part4(pg, q):
    print("4) Explore, Journal and Menu screens")
    await q("() => { if (typeof ncClearToasts === 'function') ncClearToasts(); ncShow(false); phTab('explore'); phTab('explore'); }"); await asyncio.sleep(0.4)
    r = await q("() => [...document.querySelectorAll('#phScreen .phtiles [data-ex]')].map(b => [b.tagName, b.innerText.trim(), Math.round(b.getBoundingClientRect().height)])")
    check("EX_TILES: six tiles, these labels in this order, each a button ≥ 44 px", [x[1] for x in r] == ["News", "Calendar", "Fundamentals", "Trading day", "Playbook", "Boards"]
          and all(x[0] == "BUTTON" and x[2] >= 44 for x in r), r)
    r = await q("() => [...document.querySelectorAll('#phScreen .phmk')].map(b => [b.tagName, b.querySelector('.phmkn').textContent.trim()])")
    check("EX_MARKETS: Markets today has Nasdaq 100, US 30, Gold and the dollar index", r == [["BUTTON", "Nasdaq 100"], ["BUTTON", "US 30"], ["BUTTON", "Gold"], ["BUTTON", "Dollar index"]], r)
    r = await q("() => [!!document.getElementById('phExRead'), !!document.getElementById('phExEv'), !!document.getElementById('phExNews'), document.querySelectorAll('#phExRead .phrd').length <= 3]")
    check("EX_BELOW: Today's read (up to 3), the next event and top stories are there", r == [True, True, True, True], r)
    await pg.tap('#phScreen [data-ex="playbook"]'); await asyncio.sleep(0.5)
    r = await q("() => [PH.tab, page, PH.stacks.explore.slice(), document.getElementById('phTitle').textContent]")
    check("EX_TILES: Playbook opens the Playbook page on Explore", r == ["explore", "playbook", ["playbook"], "Playbook"], r)
    await pg.tap("#phBack"); await asyncio.sleep(0.6)
    await pg.tap('#phScreen [data-ex="news"]'); await asyncio.sleep(2.5)
    r = await q("() => { const n = document.querySelector('#fundBody .fnewsp'); return [page, PH.stacks.explore.slice(), n ? Math.round(n.getBoundingClientRect().top) : null]; }")
    check("EX_NEWS: News opens Fundamentals with the headlines in view", r[:2] == ["fund", ["fund"]] and r[2] is not None and -5 <= r[2] <= 200, r)
    await q("() => { phTab('explore'); }"); await asyncio.sleep(0.6)
    await pg.tap('#phScreen [data-ex="boards"]'); await asyncio.sleep(0.4)
    r = await q("() => { " + VIS + " const s = document.getElementById('phBoards'); return [vis(s), [...document.querySelectorAll('#phBoards [data-board]')].map(b => [b.querySelector('.phlil').textContent.trim(), b.dataset.board, Math.round(b.getBoundingClientRect().height)]), PH.layers.map(l => l.name), PH.hist]; }")
    check("EX_BOARDS: Boards opens a sheet listing the 9 boards (each ≥ 44 px), with a Back entry", r[0] is True and [x[:2] for x in r[1]] == [["Overview", "overview"], ["Momentum", "momentum"], ["Day trade", "day"], ["Swing", "swing"], ["Trend starting", "aots"],
          ["Forex overview", "macroov"], ["Forex momentum", "macromomo"], ["Pair picker", "macropair"], ["Stronger market", "macrostr"]] and all(x[2] >= 44 for x in r[1]) and r[2] == ["boards"] and r[3] == 1, r)
    await pg.go_back(); await asyncio.sleep(0.6)
    r = await q("() => { " + VIS + " return [vis(document.getElementById('phBoards')), PH.layers.length, PH.hist, PH.tab, vis(document.getElementById('phScreen'))]; }")
    check("EX_BOARDS: Back closes the sheet and stays on Explore", r == [False, 0, 0, "explore", True], r)
    await pg.tap('#phScreen [data-ex="boards"]'); await asyncio.sleep(0.4)
    await pg.tap('#phBoards [data-board="macroov"]'); await asyncio.sleep(0.6)
    r = await q("() => { " + VIS + " return [vis(document.getElementById('phBoards')), PH.layers.length, page, PH.stacks.explore.slice(), PH.hist]; }")
    check("EX_BOARDS: a board opens its page on Explore and the sheet goes", r == [False, 0, "macroov", ["macroov"], 1], r)
    await q("() => { phTab('explore'); }"); await asyncio.sleep(0.6)
    r = await q("""() => { const now = Date.now(), D = 864e5, ok = { setup: { model: 'NBB' }, session: 'London', pairRiskPct: 1, openAtEntry: 0, stopSrc: 'placed', news: {} };
      const T = (at, x) => ({ ...ok, opened: at - 60e3, closed: at, ...x });
      const a = [T(now - 2 * D), T(now - 2 * D + 1000), T(now - 3 * D), T(now - 3 * D + 1000, { setup: null }), T(now - 40 * D), { ...ok, opened: now - 1000 }];
      return [jnScore(a[0], JN_RULES_DEF), jnScore(a[3], JN_RULES_DEF), jnPlanDays(a, JN_RULES_DEF, now), jnPlanDays([], JN_RULES_DEF, now)]; }""")
    check("JN_PLAN_DAYS: days with a closed trade in 30 days (2), and those where every one scored 100 (1); older and open trades left out", r == [100, 83, {"kept": 1, "of": 2}, {"kept": 0, "of": 0}], r)
    await q("""() => { const now = Date.now(); window.__jn4 = { trades: JN.trades, days: JN.days, open: JN.open, settings: JN.settings, live: JNV.live, view: JNV.view };
      jnRangeMonths('month').forEach(m => { JN.loaded.add(m); JNA.asked.add(m); }); JN.loaded.add(jnMonth(now));
      JN.trades = {}; JN.days = {}; JN.open = {}; JN.settings = {}; JNV.live = true;
      const ok = { pairRiskPct: 1, openAtEntry: 0, stopSrc: 'placed', news: {} };
      JN.trades['ct:live:1:901'] = { ...ok, id: 'ct:live:1:901', sym: 'CT:XAUUSD', name: 'Gold', dir: 'buy', live: true, opened: now - 2000, closed: now - 1000, R: 1.6, net: 54.2, session: 'London', setup: { model: 'NBB', grade: 'A' }, why: 'Waited for the 15m close', month: jnMonth(now) };
      JN.trades['ct:live:1:902'] = { ...ok, id: 'ct:live:1:902', sym: 'CT:EURUSD', name: 'EUR/USD', dir: 'sell', live: true, opened: now - 1800, closed: now - 900, R: -1, net: -20, session: 'Asia', setup: null, month: jnMonth(now) };
      JN.trades['ct:demo:1:903'] = { ...ok, id: 'ct:demo:1:903', sym: 'CT:US30', name: 'US 30', dir: 'buy', live: false, opened: now - 1500, closed: now - 800, R: 3, net: 500, session: 'London', setup: { model: 'NBB' }, why: 'Demo practice', month: jnMonth(now) };
      phTab('journal'); phTab('journal'); }""")
    await asyncio.sleep(0.4)
    r = await q("""() => { const t = s => (document.querySelector(s) || {}).textContent || ''; return [document.querySelectorAll('#phScreen .phjnrow').length,
      [...document.querySelectorAll('#phScreen .phjnrow')].map(b => b.dataset.jt), t('#phScreen .phjnrem'), [...document.querySelectorAll('#phScreen .phjncard')].map(c => c.innerText.replace(/\\s+/g, ' ').trim()),
      t('#phJnDaily').trim(), !!document.querySelector('#phScreen .phjnwork')]; }""")
    check("JN_TAB: today's three trades (live and demo), the no-note reminder, three cards, Daily journal and What's working", r[0] == 3 and set(r[1]) == {"ct:live:1:901", "ct:live:1:902", "ct:demo:1:903"} and "1 trade" in r[2] and "no note" in r[2]
          and len(r[3]) == 3 and r[3] == ["Today · live +34.20", "Kept the plan 0 of 1 day", "Last 30 days +0.3R a trade"] and r[4] == "Daily journal" and r[5], r)
    await q("() => { JNV.live = false; phTab('journal'); }"); await asyncio.sleep(0.3)
    r = await q("() => [document.querySelectorAll('#phScreen .phjnrow').length, [...document.querySelectorAll('#phScreen .phjncard')].map(c => c.innerText.replace(/\\s+/g, ' ').trim())]")
    check("JN_LIVE_DEMO: on Demo the cards count only the demo trade; the list still shows all three", r == [3, ["Today · demo +500.00", "Kept the plan 1 of 1 day", "Last 30 days +3.0R a trade"]], r)
    await q("() => { JNV.live = true; phTab('journal'); }"); await asyncio.sleep(0.3)
    r = await q("() => { const b = document.querySelector('#phScreen .phjnrow[data-jt=\"ct:live:1:902\"]'), d = document.querySelector('#phScreen .phjnrow[data-jt=\"ct:demo:1:903\"]'); return b ? [b.tagName, b.textContent.includes('No note yet'), b.textContent.includes('Sell'), Math.round(b.getBoundingClientRect().height), b.textContent.includes('Demo'), !!d && d.textContent.includes('Demo')] : null; }")
    check("JN_ROW: a trade row is a button with its side and 'No note yet'; demo rows say Demo", r == ["BUTTON", True, True, r and r[3], False, True] and r[3] >= 44, r)
    await pg.tap('#phScreen .phjnrow[data-jt="ct:live:1:901"]'); await asyncio.sleep(0.6)
    r = await q("() => [PH.tab, page, PH.stacks.journal.slice(), JNV.view, decodeURIComponent(location.hash), PH.hist]")
    check("JN_OPEN: a row opens that trade's journal page (#journal/<id>) on Journal", r == ["journal", "journal", ["journal"], "ct:live:1:901", "#journal/ct:live:1:901", 1], r)
    await pg.go_back(); await asyncio.sleep(0.6)
    r = await q("() => { " + VIS + " return [PH.tab, PH.stacks.journal.length, vis(document.getElementById('phScreen')), PH.hist, location.hash]; }")
    check("JN_OPEN: Back returns to the Journal screen", r == ["journal", 0, True, 0, "#journal"], r)
    await pg.tap('#phScreen .phjnrem [data-jnnote]'); await asyncio.sleep(0.6)
    r = await q("() => [page, JNV.view, PH.stacks.journal.slice()]")
    check("JN_NOTE: Add note opens the trade with no note", r == ["journal", "ct:live:1:902", ["journal"]], r)
    await q("() => phTab('journal')"); await asyncio.sleep(0.6)
    await pg.tap("#phJnDaily"); await asyncio.sleep(0.6)
    r = await q("() => [page, JNV.view, decodeURIComponent(location.hash), PH.stacks.journal.slice()]")
    check("JN_DAY: Daily journal opens #journal/day", r == ["journal", "day", "#journal/day", ["journal"]], r)
    await q("() => phTab('journal')"); await asyncio.sleep(0.6)
    await q("() => { phTab('menu'); phTab('menu'); }"); await asyncio.sleep(0.4)
    r = await q("() => document.getElementById('phScreen').onclick")
    check("PH_ONCLICK: the Journal screen's click handler doesn't follow you to Menu", r is None, r)
    r = await q("""() => [[...document.querySelectorAll('#phScreen .phlist [data-mi]')].map(b => [b.tagName, b.querySelector('.phlil').textContent.trim(), Math.round(b.getBoundingClientRect().height)]),
      [...document.querySelectorAll('#phScreen .phtiles [data-mt]')].map(b => [b.innerText.trim(), Math.round(b.getBoundingClientRect().height)]), !!document.querySelector('#phScreen .phacctcard'), !!document.querySelector('#phScreen #phBell')]""")
    want = ["Notifications", "Challenge guard", "Alerts", "All coins", "Sync", "Connections", "Settings", "Log out"]
    check("MENU_ITEMS: the list has Notifications, Challenge guard, Alerts, All coins, Sync, Connections, Settings, Log out (buttons ≥ 44 px)", [x[1] for x in r[0]] == want and all(x[0] == "BUTTON" and x[2] >= 44 for x in r[0]), r[0])
    check("MENU_TILES: account card, bell, and tiles Trading day, Focus this week, Pair picker, Model guide", [x[0] for x in r[1]] == ["Trading day", "Focus this week", "Pair picker", "Model guide"] and all(x[1] >= 44 for x in r[1]) and r[2] and r[3], r[1:])
    r = await q("() => (document.querySelector('#phScreen [data-mi=\"guard\"] .phlis') || {}).textContent")
    check("MENU_GUARD: Challenge guard shows its state", r in ("On", "Off"), r)
    await pg.tap('#phScreen [data-mi="nc"]'); await asyncio.sleep(0.4)
    r = await q("() => document.getElementById('ncDrawer').classList.contains('open')")
    await q("() => ncShow(false)"); await asyncio.sleep(0.4)
    check("MENU_NC: Notifications opens the bell drawer", r is True, r)
    await pg.tap('#phScreen [data-mi="watch"]'); await asyncio.sleep(0.5)
    r = await q("() => [PH.tab, page, PH.stacks.menu.slice()]")
    check("MENU_ALERTS: Alerts opens the Watchlist & alerts page on Menu", r == ["menu", "watch", ["watch"]], r)
    await q("() => phTab('menu')"); await asyncio.sleep(0.6)
    await pg.tap('#phScreen [data-mi="guard"]'); await asyncio.sleep(2.5)
    r = await q("() => { const g = document.getElementById('gdPanel'); return [PH.tab, page, PH.stacks.menu.slice(), g ? Math.round(g.getBoundingClientRect().top) : null, Math.round(window.scrollY), document.documentElement.scrollHeight - innerHeight]; }")
    check("MENU_GUARD: Challenge guard opens Trade on Menu, scrolled to the guard (or as far as the page goes)", r[:3] == ["menu", "trade", ["trade"]] and r[3] is not None and -5 <= r[3] and (r[3] <= 200 or abs(r[4] - r[5]) <= 2), r[:6])
    await q("() => phTab('menu')"); await asyncio.sleep(0.6)
    await pg.tap('#phScreen [data-mi="conn"]'); await asyncio.sleep(0.5)
    r1 = await q("() => [document.getElementById('dlg').open, (document.querySelector('#dlg h3') || {}).textContent, PH.hist]")
    await pg.go_back(); await asyncio.sleep(0.6)
    r2 = await q("() => [document.getElementById('dlg').open, PH.tab, PH.hist]")
    check("MENU_CONN: Connections opens the cTrader dialog, and Back closes it", r1 == [True, "Connect cTrader", 1] and r2 == [False, "menu", 0], [r1, r2])
    await q("() => openCTSettings()"); await asyncio.sleep(0.4)
    await pg.set_viewport_size({"width": 1400, "height": 900}); await asyncio.sleep(0.6)
    r1 = await q("() => [phOn(), document.getElementById('dlg').open]")
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(0.6)
    r2 = await q("() => [phOn(), document.getElementById('dlg').open, PH.hist]")
    await pg.go_back(); await asyncio.sleep(0.6)
    r3 = await q("() => [document.getElementById('dlg').open, PH.hist]")
    check("PH_LEAVE_DLG: rotating out of phone mode keeps the Connect cTrader dialog; back on the phone, Back closes it", r1 == [False, True] and r2 == [True, True, 1] and r3 == [False, 0], [r1, r2, r3])
    sym = await q("() => (MACRO.rows.find(r => r.ct) || {}).symbol || Object.keys(bySym)[0] || null")
    if not sym:
        await q("() => macroScan(true)")
        for _ in range(200):
            sym = await q("() => (MACRO.rows.find(r => r.ct) || {}).symbol || Object.keys(bySym)[0] || null")
            if sym: break
            await asyncio.sleep(0.5)
    await q("() => { phTab('explore'); phTab('explore'); phOpen('macroov'); }")
    await asyncio.sleep(0.5)
    await pg.evaluate("(s) => openDetail(s)", sym); await asyncio.sleep(0.5)
    for _ in range(40):
        if await q("() => CHDLG.on"): break
        await asyncio.sleep(0.25)
    await q("() => chMenu(document.querySelector('#dlg .dhead') || document.getElementById('dlgBody'), [{ k: 'a', l: 'A' }])"); await asyncio.sleep(0.4)
    r1 = await q("() => [document.getElementById('dlg').open, !!document.getElementById('chMenu'), !!(document.getElementById('chMenu') && document.getElementById('chMenu').closest('#dlg')), CHDLG.on, PH.hist]")
    await pg.go_back(); await asyncio.sleep(0.6)
    r2 = await q("() => [document.getElementById('dlg').open, !!document.getElementById('chMenu'), page, PH.hist]")
    await pg.go_back(); await asyncio.sleep(0.6)
    r3 = await q("() => [document.getElementById('dlg').open, page, PH.stacks.explore.slice(), PH.hist]")
    check("DLG_ORDER: with a coin's dialog open, Back closes its chart menu first, then the dialog", r1[:3] == [True, True, True] and r1[4] == 3 and r2 == [True, False, "macroov", 2] and r3 == [False, "macroov", ["macroov"], 1], [sym, r1, r2, r3])
    await q("() => phTab('explore')"); await asyncio.sleep(0.6)
    await q("() => { window.__phAuth4 = localStorage.getItem('finder-auth'); localStorage.removeItem('finder-auth'); try { sessionStorage.removeItem('finder-auth'); } catch (e) {} authApply(); phTab('journal'); }"); await asyncio.sleep(0.4)
    r = await q("() => { " + VIS + " return [authOn(), vis(document.querySelector('#phScreen .authcard')), !!document.querySelector('#phScreen .phjnrem'), document.querySelectorAll('#phScreen .phjnrow').length]; }")
    check("JN_LOGGED_OUT: logged out, Journal shows the login card and no reminder", r == [False, True, False, 0], r)
    await q("() => phTab('menu')"); await asyncio.sleep(0.4)
    r = await q("() => [...document.querySelectorAll('#phScreen .phlist [data-mi] .phlil')].map(x => x.textContent.trim()).pop()")
    check("JN_LOGGED_OUT: logged out, Menu still works and Log out becomes Log in", r == "Log in", r)
    await q("() => { localStorage.setItem('finder-auth', window.__phAuth4); authApply(); const o = window.__jn4; JN.trades = o.trades; JN.days = o.days; JN.open = o.open; JN.settings = o.settings; JNV.live = o.live; JNV.view = o.view; phTab('watch'); }"); await asyncio.sleep(0.4)

async def part5(pg, q):
    print("5) full-screen chart and mini chart")
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(0.4)
    await q("() => { if (typeof ncClearToasts === 'function') ncClearToasts(); ncShow(false); phTab('watch'); phTab('watch'); }"); await asyncio.sleep(0.4)
    r = await q("() => { " + VIS + " const m = document.getElementById('phMini'), o = m && m.querySelector('[data-phm=\"up\"]'); return m ? [vis(m), m.textContent.includes(chName((OVC.on ? OVC.prev : CH).sym)), o ? [o.tagName, o.getAttribute('aria-label'), Math.round(o.getBoundingClientRect().height)] : null, Math.round(m.getBoundingClientRect().bottom) <= Math.round(document.getElementById('phBar').getBoundingClientRect().top)] : null; }")
    check("CH_MINI: the mini chart shows the chart's market above the bar, with a ^ button ≥ 44 px", r and r[0] and r[1] and r[2] and r[2][0] == "BUTTON" and r[2][1] and r[2][2] >= 44 and r[3], r)
    await pg.tap("#phMini"); await asyncio.sleep(3)
    await q("() => { CH.layout = '2c'; CH.max = null; CH.wl = true; chSave(); chApplyLayout(); }"); await asyncio.sleep(0.6)
    r = await q("""() => { """ + VIS + """ const P = chVis()[0], cv = P && P.cv.getBoundingClientRect();
      return [document.body.classList.contains('phchart'), PH.chart && PH.chart.from, page, chVis().length, cv ? [Math.round(cv.width), Math.round(cv.height)] : null, vis(document.getElementById('phMini')), vis(document.getElementById('phBar')),
        vis(document.getElementById('chIndBtn')), vis(document.getElementById('chTools')), vis(document.getElementById('chWL')), CH.layout, JSON.parse(localStorage.getItem('finder-charts')).layout, PH.hist]; }""")
    check("CH_OPEN: tapping the mini chart opens the chart full screen: one pane ≥ 320 × 560, no bar, mini, toolbar or watchlist column", r[0] and r[1] == {"tab": "watch", "page": None} and r[2] == "charts" and r[3] == 1
          and r[4] and r[4][0] >= 320 and r[4][1] >= 560 and r[5:10] == [False, False, False, False, False] and r[12] == 1, r)
    check("CH_LAYOUT_KEPT: the one pane is the phone's view only; the saved layout stays the desktop's", r[10] == "2c" and r[11] == "2c", r[10:12])
    r = await q("() => { " + VIS + " return [...document.querySelectorAll('#phChBar [data-ph]')].map(b => [b.dataset.ph, b.tagName, vis(b), Math.round(b.getBoundingClientRect().height), Math.round(b.getBoundingClientRect().width), b.getAttribute('aria-label') || b.textContent.trim()]); }")
    check("CH_BAR: market, timeframe, drawings, trade and chart menu buttons, each visible and ≥ 44 px, named", [x[0] for x in r] == ["sym", "tf", "draw", "trade", "hub"] and all(x[1] == "BUTTON" and x[2] and x[3] >= 44 and x[4] >= 44 and x[5] for x in r), r)
    r = await q("() => { const b = document.querySelector('#phChBar [data-ph=\"sym\"]'), t = document.querySelector('#phChBar [data-ph=\"tf\"]'); return [b.textContent.includes(chName(CH.sym)), t.textContent.trim() === CH_TFL[chVis()[0].tf]]; }")
    check("CH_BAR: the market pill shows the chart's market and timeframe", r == [True, True], r)
    r = await q("() => { " + VIS + " const b = document.getElementById('phChClose'); return b ? [b.tagName, vis(b), Math.round(b.getBoundingClientRect().height), b.getAttribute('aria-label')] : null; }")
    check("CH_CLOSE_BTN: a ⌄ button (≥ 44 px, named) sits on the chart", r and r[0] == "BUTTON" and r[1] and r[2] >= 44 and r[3], r)
    await q("() => { window.__sh5 = []; window.phSheet = k => window.__sh5.push(k); window.__or5 = window.phOrder; window.phOrder = (s, d) => window.__sh5.push('order:' + s + ':' + d); }")
    for k in ["sym", "tf", "draw", "hub", "trade"]:
        await pg.tap(f'#phChBar [data-ph="{k}"]'); await asyncio.sleep(0.15)
    r = await q("() => { const a = window.__sh5.slice(); delete window.phSheet; window.phOrder = window.__or5; return [a, 'order:' + CH.sym + ':buy']; }")
    check("CH_BAR_WIRED: market, timeframe, drawings and menu ask for their sheet; trade opens the order page on Buy", r[0] == ["sym", "tf", "draw", "hub", r[1]], r)
    r = await q("() => { " + VIS + " const s = document.getElementById('phStrip'); return [vis(s), [...document.querySelectorAll('#phStrip [data-ftool]')].map(b => b.dataset.ftool), (CH.toolFav || []).filter(id => CH_T[id]), [...document.querySelectorAll('#phStrip button')].filter(vis).every(b => b.getBoundingClientRect().height >= 44 && b.getAttribute('aria-label'))]; }")
    check("CH_STRIP: the left strip has the starred drawing tools (buttons ≥ 44 px, named)", r[0] and r[1] == r[2] and len(r[1]) > 0 and r[3], r)
    await pg.tap('#phStrip [data-ftool="trend"]'); await asyncio.sleep(0.2)
    r = await q("() => [chTool, !!document.querySelector('#phStrip [data-ftool=\"trend\"].on')]")
    await q("() => chPickTool('c:' + (CH.cur || 'cross'))")
    check("CH_STRIP: a strip tool picks that drawing tool", r == ["trend", True], r)
    await pg.tap("#phStripHide"); await asyncio.sleep(0.3)
    r = await q("() => { " + VIS + " return [vis(document.getElementById('phStrip')), vis(document.getElementById('phStripShow')), JSON.parse(localStorage.getItem('finder-ph')).strip]; }")
    check("CH_STRIP_HIDE: hiding the strip leaves a show button and is saved", r == [False, True, False], r)
    await pg.reload(); await ready(pg); await asyncio.sleep(0.5)
    await q("() => { if (typeof ncClearToasts === 'function') ncClearToasts(); phTab('watch'); phChartOpen(); }"); await asyncio.sleep(2.5)
    r = await q("() => { " + VIS + " return [document.body.classList.contains('phchart'), vis(document.getElementById('phStrip')), vis(document.getElementById('phStripShow'))]; }")
    check("CH_STRIP_HIDE: still hidden after a reload", r == [True, False, True], r)
    await pg.tap("#phStripShow"); await asyncio.sleep(0.3)
    r = await q("() => { " + VIS + " return [vis(document.getElementById('phStrip')), JSON.parse(localStorage.getItem('finder-ph')).strip]; }")
    check("CH_STRIP_SHOW: the show button brings it back", r == [True, True], r)
    await pg.tap("#phChClose"); await asyncio.sleep(0.6)
    r = await q("() => { " + VIS + " const m = document.getElementById('phMini'), n = (m && m.querySelector('svg path:last-child') || { getAttribute: () => '' }).getAttribute('d') || ''; return [document.body.classList.contains('phchart'), vis(m), (n.match(/[ML]/g) || []).length, PH.hist]; }")
    check("CH_MINI_LINE: back on Watchlist the mini chart draws the pane's last 32 closes", r == [False, True, 32, 0], r)
    await q("() => { phTab('trade'); phTab('trade'); }"); await asyncio.sleep(0.4)
    await pg.tap("#phMini"); await asyncio.sleep(1.5)
    r1 = await q("() => [document.body.classList.contains('phchart'), PH.tab, PH.chart && PH.chart.from]")
    await pg.tap("#phChClose"); await asyncio.sleep(0.6)
    r2 = await q("() => { " + VIS + " return [document.body.classList.contains('phchart'), PH.chart, PH.tab, vis(document.getElementById('phScreen')), document.getElementById('phScreen').dataset.tab, vis(document.getElementById('phBar')), vis(document.getElementById('phMini')), PH.hist]; }")
    check("CH_CLOSE: opened from Trade, ⌄ returns to the Trade tab", r1 == [True, "trade", {"tab": "trade", "page": None}] and r2 == [False, None, "trade", True, "trade", True, True, 0], [r1, r2])
    await q("() => phChartOpen()"); await asyncio.sleep(1)
    await pg.go_back(); await asyncio.sleep(0.6)
    r = await q("() => { " + VIS + " return [document.body.classList.contains('phchart'), PH.chart, PH.tab, vis(document.getElementById('phScreen')), document.getElementById('phScreen').dataset.tab, PH.hist]; }")
    check("CH_BACK: opened from Trade, the phone's Back returns to the Trade tab with the chart closed", r == [False, None, "trade", True, "trade", 0], r)
    await q("() => { phTab('explore'); phTab('explore'); phOpen('playbook'); }"); await asyncio.sleep(0.6)
    await q("() => { window.scrollTo(0, 300); }"); y0 = await q("() => Math.round(window.scrollY)")
    await q("() => phChartOpen()"); await asyncio.sleep(1)
    await pg.tap("#phChClose"); await asyncio.sleep(0.8)
    r = await q("() => { " + VIS + " return [PH.tab, page, PH.stacks.explore.slice(), vis(document.getElementById('phTop')), document.body.classList.contains('phchart'), Math.round(window.scrollY), PH.hist]; }")
    check("CH_FROM_PAGE: opened from Playbook, ⌄ goes back to Playbook where you were", r[:5] == ["explore", "playbook", ["playbook"], True, False] and abs(r[5] - y0) <= 4 and r[6] == 1, [y0, r])
    await q("() => phTab('watch')"); await asyncio.sleep(0.4)
    await q("() => document.querySelector('#phMini [data-phm=\"up\"]').focus()"); await pg.keyboard.press("Enter"); await asyncio.sleep(1)
    r1 = await q("() => [document.body.classList.contains('phchart'), document.activeElement && document.activeElement.id]")
    await pg.keyboard.press("Enter"); await asyncio.sleep(0.6)
    r2 = await q("() => [document.body.classList.contains('phchart'), !!(document.activeElement && document.activeElement.closest('#phMini'))]")
    check("CH_FOCUS: from the keyboard, the mini chart opens the chart with focus on ⌄, and ⌄ gives focus back to the mini chart", r1 == [True, "phChClose"] and r2 == [False, True], [r1, r2])
    await q("() => phChartOpen('CT:XAUUSD')"); await asyncio.sleep(2)
    r = await q("() => [chName(CH.sym), document.querySelector('#phChBar [data-ph=\"sym\"]').textContent.includes('Gold')]")
    check("CH_OPEN_SYM: phChartOpen(sym) opens the chart on that market", r == ["Gold", True], r)
    await pg.set_viewport_size({"width": 1400, "height": 900}); await asyncio.sleep(0.8)
    await q("() => goPage('charts')"); await asyncio.sleep(1.5)
    r = await q("() => { " + VIS + " return [phOn(), [...document.body.classList].filter(c => /^ph/.test(c)), CH.layout, chVis().length, document.querySelectorAll('#chGrid .chpane').length, vis(document.getElementById('chIndBtn')), vis(document.getElementById('chTools')), vis(document.getElementById('chFavBar')) || !!document.getElementById('chFavBar').hidden, !!document.getElementById('chFavBar').closest('.chbar'), vis(document.getElementById('phChBar')), vis(document.getElementById('phMini'))]; }")
    check("CH_DESKTOP: leaving phone mode puts back the desktop layout (2 panes), toolbar and favorites bar; no phone chart chrome", r == [False, [], "2c", 2, 2, True, True, True, True, False, False], r)
    await q("() => { CH.layout = '1'; chSave(); }")
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(0.8)
    r = await q("() => [phOn(), PH.chart, document.body.classList.contains('phchart')]")
    check("CH_DESKTOP: back on the phone, the chart isn't stuck open", r[0] is True and r[1] is None and r[2] is False, r)
    await q("() => phTab('watch')"); await asyncio.sleep(0.4)

async def part6(pg, q):
    print("6) chart sheets: market, timeframe, drawings, chart menu")
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(0.4)
    await q("() => { if (typeof ncClearToasts === 'function') ncClearToasts(); ncShow(false); phTab('watch'); phTab('watch'); }"); await asyncio.sleep(0.4)
    await pg.wait_for_function("() => CT.state === 'ready'", timeout=30000)
    await q("() => phChartOpen('CT:EURUSD')"); await asyncio.sleep(2.5)
    SH = VIS + " const sh = document.getElementById('phSheet'), rows = sel => [...document.querySelectorAll('#phSheet ' + sel)].filter(vis), big = sel => rows(sel).every(b => b.tagName === 'BUTTON' && b.getBoundingClientRect().height >= 44 && b.getBoundingClientRect().width >= 44);"
    # market
    await pg.tap('#phChBar [data-ph="sym"]'); await asyncio.sleep(0.5)
    r = await q("() => { " + SH + " const p = sh && sh.querySelector('[role=\"dialog\"]'); return [PH.sheet, vis(sh), document.activeElement && document.activeElement.id, rows('.phsrow').length, big('.phsrow'), big('.phchips button'), [...document.querySelectorAll('#phSheet .phssec')].map(x => x.textContent.trim()), p && p.getAttribute('aria-modal'), PH.hist]; }")
    check("SH_SYM_OPEN: the market sheet opens with the search field focused, Recent first, rows and chips ≥ 44 px", r[0] == "sym" and r[1] and r[2] == "phShQ" and r[3] > 5 and r[4] and r[5] and r[6][:1] == ["Recent"] and r[7] == "true" and r[8] == 2, r)
    await pg.fill("#phShQ", "gold"); await asyncio.sleep(0.4)
    r = await q("() => [...document.querySelectorAll('#phSheet .phsrow')].map(b => b.dataset.name).slice(0, 3)")
    check("SH_SYM_SEARCH: typing filters the list (Gold first)", r[:1] == ["Gold"], r)
    await pg.tap('#phSheet .phsrow[data-name="Gold"]'); await asyncio.sleep(1.5)
    r = await q("() => { " + VIS + " return [chName(CH.sym), PH.sheet, vis(document.getElementById('phSheet')), document.body.classList.contains('phchart'), PH.hist]; }")
    check("SH_SYM: picking Gold sets the chart's market and closes the sheet", r == ["Gold", None, False, True, 1], r)
    # timeframe
    await pg.tap('#phChBar [data-ph="tf"]'); await asyncio.sleep(0.5)
    r = await q("() => { " + SH + " return [PH.sheet, rows('[data-range]').map(b => b.textContent.trim()), rows('[data-fav] [data-tf]').map(b => b.dataset.tf), big('[data-range]'), big('[data-tf]'), document.querySelector('#phSheet h2').textContent]; }")
    check("SH_TF_OPEN: Today / This week / 1 month / 3 months, then the default favorites, all ≥ 44 px", r[0] == "tf" and r[1] == ["Today", "This week", "1 month", "3 months"] and r[2] == ["1m", "5m", "15m", "1h", "4h", "1d"] and r[3] and r[4] and r[5] == "Timeframe", r)
    await pg.locator('#phSheet [data-tf="1h"]').first.tap(); await asyncio.sleep(1.5)
    r = await q("() => [chVis()[0].tf, chActP().tf, PH.sheet, document.querySelector('#phChBar [data-ph=\"tf\"]').textContent.trim()]")
    check("SH_TF: tapping 1H sets the active pane to 1h and closes the sheet", r == ["1h", "1h", None, "1H"], r)
    await pg.tap('#phChBar [data-ph="tf"]'); await asyncio.sleep(0.4)
    await pg.locator('#phSheet [data-tf="30m"]').first.dispatch_event("pointerdown"); await asyncio.sleep(0.75)
    await pg.locator('#phSheet [data-tf="30m"]').first.dispatch_event("pointerup"); await asyncio.sleep(0.2)
    r = await q("() => [JSON.parse(localStorage.getItem('finder-ph')).tfFav, PH.sheet, [...document.querySelectorAll('#phSheet [data-fav] [data-tf]')].map(b => b.dataset.tf), chVis()[0].tf]")
    check("SH_TF_FAV: holding 30m stars it (saved in finder-ph tfFav), the sheet stays and the timeframe doesn't change", r[0] and "30m" in r[0] and r[1] == "tf" and "30m" in r[2] and r[3] == "1h", r)
    await pg.locator('#phSheet [data-fav] [data-tf="30m"]').dispatch_event("pointerdown"); await asyncio.sleep(0.75)
    await pg.locator('#phSheet [data-tf="30m"]').first.dispatch_event("pointerup"); await asyncio.sleep(0.2)
    r = await q("() => JSON.parse(localStorage.getItem('finder-ph')).tfFav")
    check("SH_TF_FAV: holding it again takes the star off", r == ["1m", "5m", "15m", "1h", "4h", "1d"], r)
    await q("() => { window.__dr = []; window.__dr0 = window.dkRange; window.dkRange = k => { window.__dr.push(k); }; }")
    await pg.tap('#phSheet [data-range="5D"]'); await asyncio.sleep(0.3)
    r = await q("() => { const a = window.__dr.slice(); window.dkRange = window.__dr0; return [a, PH.sheet]; }")
    check("SH_TF_RANGE: This week shows the last 5 trading days (dkRange 5D) and closes the sheet", r == [["5D"], None], r)
    # drawings
    await pg.tap('#phChBar [data-ph="draw"]'); await asyncio.sleep(0.5)
    r = await q("() => { " + SH + " return [PH.sheet, rows('[data-dtab]').map(b => b.textContent.trim()), rows('[data-tool]').length, big('[data-tool]'), big('[data-dtab]'), getComputedStyle(document.querySelector('#phSheet .phtools')).gridTemplateColumns.split(' ').length]; }")
    check("SH_DRAW_OPEN: tabs Lines / Fib and shapes / Trade tools / Text and marks and a 3-column grid of tools ≥ 44 px", r[0] == "draw" and r[1] == ["Lines", "Fib and shapes", "Trade tools", "Text and marks"] and r[2] >= 6 and r[3] and r[4] and r[5] == 3, r)
    await pg.tap('#phSheet [data-tool="trend"]'); await asyncio.sleep(0.3)
    r = await q("() => [chTool, PH.sheet]")
    await q("() => chPickTool('c:' + (CH.cur || 'cross'))")
    check("SH_DRAW: tapping Trend line picks the trend line tool and closes the sheet", r == ["trend", None], r)
    await pg.tap("#phStripAll"); await asyncio.sleep(0.4)
    await pg.tap('#phSheet [data-dtab="Fib and shapes"]'); await asyncio.sleep(0.3)
    await pg.locator('#phSheet [data-tool="fibext"]').dispatch_event("pointerdown"); await asyncio.sleep(0.75)
    await pg.locator('#phSheet [data-tool="fibext"]').dispatch_event("pointerup"); await asyncio.sleep(0.2)
    r = await q("() => [CH.toolFav.includes('fibext'), !!document.querySelector('#phStrip [data-ftool=\"fibext\"]'), !!document.querySelector('#phSheet [data-tool=\"fibext\"] .phstar'), PH.sheet, chTool]")
    check("SH_DRAW_STAR: holding a tool stars it and it shows in the strip; the sheet stays", r == [True, True, True, "draw", "cursor"], r)
    await pg.locator('#phSheet [data-tool="fibext"]').dispatch_event("pointerdown"); await asyncio.sleep(0.75)
    await pg.locator('#phSheet [data-tool="fibext"]').dispatch_event("pointerup"); await asyncio.sleep(0.2)
    r = await q("() => [CH.toolFav.includes('fibext'), !!document.querySelector('#phStrip [data-ftool=\"fibext\"]')]")
    check("SH_DRAW_STAR: holding it again takes it off the strip", r == [False, False], r)
    await pg.fill("#phShDQ", "fib"); await asyncio.sleep(0.3)
    r = await q("() => [...document.querySelectorAll('#phSheet [data-tool]')].map(b => b.dataset.tool)")
    check("SH_DRAW_SEARCH: searching finds tools across the tabs", "fib" in r and "fibext" in r and "trend" not in r, r)
    # chart menu
    await q("() => phSheet('hub')"); await asyncio.sleep(0.4)
    r = await q("() => { " + SH + " return [PH.sheet, rows('.phssec').map(x => x.textContent.trim()), rows('[data-hub]').map(b => (b.querySelector('.phtl') || { textContent: b.dataset.hub }).textContent.trim()), big('[data-hub]'), (document.querySelector('#phSheet [data-hub=\"order\"]') || {}).textContent]; }")
    want = ["order", "Day forecast", "Sessions", "Market brief", "News and sit-out", "Show Sell/Buy", "Indicators", "Compare", "Alerts", "Bar replay", "Chart type", "Object tree", "Scripts", "Snapshot", "Journal this trade", "Chart settings"]
    check("SH_HUB_OPEN: the chart menu has the trade button, On this chart, Tools and More (all ≥ 44 px)", r[0] == "hub" and r[1] == ["On this chart", "Tools", "More"] and r[2][1:] == want[1:] and r[3] and "Trade on" in (r[4] or ""), r)
    fc = await q("() => [dfCfg().on, document.getElementById('chFc').getAttribute('aria-pressed'), document.querySelector('#phSheet [data-hub=\"fc\"]').getAttribute('aria-checked')]")
    await pg.tap('#phSheet [data-hub="fc"]'); await asyncio.sleep(0.3)
    r = await q("() => [dfCfg().on, document.getElementById('chFc').getAttribute('aria-pressed'), document.querySelector('#phSheet [data-hub=\"fc\"]').getAttribute('aria-checked'), PH.sheet]")
    check("SH_HUB: Day forecast toggles the #chFc switch (the sheet stays, the switch shows it)", r == [not fc[0], str(not fc[0]).lower(), str(not fc[0]).lower(), "hub"] and fc[1] == fc[2] == str(fc[0]).lower(), [fc, r])
    await pg.tap('#phSheet [data-hub="fc"]'); await asyncio.sleep(0.2)
    s0 = await q("() => (CH.ind || []).some(I => I.type === 'sess' && !I.hide)")
    await pg.tap('#phSheet [data-hub="sess"]'); await asyncio.sleep(0.3)
    r = await q("() => [(CH.ind || []).some(I => I.type === 'sess' && !I.hide), document.querySelector('#phSheet [data-hub=\"sess\"]').getAttribute('aria-checked')]")
    check("SH_HUB_SESS: Sessions switches the sessions boxes", r == [not s0, str(not s0).lower()], [s0, r])
    await pg.tap('#phSheet [data-hub="sess"]'); await asyncio.sleep(0.2)
    sb = await q("() => PH.sbOn")
    await pg.tap('#phSheet [data-hub="sb"]'); await asyncio.sleep(0.2)
    r = await q("() => [PH.sbOn, JSON.parse(localStorage.getItem('finder-ph')).sbOn, document.querySelector('#phSheet [data-hub=\"sb\"]').getAttribute('aria-checked')]")
    check("SH_HUB_SB: Show Sell/Buy flips PH.sbOn and saves it", r == [not sb, not sb, str(not sb).lower()], [sb, r])
    await pg.tap('#phSheet [data-hub="sb"]'); await asyncio.sleep(0.2)
    await q("() => { window.__rp = 0; window.__rp0 = window.rpEnter; window.rpEnter = () => { window.__rp++; }; }")
    await pg.tap('#phSheet [data-hub="rp"]'); await asyncio.sleep(0.3)
    r = await q("() => { const n = window.__rp; window.rpEnter = window.__rp0; return [n, PH.sheet]; }")
    check("SH_HUB: Bar replay closes the sheet and calls rpEnter", r == [1, None], r)
    await asyncio.sleep(0.4); await q("() => phSheet('hub')"); await asyncio.sleep(0.4)
    await pg.tap('#phSheet [data-hub="ind"]'); await asyncio.sleep(0.8)
    r = await q("() => [PH.sheet, !!document.getElementById('chModBg'), !!document.getElementById('chIndQ'), PH.hist]")
    check("SH_HUB_IND: Indicators closes the sheet and opens the indicators dialog", r == [None, True, True, 2], r)
    await pg.go_back(); await asyncio.sleep(0.6)
    r = await q("() => [!!document.getElementById('chModBg'), document.body.classList.contains('phchart'), PH.hist]")
    check("SH_HUB_IND: Back closes the dialog and leaves the chart open", r == [False, True, 1], r)
    await q("() => phSheet('hub')"); await asyncio.sleep(0.4)
    await pg.tap('#phSheet [data-hub="obj"]'); await asyncio.sleep(0.4)
    r = await q("() => { " + SH + " return [PH.sheet, document.querySelector('#phSheet h2').textContent, !!document.querySelector('#phSheet .chot'), rows('[data-shback]').length]; }")
    check("SH_HUB_OBJ: Object tree shows in the sheet with a way back to the menu", r == ["hub", "Object tree", True, 1], r)
    await pg.tap('#phSheet [data-shback]'); await asyncio.sleep(0.3)
    r = await q("() => document.querySelector('#phSheet h2').textContent")
    check("SH_HUB_OBJ: back goes to the chart menu", r == "Chart menu", r)
    # scrim, ×, Back, a tab
    await q("() => phSheetClose()"); await asyncio.sleep(0.4)
    await pg.tap('#phChBar [data-ph="tf"]'); await asyncio.sleep(0.4)
    await pg.touchscreen.tap(195, 40); await asyncio.sleep(0.5)
    r = await q("() => { " + VIS + " return [PH.sheet, vis(document.getElementById('phSheet')), document.body.classList.contains('phchart'), PH.hist]; }")
    check("SH_SCRIM: tapping the scrim closes the sheet; the chart stays", r == [None, False, True, 1], r)
    await pg.tap('#phChBar [data-ph="hub"]'); await asyncio.sleep(0.4)
    await pg.tap("#phSheet .phshead [data-shx]"); await asyncio.sleep(0.4)
    r = await q("() => [PH.sheet, PH.hist, document.activeElement && document.activeElement.dataset.ph]")
    check("SH_X: the × closes the sheet and gives focus back to the button that opened it", r == [None, 1, "hub"], r)
    await pg.tap('#phChBar [data-ph="sym"]'); await asyncio.sleep(0.4)
    await pg.go_back(); await asyncio.sleep(0.6)
    r = await q("() => { " + VIS + " return [PH.sheet, vis(document.getElementById('phSheet')), document.body.classList.contains('phchart'), PH.hist]; }")
    check("SH_BACK: the phone's Back closes the sheet and leaves the chart open", r == [None, False, True, 1], r)
    await pg.tap('#phChBar [data-ph="draw"]'); await asyncio.sleep(0.4)
    await q("() => phTab('trade')"); await asyncio.sleep(0.6)
    r = await q("() => { " + VIS + " return [PH.sheet, vis(document.getElementById('phSheet')), document.body.classList.contains('phchart'), PH.tab, PH.hist]; }")
    check("PH_SHEET_TAB: with a sheet open, the Trade tab closes the sheet and leaves the chart", r == [None, False, False, "trade", 0], r)
    await q("() => phTab('watch')"); await asyncio.sleep(0.4)

TR_FAKE = r"""() => {                            // two cTrader positions, one pending order and one MEXC position; every trading call goes to a spy, nothing leaves the page
  window.__t7 = { state: CTT.state, acct: CTT.acct, info: CTT.info, pos: CTT.positions, ord: CTT.orders, pnl: CTT.pnl, specs: CTT.specs, spots: CTT.spots, byId: CTT.byId, live: CTT.live,
    req: window.cttReq, ref: window.cttRefresh, mreq: window.mxtReq, mref: window.mxtRefresh, mxp: MXT.positions, mxo: MXT.orders, phOrder: window.phOrder, jo: window.phJnOpen };
  localStorage.setItem('finder-mexc-trade', JSON.stringify({ key: 'mk', secret: 'ms' }));
  window.__calls = []; window.__mx = [];
  window.__seen7 = [[], []];                     // every call of the part, for TR_ONLY
  const READ = [51, 2100, 2102, 2112, 2114, 2116, 2121, 2124, 2127, 2129, 2133, 2134, 2137, 2139, 2145, 2149, 2187];   // reads other parts of the app may make meanwhile (the journal's deals)
  window.cttReq = (t, p) => { if (!READ.includes(t)) { window.__calls.push([t, p]); window.__seen7[0].push(t); } return Promise.resolve({}); };
  window.mxtReq = (m, path, p) => { if (m !== 'GET') { window.__mx.push([m, path, p]); window.__seen7[1].push(path + (p && p.type ? ':' + p.type : '')); } return Promise.resolve({}); };
  window.cttRefresh = async () => {}; window.mxtRefresh = async () => {};
  CH.cs = Object.assign({}, CH.cs || {}, { feedFollow: false });   // the fake trading account has no candles of its own: prices stay on the price account
  CTT.state = 'ready'; CTT.live = false; CTT.acct = { ctidTraderAccountId: 9, traderLogin: 4417, brokerTitleShort: 'Pepperstone' };
  CTT.info = { balance: 10374.5, md: 2, ccy: 'USD', at: Date.now() };
  CTT.byId = Object.assign({}, CTT.byId, { 41: { symbolId: 41, symbolName: 'XAUUSD' }, 42: { symbolId: 42, symbolName: 'US30' } });
  CTT.specs = Object.assign({}, CTT.specs, { 41: { lotSize: 100, step: 10, min: 10, digits: 2, pip: 2 }, 42: { lotSize: 100, step: 10, min: 10, digits: 1, pip: 0 } });
  CTT.spots = Object.assign({}, CTT.spots, { 41: { bid: 4318.35, ask: 4318.65, at: Date.now() }, 42: { bid: 47988.0, ask: 47990.0, at: Date.now() } });
  CTT.positions = [
    { positionId: 77, price: 47912.0, stopLoss: 47862.0, takeProfit: 48050.5, usedMargin: 41220, moneyDigits: 2, swap: -42, commission: -150, tradeData: { symbolId: 42, tradeSide: 1, volume: 100, openTimestamp: Date.now() - 3600e3 } },
    { positionId: 78, price: 4322.10, stopLoss: 4331.0, takeProfit: 4301.2, usedMargin: 8640, moneyDigits: 2, swap: 0, commission: -70, tradeData: { symbolId: 41, tradeSide: 2, volume: 10, openTimestamp: Date.now() - 7200e3 } }];
  CTT.orders = [{ orderId: 501, orderType: 2, limitPrice: 4331.0, tradeData: { symbolId: 41, tradeSide: 2, volume: 10, openTimestamp: Date.now() - 600e3 } }];
  CTT.pnl = { 77: 38, 78: 34.5 };
  MXT.positions = [{ positionId: 9001, symbol: 'BTC_USDT', positionType: 1, holdVol: 12, holdAvgPrice: 77000, openType: 1, unrealised: 5.5, createTime: Date.now() - 900e3 }]; MXT.orders = [];
  PH.tr.seg = 'pos'; phTab('trade'); phTab('trade'); return true; }"""
TR_SW = r"""([key, dx]) => {                     // a finger dragged across a position row (pointer events, as a touch screen sends them)
  const row = document.querySelector(`#phTrList .phtrrow[data-key="${key}"]`), f = row.querySelector('.phtrfront'), b = f.getBoundingClientRect(), y = b.top + b.height / 2, x0 = b.left + b.width * 0.85;
  const ev = (t, x) => f.dispatchEvent(new PointerEvent(t, { bubbles: true, cancelable: true, pointerId: 7, pointerType: 'touch', isPrimary: true, clientX: x, clientY: y, button: 0 }));
  ev('pointerdown', x0); for (let i = 1; i <= 8; i++) ev('pointermove', x0 + dx * i / 8); ev('pointerup', x0 + dx); return true; }"""
CF = VIS + " const cf = document.getElementById('phConf'), cfOn = vis(cf), cfText = cfOn ? cf.querySelector('.phctext').textContent : null;"
DT = VIS + " const dt = document.getElementById('phDet'), dtOn = vis(dt), btn = k => dt && dt.querySelector(`[data-pd=\"${k}\"]`);"
async def part7(pg, q):
    print("7) Trade tab: account box, positions, swipe, details, confirm")
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(0.3)
    await q("() => { if (typeof ncClearToasts === 'function') ncClearToasts(); ncShow(false); }")
    await q(TR_FAKE); await asyncio.sleep(0.4)
    # rows: both venues, with side, lots and P&L
    r = await q("() => [...document.querySelectorAll('#phTrList .phtrrow')].map(x => [x.dataset.key, x.querySelector('.phtrsd').textContent.trim(), x.querySelector('.phtrr b').textContent.trim()])")
    check("TR_ROWS: two cTrader rows and one MEXC row, each with side, lots and P&L", r == [["pos:77", "Buy 1.00", "+38.00"], ["pos:78", "Sell 0.10", "+34.50"], ["mxp:9001", "Long 12 contracts", "+5.50"]], r)
    r = await q("() => { const b = document.getElementById('phTrBox'); return b ? b.textContent.replace(/\\s+/g, ' ') : ''; }")
    check("TR_BOX: equity, balance, margin, free and level", all(w in r for w in ["Equity", "10,447.00", "+72.50", "Balance", "10,374.50", "Margin", "498.60", "Free", "9,948.40", "Level", "2,095%"]), r)
    r = await q("() => { const p = CTT.positions[1], m = p.usedMargin; delete p.usedMargin; phTick(); const t = document.getElementById('phTrBox').textContent.replace(/\\s+/g, ' '); p.usedMargin = m; phTick(); return t; }")
    check("TR_BOX: a position without its margin shows — for margin, free and level (not $0.00)", "Margin—" in r and "Free—" in r and "Level—" in r and "498.60" not in r, r)
    r = await q("() => [...document.querySelectorAll('#phTrSeg button')].map(b => [b.textContent.trim(), b.getAttribute('aria-pressed'), Math.round(b.getBoundingClientRect().height)])")
    check("TR_SEG: Positions (3) | Orders (1) | History, each ≥ 44 px", [x[:2] for x in r] == [["Positions (3)", "true"], ["Orders (1)", "false"], ["History", "false"]] and all(x[2] >= 44 for x in r), r)
    # swipe: past 60 px shows Edit and Close; a full swipe only opens them
    await q(f"() => ({TR_SW})(['pos:78', -40])"); await asyncio.sleep(0.3)
    r0 = await q("() => [PH.tr.swiped, document.querySelector('#phTrList .phtrrow[data-key=\"pos:78\"] .phtracts').hidden]")
    await q(f"() => ({TR_SW})(['pos:78', -360])"); await asyncio.sleep(0.3)
    r = await q("() => { " + VIS + " const row = document.querySelector('#phTrList .phtrrow[data-key=\"pos:78\"]'); return [PH.tr.swiped, [...row.querySelectorAll('.phtracts button')].filter(vis).map(b => [b.textContent.trim(), Math.round(b.getBoundingClientRect().height) >= 44]), row.querySelector('.phtrfront').style.transform, window.__calls.length, !!document.querySelector('#phConf:not([hidden])')]; }")
    check("TR_SWIPE: a short drag does nothing; a full swipe shows Edit and Close (≥ 44 px) and closes nothing", r0 == [None, True] and r[0] == "pos:78" and r[1] == [["Edit", True], ["Close", True]] and "-" in r[2] and r[3] == 0 and r[4] is False, [r0, r])
    await pg.tap('#phTrList .phtrrow[data-key="pos:78"] [data-tra="close"]'); await asyncio.sleep(0.3)
    r = await q("() => { " + CF + " return [cfOn, cfText, [...cf.querySelectorAll('button:not(.phcscrim)')].map(b => b.textContent.trim()), window.__calls.length]; }")
    check("TR_SWIPE: Close asks first (Close … Sell 0.10 at about +34.50?) and sends nothing yet", r[0] and "Sell 0.10" in r[1] and "at about +34.50?" in r[1] and r[1].startswith("Close ") and r[2] == ["Cancel", "Close"] and r[3] == 0, r)
    await pg.tap('#phConf [data-pc="ok"]'); await asyncio.sleep(0.4)
    r = await q("() => window.__calls")
    check("TR_SWIPE: confirming sends exactly one 2111 with the full volume", r == [[2111, {"ctidTraderAccountId": 9, "positionId": 78, "volume": 10}]], r)
    # Close → Cancel sends nothing (from the details sheet)
    await q("() => { window.__calls = []; }")
    await pg.tap('#phTrList .phtrrow[data-key="pos:77"] .phtrfront'); await asyncio.sleep(0.4)
    r = await q("() => { " + DT + " return [dtOn, PH.tr.det, (dt.querySelector('h2') || {}).textContent, [...dt.querySelectorAll('.phdgrid .phdk')].map(x => x.textContent.trim()), (btn('close') || {}).textContent, PH.layers.map(l => l.name)]; }")
    check("TR_DETAIL: a tap opens the details: the grid and Close position · +38.00", r[0] and r[1] == "pos:77" and "Buy 1.00" in (r[2] or "") and r[3] == ["Entry", "Now", "Points", "Stop", "Target", "Swap", "Commission", "Gross", "Position ID"] and "Close position · +38.00" in (r[4] or "") and r[5] == ["detail"], r)
    r = await q("() => { " + DT + " return ['edit', 'be', 'half', 'chart', 'close', 'x'].map(k => { const b = btn(k); return b ? [b.tagName, Math.round(b.getBoundingClientRect().height) >= 44] : null; }); }")
    check("TR_DETAIL_TOUCH: Edit, Move stop to entry, Close half, Open chart, Close and × are buttons ≥ 44 px", all(x == ["BUTTON", True] for x in r), r)
    await pg.tap('#phDet [data-pd="close"]'); await asyncio.sleep(0.3)
    r1 = await q("() => { " + CF + " return [cfOn, cfText]; }")
    await pg.tap('#phConf .phcno'); await asyncio.sleep(0.4)
    r = await q("() => { " + CF + DT.replace(VIS, "") + " return [cfOn, dtOn, window.__calls.length, PH.layers.map(l => l.name)]; }")
    check("TR_CANCEL: Close → Cancel sends nothing and the details stay", r1[0] and r == [False, True, 0, ["detail"]], [r1, r])
    # close half: volume 100, step 10 → 50
    await pg.tap('#phDet [data-pd="half"]'); await asyncio.sleep(0.3)
    r1 = await q("() => { " + CF + " return cfText; }")
    await pg.tap('#phConf [data-pc="ok"]'); await asyncio.sleep(0.4)
    r = await q("() => window.__calls")
    check("TR_HALF: Close half asks, then one 2111 with 50 of 100", r1 and "half" in r1.lower() and r == [[2111, {"ctidTraderAccountId": 9, "positionId": 77, "volume": 50}]], [r1, r])
    # a second Close half while the first is still on its way: greyed out, nothing more sent
    await asyncio.sleep(0.5)
    await q("() => { window.__calls = []; window.__fast = window.cttReq; window.cttReq = (t, p) => t === 2111 ? new Promise(res => setTimeout(() => res(window.__fast(t, p)), 900)) : window.__fast(t, p); }")
    await pg.tap('#phDet [data-pd="half"]'); await asyncio.sleep(0.3); await pg.tap('#phConf [data-pc="ok"]'); await asyncio.sleep(0.15)
    r1 = await q("() => { " + DT + " return [btn('half').disabled, btn('half').textContent, btn('close').disabled, btn('be').disabled, btn('edit').disabled]; }")
    r2 = await q("""async () => { """ + VIS + """ const out = await Promise.race([phCloseHalf('pos:77'), new Promise(r => setTimeout(() => r('asked'), 300))]); const c = document.getElementById('phConf'), on = vis(c);
      if (on) c.querySelector('[data-pc="ok"]').click(); return [out, on, (document.getElementById('phDetMsg') || {}).textContent]; }""")
    await asyncio.sleep(1.4)
    r = await q("() => window.__calls")
    r3 = await q("() => { window.cttReq = window.__fast; " + DT + " return btn('half').disabled; }")
    check("TR_BUSY: two quick Close half: the trade's actions grey out while the first is on its way, the second asks nothing; one 2111 in all",
          r1[0] is True and "Sending" in r1[1] and r1[2:] == [True, True, True] and r2[0] is False and r2[1] is False and "Still sending" in (r2[2] or "") and len(r) == 1 and r[0][0] == 2111 and r3 is False, [r1, r2, r, r3])
    # move stop to entry: greyed out until price is past the entry
    await q("() => { window.__calls = []; CTT.spots[42] = { bid: 47900.0, ask: 47902.0, at: Date.now() }; phTick(); }"); await asyncio.sleep(0.3)
    r1 = await q("() => { " + DT + " const b = btn('be'); return [b.disabled, b.textContent]; }")
    await q("() => { CTT.spots[42] = { bid: 47988.0, ask: 47990.0, at: Date.now() }; phTick(); }"); await asyncio.sleep(0.3)
    r2 = await q("() => { " + DT + " return btn('be').disabled; }")
    await pg.tap('#phDet [data-pd="be"]'); await asyncio.sleep(0.3)
    r3 = await q("() => { " + CF + " return cfText; }")
    await pg.tap('#phConf [data-pc="ok"]'); await asyncio.sleep(0.4)
    r = await q("() => window.__calls")
    check("TR_BE: below the entry on a Buy it's greyed out; above, one 2110 with the stop at the entry and the target kept",
          r1[0] is True and "entry" in r1[1].lower() and r2 is False and r3 and "entry" in r3.lower() and r == [[2110, {"ctidTraderAccountId": 9, "positionId": 77, "stopLoss": 47912.0, "takeProfit": 48050.5}]], [r1, r2, r3, r])
    await asyncio.sleep(0.3)
    r1 = await q("() => { const p = CTT.positions.find(x => x.positionId === 77); p.stopLoss = 47950.0; phTick(); " + DT + " return [btn('be').disabled, btn('be').textContent]; }")
    r2 = await q("() => { const p = CTT.positions.find(x => x.positionId === 77); p.stopLoss = 47912.0; phTick(); " + DT + " return [btn('be').disabled, btn('be').textContent]; }")
    r3 = await q("async () => { const p = CTT.positions.find(x => x.positionId === 77); p.stopLoss = 47950.0; const o = await Promise.race([phStopToEntry('pos:77'), new Promise(r => setTimeout(() => r('asked'), 300))]); p.stopLoss = 47862.0; phTick(); return [o, window.__calls.length]; }")
    check("TR_BE: a stop already past the entry in the trade's favour (or at it) is never moved back: greyed out, says why, sends nothing",
          r1[0] is True and "past the entry already" in r1[1] and r2[0] is True and "at the entry already" in r2[1] and r3 == [False, 1], [r1, r2, r3])
    # edit stop & target: a stop on the wrong side sends nothing
    await q("() => { window.__calls = []; }")
    await pg.tap('#phDet [data-pd="edit"]'); await asyncio.sleep(0.3)
    r1 = await q("() => [document.getElementById('phDetSl').value, document.getElementById('phDetTp').value]")
    await pg.fill("#phDetSl", "48000"); await pg.tap('#phDet [data-pd="save"]'); await asyncio.sleep(0.3)
    r = await q("() => { " + CF + " return [cfOn, (document.getElementById('phDetMsg') || {}).textContent, window.__calls.length]; }")
    check("TR_EDIT: prefilled; a stop above the price on a Buy shows a plain message and sends nothing", r1 == ["47862.0", "48050.5"] and r[0] is False and "below" in (r[1] or "") and r[2] == 0, [r1, r])
    await pg.fill("#phDetSl", "47950,5"); await pg.fill("#phDetTp", "48100"); await pg.tap('#phDet [data-pd="save"]'); await asyncio.sleep(0.3)
    r1 = await q("() => { " + CF + " return cfText; }")
    await pg.tap('#phConf .phcno'); await asyncio.sleep(0.3)
    await pg.fill("#phDetSl", "47,950"); await pg.tap('#phDet [data-pd="save"]'); await asyncio.sleep(0.3)
    r = await q("() => { " + CF + " return [cfOn, (document.getElementById('phDetMsg') || {}).textContent, window.__calls.length]; }")
    check("TR_EDIT: a decimal comma reads as a decimal (47950,5 → 47950.5); 47,950 could be read two ways, so it says so and sends nothing",
          r1 and "stop to 47,950.5 " in r1 and r[0] is False and "two ways" in (r[1] or "") and r[2] == 0, [r1, r])
    await q("() => { CTT.positions.find(x => x.positionId === 77).trailingStopLoss = true; }")
    await pg.fill("#phDetSl", "47950"); await pg.fill("#phDetTp", "48100"); await pg.tap('#phDet [data-pd="save"]'); await asyncio.sleep(0.3)
    r1 = await q("() => { " + CF + " return cfText; }")
    await pg.tap('#phConf [data-pc="ok"]'); await asyncio.sleep(0.4)
    r = await q("() => { delete CTT.positions.find(x => x.positionId === 77).trailingStopLoss; return window.__calls; }")
    check("TR_EDIT: a right-side stop and target ask, then one 2110 that keeps the trailing stop on", r1 and r == [[2110, {"ctidTraderAccountId": 9, "positionId": 77, "stopLoss": 47950.0, "takeProfit": 48100.0, "trailingStopLoss": True}]], [r1, r])
    # 3: the account changes while a check is open
    await asyncio.sleep(0.4); await q("() => { window.__calls = []; window.__acct7 = CTT.acct; }")
    await pg.tap('#phDet [data-pd="close"]'); await asyncio.sleep(0.3)
    r1 = await q("() => { " + CF + " const on = cfOn; CTT.acct = Object.assign({}, CTT.acct, { ctidTraderAccountId: 10 }); document.querySelector('#phConf [data-pc=\"ok\"]').click(); return on; }")
    await asyncio.sleep(0.4)
    r = await q("() => [window.__calls.length, (document.getElementById('phDetMsg') || {}).textContent]")
    await q("() => { CTT.acct = window.__acct7; }")
    await pg.tap('#phDet [data-pd="half"]'); await asyncio.sleep(0.3)
    await q("() => { CTT.acct = Object.assign({}, CTT.acct, { ctidTraderAccountId: 10 }); phTick(); }"); await asyncio.sleep(0.3)
    r2 = await q("() => { " + CF + " const o = [cfOn, window.__calls.length]; CTT.acct = window.__acct7; phTick(); return o; }")
    check("TR_ACCT: the account switches while a check is open: OK sends nothing and says why; a refresh closes the check", r1 is True and r[0] == 0 and "account changed" in (r[1] or "") and r2 == [False, 0], [r1, r, r2])
    # MEXC: no stop or part-close call, so those are greyed out
    await q("() => { window.__calls = []; phDetail('mxp:9001'); }"); await asyncio.sleep(0.3)
    r = await q("() => { " + DT + " return ['edit', 'be', 'half'].map(k => [btn(k).disabled, /MEXC/.test(btn(k).textContent)]).concat([[btn('close').disabled, false]]); }")
    check("TR_MEXC: on a MEXC trade Edit, Move stop to entry and Close half are greyed out and say why; Close works", r == [[True, True], [True, True], [True, True], [False, False]], r)
    await pg.tap('#phDet [data-pd="close"]'); await asyncio.sleep(0.3); await pg.tap('#phConf [data-pc="ok"]'); await asyncio.sleep(0.4)
    r = await q("() => [window.__calls.length, window.__mx.map(x => [x[1], x[2].positionId, x[2].vol, x[2].type])]")
    check("TR_MEXC: Close sends MEXC's own close for the whole position", r == [0, [["/api/v1/private/order/create", 9001, 12, 5]]], r)
    # close half too small to split
    await q("() => { window.__mx = []; phDetail('pos:78'); }"); await asyncio.sleep(0.3)
    r = await q("() => { " + DT + " const b = btn('half'); return [b.disabled, b.textContent]; }")
    check("TR_HALF: a volume equal to the minimum can't be split (greyed out, says so)", r[0] is True and "too small to split" in r[1].lower(), r)
    # the position closes elsewhere while its details are open
    await q("() => { CTT.positions = CTT.positions.filter(p => p.positionId !== 78); phTick(); }"); await asyncio.sleep(0.3)
    r = await q("() => { " + DT + " return [dtOn, PH.tr.det, PH.layers.map(l => l.name)]; }")
    check("PH_DETAIL_GONE: the position goes away, its details close", r == [False, None, []], r)
    await q("() => { window.__p78 = { positionId: 78, price: 4322.10, stopLoss: 4331.0, takeProfit: 4301.2, usedMargin: 8640, moneyDigits: 2, tradeData: { symbolId: 41, tradeSide: 2, volume: 10, openTimestamp: Date.now() - 7200e3 } }; CTT.positions.push(window.__p78); phTick(); phDetail('pos:78'); }"); await asyncio.sleep(0.3)
    await pg.tap('#phDet [data-pd="close"]'); await asyncio.sleep(0.3)
    await q("() => { CTT.positions = CTT.positions.filter(p => p.positionId !== 78); phTick(); }"); await asyncio.sleep(0.4)
    r = await q("() => { " + CF + DT.replace(VIS, "") + " return [cfOn, dtOn, window.__calls.length, PH.layers.map(l => l.name)]; }")
    check("PH_DETAIL_GONE: with its Close check open, the check and the sheet close and nothing is sent", r == [False, False, 0, []], r)
    CTT_BACK = "() => { CTT.positions.push(window.__p78); phTick(); }"
    await q(CTT_BACK); await asyncio.sleep(0.3)
    await q("() => { phDetail('pos:77'); PH.ctTry = Date.now(); CTT.state = 'closed'; phTick(); }"); await asyncio.sleep(0.3)
    r = await q("() => { " + DT + " return [dtOn, PH.tr.det, PH.layers.length, document.getElementById('toast').textContent]; }")
    await q("() => { CTT.state = 'ready'; phTick(); }"); await asyncio.sleep(0.3)
    check("PH_DETAIL_DROP: the broker connection drops, the details close and say why", r[:3] == [False, None, 0] and "Lost the connection" in r[3], r)
    # Back: details close; a check closes as Cancel
    await q("() => phDetail('pos:77')"); await asyncio.sleep(0.4)
    await pg.go_back(); await asyncio.sleep(0.6)
    r = await q("() => { " + DT + " return [dtOn, PH.tr.det, PH.layers.length, PH.tab]; }")
    check("TR_BACK: the phone's Back closes the details and stays on Trade", r == [False, None, 0, "trade"], r)
    await q("() => phDetail('pos:77')"); await asyncio.sleep(0.4)
    await pg.tap('#phDet [data-pd="close"]'); await asyncio.sleep(0.4)
    await pg.go_back(); await asyncio.sleep(0.6)
    r = await q("() => { " + CF + DT.replace(VIS, "") + " return [cfOn, dtOn, window.__calls.length, PH.layers.map(l => l.name)]; }")
    check("TR_BACK: Back on the check answers Cancel: nothing sent, the details stay", r == [False, True, 0, ["detail"]], r)
    await q("() => { window.__cp = phConfirm('Test?', 'Yes'); window.__cr = null; window.__cp.then(v => { window.__cr = v; }); }"); await asyncio.sleep(0.3)
    await q("() => phTab('watch')"); await asyncio.sleep(0.4)
    r = await q("() => { " + CF + DT.replace(VIS, "") + " return [window.__cr, cfOn, dtOn, PH.layers.length]; }")
    check("TR_CONFIRM_TAB: a tab tap answers a pending check with no (false) and closes the sheet", r == [False, False, False, 0], r)
    await q("() => { PH.tr.seg = 'pos'; phTab('trade'); }"); await asyncio.sleep(0.4)
    # close all lists every trade
    await q("() => { window.__calls = []; window.__mx = []; document.querySelector('#phTrList [data-tra=\"all\"]').click(); }"); await asyncio.sleep(0.3)
    r = await q("() => { " + CF + " return [cfOn, cfText, (document.querySelector('#phConf [data-pc=\"ok\"]') || {}).textContent]; }")
    lines = (r[1] or "").split("\n")
    check("TR_ALL: Close all lists every trade first", r[0] and len(lines) == 4 and "Buy 1.00" in lines[1] and "Sell 0.10" in lines[2] and "Long 12 contracts" in lines[3] and "3" in (r[2] or ""), r)
    await pg.tap('#phConf [data-pc="ok"]'); await asyncio.sleep(0.8)
    r = await q("() => [window.__calls.map(c => [c[0], c[1].positionId, c[1].volume]), window.__mx.map(x => x[2].positionId)]")
    check("TR_ALL: confirming closes each one: two 2111 and MEXC's close", r == [[[2111, 77, 100], [2111, 78, 10]], [9001]], r)
    # orders: Cancel asks, then 2108
    await q("() => { window.__calls = []; window.__mx = []; }")
    await pg.tap('#phTrSeg [data-seg="ord"]'); await asyncio.sleep(0.3)
    r1 = await q("() => [...document.querySelectorAll('#phTrList .phtrrow')].map(x => [x.dataset.key, x.textContent.replace(/\\s+/g, ' ').trim()])")
    await pg.tap('#phTrList .phtrrow[data-key="ord:501"] [data-tra="cancel"]'); await asyncio.sleep(0.3)
    r2 = await q("() => { " + CF + " return cfText; }")
    await q("() => { const b = document.querySelector('#phConf [data-pc=\"ok\"]'); b.click(); b.click(); }"); await asyncio.sleep(0.4)
    r = await q("() => window.__calls")
    check("TR_DBL: a double tap on OK sends once", r == [[2108, {"ctidTraderAccountId": 9, "orderId": 501}]], r)
    check("TR_ORDERS: the pending order with its distance; Cancel asks, then one 2108", len(r1) == 1 and "Sell limit 0.10" in r1[0][1] and "away" in r1[0][1] and r2 and "Cancel" in r2 and r == [[2108, {"ctidTraderAccountId": 9, "orderId": 501}]], [r1, r2, r])
    # history from the journal
    await q("""() => { const now = Date.now(); window.__jn7 = ['t7a', 't7b'];
      JN.trades.t7a = { id: 't7a', sym: 'CT:XAUUSD', name: 'Gold', dir: 'buy', opened: now - 7200e3, closed: now - 3600e3, net: 12.5, live: false, why: 'Clean break' };
      JN.trades.t7b = { id: 't7b', sym: 'CT:US30', name: 'US 30', dir: 'sell', opened: now - 5400e3, closed: now - 1800e3, net: -8, live: false };
      window.__jo = null; window.phJnOpen = id => { window.__jo = id; }; }""")
    await pg.tap('#phTrSeg [data-seg="hist"]'); await asyncio.sleep(0.3)
    r = await q("() => [...document.querySelectorAll('#phTrList [data-jt]')].filter(x => ['t7a', 't7b'].includes(x.dataset.jt)).map(x => [x.dataset.jt, x.textContent.replace(/\\s+/g, ' ').trim()])")
    await q("() => document.querySelector('#phTrList [data-jt=\"t7b\"]').click()"); await asyncio.sleep(0.2)
    r2 = await q("() => window.__jo")
    check("TR_HIST: closed trades with P&L and Note added / No note yet; a tap opens its journal trade",
          len(r) == 2 and r[0][0] == "t7b" and "No note yet" in r[0][1] and "−8.00" in r[0][1] and "Note added" in r[1][1] and "+12.50" in r[1][1] and r2 == "t7b", [r, r2])
    await q("() => { delete JN.trades.t7a; delete JN.trades.t7b; window.phJnOpen = window.__t7.jo; PH.tr.seg = 'pos'; phTab('trade'); phTab('trade'); }"); await asyncio.sleep(0.3)
    # the guard line
    await q("""() => { window.__gd7 = { rules: GD.rules, read: GD.read, state: GD.state };
      GD.rules = { c7: { id: 'c7', on: true, confirmed: true, acctId: 9, venue: 'ct', start: 10000, target: 1000, daily: { pct: 5 }, max: { amount: 1000, type: 'static' }, lossBuffer: 0 } };
      GD.state = {}; GD.read = { c7: { at: Date.now(), eq: 10088, bal: 10050, floors: { daily: 9900, max: 9000, dailyAmt: 500 }, targetAt: 11000, fresh: true, dist: { target: 912, daily: 188, max: 1088 }, pct: { target: 8.8, daily: 62.4, max: 0 } } }; phTick(); }""")
    await asyncio.sleep(0.3)
    r = await q("() => { const g = document.querySelector('#phTrBox .phtrgd'); return g ? g.textContent.replace(/\\s+/g, ' ').trim() : null; }")
    r3 = await q("""() => { GD.rules.c7.max = { pct: 10, type: 'static' }; GD.rules.c7.daily = { amount: 2500 };
      GD.read.c7 = Object.assign({}, GD.read.c7, { eq: 9300, floors: { daily: 7500, max: 9000, dailyAmt: 2500 }, dist: { target: 1700, daily: 1800, max: 300 } }); phTick();
      const g = document.querySelector('#phTrBox .phtrgd'); return g ? g.textContent.replace(/\\s+/g, ' ').trim() : null; }""")
    check("TR_GUARD: a max loss set as a percentage: the room is out of start − its floor ($300 of $1,000)", r3 and "loss room" in r3 and "300" in r3 and "1,000" in r3, r3)
    await q("() => { GD.rules = { _all: { on: false }, c7: GD.rules.c7 }; phTick(); }"); await asyncio.sleep(0.3)
    r2 = await q("() => !!document.querySelector('#phTrBox .phtrgd')")
    await q("() => { const g = window.__gd7; GD.rules = g.rules; GD.read = g.read; GD.state = g.state; phTick(); }")
    check("TR_GUARD: with the guard on, the guard line shows the loss room; paused, no line", r and "Guard on" in r and "loss room" in r and "188" in r and "500" in r and r2 is False, [r, r2])
    # only close, amend and cancel were ever sent
    calls = await q("() => window.__seen7")
    check("TR_ONLY: every trading call this part sent was 2110, 2111 or 2108 (MEXC: close and cancel only); reads aside", calls is not None and set(calls[0]) <= {2110, 2111, 2108} and set(calls[1]) <= {"/api/v1/private/order/create:5", "/api/v1/private/order/cancel"} and 2110 in calls[0] and 2111 in calls[0] and 2108 in calls[0], calls)
    # logged out: no call can run
    await q("() => { window.__calls = []; window.__mx = []; window.__phAuth7 = localStorage.getItem('finder-auth'); localStorage.removeItem('finder-auth'); try { sessionStorage.removeItem('finder-auth'); } catch (e) {} authApply(); }"); await asyncio.sleep(0.3)
    r = await q("""async () => { """ + VIS + """ const st = CTT.state; CTT.state = 'ready'; const out = [phDetail('pos:77'), await Promise.race([phTrClose('pos:77'), new Promise(r => setTimeout(() => r('hung'), 800))]),
        await Promise.race([phCloseHalf('pos:77'), new Promise(r => setTimeout(() => r('hung'), 800))]), await Promise.race([phStopToEntry('pos:77'), new Promise(r => setTimeout(() => r('hung'), 800))]),
        await Promise.race([phCloseAll(), new Promise(r => setTimeout(() => r('hung'), 800))])];
      const res = [out, vis(document.getElementById('phConf')), window.__calls.length + window.__mx.length, !!document.querySelector('#phScreen .authcard'), document.querySelectorAll('#phScreen .phtrrow').length]; CTT.state = st; return res; }""")
    check("TR_LOGGEDOUT: logged out, nothing opens or asks and no call is sent; Trade shows the login card", r == [[False, False, False, False, False], False, 0, True, 0], r)
    await q("() => { localStorage.setItem('finder-auth', window.__phAuth7); authApply(); }"); await asyncio.sleep(0.3)
    await q("""() => { const o = window.__t7; CTT.state = o.state; CTT.acct = o.acct; CTT.info = o.info; CTT.positions = o.pos; CTT.orders = o.ord; CTT.pnl = o.pnl; CTT.specs = o.specs; CTT.spots = o.spots; CTT.byId = o.byId; CTT.live = o.live;
      window.cttReq = o.req; window.cttRefresh = o.ref; window.mxtReq = o.mreq; window.mxtRefresh = o.mref; MXT.positions = o.mxp; MXT.orders = o.mxo; window.phOrder = o.phOrder;
      localStorage.removeItem('finder-mexc-trade'); phTab('watch'); }""")

OR_VIS = VIS + " const po = document.getElementById('phOrder'), poOn = vis(po), go = document.getElementById('phOrdGo'), goOn = vis(go), no = document.getElementById('phOrdNo'), noOn = vis(no), v = id => (document.getElementById(id) || {}).value;"
OR_STATE = "() => { " + OR_VIS + """ return { on: poOn, side: TR.side, sl: v('trSL'), tp: v('trTP'), size: v('trSize'), go: goOn ? go.textContent.trim() : null, bg: goOn ? getComputedStyle(go).backgroundColor : null,
  dis: goOn ? go.disabled : null, no: noOn ? no.textContent.replace(/\\s+/g, ' ').trim() : null, layers: PH.layers.map(l => l.name), sent: window.__calls.filter(c => c[0] === 2106).length, sub: window.__sub.length,
  chk: (document.getElementById('phOrdChecks') || {}).textContent || '', inPage: !!(po && po.contains(document.getElementById('trSL'))) }; }"""
async def part8(pg, q):
    print("8) New order page and the chart's Sell/Buy bar")
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(0.3)
    await q("() => { if (typeof ncClearToasts === 'function') ncClearToasts(); ncShow(false); }")
    await q(TR_FAKE); await asyncio.sleep(0.3)
    await q("""() => { CTT.symbols = Object.assign({}, CTT.symbols, { [ctNorm('US30')]: { symbolId: 42, symbolName: 'US30' } });
      CTT.spots[42] = { bid: 47985.8, ask: 47990.2, at: Date.now() };
      window.__sub = []; window.__trs8 = window.trSubmit; window.trSubmit = () => { window.__sub.push([TR.side, TR.type, $('trSize').value]); return Promise.resolve(); };
      const mk = dfMk('CT:US30'); window.__mk8 = mk; window.__df8 = DF.by[mk];
      DF.by[mk] = { mk, key: tdKey(Date.now()), sym: 'CT:US30', o: 47954.6, M: 120, lv: dfLevels(47954.6, 120), at: Date.now(), last: 47988, err: null, name: 'US 30' };
      window.__dfs8 = DF.by[mk];
      phTab('watch'); trSetSym('CT:US30'); $('trSize').value = '0.50'; return true; }""")
    # OR_FILL: stop at the day open, target the edge, the blue button. The button names the market as the whole app does (chName: CT:US30 is "Dow Jones")
    nm = await q("() => trName('CT:US30')")
    await q("() => window.phOrder('CT:US30', 'buy')"); await asyncio.sleep(0.4)
    r = await q(OR_STATE)
    check("OR_FILL: the page opens on Buy with the stop at the day open (47954.6), the target at the edge (48074.6), the ticket's own fields moved in",
          r["on"] and r["side"] == "buy" and near(float(r["sl"] or 0), 47954.6) and near(float(r["tp"] or 0), 48074.6) and r["inPage"] and r["layers"] == ["order"], r)
    check(f"OR_FILL: the button reads Buy 0.50 {nm} at market, blue, and nothing is sent", r["go"] == f"Buy 0.50 {nm} at market" and r["bg"] == "rgb(47, 111, 237)" and r["dis"] is False and r["sent"] == 0 and r["sub"] == 0, r)
    r = await q("() => { " + VIS + " const p = document.getElementById('phOrder'); return [...p.querySelectorAll('button')].filter(vis).filter(b => b.getBoundingClientRect().height < 44).map(b => b.textContent.trim() || b.getAttribute('aria-label')); }")
    check("OR_TOUCH: every button on the order page is at least 44 px tall", r == [], r)
    r = await q("() => [...document.querySelectorAll('#phOrder [data-po=\"tp\"]')].map(b => [b.textContent.replace(/\\s+/g, ' ').trim(), b.getAttribute('aria-pressed')])")
    check("OR_CHIPS: Halfway / Edge / Stretch with their prices, Edge pressed", len(r) == 3 and r[0][0].startswith("Halfway") and "48,014.6" in r[0][0] and r[1][0].startswith("Edge") and r[1][1] == "true" and r[2][0].startswith("Stretch"), r)
    await pg.tap('#phOrder [data-po="tp"][data-k="s"]'); await asyncio.sleep(0.2)
    r = await q(OR_STATE)
    check("OR_CHIPS: Stretch moves the target to 48134.6", near(float(r["tp"] or 0), 48134.6), r)
    # OR_SWITCH
    await pg.tap('#phOrder [data-po="sell"]'); await asyncio.sleep(0.3)
    r = await q(OR_STATE)
    r2 = await q("() => [document.querySelector('#phOrder [data-po=\"sell\"]').getAttribute('aria-pressed'), document.querySelector('#phOrder [data-po=\"buy\"]').getAttribute('aria-pressed')]")
    check("OR_SWITCH: Sell flips the side, recalculates (stop 48014.6, target 47894.6) and turns the button red",
          r["side"] == "sell" and near(float(r["sl"] or 0), 48014.6) and near(float(r["tp"] or 0), 47894.6) and r["go"] == f"Sell 0.50 {nm} at market" and r["bg"] == "rgb(184, 38, 58)" and r2 == ["true", "false"] and r["sent"] == 0, [r, r2])
    await pg.tap('#phOrder [data-po="buy"]'); await asyncio.sleep(0.2)
    # lots − / + and limit
    await pg.tap('#phOrder [data-po="plus"]'); await asyncio.sleep(0.2)
    r1 = await q("() => $('trSize').value")
    await pg.tap('#phOrder [data-po="minus"]'); await asyncio.sleep(0.2)
    r2 = await q("() => $('trSize').value")
    await pg.tap('#phOrder #trType [data-type="limit"]'); await asyncio.sleep(0.2)
    await pg.fill("#trPrice", "47900"); await asyncio.sleep(0.2)
    r = await q(OR_STATE)
    check("OR_TYPE: − / + step the lots (0.60, 0.50); Limit adds the price and the button says Buy limit … at the price (the stop moves below the 47,900 entry, so the button is usable)",
          r1 == "0.60" and r2 == "0.50" and r["go"] == f"Buy limit 0.50 {nm} at 47,900.0" and r["dis"] is False and 0 < float(r["sl"] or 0) < 47900 and r["sent"] == 0, [r1, r2, r])
    await pg.tap('#phOrder #trType [data-type="market"]'); await asyncio.sleep(0.2)
    # OR_SEND: the button calls trSubmit once
    await pg.tap("#phOrdGo"); await asyncio.sleep(0.3)
    r = await q(OR_STATE)
    check("OR_SEND: the button calls trSubmit once, on Buy at market with 0.50 lots, and sends nothing itself", r["sub"] == 1 and r["sent"] == 0 and r["on"], [r, await q("() => window.__sub")])
    # the real trSubmit (with cttReq spied): the first tap only asks again, the second sends one 2106
    await q("() => { window.trSubmit = window.__trs8; window.__calls = []; TR.armed = 0; }")
    await pg.tap("#phOrdGo"); await asyncio.sleep(0.7)            # past the 500 ms double-tap gap (OR_DBLTAP)
    r1 = await q(OR_STATE)
    await pg.tap("#phOrdGo"); await asyncio.sleep(0.6)
    r = await q("() => window.__calls.filter(c => c[0] === 2106)")
    check("OR_SEND: through the Trade page's trSubmit: the first tap asks once more (nothing sent), the second sends exactly one 2106",
          r1["sent"] == 0 and r1["go"] and r1["go"] != f"Buy 0.50 {nm} at market" and len(r) == 1 and r[0][1]["symbolId"] == 42 and r[0][1]["tradeSide"] == 1 and r[0][1]["volume"] == 50, [r1, r])
    # OR_DBLTAP: a quick double tap (two taps 60 ms apart) only arms; a tap after the gap still confirms
    await asyncio.sleep(0.6); await q("() => { window.__calls = []; TR.armed = 0; TR.busy = false; phOrdPaint(); }")
    await q("() => new Promise(res => { const b = document.getElementById('phOrdGo'); b.click(); setTimeout(() => { b.click(); setTimeout(res, 300); }, 60); })")
    r1 = await q("() => [window.__calls.filter(c => c[0] === 2106).length, TR.armed > Date.now()]")
    await asyncio.sleep(0.4); await pg.tap("#phOrdGo"); await asyncio.sleep(0.6)
    r2 = await q("() => window.__calls.filter(c => c[0] === 2106).length")
    check("OR_DBLTAP: a double tap within 100 ms arms the order but sends no 2106; a tap after the 500 ms gap sends exactly one", r1 == [0, True] and r2 == 1, [r1, r2])
    # OR_FCLATE: the forecast lands after the order was armed with no stop: it fills the levels and disarms, so the next tap asks again instead of sending
    await asyncio.sleep(0.6); await q("() => { window.__calls = []; TR.armed = 0; TR.busy = false; delete DF.by[window.__mk8]; DF.tried[window.__mk8] = Date.now() + 3600e3; window.phOrder('CT:US30', 'buy'); }"); await asyncio.sleep(0.7)   # past the 600 ms after opening (OR_OPENTAP)
    r0 = await q(OR_STATE)
    await pg.tap("#phOrdGo"); await asyncio.sleep(0.3)
    r1 = await q("() => [window.__calls.filter(c => c[0] === 2106).length, TR.armed > Date.now()]")
    await q("() => { DF.by[window.__mk8] = window.__dfs8; window.__dfs8.at = Date.now(); phOrdPaint(); }")
    r2 = await q("() => [$('trSL').value, $('trTP').value, TR.armed > Date.now()]")
    await asyncio.sleep(0.6); await pg.tap("#phOrdGo"); await asyncio.sleep(0.4)
    r3 = await q("() => [window.__calls.filter(c => c[0] === 2106).length, TR.armed > Date.now()]")
    check("OR_FCLATE: armed with no stop, then the forecast fills the stop and target: the order is disarmed and the next tap re-arms (no 2106)",
          r0["sl"] == "" and r1 == [0, True] and r2[0] == "47954.6" and r2[1] == "48074.6" and r2[2] is False and r3 == [0, True], [r0["sl"], r1, r2, r3])
    await q("() => { window.trSubmit = () => { window.__sub.push([TR.side, TR.type, $('trSize').value]); return Promise.resolve(); }; window.__calls = []; window.__sub = []; TR.armed = 0; TR.busy = false; }")
    await asyncio.sleep(0.6)
    # OR_SIT
    await q("() => { window.__sf8 = window.sitFor; window.sitFor = () => ({ state: 'careful', msg: 'US CPI in 30 min: careful until 10:30 PM.', short: 'Careful · CPI 30m', win: { title: 'CPI', label: 'CPI' }, until: Date.now() + 3600e3, also: [] }); }")
    await asyncio.sleep(1.3)
    r = await q(OR_STATE)
    await q("() => { window.sitFor = () => ({ state: 'sit', msg: 'Fed week: sit out until Thu 2:00 AM.', short: 'Sit out · Fed week', win: { label: 'Fed week' }, until: Date.now() + 3600e3, also: [] }); phOrdPaint(); }")
    r2 = await q(OR_STATE)
    await q("() => { window.sitFor = window.__sf8; phOrdPaint(); }")
    check("OR_SIT: a careful window shows in the checks box (by itself, on the page's tick), and a sit-out says Sit out", "Careful" in r["chk"] and "CPI" in r["chk"] and "Sit out" in r2["chk"] and r2["sent"] == 0, [r["chk"], r2["chk"]])
    check("OR_RULES: the checks box has a line on your rules", "Your rules" in r["chk"], r["chk"])
    # OR_GUARD: the stop's share of the guard's loss room
    await q("""() => { window.__gd8 = { rules: GD.rules, read: GD.read, state: GD.state };
      GD.rules = { c8: { id: 'c8', on: true, confirmed: true, acctId: 9, venue: 'ct', start: 10000, target: 1000, daily: { pct: 5 }, max: { amount: 1000, type: 'static' }, lossBuffer: 0 } };
      GD.state = {}; GD.read = { c8: { at: Date.now(), eq: 10088, bal: 10050, floors: { daily: 9900, max: 9000, dailyAmt: 500 }, targetAt: 11000, fresh: true } }; phOrdPaint(); }""")
    r = await q(OR_STATE)
    await q("() => { const g = window.__gd8; GD.rules = g.rules; GD.read = g.read; GD.state = g.state; phOrdPaint(); }")
    check("OR_GUARD: with a guard on, the checks box says how much of its loss room the stop uses", "Guard" in r["chk"] and "188" in r["chk"] and "loss room" in r["chk"], r["chk"])
    # PH_ORDER_DROP
    await q("() => { CTT.state = 'closed'; }"); await asyncio.sleep(1.3)
    r = await q(OR_STATE)
    await q("() => { const b = document.getElementById('phOrdGo'); if (b) b.click(); }"); await asyncio.sleep(0.2)
    r2 = await q("() => [window.__sub.length, window.__calls.filter(c => c[0] === 2106).length, !!document.querySelector('#phOrdNo [data-po=\"connect\"]')]")
    check("PH_ORDER_DROP: cTrader drops while the page is open: Connect cTrader to trade, a Connect button, no send button, nothing sent",
          r["on"] and r["no"] and "Connect cTrader to trade" in r["no"] and r["go"] is None and r2 == [0, 0, True], [r, r2])
    await q("() => { CTT.state = 'ready'; phOrdPaint(); }"); await asyncio.sleep(0.2)
    r = await q(OR_STATE)
    check("PH_ORDER_DROP: back to ready, the button is back", r["go"] == f"Buy 0.50 {nm} at market" and r["no"] is None, r)
    # OR_REPLAY
    await q("() => { RP.on = true; phOrdPaint(); }")
    r = await q(OR_STATE)
    await q("() => document.getElementById('phOrdGo').click()"); await asyncio.sleep(0.2)
    r2 = await q("() => [window.__sub.length, window.__calls.filter(c => c[0] === 2106).length]")
    await q("() => { RP.on = false; phOrdPaint(); }")
    check("OR_REPLAY: in bar replay the button is greyed out, says so, and a tap sends nothing", r["dis"] is True and "replay" in (r["go"] or "").lower() and r2 == [0, 0], [r, r2])
    # OR_PARK: closing puts the ticket back on the Trade page
    await pg.tap('#phOrder [data-po="back"]'); await asyncio.sleep(0.4)
    r = await q("() => { " + OR_VIS + " const tp = document.getElementById('tradePage'); return [poOn, ['trSize', 'trSL', 'trTP', 'trType', 'trPrice', 'trWarn'].every(id => tp.contains(document.getElementById(id))), PH.layers.map(l => l.name), document.body.classList.contains('phord')]; }")
    check("OR_PARK: back closes the page and every moved part of the ticket is back on the Trade page", r == [False, True, [], False], r)
    # OR_BACK: from the chart's trade pill, the phone's Back returns to the chart
    await q("() => phChartOpen('CT:US30')"); await asyncio.sleep(0.8)
    await pg.tap('#phChBar [data-ph="trade"]'); await asyncio.sleep(0.4)
    r1 = await q(OR_STATE)
    await pg.go_back(); await asyncio.sleep(0.6)
    r = await q("() => { " + OR_VIS + " const tp = document.getElementById('tradePage'); return [poOn, document.body.classList.contains('phchart'), !!PH.chart, tp.contains(document.getElementById('trSize')), window.__sub.length, window.__calls.filter(c => c[0] === 2106).length, PH.layers.length]; }")
    check("OR_BACK: opened from the chart's trade pill (Buy), the phone's Back closes it: the chart shows, the ticket is parked, nothing sent",
          r1["on"] and r1["side"] == "buy" and r == [False, True, True, True, 0, 0, 0], [r1, r])
    # SB_BAR
    await q("() => { PH.sbOn = true; phSbSync(); }"); await asyncio.sleep(0.3)
    r = await q("() => { " + VIS + """ const b = document.getElementById('phSB'); return [vis(b), document.body.classList.contains('phsbon'), b && b.querySelector('[data-sb="sell"]').textContent.replace(/\\s+/g, ''), b && b.querySelector('[data-sb="buy"]').textContent.replace(/\\s+/g, ''),
      b && b.querySelector('[data-sb="lots"]').textContent.trim(), b ? [...b.querySelectorAll('button')].every(x => x.getBoundingClientRect().height >= 44) : null,
      b ? Math.round(document.getElementById('chPage').getBoundingClientRect().bottom - b.getBoundingClientRect().top) : null]; }""")
    check("SB_BAR: the chart shows Sell (bid) · lots · Buy (ask) from the live prices, ≥ 44 px, above the bottom pills and clear of the chart",
          r[0] and r[1] and "47,985.8" in r[2] and r[2].startswith("Sell") and "47,990.2" in r[3] and r[3].startswith("Buy") and r[4] == "0.50" and r[5] and r[6] <= 0, r)
    await pg.tap('#phSB [data-sb="sell"]'); await asyncio.sleep(0.4)
    r = await q(OR_STATE)
    check("SB_BAR: tapping Sell opens the order page on Sell and sends nothing", r["on"] and r["side"] == "sell" and r["sent"] == 0 and r["sub"] == 0, r)
    await pg.go_back(); await asyncio.sleep(0.5)
    await pg.tap('#phSB [data-sb="buy"]'); await asyncio.sleep(0.4)
    r = await q(OR_STATE)
    check("SB_BAR: tapping Buy opens it on Buy and sends nothing", r["on"] and r["side"] == "buy" and r["sent"] == 0 and r["sub"] == 0, r)
    await pg.go_back(); await asyncio.sleep(0.5)
    # SB_OFF
    await pg.tap('#phChBar [data-ph="hub"]'); await asyncio.sleep(0.4)
    await pg.tap('#phSheet [data-hub="sb"]'); await asyncio.sleep(0.3)
    r = await q("() => { " + VIS + " return [PH.sbOn, vis(document.getElementById('phSB')), document.body.classList.contains('phsbon')]; }")
    await pg.tap('#phSheet [data-hub="sb"]'); await asyncio.sleep(0.3)
    r2 = await q("() => { " + VIS + " return [PH.sbOn, vis(document.getElementById('phSB')), document.body.classList.contains('phsbon')]; }")
    await q("() => phSheetClose()"); await asyncio.sleep(0.3)
    check("SB_OFF: the chart menu's Show Sell/Buy hides the bar (and its room); on again shows it", r == [False, False, False] and r2 == [True, True, True], [r, r2])
    r = await q("() => { CH.qt = true; const on = qtOn(); CH.qt = false; " + VIS + " return [on, vis(document.getElementById('qtBox'))]; }")
    check("SB_QT: the old Quick trade box isn't used on phones", r == [False, False], r)
    await q("() => phChartClose()"); await asyncio.sleep(0.4)
    # OR_NOFC
    await q("() => { delete DF.by[window.__mk8]; DF.tried[window.__mk8] = Date.now() + 3600e3; }")
    await q("() => window.phOrder('CT:US30', 'buy')"); await asyncio.sleep(0.4)
    r = await q(OR_STATE)
    r2 = await q("() => { " + VIS + " return [...document.querySelectorAll('#phOrder [data-po=\"tp\"]')].filter(vis).length; }")
    check("OR_NOFC: no forecast: the stop and target start empty, no target chips, the button still there", r["on"] and r["sl"] == "" and r["tp"] == "" and r2 == 0 and r["go"] == f"Buy 0.50 {nm} at market", [r, r2])
    await q("() => phOrdClose()"); await asyncio.sleep(0.3)
    # OR_NOTRADE: crypto without MEXC keys
    await q("() => { localStorage.removeItem('finder-mexc-trade'); }")
    await q("() => window.phOrder('BTCUSDT', 'buy')"); await asyncio.sleep(0.4)
    r = await q(OR_STATE)
    check("OR_NOTRADE: Bitcoin without MEXC keys: the page says Connect …, with a Connect button, and has no send button",
          r["on"] and r["no"] and "Connect" in r["no"] and r["go"] is None, r)
    await q("() => phOrdClose()"); await asyncio.sleep(0.3)
    # logged out: the login card, no send button
    await q("() => { window.__phAuth8 = localStorage.getItem('finder-auth'); localStorage.removeItem('finder-auth'); try { sessionStorage.removeItem('finder-auth'); } catch (e) {} authApply(); }"); await asyncio.sleep(0.3)
    await q("() => window.phOrder('CT:US30', 'buy')"); await asyncio.sleep(0.4)
    r = await q("() => { " + OR_VIS + " return [poOn, goOn, !!document.querySelector('#phOrder .authcard [data-authlogin]')]; }")
    await q("() => { phOrdClose(); localStorage.setItem('finder-auth', window.__phAuth8); authApply(); }"); await asyncio.sleep(0.3)
    check("OR_AUTH: logged out, the order page shows the login card and no send button", r == [True, False, True], r)
    calls = await q("() => window.__seen7")
    check("OR_ONLY: this part never sent a trading call by itself (only the two 2106 that confirming taps through trSubmit sent: OR_SEND, OR_DBLTAP)", calls[0].count(2106) == 2 and set(calls[0]) <= {2106} and calls[1] == [], calls)
    await q("""() => { const o = window.__t7; CTT.state = o.state; CTT.acct = o.acct; CTT.info = o.info; CTT.positions = o.pos; CTT.orders = o.ord; CTT.pnl = o.pnl; CTT.specs = o.specs; CTT.spots = o.spots; CTT.byId = o.byId; CTT.live = o.live;
      window.cttReq = o.req; window.cttRefresh = o.ref; window.mxtReq = o.mreq; window.mxtRefresh = o.mref; MXT.positions = o.mxp; MXT.orders = o.mxo; window.trSubmit = window.__trs8;
      if (window.__df8) DF.by[window.__mk8] = window.__df8; else delete DF.by[window.__mk8]; delete DF.tried[window.__mk8]; localStorage.removeItem('finder-mexc-trade'); phTab('watch'); }""")

DR_SET = r"""async () => {                       // the US 30 buy (position 77) moved to where the open chart is: entry mid-chart, stop below, target above (again until the chart has settled)
  CTT.symbols = Object.assign({}, CTT.symbols, { [ctNorm('US30')]: { symbolId: 42, symbolName: 'US30' } });
  const wait = ms => new Promise(r => setTimeout(r, ms));
  for (let k = 0; k < 20; k++) {
    const P = chVis()[0]; if (!P || !P.t.length || !P.cs || !chPt(P, 100, 100, false)) { await wait(250); continue; }
    const h = chPlotH(P), off = Math.min(120, h / 6), at = y => +(+chPt(P, 100, y, false).p).toFixed(1), en = at(h / 2);
    const p = CTT.positions.find(p => p.positionId === 77); p.price = en; p.stopLoss = at(h / 2 + off); p.takeProfit = at(h / 2 - off);
    CTT.spots[42] = { bid: en + 0.5, ask: en + 1.5, at: Date.now() };
    window.__sl9 = p.stopLoss; window.__tp9 = p.takeProfit; chDirty = true; await wait(400);
    if ((P.bk || []).some(b => b.key === 'pos:77:sl')) return [chPS(P), P.bk.map(b => b.key)];
  }
  const P = chVis()[0]; return [P && chPS(P), ((P && P.bk) || []).map(b => b.key)]; }"""
DR_DRAG = r"""(dy) => {                             // a finger on the stop line, moved dy px down in two steps, then let go (trLineUp not awaited: it may be asking)
  const P = chVis()[0], b = (P.bk || []).find(b => b.key === 'pos:77:sl'); if (!b) return null; const x = b.pr[0] + 6, y0 = b.y;
  if (!trLineDown(P, { x, y: y0 })) return 'no drag';
  trLineMove(P, { x, y: y0 + dy / 2 }); trLineMove(P, { x, y: y0 + dy });
  const want = cttRound(+chPt(P, x, y0 + dy, false).p, 1), moved = TW.drag ? TW.drag.p : null; window.__up9 = trLineUp(); return { y0, want, moved, p: TW.drag ? TW.drag.p : null }; }"""
DR_STATE = "() => { " + VIS + """ const cf = document.getElementById('phConf'), on = vis(cf), P = chVis()[0], b = (P.bk || []).find(b => b.key === 'pos:77:sl');
  return { conf: on, text: on ? cf.querySelector('.phctext').textContent : null, ok: on ? cf.querySelector('.phcok').textContent.trim() : null, calls: window.__calls.slice(), drag: !!TW.drag, p: TW.drag ? TW.drag.p : null,
    y: b ? b.y : null, line: (trChartOrders(chPS(P)).find(l => l.key === 'pos:77:sl') || {}).p, layers: PH.layers.map(l => l.name) }; }"""
async def part9(pg, q):
    print("9) a dragged stop or target asks before it moves")
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(0.3)
    await q("() => { if (typeof ncClearToasts === 'function') ncClearToasts(); ncShow(false); }")
    await pg.wait_for_function("() => CT.state === 'ready'", timeout=30000)
    await q(TR_FAKE); await asyncio.sleep(0.3)
    await q("() => { CTT.symbols = Object.assign({}, CTT.symbols, { [ctNorm('US30')]: { symbolId: 42, symbolName: 'US30' } }); phChartOpen('CT:US30'); }"); await asyncio.sleep(2.5)
    r = await q(DR_SET)
    check("DR_SETUP: the phone chart shows the position's stop line", r and "pos:77:sl" in r[1], r)
    fmt = lambda v: f"{v:,.1f}"
    # DR_ASK: 40 px down → asks with the new price and the money at risk; nothing sent until Move; the price is frozen while it asks
    d = await q("() => (" + DR_DRAG + ")(40)"); await asyncio.sleep(0.3)
    r = await q(DR_STATE)
    risk = await q(f"() => {{ const m = trValueAt(cttSym('CT:US30'), true, CTT.positions.find(p => p.positionId === 77).price, {d['want'] if d else 0}, 100); return trMoney(-m.v, m.ccy); }}")
    check("DR_ASK: the check shows 'Move stop to <new price>? Risk becomes <money>' with Move / Cancel, and nothing is sent yet",
          d and r["conf"] and r["text"] == f"Move stop to {fmt(d['want'])}? Risk becomes {risk}" and r["ok"] == "Move" and r["calls"] == [] and r["drag"] and "confirm" in r["layers"], [d, r, risk])
    await q("() => { const P = chVis()[0]; trLineMove(P, { x: 40, y: 20 }); trLineUp(); }"); await asyncio.sleep(0.2)
    r2 = await q(DR_STATE)
    check("DR_ASK: a stray move or let-go while it asks changes nothing (price frozen, still asking, nothing sent)", d and r2["p"] == d["p"] and r2["conf"] and r2["calls"] == [], [d, r2])
    await pg.tap('#phConf [data-pc="ok"]'); await asyncio.sleep(0.5)
    r = await q(DR_STATE)
    check("DR_ASK: Move sends exactly one 2110 with the new stop (the asked price) and keeps the target",
          d and r["calls"] == [[2110, {"ctidTraderAccountId": 9, "positionId": 77, "stopLoss": d["want"], "takeProfit": await q("() => window.__tp9")}]] and not r["conf"] and not r["drag"], [d, r])
    # DR_CANCEL
    await q("() => { window.__calls = []; const p = CTT.positions.find(p => p.positionId === 77); p.stopLoss = window.__sl9; chDirty = true; }"); await asyncio.sleep(0.4)
    y_old = (await q(DR_STATE))["y"]
    d = await q("() => (" + DR_DRAG + ")(40)"); await asyncio.sleep(0.3)
    r1 = await q(DR_STATE)
    await pg.tap('#phConf .phcno'); await asyncio.sleep(0.5)
    r = await q(DR_STATE)
    check("DR_CANCEL: Cancel sends nothing and the line is back at the old price",
          d and r1["conf"] and r1["line"] == d["p"] and r["calls"] == [] and not r["conf"] and not r["drag"] and r["line"] == await q("() => window.__sl9") and r["y"] is not None and abs(r["y"] - y_old) < 0.5 and r["layers"] == [], [d, r1, r, y_old])
    # DR_SMALL: a 5 px move is a tap
    d = await q("() => (" + DR_DRAG + ")(5)"); await asyncio.sleep(0.4)
    r = await q(DR_STATE)
    check("DR_SMALL: a 5 px move asks nothing and sends nothing", d and d["moved"] is not None and d["moved"] != await q("() => window.__sl9") and not r["conf"] and r["calls"] == [] and not r["drag"] and r["line"] == await q("() => window.__sl9"), [d, r])
    # PH_DRAG_TAB: a tab while it asks
    d = await q("() => (" + DR_DRAG + ")(40)"); await asyncio.sleep(0.3)
    r1 = await q(DR_STATE)
    await q("() => phTab('trade')"); await asyncio.sleep(0.6)
    r = await q("() => { " + VIS + " return [vis(document.getElementById('phConf')), PH.conf, !!TW.drag, window.__calls.slice(), PH.tab, document.body.classList.contains('phchart'), PH.layers.map(l => l.name)]; }")
    check("PH_DRAG_TAB: the Trade tab while the check shows closes it and sends nothing", d and r1["conf"] and r == [False, None, False, [], "trade", False, []], [d, r1, r])
    # DR_WORDS: a target asks with the profit at target; a pending order's entry only with its price
    await q("() => { phTab('watch'); phChartOpen('CT:US30'); }"); await asyncio.sleep(1.5); await q(DR_SET)
    r = await q("""() => { const P = chVis()[0], b = P.bk.find(b => b.key === 'pos:77:tp'), x = b.pr[0] + 6; trLineDown(P, { x, y: b.y }); trLineMove(P, { x, y: b.y - 40 }); trLineUp();
      const t = document.querySelector('#phConf .phctext').textContent, it = b.l.it, m = trValueAt(it.x, true, +it.ref.price, cttRound(TW.drag.p, 1), 100); phConfirmEnd(false);
      const o = CTT.orders[0], x2 = cttSym('CT:XAUUSD') || { symbolId: 41, symbolName: 'XAUUSD' }; phDragCheck({ p: 4335.256, l: { role: 'entry', it: { kind: 'ord', ref: o, buy: false, x: x2, dg: 2, px: 4331, ot: 2 } } });
      const t2 = document.querySelector('#phConf .phctext').textContent; phConfirmEnd(false); return [t, trMoney(m.v, m.ccy), t2, window.__calls.length]; }""")
    await asyncio.sleep(0.3)
    check("DR_WORDS: 'Move target to <price>? Profit at target <money>' and 'Move order to <price>?', and Cancel sends nothing",
          r[0].startswith("Move target to ") and r[0].endswith(f"? Profit at target {r[1]}") and r[2] == "Move order to 4,335.26?" and r[3] == 0 and not await q("() => !!TW.drag"), r)
    # DR_GONE: the position closes while the check shows: Move sends nothing (closed and tapped in one step: the app's own once-a-second check closes the question otherwise)
    d = await q("() => (" + DR_DRAG + ")(40)"); await asyncio.sleep(0.3)
    r1 = await q("() => { window.__p77 = CTT.positions.find(p => p.positionId === 77); CTT.positions = CTT.positions.filter(p => p !== window.__p77); const c = document.querySelector('#phConf:not([hidden]) [data-pc=\"ok\"]'); if (c) c.click(); return !!c; }"); await asyncio.sleep(0.5)
    r = await q("() => { const n = window.__calls.length, dr = !!TW.drag; CTT.positions = [window.__p77, ...CTT.positions]; return [n, dr, document.getElementById('toast').textContent]; }")
    check("DR_GONE: the position closed while it asked: Move sends nothing and says 'Not changed: the trade has closed.'", d and r1 and r == [0, False, "Not changed: the trade has closed."], [d, r1, r])
    # DR_ACCT: the account changes between the drop and Move: no 2110, and it says so (Move tapped through the panel, as the phTrPaint check isn't running on the chart)
    await q("() => { toast(''); chDirty = true; }"); await asyncio.sleep(0.4)
    d = await q("() => (" + DR_DRAG + ")(40)"); await asyncio.sleep(0.3)
    r1 = await q("() => { window.__acct9 = CTT.acct; CTT.acct = Object.assign({}, CTT.acct, { ctidTraderAccountId: 10 }); const c = document.querySelector('#phConf:not([hidden]) [data-pc=\"ok\"]'); if (c) c.click(); return !!c; }"); await asyncio.sleep(0.5)
    r = await q("() => { const n = window.__calls.length, dr = !!TW.drag; CTT.acct = window.__acct9; return [n, dr, document.getElementById('toast').textContent]; }")
    check("DR_ACCT: the account changed before Move: no 2110 and 'Not changed: the trading account changed.'", d and r1 and r == [0, False, "Not changed: the trading account changed."], [d, r1, r])
    calls = await q("() => window.__seen7")
    check("DR_ONLY: the only trading call this part sent was the one Move (2110)", calls[0] == [2110] and calls[1] == [], calls)
    await q("""() => { const o = window.__t7; CTT.state = o.state; CTT.acct = o.acct; CTT.info = o.info; CTT.positions = o.pos; CTT.orders = o.ord; CTT.pnl = o.pnl; CTT.specs = o.specs; CTT.spots = o.spots; CTT.byId = o.byId; CTT.live = o.live;
      window.cttReq = o.req; window.cttRefresh = o.ref; window.mxtReq = o.mreq; window.mxtRefresh = o.mref; MXT.positions = o.mxp; MXT.orders = o.mxo; localStorage.removeItem('finder-mexc-trade'); phTab('watch'); }""")
    # DR_DESKTOP: a 1400 px context: the drop sends 2110 straight away, as today
    b, ctx, dp, dq, derrs = await phone_page(None, pg.context.browser, {"viewport": {"width": 1400, "height": 900}})
    await dp.bring_to_front(); await dp.wait_for_function("() => CT.state === 'ready'", timeout=30000)
    await dq(TR_FAKE.replace("PH.tr.seg = 'pos'; phTab('trade'); phTab('trade');", ""))
    await dq("() => { CTT.symbols = Object.assign({}, CTT.symbols, { [ctNorm('US30')]: { symbolId: 42, symbolName: 'US30' } }); openInCharts('CT:US30'); }"); await asyncio.sleep(2.5)
    r0 = await dq(DR_SET)
    d = await dq("() => (" + DR_DRAG + ")(40)"); await asyncio.sleep(0.6)
    r = await dq("() => [PH.on, !!document.querySelector('#phConf:not([hidden])'), window.__calls.slice(), !!TW.drag]")
    check("DR_DESKTOP: on a 1400 px screen the drop sends one 2110 with the new stop and asks nothing",
          r0 and "pos:77:sl" in r0[1] and d and r[0] is False and r[1] is False and len(r[2]) == 1 and r[2][0][0] == 2110 and r[2][0][1]["stopLoss"] == d["want"] and not r[3], [r0, d, r])
    if derrs: check("DR_DESKTOP: no page errors", False, derrs[:3])
    await ctx.close()

async def part10(pg, q):
    print("10) final review fixes: open tap, hidden chart idle, drag check throw and fresh price, MEXC time limit, stop side, 24h, journal entry, close all, brief Back")
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(0.3)
    await q("() => { if (typeof ncClearToasts === 'function') ncClearToasts(); ncShow(false); }")
    await pg.wait_for_function("() => CT.state === 'ready'", timeout=30000)
    await q(TR_FAKE); await asyncio.sleep(0.3)
    # F6 (core): the default stop is on the losing side of the entry, or empty
    r = await q("""() => [phOrderLevels({ side: 'buy', bid: 47878, ask: 47880, open: 47954.6, move: 120 }), phOrderLevels({ side: 'buy', bid: 47698, ask: 47700, open: 47954.6, move: 120 }),
      phOrderLevels({ side: 'sell', bid: 48030, ask: 48032, open: 47954.6, move: 120 }), phOrderLevels({ side: 'sell', bid: 48300, ask: 48302, open: 47954.6, move: 120 })]""")
    check("PH_LEVELS_FAR: a buy already below halfway gets the edge as its stop (47834.6), below the stretch none; a sell above halfway the edge above (48074.6), above the stretch none",
          r[0] and near(r[0]["sl"], 47834.6) and r[1] and r[1]["sl"] is None and r[1]["rr"] is None and r[2] and near(r[2]["sl"], 48074.6) and r[3] and r[3]["sl"] is None, r)
    # the order page with a buy far below halfway: the stop starts on the losing side, the button isn't greyed out
    await q("""() => { CTT.symbols = Object.assign({}, CTT.symbols, { [ctNorm('US30')]: { symbolId: 42, symbolName: 'US30' } });
      CTT.spots[42] = { bid: 47985.8, ask: 47990.2, at: Date.now() };
      window.__sub = []; window.__trs10 = window.trSubmit; window.trSubmit = () => { window.__sub.push([TR.side, TR.type, $('trSize').value]); return Promise.resolve(); };
      const mk = dfMk('CT:US30'); window.__mk10 = mk; window.__df10 = DF.by[mk];
      DF.by[mk] = { mk, key: tdKey(Date.now()), sym: 'CT:US30', o: 47954.6, M: 120, lv: dfLevels(47954.6, 120), at: Date.now(), last: 47988, err: null, name: 'US 30' };
      window.__tc10 = localStorage.getItem(TR_KEY); localStorage.setItem(TR_KEY, JSON.stringify(Object.assign({}, trCfg(), { confirm: false })));
      phTab('watch'); trSetSym('CT:US30'); $('trSize').value = '0.50'; return true; }""")
    await q("() => { CTT.spots[42] = { bid: 47878, ask: 47880, at: Date.now() }; window.phOrder('CT:US30', 'buy'); }"); await asyncio.sleep(0.4)
    r = await q(OR_STATE)
    check("OR_FAR: the order page opens with the stop at the edge below the entry (47834.6) and the button usable", near(float(r["sl"] or 0), 47834.6) and r["dis"] is False, r)
    await q("() => { phOrdClose(); CTT.spots[42] = { bid: 47985.8, ask: 47990.2, at: Date.now() }; }"); await asyncio.sleep(0.3)
    # F1 OR_OPENTAP: confirm off; a double tap on the chart's trade pill opens the page but sends nothing; a deliberate tap after 700 ms sends once
    await q("() => phChartOpen('CT:US30')"); await asyncio.sleep(1.2)
    xy = await q("() => { const r = document.querySelector('#phChBar [data-ph=\"trade\"]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }")
    await pg.touchscreen.tap(xy[0], xy[1]); await asyncio.sleep(0.12); await pg.touchscreen.tap(xy[0], xy[1]); await asyncio.sleep(0.4)
    r = await q(OR_STATE)
    under = await q(f"() => {{ const e = document.elementFromPoint({xy[0]}, {xy[1]}); return e ? (e.id || e.className) : null; }}")
    r1 = await q("() => window.__sub.length")
    await asyncio.sleep(0.7); await pg.tap("#phOrdGo"); await asyncio.sleep(0.4)
    r2 = await q("() => window.__sub.length")
    check("OR_OPENTAP: with confirm off, two taps 120 ms apart on the trade pill (the second lands on the send button) open the page and send nothing; a tap after 700 ms sends once",
          r["on"] and under == "phOrdGo" and r1 == 0 and r2 == 1, [r["on"], under, r1, r2])
    await q("() => phOrdClose()"); await asyncio.sleep(0.3)
    # F2 PH_CHART_IDLE: after ⌄ the hidden chart, the trade watch and the 5 s refresh stop; reopening paints and refreshes again
    await q("() => { phTab('watch'); phChartOpen('CT:US30'); }"); await asyncio.sleep(1.5)
    await q("""() => { window.__n10 = { tw: 0, ref: 0, paint: 0 }; const tw = window.twRender, rf = window.cttRefresh, cp = window.chPaint; window.__sp10 = { tw, rf, cp };
      window.twRender = function () { window.__n10.tw++; return tw.apply(this, arguments); }; window.cttRefresh = function () { window.__n10.ref++; return rf.apply(this, arguments); };
      window.chPaint = function () { window.__n10.paint++; return cp.apply(this, arguments); }; }""")
    await asyncio.sleep(1.2)
    r0 = await q("() => Object.assign({}, window.__n10)")
    await q("() => phChartClose()"); await asyncio.sleep(0.5)
    await q("() => { window.__n10 = { tw: 0, ref: 0, paint: 0 }; }"); await asyncio.sleep(6)
    r = await q("() => [Object.assign({}, window.__n10), chOn, page, !!PH.chart]")
    check("PH_CHART_IDLE: on the chart it paints and rebuilds the trade watch; after ⌄, 6 s on the Watchlist: no twRender, no cttRefresh, no chart paint", r0["tw"] > 0 and r0["paint"] > 0 and r[0] == {"tw": 0, "ref": 0, "paint": 0} and r[1] is False and r[3] is False, [r0, r])
    # (the last one may be the candle still forming, and the mock's data stops at the hour the test began: only closed ones must be back)
    # while it slept, 5 candles closed: the pane misses its last 5 (as if they had closed unseen)
    gap = await q("""() => { const P = chVis()[0], n = P.t.length; window.__keep10 = P.t.slice(-6, -1); window.__n0_10 = n;
      ['t', 'o', 'h', 'l', 'c', 'v'].forEach(k => { if (Array.isArray(P[k]) && P[k].length === n) P[k].length = n - 5; }); chSetData(P); return [n, P.t.length, chOn]; }""")
    await q("() => { window.__n10 = { tw: 0, ref: 0, paint: 0 }; phChartOpen(); }"); await asyncio.sleep(0.6)
    ra = await q("() => [Object.assign({}, window.__n10), chOn]")
    await asyncio.sleep(5.5)
    r = await q("() => Object.assign({}, window.__n10)")
    rg = await q("() => { const P = chVis()[0]; return [P.t.length, window.__n0_10, window.__keep10.every(t => P.t.includes(t))]; }")
    check("PH_CHART_WAKE: candles that closed while the chart slept are back after it reopens (reloaded or topped up, no gap)", gap[2] is False and rg[0] >= rg[1] - 1 and rg[2] is True, [gap, rg])
    await q("() => { const s = window.__sp10; window.twRender = s.tw; window.cttRefresh = s.rf; window.chPaint = s.cp; }")
    check("PH_CHART_IDLE: reopened, the chart paints at once and the trade watch and refresh run again", ra[0]["paint"] > 0 and ra[1] is True and r["tw"] > 0 and r["ref"] > 0, [ra, r])
    # F3 DR_THROW: a throw inside the check leaves no stuck drag; the next press on a line works
    r = await q(DR_SET)
    r = await q(r"""async () => { const P = chVis()[0], b = (P.bk || []).find(b => b.key === 'pos:77:sl'); if (!b) return 'no line'; const x = b.pr[0] + 6, y0 = b.y;
      if (!trLineDown(P, { x, y: y0 })) return 'no drag'; trLineMove(P, { x, y: y0 + 20 }); trLineMove(P, { x, y: y0 + 40 });
      const tv = window.trValueAt; window.trValueAt = () => { throw new Error('boom'); }; let pr; try { pr = trLineUp(); } finally { window.trValueAt = tv; }
      const res = await Promise.race([pr.then(() => 'done', e => 'threw: ' + e.message), new Promise(r => setTimeout(() => r('pending'), 600))]);
      const out = [res, !!TW.drag, window.__calls.slice(), !!document.querySelector('#phConf:not([hidden])')];
      if (TW.drag) { TW.drag.ask = false; TW.drag = null; }        // (unstick it, for the next checks)
      return out; }""")
    await asyncio.sleep(0.5)
    r2 = await q(r"""() => { const P = chVis()[0], b = (P.bk || []).find(b => b.key === 'pos:77:sl'); if (!b) return 'no line'; const ok = trLineDown(P, { x: b.pr[0] + 6, y: b.y }); const dr = !!TW.drag; TW.drag = null; chDirty = true; return [ok, dr]; }""")
    check("DR_THROW: a throw in the check sends nothing and leaves no drag; a fresh press on the line starts a drag again", r == ["done", False, [], False] and r2 == [True, True], [r, r2])
    # F4 DR_PXFRESH: a pending limit's stop dragged; the order's price changes on another device while it asks; Move sends the new price
    await q(r"""async () => { window.__p10 = CTT.positions; CTT.positions = []; const P = chVis()[0], h = chPlotH(P), off = Math.min(120, h / 6), at = y => +(+chPt(P, 100, y, false).p).toFixed(1);
      const o = { orderId: 601, orderType: 2, limitPrice: at(h / 2 + off / 2), stopLoss: at(h / 2 + off), tradeData: { symbolId: 42, tradeSide: 1, volume: 50, openTimestamp: Date.now() - 600e3 } };
      window.__o10 = o; CTT.orders = [o, ...window.__t7.ord.filter(x => x.orderId !== 601)]; window.__calls = []; chDirty = true; }""")
    await asyncio.sleep(0.6)
    d = await q(r"""() => { const P = chVis()[0], b = (P.bk || []).find(b => b.key === 'ord:601:sl'); if (!b) return null; const x = b.pr[0] + 6, y0 = b.y;
      if (!trLineDown(P, { x, y: y0 })) return 'no drag'; trLineMove(P, { x, y: y0 + 20 }); trLineMove(P, { x, y: y0 + 40 }); window.__up10 = trLineUp(); return { want: cttRound(TW.drag ? TW.drag.p : 0, 1), lim: window.__o10.limitPrice }; }""")
    await asyncio.sleep(0.3)
    r1 = await q("() => { const o = window.__o10, nw = +(o.limitPrice - 1).toFixed(1); CTT.orders = CTT.orders.map(x => x.orderId === 601 ? Object.assign({}, x, { limitPrice: nw }) : x); return [nw, !!document.querySelector('#phConf:not([hidden])')]; }")
    if r1[1]: await pg.tap('#phConf [data-pc="ok"]'); await asyncio.sleep(0.5)
    r = await q("() => window.__calls.filter(c => c[0] === 2109)")
    await q("() => { CTT.positions = window.__p10; CTT.orders = window.__t7.ord; TW.drag = null; chDirty = true; }")
    check("DR_PXFRESH: the order moved to a new price while the check showed: Move sends one 2109 with the new limit price and the asked stop",
          isinstance(d, dict) and r1[1] and len(r) == 1 and r[0][1]["limitPrice"] == r1[0] and r[0][1]["stopLoss"] == d["want"], [d, r1, r])
    # F8 JN_HUB: logged out, the chart menu has no Journal this trade; logged in it opens this market's open trade in the journal, else the daily journal
    await q("() => { window.__phAuth10 = localStorage.getItem('finder-auth'); localStorage.removeItem('finder-auth'); try { sessionStorage.removeItem('finder-auth'); } catch (e) {} authApply(); phSheet('hub'); }"); await asyncio.sleep(0.4)
    r0 = await q("() => [!!document.querySelector('#phSheet [data-hub=\"jn\"]'), !!document.querySelector('#phSheet [data-hub=\"sb\"]')]")
    await q("() => { phSheetClose(); localStorage.setItem('finder-auth', window.__phAuth10); authApply(); }"); await asyncio.sleep(0.4)
    await q("() => { phChartOpen('CT:US30'); }"); await asyncio.sleep(0.6)
    r = await q("""() => { window.__jo10 = window.phJnOpen; window.__jn10 = []; window.phJnOpen = s => window.__jn10.push(s);
      const id = jnTradeId('ct', CTT.live, CTT.acct.ctidTraderAccountId, 77), keep = [JN.open[id], JN.trades[id]]; delete JN.open[id]; delete JN.trades[id];   // (the trade watcher may know it already)
      phSheet('hub'); const has = !!document.querySelector('#phSheet [data-hub="jn"]'); document.querySelector('#phSheet [data-hub="jn"]').click();
      JN.open[id] = keep[0] || { sym: 'CT:US30' };
      phSheet('hub'); document.querySelector('#phSheet [data-hub="jn"]').click(); if (keep[0]) JN.open[id] = keep[0]; else delete JN.open[id]; if (keep[1]) JN.trades[id] = keep[1];
      window.phJnOpen = window.__jo10; phSheetClose(); return [has, window.__jn10, id]; }""")
    check("JN_HUB: logged out the chart menu has no Journal this trade; logged in it opens the daily journal, and the trade's own page (#journal/<id>) once the journal has the open trade",
          r0 == [False, True] and r[0] and r[1] == ["day", r[2]], [r0, r])
    await q("() => phChartClose()"); await asyncio.sleep(0.4)
    # F7 PCT_24H: the 24h change says 24h on the Explore cards and the mini chart
    r = await q("""() => { const cq = window.chQuote, rows = MACRO.rows; window.chQuote = s => ({ price: 100, chg: 0.47 });   // (the mocks have no 24h change: a quote with one)
      MACRO.rows = PH_MKTS.map(([l, n]) => ({ name: n[0], symbol: 'CT:US30', price: 100, chg24h: 0.47 })); let h = '';
      try { h = phMktsHTML(); } finally { MACRO.rows = rows; window.chQuote = cq; } const b = document.createElement('div'); b.innerHTML = h; return [...b.querySelectorAll('.phmkc')].map(e => e.textContent.trim()); }""")
    await q("() => { window.__cq10 = window.chQuote; window.chQuote = s => ({ price: 100, chg: 0.47 }); phTab('watch'); const m = document.getElementById('phMini'); m._sig = null; phMiniSync(); }"); await asyncio.sleep(0.3)
    r2 = await q("() => { const t = document.querySelector('#phMini .phmc').textContent.trim(); window.chQuote = window.__cq10; return t; }")
    check("PCT_24H: Explore's market cards and the mini chart say '24h', not 'today'", len(r) > 0 and all(t == "+0.47% 24h" for t in r) and r2 == "+0.47% 24h" and "today" not in " ".join(r) + r2, [r, r2])
    # F9 CA_BUSY: a trade that turns busy while Close all asks is named in "Not closed" as still sending
    await q("() => { PH.tr.seg = 'pos'; phTab('trade'); }"); await asyncio.sleep(0.6)
    nm = await q("() => phTrName(phTrFind('pos:78'))")
    await q("() => { window.__calls = []; window.__mx = []; window.__ca10 = phCloseAll(); }"); await asyncio.sleep(0.4)
    await q("() => { PH.tr.busy['pos:78'] = Date.now(); }")
    await pg.tap('#phConf [data-pc="ok"]'); await asyncio.sleep(0.8)
    r = await q("async () => [await window.__ca10, document.getElementById('toast').textContent, window.__calls.filter(c => c[0] === 2111).map(c => c[1].positionId), window.__mx.length]")
    await asyncio.sleep(1.5); await q("() => { PH.tr.busy = {}; phTrPaint(); }")
    check(f"CA_BUSY: Close all closes the other two and says 'Not closed: {nm}: still sending'", r[0] is False and f"Not closed: {nm}: still sending" in r[1] and r[2] == [77] and r[3] == 1, r)
    # F5 TR_MXTIMEOUT: a MEXC close that never answers: after the time limit the trade isn't busy any more and the toast says so; details stay open-able while busy
    await q("() => { toast(''); window.__w10 = PH.tr.wait; PH.tr.wait = 600; window.__mq10 = window.mxtReq; window.mxtReq = (m, path, p) => m === 'GET' ? Promise.resolve({}) : new Promise(() => {}); window.__cl10 = phTrClose('mxp:9001'); }"); await asyncio.sleep(0.4)
    await pg.tap('#phConf [data-pc="ok"]'); await asyncio.sleep(0.2)
    r1 = await q("() => { const n = document.querySelector('#phTrList .phtrrow[data-key=\"mxp:9001\"]'); return [phTrBusy('mxp:9001'), n.querySelector('[data-tra=\"close\"]').disabled, n.querySelector('[data-tra=\"open\"]').disabled]; }")
    await asyncio.sleep(0.8)
    r = await q("async () => { const n = document.querySelector('#phTrList .phtrrow[data-key=\"mxp:9001\"]'); return [phTrBusy('mxp:9001'), n.querySelector('[data-tra=\"close\"]').disabled, document.getElementById('toast').textContent, await Promise.race([window.__cl10, new Promise(r => setTimeout(() => r('pending'), 100))])]; }")
    await q("() => { PH.tr.wait = window.__w10; window.mxtReq = window.__mq10; PH.tr.busy = {}; phTrPaint(); }")
    check("TR_MXTIMEOUT: while sending, Close is greyed out but the row still opens its details; with no answer in time the trade isn't busy, Close works again and the toast says 'No answer from MEXC yet. Check the trade before trying again.'",
          r1 == [True, True, False] and r == [False, False, "No answer from MEXC yet. Check the trade before trying again.", False], [r1, r])
    # F10 BR_BACK: a brief opened by page code (fbOpen) has its own Back entry: Back closes it and the page stays
    await q("() => { phTab('explore'); phTab('explore'); phOpen('fund'); }"); await asyncio.sleep(0.8)
    await q("() => fbOpen('Gold')"); await asyncio.sleep(0.8)
    r1 = await q("() => [!!($('fbDlg') && $('fbDlg').open), PH.hist, page]")
    await pg.go_back(); await asyncio.sleep(1.0)
    r = await q("() => [!!($('fbDlg') && $('fbDlg').open), page, PH.stacks.explore.slice(), PH.hist]")
    await q("() => phBrief('Gold')"); await asyncio.sleep(0.8)
    r3 = await q("() => [!!$('fbDlg').open, PH.hist, PH.layers.map(l => l.name)]")
    await pg.go_back(); await asyncio.sleep(1.0)
    r4 = await q("() => [!!$('fbDlg').open, page, PH.stacks.explore.slice(), PH.hist]")
    check("BR_BACK: a brief opened with fbOpen on Fundamentals: Back closes the brief and Fundamentals stays; the Explore brief (phBrief) takes one Back too",
          r1 == [True, 2, "fund"] and r == [False, "fund", ["fund"], 1] and r3 == [True, 2, []] and r4 == [False, "fund", ["fund"], 1], [r1, r, r3, r4])
    calls = await q("() => window.__seen7")
    check("FX_ONLY: the trading calls this part made: the two closes of Close all (2111, MEXC close), the Move (2109) and the timed-out MEXC close's spy saw nothing", sorted(calls[0]) == [2109, 2111] and len(calls[1]) == 1, calls)
    await q("""() => { const o = window.__t7; CTT.state = o.state; CTT.acct = o.acct; CTT.info = o.info; CTT.positions = o.pos; CTT.orders = o.ord; CTT.pnl = o.pnl; CTT.specs = o.specs; CTT.spots = o.spots; CTT.byId = o.byId; CTT.live = o.live;
      window.cttReq = o.req; window.cttRefresh = o.ref; window.mxtReq = o.mreq; window.mxtRefresh = o.mref; MXT.positions = o.mxp; MXT.orders = o.mxo; window.trSubmit = window.__trs10;
      if (window.__tc10 == null) localStorage.removeItem(TR_KEY); else localStorage.setItem(TR_KEY, window.__tc10);
      if (window.__df10) DF.by[window.__mk10] = window.__df10; else delete DF.by[window.__mk10]; localStorage.removeItem('finder-mexc-trade'); phTab('watch'); }""")

async def part11(pg, q):
    print("11) leftovers: broker markets first, order page refill, sit-out rule off, pending stop words, chart sleep, mini line, Close all no answer, check on a gone trade, Back after leaving")
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(0.3)
    await q("() => { if (typeof ncClearToasts === 'function') ncClearToasts(); ncShow(false); phTab('watch'); }")
    await pg.wait_for_function("() => CT.state === 'ready'", timeout=30000)
    await q(TR_FAKE); await asyncio.sleep(0.3)
    # ALL_MKTS_BROKER: the market sheet's "All markets" lists every broker (cTrader) market before any crypto one, none cut off
    r = await q("""() => { PH.sh.q = ''; PH.sh.cat = 'all'; const ct = m => m.syms.some(x => /^CT:/.test(x)), secs = phShSymSecs(), all = (secs.find(x => x[0] === 'All markets') || [, []])[1];
      const shown = new Set(secs.flatMap(([, L]) => L).filter(ct).map(m => m.key)), want = pkMarkets('all').filter(ct).map(m => m.key);
      const fn = all.findIndex(m => !ct(m)), lc = all.map(ct).lastIndexOf(true); return [want.length, want.filter(k => !shown.has(k)).length, fn, lc]; }""")
    check("ALL_MKTS_BROKER: every broker market is in the list, and all of them come before the first crypto market", r[0] > 0 and r[1] == 0 and (r[2] == -1 or r[3] < r[2]), r)
    # OR_LIMIT_REFILL: a buy opened at market gets the forecast's stop; switching to Limit at 47,800 moves stop and target to that entry; a stop you typed stays
    await q("""() => { CTT.symbols = Object.assign({}, CTT.symbols, { [ctNorm('US30')]: { symbolId: 42, symbolName: 'US30' } }); CTT.spots[42] = { bid: 47985.8, ask: 47990.2, at: Date.now() };
      window.__sub = []; window.__trs11 = window.trSubmit; window.trSubmit = () => { window.__sub.push(1); return Promise.resolve(); };
      const mk = dfMk('CT:US30'); window.__mk11 = mk; window.__df11 = DF.by[mk];
      DF.by[mk] = { mk, key: tdKey(Date.now()), sym: 'CT:US30', o: 47954.6, M: 120, lv: dfLevels(47954.6, 120), at: Date.now(), last: 47988, err: null, name: 'US 30' };
      trSetSym('CT:US30'); $('trSize').value = '0.50'; window.phOrder('CT:US30', 'buy'); }""")
    await asyncio.sleep(0.5)
    r0 = await q("() => [$('trSL').value, $('trTP').value]")
    await q("() => { document.querySelector('#trType [data-type=\"limit\"]').click(); $('trPrice').value = '47800'; $('trPrice').dispatchEvent(new Event('input', { bubbles: true })); phOrdPaint(); }"); await asyncio.sleep(0.3)
    r1 = await q("() => { const lv = phOrderLevels({ side: 'buy', bid: 47800, ask: 47800, open: 47954.6, move: 120 }); return [$('trSL').value, $('trTP').value, lv.sl != null ? phOrdRd('CT:US30', lv.sl) : '', lv.tp != null ? phOrdRd('CT:US30', lv.tp) : '']; }")
    await q("() => { $('trSL').value = '47700'; $('trSL').dispatchEvent(new Event('input', { bubbles: true })); $('trPrice').value = '47750'; $('trPrice').dispatchEvent(new Event('input', { bubbles: true })); phOrdPaint(); }"); await asyncio.sleep(0.3)
    r2 = await q("() => $('trSL').value")
    check("OR_LIMIT_REFILL: Limit at 47,800 takes the forecast's stop and target for that entry (not the market ones); a stop you typed isn't replaced", r0[0] != "" and r1[0] == r1[2] and r1[1] == r1[3] and r1[0] != r0[0] and r2 == "47700", [r0, r1, r2])
    # OR_SITOFF: with your sit-out rule off, a sit-out window shows as plain news, not as "Sit out:" (no ask will come)
    r = await q("""() => { const sf = window.sitFor, jr = JN.settings.rules; window.sitFor = () => ({ state: 'sit', msg: 'Fed decision at 2:00 AM' }); let a, b;
      try { JN.settings.rules = Object.assign({}, jr || {}, { sitOut: false }); a = phOrdChecks('CT:US30', 47990, 47900, 0.5, null).map(x => x[1]).join(' | ');
        JN.settings.rules = Object.assign({}, jr || {}, { sitOut: true }); b = phOrdChecks('CT:US30', 47990, 47900, 0.5, null).map(x => x[1]).join(' | '); }
      finally { window.sitFor = sf; if (jr === undefined) delete JN.settings.rules; else JN.settings.rules = jr; } return [a, b]; }""")
    check("OR_SITOFF: rule off: no 'Sit out:' line, it says the rule is off; rule on: 'Sit out: Fed decision at 2:00 AM'", "Sit out:" not in r[0] and "Fed decision" in r[0] and "rule is off" in r[0] and "Sit out: Fed decision at 2:00 AM" in r[1], r)
    await q("() => { phOrdClose(); }"); await asyncio.sleep(0.3)
    # DR_ORD_WORDS: a pending order's stop past its price doesn't say it "locks in" a profit; a position's does
    r = await q("() => [phDragText('sl', '47,900.0', { v: 25, ccy: 'USD' }, false), phDragText('sl', '47,900.0', { v: 25, ccy: 'USD' }, true), phDragText('sl', '47,900.0', { v: -25, ccy: 'USD' }, false)]")
    check("DR_ORD_WORDS: an order's stop past its price says so (no 'locks in'); a position's says it locks in $25; a normal stop says the risk", "locks in" not in r[0] and "past" in r[0] and "locks in" in r[1] and "Risk becomes" in r[2], r)
    # CHART_SLEEP_ENTRY: on a wide screen on Charts, then narrowed to a phone: the chart is under the tab, so it sleeps; opening it wakes it
    await pg.set_viewport_size({"width": 1440, "height": 900}); await asyncio.sleep(0.8)
    await q("() => { const t = tbOpenChart('CT:US30', { reuse: true }); tbActivate(t.id); }"); await asyncio.sleep(1.2)
    await q("() => { const P = chVis()[0]; if (P.tf !== '15m') { P.tf = CH.tfs[P.i] = '15m'; chSave(); chLoad(P); } }")   # (the mocks serve 15m for US 30)
    try: await pg.wait_for_function("() => chVis()[0].sym === 'CT:US30'", timeout=20000)
    except Exception: pass
    r0 = await q("() => [PH.on, page, chOn, chVis()[0].sym]")
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(1.0)
    r1 = await q("() => [PH.on, page, chOn, !!PH.chart]")
    await q("() => phChartOpen()"); await asyncio.sleep(0.8)
    r2 = await q("() => [chOn, !!PH.chart]")
    check("CHART_SLEEP_ENTRY: a chart tab left on screen when the phone layout starts sleeps under the tab; opening the chart wakes it", r0 == [False, "charts", True, "CT:US30"] and r1 == [True, "charts", False, False] and r2 == [True, True], [r0, r1, r2])
    # DLG_SLEEP: a coin's chart dialog closing doesn't wake the hidden chart
    await q("() => phChartClose()"); await asyncio.sleep(0.4)
    # MINI_LIVE: while the chart sleeps, the mini chart's line ends at the live price
    r = await q("""() => { const sp = window.phSpark, cq = window.chQuote; let got = null; window.phSpark = c => { got = c.slice(); return sp(c); };
      window.chQuote = s => ({ price: 12345.6, chg: 0.1 }); try { const m = $('phMini'); m._sig = null; phMiniSync(); } finally { window.phSpark = sp; window.chQuote = cq; }
      return got ? [got.length, got[got.length - 1]] : null; }""")
    check("MINI_LIVE: the sleeping chart's mini line ends at the live price (12345.6)", r is not None and r[0] >= 2 and r[1] == 12345.6, r)
    r = await q("""async () => { const h = document.createElement('div'); h.style.cssText = 'width:300px;height:200px'; document.body.appendChild(h); const a = chOn;
      try { await chDlgStart(h, 'BTCUSDT', '15m'); } catch (e) { return 'start: ' + e.message; } chDlgEnd(); h.remove(); return [a, chOn, page]; }""")
    await q("() => phChartOpen()"); await asyncio.sleep(1.5)
    r2 = await q("() => { const P = chVis()[0]; return [chOn, P.sym, P.t.length > 1]; }")
    await q("() => phChartClose()"); await asyncio.sleep(0.4)
    check("DLG_SLEEP: a chart dialog that closes leaves the hidden chart asleep; reopened, it shows its own market again", r == [False, False, "charts"] and r2 == [True, "CT:US30", True], [r, r2])
    # CA_NOANSWER: Close all where MEXC never answers: the MEXC trade is named as 'no answer yet' (check it), not as 'Not closed'
    await q("() => { PH.tr.seg = 'pos'; phTab('trade'); }"); await asyncio.sleep(0.6)
    nm = await q("() => phTrName(phTrFind('mxp:9001'))")
    await q("() => { toast(''); window.__calls = []; window.__w11 = PH.tr.wait; PH.tr.wait = 600; window.__mq11 = window.mxtReq; window.mxtReq = (m, path, p) => m === 'GET' ? Promise.resolve({}) : new Promise(() => {}); window.__ca11 = phCloseAll(); }"); await asyncio.sleep(0.4)
    await pg.tap('#phConf [data-pc="ok"]'); await asyncio.sleep(1.6)
    r = await q("async () => [await Promise.race([window.__ca11, new Promise(r => setTimeout(() => r('pending'), 300))]), document.getElementById('toast').textContent]")
    await q("() => { PH.tr.wait = window.__w11; window.mxtReq = window.__mq11; PH.tr.busy = {}; phTrPaint(); }")
    check(f"CA_NOANSWER: the toast names {nm} as 'No answer yet' and not under 'Not closed'", r[0] is False and f"No answer yet: {nm}" in r[1] and f"Not closed: {nm}" not in r[1], r)
    # CONF_GONE_CHART: a check about a trade, open over the chart; the trade closes elsewhere: the check goes, even off the Trade tab
    await q("() => { phTab('watch'); phChartOpen('CT:US30'); }"); await asyncio.sleep(0.8)
    await q("() => { window.__cf11 = phConfirm('Close US 30?', 'Close', { key: 'pos:78' }); }"); await asyncio.sleep(0.3)
    r0 = await q("() => !!document.querySelector('#phConf:not([hidden])')")
    await q("() => { window.__p11 = CTT.positions; CTT.positions = CTT.positions.filter(p => p.positionId !== 78); }"); await asyncio.sleep(2.2)
    r = await q("async () => [!!document.querySelector('#phConf:not([hidden])'), await Promise.race([window.__cf11, new Promise(r => setTimeout(() => r('pending'), 100))])]")
    await q("() => { CTT.positions = window.__p11; phChartClose(); }")
    check("CONF_GONE_CHART: the check closes (answering no) within 2 s of its trade going, on the chart", r0 is True and r == [False, False], [r0, r])
    # BACK_LEAVE: two Back levels open on the phone; the window widens to the desktop: our entries are gone (the desktop's Back isn't wasted) and the page stays
    await q("() => { phTab('explore'); phTab('explore'); phOpen('fund'); }"); await asyncio.sleep(0.6)
    await q("() => phSheet('tf')"); await asyncio.sleep(0.4)
    r0 = await q("() => [phLv(), PH.base]")
    await pg.set_viewport_size({"width": 1440, "height": 900}); await asyncio.sleep(1.5)
    r1 = await q("() => [PH.on, history.state && history.state.ph, page, location.hash, PH.obsOn]")
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(1.0)
    r2 = await q("() => [PH.on, PH.obsOn]")
    check("BACK_LEAVE: after leaving phone mode no phone entry above where it started is left; the desktop's own chart tab stays (no old #fund link reopens); the overlay watcher runs only on the phone",
          r0[0] >= 2 and r1[0] is False and (r1[1] is None or r1[1] <= r0[1]) and r1[2] == "charts" and r1[3] == "#charts" and r1[4] is False and r2 == [True, True], [r0, r1, r2])
    calls = await q("() => window.__seen7")
    check("FX_ONLY11: the only trading calls were Close all's two cTrader closes (2111) and no MEXC call got through", sorted(set(calls[0])) <= [2111] , calls)
    await q("""() => { const o = window.__t7; CTT.state = o.state; CTT.acct = o.acct; CTT.info = o.info; CTT.positions = o.pos; CTT.orders = o.ord; CTT.pnl = o.pnl; CTT.specs = o.specs; CTT.spots = o.spots; CTT.byId = o.byId; CTT.live = o.live;
      window.cttReq = o.req; window.cttRefresh = o.ref; window.mxtReq = o.mreq; window.mxtRefresh = o.mref; MXT.positions = o.mxp; MXT.orders = o.mxo; window.trSubmit = window.__trs11;
      if (window.__df11) DF.by[window.__mk11] = window.__df11; else delete DF.by[window.__mk11]; localStorage.removeItem('finder-mexc-trade'); phTab('watch'); }""")

async def part12(pg, q):
    print("12) polish: margin on the order page, the strip above the dates, a one-line account chip, sheet prices, focus kept in a dialog, unused price feeds stopped")
    await pg.set_viewport_size({"width": 390, "height": 844}); await asyncio.sleep(0.3)
    await q("() => { if (typeof ncClearToasts === 'function') ncClearToasts(); ncShow(false); phTab('watch'); }")
    await pg.wait_for_function("() => CT.state === 'ready'", timeout=30000)
    await q(TR_FAKE); await asyncio.sleep(0.3)
    # OR_MARGIN: the Volume row shows the margin cTrader quotes for this volume (2139), and warns when it's more than the free margin
    await q("""() => { CTT.symbols = Object.assign({}, CTT.symbols, { [ctNorm('US30')]: { symbolId: 42, symbolName: 'US30' } }); CTT.spots[42] = { bid: 47985.8, ask: 47990.2, at: Date.now() };
      const f = window.cttReq; window.__mg12 = []; window.__big12 = false;
      window.cttReq = (t, p) => { if (t !== 2139) return f(t, p); window.__mg12.push(p); const v = window.__big12 ? 2000000 : 24000; return Promise.resolve({ moneyDigits: 2, margin: [{ volume: p.volume[0], buyMargin: v, sellMargin: v - 100 }] }); };
      window.__trs12 = window.trSubmit; window.trSubmit = () => Promise.resolve();
      if (typeof PH.mg !== 'undefined') PH.mg.clear(); trSetSym('CT:US30'); $('trSize').value = '0.50'; window.phOrder('CT:US30', 'buy'); }""")
    try: await pg.wait_for_function("() => { if (PH.ord) phOrdPaint(); return /margin/.test(($('phOrdVolS') || {}).textContent || ''); }", timeout=8000, polling=300)
    except Exception: pass
    r0 = await q("() => [$('phOrdVolS').textContent, (window.__mg12 || []).map(p => [p.symbolId, p.volume[0]]), !!PH.ord, $('phOrder') && $('phOrder').hidden, TR.sym, trNum('trSize')]")
    await q("() => { window.__big12 = true; PH.mg && PH.mg.clear(); $('trSize').value = '0.60'; $('trSize').dispatchEvent(new Event('input', { bubbles: true })); phOrdPaint(); }")
    try: await pg.wait_for_function("() => { phOrdPaint(); return /This needs/.test($('phOrdChecks').textContent); }", timeout=8000, polling=300)
    except Exception: pass
    r1 = await q("() => [$('phOrdVolS').textContent, $('phOrdChecks').textContent]")
    await q("() => { phOrdClose(); window.trSubmit = window.__trs12; }")
    check("OR_MARGIN: Volume shows 'margin 240.00' from cTrader's own figure for 0.50 lots (volume 50); more than the free margin gets a warning", "margin 240.00" in r0[0] and [42, 50] in r0[1] and "margin 20,000.00" in r1[0] and "This needs 20,000.00 margin" in r1[1], [r0, r1])
    # STRIP_AXIS: the drawing strip ends above the chart's date row
    await q("() => { window.__fav12 = CH.toolFav; CH.toolFav = Object.keys(CH_T).slice(0, 14); chFavRender(); window.__sb12 = PH.sbOn; PH.sbOn = false; phSbSync(); phTab('watch'); phChartOpen('CT:US30'); }")   # a tall strip, no Sell/Buy bar: the strip reaches the bottom
    await pg.wait_for_function("() => chBuilt && chVis()[0] && chVis()[0].t.length > 20", timeout=20000); await asyncio.sleep(2.5)
    r = await q("""() => { const s = $('phStrip').getBoundingClientRect(), P = chVis()[0], c = P.cv.getBoundingClientRect(); return [Math.round(s.bottom), Math.round(c.bottom - P.chart.timeScale().height()), $('phStrip').scrollHeight > $('phStrip').clientHeight]; }""")
    await q("() => { CH.toolFav = window.__fav12; chFavRender(); PH.sbOn = window.__sb12; phSbSync(); }")
    check("STRIP_AXIS: the strip's bottom is above the top of the date row (it scrolls when it has to)", r[0] <= r[1] and r[2], r)
    # FOCUS_TRAP: Tab and Shift+Tab stay inside the open sheet
    await q("() => phSheet('tf')"); await asyncio.sleep(0.4)
    await q("() => { const F = [...document.querySelectorAll('#phSheet .phspanel button')].filter(b => b.getClientRects().length); F.at(-1).focus(); }")
    await pg.keyboard.press("Tab"); a = await q("() => !!document.activeElement.closest('#phSheet .phspanel')")
    await pg.keyboard.press("Shift+Tab"); b = await q("() => !!document.activeElement.closest('#phSheet .phspanel')")
    await pg.keyboard.press("Shift+Tab"); c = await q("() => !!document.activeElement.closest('#phSheet .phspanel')")
    check("FOCUS_TRAP: from the sheet's last button Tab wraps to its first, Shift+Tab back to its last, and focus never reaches the chart behind", [a, b, c] == [True, True, True], [a, b, c])
    await q("() => phSheetClose()")
    # SHEET_QUOTES: scrolled down past the first 24 markets, the rows in view get their prices asked for; so do search results
    await q("""() => { window.__cq = window.chQuotesFetch; window.__qa = []; window.chQuotesFetch = L => { window.__qa.push(...(L || [])); return Promise.resolve(); };
      window.__cqq = window.chQuote; window.chQuote = x => /^CT:/.test(x) ? window.__cqq(x) : null; PH.shAsk && PH.shAsk.clear(); phSheet('sym'); }""")
    await asyncio.sleep(0.6)
    await q("() => { window.__qa = []; const B = $('phShBody'); B.scrollTop = B.scrollHeight; B.dispatchEvent(new Event('scroll')); }"); await asyncio.sleep(0.7)
    r0 = await q("() => { const L = phShSymList().map(m => m.syms[0]); return [window.__qa.length, window.__qa.some(x => L.indexOf(x) >= 24), window.__qa.every(x => !/^CT:/.test(x))]; }")
    await q("() => { window.__qa = []; PH.shAsk && PH.shAsk.clear(); const i = $('phShQ'); i.value = 'doge'; i.dispatchEvent(new Event('input', { bubbles: true })); }"); await asyncio.sleep(0.7)
    r1 = await q("() => window.__qa.slice(0, 5)")
    await q("() => { phSheetClose(); window.chQuotesFetch = window.__cq; window.chQuote = window.__cqq; }")
    check("SHEET_QUOTES: rows past the first 24 get prices when scrolled into view (crypto only: broker rows are live); a search asks for its results", r0[0] > 0 and r0[1] and r0[2] and any("DOGE" in x for x in r1), [r0, r1])
    await q("() => phChartClose()"); await asyncio.sleep(0.4)
    # ACCT_LINE: the Watchlist's account chip is one line at 14 px and fits beside the bell, title and search; the full figures are in its label
    await q("() => { phTab('watch'); phTab('watch'); }"); await asyncio.sleep(0.8)
    r = await q("""() => { const a = $('phAcct'), h = a.parentNode, w = [...h.children].reduce((s, c) => s + c.getBoundingClientRect().width, 0) + 8 * (h.children.length - 1);
      return [getComputedStyle(a).fontSize, a.innerText.includes('\\n'), a.scrollWidth <= a.clientWidth + 1, Math.round(w) <= Math.round(h.clientWidth) + 1, a.getAttribute('aria-label'), /Demo|^[\\d,]+$/.test(a.innerText.trim())]; }""")
    check("ACCT_LINE: 14 px, one line, nothing cut off, the header fits; the label still says Demo, the equity and the open P&L", r[0] == "14px" and r[1] is False and r[2] and r[3] and "Demo · 10,447.00" in (r[4] or "") and "+72.50" in (r[4] or "") and r[5], r)
    # SPOT_PRUNE: a market the Watchlist subscribed and hasn't shown for 2 minutes is unsubscribed (2129); one with an open trade stays; a late tick doesn't bring it back
    r = await q("""() => { const f = window.cttReq, seen = []; window.cttReq = (t, p) => { if (t === 2129) seen.push(p.symbolId); return f(t, p); };
      CTT.byId[7] = CTT.byId[7] || { symbolId: 7, symbolName: 'EURGBP' }; CTT.spots[7] = { bid: 0.85, ask: 0.8501, at: Date.now() }; CTT.spots[42] = CTT.spots[42] || { bid: 47988, ask: 47990 };
      let d = null; try { PH.wlSubs.set(7, Date.now() - 180e3); PH.wlSubs.set(42, Date.now() - 180e3); d = phSpotPrune(); } catch (e) { d = 'err ' + e.message; }
      window.cttReq = f; return [d, seen, !!CTT.spots[7], !!CTT.spots[42], !!(PH.wlSubs && PH.wlSubs.has(42)), !!(CTT.off && CTT.off.has(7))]; }""")
    check("SPOT_PRUNE: the unused market (7) is unsubscribed and forgotten; US 30, with an open trade, keeps its prices", r[0] == [7] and r[1] == [[7]] and r[2] is False and r[3] is True and r[4] is True and r[5] is True, r)
    calls = await q("() => window.__seen7")
    check("FX_ONLY12: no trading call at all in this part", calls == [[], []], calls)
    await q("""() => { const o = window.__t7; CTT.state = o.state; CTT.acct = o.acct; CTT.info = o.info; CTT.positions = o.pos; CTT.orders = o.ord; CTT.pnl = o.pnl; CTT.specs = o.specs; CTT.spots = o.spots; CTT.byId = o.byId; CTT.live = o.live;
      window.cttReq = o.req; window.cttRefresh = o.ref; window.mxtReq = o.mreq; window.mxtRefresh = o.mref; MXT.positions = o.mxp; MXT.orders = o.mxo; localStorage.removeItem('finder-mexc-trade'); PH.wlSubs && PH.wlSubs.clear(); CTT.off = null; phTab('watch'); }""")

PARTS = {"part1": part1, "part2": part2, "part3": part3, "part4": part4, "part5": part5, "part6": part6, "part7": part7, "part8": part8, "part9": part9, "part10": part10, "part11": part11, "part12": part12}

async def phone_page(pw, b=None, opts=None):
    """A page on an iPhone 13 (opts: other context options, e.g. a desktop viewport) with the mocks every suite uses; returns (browser, ctx, page, q, errors). Later parts reuse it."""
    b = b or await pw.chromium.launch()
    ctx = await b.new_context(**(opts or pw.devices["iPhone 13"]), color_scheme="dark")
    await setup(ctx); await setup_mexc(ctx); await setup_extra(ctx); await setup_fund(ctx)
    pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
    await pg.route_web_socket(re.compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), ct_handler({"secret": "sec", "token": "tok", "live": True}))
    await pg.goto("http://localhost:8765/")
    await pg.evaluate("() => { localStorage.clear(); localStorage.setItem('finder-ctrader', JSON.stringify({ clientId: 'cid', clientSecret: 'sec', accessToken: 'tok' })); }")
    await pg.reload(); await ready(pg)
    return b, ctx, pg, (lambda js: pg.evaluate(js)), errs

async def main():
    serve()
    want = [a for a in sys.argv[1:] if a in PARTS] or list(PARTS)
    async with async_playwright() as pw:
        b, ctx, pg, q, errs = await phone_page(pw)
        for name in want:
            try: await PARTS[name](pg, q)
            except Exception as e: check(name + " ran without a crash", False, str(e)[:300])
        print("errors:", F + errs[:4] or "none")
        await b.close()
if __name__ == "__main__": asyncio.run(main())
