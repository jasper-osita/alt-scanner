import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from t_phone import phone_page
from playwright.async_api import async_playwright
# Settings: one page listing every setting with where it stands and a button to its own box; the gear, ⋯ menu, Home list,
# account picker and phone Menu all reach it; the account picker's live accounts read "Live (locked)".
errs = []
def check(name, ok, info=""):
    print(("   ok " if ok else "   FAIL ") + name + (f" · {info}" if info != "" else ""))
    if not ok: errs.append(name)

async def desktop(pw):
    print("1) desktop")
    b, ctx, pg, q, perr = await phone_page(pw, opts={"viewport": {"width": 1440, "height": 900}})
    await pg.wait_for_function("() => CT.state === 'ready'", timeout=30000)
    vis = await q("() => { const g = document.getElementById('setBtn'); return !!(g && g.getClientRects().length) && g.getAttribute('aria-label'); }")
    await pg.click("#setBtn"); await asyncio.sleep(0.4)
    r = await q("() => [page, !document.getElementById('setPage').classList.contains('pg-off'), [...document.querySelectorAll('#setPage .setrow')].map(x => x.dataset.set)]")
    check("SET_GEAR: the gear in the top bar opens the Settings page with every section", vis == "Settings" and r[0] == "settings" and r[1] and r[2] == ["login", "ct", "trade", "guard", "nc", "chart", "boards", "crypto", "sync", "app"], [vis, r])
    await asyncio.sleep(3.2)
    r = await q("() => Object.fromEntries([...document.querySelectorAll('#setPage .setrow')].map(x => [x.dataset.set, x.querySelector('.settx span').textContent]))")
    check("SET_STATUS: login days left, cTrader connected with its broker, live accounts locked, confirm on, notifications counted, app version",
          "Logged in · 20 days left" in r["login"] and r["ct"].startswith("Connected · ") and "Live accounts: locked" in r["trade"] and "you confirm each order" in r["trade"]
          and "of 10 kinds on" in r["nc"] and "Version 20" in r["app"] and r["sync"].startswith("Off"), r)
    # each button opens its own box
    await pg.click('#setPage [data-sa="ctset"]'); await asyncio.sleep(0.4)
    a = await q("() => [document.getElementById('dlg').open, document.querySelector('#dlg h3') && document.querySelector('#dlg h3').textContent]")
    await q("() => document.getElementById('dlg').close()"); await asyncio.sleep(0.2)
    await pg.click('#setPage [data-sa="trset"]'); await asyncio.sleep(0.4)
    t = await q("() => !!document.getElementById('tsAcct') && !!document.getElementById('tsAcct').getClientRects().length")
    await q("() => { const d = document.getElementById('dlg'); if (d.open) d.close(); if (typeof chModalClose === 'function') chModalClose(); }"); await asyncio.sleep(0.2)
    await pg.click('#setPage [data-sa="nc"]'); await asyncio.sleep(0.4)
    n = await q("() => [document.getElementById('ncDrawer').classList.contains('open'), !document.getElementById('ncSet').hidden]")
    await q("() => ncShow(false)"); await asyncio.sleep(0.2)
    await pg.click('#setPage [data-sa="sync"]'); await asyncio.sleep(0.4)
    s = await q("() => { const t = document.querySelector('[data-cst].on'); return t && t.dataset.cst; }")
    await q("() => chModalClose()"); await asyncio.sleep(0.2)
    await pg.click('#setPage [data-sa="chart"]'); await asyncio.sleep(0.4)
    c = await q("() => !!document.querySelector('.chcsn')")
    await q("() => chModalClose()"); await asyncio.sleep(0.2)
    await pg.click('#setPage [data-sa="guard"]'); await asyncio.sleep(0.5)
    g = await q("() => page")
    check("SET_BUTTONS: cTrader settings, Trade settings, Notification settings, Sync, Chart settings and the guard each open their own box or page",
          a == [True, "Connect cTrader"] and t and n == [True, True] and s == "sy" and c and g == "trade", [a, t, n, s, c, g])
    # the other ways in
    m = await q("""() => { const L = []; const f = window.chMenu; window.chMenu = (a, items) => { L.push(...items.map(i => i.l).filter(Boolean)); }; mMoreMenu(document.getElementById('mMore')); window.chMenu = f; return L; }""")
    await q("() => goPage('overview')"); await q("() => { const f = window.chMenu; window.chMenu = (a, items, o) => o.onPick('allset'); mMoreMenu(document.getElementById('mMore')); window.chMenu = f; }"); await asyncio.sleep(0.3)
    p1 = await q("() => page")
    h = await q("() => { tbActivate && TB.home && tbActivate(TB.home); return !!document.querySelector('#homeNav [data-hp=\"settings\"]'); }")
    check("SET_WAYS_IN: ⋯ has Settings and Chart settings (Settings opens the page); Home lists Settings under App", "Settings" in m and "Chart settings" in m and p1 == "settings" and h and await q("() => PAGE_INFO.settings.g") == "APP", [m, p1, h])
    # the account picker
    r = await q("""() => { const A = [{ ctidTraderAccountId: 1, isLive: false, traderLogin: 1 }, { ctidTraderAccountId: 2, isLive: true, traderLogin: 2 }, { ctidTraderAccountId: 3, isLive: true, traderLogin: 3 }];
      const h = trAcctGroups(A, '1', { live: false }); return [/Live \\(locked\\) <span class="mute">2<\\/span>/.test(h), /Inactive/.test(h)]; }""")
    await q("() => goPage('charts')"); await asyncio.sleep(1.5)
    k = await q("() => { trAcctPop(); const p = document.getElementById('chAcctPop'); return [...p.querySelectorAll('[data-aa]')].map(b => b.dataset.aa + ':' + b.textContent.trim()); }")
    await q("() => { const p = document.getElementById('chAcctPop'); p.querySelector('[data-aa=\"all\"]').click(); }"); await asyncio.sleep(0.4)
    p2 = await q("() => page")
    check("SET_PICKER: live accounts read 'Live (locked)', not 'Inactive'; the picker links to cTrader settings and All settings", r == [True, False] and "ct:cTrader settings…" in k and "all:All settings…" in k and p2 == "settings", [r, k, p2])
    # logged out: the page says so and offers Log in
    r = await q("""() => { const a = localStorage.getItem('finder-auth'); localStorage.removeItem('finder-auth'); sessionStorage.removeItem('finder-auth'); document.getElementById('setPage')._h = ''; setRender();
      const row = document.querySelector('#setPage [data-set="login"]'), out = [row.querySelector('.settx span').textContent, [...row.querySelectorAll('[data-sa]')].map(b => b.dataset.sa), row.querySelector('.setwarn') != null];
      localStorage.setItem('finder-auth', a); document.getElementById('setPage')._h = ''; setRender(); return out; }""")
    m = await q("""() => { const L = []; const f = window.chMenu; window.chMenu = (a, items) => { L.push(...items.map(i => i.l)); }; document.querySelector('#setPage [data-sa="logout"]').click(); window.chMenu = f; return [L, authOn()]; }""")
    check("SET_LOGOUT_ASKS: Log out… opens the Log out / Log out all devices menu and doesn't log out on one click", m == [["Log out", "Log out all devices"], True], m)
    check("SET_LOGGED_OUT: logged out, the login row says what's hidden and offers Log in", r[0].startswith("Not logged in") and r[1] == ["login"] and r[2], r)
    check("SET_NO_PAGE_ERRORS (desktop)", not perr, perr)
    await b.close()

async def phone(pw):
    print("2) phone")
    b, ctx, pg, q, perr = await phone_page(pw)
    await q("() => { ncShow(false); phTab('menu'); }"); await asyncio.sleep(0.4)
    await pg.click('#phMenuList [data-mi="settings"]'); await asyncio.sleep(0.6)
    r = await q("""() => { const row = document.querySelector('#setPage [data-set="ct"]'), tx = row.querySelector('.settx').getBoundingClientRect(), ac = row.querySelector('.setacts').getBoundingClientRect(), bt = row.querySelector('.setacts .btn').getBoundingClientRect();
      return [page, !document.getElementById('setPage').classList.contains('pg-off'), ac.top >= tx.bottom - 1, bt.height >= 44, document.documentElement.scrollWidth <= innerWidth]; }""")
    check("SET_PHONE: Menu → Settings opens the page; each row's buttons sit under its text, 44 px tall, nothing wider than the screen", r == ["settings", True, True, True, True], r)
    check("SET_NO_PAGE_ERRORS (phone)", not perr, perr)
    await b.close()

async def main():
    serve()
    async with async_playwright() as pw:
        for f in (desktop, phone):
            try: await f(pw)
            except Exception as e: errs.append(f"{f.__name__} ran without a crash"); print("   FAIL", f.__name__, "crashed ·", e)
    print("errors:", errs if errs else "none")
asyncio.run(main())
