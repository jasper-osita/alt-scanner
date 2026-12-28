// NBB on 15m (core): the shape and the 7 checks on made-up candles. Prints "ok <name>" / "FAIL <name>: why"; exit 1 on any FAIL.
import fs from "node:fs"; import vm from "node:vm"; import path from "node:path"; import { fileURLToPath } from "node:url";
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const html = fs.readFileSync(path.join(ROOT, "index.html"), "utf8"), a = html.indexOf('<script id="core">');
const src = html.slice(a + '<script id="core">'.length, html.indexOf("</script>", a));
const ctx = { console, URL, Intl, Date, Math, JSON, Promise, setTimeout, clearTimeout, localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  document: { querySelectorAll: () => [] }, navigator: {}, location: { hostname: "test" } };
ctx.window = ctx; vm.createContext(ctx); vm.runInContext(src + "\n;this.__get = n => eval(n);", ctx);
const G = n => ctx.__get(n);
let fails = 0; const expect = (c, why) => { if (!c) throw new Error(why); };
const t = (name, fn) => { try { fn(); console.log("ok " + name); } catch (e) { fails++; console.log(`FAIL ${name}: ${e.message}`); } };
const Q = 900e3, H = 3600e3, J = JSON.stringify;
// candles from [open, close] bodies with 0.4 wicks, the last one closing at `end`
const build = (rows, end, iv = Q) => { const K = { t: [], o: [], h: [], l: [], c: [], qv: [] }; rows.forEach(([o, c], i) => {
  K.t.push(end - (rows.length - i) * iv); K.o.push(o); K.c.push(c); K.h.push(Math.max(o, c) + 0.4); K.l.push(Math.min(o, c) - 0.4); K.qv.push(1); }); return K; };
// a climb, then `bases` small bases with a leg between them, then (optional) the breakout body and candles after it
function long15({ bases = 1, brk = 3, after = [], end }) {
  const R = []; let p = 1000; const leg = n => { for (let i = 0; i < n; i++) { const d = i % 4 === 3 ? -0.6 : 1.4; R.push([p, p + d]); p += d; } };
  leg(160);
  for (let b = 0; b < bases; b++) { if (b) { R.push([p, p + 3]); p += 3; leg(12); } for (let i = 0; i < 10; i++) { const d = i % 2 ? 0.5 : -0.5; R.push([p, p + d]); p += d; } }
  if (brk) { R.push([p, p + brk]); p += brk; } after.forEach(d => { R.push([p, p + d]); p += d; });
  return build(R, end);
}
const flip = K => ({ ...K, o: K.o.map(x => 3000 - x), c: K.c.map(x => 3000 - x), h: K.l.map(x => 3000 - x), l: K.h.map(x => 3000 - x) });
const up1h = end => build(Array.from({ length: 200 }, (_, i) => [800 + i * 1.1, 801.1 + i * 1.1]), end, H);
const LON = Date.UTC(2026, 6, 15, 6, 0), LUNCH = Date.UTC(2026, 6, 15, 10, 30);        // 2:00 PM and 6:30 PM PHT in New York summer time
const day = { adr: 100, hi: 1110, lo: 1070 };
const X = (now, o = {}) => ({ now, day, sit: null, ...o });
const read = (k, now, o, h) => G("n15Read")(k, h === undefined ? up1h(now) : h, X(now, o));
const it = (r, k) => r.items.find(i => i.k === k);

t("BREAKOUT: a strong close out of the base in London passes all 7", () => {
  const r = read(long15({ end: LON }), LON);
  expect(r.state === "Breakout" && r.dir === "Long", J(r)); expect(r.items.length === 7 && r.full && r.n === 7, J(r.items));
  expect(r.entry > r.stop && r.t3 > r.entry && Math.abs((r.t3 - r.entry) - 3 * (r.entry - r.stop)) < 1e-6, "levels " + J(r));
  expect(r.tClose === LON && r.t1 === LON - 2 * Q && r.t0 < r.t1 && r.hi > r.lo, "times " + J([r.t0, r.t1, r.tClose]));
});
t("SHORT: the mirror image reads the same, short", () => {
  const h = flip(up1h(LON)), r = read(flip(long15({ end: LON })), LON, { day: { adr: 100, hi: 1930, lo: 1890 } }, h);
  expect(r.state === "Breakout" && r.dir === "Short" && r.full, J(r)); expect(r.entry < r.stop && r.t3 < r.entry && r.hi > r.lo && r.entry < r.lo, J(r));
});
t("BASING: waiting for the breakout; everything else in place = ready, never full", () => {
  const r = read(long15({ brk: 0, end: LON }), LON);
  expect(r.state === "Basing" && r.dir === "Long" && it(r, "Breakout").ok === null && r.ready && !r.full && r.n === 6, J(r));
});
t("MISSED: one candle later it's a miss, not an entry", () => {
  const r = read(long15({ after: [3], end: LON }), LON);
  expect(r.state === "Missed" && it(r, "Breakout").ok === false && !r.full && !r.ready && r.entry == null, J(r));
});
t("DRIFT: leaving the base on a small candle isn't NBB, and it says so", () => {
  const r = read(long15({ brk: 0.95, end: LON }), LON);
  expect(!(r.state === "Breakout"), J(r)); const s = G("n15Shape")(long15({ brk: 0.95, end: LON }));
  expect(s.state !== "Not NBB" || /small candle/.test(s.why), J(s));
});
t("NOT NBB: a straight run has no base", () => {
  const R = Array.from({ length: 200 }, (_, i) => [1000 + i * 2, 1002 + i * 2]), r = read(build(R, LON), LON);
  expect(r.state === "Not NBB" && r.why && !r.items.length && !r.full && !r.ready, J(r));
});
t("TREND: a 1H trend the other way, or none read, isn't a pass", () => {
  const w = read(long15({ end: LON }), LON, {}, flip(up1h(LON))), n = read(long15({ end: LON }), LON, {}, null);
  expect(it(w, "1H trend").ok === false && !w.full, J(w.items)); expect(it(n, "1H trend").ok === null && !n.full, J(n.items));
});
t("BASE NUMBER: the 2nd base passes, the 4th is late", () => {
  const b2 = read(long15({ bases: 2, end: LON }), LON), b4 = read(long15({ bases: 4, end: LON }), LON);
  expect(b2.baseNo === 2 && it(b2, "Base").ok, J([b2.baseNo, it(b2, "Base")])); expect(b4.baseNo >= 3 && it(b4, "Base").ok === false && !b4.full, J([b4.baseNo, it(b4, "Base")]));
});
t("TIME: the London lunch hour fails; winter moves the window one hour later in PHT", () => {
  expect(it(read(long15({ end: LUNCH }), LUNCH), "Time").ok === false, "lunch");
  const w = h => { const T = Date.UTC(2026, 11, 16, h, 0); return it(read(long15({ end: T }), T), "Time").ok; };       // PHT = UTC + 8
  expect(w(0) === false && w(1) === true && w(10) === true && w(11) === false, J([w(0), w(1), w(10), w(11)]));     // 8 AM no, 9 AM yes, 6 PM yes, 7 PM no
});
t("ROOM: a recent high just above the entry fails", () => {
  const k = long15({ end: LON }), r0 = read(k, LON), j = k.t.length - 60; k.h[j] = r0.entry + 1; const r = read(k, LON);
  expect(it(r0, "Room").ok === true && it(r, "Room").ok === false && !r.full, J([it(r0, "Room"), it(r, "Room")]));
  const h = up1h(LON); h.h[h.h.length - 50] = r0.entry + 1; expect(it(read(long15({ end: LON }), LON, {}, h), "Room").ok === false, "a 1H high counts too");
});
t("DAY RANGE: 90% used fails, unknown isn't a pass", () => {
  expect(it(read(long15({ end: LON }), LON, { day: { adr: 40, hi: 1110, lo: 1072 } }), "Day's range").ok === false, "95%");
  const r = read(long15({ end: LON }), LON, { day: null }); expect(it(r, "Day's range").ok === null && !r.full, J(r.items));
});
t("NEWS: a sit-out fails, a careful window passes and says so", () => {
  const s = read(long15({ end: LON }), LON, { sit: { state: "sit", short: "Sit out · Fed week" } }), c = read(long15({ end: LON }), LON, { sit: { state: "careful", short: "Careful · BoJ 40m" } });
  expect(it(s, "News").ok === false && !s.full, "sit"); expect(it(c, "News").ok === true && /BoJ/.test(it(c, "News").text) && c.full, "careful");
});
t("CLOSED MARKET: Friday's last candle isn't a breakout on Saturday", () => {
  const r = read(long15({ end: LON }), LON + 5 * H); expect(r.state === "Closed" && !r.full && !r.ready, J(r));
});
t("SHORT HISTORY: too few candles never throws", () => {
  for (const n of [0, 1, 20, 60]) { const k = long15({ end: LON }), c = Object.fromEntries(Object.entries(k).map(([f, v]) => [f, n ? v.slice(-n) : []])); const r = read(c, LON); expect(r.state === "Not NBB" && r.why, n + " " + J(r)); }
  expect(G("n15Read")(null, null, { now: LON }).state === "Not NBB", "null");
});
process.exit(fails ? 1 : 0);
