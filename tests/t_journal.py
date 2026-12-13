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

PARTS = {"part1": part1, "part2": part2, "part3": part3, "part4": part4, "part5": part5, "part6": part6}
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
