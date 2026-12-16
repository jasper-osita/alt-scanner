// The challenge guard's core: firm presets (guard plan Task 2) and the rule math with the shared case file (Task 3).
// Loads <script id="core"> from index.html the way cloud/watch.mjs does. Prints "ok <name>" / "FAIL <name>: why"; exit 1 on any FAIL.
import fs from "node:fs"; import vm from "node:vm"; import path from "node:path"; import { fileURLToPath } from "node:url";
const here = path.dirname(fileURLToPath(import.meta.url)), ROOT = path.resolve(here, "..");
const html = fs.readFileSync(path.join(ROOT, "index.html"), "utf8"), a = html.indexOf('<script id="core">');
const src = html.slice(a + '<script id="core">'.length, html.indexOf("</script>", a));
const ctx = { console, URL, Intl, Date, Math, JSON, Promise, setTimeout, clearTimeout, localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  document: { querySelectorAll: () => [] }, navigator: {}, location: { hostname: "test" } };
ctx.window = ctx; vm.createContext(ctx);
vm.runInContext(src + "\n;this.__get = n => eval(n);", ctx);
const G = n => { try { return ctx.__get(n); } catch (e) { return undefined; } };
const need = n => { const f = G(n); if (f === undefined) throw new Error(`${n} is not defined`); return f; };

let fails = 0;
const ok = n => console.log("ok " + n), bad = (n, why) => { fails++; console.log(`FAIL ${n}: ${why}`); };
const expect = (c, why) => { if (!c) throw new Error(why); };
const T = [], t = (name, fn) => T.push([name, fn]);
const J = x => JSON.stringify(x);

/* ---- Task 2: firm presets ---- */
const mk = (firm, prog, phase, o = {}) => need("guardFromPreset")(firm, prog, phase, { start: 100000, acctId: 4242, acctLogin: "1234567", ...o });
const kinds = ch => (ch.extras || []).map(x => x.kind);
const ex = (ch, k) => (ch.extras || []).find(x => x.kind === k);
t("PRESET_ORDER", () => { const P = need("GUARD_PRESETS"); expect(P[0].id === "alpha" && P[P.length - 1].id === "blank", J(P.map(p => p.id))); });
t("ALPHA_PRO8_P1", () => {
  const c = mk("alpha", "pro8", 1);
  expect(c.target === 8000, "target " + c.target);
  expect(c.daily.pct === 4 && c.daily.pctOf === "dayStart" && c.daily.basis === "balance" && c.daily.reset === "17:00" && c.daily.tz === "America/New_York", "daily " + J(c.daily));
  expect(c.max.amount === 8000 && c.max.type === "static", "max " + J(c.max));
  expect(c.targetCushion === 20 && c.lossBuffer === 50 && c.minDays === 3 && c.warnAt === 80 && c.confirmed === false && c.on === false, J(c));
  expect(c.early.lots === 0.01 && c.early.holdSec === 300 && c.onHit.cancelPending && c.onHit.block && c.acctId === 4242 && c.venue === "ct" && c.startedAt > 0, "defaults " + J(c));
});
t("ALPHA_PRO8_P2", () => { const c = mk("alpha", "pro8", 2); expect(c.target === 5000, "target " + c.target); });
t("ALPHA_PRO6", () => { const c = mk("alpha", "pro6", 1); expect(c.daily.basis === "higher" && c.daily.pct === 3 && c.target === 6000, J(c.daily)); });
t("ALPHA_ONE10", () => { const c = mk("alpha", "one10", 1); expect(c.max.type === "trailBalance" && c.max.lockAtStart === true && c.max.amount === 6000 && c.minDays === 1, J(c.max) + " " + c.minDays); });
t("ALPHA_ONE6_FUNDED_DAILY", () => { const c = mk("alpha", "one6", "funded"); expect(c.daily.pct === 4 && mk("alpha", "one6", 1).daily.pct === 3, J(c.daily)); });
t("ALPHA_FUNDED_ONDEMAND", () => {
  const c = mk("alpha", "pro8", "funded", { payout: "onDemand" });
  expect(c.target === null, "target " + c.target);
  expect(ex(c, "bestDay") && ex(c, "bestDay").value === 40, "bestDay " + J(c.extras));
  const n = ex(c, "newsBan"); expect(n && n.value.mins === 5 && n.value.closeBanned === true, "newsBan " + J(n));
  expect(ex(c, "maxRiskPerMarket") && ex(c, "maxRiskPerMarket").value === 2 && kinds(c).includes("weekendFlat") && c.friClose.on === true, J(c.extras) + " " + J(c.friClose));
});
t("ALPHA_FUNDED_BIWEEKLY", () => { const c = mk("alpha", "pro8", "funded", { payout: "biWeekly" }); expect(!kinds(c).includes("bestDay"), J(kinds(c))); });
t("ALPHA_ONE_FUNDED", () => { const c = mk("alpha", "one10", "funded"); expect(!kinds(c).includes("weekendFlat") && c.friClose.on === false, J(kinds(c))); });
t("ALPHA_RISK_SMALL", () => { const c = mk("alpha", "pro8", "funded", { start: 25000 }); expect(ex(c, "maxRiskPerMarket").value === 3 && c.target === null, J(ex(c, "maxRiskPerMarket"))); });
t("ALPHA_MAXLOTS", () => { expect(ex(mk("alpha", "pro8", "funded"), "maxLots").value === 40 && !ex(mk("alpha", "pro8", "funded", { start: 50000 }), "maxLots"), "maxLots"); });
t("ALPHA_ALL_STAGES", () => {
  const c = mk("alpha", "pro8", 1); expect(ex(c, "shortTrades") && ex(c, "inactiveDays").value === 30 && !kinds(c).includes("bestDay") && !kinds(c).includes("newsBan"), J(kinds(c)));
});
t("EVERY_PRESET_LOADS", () => {
  const P = need("GUARD_PRESETS"); let n = 0;
  for (const f of P) for (const p of f.programs) for (const ph of p.phases) {
    const c = need("guardFromPreset")(f.id, p.id, ph.phase, { start: 50000, acctId: 1 }), w = `${f.id}/${p.id}/${ph.phase}`;
    expect(c && c.start === 50000 && (isFinite(c.daily.amount) || isFinite(c.daily.pct)) && isFinite(c.max.amount) && c.max.amount > 0, w + " " + J(c));
    expect((() => { try { new Intl.DateTimeFormat("en-US", { timeZone: c.daily.tz }); return true; } catch (e) { return false; } })() && /^\d\d:\d\d$/.test(c.daily.reset), w + " tz " + c.daily.tz);
    expect(c.target === null || c.target > 0, w + " target"); n++;
  }
  expect(n >= 25, "only " + n + " firm/program/phase combinations");
  ["ftmo", "fundednext", "fundingpips", "the5ers"].forEach(id => expect(P.some(f => f.id === id), "missing " + id));
});
t("UNCHECKED_FLAG", () => {
  const P = need("GUARD_PRESETS"), u = P.find(f => f.checked === null && f.id !== "blank");
  expect(u, "no unchecked firm to try"); const c = need("guardFromPreset")(u.id, u.programs[0].id, u.programs[0].phases[0].phase, { start: 10000 });
  expect(c.presetChecked === null && mk("alpha", "pro8", 1).presetChecked === "12 Dec 2026", J([c.presetChecked]));
});

/* ---- Task 3: the shared cases (tests/guard_cases.json) run here and in tests/guard_py_test.py ---- */
const near = (x, y, p = "") => {
  if (typeof y === "number" && typeof x === "number") { if (Math.abs(x - y) > 1e-6) throw new Error(`${p} ${x} ≠ ${y}`); return; }
  if (y === null || typeof y !== "object") { if (x !== y) throw new Error(`${p} ${J(x)} ≠ ${J(y)}`); return; }
  if (Array.isArray(y)) { if (!Array.isArray(x) || x.length !== y.length) throw new Error(`${p} ${J(x)} ≠ ${J(y)}`); y.forEach((v, i) => near(x[i], v, `${p}[${i}]`)); return; }
  if (!x || typeof x !== "object") throw new Error(`${p} ${J(x)} ≠ ${J(y)}`);
  for (const k of Object.keys(y)) near(x[k], y[k], `${p}.${k}`);     // only the keys the case names
};
const CASES = path.join(here, "guard_cases.json");
if (fs.existsSync(CASES)) for (const c of JSON.parse(fs.readFileSync(CASES, "utf8"))) t(c.name, () => near(need(c.fn)(...c.args), c.want, c.fn));

for (const [name, fn] of T) { try { await fn(); ok(name); } catch (e) { bad(name, e.message); } }
process.exit(fails ? 1 : 0);
