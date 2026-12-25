// Stronger Market's core (which of a related group to trade). Prints "ok <name>" / "FAIL <name>: why"; exit 1 on any FAIL.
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
const H = 3600e3, D0 = Math.floor(Date.UTC(2025, 0, 6) / 864e5);
const rng = s => () => { s |= 0; s = s + 0x6D2B79F5 | 0; let x = Math.imul(s ^ s >>> 15, 1 | s); x = x + Math.imul(x ^ x >>> 7, 61 | x) ^ x; return ((x ^ x >>> 14) >>> 0) / 4294967296; };
// hourly candles for n weekdays from per-day, per-hour steps (in price)
function mk(n, base, step) {
  const K = { t: [], o: [], h: [], l: [], c: [], qv: [] }; let p = base, k = D0, i = 0;
  while (i < n) { if (!G("tdWeekend")(k)) { for (let b = 0; b < 24; b++) { const o = p; p += step(i, b); K.t.push(G("tdStart")(k) + b * H); K.o.push(o); K.c.push(p); K.h.push(Math.max(o, p)); K.l.push(Math.min(o, p)); K.qv.push(1); } i++; } k++; }
  return K;
}
const lastKey = K => G("tdKey")(K.t.at(-1));
t("SCALE: the bigger mover doesn't win just by being bigger", () => {
  // both climb; the first is 3x as wild and moves 3x as far on a usual day; today the calm one is doing more of its own day
  const day = (i, b, m, today) => i === 59 ? today : m * (b % 2 ? -1 : 1.2);
  const A = mk(60, 1000, (i, b) => day(i, b, 3, 0.5)), B = mk(60, 1000, (i, b) => day(i, b, 1, 0.4)), key = lastKey(A), F = [A, B].map(K => G("smAt")(G("smPrep")(K), key, 8));
  expect(F[0].s * F[0].N > F[1].s * F[1].N, "setup: the wild one should lead in price"); expect(F[1].s > F[0].s, "the calm one should lead against its own day");
  expect(G("smRank")(F, 1).order[0] === 1, "rank " + JSON.stringify(G("smRank")(F, 1)));
});
t("SHORT: selling ranks the weakest first", () => {
  const w = m => (i, b) => i === 59 ? m : (b % 2 ? -1 : 1), A = mk(60, 1000, w(-0.2)), B = mk(60, 1000, w(-0.6)), key = lastKey(A), F = [A, B].map(K => G("smAt")(G("smPrep")(K), key, 8));
  expect(G("smRank")(F, -1).order[0] === 1 && G("smRank")(F, 1).order[0] === 0, "order");
});
t("NO_LOOKAHEAD: a read at an hour ignores everything after it", () => {
  const r = rng(5), K = mk(60, 1000, () => r() - 0.5), key = lastKey(K), i = K.t.length - 24 + 9, cut = Object.fromEntries(Object.entries(K).map(([f, v]) => [f, v.slice(0, i)]));
  const a = G("smAt")(G("smPrep")(K), key, 8), b = G("smAt")(G("smPrep")(cut), key, 8);
  for (const f of ["p", "s", "d24", "l3", "t1", "t4", "used", "N"]) expect(a[f] === b[f], f + " " + a[f] + " vs " + b[f]);
});
const allDirs = (SS, b) => [-1, 0, 1].map(x => G("smReplay")(SS, b, x, x || 1, 1e9));
t("EDGE: a lead that carries on is found", () => {
  const r = rng(1), r2 = rng(2), L = []; for (let i = 0; i < 500; i++) L.push(r() < 0.5 ? 1 : -1);
  const S = [1, -1].map(sg => G("smPrep")(mk(500, 1000, (i, b) => (r2() - 0.5) * 2 + sg * L[i] * 0.25)));
  const R = allDirs(S, 8), best = R.reduce((x, y) => y.n > x.n ? y : x); expect(best.edge && best.winPct > 65 && best.adv > 0, JSON.stringify(R));
});
t("NO_EDGE: random walks rarely claim one, and win about chance", () => {
  let edges = 0, runs = 0, w = 0, n = 0;
  for (let s = 0; s < 20; s++) { const r = rng(100 + s), S = [0, 1, 2].map(() => G("smPrep")(mk(400, 1000, () => r() - 0.5))); allDirs(S, 10).forEach(x => { runs++; if (x.edge) edges++; w += x.win; n += x.n; expect(Math.abs(x.chance - 100 / 3) < 0.01, "chance"); }); }
  expect(edges / runs <= 0.1, `${edges} of ${runs}`); expect(Math.abs(w / n - 1 / 3) < 0.03, "won " + w / n);
});
t("SHORT_HISTORY: under 60 days there is no edge", () => { const r = rng(9), S = [0, 1].map(j => G("smPrep")(mk(40, 1000, () => r() - 0.5 + j * 0.3))); expect(allDirs(S, 8).every(x => !x.edge && x.n < 60), "edge"); });
t("LATE: nothing left of the day, nothing to test", () => { const r = rng(9), S = [0, 1].map(() => G("smPrep")(mk(200, 1000, () => r() - 0.5))); expect(allDirs(S, 23).every(x => x.n === 0 && !x.edge), "n"); });
t("LIVE: the live price lands in the forming hour; a stale market is closed", () => {
  const r = rng(3), K = mk(60, 1000, () => r() - 0.5), now = K.t.at(-1) - 5 * H + 20 * 60e3, i = K.t.findIndex(x => x > now - H), C = Object.fromEntries(Object.entries(K).map(([f, v]) => [f, v.slice(0, i)]));
  const L = G("smLiveK")(C, 1234, now); expect(L.c.at(-1) === 1234 && L.t.at(-1) === Math.floor(now / H) * H && L.h.at(-1) === 1234, "bar"); expect(C.c.at(-1) !== 1234, "input changed");
  expect(G("smLiveK")(C, 1234, now + 6 * H) === null, "stale"); expect(G("smLiveK")(C, NaN, now) === null, "no price");
});
t("BIN: the replay hour is the nearest finished one", () => { const s = G("tdStart")(D0); expect(G("smBin")(s + 5.2 * H) === 4 && G("smBin")(s + 5.7 * H) === 5 && G("smBin")(s + 0.1 * H) === 0, "bin"); });
t("GAP_HOUR: a daily break uses the hour before it, a longer hole gives nothing", () => {
  const r = rng(4), K = mk(60, 1000, () => r() - 0.5), key = lastKey(K), drop = bs => { const keep = K.t.map(x => !bs.includes(G("tdBin")(x))); return G("smPrep")(Object.fromEntries(Object.entries(K).map(([f, v]) => [f, v.filter((_, j) => keep[j])]))); };
  expect(G("smAt")(drop([21]), key, 21), "break"); expect(!G("smAt")(drop([9, 10, 11]), key, 11), "hole");
});
process.exit(fails ? 1 : 0);
