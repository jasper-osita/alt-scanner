"""Trading journal: the login for your trading (part1), what a logged-out device hides (part2), and the journal itself (later parts)."""
import asyncio, sys, os, re, json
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

PARTS = {"part1": part1, "part2": part2}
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
