// The stop test's core (past NBB and V-Trade signals under different stops) and the journal's "shaken out" check. Prints "ok <name>" / "FAIL <name>: why"; exit 1 on any FAIL.
import fs from "node:fs"; import vm from "node:vm"; import path from "node:path"; import { fileURLToPath } from "node:url";
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const html = fs.readFileSync(path.join(ROOT, "index.html"), "utf8"), a = html.indexOf('<script id="core">');
const src = html.slice(a + '<script id="core">'.length, html.indexOf("</script>", a));
const ctx = { console, URL, Intl, Date, Math, JSON, Promise, setTimeout, clearTimeout, localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  document: { querySelectorAll: () => [] }, navigator: {}, location: { hostname: "test" } };
ctx.window = ctx; vm.createContext(ctx); vm.runInContext(src + "\n;this.__get = n => eval(n);", ctx);
const G = n => ctx.__get(n);
let fails = 0; const expect = (c, why) => { if (!c) throw new Error(why); }, near = (x, y, w) => expect(Math.abs(x - y) < 1e-9, `${w}: ${x}, not ${y}`);
const t = (name, fn) => { try { fn(); console.log("ok " + name); } catch (e) { fails++; console.log(`FAIL ${name}: ${e.message}`); } };
const H = 3600e3, T0 = Date.UTC(2025, 0, 6);
const rng = s => () => { s |= 0; s = s + 0x6D2B79F5 | 0; let x = Math.imul(s ^ s >>> 15, 1 | s); x = x + Math.imul(x ^ x >>> 7, 61 | x) ^ x; return ((x ^ x >>> 14) >>> 0) / 4294967296; };
function walk(n, seed) {                                  // a trending, pausing random walk: plenty of bases, breaks and Vs
  const r = rng(seed), K = { t: [], o: [], h: [], l: [], c: [], qv: [] }; let p = 1000, drift = 0, vol = 1;
  for (let i = 0; i < n; i++) { if (r() < 0.04) drift = (r() - 0.5) * 1.6; if (r() < 0.12) vol = r() < 0.6 ? 0.5 : 2.2;
    const o = p, c = o + drift + (r() + r() + r() - 1.5) * 2.4 * vol, w = () => r() * 0.7 * vol; p = c;
    K.t.push(T0 + i * H); K.o.push(o); K.c.push(c); K.h.push(Math.max(o, c) + w()); K.l.push(Math.min(o, c) - w()); K.qv.push(1); }
  return K;
}
const cs = rows => ({ t: rows.map((_, i) => T0 + i * H), o: rows.map(x => x[0]), h: rows.map(x => x[1]), l: rows.map(x => x[2]), c: rows.map(x => x[3]) });

t("SIGNALS: exactly what the live detectors find on the same candles", () => {
  const K = walk(1500, 7), W = G("STP_W"), got = G("stpSignals")(K).map(s => [s.i, s.model, s.dir, s.entry, s.stop].join()).sort(), want = [];
  for (let i = W - 1; i < K.c.length; i++) { const k = Object.fromEntries(Object.entries(K).map(([f, v]) => [f, v.slice(i - W + 1, i + 1)])), s = G("structure")(k, G("ema"));
    G("detectModels")(k, k, s, s, s, k).forEach(m => { if (m.trig && !m.bars) want.push([i, m.model, m.dir, m.entry, m.stop].join()); }); }
  want.sort(); expect(want.length >= 15 && new Set(want.map(x => x.split(",")[1])).size === 2, "setup: too few signals " + want.length);
  expect(JSON.stringify(got) === JSON.stringify(want), `${got.length} found, ${want.length} live`);
});
t("NO_LOOKAHEAD: later candles never change a signal", () => {
  const K = walk(1200, 3), cut = Object.fromEntries(Object.entries(K).map(([f, v]) => [f, v.slice(0, 900)])), A = G("stpSignals")(K).filter(s => s.i < 900), B = G("stpSignals")(cut);
  expect(B.length > 0 && JSON.stringify(A) === JSON.stringify(B), `${A.length} vs ${B.length}`);
});
t("RUN: stop, target, time, a gap past the stop, and the cost", () => {
  const run = G("stpRun"), flat = [100, 100.5, 99.5, 100];
  let x = run(cs([flat, [100, 107, 99.9, 106]]), 0, 2, 1, 100, 98, 106); near(x.R, 3, "target"); expect(x.how === "target", x.how);
  x = run(cs([flat, [100, 100, 97, 98]]), 0, 2, 1, 100, 98, 106); near(x.R, -1, "stop");
  x = run(cs([flat, [96, 97, 95, 96]]), 0, 2, 1, 100, 98, 106); near(x.R, -2, "opened past the stop");
  x = run(cs([flat, [100, 101.5, 99, 101]]), 0, 2, 1, 100, 98, 106); near(x.R, 0.5, "time"); expect(x.how === "time", x.how);
  x = run(cs([flat, [100, 107, 99.9, 106]]), 0, 2, 1, 100, 98, 106, 0.002); near(x.R, 2.9, "0.2 of cost on a risk of 2");
  x = run(cs([flat, [100, 100.1, 93, 94]]), 0, 2, -1, 100, 102, 94); near(x.R, 3, "short");
  expect(run(cs([flat]), 0, 2, 1, 100, 98, 106) === null, "a trade the history can't finish counts");
});
t("BOTH: one candle holding the stop and the target counts as the stop", () => {
  const x = G("stpRun")(cs([[100, 107, 97, 105]]), 0, 1, 1, 100, 98, 106); near(x.R, -1, "R"); expect(x.both, "not marked");
});
t("SHAKEN: only when the target comes after the stop, inside the 48 candles", () => {
  const run = G("stpRun"), out = [100, 100, 97, 98], up = [98, 107, 98, 106];
  expect(run(cs([out, up]), 0, 2, 1, 100, 98, 106).shaken, "missed it"); expect(!run(cs([out, [98, 99, 97, 98], up]), 0, 2, 1, 100, 98, 106).shaken, "counted one after the hold ended");
});
t("PLACES: each stop sits where its name says, longs and shorts", () => {
  const at = G("stpAt"), L = { model: "NBB", dir: "Long", entry: 110, stop: 90, hi: 105, lo: 90, a: 10 }, S = { model: "NBB", dir: "Short", entry: 85, stop: 105, hi: 105, lo: 90, a: 10 };
  expect([at(L, "now"), at(L, "mid"), at(L, "edge"), at(L, "same")].join() === "90,97.5,104,95", "long"); expect([at(S, "now"), at(S, "mid"), at(S, "edge"), at(S, "same")].join() === "105,97.5,91,100", "short");
  expect(at(L, "room") === 85 && at(S, "room") === 110, "room");
});
t("FINE: finer candles settle which came first", () => {
  const K = cs(Array(60).fill([100, 100.4, 99.6, 100])); K.h[10] = 107; K.l[10] = 97;
  const F = { t: [], o: [], h: [], l: [], c: [] }; for (let i = 0; i < 240; i++) { F.t.push(T0 + i * H / 4); F.o.push(100); F.h.push(i === 40 ? 107 : 100.4); F.l.push(i === 42 ? 97 : 99.6); F.c.push(100); }
  const s = [{ model: "V-Trade", dir: "Long", i: 5, at: T0 + 6 * H, entry: 100, stop: 98, tp: 104, rr: 2, a: 2 }];
  near(G("stpTrades")(K, s)[0].r["now:r"].R, -1, "hourly"); near(G("stpTrades")(K, s, 0, F)[0].r["now:r"].R, 2, "15m");
});
t("VERDICT: noise says nothing, a real difference is found", () => {
  const mk = (gap, seed) => { const r = rng(seed); return Array.from({ length: 600 }, (_, i) => { const b = r() < 0.3 ? 3 : -1, o = v => ({ R: v, how: "time", shaken: false, both: false }), g = () => o(b + (r() - 0.5) + gap);
    return { model: "V-Trade", dir: "Long", at: T0 + i * 30 * H, r: { "now:r": o(b), "room:r": g(), "room:tp": g(), "same:r": g(), "same:tp": g() } }; }); };
  expect(G("stpRead")(mk(-0.2, 1), "V-Trade").slice(1).every(x => x.verdict === "worse"), "missed −0.2R"); expect(G("stpRead")(mk(0.2, 2), "V-Trade").slice(1).every(x => x.verdict === "better"), "missed +0.2R");
  let hit = 0; for (let s = 10; s < 60; s++) hit += G("stpRead")(mk(0, s), "V-Trade").slice(1).filter(x => x.verdict !== "same").length; expect(hit <= 14, `${hit} of 200 noise rows called`);
});
t("FEW: a gain that rests on a handful of huge wins isn't called better", () => {
  const r = rng(4), o = v => ({ R: v, how: "time", shaken: false, both: false }), T = Array.from({ length: 1000 }, (_, i) => { const x = o(i % 200 === 30 ? 60 : -0.02 + (r() - 0.5) * 0.2); return { model: "V-Trade", dir: "Long", at: T0 + i * 60 * H, r: { "now:r": o(0), "room:r": x, "room:tp": x, "same:r": x, "same:tp": x } }; });
  const x = G("stpRead")(T, "V-Trade")[1]; expect(x.diff > 0.2 && x.verdict !== "better", x.diff + " " + x.verdict);
  const U = T.map((t, i) => ({ ...t, r: { ...t.r, "room:r": o(i % 100 === 30 ? 40 : -0.02), "same:r": o(0.2) } })), y = G("stpRead")(U, "V-Trade"); expect(y[1].verdict === "few", "10 wins of 1,000: " + y[1].verdict); expect(y[3].verdict !== "few", "a steady gain called luck");
});
const day = 864e5, trade = o => ({ dir: "buy", entry: 100, stop: 98, target: 106, exit: 98, opened: T0, closed: T0 + H, R: -1, net: -50, ...o });
const after = (t0, f, n = 400) => Array.from({ length: n }, (_, i) => { const [h, l] = f(i); return [t0 + (i - 5) * 300e3, l, h, l, h]; });
t("STOPPED: out at the stop or past it, not a close by hand or a stop moved to the entry", () => {
  const f = G("jnStopped"); expect(f(trade()) && f(trade({ exit: 97.5 })) && f(trade({ exit: 98.15 })), "a stop-out missed"); expect(!f(trade({ exit: 98.6 })) && !f(trade({ exit: 100 })) && !f(trade({ stop: null })) && !f(trade({ closed: null })), "not a stop-out");
  expect(f(trade({ dir: "sell", stop: 102, target: 94, exit: 102 })) && !f(trade({ dir: "sell", stop: 102, target: 94, exit: 101 })), "short");
});
t("AFTER: price after the stop-out, only once 24 hours of trading are in", () => {
  const A = G("jnAfter"), sh = (o, k) => G("jnShaken")({ ...trade(o), aft: A(k, trade(o)) }), up = i => i < 5 ? [110, 90] : i < 60 ? [98.5, 97] : [106.2, 104], t0 = T0 + H;
  const a = A(after(t0, up), trade()); expect(a.hitAt === t0 + 55 * 300e3 && a.dip === 97 && a.best === 106.2, JSON.stringify(a)); expect(sh({}, after(t0, up)) === true, "not shaken");
  expect(sh({}, after(t0, i => i < 5 ? [110, 90] : [105, 97])) === false, "a move that fell short, or one before the stop, counted");
  expect(A(after(t0, up, 200), trade()) === null && G("jnShaken")(trade()) === null, "called too early"); expect(sh({}, after(t0, i => i < 294 ? [99, 97] : [107, 99])) === false, "counted after 24 hours");
  expect(sh({ dir: "sell", stop: 102, target: 94, exit: 102 }, after(t0, i => [103, i > 50 ? 93 : 99])) === true, "short"); expect(sh({ target: null }, after(t0, i => [104.1, 97])) === true, "no target: +2R");
});
t("HABIT: stopped trades that reached the target, none counted before it's known", () => {
  const T = Array.from({ length: 8 }, (_, i) => ({ ...trade({ opened: T0 + i * day, closed: T0 + i * day + H }), id: "t" + i, setup: { model: "NBB" }, session: "Asia", ...(i < 7 ? { aft: { best: i < 3 ? 107 : 101, at: 1, tp: 106, hitAt: null, dip: 97 } } : {}) }));
  const h = G("jnHabits")(T, {}).find(x => x.k === "shaken"); expect(h.n === 7 && h.line === "3 of 7 stopped trades reached the target within 24 hours" && h.ids.join() === "t0,t1,t2" && h.costR == null, JSON.stringify(h));
  const few = G("jnHabits")(T.slice(0, 2), {}).find(x => x.k === "shaken"); expect(few.line === "Not enough trades yet", few.line);
});
process.exitCode = fails ? 1 : 0;
