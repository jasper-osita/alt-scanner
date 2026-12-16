"""The challenge guard's rule math for the Mac guard: a line-for-line port of the guard functions in index.html's
<script id="core"> (guardDayKey … guardNewsHold). tests/guard_cases.json pins both: tests/guard_test.mjs runs the cases on core,
tests/guard_py_test.py on this file. Change one, change the other. Standard library only. Times are ms since 1970 (UTC), like JS.
Best day and short trades are not here: the Mac guard doesn't gate orders, The Finder does."""
import calendar, math, re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

GD_DAY = 86400000
_UNDEF = object()


def _plus(v):
    """JS unary plus: null → 0, undefined → NaN, booleans → 1/0, strings parsed, numbers as they are."""
    if v is _UNDEF: return math.nan
    if v is None: return 0
    if isinstance(v, bool): return 1 if v else 0
    if isinstance(v, (int, float)): return v
    try:
        s = str(v).strip(); return 0 if s == "" else float(s)
    except ValueError: return math.nan


def _n(v):
    """+v || 0"""
    x = _plus(v); return 0 if (x != x or x == 0) else x


def _g(d, k):
    """d.k as JS reads it: a missing key is undefined, d itself may be null."""
    return d.get(k, _UNDEF) if isinstance(d, dict) else _UNDEF


def _num(v):
    """gdNum: a real, finite number (not a boolean)"""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _iso(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%d")


def _utc(y, mo, d, h=0, mi=0, s=0):
    """Date.UTC (months 1-based here); days past the month's end roll over as in JS"""
    return (calendar.timegm((y, mo, 1, h, mi, s)) + (d - 1) * 86400) * 1000


def _parts(ms, tz):
    t = datetime.fromtimestamp(math.floor(ms / 1000), ZoneInfo(tz))
    return {"y": t.year, "mo": t.month, "d": t.day, "h": t.hour, "mi": t.minute, "s": t.second}


def _off(ms, tz):
    p = _parts(ms, tz)
    return _utc(p["y"], p["mo"], p["d"], p["h"], p["mi"], p["s"]) - math.floor(ms / 1000) * 1000


def _wall(y, mo, d, h, mi, tz):
    """a wall-clock time in tz → ms (DST-correct), as gdWall"""
    g = _utc(y, mo, d, h, mi); o1 = _off(g, tz); t = g - o1; o2 = _off(t, tz)
    return t if o2 == o1 else g - o2


def _ymd(ms):
    t = datetime.fromtimestamp(ms / 1000, timezone.utc); return t.year, t.month, t.day


def _reset(ch):
    D = ch.get("daily") or {}
    parts = [_plus(x) for x in str(D.get("reset") or "17:00").split(":")]
    h = parts[0] if parts and parts[0] == parts[0] else 0
    m = parts[1] if len(parts) > 1 and parts[1] == parts[1] else 0
    return {"h": int(h or 0), "m": int(m or 0), "tz": D.get("tz") or "America/New_York"}


def guardDayKey(ch, now):
    """the firm's day: a reset in the afternoon or evening names the day it runs into (17:00 New York = the broker's midnight)"""
    r = _reset(ch); p = _parts(now, r["tz"]); after = p["h"] * 60 + p["mi"] >= r["h"] * 60 + r["m"]; d = _utc(p["y"], p["mo"], p["d"])
    if r["h"] >= 12: return _iso(d + GD_DAY if after else d)
    return _iso(d if after else d - GD_DAY)


def gdDayStartAt(ch, now):
    """the last reset at or before now"""
    r = _reset(ch); p = _parts(now, r["tz"]); t = _wall(p["y"], p["mo"], p["d"], r["h"], r["m"], r["tz"])
    if t > now:
        y, mo, d = _ymd(_utc(p["y"], p["mo"], p["d"]) - GD_DAY); t = _wall(y, mo, d, r["h"], r["m"], r["tz"])
    return t


def guardDayEnd(ch, now):
    """the next reset after now"""
    r = _reset(ch); p = _parts(now, r["tz"]); t = _wall(p["y"], p["mo"], p["d"], r["h"], r["m"], r["tz"])
    if t <= now:
        y, mo, d = _ymd(_utc(p["y"], p["mo"], p["d"]) + GD_DAY); t = _wall(y, mo, d, r["h"], r["m"], r["tz"])
    return t


def guardFloors(ch, st, acct=None):
    """{daily, max, dailyAmt}: the lines equity must stay above"""
    s = _n(_g(ch, "start")); D = ch.get("daily") or {}; M = ch.get("max") or {}
    ds = (st or {}).get("dayStart") or {}; pk = (st or {}).get("peak") or {}
    b = ds["balance"] if _num(ds.get("balance")) else s
    e = ds["equity"] if _num(ds.get("equity")) else b
    base = e if D.get("basis") == "equity" else max(b, e) if D.get("basis") == "higher" else b
    dailyAmt = D["amount"] if _num(D.get("amount")) else _n(_g(D, "pct")) / 100 * (base if D.get("pctOf") == "dayStart" else s)
    t = M.get("type")
    top = max(s, _n(_g(pk, "eodBal"))) if t == "trailEod" else max(s, _n(_g(pk, "bal"))) if t == "trailBalance" else max(s, _n(_g(pk, "eq"))) if t == "trailLive" else s
    mx = top - _n(_g(M, "amount"))
    if M.get("lockAtStart"): mx = min(mx, s)
    return {"daily": base - dailyAmt, "max": mx, "dailyAmt": dailyAmt}


def guardDayStart(ch, st, acct, deals, now):
    """the first read of a new firm day: what the day started with"""
    at = gdDayStartAt(ch, now)
    since = 0
    for x in deals or []:
        if _plus(_g(x, "closeAt")) >= at: since += _n(_g(x, "net"))
    balance = acct["bal"] - since; seen = now - at <= 60000
    return {"key": guardDayKey(ch, now), "at": at, "balance": balance, "equity": acct.get("eq") if seen else balance, "approx": not seen}


def guardPeak(ch, st, acct, now):
    """the highs the trailing limits follow; eodBal moves only when a new day starts"""
    s = _n(_g(ch, "start")); p = (st or {}).get("peak") or {}; ds = (st or {}).get("dayStart")
    return {"eodBal": max(s, _n(_g(p, "eodBal")), ds["balance"] if ds and _num(ds.get("balance")) else 0),
            "bal": max(s, _n(_g(p, "bal")), acct["bal"] if _num(acct.get("bal")) else 0),
            "eq": max(s, _n(_g(p, "eq")), acct["eq"] if _num(acct.get("eq")) else 0)}


def _clamp(v):
    return max(0, min(100, v))


def guardRead(ch, st, acct, now):
    """where the account stands against each line"""
    f = guardFloors(ch, st, acct); eq = acct.get("eq"); s = _n(_g(ch, "start")); M = ch.get("max") or {}
    target = ch.get("target")
    targetAt = None if target is None else s + target + _n(_g(ch, "targetCushion"))
    fresh = bool(acct.get("fresh")) and _num(acct.get("bal")) and _num(eq)
    mamt = _plus(_g(M, "amount"))
    return {"eq": eq, "bal": acct.get("bal"), "floors": f, "targetAt": targetAt, "fresh": fresh,
            "dist": {"target": None if targetAt is None else targetAt - eq, "daily": eq - f["daily"], "max": eq - f["max"]},
            "pct": {"target": _clamp((eq - s) / target * 100) if target else None,
                    "daily": _clamp((f["daily"] + f["dailyAmt"] - eq) / f["dailyAmt"] * 100) if f["dailyAmt"] > 0 else 0,
                    "max": _clamp((f["max"] + mamt - eq) / mamt * 100) if mamt > 0 else 0}}


def guardJudge(ch, st, read, mem, now):
    """what to do with this read: the target on the first fresh read, a loss on two in a row ≤ 1 s apart"""
    m = {"warned": {}, **(mem or {})}
    if not read or not read.get("fresh"): return {"act": None, "mem": m}
    if st and st.get("blocked"): return {"act": None, "mem": m}
    if read.get("targetAt") is not None and read["eq"] >= read["targetAt"]: return {"act": "target", "mem": {**m, "lossAt": None, "lossWhich": None}}
    buf = _n(_g(ch, "lossBuffer")); fl = read["floors"]
    which = "max" if read["eq"] <= fl["max"] + buf else "daily" if read["eq"] <= fl["daily"] + buf else None
    if which:
        if m.get("lossAt") is not None and m.get("lossWhich") == which and now - m["lossAt"] <= 1000:
            return {"act": which, "mem": {**m, "lossAt": None, "lossWhich": None}}
        return {"act": None, "mem": {**m, "lossAt": now, "lossWhich": which}}
    key = guardDayKey(ch, now)
    warned = {k: v for k, v in (m.get("warned") or {}).items() if k.startswith(key + ":")}
    warn_at = _n(_g(ch, "warnAt")) or 80
    pct = read.get("pct") or {}
    for w in ("max", "daily"):
        v = pct.get(w)
        if pct and _num(v) and v >= warn_at and not warned.get(key + ":" + w):
            return {"act": "warn", "which": w, "mem": {**m, "lossAt": None, "lossWhich": None, "warned": {**warned, key + ":" + w: 1}}}
    return {"act": None, "mem": {**m, "lossAt": None, "lossWhich": None, "warned": warned}}


def guardLivePnl(pos, snap, tick):
    """the broker's last P&L moved by the tick: k = account money per price unit (snap.k when known), fees kept"""
    if not pos or not snap or not tick: return None
    s = 1 if _plus(_g(pos, "side")) == 1 else -1
    close = _plus(_g(tick, "bid")) if s > 0 else _plus(_g(tick, "ask"))
    px = _plus(_g(snap, "px")); entry = _plus(_g(pos, "entry")); units = _plus(_g(pos, "units"))
    mv = (px - entry) * units * s
    if not _num(close) or not _num(px): return None
    k_known = _plus(_g(snap, "k"))
    if k_known > 0: k = k_known
    elif abs(px - entry) < 1e-9 or not mv or mv != mv: return None
    else: k = _plus(_g(snap, "gross")) / mv
    return _plus(_g(snap, "net")) + k * (close - px) * units * s   # anchored on the price the figure was read at


def guardKeepState(cur, f, of):
    """a write of day start / peak against what's stored: peaks only rise, an exact day start beats an estimate, the first one stays, another account's figures are dropped"""
    o = lambda v: isinstance(v, dict)
    out = dict(f or {}); c = cur if o(cur) else {}
    for k in ("peak", "dayStart"):
        if k not in out or not o(out[k]): continue
        v, was = out[k], c.get(k)
        if of and v.get("of") and v.get("of") != of: out.pop(k); continue
        if not o(was) or (of and was.get("of") and was.get("of") != of) or (v.get("of") and was.get("of") and v.get("of") != was.get("of")): continue
        if k == "peak":
            out[k] = {**v, **{x: max(_n(_g(was, x)), _n(_g(v, x))) for x in ("eodBal", "bal", "eq")}}
        else:
            wk, vk = _js_str(was.get("key")), _js_str(v.get("key"))
            if wk > vk or (wk == vk and not (was.get("approx") and not v.get("approx"))): out[k] = was
    return out


def gdExtra(ch, kind):
    for x in (ch or {}).get("extras") or []:
        if x.get("kind") == kind: return x
    return None


def guardDays(ch, deals, now):
    """trading days (a trade opened and closed the same firm day), profitable days, days since the last trade"""
    done, net, lastAt = set(), {}, None
    for d in deals or []:
        ko = guardDayKey(ch, _plus(_g(d, "openAt"))); kc = guardDayKey(ch, _plus(_g(d, "closeAt")))
        if ko == kc: done.add(kc)
        net[kc] = net.get(kc, 0) + _n(_g(d, "net"))
        if lastAt is None or _plus(_g(d, "closeAt")) > lastAt: lastAt = _plus(_g(d, "closeAt"))
    s = _n(_g(ch, "start"))
    profitDays = len([v for v in net.values() if v >= 0.005 * s and v > 0])
    since = (_n(_g(ch, "startedAt")) or now) if lastAt is None else lastAt
    return {"done": len(done), "need": max(0, _n(_g(ch, "minDays")) - len(done)), "profitDays": profitDays, "lastAt": lastAt, "idleDays": math.floor((now - since) / GD_DAY)}


def guardEarly(ch, st, acct, positions, now):
    """early-target mode: what must close (too big, held 5 min, the day ending, equity back at the target line)"""
    e = st and st.get("blocked") and st["blocked"].get("early")
    if not e or guardDayKey(ch, now) < e.get("from", ""): return []
    ps = positions or []
    if ch.get("target") is not None and _num((acct or {}).get("eq")) and acct["eq"] <= ch["start"] + ch["target"]:
        return [{"positionId": p.get("positionId"), "why": "fellBack"} for p in ps]
    E = ch.get("early") or {"lots": 0.01, "holdSec": 300}
    lots_max = _plus(_g(E, "lots")); hold = _plus(_g(E, "holdSec"))
    left = guardDayEnd(ch, now) - now; out = []
    for p in ps:
        why = "size" if _plus(_g(p, "lots")) > lots_max + 1e-9 else "held" if now - _plus(_g(p, "openAt")) >= hold * 1000 else "dayEnd" if left < 120000 else None
        if why: out.append({"positionId": p.get("positionId"), "why": why})
    return out


def _js_str(v):
    if isinstance(v, bool): return "true" if v else "false"
    if isinstance(v, float) and v.is_integer(): return str(int(v))
    return "undefined" if v is _UNDEF else "null" if v is None else str(v)


def guardRiskChain(ch, positions, pnlById):
    """max risk per market: losing trades on one market and side, each opened within 10 min of the last, added up"""
    x = gdExtra(ch, "maxRiskPerMarket")
    if not x: return []
    s = _n(_g(ch, "start")); limit = _n(_g(x, "value")) / 100 * s; at = limit - 0.001 * s; by = {}; out = []
    for p in positions or []:
        v = _plus((pnlById or {}).get(_js_str(p.get("positionId")), _UNDEF))
        if v == v and v < 0: by.setdefault(_js_str(_g(p, "sym")) + "|" + _js_str(_g(p, "side")), []).append({**p, "v": v})
    for g in by.values():
        g.sort(key=lambda q: _plus(_g(q, "openAt")))
        cur = None
        for p in g:
            oa = _plus(_g(p, "openAt"))
            if not cur or oa - cur["last"] > 600000:
                cur = {"sym": p.get("sym"), "side": p.get("side"), "ids": [], "loss": 0, "last": oa}; out.append(cur)
            cur["ids"].append(p.get("positionId")); cur["loss"] -= p["v"]; cur["last"] = oa
    return [{"sym": c["sym"], "side": c["side"], "loss": c["loss"], "limit": limit, "close": c["ids"] if c["loss"] >= at else []} for c in out]


GD_IDX_CCY = {"US30": "USD", "US500": "USD", "NAS100": "USD", "US2000": "USD", "USTEC": "USD", "SPX500": "USD", "GER40": "EUR", "DE40": "EUR", "EU50": "EUR",
              "FRA40": "EUR", "UK100": "GBP", "JP225": "JPY", "AUS200": "AUD", "HK50": "HKD"}


def gdSymCcys(sym):
    """the currencies a market answers to (forex: both legs; metals and US indices: the dollar)"""
    k = re.sub(r"[^A-Z0-9]", "", re.sub(r"^(CT|MX):", "", str(sym or "").upper()))
    if k in GD_IDX_CCY: return [GD_IDX_CCY[k]]
    if re.fullmatch(r"[A-Z]{6}", k):
        if re.match(r"^X(AU|AG|PT|PD)", k): return list(dict.fromkeys(["USD", k[3:]]))
        return [k[:3], k[3:]]
    return ["USD"]


def guardNewsHold(ch, now, sym, why, windows):
    """a firm that bans closing around news: hold the guard's own soft closes; loss limits never wait"""
    x = gdExtra(ch, "newsBan")
    if not x or not x.get("value") or not isinstance(x["value"], dict) or not x["value"].get("closeBanned") or why not in ("target", "friday", "early"): return False
    cs = gdSymCcys(sym)
    return any(now >= _plus(_g(w, "from")) and now < _plus(_g(w, "to")) and any(c in cs for c in (w.get("ccys") or [])) for w in windows or [])
