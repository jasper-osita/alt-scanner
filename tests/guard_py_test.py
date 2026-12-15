"""The Mac guard's rule math (guard_rules.py) against the same cases as core (tests/guard_cases.json, also run by tests/guard_test.mjs).
Run: python3 tests/guard_py_test.py   Prints "ok <name>" / "FAIL <name>: why"; exits 1 on any FAIL."""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
NOT_PORTED = {"guardBestDay", "guardShort"}          # the Mac doesn't gate orders: best day and short trades stay in The Finder
fails = 0
def ok(n): print("ok " + n)
def bad(n, why):
    global fails; fails += 1; print("FAIL %s: %s" % (n, why))

MISSING = object()
def near(x, y, p=""):
    """The Node runner's rule: numbers within 1e-6, objects compared only on the keys the case names, everything else exact."""
    if isinstance(y, (int, float)) and not isinstance(y, bool):
        if not (isinstance(x, (int, float)) and not isinstance(x, bool)) or math.isnan(x) or abs(x - y) > 1e-6: raise AssertionError("%s %r != %r" % (p, x, y))
        return
    if y is None or not isinstance(y, (dict, list)):
        if x is MISSING or x != y or type(x) is not type(y) and not (y is None and x is None): raise AssertionError("%s %r != %r" % (p, x, y))
        return
    if isinstance(y, list):
        if not isinstance(x, list) or len(x) != len(y): raise AssertionError("%s %r != %r" % (p, x, y))
        for i, v in enumerate(y): near(x[i], v, "%s[%d]" % (p, i))
        return
    if not isinstance(x, dict): raise AssertionError("%s %r != %r" % (p, x, y))
    for k, v in y.items(): near(x.get(k, MISSING), v, "%s.%s" % (p, k))

cases = json.load(open(os.path.join(HERE, "guard_cases.json")))
try:
    import guard_rules as R
except Exception as e:
    bad("import guard_rules", e); sys.exit(1)

missing = sorted({c["fn"] for c in cases if c["fn"] not in NOT_PORTED and not callable(getattr(R, c["fn"], None))})
if missing: bad("PY_COVERS_ALL", "not ported: " + ", ".join(missing))
else: ok("PY_COVERS_ALL")

for c in cases:
    if c["fn"] in NOT_PORTED: continue
    f = getattr(R, c["fn"], None)
    if not callable(f): continue
    try: near(f(*json.loads(json.dumps(c["args"]))), c["want"], c["fn"]); ok(c["name"])
    except Exception as e: bad(c["name"], e)

# ======================= the Mac guard engine (guard.py) against a fake cTrader socket and a fake site =======================
import contextlib, io, shutil, socket as _socket, stat, tempfile, threading, urllib.request
from urllib.parse import urlparse
ACCESS, SECRET, SESS = "fake-access-SECRET1", "csec-x-SECRET2", "sess-tok-1"
T0 = 1797328800                      # Tue 15 Dec 2026 10:00 UTC (18:00 PHT, 05:00 New York): a weekday, mid firm day
class Clk:
    def __init__(self, t=T0): self.t = float(t)
    def __call__(self): return self.t
class FakeWs:
    def __init__(self, ct, host): self.ct, self.host, self.q, self.closed = ct, host, [], False
    def send(self, m):
        if self.closed: raise ConnectionError("closed")
        self.ct.trace.append(("send", m.get("payloadType"))); self.ct.answer(self, m)
    def recv(self, timeout):
        if self.closed: raise ConnectionError("closed")
        if not self.q: return None
        m = self.q.pop(0); self.ct.trace.append(("recv", m.get("payloadType"))); return m
    def close(self): self.closed = True
class FakeCt:
    """answers like tests/mock.py's account handler: two accounts, settable balance and P&L, records every request (2111/2108 too)"""
    def __init__(self):
        self.list = [{"ctidTraderAccountId": 111, "isLive": False, "traderLogin": 900111}, {"ctidTraderAccountId": 222, "isLive": False, "traderLogin": 900222}]
        self.acct = {a: {"bal": 10000000, "pos": [], "ord": [], "pnl": {}, "seq": [], "fail": {}} for a in (111, 222)}
        self.scope, self.log, self.trace, self.socks = "SCOPE_TRADE", [], [], []
    def factory(self, host): w = FakeWs(self, host); self.socks.append(w); return w
    def add_pos(self, aid, pid, lots=0.01, side=1, price=1.1, open_ms=None, pnl=0.0, push=False):
        pos = {"positionId": pid, "price": price, "positionStatus": 1, "tradeData": {"symbolId": 1, "volume": int(round(lots * 10000000)), "tradeSide": side, "openTimestamp": open_ms or 0}}
        self.acct[aid]["pos"].append(pos); self.acct[aid]["pnl"][pid] = pnl
        if push:
            for w in self.socks:
                if not w.closed: w.q.append({"payloadType": 2126, "payload": {"ctidTraderAccountId": aid, "executionType": "ORDER_FILLED", "position": pos}})
    def sent(self, t): return [p for (x, p) in self.log if x == t]
    def answer(self, ws, m):
        t, p, cid = m.get("payloadType"), m.get("payload") or {}, m.get("clientMsgId")
        self.log.append((t, dict(p)))
        def R(typ, pl): ws.q.append({"clientMsgId": cid, "payloadType": typ, "payload": pl})
        aid = p.get("ctidTraderAccountId"); A = self.acct.get(aid)
        if t == 51: return
        if t == 2100: return R(2101, {})
        if t == 2149:
            if p.get("accessToken") != ACCESS: return R(2142, {"errorCode": "CH_ACCESS_TOKEN_INVALID", "description": "Invalid access token"})
            return R(2150, {"accessToken": ACCESS, "permissionScope": self.scope, "ctidTraderAccount": self.list})
        if t == 2102: return R(2103, {"ctidTraderAccountId": aid})
        if t == 2114: return R(2115, {"ctidTraderAccountId": aid, "symbol": [{"symbolId": 1, "symbolName": "EURUSD"}, {"symbolId": 2, "symbolName": "XAUUSD"}]})
        if t == 2116: return R(2117, {"ctidTraderAccountId": aid, "symbol": [{"symbolId": s, "lotSize": 10000000, "digits": 5} for s in p.get("symbolId", [])]})
        if t == 2121: return R(2122, {"ctidTraderAccountId": aid, "trader": {"ctidTraderAccountId": aid, "balance": A["bal"], "moneyDigits": 2}})
        if t == 2124: return R(2125, {"ctidTraderAccountId": aid, "position": A["pos"], "order": A["ord"]})
        if t == 2127: return R(2128, {})
        if t == 2133: return R(2134, {"ctidTraderAccountId": aid, "deal": [], "hasMore": False})
        if t == 2187:
            if A["seq"]: A["pnl"].update(A["seq"].pop(0))
            return R(2188, {"ctidTraderAccountId": aid, "moneyDigits": 2, "positionUnrealizedPnL": [{"positionId": x["positionId"], "grossUnrealizedPnL": round(A["pnl"].get(x["positionId"], 0) * 100),
                                                                                                    "netUnrealizedPnL": round(A["pnl"].get(x["positionId"], 0) * 100)} for x in A["pos"]]})
        if t == 2111:
            pid = p.get("positionId")
            if str(pid) in A["fail"]:
                code = A["fail"].pop(str(pid))
                if code == "POSITION_NOT_FOUND": A["pos"] = [x for x in A["pos"] if x["positionId"] != pid]
                return R(2132, {"ctidTraderAccountId": aid, "errorCode": code, "description": code})
            x = next((x for x in A["pos"] if x["positionId"] == pid), None)
            if not x: return R(2132, {"ctidTraderAccountId": aid, "errorCode": "POSITION_NOT_FOUND", "description": "Position not found"})
            A["pos"].remove(x); A["bal"] += round(A["pnl"].pop(pid, 0) * 100)
            return R(2126, {"ctidTraderAccountId": aid, "executionType": "ORDER_FILLED", "position": {**x, "positionStatus": 2}, "deal": {"closePositionDetail": {}}})
        if t == 2108:
            A["ord"] = [o for o in A["ord"] if o["orderId"] != p.get("orderId")]
            return R(2126, {"ctidTraderAccountId": aid, "executionType": "ORDER_CANCELLED", "order": {"orderId": p.get("orderId")}})
        return R(2142, {"errorCode": "UNSUPPORTED", "description": "fake has no %s" % t})
class FakeSite:
    def __init__(self, rules, state=None):
        self.rules, self.state, self.rev, self.calls, self.refuse = rules, state or {}, 1, [], set()
        self.login = {"clientId": "cid-x", "clientSecret": SECRET, "accessToken": ACCESS, "expAt": (T0 + 30 * 86400) * 1000}
    def acts(self, a): return [b for (_, x, b) in self.calls if x == a]
    def http(self, url, body):
        path, a = urlparse(url).path, body.get("action"); self.calls.append((path, a, json.loads(json.dumps(body))))
        if a in self.refuse or body.get("token") not in (SESS, "sess-tok-2"): return 401, {"error": "Log in again."}
        if path == "/api/ct-keeper": return (200, dict(self.login)) if a == "get" else (400, {"error": "Unknown action."})
        if a == "check": return 200, {"ok": True}
        if a == "guardRev": return 200, {"rev": self.rev}
        if a == "guardGet": return 200, {"rules": json.loads(json.dumps(self.rules)), "state": json.loads(json.dumps(self.state)), "rev": self.rev, "beats": {}}
        if a == "guardState":
            for k, f in body["state"].items():
                cur = self.state.setdefault(k, {})
                if isinstance(f.get("hits"), list):
                    have = {h["id"]: h for h in cur.get("hits") or []}
                    for h in f["hits"]: have.setdefault(h["id"], h)
                    f = {**f, "hits": list(have.values())}
                cur.update(f)
            if any("blocked" in f for f in body["state"].values()): self.rev += 1
            return 200, {"ok": True}
        if a == "guardBeat": return 200, {"ok": True}
        if a == "renew": return 200, {"token": "sess-tok-2", "exp": (T0 + 60 * 86400) * 1000}
        return 400, {"error": "Unknown action."}
def CH(**k):
    c = {"id": "c1", "name": "Alpha Pro 8%", "on": True, "venue": "ct", "acctId": 111, "acctLogin": "900111", "live": False, "start": 100000, "target": 8000,
         "targetCushion": 20, "lossBuffer": 50, "daily": {"pct": 4, "pctOf": "dayStart", "basis": "balance", "reset": "17:00", "tz": "America/New_York"},
         "max": {"type": "static", "amount": 8000}, "minDays": 0, "warnAt": 80, "early": {"lots": 0.01, "holdSec": 300}}
    c.update(k); return c
class Rig:
    def __init__(self, rules=None, state=None):
        import guard as G
        self.G, self.home = G, tempfile.mkdtemp(prefix="gdhome-"); self.clk, self.ct = Clk(), FakeCt()
        self.site = FakeSite(rules if rules is not None else {"c1": CH()}, state)
        self.file = os.path.join(self.home, ".finder-guard.json")
        self.g = G.Guard(token_file=self.file, http=self.site.http, ws_factory=self.ct.factory, clock=self.clk)
        self.g.save_setup({"site": "https://finder.example", "token": SESS}); self.g.load_setup()
    def step(self, dt=0, n=1):
        for _ in range(n): self.clk.t += dt; self.g.step()
    def ms(self): return int(self.clk.t * 1000)
def eng(name, fn):
    try: fn(); ok(name)
    except Exception as e:
        import traceback; bad(name, "%s: %s" % (type(e).__name__, e)); traceback.print_exc(limit=3)

def ws_frames():
    import guard as G
    for n in (10, 200, 70000):
        data = os.urandom(n // 2).hex()[:n].encode()
        fr = G.ws_encode(data, mask=True)
        assert fr[1] & 0x80, "client frames are masked"
        assert G.ws_decode(fr[:-1]) is None, "a partial frame waits"
        fin, op, pl, used = G.ws_decode(fr + b"\x81\x00")
        assert (fin, op, pl, used) == (True, 1, data, len(fr)), "%d bytes round-trip" % n
eng("PY_WS_FRAMES", ws_frames)

def target():
    r = Rig(); r.ct.add_pos(111, 1, pnl=8100); r.ct.acct[111]["ord"].append({"orderId": 77, "orderType": 2, "tradeData": {"symbolId": 1, "volume": 100000, "tradeSide": 1}})
    r.step(); r.step(1)
    assert len(r.ct.sent(2111)) == 1 and len(r.ct.sent(2108)) == 1, "one 2111 and one 2108: %s" % r.ct.log
    i = [k for k, x in enumerate(r.ct.trace) if x[0] == "send" and x[1] in (2111, 2108)]
    assert i == list(range(i[0], i[0] + 2)), "sent in one burst, before any answer: %s" % r.ct.trace[i[0]:i[-1] + 1]
    st = r.site.state["c1"]; assert st["blocked"]["why"] == "target" and st["blocked"]["until"] == "nextPhase" and len(st["hits"]) == 1 and st["hits"][0]["by"] == "mac", st
    n = len(r.site.acts("guardBeat")); r.step(31)
    beats = r.site.acts("guardBeat"); assert len(beats) == n + 1 and all(b["who"] == "mac" for b in beats)
    txt = " | ".join(l["text"] for b in beats for l in b.get("log") or [])
    assert "target reached at $108,100.00: closing everything" in txt and "Closed EURUSD (target)" in txt, txt
eng("PY_TARGET", target)

def loss_two_reads():
    r = Rig(); r.ct.add_pos(111, 1, pnl=-100); r.step()                   # day start taken at $100,000: the daily line is $96,000 (+$50 buffer)
    r.ct.acct[111]["seq"] = [{1: -3990}, {1: -1000}]; r.step(2)
    assert not r.ct.sent(2111), "one read under the line closes nothing"
    r.ct.acct[111]["seq"] = [{1: -3990}, {1: -3995}]; r.step(2)
    assert len(r.ct.sent(2111)) == 1, "a second read within 1 s closes: %s" % r.ct.sent(2187)[-3:]
    assert r.site.state["c1"]["blocked"]["why"] == "daily"
eng("PY_LOSS_TWO_READS", loss_two_reads)

def already_closed():
    r = Rig(); r.ct.add_pos(111, 1, pnl=8100); r.ct.acct[111]["fail"]["1"] = "POSITION_NOT_FOUND"
    r.step(); r.step(1); r.step(6)
    txt = " | ".join(l["text"] for l in r.g.log)
    assert "Closed EURUSD (target)" in txt and "Couldn't close" not in txt, txt
    assert len(r.site.state["c1"]["hits"]) == 1 and len(r.ct.sent(2111)) == 1, (r.site.state, r.ct.sent(2111))
eng("PY_ALREADY_CLOSED", already_closed)

def heartbeat():
    r = Rig(); r.step(); n = len(r.site.acts("guardBeat")); r.step(1, 95)
    b = r.site.acts("guardBeat")[n:]; assert len(b) == 3 and all(x["who"] == "mac" for x in b), [x.get("at") for x in b]
eng("PY_HEARTBEAT", heartbeat)

def rules_reload():
    r = Rig(); r.step(); assert len(r.site.acts("guardGet")) == 1
    r.step(61); assert len(r.site.acts("guardRev")) == 1 and len(r.site.acts("guardGet")) == 1, "rev unchanged: no guardGet"
    r.site.rev += 1; r.step(61); assert len(r.site.acts("guardGet")) == 2, "rev moved: one guardGet"
eng("PY_RULES_RELOAD", rules_reload)

def poke():
    r = Rig(); r.step(); r.step(5); assert not r.site.acts("guardRev")
    r.g.poke(); r.step(1); assert len(r.site.acts("guardRev")) == 1
eng("PY_POKE", poke)

def token_refused():
    r = Rig(); r.ct.add_pos(111, 1, pnl=10); r.step()
    r.site.refuse = {"guardRev", "guardGet", "guardState", "guardBeat", "renew"}; r.step(1, 61)
    assert r.g.needs_login and r.g.status()["needsLogin"], "a 401 → needs login"
    r.ct.acct[111]["pnl"][1] = 8100; r.step(2)
    assert len(r.ct.sent(2111)) == 1, "the target still closes with the old rules"
eng("PY_TOKEN_REFUSED", token_refused)

def no_disk_secrets():
    r = Rig(); r.ct.add_pos(111, 1, pnl=8100); out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out): r.step(); r.step(1); r.step(31)
    d = json.load(open(r.file)); assert set(d) == {"site", "token"}, d
    assert stat.S_IMODE(os.stat(r.file).st_mode) == 0o600, oct(os.stat(r.file).st_mode)
    for root, _, files in os.walk(r.home):
        for f in files:
            b = open(os.path.join(root, f), "rb").read(); assert ACCESS.encode() not in b and SECRET.encode() not in b, f
    s = out.getvalue() + json.dumps(r.g.status()) + json.dumps([c for c in r.site.calls if c[1] == "guardBeat"])
    assert ACCESS not in s and SECRET not in s and SESS not in json.dumps(r.g.status()), "nothing printed or sent carries a secret"
eng("PY_NO_DISK_SECRETS", no_disk_secrets)

def renew():
    r = Rig(); r.step(); r.step(3600); assert not r.site.acts("renew")
    r.step(86400); assert len(r.site.acts("renew")) == 1
    assert json.load(open(r.file))["token"] == "sess-tok-2" and r.g.token == "sess-tok-2"
    r.step(60); assert len(r.site.acts("renew")) == 1
eng("PY_RENEW", renew)

def early():
    import guard_rules as GR
    st = {"c1": {"blocked": {"why": "target", "until": "nextPhase", "at": T0 * 1000 - 86400e3, "early": {"from": GR.guardDayKey(CH(), T0 * 1000)}}}}
    r = Rig({"c1": CH(minDays=3)}, st); r.ct.acct[111]["bal"] = 10820000
    r.ct.add_pos(111, 1, lots=0.02, open_ms=T0 * 1000); r.ct.add_pos(111, 2, lots=0.01, open_ms=T0 * 1000)
    r.step(); r.step(1)
    assert [p["positionId"] for p in r.ct.sent(2111)] == [1], "the 0.02-lot trade closes at once: %s" % r.ct.sent(2111)
    r.step(2, 148); assert len(r.ct.sent(2111)) == 1, "the 0.01-lot one waits"
    r.step(2, 3); assert [p["positionId"] for p in r.ct.sent(2111)] == [1, 2], "…and closes after 300 s: %s" % r.ct.sent(2111)
eng("PY_EARLY", early)

def friday():
    r = Rig({"c1": CH(friClose={"on": True, "at": "04:50"})}); r.clk.t = 1797627300     # Sat 19 Dec 2026 04:55 PHT
    r.ct.add_pos(111, 1, pnl=10); r.step(); r.step(1)
    assert len(r.ct.sent(2111)) == 1, "closed before the weekend"
    assert not (r.site.state.get("c1") or {}).get("blocked"), "no block"
eng("PY_FRIDAY", friday)

def blocked_elsewhere():
    r = Rig(state={"c1": {"blocked": {"why": "daily", "until": (T0 + 3600) * 1000, "at": T0 * 1000}}}); r.step(); r.step(1)
    assert not r.ct.sent(2111)
    r.ct.add_pos(111, 9, pnl=-5, push=True); r.step(1)
    assert [p["positionId"] for p in r.ct.sent(2111)] == [9], "a trade opened elsewhere while blocked is closed"
eng("PY_BLOCKED_ELSEWHERE", blocked_elsewhere)

def server_endpoints():
    import guard as G, server
    r = Rig(); r.step(); G.GUARD = r.g
    s = server.Server(("127.0.0.1", 0), server.Handler); port = s.server_address[1]
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        def go(path, method="GET", origin=None, body=None):
            q = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=json.dumps(body).encode() if body is not None else None, method=method)
            if origin: q.add_header("Origin", origin)
            if body is not None: q.add_header("Content-Type", "application/json")
            try:
                with urllib.request.urlopen(q, timeout=10) as x: return x.status, x.read()
            except urllib.error.HTTPError as e: return e.code, e.read()
        c, b = go("/guard/status"); assert c == 200 and "token" not in b.decode() and json.loads(b)["watching"]["c1"] == "watching", (c, b)
        assert ACCESS not in b.decode() and SECRET not in b.decode()
        c, _ = go("/guard/setup", "POST", "https://evil.example", {"site": "https://evil.example", "token": "x"}); assert c == 403, c
        c, _ = go("/guard/poke", "POST", "http://localhost:8787"); assert c == 204, c
        assert r.g.poked
    finally: s.shutdown(); s.server_close(); G.GUARD = None
eng("PY_SERVER_ENDPOINTS", server_endpoints)

sys.exit(1 if fails else 0)
