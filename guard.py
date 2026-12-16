"""The always-on challenge guard on the Mac. server.py starts it in a thread.

It reads the same challenge rules as The Finder (api/journal.js guardGet), borrows the cTrader login from the keeper
(api/ct-keeper.js "get" with the session token) and keeps it in memory only, watches every challenge account on its own
cTrader sockets, and closes everything at a hit exactly like The Finder's guard (<script id="guard"> in index.html).
It only ever sends close (2111) and cancel (2108): never an order that opens a trade.

On disk: ~/.finder-guard.json (mode 600) holds the site address and the session token, nothing else.
Standard library only. Times are ms since 1970 (UTC), like JS; the rule math is guard_rules.py (a port of core)."""
import base64, hashlib, json, os, re, socket, ssl, struct, threading, time, urllib.error, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo
import guard_rules as R

VERSION = "mac-1"
FRESH, WEEK, DAY = 5000, 7 * 86400000, 86400000
HOSTS = {False: "demo.ctraderapi.com", True: "live.ctraderapi.com"}
WHY = {"target": "target reached", "daily": "daily loss limit", "max": "max loss limit", "bestDay": "best-day cap", "manual": "blocked by you"}
PHT = ZoneInfo("Asia/Manila")
GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def usd(v):
    return "$" + format(float(v or 0), ",.2f")


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


# ---------------------------------------------------------------- WebSocket frames (RFC 6455): text, ping/pong, close
def ws_encode(data, opcode=1, mask=True):
    """one final frame; a client masks every frame"""
    n = len(data); head = bytes([0x80 | opcode])
    mb = 0x80 if mask else 0
    if n < 126: head += bytes([mb | n])
    elif n < 65536: head += bytes([mb | 126]) + struct.pack("!H", n)
    else: head += bytes([mb | 127]) + struct.pack("!Q", n)
    if not mask: return head + data
    key = os.urandom(4)
    return head + key + bytes(b ^ key[i % 4] for i, b in enumerate(data))


def ws_decode(buf):
    """→ (fin, opcode, payload, bytes used), or None while the frame is incomplete"""
    if len(buf) < 2: return None
    fin, op, masked, n, i = bool(buf[0] & 0x80), buf[0] & 0x0F, buf[1] & 0x80, buf[1] & 0x7F, 2
    if n == 126:
        if len(buf) < 4: return None
        n, i = struct.unpack("!H", buf[2:4])[0], 4
    elif n == 127:
        if len(buf) < 10: return None
        n, i = struct.unpack("!Q", buf[2:10])[0], 10
    key = None
    if masked:
        if len(buf) < i + 4: return None
        key, i = buf[i:i + 4], i + 4
    if len(buf) < i + n: return None
    pl = buf[i:i + n]
    if key: pl = bytes(b ^ key[j % 4] for j, b in enumerate(pl))
    return fin, op, pl, i + n


class Ws:
    """a minimal WebSocket client over ssl + socket: send(obj), recv(timeout) → obj | None, close()"""
    def __init__(self, sock):
        self.sock, self.buf, self.frag, self.closed, self.lock = sock, b"", b"", False, threading.Lock()

    @classmethod
    def open(cls, host, port=5036, timeout=15):
        raw = socket.create_connection((host, port), timeout=timeout)
        s = ssl.create_default_context().wrap_socket(raw, server_hostname=host)
        key = base64.b64encode(os.urandom(16)).decode()
        s.sendall(("GET / HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                   "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (host, port, key)).encode())
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = s.recv(4096)
            if not chunk: raise ConnectionError("cTrader closed the connection")
            head += chunk
            if len(head) > 65536: raise ConnectionError("cTrader sent a bad answer")
        hdr, _, rest = head.partition(b"\r\n\r\n")
        want = base64.b64encode(hashlib.sha1((key + GUID).encode()).digest())
        if b" 101 " not in hdr.split(b"\r\n")[0] or want not in hdr: raise ConnectionError("cTrader refused the connection")
        w = cls(s); w.buf = rest; return w

    def _raw(self, data, op=1):
        with self.lock: self.sock.sendall(ws_encode(data, op))

    def send(self, obj):
        if self.closed: raise ConnectionError("closed")
        self._raw(json.dumps(obj).encode())

    def recv(self, timeout):
        end = time.monotonic() + max(0, timeout)
        while True:
            fr = ws_decode(self.buf)
            if fr:
                fin, op, pl, used = fr; self.buf = self.buf[used:]
                if op in (0, 1):
                    self.frag += pl
                    if not fin: continue
                    data, self.frag = self.frag, b""
                    try: return json.loads(data)
                    except ValueError: continue
                if op == 9: self._raw(pl, 10); continue
                if op == 8: self.closed = True; raise ConnectionError("cTrader closed the connection")
                continue
            left = end - time.monotonic()
            if left <= 0: return None
            self.sock.settimeout(left)
            try: chunk = self.sock.recv(65536)
            except (socket.timeout, TimeoutError, ssl.SSLWantReadError): return None
            if not chunk: self.closed = True; raise ConnectionError("cTrader closed the connection")
            self.buf += chunk

    def close(self):
        if self.closed: return
        self.closed = True
        try: self._raw(struct.pack("!H", 1000), 8)
        except Exception: pass
        try: self.sock.close()
        except Exception: pass


# ---------------------------------------------------------------- one cTrader server (demo or live)
class CtError(Exception):
    def __init__(self, msg, code=None): super().__init__(msg); self.code = code


GONE = re.compile(r"(POSITION|ORDER)_NOT_FOUND|ALREADY_CLOSED|POSITION_NOT_OPEN|already closed|\b(position|order)\b[^.]{0,20}\bnot found", re.I)


def gone(e):
    """the other guard (or you) closed it first: closed. Only a missing position or order (an account or symbol not found is a real failure)"""
    return bool(GONE.search("%s %s" % (getattr(e, "code", "") or "", e)))


def rejected(p):
    """a 2126 answer to a close that says cTrader rejected it: the trade is still open"""
    t = str((p or {}).get("executionType") or "")
    return t in ("7", "8") or "REJECTED" in t.upper()


class CtSession:
    """2100 → 2149, then each account (2102, 2114, 2121, 2124, 2116, 2127, 2187, 2133); requests matched by clientMsgId"""
    def __init__(self, ws_factory, live, clock_ms, on_event):
        self.factory, self.live, self.now, self.on_event = ws_factory, live, clock_ms, on_event
        self.ws, self.seq, self.got, self.accts, self.scope, self.tok, self.lastAt, self.hbAt, self.err = None, 0, {}, [], None, None, 0, 0, None

    def up(self):
        return bool(self.ws) and not getattr(self.ws, "closed", False)

    def connect(self, login, pull):
        """login: {clientId, clientSecret, accessToken}; pull(bad) → a fresh login from the keeper"""
        self.ws = self.factory(HOSTS[self.live]); self.lastAt = self.hbAt = self.now()
        self.req(2100, {"clientId": login["clientId"], "clientSecret": login["clientSecret"]})
        try: r = self.req(2149, {"accessToken": login["accessToken"]})
        except CtError as e:
            if "token" not in str(e).lower() and "TOKEN" not in str(e.code or ""): raise
            login = pull(login["accessToken"][-8:]); r = self.req(2149, {"accessToken": login["accessToken"]})
        self.tok, self.accts, self.scope = login["accessToken"], r.get("ctidTraderAccount") or [], r.get("permissionScope") == "SCOPE_TRADE"
        if not self.scope: raise CtError("log in to cTrader with trading allowed", "SCOPE")

    def close(self):
        ws, self.ws = self.ws, None; self.got.clear()
        if ws:
            try: ws.close()
            except Exception: pass

    def send(self, typ, payload):
        self.seq += 1; mid = "m%d" % self.seq
        self.ws.send({"clientMsgId": mid, "payloadType": typ, "payload": payload}); return mid

    def _take(self, m):
        self.lastAt = self.now(); mid = m.get("clientMsgId")
        if mid and mid in self.got:
            self.got[mid] = m
            if m.get("payloadType") != 2126: return
        if m.get("payloadType") in (2131, 2126, 2147, 2148): self.on_event(self, m)

    def pump(self, timeout=0.0):
        """read what has come in (events go to on_event); stops when nothing more arrives within timeout"""
        while self.up():
            m = self.ws.recv(timeout)
            if m is None: return
            self._take(m); timeout = 0

    def req_many(self, items, timeout=20):
        """send every request first (one burst), then wait for all answers → [(ok, payload | CtError)]"""
        ids = [self.send(t, p) for t, p in items]
        for i in ids: self.got[i] = None
        end = time.monotonic() + timeout
        try:
            while any(self.got.get(i) is None for i in ids) and time.monotonic() < end:
                if not self.up(): raise ConnectionError("the guard's cTrader connection closed")
                m = self.ws.recv(min(0.5, max(0.01, end - time.monotonic())))
                if m is not None: self._take(m)
            out = []
            for i in ids:
                m = self.got.get(i)
                if m is None: out.append((False, CtError("cTrader didn't answer in time"))); continue
                p = m.get("payload") or {}
                if m.get("payloadType") in (2142, 50, 2132): out.append((False, CtError(p.get("description") or p.get("errorCode") or "cTrader refused the request", p.get("errorCode"))))
                else: out.append((True, p))
            return out
        finally:
            for i in ids: self.got.pop(i, None)

    def req(self, typ, payload, timeout=20):
        ok, p = self.req_many([(typ, payload)], timeout)[0]
        if not ok: raise p
        return p


# ---------------------------------------------------------------- the guard
class ApiError(Exception):
    def __init__(self, msg, status=None): super().__init__(msg); self.status = status


def urllib_post(url, body):
    q = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                               headers={"Content-Type": "application/json", "Accept": "application/json", "User-Agent": "TheFinder-guard/1.0"})
    try:
        with urllib.request.urlopen(q, timeout=8) as r: code, raw = r.status, r.read()   # short: the guard waits on the site between its socket reads
    except urllib.error.HTTPError as e: code, raw = e.code, e.read()
    try: return code, json.loads(raw or b"{}")
    except ValueError: return code, {}


class Guard:
    def __init__(self, site=None, token_file="~/.finder-guard.json", http=urllib_post, ws_factory=Ws.open, clock=time.time):
        self.site, self.token_file, self.http, self.ws_factory, self.clock = site, os.path.expanduser(token_file), http, ws_factory, clock
        self.token, self.needs_login, self.err, self.lastBeat = None, False, None, None
        self.login = None                                    # the cTrader login: memory only
        self.rules, self.state, self.rev, self.loaded, self.revAt, self.getAt, self.poked = {}, {}, None, False, 0, 0, False
        self.sess, self.acct, self.mem, self.retryAt, self.nw = {}, {}, {}, {}, {}
        self.log, self.outbox, self.beatAt = [], [], None
        self.renewAt, self.renewFails = None, 0
        self.fri, self.put, self.putAt, self.unsaved = {}, {}, {}, {}
        self.reload, self.stopped, self.halt = False, False, False
        self.stepEnd = None                                  # when the sockets were last read: time spent waiting on the site isn't socket silence

    def now(self):
        return int(self.clock() * 1000)

    # ---- setup file: the site and the session token, mode 600, nothing else
    def load_setup(self):
        try:
            with open(self.token_file) as f: d = json.load(f)
            if isinstance(d, dict) and d.get("site") and d.get("token"):
                if d["token"] != self.token or d["site"] != self.site: self.loaded = False
                self.site, self.token = str(d["site"]), str(d["token"]); return True
        except (OSError, ValueError): pass
        return False

    def save_setup(self, d):
        d = {"site": str(d["site"]), "token": str(d["token"])}
        tmp = self.token_file + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f: json.dump(d, f)
        os.chmod(tmp, 0o600); os.replace(tmp, self.token_file)
        self.site, self.token = d["site"], d["token"]

    # ---- the site
    def api(self, action, body=None):
        code, j = self.http(self.site.rstrip("/") + "/api/journal", {"action": action, "token": self.token, **(body or {})})
        if code == 401: self.needs_login = True; raise ApiError("log in again", 401)
        if code != 200: raise ApiError((j or {}).get("error") or "the site answered %s" % code, code)
        self.needs_login = False
        return j or {}

    def keeper(self, bad=None):
        body = {"action": "get", "token": self.token}
        if bad: body["bad"] = bad
        code, j = self.http(self.site.rstrip("/") + "/api/ct-keeper", body)
        if code == 401: self.needs_login = True; raise ApiError("log in again", 401)
        if code != 200 or not all((j or {}).get(k) for k in ("clientId", "clientSecret", "accessToken")):
            raise ApiError((j or {}).get("error") or "the shared cTrader login isn't set up", code)
        self.login = {k: j[k] for k in ("clientId", "clientSecret", "accessToken")}
        return self.login

    # ---- log lines go out with the next beat (they name challenges, never account numbers or tokens)
    def note(self, cid, text):
        line = {"at": self.now(), "id": cid or "", "text": text}
        self.log = (self.log + [line])[-200:]; self.outbox = (self.outbox + [line])[-200:]
        c = self.ch(cid) if cid else None
        print(time.strftime("%F %T"), "guard", (c or {}).get("name") or cid or "", "·", text, flush=True)

    # ---- the rules
    def chs(self):
        return [({**c, "id": k} if not c.get("id") else c) for k, c in self.rules.items() if not str(k).startswith("_") and isinstance(c, dict)]

    def ch(self, cid):
        return next((c for c in self.chs() if str(c["id"]) == str(cid)), None)

    def master(self):
        a = self.rules.get("_all")
        return not (isinstance(a, dict) and a.get("on") is False)

    def onoff(self, c):
        return bool(c and c.get("on") and self.master())

    def active(self, c):
        return self.onoff(c) and (c.get("venue") or "ct") == "ct" and c.get("acctId") is not None

    def listed(self, acct_id):
        for S in self.sess.values():
            for a in S.accts or []:
                if str(a.get("ctidTraderAccountId")) == str(acct_id): return a
        return None

    def live_of(self, c):
        a = self.listed(c.get("acctId")); return bool(a.get("isLive")) if a else bool(c.get("live"))

    def read_rules(self, now):
        due = not self.loaded or self.poked or now - self.revAt >= 60000
        if not due: return
        poked, self.poked, self.revAt = self.poked, False, now
        try:
            if self.loaded and not poked and now - self.getAt < 600000:
                if int(self.api("guardRev").get("rev") or 0) == self.rev: return
            elif self.loaded and poked: self.api("guardRev")             # a poke re-reads the state too (an unblock doesn't move the rev on its own)
            j = self.api("guardGet")
            self.rules, self.rev, self.loaded, self.getAt = j.get("rules") or {}, int(j.get("rev") or 0), True, now
            st = j.get("state") or {}
            for cid, f in self.unsaved.items(): st[cid] = {**(st.get(cid) or {}), **{k: v for k, v in f.items() if k != "hits"}}
            old, self.state = self.state, {}
            for cid in set(old) | set(st):
                sv = st.get(cid) or {}; c = self.ch(cid)
                self.state[cid] = {**sv, **best_of(sv, old.get(cid), of_ch(c) if c else None)}   # a better figure of this Mac's, not sent yet, stays
                w = sv.get("warned")
                if isinstance(w, dict): m = self.mem.setdefault(cid, {}); m["warned"] = {**w, **(m.get("warned") or {})}   # an 80% heads-up already given stays given
            self.err = None
        except ApiError as e: self.err = str(e)
        except Exception as e: self.err = "couldn't reach The Finder's site"

    # ---- state writes: blocks and hits at once (retried until they land), day start and peak at most every 5 s
    def write_state(self, cid, f):
        u = self.unsaved.setdefault(cid, {})
        hits = (u.get("hits") or []) + (f.get("hits") or [])
        u.update(f)
        if hits: u["hits"] = hits
        self.flush_state(cid)

    def flush_state(self, cid):
        f = self.unsaved.get(cid)
        if not f: return
        try: self.api("guardState", {"state": {cid: f}}); self.unsaved.pop(cid, None)
        except Exception as e: self.err = str(e)

    def put_state(self, cid, f, now):
        self.put[cid] = {**(self.put.get(cid) or {}), **f}
        if now - self.putAt.get(cid, 0) >= 5000: self.flush_put(cid, now)

    def flush_put(self, cid, now):
        f = self.put.pop(cid, None)
        if not f: return
        self.putAt[cid] = now
        try: self.api("guardState", {"state": {cid: f}})
        except Exception: self.put[cid] = {**f, **(self.put.get(cid) or {})}

    # ---- sockets and accounts
    def on_event(self, S, m):
        t, p = m.get("payloadType"), m.get("payload") or {}
        if t in (2147, 2148):
            if t == 2147: self.login = None                  # the login was replaced: borrow the current one on reconnect
            self.down(S); return
        aid = p.get("ctidTraderAccountId"); A = self.acct.get(int(aid)) if aid is not None else None
        if not A or A["sock"] is not S: return
        if t == 2131:
            sid, o = int(p.get("symbolId") or 0), A["ticks"].get(int(p.get("symbolId") or 0)) or {}
            A["ticks"][sid] = {"bid": p["bid"] / 1e5 if p.get("bid") is not None else o.get("bid"), "ask": p["ask"] / 1e5 if p.get("ask") is not None else o.get("ask"), "at": self.now()}
            for q in A["pos"]:
                if q["symbolId"] == sid and not A["kOf"].get(q["positionId"]): A["pnlSent"] = 0   # k not known yet: the broker's figure is the read
        elif t == 2126:
            A["dirty"] = True
            if (p.get("deal") or {}).get("closePositionDetail") is not None or str((p.get("position") or {}).get("positionStatus")) in ("2", "POSITION_STATUS_CLOSED"): A["dealsDirty"] = True

    def down(self, S):
        S.close(); S.err = S.err or "connection down"
        for A in self.acct.values():
            if A["sock"] is S: A.update(balAt=0, posAt=0, pnlAt=0, snap={})
        self.retryAt[S.live] = self.now() + 3000

    def session(self, live, now):
        S = self.sess.get(live)
        if S and S.up(): return S
        if now < self.retryAt.get(live, 0): return None
        if not S: S = self.sess[live] = CtSession(self.ws_factory, live, self.now, self.on_event)
        try:
            S.err = None
            if not self.login: self.keeper()
            S.connect(self.login, lambda bad: self.keeper(bad))
            for aid in [a for a, A in self.acct.items() if A["sock"] is S]: self.acct.pop(aid, None)
            return S
        except Exception as e:
            S.err = str(e); S.close(); self.retryAt[live] = now + (60000 if isinstance(e, ApiError) else 3000)
            return None

    def watch(self, aid, S):
        old = self.acct.get(aid) or {}
        A = self.acct[aid] = {"sock": S, "syms": old.get("syms") or {}, "byId": old.get("byId"), "bal": old.get("bal"), "md": old.get("md", 2), "pos": [], "ord": [],
                              "deals": old.get("deals") or [], "moves": old.get("moves") or [], "dealsAt": old.get("dealsAt", 0), "ticks": {}, "snap": {}, "kOf": old.get("kOf") or {},
                              "kSym": old.get("kSym") or {}, "balAt": 0, "posAt": 0, "pnlAt": 0, "pnlSent": 0, "subbed": set(), "err": None, "tries": old.get("tries") or {},
                              "want": old.get("want") or {}, "dirty": False, "dealsDirty": False, "bookAt": 0}
        try:
            S.req(2102, {"ctidTraderAccountId": aid, "accessToken": S.tok})
            if not A["byId"]: A["byId"] = {int(x["symbolId"]): x for x in (S.req(2114, {"ctidTraderAccountId": aid}).get("symbol") or [])}
            self.bal(aid); self.book(aid); self.pnl(aid)
            if not A["dealsAt"]: self.deals(aid)
        except Exception as e:
            A["err"] = str(e)

    def bal(self, aid):
        A = self.acct[aid]; tr = A["sock"].req(2121, {"ctidTraderAccountId": aid}).get("trader") or {}
        if tr.get("balance") is None: return                      # no balance in the answer: not read (never $0)
        A["md"] = int(tr["moneyDigits"]) if tr.get("moneyDigits") is not None else 2
        A["bal"] = float(tr.get("balance") or 0) / 10 ** A["md"]; A["balAt"] = self.now()

    def pos_of(self, A, p):
        td = p.get("tradeData") or {}; sid = int(td.get("symbolId") or 0); sp = A["syms"].get(sid); x = (A["byId"] or {}).get(sid) or {}
        vol = float(td.get("volume") or 0)
        return {"positionId": int(p["positionId"]), "symbolId": sid, "sym": x.get("symbolName") or str(sid), "side": side(td.get("tradeSide")), "volume": int(vol),
                "units": vol / 100, "lots": vol / sp["lotSize"] if sp else None, "entry": float(p.get("price") or 0), "openAt": int(td.get("openTimestamp") or 0) or None}

    def ord_of(self, A, o):
        td = o.get("tradeData") or {}; sid = int(td.get("symbolId") or 0); sp = A["syms"].get(sid); x = (A["byId"] or {}).get(sid) or {}
        return {"orderId": int(o["orderId"]), "symbolId": sid, "sym": x.get("symbolName") or str(sid), "side": side(td.get("tradeSide")),
                "lots": float(td.get("volume") or 0) / sp["lotSize"] if sp else None, "openAt": int(td.get("openTimestamp") or o.get("utcLastUpdateTimestamp") or 0) or None}

    def book(self, aid):
        A = self.acct[aid]; S = A["sock"]; r = S.req(2124, {"ctidTraderAccountId": aid})
        ps, os_ = r.get("position") or [], r.get("order") or []
        need = sorted({int((x.get("tradeData") or {}).get("symbolId") or 0) for x in ps + os_} - set(A["syms"]) - {0})
        if need:
            try:
                for s in S.req(2116, {"ctidTraderAccountId": aid, "symbolId": need}).get("symbol") or []:
                    A["syms"][int(s["symbolId"])] = {"lotSize": float(s.get("lotSize") or 10000000), "digits": int(s.get("digits") if s.get("digits") is not None else 5)}
            except CtError: pass
        A["pos"] = [self.pos_of(A, p) for p in ps]; A["ord"] = [self.ord_of(A, o) for o in os_]; A["posAt"] = A["bookAt"] = self.now(); A["dirty"] = False
        have = {"p%d" % p["positionId"] for p in A["pos"]} | {"o%d" % o["orderId"] for o in A["ord"]}
        for k in [k for k in A["tries"] if k not in have]: A["tries"].pop(k, None)
        for k in [k for k in A["want"] if "p%s" % k not in have]: A["want"].pop(k, None)
        sub = sorted({x["symbolId"] for x in A["pos"] + A["ord"]} - A["subbed"])
        if sub:
            A["subbed"] |= set(sub)
            S.send(2127, {"ctidTraderAccountId": aid, "symbolId": sub})          # the answer isn't waited for; the spots follow

    def pnl(self, aid):
        """the broker's P&L per position (2187), stamped when asked"""
        A = self.acct[aid]; S = A["sock"]; sent = A["pnlSent"] = self.now()
        seen = {p["positionId"]: dict(A["ticks"][p["symbolId"]]) for p in A["pos"] if A["ticks"].get(p["symbolId"])}   # the feed's price as the figure is asked for
        u = S.req(2187, {"ctidTraderAccountId": aid}); md = int(u["moneyDigits"]) if u.get("moneyDigits") is not None else A["md"]; snap = {}
        for x in u.get("positionUnrealizedPnL") or []:
            pid = int(x["positionId"]); p = next((q for q in A["pos"] if q["positionId"] == pid), None)
            gross = float(x.get("grossUnrealizedPnL") or 0) / 10 ** md
            net = float(x["netUnrealizedPnL"] if x.get("netUnrealizedPnL") is not None else x.get("grossUnrealizedPnL") or 0) / 10 ** md
            snap[pid] = {"gross": gross, "net": net, "px": self.snap_px(A, p, gross, seen.get(pid)) if p else None, "k": A["kOf"].get(pid), "at": sent}
        A["snap"], A["pnlAt"] = snap, self.now()

    def snap_px(self, A, p, gross, t=None):
        """the price the broker's figure was read at (the feed's, when asked) and money per price unit (k): learnt only far from the entry, the middle of the last five"""
        s = 1 if p["side"] == 1 else -1
        tp = (t.get("bid") if p["side"] == 1 else t.get("ask")) if t else None
        sp = t["ask"] - t["bid"] if t and t.get("ask") is not None and t.get("bid") is not None and t["ask"] > t["bid"] else 0
        far = tp is not None and abs(tp - p["entry"]) >= (20 * sp if sp > 0 else 5e-4 * abs(p["entry"]))
        k_new = gross / ((tp - p["entry"]) * p["units"] * s) if far and gross and p["units"] else None
        H = A.setdefault("kHist", {})
        if k_new and k_new > 0:
            h = H[p["positionId"]] = (H.get(p["positionId"]) or [])[-4:] + [k_new]
            A["kOf"][p["positionId"]] = A["kSym"][p["symbolId"]] = sorted(h)[len(h) // 2]
        elif not A["kOf"].get(p["positionId"]) and A["kSym"].get(p["symbolId"]): A["kOf"][p["positionId"]] = A["kSym"][p["symbolId"]]
        k = A["kOf"].get(p["positionId"])
        if not k or not p["units"]: return None                 # no k yet: the broker's figure is the read
        return tp if tp is not None else p["entry"] + gross / (k * p["units"] * s)

    def deals(self, aid):
        """closed trades since the challenge started (2133, a week a request): trades for the rules, balance moves for the day start"""
        A = self.acct[aid]; S = A["sock"]; now = self.now()
        c = next((x for x in self.chs() if str(x.get("acctId")) == str(aid)), None) or {}
        start = max(now - 120 * DAY, int(c.get("startedAt") or 0) or now - 30 * DAY); got = []; t = start
        while t < now:
            got += S.req(2133, {"ctidTraderAccountId": aid, "fromTimestamp": int(t), "toTimestamp": int(min(now, t + WEEK - 1))}).get("deal") or []
            t += WEEK
        opened, moves, trades = {}, [], []
        for d in sorted(got, key=lambda d: int(d.get("executionTimestamp") or 0)):
            pid, at, cp = int(d.get("positionId") or 0), int(d.get("executionTimestamp") or 0), d.get("closePositionDetail")
            md = int(d["moneyDigits"]) if d.get("moneyDigits") is not None else A["md"]; m = lambda v, md=md: float(v or 0) / 10 ** md
            if not cp:
                opened.setdefault(pid, {"at": at, "fee": m(d.get("commission")), "used": False})
                if d.get("commission"): moves.append({"closeAt": at, "net": m(d.get("commission"))})
                continue
            cmd = int(cp["moneyDigits"]) if cp.get("moneyDigits") is not None else md; f = lambda v, cmd=cmd: float(v or 0) / 10 ** cmd
            net = f(cp.get("grossProfit")) + f(cp.get("swap")) + f(cp.get("commission")); o = opened.get(pid); sp = A["syms"].get(int(d.get("symbolId") or 0))
            moves.append({"closeAt": at, "net": net})
            fee = 0
            if o and not o["used"]: o["used"], fee = True, o["fee"]
            trades.append({"positionId": pid, "sym": ((A["byId"] or {}).get(int(d.get("symbolId") or 0)) or {}).get("symbolName") or str(d.get("symbolId")),
                           "side": 3 - side(d.get("tradeSide")), "lots": float(cp.get("closedVolume") or d.get("volume") or 0) / sp["lotSize"] if sp else None,
                           "openAt": o["at"] if o else at, "closeAt": at, "net": net + fee})
        A["deals"], A["moves"], A["dealsAt"], A["dealsDirty"] = trades, moves, now, False

    # ---- the read
    def pos_pnl(self, A, p):
        s = A["snap"].get(p["positionId"]); t = A["ticks"].get(p["symbolId"])
        if not s: return None
        v = R.guardLivePnl(p, s, t) if t and t["at"] > s["at"] else None
        return v if v is not None else s["net"]

    def fresh(self, A, now):
        S = A["sock"]
        if not S.up() or not A["balAt"] or not A["posAt"] or A["bal"] is None: return False
        if A["pos"] and not A["pnlAt"]: return False
        for p in A["pos"]:
            s, t = A["snap"].get(p["positionId"]), A["ticks"].get(p["symbolId"])
            if not s or not ((t and now - t["at"] < FRESH) or now - s["at"] < FRESH): return False
        return True

    def eq(self, A):
        if A["bal"] is None: return None
        tot = 0
        for p in A["pos"]:
            v = self.pos_pnl(A, p)
            if v is None: return None
            tot += v
        return A["bal"] + tot

    def view(self, A, now):
        return {"bal": A["bal"], "eq": self.eq(A), "fresh": self.fresh(A, now), "positions": A["pos"], "orders": A["ord"], "deals": A["deals"], "moves": A["moves"],
                "pnl": {str(p["positionId"]): self.pos_pnl(A, p) for p in A["pos"]}}

    def status_of(self, c):
        if not c: return "not watching: this challenge was removed"
        if not self.onoff(c): return "paused"
        if (c.get("venue") or "ct") != "ct": return "watched by The Finder"            # MEXC: not the Mac's to watch, nothing to warn about
        S = self.sess.get(self.live_of(c))
        if S and S.scope is False: return "not watching: log in to cTrader with trading allowed"
        if S and S.accts and not self.listed(c.get("acctId")): return "not watching: this account isn't in your cTrader login"
        A = self.acct.get(int(c["acctId"])) if c.get("acctId") is not None else None
        if not S or not S.up() or not A or A["sock"] is not S or A["err"] or not A["posAt"]: return "not watching: connection down"
        return "watching"

    # ---- acting
    def judge(self, c, now, again=True):
        A = self.acct.get(int(c["acctId"]))
        if not A: return
        cid = c["id"]; st = self.state.setdefault(cid, {}); V = self.view(A, now); b = st.get("blocked")
        if b and num(b.get("until")) and now >= b["until"]:
            st["blocked"] = None; self.write_state(cid, {"blocked": None}); self.note(cid, "Block lifted: a new firm day"); b = None
        if b: return self.blocked(c, A, st, V, now, again)
        if not V["fresh"]: return
        self.day_tick(c, A, V, now)
        read = R.guardRead(c, st, {"bal": V["bal"], "eq": V["eq"], "fresh": True}, now)
        j = R.guardJudge(c, st, read, self.mem.get(cid), now); self.mem[cid] = j["mem"]
        if j["act"] in ("target", "daily", "max"): return self.hit(c, j["act"], read, now)
        if j["act"] == "warn":
            nm = "max loss limit" if j["which"] == "max" else "daily loss limit"
            self.note(cid, "%s at %d%%" % (nm, round(read["pct"][j["which"]])))
            self.put_state(cid, {"warned": j["mem"]["warned"]}, now)
        if j["mem"].get("lossAt") == now and again:            # one read under the line: ask the broker now, its answer is the second read
            try: self.pnl(int(c["acctId"]))
            except Exception: return
            return self.judge(c, now, False)
        for g in R.guardRiskChain(c, V["positions"], V["pnl"]):
            if g["close"]: self.note(cid, "Max risk on %s: closing %d" % (g["sym"], len(g["close"]))); self.close_all(c, "risk", {"pos": g["close"]}, now)

    def hit(self, c, why, read, now):
        cid = c["id"]; st = self.state.setdefault(cid, {})
        if st.get("blocked"): return
        A = self.acct[int(c["acctId"])]; key = R.guardDayKey(c, now); hid = "%s:%s:%s" % (cid, why, key) + (":%s" % st["lift"] if st.get("lift") else "")   # after an unblock, a new hit
        until = "nextPhase" if why == "target" else "manual" if why == "max" else R.guardDayEnd(c, now)
        days = R.guardDays(c, A["deals"], now) if why == "target" else None
        early = {"from": R.guardDayKey(c, R.guardDayEnd(c, now) + 1000)} if days and days["need"] > 0 else None
        st["blocked"] = {"why": why, "until": until, "at": now, **({"early": early} if early else {})}
        seen = any(h.get("id") == hid for h in st.get("hits") or []); h = {"id": hid, "at": now, "why": why, "eq": read["eq"], "by": "mac"}
        if not seen: st["hits"] = ((st.get("hits") or []) + [h])[-100:]
        r = self.close_all(c, why, None, now)                 # the burst leaves before anything else
        self.write_state(cid, {"blocked": st["blocked"], "hits": [h]})
        self.note(cid, "%s at %s: closing everything" % (WHY.get(why, why), usd(read["eq"])))
        if early and not seen: self.note(cid, "Target reached · days still needed: %d. From the next firm day, %s-lot trades only." % (days["need"], (c.get("early") or {}).get("lots", 0.01)))
        return r

    def recheck(self, now):
        """read the rules and state again now → True when the site answered"""
        self.poked = True; self.read_rules(now)
        return self.getAt == now

    def blocked(self, c, A, st, V, now, again=True):
        cid = c["id"]; b = st["blocked"]
        if b.get("early") and A["dealsAt"] and R.guardDays(c, A["deals"], now)["need"] <= 0:   # the minimum days are done: the plain "start the next phase" block
            b = st["blocked"] = {k: v for k, v in b.items() if k not in ("early", "chk")}
            self.write_state(cid, {"blocked": b}); self.note(cid, "Minimum days done: start the next phase")
        early = b.get("early") and R.guardDayKey(c, now) >= b["early"].get("from", "")
        if early:
            lst = R.guardEarly(c, st, {"bal": V["bal"], "eq": V["eq"] if V["fresh"] else None}, V["positions"], now)
            if lst: self.close_all(c, "early", {"pos": [x["positionId"] for x in lst]}, now)
            E = c.get("early") or {"lots": 0.01}; big = [o["orderId"] for o in V["orders"] if (o["lots"] or 0) > float(E.get("lots", 0.01)) + 1e-9]
            if big: self.close_all(c, "early", {"pos": [], "ord": big}, now)
            return
        if b.get("noClose"): return                              # best day: open trades stay
        new = [x.get("openAt") or 0 for x in V["positions"] + V["orders"] if (x.get("openAt") or 0) > (b.get("at") or 0)]
        if new and (b.get("chk") or 0) < max(new):              # a trade opened since the block: is it still blocked? (lifted on another device a moment ago)
            if self.recheck(now):
                st = self.state.setdefault(cid, {}); nb = st.get("blocked")
                if nb and (nb.get("at") or 0) > (b.get("at") or 0): return   # a newer block from the other guard
                if not nb and (st.get("lift") or 0) > (b.get("at") or 0): self.mem[cid] = {}; return   # unblocked or a next phase, after this block
                if nb and nb.get("at") == b.get("at"): b = nb
                else: st["blocked"] = b                              # the store hasn't got this block yet: it stands
            b["chk"] = now
        if V["positions"] or (V["orders"] and not keep_ord(c, b.get("why"))): self.close_all(c, b.get("why"), None, now)
        if b.get("why") == "target" and V["fresh"] and V["positions"]:   # held back (the firm's news window): the loss lines still close it
            self.day_tick(c, A, V, now)
            read = R.guardRead(c, st, {"bal": V["bal"], "eq": V["eq"], "fresh": True}, now)
            j = R.guardJudge(c, {**st, "blocked": None}, read, self.mem.get(cid), now); self.mem[cid] = j["mem"]
            if j["act"] in ("daily", "max"):
                self.note(cid, "%s at %s: closing the trades held for the news window" % (WHY[j["act"]], usd(read["eq"]))); self.close_all(c, j["act"], None, now)
            elif j["mem"].get("lossAt") == now and again:
                try: self.pnl(int(c["acctId"]))
                except Exception: return
                return self.judge(c, now, False)

    def close_all(self, c, why, only, now):
        """every 2111 / 2108 sent in one burst, then the book is read again → {closed, left, held}"""
        cid, aid = c["id"], int(c["acctId"]); A = self.acct.get(aid); out = {"closed": [], "left": [], "held": []}
        if not A or not A["sock"].up(): return out
        T = A["tries"]; ok = lambda k: k not in T or now - T[k] >= 5000
        wins = (self.state.get(cid) or {}).get("newsWin") or []
        pick_p = None if only is None else {int(x) for x in only.get("pos") or []}
        pick_o = None if only is None else {int(x) for x in only.get("ord") or []}
        ps = []
        for p in A["pos"]:
            if (pick_p is None or p["positionId"] in pick_p) and ok("p%d" % p["positionId"]):
                (out["held"] if R.guardNewsHold(c, now, p["sym"], why, wins) else ps).append(p)
        os_ = [] if keep_ord(c, why) else [o for o in A["ord"] if (pick_o is None or o["orderId"] in pick_o) and ok("o%d" % o["orderId"])]
        if why in ("friday", "early", "risk"):
            for p in ps + out["held"]: A["want"][p["positionId"]] = {"cid": cid, "why": why}     # closes that aren't a block keep trying by themselves
        if not ps and not os_: return out
        jobs = [("o%d" % o["orderId"], o, 2108, {"ctidTraderAccountId": aid, "orderId": o["orderId"]}) for o in os_] + \
               [("p%d" % p["positionId"], p, 2111, {"ctidTraderAccountId": aid, "positionId": p["positionId"], "volume": p["volume"]}) for p in ps]
        for k, *_ in jobs: T[k] = now
        try: res = A["sock"].req_many([(t, pl) for _, _, t, pl in jobs])
        except Exception as e:
            self.down(A["sock"]); res = [(False, CtError(str(e)))] * len(jobs)
        for (k, it, _, _), (good, r) in zip(jobs, res):
            if good and rejected(r): out["left"].append({**it, "err": "cTrader rejected the close" + (" (%s)" % r.get("errorCode") if r.get("errorCode") else ""), "code": r.get("errorCode")})
            elif good or gone(r): out["closed"].append(it)
            else: out["left"].append({**it, "err": str(r), "code": getattr(r, "code", None)})
        for x in out["closed"]: self.note(cid, "%s %s (%s)" % ("Closed" if "positionId" in x else "Cancelled", x["sym"], why))
        for x in out["left"]: self.note(cid, "Couldn't close %s: %s" % (x["sym"], x["err"]))
        if A["sock"].up():
            try: self.book(aid); self.bal(aid)
            except Exception: pass
            if out["closed"]: A["dealsDirty"] = True
        return out

    def day_tick(self, c, A, V, now):
        """each fresh read: a new firm day takes its starting balance (once the closed trades are in); the highs follow"""
        cid = c["id"]; st = self.state.setdefault(cid, {}); acct = {"bal": V["bal"], "eq": V["eq"]}; f = {}
        if not st.get("dayStart") or st["dayStart"].get("key") != R.guardDayKey(c, now):
            if A["dealsAt"] and A["dealsAt"] >= R.gdDayStartAt(c, now): f["dayStart"] = st["dayStart"] = {**R.guardDayStart(c, st, acct, V["moves"], now), "of": of_ch(c)}
            else: A["dealsDirty"] = True                          # a new day: the closed trades read since the reset come first
        pk, o = R.guardPeak(c, st, acct, now), st.get("peak") or {}
        if any(abs(float(o.get(k) or 0) - pk[k]) >= 0.01 for k in ("eodBal", "bal", "eq")): f["peak"] = st["peak"] = {**pk, "of": of_ch(c)}
        if f: self.put_state(cid, f, now)

    def friday(self, c, now):
        """Saturday morning PHT, before the weekend close: flat, no block"""
        f = c.get("friClose") or {}; t = datetime.fromtimestamp(now / 1000, PHT); key, hm = t.strftime("%Y-%m-%d"), t.strftime("%H:%M")
        if not f.get("on") or t.weekday() != 5 or hm < (f.get("at") or "04:50") or hm >= "08:00" or self.fri.get(c["id"]) == key: return
        A = self.acct.get(int(c["acctId"]))
        if not A or not A["posAt"]: return
        self.fri[c["id"]] = key
        if not A["pos"] and not A["ord"]: return
        r = self.close_all(c, "friday", None, now); n = len([x for x in r["closed"] if "positionId" in x])
        self.note(c["id"], "Closed %d trade%s before the weekend" % (n, "" if n == 1 else "s"))

    # ---- one pass
    def step(self):
        now = self.now()
        if not self.token or not self.site: return
        if self.stepEnd is not None and now - self.stepEnd > 5000:      # this pass started late (the site was slow): the sockets weren't being read meanwhile
            for S in self.sess.values(): S.lastAt += now - self.stepEnd
        if self.renewAt is None: self.renewAt = now
        self.read_rules(now)
        for cid in list(self.unsaved): self.flush_state(cid)
        active = [c for c in self.chs() if self.active(c)]
        for live in (False, True):
            need = [c for c in active if self.live_of(c) == live]; S = self.sess.get(live)
            if not need:
                if S: S.close(); self.sess.pop(live, None)
                for aid in [a for a, A in self.acct.items() if A["sock"] is S]: self.acct.pop(aid, None)
                continue
            if S and S.up() and now - S.lastAt > 30000: self.down(S)          # silent for 30 s (cTrader answers 2187 every 2 s): down
            S = self.session(live, now)
            if not S: continue
            try:
                if now - S.hbAt >= 10000: S.hbAt = now; S.ws.send({"payloadType": 51, "payload": {}})
                S.pump(0)
                want = {int(c["acctId"]) for c in need if self.listed(c["acctId"])}
                for aid in want:
                    A = self.acct.get(aid)
                    if not A or A["sock"] is not S or (A["err"] and not A["posAt"]): self.watch(aid, S)
                for aid in [a for a, A in self.acct.items() if A["sock"] is S and a not in want]: self.acct.pop(aid, None)
                for aid, A in list(self.acct.items()):
                    if A["sock"] is not S or A["err"]: continue
                    if A["dirty"] or now - A["bookAt"] >= 60000: self.book(aid); self.bal(aid); A["pnlSent"] = 0
                    if A["dealsDirty"]: self.deals(aid)
                    if now - A["pnlSent"] >= (2000 if A["pos"] else 15000): self.pnl(aid)
            except (ConnectionError, OSError) as e:
                S.err = str(e); self.down(S)
            except CtError as e:
                S.err = str(e)
        self.stepEnd = self.now()                                # the sockets were last read here; what follows waits on the site
        for c in self.chs():
            s = self.status_of(c)
            if s.startswith("not watching"):
                w = self.nw.get(c["id"])
                if not w or w["s"] != s: w = self.nw[c["id"]] = {"s": s, "since": now, "told": None}
                day = datetime.fromtimestamp(now / 1000, PHT).strftime("%Y-%m-%d")
                if w["told"] != day and now - w["since"] >= 30000: w["told"] = day; self.note(c["id"], "Mac guard " + s)
                continue
            if s != "watching": continue
            self.nw.pop(c["id"], None)
            try:
                self.friday(c, now)
                self.judge(c, now)
            except (ConnectionError, OSError) as e:
                S = self.acct[int(c["acctId"])]["sock"]; S.err = str(e); self.down(S)
            except Exception as e:
                self.note(c["id"], "Guard error: %s" % e)
        for aid, A in list(self.acct.items()):                   # Friday, early and max-risk closes keep trying by themselves
            want = [(pid, w) for pid, w in A["want"].items() if any(p["positionId"] == pid for p in A["pos"])]
            by = {}
            for pid, w in want: by.setdefault((w["cid"], w["why"]), []).append(pid)
            for (cid, why), ids in by.items():
                c = self.ch(cid)
                if c and self.active(c): self.close_all(c, why, {"pos": ids}, now)
        for cid in list(self.put):
            if now - self.putAt.get(cid, 0) >= 5000: self.flush_put(cid, now)
        self.renew(now)
        if self.beatAt is None or now - self.beatAt >= 30000: self.beat(now)

    def renew(self, now):
        if now - self.renewAt < DAY: return
        self.renewAt = now
        try:
            r = self.api("renew")
            if r.get("token") and r["token"] != self.token: self.save_setup({"site": self.site, "token": r["token"]})
            self.renewFails = 0
        except Exception:
            self.renewFails += 1
            if self.renewFails == 3: self.note(None, "Mac guard couldn't renew its login")

    def beat(self, now):
        self.beatAt = now; lines = list(self.outbox)
        try:
            self.api("guardBeat", {"who": "mac", "at": now, "ver": VERSION, "log": lines, **({"needsLogin": True} if self.needs_login else {})})
            self.outbox = self.outbox[len(lines):]; self.lastBeat = now
        except Exception as e: self.err = str(e)

    def poke(self):
        self.poked = True

    def stop(self):
        for S in self.sess.values(): S.close()
        self.sess, self.acct, self.login, self.token, self.site, self.loaded, self.rules, self.state = {}, {}, None, None, None, False, {}, {}

    def status(self):
        return {"on": bool(self.token) and not self.stopped, "needsLogin": self.needs_login, "lastBeat": self.lastBeat,
                "watching": {c["id"]: self.status_of(c) for c in self.chs()}, "err": self.err}

    def run_forever(self):
        last_check = 0
        while True:
            try:
                if self.halt: self.halt = False; self.stop()
                if self.reload: self.reload = False; self.load_setup(); self.poked = True
                if not self.token and not self.stopped and time.time() - last_check >= 10: last_check = time.time(); self.load_setup()
                if self.token: self.step()
                for S in list(self.sess.values()):
                    try: S.pump(0.2)
                    except (ConnectionError, OSError): self.down(S)
            except Exception as e:
                self.err = str(e)
            time.sleep(0.05 if self.token else 1)


def side(v):
    return 2 if str(v) in ("2", "SELL") else 1


def of_ch(c):
    """which account and start a day start or peak belongs to (as The Finder writes it)"""
    return "%s:%s" % ("mx" if c.get("venue") == "mx" else R._js_str(c.get("acctId")), R._js_str(c.get("start")))


def keep_ord(c, why):
    """'Cancel pending orders' off: a limit closes trades only"""
    return why in ("target", "daily", "max", "bestDay") and (c.get("onHit") or {}).get("cancelPending") is False


def best_of(sv, lo, of):
    """the better of the store's and this Mac's day start and peak (core guardKeepState)"""
    sv = sv if isinstance(sv, dict) else {}
    mine = {k: lo[k] for k in ("peak", "dayStart") if isinstance(lo, dict) and isinstance(lo.get(k), dict)}
    out, r = R.guardKeepState(sv, mine, of), {}
    for k in ("peak", "dayStart"):
        v = out[k] if k in out else sv.get(k)
        if isinstance(v, dict) and (not of or not v.get("of") or v.get("of") == of): r[k] = v
    return r


# ---------------------------------------------------------------- what server.py calls
GUARD = None
_LOCK = threading.Lock()


def start():
    """server.py runs this in a daemon thread: with no ~/.finder-guard.json it idles and checks for one every 10 s"""
    global GUARD
    with _LOCK:
        if GUARD is None: GUARD = Guard()
    GUARD.run_forever()


def setup(site, token):
    """/guard/setup: check the token with the site → True (saved), False (refused); raises when the site can't be reached"""
    g = GUARD or Guard()
    code, _ = g.http(str(site).rstrip("/") + "/api/journal", {"action": "check", "token": str(token)})
    if code == 401 or code == 403: return False
    if code != 200: raise ApiError("the site answered %s" % code, code)
    g.save_setup({"site": site, "token": token}); g.stopped = False; g.needs_login = False; g.reload = True
    return True


def poke():
    if GUARD: GUARD.poke()


def off():
    g = GUARD or Guard()
    try: os.remove(g.token_file)
    except OSError: pass
    g.stopped = True; g.halt = True


def status():
    if not GUARD: return {"on": False, "needsLogin": False, "lastBeat": None, "watching": {}, "err": None}
    return GUARD.status()
