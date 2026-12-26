"""Trading journal: the login for your trading (part1), what a logged-out device hides (part2), and the journal itself (later parts)."""
import asyncio, sys, os, re, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
OPTS = {"secret": "sec", "token": "tok", "live": True, "scope": "SCOPE_TRADE", "demo2": True, "names": True}
CT_CFG = json.dumps({"clientId": "cid", "clientSecret": "sec", "accessToken": "tok", "refreshToken": "ref", "expAt": 4102444800000, "scope": "trading"})
F = []; ERRS = []
def check(name, ok, detail=""):
    print(("   ok " if ok else "   FAIL ") + name + (" · " + str(detail) if detail else ""))
    if not ok: F.append(name)

async def open_app(b, noauth=False, storage=None, jst=None, kst=None, hash="macro"):
    """A fresh browser profile. noauth: no seeded login (a fresh device). storage: keys set once before the app first loads."""
    ctx = await b.new_context(viewport={"width": 1400, "height": 900})
    if noauth: await ctx.add_init_script("window.__noAuth = true;")
    await setup(ctx)
    jst = jst if jst is not None else journal_state(); await route_journal(ctx, jst)
    kst = kst if kst is not None else keeper_state(); await route_keeper(ctx, kst)
    if storage:
        await ctx.add_init_script("(s => { try { if (localStorage.getItem('__t_seeded')) return; Object.entries(s).forEach(([k, v]) => localStorage.setItem(k, v)); localStorage.setItem('__t_seeded', '1'); } catch (e) {} })(%s);" % json.dumps(storage))
    pg = await ctx.new_page(); pg.on("pageerror", lambda e: ERRS.append(str(e)))
    socks = []
    def on_ct(ws): socks.append(ws.url); ct_handler(OPTS)(ws)
    await pg.route_web_socket(re.compile(r"wss://(live|demo)\.ctraderapi\.com:5036.*"), on_ct)
    await pg.route_web_socket("wss://fstream.binance.com/stream", lambda ws: None)
    await pg.goto("http://localhost:8765/#" + hash); await asyncio.sleep(1.5)
    return ctx, pg, jst, kst, socks

async def wait(pg, js, secs=20):
    for _ in range(secs * 4):
        try:
            if await pg.evaluate(js): return True
        except Exception: pass                      # the page is reloading
        await asyncio.sleep(0.25)
    return False

LS = "(k => localStorage.getItem(k))"
GONE = "() => ['finder-auth', 'finder-ctrader', 'finder-keeper', 'finder-mexc-trade'].every(k => localStorage.getItem(k) === null)"
SECRETS = {"finder-ctrader": CT_CFG, "finder-keeper": json.dumps({"pass": "", "url": ""}), "finder-mexc-trade": json.dumps({"key": "mx-fake-key", "secret": "mx-fake-secret"})}

async def login_with(pg, pw, keep=True):
    await pg.click("#authBtn"); await pg.wait_for_selector("#authPass")
    await pg.fill("#authPass", pw)
    if not keep: await pg.uncheck("#authKeep")
    await pg.click("#authGo"); await asyncio.sleep(1)

async def part1(b):
    print("1) logging in and out")
    ctx, pg, *_ = await open_app(b)
    r = await pg.evaluate("() => [authOn(), document.body.classList.contains('authoff')]")
    check("DEFAULT_IN: the mocks seed a logged-in device", r == [True, False], r); await ctx.close()

    ctx, pg, *_ = await open_app(b, noauth=True)
    r = await pg.evaluate("() => [authOn(), document.body.classList.contains('authoff'), (document.getElementById('authBtn') || {}).innerText || '']")
    check("LOGGED_OUT: no login → body.authoff and a Log in button", r[0] is False and r[1] is True and r[2].strip() == "Log in", r); await ctx.close()

    kst = keeper_state(); kst["login"] = {"clientId": "cid", "clientSecret": "sec", "accessToken": "tok", "refreshToken": "ref", "expAt": 4102444800000, "scope": "trading"}
    borrowed = json.dumps({"clientId": "cid", "clientSecret": "sec", "accessToken": "tok", "expAt": 4102444800000, "scope": "trading", "keeper": True, "refreshToken": ""})
    ctx, pg, jst, kst, socks = await open_app(b, noauth=True, kst=kst, storage={"finder-ctrader": borrowed, "finder-keeper": json.dumps({"pass": "correct horse 42", "url": ""})})
    await login_with(pg, "correct horse 42"); await wait(pg, "() => authOn()")
    kp = json.loads(await pg.evaluate(LS + "('finder-keeper')") or "{}")
    r = [await pg.evaluate("() => authOn()"), kp.get("pass", None), kst.get("token_reqs", 0), await pg.evaluate("() => document.body.classList.contains('authoff')")]
    check("LOGIN: logged in, the passphrase isn't kept, the keeper was asked with the token", r[0] is True and not r[1] and r[2] > 0 and r[3] is False, r)
    t = await pg.evaluate("() => (document.getElementById('authBtn') || {}).innerText || ''")
    check("…the top bar says Logged in · N days left", re.search(r"Logged in · \d+ days? left", t) is not None, t); await ctx.close()

    ctx, pg, *_ = await open_app(b, noauth=True)
    await login_with(pg, "not the passphrase")
    r = await pg.evaluate("() => [(document.getElementById('authMsg') || {}).innerText || '', authOn()]")
    check("LOGIN_BAD: wrong passphrase → message, still logged out", "That passphrase didn't work." in r[0] and r[1] is False, r); await ctx.close()

    ctx, pg, *_ = await open_app(b, noauth=True)
    await login_with(pg, "correct horse 42", keep=False); await wait(pg, "() => authOn()")
    r = await pg.evaluate("() => [!!sessionStorage.getItem('finder-auth'), localStorage.getItem('finder-auth')]")
    check("NOKEEP: unticked → the token is kept for this tab only", r == [True, None], r); await ctx.close()

    ctx, pg, *_ = await open_app(b, storage=SECRETS)
    await pg.click("#authBtn"); await pg.get_by_text("Log out", exact=True).click()
    await asyncio.sleep(2); ok = await wait(pg, GONE)
    r = await pg.evaluate("() => [authOn(), document.body.classList.contains('authoff')]")
    check("LOGOUT: the login, cTrader, keeper and MEXC keys are gone after the reload", ok and r == [False, True], r); await ctx.close()

    ctx, pg, jst, *_ = await open_app(b, storage=SECRETS)
    await pg.click("#authBtn"); await pg.get_by_text("Log out all devices", exact=True).click()
    await asyncio.sleep(2); ok = await wait(pg, GONE)
    check("LOGOUT_ALL: every session ended (gen 1) and this device is out", jst["gen"] == 1 and ok, jst["gen"]); await ctx.close()

    jst = journal_state(); jst["reject"] = True
    ctx, pg, jst, *_ = await open_app(b, storage=SECRETS, jst=jst)
    ok = await wait(pg, GONE)
    check("REJECTED: the server refuses the token at the check → logged out, keys gone", ok and "check" in jst["calls"], jst["calls"][:4]); await ctx.close()

    jst = journal_state(); jst["down"] = True
    ctx, pg, *_ = await open_app(b, storage=SECRETS, jst=jst); await asyncio.sleep(2)
    r = await pg.evaluate("() => [authOn(), !!localStorage.getItem('finder-ctrader'), !!localStorage.getItem('finder-auth')]")
    check("OFFLINE: the journal server can't be reached → still logged in, keys kept", r == [True, True, True], r); await ctx.close()

    ctx, pg, jst, kst, socks = await open_app(b, noauth=True, storage={"finder-ctrader": CT_CFG}); await asyncio.sleep(3)
    r = [await pg.evaluate(LS + "('finder-ctrader')") == CT_CFG, len(socks)]
    check("NOTOKEN_KEEPS: no login → cTrader settings stay, but no cTrader socket opens", r == [True, 0], r); await ctx.close()

async def part2(b):
    print("2) what a logged-out device hides and stops")
    ctx, pg, jst, kst, socks = await open_app(b, noauth=True, storage=SECRETS | {"finder-ctrader": CT_CFG}, hash="charts")
    priv = []; pg.on("request", lambda r: priv.append(r.url) if "mexc-priv" in r.url or "/private/" in r.url else None)
    await asyncio.sleep(2)
    r = await pg.evaluate("""() => { const vis = el => !!el && el.offsetParent !== null;
      try { const o = chCS(); o.trWatch = true; } catch (e) {} const tw = twMount();
      if (typeof dkQtSync === 'function') dkQtSync();
      return { nav: !!document.querySelector('[data-go=trade]'), tw: !!document.getElementById('trWatch') || !!tw, chip: vis(document.getElementById('chAcctBtn')), qt: vis(document.getElementById('qtBox')) }; }""")
    await pg.evaluate("() => goPage('trade')"); await asyncio.sleep(0.5)
    t = await pg.evaluate("() => document.querySelector('main').innerText")
    check("HIDDEN: no Trade nav, no Trade watch, no account chip, no Sell/Buy; the Trade page asks you to log in",
          r == {"nav": False, "tw": False, "chip": False, "qt": False} and "Log in to see your accounts, trades and journal." in t, [r, "card" if "Log in to see your accounts" in t else t[:80]])
    t = await pg.evaluate("() => { const b = [...document.querySelectorAll('[data-page~=trade]')].filter(el => el.offsetParent !== null); return b.map(el => el.id || el.className).join(','); }")
    check("…and none of the Trade page itself shows", "tradePage" not in t, t)
    await pg.evaluate("() => { try { mxtRefresh(); } catch (e) {} try { openCTSettings(); } catch (e) {} }"); await asyncio.sleep(2)
    d = await pg.evaluate("() => document.getElementById('dlgBody').innerText")
    check("NO_SOCKETS: no cTrader connection and no MEXC private requests", len(socks) == 0 and not priv, [len(socks), priv[:2]])
    check("…Connect cTrader opens the login instead", "Log in to your trading" in d and "Client ID" not in d, d[:80])
    await pg.evaluate("() => { $('dlg').close(); goPage('macroov'); }"); await asyncio.sleep(1)
    t = await pg.evaluate("() => document.querySelector('main').innerText")
    check("MACRO_MSG: the forex boards ask you to log in", "Log in to see forex, metals and indices." in t, t[:120])
    await pg.evaluate("() => goPage('overview')"); ok = await ready(pg, 120)
    await pg.evaluate("() => goPage('calendar')"); await asyncio.sleep(1.5)
    cal = await pg.evaluate("() => [...document.querySelectorAll('[data-page~=calendar]')].filter(el => el.offsetParent !== null).reduce((n, el) => n + el.innerText.length, 0)")
    check("PUBLIC_OK: crypto boards scan and the calendar renders", ok and await pg.evaluate("() => data.all.length > 0") and cal > 50, [ok, cal])
    r = await pg.evaluate("""() => { const st = CTT.state, ps = CTT.positions; CTT.state = 'ready'; CTT.positions = [{ positionId: 9, tradeData: { symbolId: 1, tradeSide: 1, volume: 100000 }, price: 1.1, stopLoss: 1.09 }];
      let out; try { out = riskPositions(); } finally { CTT.state = st; CTT.positions = ps; } return out; }""")
    check("NO_RISK_POS: no real positions are read while logged out", r == [], r)
    await login_with(pg, "correct horse 42")
    ok = await wait(pg, "() => !!document.querySelector('[data-go=trade]')") and await wait(pg, "() => CT.state === 'ready'", 30)
    check("BACK_IN: log in → Trade is back and cTrader connects", ok and len(socks) > 0, [ok, len(socks)]); await ctx.close()

async def part3(b):
    print("3) journal math (core, synthetic input)")
    ctx, pg, *_ = await open_app(b, hash="overview")
    E = lambda js: pg.evaluate(js)
    P = "(s => Date.parse(s + '+08:00'))"                         # a PHT wall time → ms
    r = await E("() => { const p = " + P + "; return ['2026-07-15T08:30', '2026-07-15T18:30', '2026-07-16T03:00'].map(s => sessNameAt(p(s))); }")
    check("SESS_SUMMER: 8:30 Asia, 6:30 PM London lunch, 3 AM NY PM", r == ["Asia", "London lunch", "NY PM"], r)
    r = await E("() => { const p = " + P + "; return ['2026-12-11T08:30', '2026-12-11T09:30', '2026-12-11T18:30', '2026-12-12T00:30', '2026-12-12T01:30'].map(s => sessNameAt(p(s))); }")
    check("WINTER: 8:30 Off-hours, 9:30 Asia, 6:30 PM London, 12:30 AM NY AM, 1:30 AM NY PM", r == ["Off-hours", "Asia", "London", "NY AM", "NY PM"], r)
    r = await E("() => DK_SESS === SESS_NAMES")
    check("…the desk uses the same session list", r is True, r)
    K = "[[0, 4092, 4095, 4089.3, 4094], [9e5, 4094, 4099, 4093, 4098], [18e5, 4098, 4104.6, 4097, 4103], [27e5, 4103, 4103.5, 4099, 4100], [36e5, 4100, 4120, 4080, 4110]]"
    r = await E("() => jnExcursion(" + K + ", 'buy', 4091.2, 4.8, 1, 27e5 + 60e3)")
    check("EXC_BUY: best 4104.6 at the third candle, mfeR 2.79, maeR −0.40 (the last candle is after the close)",
          r and r["best"] == 4104.6 and r["bestAt"] == 18e5 and abs(r["mfeR"] - 2.79) < 0.01 and abs(r["maeR"] + 0.40) < 0.01 and r["worst"] == 4089.3 and r["worstAt"] == 0, r)
    r = await E("() => jnExcursion(" + K + ", 'sell', 4100, 5, 1, 27e5 + 60e3)")
    check("EXC_SELL: best is the low, mfeR +2.14, maeR −0.92", r and r["best"] == 4089.3 and abs(r["mfeR"] - 2.14) < 0.01 and abs(r["maeR"] + 0.92) < 0.01, r)
    r = await E("() => jnExcursion(" + K + ", 'buy', 4091.2, null, 1, 27e5 + 60e3)")
    check("EXC_NORISK: no stop → no R, the prices are still there", r and r["mfeR"] is None and r["maeR"] is None and r["best"] == 4104.6, r)
    r = await E("() => [jnR(25, null), jnR(25, 0), jnR(-50, 100), jnKept(1.5, 3), jnKept(1, 0)]")
    check("jnR / jnKept", r == [None, None, -0.5, 0.5, None], r)
    RULES = "{ pairRisk: 2, maxOpen: 2, sessions: ['Asia', 'London'], sitOut: true }"
    GOOD = "{ setup: { model: 'NBB', grade: 'A' }, session: 'London', pairRiskPct: 1, pair: 'EUR/USD', openAtEntry: 0, stopSrc: 'placed', opened: 0, stopAt: 0, news: { state: null } }"
    r = await E("() => { const c = jnChecks({ ...%s, stopSrc: null }, %s); return [c.map(x => x.k), c[4].ok, c[4].text, jnPlanScore(c)]; }" % (GOOD, RULES))
    check("NOSTOP: no stop known → check 5 blank, scored out of 5", r[0] == ["setup", "session", "risk", "open", "stop", "news"] and r[1] is None and r[2] == "No stop known" and r[3] == {"score": 100, "of": 5}, r)
    r = await E("() => jnChecks(%s, %s).map(x => [x.ok, x.text])" % (GOOD, RULES))
    check("…all good, in words", r == [[True, "A scanner setup: NBB, A-grade"], [True, "Entered in London"], [True, "Risk 1.0%: under your 2% limit"], [True, "No more than 2 trades open"], [True, "Stop set before the trade"], [True, "No sit-out or careful window"]], r)
    r = await E("""() => jnChecks({ setup: null, session: 'Pre-NY', pairRiskPct: 2.6, pair: 'EUR/USD', openAtEntry: 2, stopSrc: 'seen', opened: 0, stopAt: 5 * 60e3, news: { state: 'sit', why: 'Fed week' } }, %s).map(x => [x.ok, x.text])""" % RULES)
    check("…all broken, in words", r == [[False, "No scanner setup"], [False, "Entered in Pre-NY, outside Asia and London"], [False, "Risk 2.6% on EUR/USD: over your 2% limit"], [False, "3 trades open at entry"], [False, "Stop added later"], [False, "Placed during a sit-out (Fed week)"]], r)
    r = await E("() => [jnChecks({ ...%s, stopSrc: 'seen', stopAt: 45e3 }, %s)[4].ok, jnChecks({ ...%s, setup: 'unknown' }, %s)[0].text, jnChecks({ ...%s, news: { state: 'careful' } }, { ...%s, sitOut: false })[5].ok]" % (GOOD, RULES, GOOD, RULES, GOOD, RULES))
    check("…a stop seen within a minute counts as set; unknown setup; sit-out rule off", r == [True, "Scanner not running: setup unknown", True], r)
    r = await E("""() => { const ok = t => ({ k: t, ok: true }), no = t => ({ k: t, ok: false }), un = t => ({ k: t, ok: null });
      return [jnPlanScore([ok(1), ok(2), ok(3), ok(4), ok(5), ok(6)]), jnPlanScore([ok(1), ok(2), ok(3), ok(4), no(5), no(6)]), jnPlanScore([un(1), ok(2), ok(3), ok(4), ok(5), ok(6)]), jnPlanScore([un(1)])]; }""")
    check("SCORE: 100, 67, 100 of 5, blank", r == [{"score": 100, "of": 6}, {"score": 67, "of": 6}, {"score": 100, "of": 5}, {"score": None, "of": 0}], r)
    r = await E("() => { const p = " + P + "; return [jnDayKey(p('2026-12-11T08:45'), 'before') === tdKey(p('2026-12-11T10:00')), jnDayKey(p('2026-12-12T03:00'), 'after') === tdKey(p('2026-12-11T12:00')), jnDayKey(p('2026-12-11T08:45'), 'after') === tdKey(p('2026-12-10T12:00'))]; }")
    check("DAYKEY: a Before at 8:45 AM (winter) is today's; an After at 3 AM is yesterday's", r == [True, True, True], r)
    r = await E("""() => { const p = """ + P + """, k = s => tdKey(p(s + 'T12:00')), mon = k('2026-12-14'), wk = ['2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11'].map(k), no = () => false;
      const done = ks => Object.fromEntries(ks.map(x => [x, { after: true }]));
      return [jnStreak(done(wk), mon, no), jnStreak(done(wk.filter((_, i) => i !== 2)), mon, no), jnStreak(done([...wk, mon]), mon, no), jnStreak(done(wk.filter((_, i) => i !== 2)), mon, x => x === wk[2])]; }""")
    check("STREAK: Mon–Fri done, today Monday → 5; Wednesday missed → 2; today done too → 6; a closed Wednesday is skipped → 4", r == [5, 2, 6, 4], r)
    await ctx.close()

QKEY = "() => scTx('scan', 'readonly', st => st.get('jn|queue')).then(v => !!(v && Object.keys(v.trades || {}).length))"
async def part4(b):
    print("4) the journal's state, cache and batched saving")
    ctx, pg, jst, *_ = await open_app(b, hash="overview")
    E = lambda js: pg.evaluate(js)
    r = await E("() => jnRules()")
    check("RULES_DEF: the default rules", r == {"pairRisk": 2, "maxOpen": 2, "sessions": ["Asia", "London"], "sitOut": True}, r)
    r = await E("() => [jnRem(), jnTradeId('ct', true, 123, 9), jnTradeId('mx', false, 'f', 'p1'), jnMonth(Date.parse('2026-12-31T23:30+08:00')), jnMonth(Date.parse('2026-12-31T16:30Z'))]")
    check("…reminders default, trade ids, months in PHT", r == [{"before": {"on": False, "at": "07:45"}, "after": {"on": False, "at": "18:30"}}, "ct:live:123:9", "mx:demo:f:p1", "2026-12", "2027-01"], r)
    p0 = jst["puts"]
    await E("() => { for (let i = 0; i < 10; i++) jnPut('trades', 'ct:demo:1:77', { why: 'try ' + i, opened: Date.now() - 3600e3 }); }")
    await asyncio.sleep(6.5)
    mon = await E("() => jnMonth(Date.now() - 3600e3)")
    last = jst["bodies"][-1] if jst["bodies"] else {}
    tr = (last.get("trades") or {}).get("ct:demo:1:77") or {}
    check("BATCH: ten edits in a second → one save with the last value", jst["puts"] - p0 == 1 and tr.get("why") == "try 9" and tr.get("month") == mon, [jst["puts"] - p0, tr.get("why"), tr.get("month")])
    jst["down"] = True; p0 = jst["puts"]
    await E("() => jnPut('trades', 'ct:demo:1:78', { why: 'offline', opened: Date.now() - 1800e3 })")
    await asyncio.sleep(6.5)
    q = await E(QKEY)
    check("QUEUE: offline → nothing arrives, the edit waits in the cache", jst["puts"] == p0 and q is True, [jst["puts"] - p0, q])
    jst["down"] = False
    await E("() => window.dispatchEvent(new Event('online'))"); await asyncio.sleep(2)
    q = await E(QKEY); got = jst["store"]["trades"].get("ct:demo:1:78", {}).get("why")
    check("…back online → sent once, the queue is cleared", jst["puts"] - p0 == 1 and got == "offline" and q is False, [jst["puts"] - p0, got, q])
    jst["get_delay"] = 5
    await pg.reload(); await asyncio.sleep(1.5)
    r = await E("() => [(JN.trades['ct:demo:1:77'] || {}).why, (JN.trades['ct:demo:1:78'] || {}).why]")
    check("RELOAD_CACHE: after a reload the journal shows from the cache before the server answers", r == ["try 9", "offline"], r)
    jst["get_delay"] = 0; await asyncio.sleep(4.5)
    p0 = jst["puts"]
    await E("() => { jnPut('days', String(tdKey(Date.now())), { after: { went: 'Waited for the London open' } }); window.dispatchEvent(new Event('pagehide')); }"); await asyncio.sleep(1.5)
    got = [d for d in jst["store"]["days"].values() if (d.get("after") or {}).get("went") == "Waited for the London open"]
    check("PAGEHIDE: leaving the page sends what's waiting", jst["puts"] - p0 >= 1 and len(got) == 1, [jst["puts"] - p0, len(got)])
    await E("() => jnWipe()"); await asyncio.sleep(0.5)
    r = await E("() => scTx('scan', 'readonly', st => st.getAllKeys()).then(ks => [ks.filter(k => String(k).startsWith('jn|')).length, Object.keys(JN.trades).length])")
    check("…jnWipe clears the journal and its cache", r == [0, 0], r)
    await ctx.close()

SID = lambda n: CT_LIST.index(n) + 1
async def part5(b):
    print("5) seeing trades open and closed")
    CT_TRADE.update({"pos": [], "ord": [], "log": [], "deals": []})
    CT_TRADE["pos"].append({"positionId": 8001, "tradeData": {"symbolId": SID("GBPUSD"), "volume": 1000000, "tradeSide": 1}, "price": 1.25, "stopLoss": 1.245, "positionStatus": 1})
    ctx, pg, jst, *_ = await open_app(b, storage={"finder-ctrader": CT_CFG}, hash="overview")
    E = lambda js: pg.evaluate(js)
    await E("() => cttConnect()"); ok = await wait(pg, "() => CTT.state === 'ready' && JN.loaded.size > 0", 30)
    ID = "(pid => jnTradeId('ct', CTT.live, CTT.acct.ctidTraderAccountId, pid))"
    await E("() => jnSeeOpen()")
    r = await E("() => JN.open[" + ID + "(8001)] || null")
    check("OPEN_SEEN: a position already open at start, with a stop → stop seen", ok and r and r.get("stopSrc") == "seen" and r.get("stop") == 1.245, r and [r.get("stopSrc"), r.get("stop")])
    await E("async () => { const x = cttSym('EURUSD'); await cttWatch(x); }")
    await wait(pg, "() => (CTT.spots[cttSym('EURUSD').symbolId] || {}).ask > 0", 10)
    await E("async () => { const x = cttSym('EURUSD'), ask = CTT.spots[x.symbolId].ask; await cttPlace({ x, side: 'buy', type: 'market', lots: 1, sl: ask - 0.001852 }); await cttRefresh(); jnSeeOpen(); }")
    pid = next((p["positionId"] for p in CT_TRADE["pos"] if p["positionId"] >= 9000), None)
    r = await E("() => { const id = " + ID + "(%s), o = JN.open[id] || {}; return { src: o.stopSrc, stop: o.stop, risk: o.riskPct, sess: o.session === sessNameAt(o.opened), want: (CTT.positions.find(p => p.positionId == %s) || {}).stopLoss, name: o.name, setup: o.setup, open: o.openAtEntry }; }" % (pid, pid))
    check("OPEN_PLACED: placed from here with a stop → stop placed, risk 1.0% of the balance, the session", r["src"] == "placed" and r["stop"] == r["want"] and r["stop"] and abs((r["risk"] or 0) - 1.0) < 0.05 and r["sess"], r)
    for p in CT_TRADE["pos"]:
        if p["positionId"] == pid: p["stopLoss"] = round(p["stopLoss"] - 0.001, 5); widened = p["stopLoss"]
    await E("async () => { await cttRefresh(); jnSeeOpen(); }")
    r = await E("() => { const o = JN.open[" + ID + "(%s)] || {}; return [o.stopMoved, o.stop]; }" % pid)
    check("MOVED: the stop widened → marked moved, the first stop kept", r[0] is True and r[1] and r[1] != widened, r)
    eu = next(p for p in CT_TRADE["pos"] if p["positionId"] == pid)
    CT_TRADE["pos"].append({"positionId": 8002, "tradeData": {"symbolId": SID("EURUSD"), "volume": 1000000, "tradeSide": 1}, "price": 1.07, "stopLoss": 1.07, "positionStatus": 1})
    await E("async () => { await cttRefresh(); jnSeeOpen(); }")
    r = await E("() => [jnPairRisk('EURUSD', 'ct', " + ID + "(%s)), jnPairRisk('EURUSD', 'ct', " % pid + ID + "(8002))]")
    check("PAIR_RISK: a stop at breakeven carries no risk; the other trade's risk counts", r[0] == {"pct": 0, "unknown": False} and r[1]["pct"] > 1.0 and r[1]["unknown"] is False, r)
    CT_TRADE["pos"].append({"positionId": 8003, "tradeData": {"symbolId": SID("EURUSD"), "volume": 1000000, "tradeSide": 2}, "price": 1.08, "positionStatus": 1})
    await E("async () => { await cttRefresh(); jnSeeOpen(); }")
    r = await E("() => jnPairRisk('EURUSD', 'ct', null)")
    check("…a trade with no stop makes the pair's risk unknown", r["unknown"] is True, r)
    r = await E("""() => { const L = CTT.live, P = CTT.positions, M = MXT.positions; localStorage.setItem('finder-mexc-trade', JSON.stringify({ key: 'mk', secret: 'ms' }));
      MXT.positions = [{ positionId: 1, symbol: 'BTC_USDT', positionType: 1, holdVol: 1, holdAvgPrice: 50000 }]; CTT.positions = [P[0]];
      try { CTT.live = true; const a = jnOpenCount(true); CTT.live = false; return [a, jnOpenCount(true), jnOpenCount(false)]; }
      finally { CTT.live = L; CTT.positions = P; MXT.positions = M; localStorage.removeItem('finder-mexc-trade'); } }""")
    check("OPEN_COUNT: live = cTrader live + MEXC; demo trades count only toward demo", r == [2, 1, 1], r)
    r = await E("""() => { const now = Date.now(), R = MACRO.rows, A = MACRO.at;
      try { MACRO.rows = [{ symbol: 'CT:TESTA', name: 'Test A', models: [{ model: 'V-Trade', grade: 'B' }, { model: 'NBB', grade: 'A' }] }, { symbol: 'CT:TESTB', name: 'Test B', models: [] }]; MACRO.at = now - 30 * 60e3;
        const out = [jnSetupAt('CT:NOPE', now), jnSetupAt('CT:TESTA', now), jnSetupAt('CT:TESTB', now)]; MACRO.at = now - 3 * 3600e3; out.push(jnSetupAt('CT:TESTA', now)); return out; }
      finally { MACRO.rows = R; MACRO.at = A; } }""")
    check("SETUP_UNKNOWN: no scan → unknown; scanned 30 min before → the A-grade NBB; scanned, no setup → none; scan too old → unknown", r == ["unknown", {"model": "NBB", "grade": "A"}, None, "unknown"], r)
    net = 43.40
    await E("async () => { const p = CTT.positions.find(x => x.positionId == %s); await cttReq(2111, { ctidTraderAccountId: CTT.acct.ctidTraderAccountId, positionId: p.positionId, volume: +p.tradeData.volume }); await cttRefresh(); await jnSyncClosed(); }" % pid)
    r = await E("() => { const id = " + ID + "(%s), t = JN.trades[id] || {}; return { net: t.net, R: t.R, risk: t.riskMoney, month: t.month, open: !!JN.open[id], stop: t.stop, src: t.stopSrc }; }" % pid)
    check("CLOSE: closed → a trade with net, R = net ÷ the money at risk, its month; no longer open",
          abs((r["net"] or 0) - net) < 0.01 and r["risk"] and abs((r["R"] or 0) - net / r["risk"]) < 1e-6 and r["month"] and not r["open"] and r["src"] == "placed", r)
    now = int(time.time() * 1000)
    CT_TRADE["deals"] += [{"dealId": 901, "positionId": 8100, "symbolId": SID("EURUSD"), "volume": 1000000, "tradeSide": 2, "executionPrice": 1.0810, "executionTimestamp": now - 2 * 3600 * 1000},
                          {"dealId": 902, "positionId": 8100, "symbolId": SID("EURUSD"), "volume": 1000000, "tradeSide": 1, "executionPrice": 1.0800, "executionTimestamp": now - 3600 * 1000,
                           "closePositionDetail": {"entryPrice": 1.0810, "grossProfit": 4520, "swap": -30, "commission": -150, "balance": 1852034, "closedVolume": 1000000, "moneyDigits": 2}}]
    await E("() => jnSyncClosed(90, true)")
    r = await E("() => { const t = JN.trades[" + ID + "(8100)] || {}; return { net: t.net, R: t.R, stop: t.stop, dir: t.dir, opened: !!t.opened }; }")
    check("HISTORY_ONLY: a trade the app never saw open → net set, no stop, no R", abs((r["net"] or 0) - net) < 0.01 and r["stop"] is None and r["R"] is None and r["dir"] == "sell" and r["opened"], r)
    r = await E("""async () => { const id = """ + ID + """(%s); await jnCalcRan(id); const t = JN.trades[id], k = await jnRanCandles(t), x = jnExcursion(k, t.dir, t.entry, Math.abs(t.entry - t.stop), t.opened, t.closed);
      return { mfe: t.mfeR, mae: t.maeR, best: t.best, xm: x && x.mfeR, xa: x && x.maeR, n: k.length, kept: t.kept }; }""" % pid)
    check("RAN: best and worst while open, from 1-minute candles", r["n"] > 0 and r["mfe"] is not None and abs(r["mfe"] - r["xm"]) < 1e-9 and abs(r["mae"] - r["xa"]) < 1e-9 and r["best"], r)
    n0 = sum(1 for t, _ in CT_TRADE["log"] if t == 2106)
    r = await E("""async () => { const keep = jnPut; jnPut = () => { throw new Error('journal down'); };
      try { const x = cttSym('EURUSD'); await cttPlace({ x, side: 'sell', type: 'market', lots: 0.1 }); await cttRefresh(); jnSeeOpen(); await jnSyncClosed(90, true); return 'ok'; }
      catch (e) { return 'threw: ' + e.message; } finally { jnPut = keep; } }""")
    n1 = sum(1 for t, _ in CT_TRADE["log"] if t == 2106)
    check("NEVER_THROWS: the journal failing never stops an order", r == "ok" and n1 == n0 + 1, [r, n1 - n0])
    await ctx.close()

# the session clock at a session: Date.now moves back by whole half hours until it lands (and stays 20 min) in that session
SHIFT = """(want => { const real = window.__realNow || (window.__realNow = Date.now.bind(Date));
  for (let i = 0; i < 48; i++) { const off = -i * 30 * 60e3; if (sessNameAt(real() + off) === want && sessNameAt(real() + off + 20 * 60e3) === want) { Date.now = () => real() + off; return off; } } return null; })"""
# a ticket on EURUSD, 1 lot at market, its stop placed so the order risks pct % of the balance
FILL6 = """(pct => { const e = trEntry(), d = pct / 100 * jnBalance('ct') / 100000 / (jnFx('USD', (CTT.info || {}).ccy || 'USD') || 1);
  document.getElementById('trSL').value = (e - d).toFixed(6); document.getElementById('trTP').value = ''; document.getElementById('trSize').value = '1'; TR.type = 'market'; TR.armed = 0; trPreview();
  return [e > 0, document.getElementById('trGo').disabled]; })"""
FED6 = """(() => { const now = Date.now(), H = 3600e3, mk = (kind, ev, ccy, at, start, end, title, label) => ({ id: kind + ':' + ev + ':t', kind, ev, ccy, at, start, end, opp: end, from: start, title, label });
  window.sitWins = () => [mk('sit', 'fed', 'USD', now + 30 * H, now - 48 * H, now + 36 * H, 'Fed decision', 'Fed week')]; })"""
async def part6(b):
    print("6) your rules ask once more")
    N06 = lambda: sum(1 for t, _ in CT_TRADE["log"] if t == 2106)
    N11 = lambda: sum(1 for t, _ in CT_TRADE["log"] if t == 2111)
    CT_TRADE.update({"pos": [], "ord": [], "log": [], "deals": []})
    CT_TRADE["pos"] += [{"positionId": 8201, "tradeData": {"symbolId": SID("EURUSD"), "volume": 10000000, "tradeSide": 1}, "price": 1.07, "stopLoss": round(1.07 - 0.00203724, 8), "positionStatus": 1},
                        {"positionId": 8202, "tradeData": {"symbolId": SID("GBPUSD"), "volume": 1000000, "tradeSide": 1}, "price": 1.25, "stopLoss": 1.245, "positionStatus": 1}]
    ctx, pg, jst, *_ = await open_app(b, storage={"finder-ctrader": CT_CFG}, hash="overview")
    E = lambda js: pg.evaluate(js)
    await E("() => { window.sitWins = () => []; cttConnect(); }")       # the real calendar must not decide this part
    ok = await wait(pg, "() => CTT.state === 'ready' && JN.loaded.size > 0", 30)
    await E("async () => { trSave({ ...trCfg(), confirm: false, live: true }); QT.cfDemo = false; QT.cfLive = false; const x = cttSym('EURUSD'); await cttSpec(x); await cttWatch(x); await cttRefresh(); jnSeeOpen(); }")
    ok = ok and await wait(pg, "() => (CTT.spots[cttSym('EURUSD').symbolId] || {}).ask > 0 && Object.keys(JN.open).length === 2", 15)
    off = await E(SHIFT + "('Pre-NY')")
    await E("() => openTrade('CT:EURUSD')"); await wait(pg, "() => TR.sym === 'CT:EURUSD' && !!document.getElementById('trGo')", 10); await asyncio.sleep(0.5)
    r = await E(FILL6 + "(1.5)"); check("set up: 2 trades open, Pre-NY, a valid 1.5% ticket on EUR/USD", ok and off is not None and r == [True, False], [ok, off, r])
    n = N06(); await pg.click("#trGo"); await asyncio.sleep(0.8)
    r = await E("() => [document.getElementById('trGo').textContent, document.getElementById('trWarn').textContent]")
    want = ["Over your 2% limit on EUR/USD: 1.5% here + 1.1% open = 2.6%", "2 trades already open (your limit is 2)", "Outside Asia and London (now: Pre-NY)"]
    check("ASK3: the first click sends nothing; the button asks; the warning has each rule", N06() == n and r[0] == "Buy anyway: 3 rules broken" and all(w in r[1] for w in want), [N06() - n, r])
    await pg.click("#trGo"); await wait(pg, "() => CTT.positions.length === 3", 10)
    await E("async () => { await cttRefresh(); jnSeeOpen(); }")
    pid = next((p["positionId"] for p in CT_TRADE["pos"] if p["positionId"] >= 9000), None)
    r = await pg.evaluate("(pid => { const o = JN.open[jnTradeId('ct', CTT.live, CTT.acct.ctidTraderAccountId, pid)] || {}; return o.askedOnce || null; })", pid)
    check("PLACE: the second click sends one order; its open record says it was asked once (3 rules)", N06() == n + 1 and r and r.get("placed") is True and sorted(r.get("rules") or []) == ["open", "pair", "session"], [N06() - n, r])
    await E(FILL6 + "(1.5)"); n = N06(); c0 = await E("() => JN.q.cancelled.length")
    await pg.click("#trGo"); await asyncio.sleep(5.6)
    r = await E("() => [JN.q.cancelled.slice(%d), document.getElementById('trGo').textContent]" % c0)
    c = r[0][0] if len(r[0]) == 1 else {}; day = await pg.evaluate("(at => tdKey(at))", c.get("at") or 0)
    check("CANCEL: an ask left to expire sends nothing and is kept as cancelled, with the rules",
          N06() == n and len(r[0]) == 1 and c.get("sym") == "CT:EURUSD" and sorted(c.get("rules") or []) == ["open", "pair", "session"] and c.get("day") == day and not r[1].startswith("Buy anyway"), r)
    # QUICK: the chart's Sell/Buy
    await E("() => goPage('charts')"); await asyncio.sleep(1)       # the chart tab opens on its own market first
    await E("() => { CH.layout = '1'; chApplyLayout(); chSetSym('CT:EURUSD'); }")
    await wait(pg, "() => chVis().length && chVis()[0].sym === 'CT:EURUSD' && chVis()[0].t.length > 50", 40)
    if not await wait(pg, "() => !!document.getElementById('qtBox')", 5):      # a chart tab keeps Sell/Buy on by itself; elsewhere the toolbar button opens it
        await E("() => document.getElementById('chQtBtn').click()"); await wait(pg, "() => !!document.getElementById('qtBox')", 10)
    await wait(pg, "() => (CTT.spots[cttSym(CH.sym).symbolId] || {}).bid > 0", 20); await asyncio.sleep(0.8)
    await E("() => { QT.cfDemo = false; QT.cfLive = false; QT.armed = null; QT.err = ''; }"); n = N06()
    await E("() => qtPlace('buy')"); await asyncio.sleep(0.6)
    r = await E("() => [QT.err, document.getElementById('qtBuyL').textContent]")
    check("QUICK: the first press sends nothing; it asks the same way", N06() == n and re.match(r"Buy anyway: [23] rules broken$", r[1] or "") and "trades already open (your limit is 2)" in (r[0] or ""), [N06() - n, r])
    await E("() => qtPlace('buy')"); await asyncio.sleep(1.5)
    check("QUICK: the second press sends one order", N06() == n + 1, N06() - n)
    # TOOL: the position tool's order panel
    await E("""() => { const P = chVis()[0], n = P.t.length, e = P.c.at(-1); CHD[CH.sym] = [{ id: 'pz6', type: 'long', pts: [{ t: P.t[n - 5], p: e * 0.999 }, { t: P.t[n - 1], p: e * 0.997 }, { t: P.t[n - 1], p: e * 1.004 }], s: {} }]; chSaveDraw(); chDirty = true; }""")
    await wait(pg, "() => !!trPosSize(CHD[CH.sym][0], 0.5)", 20)
    await E("() => trFromPos(CHD[CH.sym][0])"); await wait(pg, "() => document.getElementById('tpSize') && +document.getElementById('tpSize').value > 0", 15)
    n = N06(); await E("() => document.getElementById('tpGo').click()"); await asyncio.sleep(0.5)
    r = await E("() => [document.getElementById('tpGo').textContent, document.getElementById('tpWarn').textContent]")
    check("TOOL: the first click sends nothing; it asks the same way", N06() == n and re.match(r"Buy anyway: [23] rules broken$", r[0] or "") and "trades already open (your limit is 2)" in (r[1] or ""), [N06() - n, r])
    await E("() => document.getElementById('tpGo').click()"); await asyncio.sleep(1.5)
    check("TOOL: the second click sends one order", N06() == n + 1, N06() - n)
    await E("() => trPosClose()")
    # NOSITOUT: with the sit-out rule off, a sit-out window isn't asked
    r = await E("() => { " + FED6 + "(); const o = { side: 'buy', lots: 0.01, price: 1.07, sl: 1.069, venue: 'ct' }, keys = () => ((ruleGate('CT:EURUSD', o) || { rules: [] }).rules).map(x => x.k);"
                " const a = keys(); jnPut('settings', 's', { rules: { ...JN_RULES_DEF, sitOut: false } }); const b = keys(); jnPut('settings', 's', { rules: { ...JN_RULES_DEF } }); window.sitWins = () => []; return [a, b]; }")
    check("NOSITOUT: the sit-out asks while the rule is on, not once it's off", "news" in r[0] and "news" not in r[1], r)
    # CLOSE_FREE: closing is never asked (the chart's ×, confirm off)
    n = N11(); await E("() => trLineX({ key: 'pos6', role: 'pos', it: { kind: 'pos', ref: CTT.positions[0] } })"); await asyncio.sleep(1)
    check("CLOSE_FREE: closing a position sends at once, rules or not", N11() == n + 1, N11() - n)
    # CLEAN: London, nothing open, 1% risk → one click sends
    CT_TRADE["pos"].clear(); await E("() => cttRefresh()")
    off = await E(SHIFT + "('London')")
    await E("() => openTrade('CT:EURUSD')"); await asyncio.sleep(0.6); await E(FILL6 + "(1.0)")
    n = N06(); await pg.click("#trGo"); await asyncio.sleep(1.2)
    check("CLEAN: no rule broken, confirm off → one click sends", off is not None and N06() == n + 1, [off, N06() - n])
    # THROWS_SAFE: a broken rule check never stops an order
    await E("async () => { await cttRefresh(); window.__pr = jnPairRisk; jnPairRisk = () => { throw new Error('rules down'); }; }")
    await E(FILL6 + "(1.0)"); n = N06(); await pg.click("#trGo"); await asyncio.sleep(1.2)
    await E("() => { jnPairRisk = window.__pr; }")
    check("THROWS_SAFE: with the pair check throwing, a clean order still sends", N06() == n + 1, N06() - n)
    await ctx.close()

# ---- part 7: reading the habits (pure core functions on a synthetic set whose answers are counted here) ----
from datetime import date as _date
K0 = (_date(2027, 1, 4) - _date(1970, 1, 1)).days          # a Monday in New York winter time: session clock = UTC + 7 h
AT = lambda k, h: k * 86400000 + (h - 7) * 3600000          # session-clock hour h (8…28) of trading day k, as real ms
RULES7 = {"pairRisk": 2, "maxOpen": 2, "sessions": ["Asia", "London"], "sitOut": True}
def set7():
    G = []
    def add(n, Rs, **kw):
        for i in range(n): G.append({"R": Rs[i], **kw})
    NBB_A, NBB_B, VT_A = {"model": "NBB", "grade": "A"}, {"model": "NBB", "grade": "B"}, {"model": "V-Trade", "grade": "A"}
    ok = dict(pairRiskPct=1, riskPct=1, openAtEntry=0, stopSrc="placed", news={"state": None})
    add(10, [2, -1, 1.5, -1, 2, 1, -1, 2, 0.5, 1], g="plan", setup=NBB_A, session="Asia", **ok)
    add(6, [-1] * 6, g="risk", setup=NBB_B, session="London", **{**ok, "pairRiskPct": 3, "riskPct": 3})
    add(5, [-1, -1, 0.5, -1, 0.5], g="open", setup=VT_A, session="London", **{**ok, "openAtEntry": 2})
    add(5, [-1, -1, -1, 1, -1], g="sess", setup=NBB_A, session="NY AM", mistakes=["Chased the entry"], **ok)
    add(5, [-1, -1, -1, -1, 1], g="gamble", setup=None, session="Asia", **ok)
    add(4, [1, 1, 1, 1], g="unknown", setup="unknown", session="London", **ok)
    add(2, [None, None], g="nostop", setup=NBB_A, session="Asia", news={"state": None})
    for i, t in enumerate(G):
        k, h = K0 + i // 3, [9, 13, 17][i % 3]
        t.update(id="t%d" % i, sym="CT:EURUSD", name="EUR/USD", live=True, dir="buy", opened=AT(k, h), closed=AT(k, h + 1), riskMoney=100,
                 net=t["R"] * 100 if t["R"] is not None else (-50 if i % 2 else 30))
        if t["g"] == "plan": t.update(mfeR=3, kept=t["R"] / 3)
    for t in [t for t in G if t["g"] == "risk"][:4]: t["askedOnce"] = {"rules": ["pair"], "placed": True}
    days = {}
    for j in range(15):
        k = K0 + j; d = {}
        if j < 5: d["feel"] = ["Tired"]
        elif j < 10: d["feel"] = ["Rested"]
        if j < 7: d.update(plan="Wait for the NBB on 15m", beforeAt=AT(k - 1, 20))
        if j < 6: d["did"] = "Yes" if j < 4 else "No"
        d["afterAt"] = AT(k, 20)
        days[str(k)] = d
    return G, days
def score7(t):                                               # the six checks, counted by hand: 100 when none is broken
    c = [None if t["setup"] == "unknown" else isinstance(t["setup"], dict), t["session"] in RULES7["sessions"],
         None if t.get("pairRiskPct") is None else t["pairRiskPct"] <= 2, None if t.get("openAtEntry") is None else t["openAtEntry"] + 1 <= 2,
         None if not t.get("stopSrc") else True, True]
    known = [x for x in c if x is not None]; return round(100 * sum(known) / len(known))
sg = lambda x: ("+" if x >= 0 else "") + "%.1f" % x
async def part7(b):
    print("7) reading the habits")
    G, days = set7()
    ctx = await b.new_context(); pg = await ctx.new_page(); pg.on("pageerror", lambda e: ERRS.append(str(e)))
    await setup(ctx); await pg.goto("http://localhost:8765/#overview"); await asyncio.sleep(1.5)
    run = lambda js, *a: pg.evaluate("([G, D, R]) => { " + js + " }", [G, days, RULES7])
    r = await run("return [tdKey(G[0].opened), sessNameAt(G[0].opened), tdKey(D[%d].beforeAt) < %d];" % (K0, K0))
    check("set up: the synthetic days land on the session clock", r == [K0, "Asia", True], r)
    Rs = [t["R"] for t in G if t["R"] is not None]
    st = await run("return jnStats(G, R);")
    check("STATS: net R, win rate and R per trade as built", abs(st["netR"] - sum(Rs)) < 1e-9 and st["n"] == len(G)
          and abs(st["winRate"] - sum(1 for t in G if t["net"] > 0) / len(G)) < 1e-9 and abs(st["perTradeR"] - sum(Rs) / len(Rs)) < 1e-9, {k: st[k] for k in ["n", "nR", "netR", "winRate", "perTradeR"]})
    check("NOSTOP_AVG: trades with no R stay out of R averages; their money counts", st["nR"] == len(G) - 2 and abs(st["net"] - sum(t["net"] for t in G)) < 1e-9, [st["nR"], st["net"]])
    plan100 = sum(t["R"] for t in G if t["R"] is not None and score7(t) == 100)
    check("CURVE_PLAN: the plan-only curve ends at the R of the plan-100 trades", abs(st["curvePlan"][-1][1] - plan100) < 1e-9 and abs(st["curveAll"][-1][1] - sum(Rs)) < 1e-9, [st["curvePlan"][-1], plan100])
    H = await run("return jnHabits(G, D, R, [{ at: 1, rules: ['pair'] }, { at: 2, rules: ['open'] }], %d);" % AT(K0 + 14, 22))
    hb = {h["k"]: h for h in H}
    check("RISK: 6 trades at 3% losing 1R each cost 2R against the same trades sized at 2%", hb["risk"]["n"] == 6 and abs(hb["risk"]["costR"] - (-2)) < 1e-9, hb["risk"])
    check("MIN5: a habit with 4 trades says not enough yet", hb["click"]["n"] == 4 and hb["click"]["line"] == "Not enough trades yet", hb["click"])
    check("GAMBLE_UNKNOWN: setup unknown isn't gambling; no setup is", hb["gamble"]["n"] == 5, hb["gamble"])
    ex = [t for t in G if t.get("mfeR", 0) >= 2 and t["R"] is not None and t["R"] < 1]
    keep = round(100 * sum(t["kept"] for t in G if "kept" in t) / 10)
    check("EXIT: the share of the best move kept, and the R given back against a 1R floor", abs(hb["exit"]["costR"] - sum(t["R"] - 1 for t in ex)) < 1e-9 and hb["exit"]["line"] == "You keep %d%% of the best move on average" % keep, hb["exit"])
    # j 14 = Mon 18 Jan 2027, Martin Luther King Jr. Day: a market holiday is skipped, as on the streak chip
    check("JOURNAL: notes and the review streak", hb["journal"]["line"] == "Notes on %d%% of trades · review streak %d days" % (round(100 * sum(1 for t in G if t.get("mistakes")) / len(G)), sum(1 for j in range(15) if (_date(2027, 1, 4).weekday() + j) % 7 < 5 and j != 14)) and H[-1]["k"] == "journal", hb["journal"])
    cs = [h.get("costR") for h in H if h["k"] != "journal" and h.get("costR") is not None]
    check("SORT: the most costly habit first, journaling last", cs == sorted(cs) and len(cs) >= 4, [(h["k"], h.get("costR")) for h in H])
    sp = await run("return jnSplits(G, 'session', D);")
    check("SPLIT_SESS: the session split counts", {s["label"]: s["n"] for s in sp} == {"Asia": 17, "London": 15, "NY AM": 5}, sp)
    sp = await run("return jnSplits(G, 'setup', D).map(s => [s.label, s.n]);")
    check("SPLIT_SETUP: model and grade, no setup, unknown", dict(map(tuple, sp)) == {"NBB A-grade": 17, "NBB B-grade": 6, "V-Trade A-grade": 5, "No setup": 5, "Unknown": 4}, sp)
    wk = await run("return jnWorking(G, R);")
    allAvg, pl = sum(Rs) / len(Rs), [t["R"] for t in G if t["R"] is not None and score7(t) == 100]
    check("WORKING: splits above the overall average, and plan-only against all", 1 <= len(wk) <= 5 and wk[-1]["line"] == "Plan-only trades: %sR against %sR for all" % (sg(sum(pl) / len(pl)), sg(allAvg)), wk)
    # the note reads, counted by hand
    dayR = lambda k: sum(t["R"] for t in G if t["R"] is not None and AT(k, 8) <= t["opened"] < AT(k + 1, 8))
    broke = lambda k: any(score7(t) < 100 for t in G if AT(k, 8) <= t["opened"] < AT(k + 1, 8))
    bad, good = [K0 + j for j in range(5)], [K0 + j for j in range(5, 10)]
    mood = "On days you ticked Tired, Rushed or Stressed you made %sR a day on average, and broke a rule on %d of %d of them. On Rested or Calm days: %sR." % (
        sg(sum(dayR(k) for k in bad) / 5), sum(1 for k in bad if broke(k)), 5, sg(sum(dayR(k) for k in good) / 5))
    nr = await run("return jnNoteReads(D, G, R);")
    check("NOTE_READS: the mood sentence with the built numbers", mood in nr, [mood, nr])
    check("NOTE_READS: one thing, and the most common mistake", "You did your one thing on 4 of 6 days." in nr and "\"Chased the entry\" is your most common mistake (5 trades, -3.0R)." in nr, nr)
    plan_d = lambda has: [k for k in range(K0, K0 + 13) if (k - K0 < 7) == has]
    avgsc = lambda ks: round(sum(sum(score7(t) for t in G if AT(k, 8) <= t["opened"] < AT(k + 1, 8)) / max(1, sum(1 for t in G if AT(k, 8) <= t["opened"] < AT(k + 1, 8))) for k in ks) / len(ks))
    pls = "Days with a plan written before Asia scored %d on plan, against %d on days without one." % (avgsc(plan_d(True)), avgsc(plan_d(False)))
    check("NOTE_READS: plan written before Asia against without", pls in nr, [pls, nr])
    days[str(K0 + 4)].pop("feel")
    nr = await run("return jnNoteReads(D, G, R);")
    check("NOTE_READS: under 5 days on a side → no mood sentence", not any(s.startswith("On days you ticked") for s in nr) and len(nr) <= 4, nr)
    await ctx.close()

# ---- part 8: the Journal page ----
def store8(jst, now_ms):
    """The Task 9 set moved so its last trades close today: 3 a day over the last 13 trading days; the first 4 trades are demo
    (not the last: on a Monday this week holds only today's trade, and Week must still show a live one)."""
    G, days = set7()
    k_now = (now_ms + 7 * 3600000 - 8 * 3600000) // 86400000          # roughly today's trading day (exact enough: trades sit mid-day)
    shift = (k_now - 12) - K0
    for i, t in enumerate(G):
        t["opened"] += shift * 86400000; t["closed"] += shift * 86400000
        if t["closed"] > now_ms - 60000: t["opened"] -= 86400000; t["closed"] -= 86400000     # nothing in the future
        t["month"] = time.strftime("%Y-%m", time.gmtime((t["closed"] + 8 * 3600000) / 1000))
        if i < 4: t["live"] = False
        jst["store"]["trades"][t["id"]] = {k: v for k, v in t.items() if k != "g"}
    return G
JV = "(() => { const v = jnView(); return v.length; })()"
async def part8(b):
    print("8) the Journal page")
    jst = journal_state(); G = store8(jst, int(time.time() * 1000))
    ctx, pg, *_ = await open_app(b, jst=jst, hash="overview")
    E = lambda js: pg.evaluate(js)
    await E("() => { try { localStorage.removeItem('finder-jn-view'); } catch (e) {} goPage('journal'); }")
    ok = await wait(pg, "() => !!document.querySelector('#jnPage .jntile')", 20)
    await E("() => document.querySelector('[data-jnrange=\"all\"]').click()")          # All loads every month it needs
    ok = ok and await wait(pg, "() => document.querySelectorAll('#jnTrades tr[data-jt]').length === 33", 20)
    r = await E("""() => { const t = [...document.querySelectorAll('#jnPage .jntile')], s = jnStats(jnView(), jnRules());
      return { labels: t.map(x => x.querySelector('.jnlbl').textContent), net: t[0] && t[0].querySelector('.jnval').textContent, want: jnSg(s.netR) + 'R', rows: document.querySelectorAll('#jnTrades tr[data-jt]').length, n: jnView().length }; }""")
    check("PAGE: the six tiles; NET RESULT shows the net R with its sign", ok and r["labels"] == ["NET RESULT", "WIN RATE", "AVERAGE WIN / LOSS", "PER TRADE", "PLAN SCORE", "BIGGEST RISK ON ONE PAIR"]
          and r["net"].startswith(r["want"]) and r["rows"] == r["n"] == 33, r)
    all_rows = r["rows"]
    await E("() => document.querySelector('[data-jnrange=\"week\"]').click()"); await asyncio.sleep(0.3)
    r = await E("() => [document.querySelectorAll('#jnTrades tr[data-jt]').length, JNV.range]")
    check("RANGE: Week shows fewer trades than All", r[1] == "week" and 0 < r[0] < all_rows, [r, all_rows])
    await E("() => document.querySelector('[data-jnrange=\"all\"]').click()")
    await E("() => document.querySelector('[data-jnlive=\"0\"]').click()"); await asyncio.sleep(0.3)
    r = await E("() => [...document.querySelectorAll('#jnTrades tr[data-jt]')].map(tr => JN.trades[tr.dataset.jt].live)")
    check("LIVE_DEMO: Demo shows only the demo trades", len(r) == 4 and not any(r), r)
    await E("() => document.querySelector('[data-jnlive=\"1\"]').click()"); await asyncio.sleep(0.3)
    r = await E("""() => { const h = jnHabits(jnView(), JN.days, jnRules(), JN.cancelled)[0], row = document.querySelector('#jnCosting [data-jnh]');
      const t = row && row.querySelector('.jnhtitle').textContent; row && row.click(); return { want: h.title, got: t, ids: h.ids.length, rows: document.querySelectorAll('#jnTrades tr[data-jt]').length }; }""")
    check("COSTING: the costliest habit first; its row filters the trades list to its trades", r["got"] == r["want"] and r["rows"] == r["ids"] and r["ids"] > 0, r)
    await E("() => { JNV.only = null; renderJournal(); }")
    await E("() => document.querySelector('[data-jnsplit=\"session\"]').click()"); await asyncio.sleep(0.3)
    r = await E("() => [document.querySelectorAll('#jnSplit tbody tr').length, jnSplits(jnView(), 'session', JN.days).length]")
    check("SPLIT: the Session table has a row per session", r[0] == r[1] and r[0] > 0, r)
    await E("() => { const i = document.getElementById('jnRuleOpen'); i.value = '3'; i.dispatchEvent(new Event('change', { bubbles: true })); }")
    await E("() => jnFlush()"); await asyncio.sleep(1)
    st = jst["store"]["settings"].get("rules") or {}
    r = await E("""() => { const keep = jnOpenCount; jnOpenCount = () => 3; try { const g = ruleGate('CT:EURUSD', { side: 'buy', lots: 0.01, price: 1.07, sl: 1.069, venue: 'ct' }); return [jnRules().maxOpen, g && g.rules.map(x => x.text)]; } finally { jnOpenCount = keep; } }""")
    check("RULES: trades open set to 3 → saved to the journal, and the order check uses 3", st.get("maxOpen") == 3 and r[0] == 3 and any("(your limit is 3)" in x for x in (r[1] or [])), [st, r])
    await ctx.close()
    ctx, pg, *_ = await open_app(b, hash="overview"); E = lambda js: pg.evaluate(js)
    await E("() => goPage('journal')"); await wait(pg, "() => JN.loaded.size > 0", 15); await asyncio.sleep(0.5)
    r = await E("() => document.getElementById('jnPage').innerText")
    check("EMPTY: an empty journal says so", "No trades yet in this range." in r, r[:200])
    await ctx.close()
    ctx = await b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    await setup(ctx); jst = journal_state(); store8(jst, int(time.time() * 1000)); await route_journal(ctx, jst)
    pg = await ctx.new_page(); pg.on("pageerror", lambda e: ERRS.append(str(e)))
    await pg.goto("http://localhost:8765/#journal"); await asyncio.sleep(1.5)
    await wait(pg, "() => !!document.querySelector('#jnPage .jntile')", 20); await asyncio.sleep(0.5)
    r = await pg.evaluate("() => [document.documentElement.scrollWidth, innerWidth, page]")
    check("PHONE: no sideways scroll on a phone", r[2] == "journal" and r[0] <= r[1], r)
    await ctx.close()

# ---- part 9: one trade ----
KL9 = """(() => { window.__kl = []; window.ctKlines = async (sym, iv, limit, keep, toMs) => {      // fake candles on any timeframe, logged
  window.__kl.push([sym, iv, limit]); const ms = CT_MS[iv], end = Math.floor((toMs || Date.now()) / ms) * ms, K = { t: [], o: [], h: [], l: [], c: [], qv: [] };
  for (let i = limit - 1; i >= 0; i--) { const t = end - i * ms, p = 1.08 + 0.002 * Math.sin(t / (ms * 7)), q = p + 0.0002 * Math.cos(t / ms);
    K.t.push(t); K.o.push(p); K.c.push(q); K.h.push(Math.max(p, q) + 0.0003); K.l.push(Math.min(p, q) - 0.0003); K.qv.push(0); }
  return K; }; })()"""
def store9(jst, now_ms):
    o = now_ms - 2 * 86400000
    base = {"sym": "CT:EURUSD", "name": "EUR/USD", "venue": "ct", "live": True, "acct": "900777", "dir": "buy", "entry": 1.08, "exit": 1.0815, "volume": 1000000,
            "session": "London", "setup": {"model": "NBB", "grade": "A"}, "pairRiskPct": 1, "openAtEntry": 0, "news": None, "aots": True}
    T = {
      "ct:L:900777:9001": {**base, "opened": o, "closed": o + 3 * 3600000, "stop": 1.079, "stopSrc": "placed", "riskMoney": 100, "net": 150, "R": 1.5,
                           "best": 1.0825, "bestAt": o + 2 * 3600000, "worst": 1.0795, "worstAt": o + 1800000, "mfeR": 2.5, "maeR": -0.5, "kept": 0.6},
      "ct:L:900777:9002": {**base, "opened": o + 5 * 3600000, "closed": o + 7 * 3600000, "stop": None, "stopSrc": None, "riskMoney": None, "net": 15, "R": None},   # 10,000 units × 0.0015
      "ct:L:900777:9003": {**base, "opened": o + 9 * 3600000, "closed": o + 11 * 3600000, "stop": 1.079, "stopSrc": "placed", "riskMoney": 100, "net": 100, "R": 1.0,
                           "best": 1.0815, "bestAt": o + 10 * 3600000, "worst": 1.0798, "worstAt": o + 9.5 * 3600000, "mfeR": 1.5, "maeR": -0.2, "kept": 0.67, "stopMoved": True},
    }
    for k, t in T.items():
        t["month"] = time.strftime("%Y-%m", time.gmtime((t["closed"] + 8 * 3600000) / 1000)); jst["store"]["trades"][k] = t
    return T
async def part9(b):
    print("9) one trade")
    jst = journal_state(); T = store9(jst, int(time.time() * 1000)); A, B, C = list(T)
    ctx, pg, *_ = await open_app(b, jst=jst, hash="overview")
    E = lambda js: pg.evaluate(js)
    await E("() => { try { localStorage.removeItem('finder-jn-trade'); } catch (e) {} }"); await E("() => " + KL9)
    await wait(pg, "() => JN.loaded.size > 0", 15)
    await pg.evaluate("id => jnOpenTrade(id)", A)
    ok = await wait(pg, "() => !!document.querySelector('#jnMain svg path.jntl')", 20)
    r = await E("() => [document.getElementById('jnPage').innerText, location.hash]")
    check("OPEN: the trade page shows the market, its R and the plan score", ok and "EUR/USD" in r[0] and "+1.5R" in r[0] and "Plan" in r[0] and r[1] == "#journal/" + A.replace(":", "%3A"), [ok, r[0][:160], r[1]])
    r = await E("""() => { const s = document.querySelector('#jnMain svg'), p = s.querySelector('path.jntl'), m = p.getAttribute('d').match(/M([\\d.]+),([\\d.]+)L([\\d.]+),([\\d.]+)/), t = JN.trades[JNV.view];
      const Y = v => +s.dataset.top + (+s.dataset.bot - +s.dataset.top) * (+s.dataset.hi - v) / (+s.dataset.hi - +s.dataset.lo), dot = s.querySelector('circle.jnin');
      return { dash: p.getAttribute('stroke-dasharray'), y1: +m[2], y2: +m[4], w1: Y(t.entry), w2: Y(t.exit), x1: +m[1], cx: +dot.getAttribute('cx') }; }""")
    check("LINE: a dashed line from the entry to the exit, at their prices", bool(r["dash"]) and abs(r["y1"] - r["w1"]) <= 2 and abs(r["y2"] - r["w2"]) <= 2 and abs(r["x1"] - r["cx"]) <= 2, r)
    r1 = await E("() => [document.getElementById('jnRan').getAttribute('aria-pressed'), !!document.querySelector('#jnMain path.jnbest')]")
    await E("() => document.getElementById('jnRan').click()"); await asyncio.sleep(0.3)
    r2 = await E("() => [document.getElementById('jnRan').getAttribute('aria-pressed'), !!document.querySelector('#jnMain path.jnbest')]")
    await pg.evaluate("id => jnOpenTrade(id)", C); await wait(pg, "() => !!document.querySelector('#jnMain svg path.jntl')", 10)
    r3 = await E("() => [document.getElementById('jnRan').getAttribute('aria-pressed'), !!document.querySelector('#jnMain path.jnbest')]")
    check("RAN_DEFAULT: How far it ran is on when a trade opens; a click hides it", r1 == ["true", True] and r2 == ["false", False] and r3 == ["true", True], [r1, r2, r3])
    t = await E("() => document.getElementById('jnPage').innerText")
    check("PARTIAL_LINE: best +1.5R → no partial-close sentence", "partial close" not in t.lower(), t[t.find("How you got out"):][:200])
    await pg.evaluate("id => jnOpenTrade(id)", A); await wait(pg, "() => !!document.querySelector('#jnMain svg path.jntl')", 10)
    t = await E("() => document.getElementById('jnPage').innerText")
    check("…best +2.5R → the partial-close sentence", "partial close" in t.lower(), t[t.find("How you got out"):][:200])
    await E("() => { window.__kl = []; JNC.clear(); document.querySelector('[data-jntf=\"1H\"]').click(); }")       # the 1H mini had the candles: ask afresh
    ok = await wait(pg, "() => window.__kl.some(x => x[1] === '1h')", 10)
    r = await E("() => [JSON.parse(localStorage.getItem('finder-jn-trade') || '{}').tf, document.querySelector('[data-jntf=\"1H\"]').getAttribute('aria-pressed')]")
    r2 = await E("() => [...document.querySelectorAll('.jnmini .jnminit')].map(x => x.textContent)")
    check("MINIS: three small charts, 1H, 4H and Daily by default", r2 == ["1H", "4H", "Daily"], r2)
    await E("() => document.querySelector('[data-jnmini=\"1\"][data-tf=\"5m\"]').click()"); await asyncio.sleep(0.3)
    r3 = await E("() => [JSON.parse(localStorage.getItem('finder-jn-trade') || '{}').minis, [...document.querySelectorAll('.jnmini .jnminit')].map(x => x.textContent), [...document.querySelectorAll('.jnmini .jntfread')].length]")
    check("…changing the middle one to 5m is saved, each with its one-line read", r3[0] == ["1H", "5m", "Daily"] and r3[1] == ["1H", "5m", "Daily"] and r3[2] == 3, r3)
    await pg.reload(); await asyncio.sleep(1.5); await wait(pg, "() => !!document.querySelector('[data-jntf]')", 15)
    r4 = await E("() => [page, JNV.view, document.querySelector('[data-jntf=\"1H\"]').getAttribute('aria-pressed')]")
    check("TF: 1H asks for 1H candles and stays 1H after a reload (the link reopens the trade)", ok and r == ["1H", "true"] and r4 == ["journal", A, "true"], [ok, r, r4])
    await E("() => " + KL9)
    await E("() => { const i = document.getElementById('jnWhy'); i.value = 'Clean NBB retest at London'; i.dispatchEvent(new Event('change', { bubbles: true })); }")
    await E("() => document.querySelector('[data-jnmis=\"Chased the entry\"]').click()")
    await E("() => jnFlush()"); await asyncio.sleep(1)
    st = jst["store"]["trades"][A]
    check("NOTES: Why you took it and a mistake are saved to the journal", st.get("why") == "Clean NBB retest at London" and st.get("mistakes") == ["Chased the entry"], {k: st.get(k) for k in ("why", "mistakes")})
    await pg.evaluate("id => jnOpenTrade(id)", C); await asyncio.sleep(0.5)
    r = await E("() => { const b = document.querySelector('[data-jnmis=\"Moved my stop\"]'); return [b.classList.contains('hint'), b.classList.contains('on')]; }")
    check("…Moved my stop is pointed out (not ticked) when the stop moved", r == [True, False], r)
    await pg.evaluate("id => jnOpenTrade(id)", B); await asyncio.sleep(0.5)
    t = await E("() => document.getElementById('jnPage').innerText")
    has = "What was your stop?" in t
    await E("() => { const i = document.getElementById('jnStop'); i.value = '1.079'; i.dispatchEvent(new Event('change', { bubbles: true })); }"); await asyncio.sleep(0.5)
    r = await pg.evaluate("id => { const t = JN.trades[id]; return [t.stop, t.stopSrc, t.R, jnScore(t, jnRules()), document.querySelector('#jnPage .jnhead').innerText]; }", B)
    check("TYPED_STOP: no stop → 'What was your stop?'; typing one gives the trade its R and plan score", has and r[0] == 1.079 and r[1] == "typed" and r[2] is not None and abs(r[2] - 1.5) < 0.01 and r[3] is not None and "+1.5R" in r[4], [has, r])
    await E("() => { window.__tw = null; twShow = (r, tab) => { window.__tw = [r, tab]; }; }")
    await pg.evaluate("id => jnOpenTrade(id)", A); await asyncio.sleep(0.3)
    await E("() => document.getElementById('jnOnChart').click()"); await asyncio.sleep(0.5)
    r = await E("() => [window.__tw, page]")
    check("OPEN_CHART: Open on the chart marks the trade there", r[0] is not None and r[0][1] == "hist" and r[0][0]["entry"] == 1.08 and r[0][0]["sym"] == "EURUSD" and r[1] == "charts", r)
    await ctx.close()

# ---- part 10: the daily journal and reminders ----
def pht_ms(y, mo, d, h, mi):                                   # a PHT wall-clock time → ms
    import calendar
    return (calendar.timegm((y, mo, d, h, mi, 0)) - 8 * 3600) * 1000
async def part10(b):
    print("10) the daily journal and reminders")
    jst = journal_state(); now = int(time.time() * 1000)
    k = (now + 7 * 3600000 - 8 * 3600000) // 86400000                 # today's trading day (New York winter: the session clock is UTC+7)
    def wk(x): return time.gmtime(x * 86400)[6] >= 5             # Saturday or Sunday
    y = k - 1
    while wk(y): y -= 1
    done, j = [], k
    while len(done) < 4:                                          # four weekdays in a row with the After written, ending yesterday
        j -= 1
        if not wk(j): done.append(j)
    for d in done: jst["store"]["days"][str(d)] = {"afterAt": d * 86400000 + 12 * 3600000, "stuck": "Yes"}
    jst["store"]["days"][str(y)].update({"fix": "Wait for the 15m close before entering"})
    at = (k * 86400000) + (10 - 7) * 3600000                     # today, 10:00 on the session clock
    for i, R in enumerate([1.5, -1.0]):
        tid = "ct:L:900777:950%d" % i
        jst["store"]["trades"][tid] = {"sym": "CT:XAUUSD", "name": "Gold", "venue": "ct", "live": True, "dir": "buy", "entry": 2000, "exit": 2001, "opened": at + i * 3600000,
            "closed": min(now - 60000, at + i * 3600000 + 1800000), "R": R, "net": R * 100, "riskMoney": 100, "stop": 1999, "stopSrc": "placed", "session": "Asia",
            "month": time.strftime("%Y-%m", time.gmtime((at + 8 * 3600000) / 1000))}
    ctx, pg, *_ = await open_app(b, jst=jst, hash="overview")
    E = lambda js: pg.evaluate(js)
    await wait(pg, "() => JN.loaded.size > 0", 15)
    await E("() => jnOpenDay()"); ok = await wait(pg, "() => !!document.getElementById('jnBefore') && !!document.getElementById('jnAfter')", 10)
    t = await E("() => document.getElementById('jnPage').innerText")
    check("RENDER: the daily journal shows both boxes and yesterday's one thing", ok and "Before you trade" in t and "After you trade" in t and "YOUR ONE THING FROM YESTERDAY" in t.upper()
          and "Wait for the 15m close before entering" in t, t[:300])
    # the four seeded weekdays, less any US or UK market holiday among them (those are skipped, so the count depends on today's date)
    r = await E("() => [Object.entries(JN.days).filter(([k, v]) => v && v.afterAt && !jnClosedDay(+k)).length, document.getElementById('jnStreakChip').textContent]")
    check("STREAK: the chip shows the review streak", r[0] >= 2 and r[1].startswith("%d day" % r[0]), r)
    r = await E("""() => { const k = s => tdKey(Date.parse(s + 'T12:00+08:00')), now = Date.parse('2026-12-28T12:00+08:00'), keep = JN.days;      // Mon 21 – Thu 24 Dec reviewed, Christmas Friday not, now Monday
      const days = Object.fromEntries(['2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24'].map(s => [k(s), { afterAt: 1 }])), G = [1, 2, 3, 4, 5].map(i => ({ id: 't' + i, R: 1, net: 10, notes: 'x' }));
      try { JN.days = days; return [jnDayStreak(now), jnHabits(G, days, undefined, [], now).find(h => h.k === 'journal').line]; } finally { JN.days = keep; } }""")
    check("STREAK_HOLIDAY: Christmas doesn't break it, on the chip and in What's costing you alike", r[0] == 4 and "review streak 4 days" in r[1], r)
    r = await E("""() => { const g = id => (document.querySelector('[data-jnafter=\"' + id + '\"] .jnval') || {}).textContent || '';
      return [g('trades'), g('result')]; }""")
    check("AFTER_NUMBERS: today's TRADES and RESULT from your trades", r[0].startswith("2") and r[1].startswith("+0.5R"), r)
    T = pht_ms(2026, 12, 11, 8, 45)
    r = await pg.evaluate("""T => { const keep = Date.now; Date.now = () => T; try { JNV.day = null; renderJournal();
        const t = document.getElementById('jnBefore').innerText; document.querySelector('[data-jnfeel=\"Rested\"]').click();
        const kb = jnDayKey(T, 'before'); return [kb, tdKey(T), (JN.days[kb] || {}).feel, !!(JN.days[kb] || {}).beforeAt, /For today, /.test(t)]; } finally { Date.now = keep; } }""", T)
    check("BEFORE_KEY: at 8:45 AM PHT, before Asia opens, Rested goes to the coming day (For today, …)", r[0] != r[1] and r[0] == r[1] + 1 and r[2] == ["Rested"] and r[3] and r[4], r)
    await E("() => { FC.call = { key: fcWeek(Date.now()).key, top3: [{ sym: 'CT:XAUUSD', name: 'Gold' }] }; JNV.day = null; renderJournal(); }")
    r = await E("() => { const b = document.querySelector('[data-jnmk=\"CT:XAUUSD\"]'); return b ? [b.textContent, b.classList.contains('on')] : null; }")
    check("FOCUS_PRETICK: Gold from Focus this week is ticked", r is not None and "Gold" in r[0] and r[1], r)
    r = await E("() => NC_KINDS.includes('Journal')")
    await E("() => { const b = document.getElementById('ncBell') || document.querySelector('[data-nc]'); typeof ncShow === 'function' && ncShow(true); typeof ncSetView === 'function' && ncSetView('set'); }"); await asyncio.sleep(0.3)
    t = await E("() => (document.getElementById('ncDrawer') || document.body).innerText")
    check("NC_KIND: Journal is a kind in Notification settings", r and "Journal" in t, r)
    await E("() => { typeof ncShow === 'function' && ncShow(false); }")
    J = "() => NC.filter(n => n.kind === 'Journal').length"
    T8 = pht_ms(2026, 12, 14, 8, 0)
    await E("() => { try { localStorage.removeItem('finder-jn-rem'); } catch (e) {} }")
    await pg.evaluate("T => jnRemTick(T)", T8)
    check("REM_OFF: reminders are off until you switch them on", await E(J) == 0, await E(J))
    await E("() => { JNV.day = null; renderJournal(); const i = document.getElementById('jnRemBAt'); i.value = '07:45'; i.dispatchEvent(new Event('change', { bubbles: true })); }")
    await E("() => { const c = document.getElementById('jnRemB'); c.checked = true; c.dispatchEvent(new Event('change', { bubbles: true })); }")    # the box redraws after each save: find it again
    T746 = pht_ms(2026, 12, 14, 7, 46)
    r0 = await E("() => jnRem().before")
    await pg.evaluate("T => jnRemTick(T)", T746); n1 = await E(J)
    await pg.evaluate("T => jnRemTick(T)", T746 + 60000); n2 = await E(J)
    n = await pg.evaluate("T => { const x = NC.find(n => n.kind === 'Journal'); return x ? [x.title, x.detail, x.action] : null; }", T746)
    await pg.evaluate("T => { NC.splice(0, NC.length, ...NC.filter(n => n.kind !== 'Journal')); localStorage.removeItem('finder-jn-rem'); jnPut('days', String(jnDayKey(T, 'before')), { feel: ['Calm'], beforeAt: T }); jnRemTick(T); }", T746)
    n3 = await E(J)
    check("REM_ON: Before on at 7:45 → one reminder at 7:46, not two; none once the box is done", r0 == {"on": True, "at": "07:45"} and n1 == 1 and n2 == 1 and n3 == 0
          and n == ["Fill in Before you trade", "About 2 minutes.", "journal-day"], [r0, n1, n2, n3, n])
    await ctx.close()

# ---- part 11: the final review's fixes (I1–I7) ----
P11 = "ct:demo:77:"
DG = lambda d, k, f: (d.get(k) or {}).get(f) if isinstance(d.get(k), dict) else None
def pos11(pid, opened_ago_ms, stop=1.07):
    return "{ id: '%s%s', venue: 'ct', live: false, acct: '77', sym: 'EURUSD', key: 'EURUSD', name: 'EUR/USD', dir: 'buy', opened: Date.now() - %d, entry: 1.08, volume: 100000, stop: %s }" % (P11, pid, opened_ago_ms, stop)
async def flush11(pg):
    await pg.evaluate("() => jnFlush()"); await asyncio.sleep(0.3)
async def part11(b):
    print("11) the final review's fixes")
    now = int(time.time() * 1000)
    import calendar; g = time.gmtime((now + 8 * 3600000) / 1000)
    m_start = calendar.timegm((g.tm_year, g.tm_mon, 1, 0, 0, 0)) * 1000 - 8 * 3600000      # this month's first day, 00:00 PHT
    closed_prev = m_start - 30 * 60000; prev_m = time.strftime("%Y-%m", time.gmtime((closed_prev + 8 * 3600000) / 1000))
    jst = journal_state()
    S = jst["store"]
    S["trades"]["ct:demo:77:7101"] = {"month": prev_m, "sym": "CT:EURUSD", "name": "EUR/USD", "venue": "ct", "live": False, "dir": "buy", "opened": closed_prev - 3600000, "closed": closed_prev,
                                       "entry": 1.08, "exit": 1.0836, "net": 90, "stop": 1.078, "stopSrc": "placed", "riskMoney": 50, "R": 1.8, "_t": {"R": closed_prev, "stop": closed_prev, "stopSrc": closed_prev, "net": closed_prev}}
    S["settings"] = {"syncedTo": closed_prev + 3600000, "synced:ct:demo:77": closed_prev + 3600000, "_t": {"syncedTo": 1, "synced:ct:demo:77": 1}}     # the old shared mark and the per-source one
    S["open"]["ct:live:999:5"] = {"sym": "CT:GBPUSD", "venue": "ct", "live": True, "acct": "999", "opened": now - 3600000, "_t": {"sym": 1}}     # another account's trade
    ctx, pg, jst, *_ = await open_app(b, jst=jst, hash="overview")
    E = pg.evaluate
    ok = await wait(pg, "() => JN.loaded.size > 0 && 'ct:live:999:5' in JN.open", 20)
    await E("""() => { window.__stub = { jnPositions, jnSetupAt, jnCalcRan, twDeals, twDealRows, twMxHist, jnSyncClosed, chName };
      jnCalcRan = async () => {}; jnSetupAt = () => 'unknown'; window.sitWins = () => []; }""")
    # I7: ruleGate never throws
    r = await E("""() => { chName = () => { throw new Error('journal script broke'); }; let out;
      try { out = ['ok', ruleGate('CT:XAUUSD', { side: 'buy', sl: 1, venue: 'ct' })]; } catch (e) { out = ['threw', String(e)]; } chName = __stub.chName; return out; }""")
    check("I7 RULEGATE_SAFE: ruleGate returns instead of throwing when a helper throws", ok and r[0] == "ok" and r[1] is None, r)
    # I3, I4: the plan checks (pure)
    r = await E("""() => { const R = { ...JN_RULES_DEF }, o = Date.now() - 864e5;
      const hist = { opened: o, closed: o + 36e5, session: 'London', net: 25 };                         // opened and closed while the app was shut
      const seen = { ...hist, setup: { model: 'NBB', grade: 'A' }, openAtEntry: 0, pairRiskPct: 1, news: { state: null }, stop: 1.07 };
      return [jnChecks(hist, R)[0].ok, jnScore(hist, R), jnScore({ ...seen, stop: null, stopSrc: null }, R), jnScore({ ...hist, stop: 1.07, stopSrc: 'typed' }, R),
        jnChecks({ ...seen, stopSrc: 'seen', stopAt: null }, R)[4].ok, jnChecks({ ...seen, stopSrc: 'typed' }, R)[4].ok,
        jnChecks({ ...seen, stopSrc: 'seen', stopAt: o + 30e3 }, R)[4].ok, jnChecks({ ...seen, stopSrc: 'seen', stopAt: o + 5 * 60e3 }, R)[4].ok, jnScore({ ...seen, stopSrc: 'placed' }, R)]; }""")
    check("I3 HIST_BLANK: a trade never seen open has setup unknown and no plan score, even with a typed stop; seen open with no stop is scored from 5", r[:4] == [None, None, 100, None], r)
    check("I4 STOP_CHECK: a stop first seen late or typed in is unknown; seen within a minute passes; added later fails", r[4:] == [None, None, True, False, 100], r)
    # I4: the watcher's first look and a late look leave the stop's timing unknown; a quick look knows it
    r = await E("""() => { const R = { ...JN_RULES_DEF };
      jnPositions = () => [%s]; JW.looked = false; jnSeeOpen();
      jnPositions = () => [%s, %s, %s]; jnSeeOpen();
      return ['8001', '8002', '8003'].map(p => { const o = JN.open['%s' + p] || {}; return [o.stopSrc, jnChecks(o, R)[4].ok]; }); }""" % (pos11(8001, 2 * 3600000), pos11(8001, 2 * 3600000), pos11(8002, 3 * 60000), pos11(8003, 10000), P11))
    check("I4 FIRST_LOOK: first look and a 3-minute-late look → unknown; a look 10 s after the open → set from the start", r == [["seen", None], ["seen", None], ["seen", True]], r)
    # I1: another device recorded more about the same trade; this one knows less and must not overwrite it
    T0 = now - 20000
    S["open"][P11 + "7001"] = {"sym": "CT:EURUSD", "venue": "ct", "live": False, "acct": "77", "dir": "buy", "opened": T0, "entry": 1.08, "volume": 100000, "stop": 1.07,
        "stopSrc": "placed", "stopAt": T0 - 2000, "setup": {"model": "NBB", "grade": "A"}, "askedOnce": {"rules": ["session"], "placed": True}, "riskMoney": 10,
        "_t": {k: T0 for k in ["sym", "venue", "live", "acct", "dir", "opened", "entry", "volume", "stop", "stopSrc", "stopAt", "setup", "askedOnce", "riskMoney"]}}
    await E("() => { jnPositions = () => [%s]; JW.looked = true; jnSeeOpen(); }" % pos11(7001, 20000).replace("Date.now() - 20000", str(T0)))
    await flush11(pg); o = S["open"].get(P11 + "7001", {})
    check("I1 OPEN_KEEP: a device that knows less doesn't overwrite placed, askedOnce or the setup", o.get("stopSrc") == "placed" and DG(o, "askedOnce", "placed") is True and DG(o, "setup", "model") == "NBB", {k: o.get(k) for k in ["stopSrc", "askedOnce", "setup", "stopAt"]})
    S["trades"][P11 + "7001"] = {"month": time.strftime("%Y-%m", time.gmtime((now + 8 * 3600000) / 1000)), "sym": "CT:EURUSD", "opened": T0, "closed": now - 5000, "net": 150, "R": 15, "riskMoney": 10,
        "stopSrc": "placed", "setup": {"model": "NBB", "grade": "A"}, "askedOnce": {"rules": ["session"], "placed": True}, "_t": {k: T0 for k in ["sym", "opened", "R", "riskMoney", "stopSrc", "setup", "askedOnce"]} | {"closed": now - 5000, "net": now - 5000}}
    await E("""() => { CTT.state = 'ready'; CTT.acct = { ctidTraderAccountId: 77 }; CTT.live = false; jnPositions = () => []; twDeals = async () => [];
      twDealRows = async () => [{ pid: '7001', sym: 'EURUSD', dir: 'Buy', opened: %d, closed: Date.now() - 5000, entry: 1.08, close: 1.0815, net: 150, vol: 100000 }]; }""" % T0)
    await E("() => jnSyncClosed(90, true)"); await flush11(pg); t = S["trades"].get(P11 + "7001", {})
    check("I1 CLOSE_KEEP: closing on the device that knew less keeps the other's setup, stop source and R", DG(t, "setup", "model") == "NBB" and t.get("stopSrc") == "placed" and abs((t.get("R") or 0) - 15) < 1e-6, {k: t.get(k) for k in ["setup", "stopSrc", "R", "askedOnce"]})
    n = jst["calls"].count("get")
    await E("() => { JN.getAt = 0; document.dispatchEvent(new Event('visibilitychange')); }"); await asyncio.sleep(0.8)
    check("I1 REFRESH: coming back to the page re-reads the journal", jst["calls"].count("get") == n + 1, jst["calls"].count("get") - n)
    # I2: last month's trade in the sync tail keeps its stop and R
    await E("() => { twDealRows = async () => [{ pid: '7101', sym: 'EURUSD', dir: 'Buy', opened: %d, closed: %d, entry: 1.08, close: 1.0836, net: 90, vol: 100000 }]; }" % (closed_prev - 3600000, closed_prev))
    await E("() => jnSyncClosed(90, true)"); await flush11(pg); t = S["trades"].get(P11 + "7101", {})
    check("I2 MONTH_TAIL: a trade from last month in the sync tail keeps its stop and R", t.get("R") == 1.8 and t.get("stop") == 1.078 and t.get("stopSrc") == "placed", {k: t.get(k) for k in ["R", "stop", "stopSrc"]})
    # I5: one sync mark per source; open ids from another account don't force a resync
    await E("""() => { localStorage.setItem(MXT_KEY, JSON.stringify({ key: 'mx-fake-key', secret: 'mx-fake-secret' })); twDealRows = async () => [];
      twMxHist = async () => [{ positionId: 'm1', symbol: 'BTC_USDT', positionType: 1, createTime: Date.now() - 4 * 36e5, updateTime: Date.now() - 3 * 36e5, openAvgPrice: 60000, realised: 12, closeVol: 1 }];
      jnPut('settings', null, { syncedTo: Date.now(), 'synced:ct:demo:77': Date.now() }); }""")
    await E("() => jnSyncClosed()"); r = await E("() => !!(JN.trades['mx:live:futures:m1'] || {}).closed")
    check("I5 PER_SOURCE: a MEXC trade before the cTrader mark still comes in", r, r)
    r = await E("""async () => { localStorage.removeItem(MXT_KEY); let n = 0, force = null; Object.keys(JN.open).filter(id => id.startsWith('ct:demo:77:')).forEach(id => delete JN.open[id]);
      if (!('ct:live:999:5' in JN.open)) return 'other account missing'; jnSyncClosed = async () => { n++; };
      jnPositions = () => []; jnSeeOpen(); jnSyncClosed = __stub.jnSyncClosed; twDeals = async (f, fo) => { force = fo; return []; }; await jnSyncClosed(); return [n, force]; }""")
    check("I5 OTHER_ACCT: an open trade on another account doesn't force a resync", r == [0, False], r)
    await E("() => { CTT.state = 'off'; CTT.acct = null; Object.assign(window, __stub); }")
    await ctx.close()
    # I6: the login renews itself, warns 3 days before it ends, and ends on time
    jst = journal_state(); jst["renew"] = True
    ctx, pg, jst, *_ = await open_app(b, jst=jst, storage={"finder-auth": json.dumps({"token": "test-token", "exp": now + 5 * 864 * 10**5})}, hash="overview")
    ok = await wait(pg, "() => (JSON.parse(localStorage.getItem('finder-auth')) || {}).token !== 'test-token'", 10)
    a = await pg.evaluate("() => JSON.parse(localStorage.getItem('finder-auth'))")
    check("I6 RENEW: 5 days left → the check's fresh token is kept", ok and a["token"].startswith("tok-j-0-") and a["exp"] > now + 29 * 864 * 10**5, a)
    await ctx.close()
    jst = journal_state(); jst["down"] = True
    ctx, pg, jst, *_ = await open_app(b, jst=jst, storage={"finder-auth": json.dumps({"token": "test-token", "exp": now + 2 * 864 * 10**5})}, hash="overview")
    ok = await wait(pg, "() => NC.some(n => /login on this device ends/i.test(n.title))", 10)
    r = await pg.evaluate("() => NC.filter(n => /login on this device ends/i.test(n.title)).map(n => [n.kind, n.title])")
    check("I6 WARN: under 3 days left (offline) → one bell warning", ok and len(r) == 1 and r[0][0] == "System", r)
    await pg.evaluate("() => { localStorage.setItem('finder-auth', JSON.stringify({ token: 'test-token', exp: Date.now() + 2000 })); authApply(); }")
    await asyncio.sleep(3)
    r = await pg.evaluate("() => [document.body.classList.contains('authoff'), authOn()]")
    check("I6 EXPIRES: when the login ends, trading hides without a reload", r == [True, False], r)
    await ctx.close()

# ---- part 12: the deferred minors (M1–M7) ----
async def part12(b):
    print("12) the deferred minors")
    jst = journal_state(); kst = keeper_state()
    ctx, pg, jst, kst, _ = await open_app(b, jst=jst, kst=kst, hash="journal/%E0%A4%A")      # M3: a broken link must not stop the app
    E = pg.evaluate
    ok = await wait(pg, "() => JN.loaded.size > 0", 20)
    n0 = len(ERRS)
    await E("() => { location.hash = '#journal/%E0%A4%A'; }"); await asyncio.sleep(0.8)
    check("M3 BAD_LINK: a broken #journal link on start and on a hash change throws nothing", ok and not [e for e in ERRS if "URI" in e] and len(ERRS) == n0, ERRS[-3:])
    # M1: a trade whose candles never load gets ranFail after 3 tries, and stops being retried
    r = await E("""async () => { const id = 'ct:demo:77:9101', o = Date.now() - 2 * 36e5;
      JN.trades[id] = { sym: 'CT:EURUSD', venue: 'ct', opened: o, closed: o + 36e5, entry: 1.08, month: jnMonth(o + 36e5) };
      const keep = jnRanCandles; let n = 0; jnRanCandles = async () => { n++; throw new Error('no candles'); };
      for (let i = 0; i < 5; i++) { if (!JN.trades[id].ranFail && !JW.ran.includes(id)) JW.ran.push(id); jnRanPump(); await new Promise(r => setTimeout(r, 120)); }
      jnRanCandles = keep; return [n, JN.trades[id].ranFail === true]; }""")
    check("M1 RAN_FAIL: after 3 failed tries the trade says it couldn't load the candles, and stops trying", r == [3, True], r)
    # M2: an edit made while a slow save is on its way is still sent when that save ends
    jst["put_delay"] = 6
    await E("() => { jnPut('days', tdKey(Date.now()), { before: 'first' }); jnFlush(); }"); await asyncio.sleep(0.5)
    await E("() => { jnPut('days', tdKey(Date.now()), { after: 'second' }); jnFlush(); }")      # the timer firing during the slow save
    jst["put_delay"] = 0
    await asyncio.sleep(12)
    r = [json.dumps(x.get("days") or {}) for x in jst["bodies"]]
    check("M2 FLUSH_REARM: an edit made during a slow save is sent after it", any("second" in x for x in r), r)
    # M4: a market holiday is greyed on the Journal calendar like a weekend
    r = await E("""() => { const keep = holEntries, k = tdKey(Date.now()); holEntries = (a, b) => a === k ? [{ mk: 'US', half: false, name: 'Test day' }] : [];
      const box = document.createElement('div'); box.innerHTML = jnCalHTML(); holEntries = keep;
      const d = box.querySelector('.jncal > div.tdy'); return d ? d.classList.contains('we') : 'no today'; }""")
    check("M4 HOLIDAY_GREY: a US or UK market holiday is greyed on the calendar", r is True, r)
    # M6: a limit order that fills after 2 minutes still carries the rule it was asked about
    r = await E("""() => { const keep = jnPositions; JW.looked = true; JW.placed = [];
      jnPlaced('EURUSD', { side: 'buy', type: 'limit', sl: 1.07, asked: ['session'] });
      jnPlaced('GBPUSD', { side: 'buy', type: 'market', sl: 1.25, asked: ['pair'] });
      JW.placed.forEach(p => p.at -= 3 * 60e3);
      const mk = (pid, sym) => ({ id: 'ct:demo:77:' + pid, venue: 'ct', live: false, acct: '77', sym, key: sym, name: sym, dir: 'buy', opened: Date.now() - 5000, entry: 1.08, volume: 100000, stop: 1.07 });
      jnPositions = () => [mk('9201', 'EURUSD'), mk('9202', 'GBPUSD')]; jnSeeOpen(); jnPositions = keep;
      const a = JN.open['ct:demo:77:9201'] || {}, m = JN.open['ct:demo:77:9202'] || {};
      return [!!(a.askedOnce && a.askedOnce.placed), a.stopSrc, !!m.askedOnce]; }""")
    check("M6 PENDING_ASKED: a limit order filling 3 minutes later keeps 'asked once more'; a market order that old doesn't match", r == [True, "placed", False], r)
    # M5: a 401 that isn't the journal's own "Log in again." leaves the login and the keys alone
    jst["proxy401"] = True; kst["proxy401"] = True
    r = await E("""async () => { const out = [];
      try { await authApi('check'); } catch (e) { out.push(e.status); }
      try { await ctKeeper('get'); } catch (e) { out.push(e.status); }
      return [out, authOn(), !!localStorage.getItem('finder-auth')]; }""")
    check("M5 FOREIGN_401: a 401 from something in between keeps you logged in", r == [[401, 401], True, True], r)
    jst["proxy401"] = False; kst["proxy401"] = False
    try: await E("""async () => { localStorage.setItem('finder-auth', JSON.stringify({ token: 'nope', exp: Date.now() + 864e5 })); try { await authApi('check'); } catch (e) {} }""")
    except Exception: pass                                          # logging out reloads the page
    ok = await wait(pg, "() => !authOn() && localStorage.getItem('finder-auth') === null", 10)
    check("M5 OWN_401: the journal's own 'Log in again.' still logs you out", ok)
    await ctx.close()

PARTS = {"part1": part1, "part2": part2, "part3": part3, "part4": part4, "part5": part5, "part6": part6, "part7": part7, "part8": part8, "part9": part9, "part10": part10, "part11": part11, "part12": part12}
async def main():
    serve()
    want = [a for a in sys.argv[1:] if a in PARTS] or list(PARTS)
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for name in want:
            try: await PARTS[name](b)
            except Exception as e: check(name + " ran without a crash", False, str(e)[:300])
        print("errors:", F + ERRS[:4] or "none")
        await b.close()
asyncio.run(main())
