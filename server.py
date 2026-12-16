#!/usr/bin/env python3
"""Serves Alt Scanner on http://localhost (this Mac only) with the same security headers as the Vercel deploy."""
import http.server, socketserver, sys, os, json, urllib.request, urllib.error, urllib.parse, subprocess, threading, time
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8787
ROOT = os.path.dirname(os.path.abspath(__file__))
import re
sys.path.insert(0, ROOT)
try: import guard                                       # the always-on challenge guard (guard.py, guard_rules.py)
except Exception as e:                                  # a broken guard never takes the app (and its auto-update) down with it
    guard = None; print("challenge guard not loaded:", e, flush=True)
CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data: https://s3-symbol-logo.tradingview.com; "
       "connect-src 'self' https://fapi.binance.com https://api.binance.com https://data-api.binance.vision https://api.bybit.com https://api.bytick.com https://contract.mexc.com https://api.mexc.com https://api.coingecko.com https://api.alternative.me https://api.telegram.org https://api.github.com https://*.vercel.app https://gist.githubusercontent.com https://openapi.ctrader.com wss://fstream.binance.com wss://stream.binance.com:9443 wss://data-stream.binance.vision wss://stream.bybit.com wss://contract.mexc.com wss://live.ctraderapi.com:5036 wss://demo.ctraderapi.com:5036; "
       "manifest-src 'self'; worker-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'none'")
# Relay for Bybit's public market data, used when Bybit refuses requests made directly from a web page.
# Only /v5/market/* paths are forwarded: read-only prices, candles, funding and open interest. No account endpoints.
BYBIT_UPSTREAMS = [u for u in os.environ.get("ALTSCAN_BYBIT_UPSTREAM", "https://api.bybit.com,https://api.bytick.com").split(",") if u]
def relay_bybit(rest):
    last = None
    for up in BYBIT_UPSTREAMS:
        try:
            req = urllib.request.Request(up + rest, headers={"User-Agent": "AltScanner/1.0", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=15) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()
        except Exception as e:
            last = e
    return 502, json.dumps({"retCode": -1, "retMsg": f"relay could not reach Bybit: {last}"}).encode()
# Relay for MEXC's public market data (futures contract API and spot v3), for when MEXC refuses requests from a web page.
# Only read-only market paths are forwarded.
MEXC_UPSTREAMS = {"/proxy/mexc-fut": ("https://contract.mexc.com", "/api/v1/contract/"), "/proxy/mexc-spot": ("https://api.mexc.com", "/api/v3/")}
def relay_mexc(prefix, rest):
    up, allowed = MEXC_UPSTREAMS[prefix]
    if not rest.startswith(allowed) or any(x in rest for x in ("/private", "/account", "/order", "..", "%2e", "%2E")): return 403, b'{"success":false,"message":"not allowed"}'
    try:
        req = urllib.request.Request(up + rest, headers={"User-Agent": "Mozilla/5.0 (TheFinder)", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as r: return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, e.read()
    except Exception as e: return 502, json.dumps({"success": False, "message": f"relay could not reach MEXC: {e}"}).encode()
# Relay for Forex Factory's weekly calendar feed and Nasdaq's earnings calendar (neither allows calls from a web page).
# Cached so the sources are asked at most every few minutes.
CACHE = {}
class SameHostRedirect(urllib.request.HTTPRedirectHandler):     # follow a redirect only on the same site (the bank's own); anything else comes back as the 3xx
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).netloc.lower() != urllib.parse.urlsplit(req.full_url).netloc.lower(): return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)
SAME_HOST = urllib.request.build_opener(SameHostRedirect)
def cached_get(key, url, ttl, headers, opener=None):
    hit = CACHE.get(key)
    if hit and time.time() - hit[0] < ttl: return 200, hit[1]
    try:
        req = urllib.request.Request(url, headers=headers)
        with (opener.open if opener else urllib.request.urlopen)(req, timeout=20) as r:
            body = r.read(); CACHE[key] = (time.time(), body)
            if len(CACHE) > 200: CACHE.pop(next(iter(CACHE)))
            return r.status, body
    except urllib.error.HTTPError as e:
        if hit: return 200, hit[1]
        return e.code, e.read()
    except Exception as e:
        if hit: return 200, hit[1]
        return 502, json.dumps({"error": f"relay could not reach the source: {e}"}).encode()
BROWSER = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Safari/537.36",
           "Accept": "application/json, text/plain, */*", "Accept-Language": "en-US,en;q=0.9"}
def relay_ff():
    return cached_get("ff", "https://nfs.faireconomy.media/ff_calendar_thisweek.json", 600, BROWSER)
def relay_earnings(q):
    import re
    m = re.match(r"^date=(\d{4}-\d{2}-\d{2})$", q or "")
    if not m: return 400, b'{"error":"date=YYYY-MM-DD"}'
    return cached_get("earn" + m.group(1), "https://api.nasdaq.com/api/calendar/earnings?date=" + m.group(1), 6 * 3600,
                      {**BROWSER, "Origin": "https://www.nasdaq.com", "Referer": "https://www.nasdaq.com/"})
# Fundamentals page: US Treasury yield curves, CFTC positioning, FRED series (your own free key, passed through) and news RSS.
UST_TYPES = ("daily_treasury_yield_curve", "daily_treasury_real_yield_curve")
RSS_FEEDS = {"fxstreet": "https://www.fxstreet.com/rss/news", "marketwatch": "https://feeds.content.dowjones.io/public/rss/mw_topstories",
             "investing": "https://www.investing.com/rss/news_25.rss", "coindesk": "https://www.coindesk.com/arc/outboundfeeds/rss/",
             "financialjuice": "https://www.financialjuice.com/feed.ashx?xy=rss"}
RATE_SRC = {   # rates outside the US, no keys (mirrors api/rates.js): BIS policy rates, ECB euro-area curve, Japan's JGB yields
    "bis": "https://stats.bis.org/api/v1/data/WS_CBPOL/D.GB+JP+AU+CA+CH+NZ/all",
    "ecb": "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y+SR_10Y",
    "jgb": "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv",
    "jgb-all": "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv"}
FRED_SERIES = {"DFEDTARU", "ECBDFR", "IRSTCI01GBM156N", "IRSTCI01JPM156N", "IRSTCI01AUM156N", "IRSTCI01CAM156N", "IRSTCI01CHM156N", "IRSTCI01NZM156N",
               "CPIAUCSL", "UNRATE", "T10YIE", "BAMLH0A0HYM2", "VIXCLS", "VXNCLS", "GVZCLS", "OVXCLS", "DTWEXBGS", "WALCL", "WTREGEN", "RRPONTSYD", "DFF",
               # calendar actuals (CAL_ACT in index.html): core CPI, core PCE, PPI, payrolls, hourly earnings, retail sales, claims, GDP, JOLTS
               "CPILFESL", "PCEPILFE", "PPIFIS", "PPIFES", "PAYEMS", "CES0500000003", "RSAFS", "RSFSXMV", "ICSA", "A191RL1Q225SBEA", "JTSJOL"}
# Central bank reads: each bank's own decision list and statements, nothing else (the path must stay on that bank's site).
CB_HOSTS = {"fed": "https://www.federalreserve.gov", "ecb": "https://www.ecb.europa.eu", "boe": "https://www.bankofengland.co.uk",
            "boj": "https://www.boj.or.jp", "rba": "https://www.rba.gov.au", "boc": "https://www.bankofcanada.ca"}
def fred_key():                                    # FRED_API_KEY, or the file ~/.finder-fred-key (one line); read each time so no restart is needed
    k = os.environ.get("FRED_API_KEY", "")
    if not k:
        try:
            with open(os.path.expanduser("~/.finder-fred-key")) as f: k = f.read()
        except OSError: k = ""
    return k.strip()
EIA_SERIES = {"PET.WCESTUS1.W", "PET.WGTSTUS1.W", "PET.WDISTUS1.W", "PET.W_EPC0_SAX_YCUOK_MBBL.W", "NG.NW2_EPG0_SWO_R48_BCF.W"}   # crude (ex SPR), gasoline, distillates, Cushing, gas storage
def eia_key():                                     # EIA_API_KEY, or the file ~/.finder-eia-key (one line); free at eia.gov/opendata
    k = os.environ.get("EIA_API_KEY", "")
    if not k:
        try:
            with open(os.path.expanduser("~/.finder-eia-key")) as f: k = f.read()
        except OSError: k = ""
    return k.strip()
def relay_fund(path, q):
    import re
    if path == "/proxy/eia":                       # EIA weekly oil and gas stocks (the app's pasted key, else this Mac's own)
        from urllib.parse import parse_qs, urlencode
        p = {k: v[0] for k, v in parse_qs(q).items()}
        if p.get("series") not in EIA_SERIES: return 400, b'{"error":"series not allowed"}'
        key = (p.get("api_key") or eia_key()).strip()
        if not re.match(r"^[A-Za-z0-9]{20,64}$", key): return 400, b'{"error":"no api_key: save it in ~/.finder-eia-key or paste a key in the app"}'
        return cached_get("eia" + p["series"] + key[-4:], f"https://api.eia.gov/v2/seriesid/{p['series']}?" + urlencode({"api_key": key, "length": 400}), 1800, BROWSER)
    m = re.match(r"^/proxy/ust/([a-z_]+)/(\d{4})$", path)
    if m and m.group(1) in UST_TYPES:
        t, y = m.group(1), m.group(2)
        return cached_get("ust" + t + y, f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all?type={t}&field_tdr_date_value={y}&page&_format=csv", 3600, {**BROWSER, "Accept": "text/csv,*/*"})
    cot = {"/proxy/cot": "6dca-aqww", "/proxy/cot-tff": "gpe5-46if", "/proxy/cot-dis": "72hh-3qpy"}.get(path)   # legacy, traders in financial futures, disaggregated
    if cot:
        return cached_get(path + q, f"https://publicreporting.cftc.gov/resource/{cot}.json?" + q, 6 * 3600, BROWSER)
    if path == "/proxy/fred/series/observations":
        from urllib.parse import parse_qs, urlencode
        p = {k: v[0] for k, v in parse_qs(q).items()}
        if p.get("series_id") not in FRED_SERIES: return 400, b'{"error_message":"series not allowed"}'
        key = (p.get("api_key") or fred_key()).strip()          # the app's pasted key, else this Mac's own (never sent to the page)
        if not re.match(r"^[a-z0-9]{20,40}$", key, re.I): return 400, b'{"error_message":"no api_key: save it in ~/.finder-fred-key or paste a key in the app"}'
        p.update(api_key=key, file_type="json", sort_order="desc"); p["limit"] = str(min(1000, int(p.get("limit") or 420)))
        return cached_get("fred" + p["series_id"] + key[-4:], "https://api.stlouisfed.org/fred/series/observations?" + urlencode(p), 1800, BROWSER)
    m = re.match(r"^/proxy/rates/([a-z-]+)$", path)
    if m and m.group(1) in RATE_SRC:
        from urllib.parse import parse_qs, urlencode
        src, p = m.group(1), {}
        if src in ("bis", "ecb"):
            since = (parse_qs(q).get("startPeriod") or [""])[0]
            if since and not re.match(r"^\d{4}-\d{2}-\d{2}$", since): return 400, b"startPeriod must be YYYY-MM-DD"
            if since: p["startPeriod"] = since
            p.update({"detail": "dataonly", "format": "csv"} if src == "bis" else {"format": "csvdata"})
        url = RATE_SRC[src] + ("?" + urlencode(p) if p else "")
        return cached_get("rates" + src + urlencode(p), url, 86400 if src == "jgb-all" else 3 * 3600, {**BROWSER, "Accept": "text/csv, application/vnd.sdmx.data+csv;version=1.0.0, */*"})
    m = re.match(r"^/proxy/rss/([a-z]+)$", path)
    if m and m.group(1) in RSS_FEEDS:
        return cached_get("rss" + m.group(1), RSS_FEEDS[m.group(1)], 60, {**BROWSER, "Accept": "application/rss+xml,application/xml,text/xml,*/*"})
    if path == "/proxy/cbpage":                                   # ?bank=<key>&p=<path on that bank's site>
        from urllib.parse import parse_qs
        qq = parse_qs(q or ""); bank, rel = (qq.get("bank") or [""])[0], (qq.get("p") or [""])[0]
        if bank not in CB_HOSTS or not re.match(r"^[A-Za-z0-9_.~-][A-Za-z0-9/_.~-]*$", rel) or ".." in rel or "//" in rel: return 400, b'{"error":"not allowed"}'
        return cached_get("cb" + bank + rel, CB_HOSTS[bank] + "/" + rel, 30, {**BROWSER, "Accept": "text/html,application/xhtml+xml,application/xml,*/*"}, SAME_HOST)
    return 404, b'{"error":"unknown source"}'
class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".webmanifest": "application/manifest+json", ".js": "text/javascript"}
    def __init__(self, *a, **k): super().__init__(*a, directory=ROOT, **k)
    def end_headers(self):
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        if self.path.split("?")[0] in ("/", "/index.html", "/sw.js", "/manifest.webmanifest"): self.send_header("Cache-Control", "no-cache")
        if self.path.startswith("/version.json"): self.send_header("Cache-Control", "no-store")
        super().end_headers()
    def local_only(self):
        origin = self.headers.get("Origin", "")
        if origin and not origin.startswith(("http://localhost:", "http://127.0.0.1:")):
            self.send_response(403); self.end_headers(); return False
        return True
    def guard_reply(self, code, obj=None):
        body = json.dumps(obj).encode() if obj is not None else b""
        self.send_response(code)
        if obj is not None: self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store"); self.send_header("Content-Length", str(len(body))); self.end_headers()
        if body: self.wfile.write(body)
    def guard_post(self, path):
        # The always-on challenge guard (guard.py): pages served by this Mac app only. Setup saves the site and the
        # session token in ~/.finder-guard.json (mode 600); nothing here ever answers with a token or a cTrader value.
        if not self.local_only(): return
        if guard is None: return self.guard_reply(503, {"error": "The always-on guard didn't load on this Mac."})
        if path == "/guard/poke": guard.poke(); return self.guard_reply(204)
        if path == "/guard/off": guard.off(); return self.guard_reply(204)
        try:
            n = min(int(self.headers.get("Content-Length", "0") or 0), 8192)
            p = json.loads(self.rfile.read(n) or b"{}"); site, token = str(p.get("site") or ""), str(p.get("token") or "")
            if not re.match(r"^(https://[A-Za-z0-9.-]+(:\d+)?|http://(localhost|127\.0\.0\.1):\d+)/?$", site) or not 20 <= len(token) <= 4096: raise ValueError("bad")
        except Exception: return self.guard_reply(400, {"error": "Send the site address and your session."})
        try: good = guard.setup(site, token)
        except Exception: return self.guard_reply(502, {"error": "Couldn't reach The Finder's site from this Mac."})
        return self.guard_reply(200, {"ok": True}) if good else self.guard_reply(401, {"error": "Log in again."})
    def do_GET(self):
        if self.path.split("?")[0] == "/guard/status":
            if not self.local_only(): return
            if guard is None: return self.guard_reply(503, {"error": "The always-on guard didn't load on this Mac."})
            return self.guard_reply(200, guard.status())
        if self.path.startswith("/proxy/mexc-priv/"): return self.relay_mexc_private("GET")
        if self.path.startswith("/proxy/bybit/"):
            rest = self.path[len("/proxy/bybit"):]
            if not rest.startswith("/v5/market/"):
                self.send_response(403); self.end_headers(); return
            code, body = relay_bybit(rest)
            self.send_response(code)
            self.send_header("Content-Type", "application/json"); self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
            return
        path, _, query = self.path.partition("?")
        if path.startswith(("/proxy/ust/", "/proxy/cot", "/proxy/fred/", "/proxy/rss/", "/proxy/rates/", "/proxy/eia")) or path == "/proxy/cbpage":
            code, body = relay_fund(path, query)
            ctype = "text/csv" if path.startswith(("/proxy/ust/", "/proxy/rates/")) else "application/xml" if path.startswith("/proxy/rss/") else "text/plain; charset=utf-8" if path == "/proxy/cbpage" else "application/json"
            self.send_response(code)
            self.send_header("Content-Type", ctype); self.send_header("Cache-Control", "no-store")
            if path == "/proxy/cbpage": self.send_header("Content-Security-Policy", "sandbox; default-src 'none'"); self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
            return
        if path in ("/proxy/ff", "/proxy/earnings"):
            code, body = relay_ff() if path == "/proxy/ff" else relay_earnings(query)
            self.send_response(code)
            self.send_header("Content-Type", "application/json"); self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
            return
        for prefix in MEXC_UPSTREAMS:
            if self.path.startswith(prefix + "/"):
                code, body = relay_mexc(prefix, self.path[len(prefix):])
                self.send_response(code)
                self.send_header("Content-Type", "application/json"); self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
                return
        return super().do_GET()
    def relay_mexc_private(self, method):
        # MEXC futures trading for the Trade page. The browser signs every request itself (the secret never leaves it);
        # this only forwards the signed request, because MEXC doesn't accept these headers from a web page.
        rest = self.path[len("/proxy/mexc-priv"):]
        if not rest.startswith("/api/v1/private/") or ".." in rest or "%2e" in rest.lower():
            self.send_response(403); self.end_headers(); return
        origin = self.headers.get("Origin", "")
        if origin and not origin.startswith(("http://localhost:", "http://127.0.0.1:")):
            self.send_response(403); self.end_headers(); return
        hdr = {"User-Agent": "TheFinder/1.0", "Accept": "application/json", "Content-Type": "application/json"}
        for k in ("ApiKey", "Request-Time", "Signature", "Recv-Window"):
            if self.headers.get(k): hdr[k] = self.headers.get(k)
        body = None
        if method == "POST": body = self.rfile.read(min(int(self.headers.get("Content-Length", "0") or 0), 65536))
        try:
            req = urllib.request.Request("https://contract.mexc.com" + rest, data=body, headers=hdr, method=method)
            try:
                with urllib.request.urlopen(req, timeout=20) as r: code, out = r.status, r.read()
            except urllib.error.HTTPError as e: code, out = e.code, e.read()
        except Exception:
            code, out = 502, json.dumps({"success": False, "code": 502, "message": "couldn't reach MEXC"}).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json"); self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
    def do_POST(self):
        if self.path.startswith("/proxy/mexc-priv/"): return self.relay_mexc_private("POST")
        if self.path.split("?")[0] in ("/guard/setup", "/guard/poke", "/guard/off"): return self.guard_post(self.path.split("?")[0])
        # cTrader sign-in: swap the one-minute sign-in code (or a refresh token) for tokens. Only for pages served
        # by this Mac app; the request goes straight to openapi.ctrader.com and nothing is logged or stored here.
        if self.path.split("?")[0] != "/api/ct-token":
            self.send_response(404); self.end_headers(); return
        origin = self.headers.get("Origin", "")
        if origin and not origin.startswith(("http://localhost:", "http://127.0.0.1:")):
            self.send_response(403); self.end_headers(); return
        try:
            n = min(int(self.headers.get("Content-Length", "0") or 0), 8192)
            p = json.loads(self.rfile.read(n) or b"{}")
            keep = ("grant_type", "code", "redirect_uri", "client_id", "client_secret", "refresh_token")
            q = {k: str(p[k]) for k in keep if p.get(k)}
            if q.get("grant_type") not in ("authorization_code", "refresh_token"): raise ValueError("grant_type")
            from urllib.parse import urlencode
            req = urllib.request.Request("https://openapi.ctrader.com/apps/token?" + urlencode(q), headers={"Accept": "application/json", "User-Agent": "TheFinder/1.0"})
            try:
                with urllib.request.urlopen(req, timeout=20) as r: code, body = r.status, r.read()
            except urllib.error.HTTPError as e: code, body = e.code, e.read()
            except Exception: code, body = 502, json.dumps({"errorCode": "UNREACHABLE", "description": "couldn't reach cTrader's sign-in service"}).encode()
        except Exception:
            code, body = 400, json.dumps({"errorCode": "BAD_REQUEST", "description": "the sign-in request was incomplete"}).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json"); self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass

# Auto-update: when this folder is a Git clone, pull new versions every 2 minutes.
# Files are served fresh from disk, so the app sees an update on its next check; if this server
# file itself changed, the server restarts in place to run the new code.
UPDATE_EVERY = int(os.environ.get("ALTSCAN_UPDATE_INTERVAL", "120"))
def _git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=60).stdout.strip()
def auto_update_loop():
    if not os.path.isdir(os.path.join(ROOT, ".git")): return
    while True:
        time.sleep(UPDATE_EVERY)
        try:
            old = _git("rev-parse", "HEAD")
            if subprocess.run(["git", "fetch", "--quiet", "origin"], cwd=ROOT, timeout=60).returncode != 0: continue
            _git("reset", "--hard", "--quiet", "@{upstream}")
            new = _git("rev-parse", "HEAD")
            if old and new and old != new:
                print(time.strftime("%F %T"), "updated", new[:7], flush=True)
                if {"server.py", "guard.py", "guard_rules.py"} & set(_git("diff", "--name-only", old, new).split()):
                    os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)] + sys.argv[1:])
        except Exception as e:
            print(time.strftime("%F %T"), "update check failed:", e, flush=True)

class Server(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True; daemon_threads = True
if __name__ == "__main__":
    threading.Thread(target=auto_update_loop, daemon=True).start()
    if guard: threading.Thread(target=guard.start, daemon=True).start()          # the always-on challenge guard (idles until set up from The Finder)
    with Server(("127.0.0.1", PORT), Handler) as s:       # 127.0.0.1 only: nothing outside this Mac can reach it
        s.serve_forever()
