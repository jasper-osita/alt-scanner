// Core helpers for "forex, metals, indices and bonds from cTrader only": new markets, the estimated bond yield, the old-symbol map.
// Prints "ok <name>" or "FAIL <name>: why". Run: node tests/ctonly_test.mjs
import fs from "node:fs"; import vm from "node:vm"; import path from "node:path"; import { fileURLToPath } from "node:url";
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const html = fs.readFileSync(path.join(ROOT, "index.html"), "utf8"), a = html.indexOf('<script id="core">');
const src = html.slice(a + '<script id="core">'.length, html.indexOf("</script>", a));
const ctx = { console, URL, Intl, Date, Math, JSON, Promise, setTimeout, clearTimeout, fetch: () => Promise.reject(new Error("offline")),
  localStorage: { getItem: () => null, setItem() {}, removeItem() {} }, document: { querySelectorAll: () => [] }, navigator: {}, location: { hostname: "test" } };
ctx.window = ctx; vm.createContext(ctx);
let F = {}, bad = 0;
try { vm.runInContext(src + "\n;this.__F = { CT_CFD, BOND_TENOR, bondDur, bondEstYield, bondPairs, ctOnlyName, ctOnlyMap };", ctx); F = ctx.__F; }
catch (e) { console.log("FAIL LOAD:", e.message); }
const check = (name, ok, why = "") => { if (ok) console.log("ok " + name); else { bad++; console.log("FAIL " + name + ": " + why); } };
const T = (name, fn) => { try { fn(); } catch (e) { check(name, false, e.message); } };
const near = (x, y, e = 1e-6) => typeof x === "number" && Math.abs(x - y) <= e;
const row = n => (F.CT_CFD || []).find(r => r[0] === n);

T("CFD_BONDS", () => {
  const names = ["US 2Y T-Note", "US 5Y T-Note", "US 10Y T-Note", "US 30Y T-Bond", "Euro Bund", "UK Gilt"];
  const rows = names.map(row);
  check("CFD_BONDS", rows.every(r => r && r[3] === "Bonds") && row("US 10Y T-Note")[1].includes("UST10Y"), JSON.stringify(rows.map(r => r && r[3])));
});
T("CFD_VIX", () => { const r = row("Volatility (VIX)"); check("CFD_VIX", r && r[1].includes("VIX") && r[3] === "Indices" && r[2] === "TVC:VIX", JSON.stringify(r)); });
T("TENOR", () => check("TENOR", F.BOND_TENOR["US 10Y T-Note"] === "10yr" && F.BOND_TENOR["US 30Y T-Bond"] === "30yr" && !F.BOND_TENOR["Euro Bund"], JSON.stringify(F.BOND_TENOR)));
T("DUR_FIT", () => {
  const pairs = []; for (let i = 0; i < 30; i++) { const dy = ((i * 37) % 11 - 5) / 100 || 0.013; pairs.push({ dp: -6.3 * dy + ((i % 3) - 1) * 0.001, dy }); }
  const d = F.bondDur(pairs, "10yr"); check("DUR_FIT", near(d, 6.3, 0.1), String(d));
});
T("DUR_FEW", () => { const pairs = Array.from({ length: 10 }, (_, i) => ({ dp: -2 * (i + 1) / 100, dy: (i + 1) / 100 })); check("DUR_FEW", F.bondDur(pairs, "10yr") === 6.3 && F.bondDur([], "2yr") === 1.9 && F.bondDur([], "5yr") === 4.3 && F.bondDur([], "30yr") === 11.5, String(F.bondDur(pairs, "10yr"))); });
T("DUR_SILLY", () => { const pairs = Array.from({ length: 25 }, (_, i) => ({ dp: -45 * ((i % 5) + 1) / 100, dy: ((i % 5) + 1) / 100 })); check("DUR_SILLY", F.bondDur(pairs, "10yr") === 6.3, String(F.bondDur(pairs, "10yr"))); });
T("EST", () => { const v = F.bondEstYield(110.5, 110, 4.2, 6.3); check("EST", near(v, 4.2 - 0.5 / (110 * 6.3) * 100), String(v)); });
T("EST_NULL", () => check("EST_NULL", F.bondEstYield(110, null, 4.2, 6.3) === null && F.bondEstYield(110, 110, NaN, 6.3) === null && F.bondEstYield(undefined, 110, 4.2, 6.3) === null && F.bondEstYield(110, 0, 4.2, 6.3) === null));
T("PAIRS_DATES", () => {
  const closes = [["2026-12-01", 110], ["2026-12-02", 110.5], ["2026-12-03", 110.2], ["2026-12-04", 111]];
  const ust = [{ t: Date.UTC(2026, 11, 4), v: { "10yr": 4.1 } }, { t: Date.UTC(2026, 11, 2), v: { "10yr": 4.2 } }, { t: Date.UTC(2026, 11, 1), v: { "10yr": 4.25 } }];
  const p = F.bondPairs(closes, ust, "10yr");
  // matching dates: 12-01, 12-02, 12-04 → consecutive matched pairs (01→02) and (02→04)
  check("PAIRS_DATES", p.length === 2 && near(p[0].dp, (110.5 / 110 - 1) * 100) && near(p[0].dy, -0.05) && near(p[1].dp, (111 / 110.5 - 1) * 100) && near(p[1].dy, -0.1), JSON.stringify(p));
});
T("NAME_MAP", () => {
  const want = { XAUUSDT: "Gold", "MX:XAU_USDT": "Gold", QQQUSDT: "Nasdaq 100", SPYUSDT: "S&P 500", CLUSDT: "WTI Crude Oil", UVXYUSDT: "Volatility (VIX)",
    "MX:EUR_USDT": "EUR/USD", "MX:JPY_USDT": "USD/JPY", "MX:SILVER_USDT": "Silver", IWMUSDT: "Russell 2000", BTCUSDT: null };
  const got = Object.fromEntries(Object.keys(want).map(k => [k, F.ctOnlyName(k)]));
  check("NAME_MAP", Object.keys(want).every(k => got[k] === want[k]), JSON.stringify(got));
});
const LIST = [{ name: "Gold", x: { symbolName: "XAUUSD" } }, { name: "Nasdaq 100", x: { symbolName: "NAS100" } }, { name: "EUR/USD", x: { symbolName: "EURUSD" } }];
T("MAP_OK", () => check("MAP_OK", F.ctOnlyMap("XAUUSDT", LIST) === "CT:XAUUSD" && F.ctOnlyMap("MX:NAS100_USDT", LIST) === "CT:NAS100" && F.ctOnlyMap("MX:EUR_USDT", LIST) === "CT:EURUSD"));
T("MAP_MISSING", () => check("MAP_MISSING", F.ctOnlyMap("MX:KOSPI_USDT", LIST) === null && F.ctOnlyMap("SMHUSDT", LIST) === null && F.ctOnlyMap("MX:AAPLSTOCK_USDT", LIST) === null));
T("MAP_CRYPTO", () => check("MAP_CRYPTO", F.ctOnlyMap("ETHUSDT", LIST) === undefined && F.ctOnlyMap("CT:XAUUSD", LIST) === undefined && F.ctOnlyMap("BTC_USDT", LIST) === undefined && F.ctOnlyMap("DIAUSDT", LIST) === undefined));   // DIA is a crypto coin, not the Dow ETF
if (bad) process.exitCode = 1;
