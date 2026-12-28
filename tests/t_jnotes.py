"""Journal notes (spec 2026-12-27-journal-notes-design.md): the notes page (part1), pictures (part2), edits, tags and the template (part3),
trades added by hand (part4), the day's page and the phone (part5)."""
import asyncio, sys, os, re, json, time, base64
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from mock import *
from playwright.async_api import async_playwright
F = []; ERRS = []; SHOTS = os.environ.get("SHOTS")
def check(name, ok, detail=""):
    print(("   ok " if ok else "   FAIL ") + name + (" · " + str(detail)[:600] if detail and not ok else ""))
    if not ok: F.append(name)
A, B = "ct:live:900777:9001", "ct:live:900777:9002"
KL = """(() => { window.ctKlines = async (sym, iv, limit, keep, toMs) => { const ms = CT_MS[iv], end = Math.floor((toMs || Date.now()) / ms) * ms, K = { t: [], o: [], h: [], l: [], c: [], qv: [] };
  for (let i = limit - 1; i >= 0; i--) { const t = end - i * ms, p = 1.08 + 0.002 * Math.sin(t / (ms * 7)), q = p + 0.0002 * Math.cos(t / ms); K.t.push(t); K.o.push(p); K.c.push(q); K.h.push(Math.max(p, q) + 0.0003); K.l.push(Math.min(p, q) - 0.0003); K.qv.push(0); }
  return K; }; })()"""
def state():
    jst = journal_state(); o = int(time.time() * 1000) - 3 * 3600000
    base = {"sym": "CT:EURUSD", "name": "EUR/USD", "venue": "ct", "live": True, "acct": "900777", "dir": "buy", "entry": 1.08, "exit": 1.0815, "volume": 1000000, "session": "London", "setup": {"model": "NBB", "grade": "A"},
            "riskPct": 1, "pairRiskPct": 1, "openAtEntry": 0, "news": None, "aots": True, "stop": 1.079, "stopSrc": "placed", "riskMoney": 100, "net": 150, "R": 1.5, "best": 1.0825, "worst": 1.0795, "bestAt": o + 3600000, "worstAt": o + 1800000, "mfeR": 2.5, "maeR": -0.5, "kept": 0.6}
    for k, x in ((A, {"notes": "Old note\nsecond line"}), (B, {"opened": o + 1000, "closed": o + 2 * 3600000 + 1000})):
        t = {**base, "opened": o, "closed": o + 2 * 3600000, **x}; t["month"] = time.strftime("%Y-%m", time.gmtime((t["closed"] + 8 * 3600000) / 1000)); jst["store"]["trades"][k] = t
    return jst
async def open_app(b, jst, phone=False, hash="journal"):
    ctx = await (b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True) if phone else b.new_context(viewport={"width": 1400, "height": 1000}))
    await setup(ctx); await route_journal(ctx, jst); await route_keeper(ctx, keeper_state()); await ctx.add_init_script("window.addEventListener('DOMContentLoaded', () => { %s });" % KL)
    pg = await ctx.new_page(); pg.on("pageerror", lambda e: ERRS.append(str(e)))
    await pg.goto("http://localhost:8765/#" + hash); await wait(pg, "() => typeof JN !== 'undefined' && Object.keys(JN.trades).length > 0")
    return ctx, pg
async def wait(pg, js, secs=15):
    for _ in range(secs * 5):
        try:
            if await pg.evaluate(js): return True
        except Exception: pass
        await asyncio.sleep(0.2)
    return False
async def trade(pg, id): await pg.evaluate("id => jnOpenTrade(id)", id); await wait(pg, "() => !!document.querySelector('.jned .jnl')")
PAGE = "id => (JN.trades[id].page || []).map(b => b.k + (b.d ? '+' : '') + ':' + (b.k === 'pic' ? b.c : (b.x || []).map(r => typeof r === 'string' ? r : '<' + r[1] + '>' + r[0]).join('')))"
async def saved(pg, jst, id, w="trades"):
    await pg.evaluate("async () => { jneCommitAll(); await jnFlush(); }"); await asyncio.sleep(0.2); return (jst["store"][w].get(id) or {}).get("page")
async def clear(pg): await pg.click(".jned"); await pg.keyboard.press("Control+a"); await pg.keyboard.press("Backspace")
PNG = """(w, h, c) => { const v = document.createElement('canvas'); v.width = w; v.height = h; const g = v.getContext('2d'); g.fillStyle = c; g.fillRect(0, 0, w, h); return new Promise(r => v.toBlob(b => r(new File([b], 'shot.png', { type: 'image/png' })), 'image/png')); }"""
PASTE = "async ([sel, w, h]) => { const f = await (%s)(w, h, '#2962ff'), d = new DataTransfer(); d.items.add(f); (sel ? document.querySelector(sel) : document.body).dispatchEvent(new ClipboardEvent('paste', { clipboardData: d, bubbles: true, cancelable: true })); }" % PNG
TEXT = "t => { const d = new DataTransfer(); d.setData('text/plain', t.text); if (t.html) d.setData('text/html', t.html); document.querySelector('.jned').dispatchEvent(new ClipboardEvent('paste', { clipboardData: d, bubbles: true, cancelable: true })); }"

async def part1(b):
    print("1) the notes page"); jst = state(); ctx, pg = await open_app(b, jst); await wait(pg, "() => !!document.querySelector('#jnTrades tr[data-jt]')"); await pg.locator("#jnTrades tr[data-jt]").last.click(); ok = await wait(pg, "() => JNV.view === '%s' && !!document.querySelector('.jned .jnl')" % A); check("ROW: a click on a logged trade in the list opens it", ok, await pg.evaluate("() => JNV.view")); await trade(pg, A)
    r = await pg.evaluate("() => [[...document.querySelectorAll('.jnl')].map(l => l.textContent), document.querySelectorAll('.jnl[data-hint]').length, JN.trades['%s'].page === undefined]" % A)
    check("OPEN: your old note first, then the template; nothing saved yet", r[0][:3] == ["Old note", "second line", "Pre-market"] and "Hindsight" in r[0] and r[1] == 5 and r[2], r)
    await clear(pg); await pg.keyboard.type("# Entry"); await pg.keyboard.press("Enter"); await pg.keyboard.type("I saw a "); await pg.keyboard.press("Control+b"); await pg.keyboard.type("sweep"); await pg.keyboard.press("Control+b"); await pg.keyboard.type(" first")
    await pg.keyboard.press("Enter"); await pg.keyboard.type("- one"); await pg.keyboard.press("Enter"); await pg.keyboard.type("two"); await pg.keyboard.press("Enter"); await pg.keyboard.press("Enter"); await pg.keyboard.type("[] Risk ok"); await asyncio.sleep(1)
    r = await pg.evaluate(PAGE, A); check("TYPE: heading, bold, list and checkbox as you type", r == ["h:Entry", "p:I saw a <b>sweep first", "li:one", "li:two", "ck:Risk ok"], r)
    box = await pg.locator(".jnl[data-k=ck]").bounding_box(); await pg.mouse.click(box["x"] + 9, box["y"] + 11); await asyncio.sleep(1)
    v = await saved(pg, jst, A); check("SAVED: on the server, the box ticked, plain data", v and v[-1].get("k") == "ck" and v[-1].get("d") is True and v[0] == {"k": "h", "x": ["Entry"]}, v)
    # another save lands while typing
    await pg.click(".jnl[data-k=h]"); await pg.keyboard.press("End"); await pg.keyboard.type(" abc"); await pg.evaluate("() => jnPut('settings', null, { x1: 1 })"); await pg.keyboard.type("def"); await asyncio.sleep(0.2)
    r = await pg.evaluate("() => [document.querySelector('.jnl').textContent, document.activeElement.className]"); check("REDRAW: another save while you type keeps the text and the caret", r == ["Entry abcdef", "jned"], r)
    await pg.keyboard.press("Control+z"); await pg.keyboard.press("Control+z"); r1 = await pg.evaluate("() => document.querySelector('.jnl').textContent"); [await pg.keyboard.press("Control+y") for _ in range(3)]
    r2 = await pg.evaluate("() => document.querySelector('.jnl').textContent"); check("UNDO: Ctrl+Z takes typing back, Ctrl+Y does it again", r1 != "Entry abcdef" and r2 == "Entry abcdef", [r1, r2])
    await pg.keyboard.press("End"); await pg.keyboard.type("!"); await pg.evaluate("id => jnOpenTrade(id)", B); await asyncio.sleep(0.3); r = await pg.evaluate(PAGE, A); check("LEAVE: straight to the next trade, nothing lost", r[0] == "h:Entry abcdef!", r)
    # a click that leaves the page's editor still lands
    await pg.click(".jned"); await pg.keyboard.type("x"); await pg.click("[data-jnstar='4']"); await asyncio.sleep(0.3); r = await pg.evaluate("id => [JN.trades[id].stars, !!JN.trades[id].page]", B); check("CLICK: leaving the notes with a click does what you clicked", r == [4, True], r)
    # pasted text
    await clear(pg); await pg.evaluate(TEXT, {"text": "# Plan\n- wait\n- [x] done\n<img src=x onerror=\"window.__bad=1\">\n<script>window.__bad=1</script>", "html": "<h1 onclick='window.__bad=1'>Plan</h1><img src=x onerror='window.__bad=1'>"}); await asyncio.sleep(1)
    r = await pg.evaluate(PAGE, B); x = await pg.evaluate("() => [window.__bad || 0, document.querySelectorAll('.jned img, .jned script').length]")
    check("PASTE: plain lines, headings and lists read; no code runs", r[:3] == ["h:Plan", "li:wait", "ck+:done"] and r[3].startswith("p:<img src=x") and x == [0, 0], [r, x])
    # a hostile or broken record from elsewhere
    await pg.evaluate("id => { JN.trades[id].page = [{ k: 'p', x: ['<img src=x onerror=window.__bad=2>'] }, { k: 'pic', id: '\"><script>', w: 1, h: 1 }, { k: 'zz' }, null]; jnLeave(); JNE.clear(); renderJournal(); }", B); await asyncio.sleep(0.5)
    r = await pg.evaluate("() => [window.__bad || 0, document.querySelectorAll('.jned img').length, document.querySelector('.jnl').textContent]"); check("SAFE: a page that carries code is shown as text", r[0] == 0 and r[1] == 0 and r[2].startswith("<img"), r)
    # select across lines, Enter; backspace turns a list line back; length limit
    await clear(pg); await pg.keyboard.type("one"); await pg.keyboard.press("Enter"); await pg.keyboard.type("two"); await pg.keyboard.press("Control+a"); await pg.click("[data-e=li]"); await asyncio.sleep(0.1)
    r = await pg.evaluate("() => JNE.get('trades:%s').lines().map(b => b.k + jnLineText(b))" % B); check("LIST: the button works on every line you marked", r == ["lione", "litwo"], r)
    await pg.evaluate(TEXT, {"text": "y" * 25000}); r = await pg.evaluate("() => [document.querySelector('.jned').textContent.length, document.querySelector('.jnst').textContent]"); await pg.keyboard.type("zz"); n = await pg.evaluate("() => document.querySelector('.jned').textContent.length")
    check("FULL: a page stops at 20,000 characters and says so", r[0] == 20000 and "full" in r[1] and n == 20000, [r, n])
    await pg.reload(); await wait(pg, "() => !!document.querySelector('.jned .jnl')"); r = await pg.evaluate("() => document.querySelector('.jned').textContent.length"); check("RELOAD: the page comes back", r == 20000, r)
    jst["down"] = True; await clear(pg); await pg.keyboard.type("offline note"); await pg.evaluate("async () => { jneCommitAll(); await jnFlush(); }"); r = await pg.evaluate("() => document.querySelector('.jnst').textContent"); check("OFFLINE: says it's kept on this device", "Kept on this device" in r, r)
    jst["down"] = False; v = await saved(pg, jst, B); check("…and it's sent once the connection is back", v == [{"k": "p", "x": ["offline note"]}], v); await ctx.close()

async def part2(b):
    print("2) pictures"); jst = state(); ctx, pg = await open_app(b, jst); await trade(pg, A); await clear(pg); await pg.keyboard.type("Chart at entry"); await pg.evaluate(PASTE, [".jned", 3200, 1800])
    ok = await wait(pg, "() => { const i = document.querySelector('.jnfig img'); return i && i.src.startsWith('data:image/') && i.naturalWidth > 0; }"); r = await pg.evaluate("() => { const i = document.querySelector('.jnfig img'); return [i.naturalWidth, i.naturalHeight, [...document.querySelectorAll('.jned > *')].map(x => x.dataset.pic ? 'pic' : x.textContent)]; }")
    check("PASTE_PIC: a pasted screenshot shows after your line, shrunk to 1600 wide", ok and r == [1600, 900, ["Chart at entry", "pic", ""]], r)
    ok = await wait(pg, "() => !Object.values(JNP.idx).some(x => x.q)"); v = await saved(pg, jst, A); pid = v[1]["id"]; check("SENT: the picture is in the journal, its line on the page", ok and list(jst["pics"]) == [pid] and v[1]["k"] == "pic" and len(jst["pics"][pid]["data"]) < 7e5, [v, list(jst["pics"])])
    await pg.fill(".jncap", "4H bias"); await pg.keyboard.press("Enter"); await asyncio.sleep(1); v = await saved(pg, jst, A); check("CAPTION: saved with the picture", v[1]["c"] == "4H bias", v)
    await pg.click(".jnfig img"); await wait(pg, "() => { const i = document.querySelector('.jnbig img'); return i && i.naturalWidth > 0; }"); r = await pg.evaluate("() => [document.querySelector('.jnbig img').naturalWidth, document.querySelector('.chmbig h3').textContent]"); check("BIG: a click enlarges it", r == [1600, "4H bias"], r); await pg.keyboard.press("Escape")
    # another device: nothing saved locally
    c2, p2 = await open_app(b, jst); await trade(p2, A); ok = await wait(p2, "() => { const i = document.querySelector('.jnfig img'); return i && i.naturalWidth === 1600; }"); check("DEVICE: another device shows the picture", ok); await c2.close()
    # delete, undo, delete for good
    await pg.click("[data-picdel]"); await asyncio.sleep(1); r1 = [pid in jst["pics"], await pg.locator(".jnfig").count()]; await pg.click("#chUndoT"); await asyncio.sleep(1); r2 = await pg.evaluate("() => [document.querySelectorAll('.jnfig').length, Object.values(JNP.idx).map(x => x.q || '')]")
    check("UNDO_PIC: deleting takes it off the page; Undo brings it back and nothing is deleted", r1 == [True, 0] and r2 == [1, [""]] and pid in jst["pics"], [r1, r2])
    await pg.click("[data-picdel]"); await asyncio.sleep(1); await pg.evaluate("() => { Object.values(JNP.idx).forEach(x => { if (x.due) x.due = 1; }); return jnpPump(); }"); await wait(pg, "() => !Object.keys(JNP.idx).length"); check("GONE: half a minute later it's deleted from the journal", pid not in jst["pics"], list(jst["pics"]))
    await pg.evaluate("() => JNE.get('trades:%s').undo()" % A); ok = await wait(pg, "() => Object.values(JNP.idx).some(x => x.up) && !Object.values(JNP.idx).some(x => x.q)"); check("LATE_UNDO: undo after that sends it again", ok and pid in jst["pics"], list(jst["pics"]))
    # offline
    jst["picdown"] = True; await pg.evaluate(PASTE, [".jned", 400, 300]); await wait(pg, "() => document.querySelectorAll('.jnfig').length === 2"); await asyncio.sleep(1); await saved(pg, jst, A); r = await pg.evaluate("() => document.querySelector('.jnst').textContent"); n0 = len(jst["pics"])
    check("OFF_PIC: no connection: shown now, 'Sending 1 picture…'", n0 == 1 and "Sending 1 picture" in r, [n0, r]); await pg.reload(); await wait(pg, "() => document.querySelectorAll('.jnfig img').length === 2 && [...document.querySelectorAll('.jnfig img')].every(i => i.naturalWidth > 0)")
    jst["picdown"] = False; await pg.evaluate("() => jnpPump()"); ok = await wait(pg, "() => !Object.values(JNP.idx).some(x => x.q)"); check("…still there after a reload, and sent when it's back", ok and len(jst["pics"]) == 2, len(jst["pics"]))
    # the chart, a drop elsewhere on the page, a paste with nothing selected, a bad file
    await wait(pg, "() => !!document.querySelector('#jnMain svg')"); await pg.click("[data-e=chart]"); ok = await wait(pg, "() => document.querySelectorAll('.jnfig img').length === 3"); await asyncio.sleep(0.5)
    r = await pg.evaluate("() => { const f = [...document.querySelectorAll('.jnfig')].at(-1) && [...document.querySelectorAll('.jnfig')].find(f => /EUR/.test(f.querySelector('.jncap').value)); const i = f && f.querySelector('img'); return f ? [i.naturalWidth, f.querySelector('.jncap').value] : null; }"); check("CHART: Add this chart puts it in, named", ok and r and r[0] == 1600 and r[1] == "EUR/USD 15m · Buy +1.5R", r)
    if SHOTS: await pg.locator(".jnfig").nth(0).screenshot(path=SHOTS + "/chartpic.png"); await pg.screenshot(path=SHOTS + "/trade.png", full_page=True)
    await pg.evaluate("async () => { const f = await (%s)(300, 200, '#f00'), d = new DataTransfer(); d.items.add(f); document.querySelector('.jnhead').dispatchEvent(new DragEvent('drop', { dataTransfer: d, bubbles: true, cancelable: true })); }" % PNG); ok = await wait(pg, "() => document.querySelectorAll('.jnfig').length === 4")
    await pg.evaluate("() => document.activeElement.blur()"); await asyncio.sleep(0.3); await pg.evaluate(PASTE, ["", 200, 100]); ok2 = await wait(pg, "() => document.querySelectorAll('.jnfig').length === 5"); check("ANYWHERE: dropped or pasted anywhere on the page, it goes in the notes", ok and ok2)
    await pg.set_input_files(".jnpage input[type=file]", {"name": "a.png", "mimeType": "image/png", "buffer": b"not a picture"}); ok = await wait(pg, "() => /can't read this picture/.test(document.querySelector('.jnst').textContent)"); check("BAD_FILE: says it can't read it", ok and await pg.locator(".jnfig").count() == 5)
    await pg.set_input_files(".jnpage input[type=file]", {"name": "a.png", "mimeType": "image/png", "buffer": base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")}); ok = await wait(pg, "() => document.querySelectorAll('.jnfig').length === 6"); check("PICK: the file button works", ok)
    await pg.click(".jnl >> nth=0"); await pg.keyboard.press("End"); n = await pg.locator(".jnfig").count(); await pg.keyboard.press("Delete"); check("KEEP: a stray Delete key next to a picture doesn't remove it", await pg.locator(".jnfig").count() == n)
    await wait(pg, "() => !Object.values(JNP.idx).some(x => x.q)"); r = await pg.evaluate("async () => { const n = async () => (await jnIdbGet(['jn|pics']))[0]; const a = !!(await n()); jnWipe(); await new Promise(r => setTimeout(r, 500)); return [a, !!(await n()), JNP.mem.size]; }"); check("WIPE: logging out clears the device's pictures", r == [True, False, 0], r)
    r = await pg.evaluate("""async () => { const real = authApi; authApi = async (a, b) => { await new Promise(r => setTimeout(r, 300)); return a === 'picGet' ? { type: 'image/png', data: 'AAAA' } : {}; };
      jnpGet('abcdef123456abcd').catch(() => {}); jnpStore('abcdef123456abce', { type: 'image/png', data: 'AAAA' }); jnpQ('abcdef123456abce', 'put'); await new Promise(r => setTimeout(r, 100)); jnWipe(); await new Promise(r => setTimeout(r, 700)); authApi = real;
      const [i, p] = await jnIdbGet(['jn|pics', 'jn|pic|abcdef123456abcd']); return [i, p, JNP.mem.size].map(x => x || null); }""")
    check("WIPE_LATE: a picture still on its way when you log out isn't kept", r == [None, None, None], r); await ctx.close()

async def part3(b):
    print("3) edits, tags, template"); jst = state(); ctx, pg = await open_app(b, jst); await trade(pg, A); put = lambda: pg.evaluate("() => jnFlush()")
    await pg.click("#jnEdit"); await pg.fill("#jfStop", "1.09"); await pg.click("#jfOk"); r = await pg.evaluate("() => document.getElementById('jfMsg').textContent"); check("SIDE: a stop on the wrong side is refused in words", "sits below the entry" in r, r)
    await pg.fill("#jfStop", "1.078"); await pg.fill("#jfTarget", "1.086"); await pg.select_option("#jfSet", "m:V-Trade"); await pg.select_option("#jfGrade", "B"); await pg.select_option("#jfSession", "Asia"); await pg.click("#jfOk"); await put(); t = jst["store"]["trades"][A]
    check("EDIT: your values are saved beside what was logged", t["edStop"] == {"v": 1.078} and t["stop"] == 1.079 and t["edSetup"]["v"] == {"model": "V-Trade", "grade": "B"} and t["setup"]["model"] == "NBB" and t["R"] == 1.5 and t["edSession"] == {"v": "Asia"}, {k: t[k] for k in t if k.startswith("ed")})
    r = await pg.evaluate("() => [document.querySelector('.jnhead').innerText, document.querySelectorAll('.jnedd').length, document.querySelector('.jnkv').innerText, jnStats(jnView(), jnRules()).netR]"); check("SHOWN: R follows the stop, four values marked, the stats too", "+0.8R" in r[0] and r[1] == 4 and "3.0R planned" in r[2] and abs(r[3] - 2.25) < 1e-6, r)
    r = await pg.evaluate("() => { const t = jnEff(JN.trades['%s'], '%s'); return [t.entry, t.exit, t.net]; }" % (A, A)); await pg.click("#jnEdit"); n = await pg.evaluate("() => [document.querySelectorAll('.jnform input').length, document.querySelector('.jnform').innerText]"); check("LOCKED: entry, exit and profit can't be edited, and it says so", r == [1.08, 1.0815, 150] and n[0] == 3 and "come from your broker" in n[1] and await pg.locator("#jhDel").count() == 0, [r, n])
    await pg.click("[data-back=stop]"); await put(); r = await pg.evaluate("() => [document.querySelector('.jnhead').innerText, document.querySelectorAll('.jnedd').length]"); check("BACK: 'Use what was logged' puts the stop and the R back", jst["store"]["trades"][A]["edStop"] is None and "+1.5R" in r[0] and r[1] == 3, r)
    # the watcher writing its own fields again leaves the edit alone
    await pg.evaluate("id => jnPut('trades', id, { setup: { model: 'NBB', grade: 'A' }, session: 'London', _t: { setup: Date.now(), session: Date.now() } })", A); r = await pg.evaluate("id => jnEff(JN.trades[id], id).session", A); check("WATCHER: what the app logs never overwrites your edit", r == "Asia", r)
    await pg.click("[data-jnmore=tags]"); await pg.fill("#jnNew", "A+ <b>setup"); await pg.keyboard.press("Enter"); await pg.fill("#jnNew", "News day"); await pg.click("#jnNewOk"); await pg.click(".chmf [data-close]"); await pg.click("[data-jnmore=mistakes]"); await pg.fill("#jnNew", "too BIG"); await pg.keyboard.press("Enter"); await pg.fill("#jnNew", "Entered early"); await pg.keyboard.press("Enter"); await pg.keyboard.press("Escape"); await put()
    t, s = jst["store"]["trades"][A], jst["store"]["settings"]; check("TAGS: your own are saved and ticked; one that exists isn't doubled", t["tags"] == ["A+ <b>setup", "News day"] and t["mistakes"] == ["Too big", "Entered early"] and s["myMistakes"] == ["Entered early"] and await pg.locator("[data-jntag].on").count() == 2, [t.get("tags"), t.get("mistakes"), s])
    await pg.click("[data-jntag='News day']"); await pg.click("[data-jnmore=tags]"); await pg.click("[data-rm='News day']"); await pg.click(".chmf [data-close]"); r = await pg.evaluate("() => [...document.querySelectorAll('[data-jntag]')].map(b => b.dataset.jntag)"); check("…and can be taken off the list", r == ["A+ <b>setup"], r)
    r = await pg.evaluate("() => jnSplits(jnView(), 'tag').map(x => [x.label, x.n])"); check("SPLIT: Break it down has your tags", r == [["A+ <b>setup", 1]], r)
    await trade(pg, B); await pg.click("[data-jntpl]"); await wait(pg, "() => !!document.querySelector('.jnform .jned')"); r = await pg.evaluate("() => document.querySelectorAll('.jnform [data-e=pic]').length"); await pg.click(".jnform .jned"); await pg.keyboard.press("Control+a"); await pg.keyboard.press("Backspace"); await pg.keyboard.type("# My plan"); await pg.keyboard.press("Enter"); await pg.keyboard.type("What is price doing?"); await pg.keyboard.press("Enter"); await pg.keyboard.type("[] Checked news")
    if SHOTS: await pg.screenshot(path=SHOTS + "/tpl.png")
    await pg.click("#jnTplOk"); await asyncio.sleep(0.3); r2 = await pg.evaluate("() => [...document.querySelectorAll('#jnPage .jnl')].map(l => [l.dataset.k, l.textContent, l.dataset.hint || ''])")
    check("TEMPLATE: yours is used on pages you haven't written in", r == 0 and r2 == [["h", "My plan", ""], ["p", "", "What is price doing?"], ["ck", "Checked news", ""]], [r, r2]); r = await pg.evaluate("id => JN.trades[id].page === undefined && !jnNoted({ ...JN.trades[id] })", B); check("…and opening a trade isn't a note", r)
    await pg.click("[data-jntpl]"); await pg.click("#jnTplDef"); await asyncio.sleep(0.3); r = await pg.evaluate("() => document.querySelector('#jnPage .jnl').textContent"); check("…with a way back to the default", r == "Pre-market", r); await ctx.close()

async def part4(b):
    print("4) trades by hand"); jst = state(); ctx, pg = await open_app(b, jst); await wait(pg, "() => !!document.querySelector('[data-jnadd]')"); base = await pg.evaluate("() => jnStats(jnView(), jnRules()).netR")
    await pg.click("[data-jnadd]"); msg = lambda: pg.evaluate("() => (document.getElementById('jhMsg') || {}).textContent"); await pg.click("#jhOk"); m1 = await msg(); await pg.fill("#jhSym", "Gold"); day = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 8 * 3600 - 86400)); await pg.fill("#jhOpen", day + "T10:00"); await pg.fill("#jhClose", day + "T09:00"); await pg.click("#jhOk"); m2 = await msg(); await pg.fill("#jhClose", day + "T12:30"); await pg.click("#jhOk"); m3 = await msg()
    await pg.fill("#jhEntry", "4,000"); await pg.fill("#jhStop", "3990"); await pg.fill("#jhExit", "abc"); await pg.click("#jhOk"); m4 = await msg(); check("ASKS: what's missing or wrong, in words", "Which market" in m1 and "before it opened" in m2 and "Add the result" in m3 and "exit" in m4, [m1, m2, m3, m4])
    if SHOTS: await pg.screenshot(path=SHOTS + "/hand.png")
    await pg.fill("#jhExit", "4025"); await pg.fill("#jhSrc", "Backtest"); await pg.click("#jhOk"); await wait(pg, "() => JNV.view.startsWith('me:') && !!document.querySelector('.jned .jnl')"); await pg.evaluate("() => jnFlush()"); id = await pg.evaluate("() => JNV.view"); t = jst["store"]["trades"].get(id) or {}; r = await pg.evaluate("() => document.querySelector('.jnhead').innerText")
    check("ADD: R worked out from the prices, session from the time", t.get("R") == 2.5 and t.get("session") == "Asia" and t.get("hand") is True and "+2.5R" in r and "Backtest" in r and "not in your results" in r and "Plan —" in r, [t, r])
    r = await pg.evaluate("() => { JNV.view = ''; renderJournal(); return [jnStats(jnView(), jnRules()).netR, jnHabits(jnView(), JN.days, jnRules()).length, jnView().length]; }"); check("OUT: it stays out of the live results", r[0] == base and r[2] == 2, [base, r])
    await pg.click("[data-jnlive=h]"); r = await pg.evaluate("() => [...document.querySelectorAll('#jnTrades tr[data-jt]')].map(x => x.dataset.jt)"); check("VIEW: By hand lists it", r == [id], r); await pg.click("#jnTrades tr[data-jt]"); await wait(pg, "() => !!document.querySelector('.jned .jnl')")
    await clear(pg); await pg.keyboard.type("Backtest note"); await pg.evaluate(PASTE, [".jned", 300, 200]); await wait(pg, "() => Object.values(JNP.idx).length && !Object.values(JNP.idx).some(x => x.q)")
    await pg.click("#jnEdit"); await pg.check("#jhInc"); await pg.fill("#jhR", "-1"); await pg.click("#jhOk"); r = await pg.evaluate("() => { JNV.hand = false; return [jnStats(jnView(), jnRules()).netR, jnView().length]; }"); check("COUNT: ticked, it joins the live results; a typed R wins", abs(r[0] - (base - 1)) < 1e-9 and r[1] == 3, r)
    # another month = filed anew, notes kept
    await pg.click("#jnEdit"); old = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 40 * 86400)); await pg.fill("#jhOpen", old + "T10:00"); await pg.fill("#jhClose", old + "T11:00"); await pg.click("#jhOk"); await asyncio.sleep(0.5); id2 = await pg.evaluate("() => JNV.view"); await pg.evaluate("() => jnFlush()"); S = jst["store"]["trades"]
    check("MONTH: moved to another month, it keeps its notes and picture; one copy", id2 != id and S[id2]["month"] == old[:7] and S[id2]["page"][0]["x"] == ["Backtest note"] and S[id].get("del") and not S[id].get("page") and len(jst["pics"]) == 1 and await pg.evaluate("() => jnAll({ hand: true }).filter(t => t.hand).length") == 1, [S[id], S[id2].get("month")])
    await pg.click("#jnEdit"); await pg.click("#jhDel"); r = await pg.evaluate("() => document.getElementById('jhDel').textContent"); await pg.click("#jhDel"); await asyncio.sleep(0.3); await pg.evaluate("() => { Object.values(JNP.idx).forEach(x => { if (x.due) x.due = 1; }); return jnpPump(); }"); await pg.evaluate("() => jnFlush()"); await asyncio.sleep(0.5)
    r2 = await pg.evaluate("() => [JNV.view, jnAll({ hand: true }).length]"); check("DELETE: asks once, then it's gone with its picture", r == "Delete for good?" and r2 == ["", 2] and not S[id2].get("page") and not jst["pics"], [r, r2, list(jst["pics"])])
    await pg.reload(); await wait(pg, "() => Object.keys(JN.trades).length > 0"); await pg.evaluate("id => jnOpenTrade(id)", id2); await asyncio.sleep(0.5); r = await pg.evaluate("() => [jnAll({ hand: true }).length, document.getElementById('jnPage').innerText]"); check("…also after a reload", r[0] == 2 and "You deleted this trade" in r[1], r); await ctx.close()

async def part5(b):
    print("5) a day's page, the phone"); jst = state(); ctx, pg = await open_app(b, jst, hash="journal/day"); await wait(pg, "() => !!document.querySelector('.jned .jnl')"); r = await pg.evaluate("() => [...document.querySelectorAll('.jnl[data-k=h]')].map(x => x.textContent)")
    await pg.click(".jnl[data-hint]"); await pg.keyboard.type("Gold ran, I waited"); await asyncio.sleep(1); k = await pg.evaluate("() => String(tdKey(Date.now()))"); v = await saved(pg, jst, k, "days"); d = jst["store"]["days"].get(k) or {}
    check("DAY: its own template and page; writing there doesn't mark the review done", r == ["Today's market", "What I saw", "For tomorrow"] and v and v[1] == {"k": "p", "x": ["Gold ran, I waited"]} and "afterAt" not in d, [r, d])
    if SHOTS: await pg.screenshot(path=SHOTS + "/day.png", full_page=True)
    await ctx.close(); jst = state(); ctx, pg = await open_app(b, jst, phone=True, hash="journal/" + A.replace(":", "%3A")); ok = await wait(pg, "() => !!document.querySelector('.jned .jnl')"); await pg.locator(".jned").scroll_into_view_if_needed(); await pg.tap(".jnl >> nth=0"); await pg.keyboard.type("Phone "); await pg.evaluate(PASTE, [".jned", 1000, 600]); await wait(pg, "() => document.querySelectorAll('.jnfig img').length === 1"); await asyncio.sleep(1)
    r = await pg.evaluate("() => [document.documentElement.scrollWidth, innerWidth]"); v = await saved(pg, jst, A); check("PHONE: typing and a picture work, no sideways scroll", ok and r[0] <= r[1] and any(x["k"] == "pic" for x in v) and any("Phone" in str(x) for x in v), [r, v and v[:3]])
    if SHOTS: await pg.locator(".jnpagew").scroll_into_view_if_needed(); await pg.screenshot(path=SHOTS + "/phone.png")
    r = await pg.evaluate("() => { const b = [...document.querySelectorAll('.jned > *')].map(x => x.getBoundingClientRect()), h = document.querySelector('.jnl[data-hint]'), g = document.createRange(); h.style.width = '120px'; const tall = h.getBoundingClientRect().height; h.style.width = ''; return [b.every((x, i) => !i || x.top >= b[i - 1].bottom - 1), tall > 60]; }"); check("HINT: a hint on two lines makes room for itself", r == [True, True], r)
    await pg.evaluate("() => { const r = document.querySelector('.jned').getBoundingClientRect(); window.scrollBy(0, r.top + 200); }"); await asyncio.sleep(0.4); r = await pg.evaluate("() => { const t = document.querySelector('.jntools').getBoundingClientRect(), e = document.elementFromPoint(t.x + 20, t.y + 12); return !!(e && e.closest('.jntools')); }"); check("TOOLS: the buttons stay in reach under the phone's header", r)
    await pg.evaluate("() => document.activeElement.blur()"); await pg.locator("#jnEdit").scroll_into_view_if_needed(); await pg.tap("#jnEdit"); await asyncio.sleep(0.5)
    if SHOTS: await pg.screenshot(path=SHOTS + "/phone_edit.png")
    r = await pg.evaluate("() => { const m = document.querySelector('.chmjn').getBoundingClientRect(), o = document.getElementById('jfOk').getBoundingClientRect(); return [m.width, o.bottom <= innerHeight, document.elementFromPoint(o.x + 5, o.y + 5).id]; }"); await pg.go_back(); await asyncio.sleep(0.5); r2 = await pg.evaluate("() => [!!document.getElementById('chModBg'), !!document.querySelector('.jned')]")
    check("PHONE_EDIT: the dialog fits, Save can be reached, Back closes only the dialog", r[0] <= 390 and r[1] and r[2] == "jfOk" and r2 == [False, True], [r, r2]); await ctx.close()

PARTS = {"part1": part1, "part2": part2, "part3": part3, "part4": part4, "part5": part5}
async def main():
    serve(); want = [a for a in sys.argv[1:] if a in PARTS] or list(PARTS)
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for name in want:
            try: await PARTS[name](b)
            except Exception as e: check(name + " ran without a crash", False, str(e)[:500])
        print("errors:", F + ERRS[:4] or "none"); await b.close()
asyncio.run(main())
