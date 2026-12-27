// The journal's notes pages, your edits on a trade and trades added by hand: the pure core (spec 2026-12-27-journal-notes-design.md).
// Loads <script id="core"> from index.html. Prints "ok <name>" / "FAIL <name>: why"; exit 1 on any FAIL.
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

const near = (a, b) => Math.abs(a - b) < 1e-9;
const BASE = { sym: "CT:EURUSD", dir: "buy", entry: 1.08, exit: 1.0815, stop: 1.079, stopSrc: "placed", riskMoney: 100, net: 150, R: 1.5, riskPct: 1, pairRiskPct: 1.5, best: 1.0825, worst: 1.0795, mfeR: 2.5, maeR: -0.5, kept: 0.6,
  session: "London", setup: { model: "NBB", grade: "A" }, opened: 1, closed: 2, live: true, openAtEntry: 0, news: null };

t("BLOCKS_KEEP", () => { const B = need("jnBlocks"), v = [{ k: "h", x: ["Entry"] }, { k: "p", x: ["I saw ", ["a sweep", "b"], " first"] }, { k: "ck", x: ["Risk ok"], d: true }, { k: "li", x: [["both", "bi"]] }, { k: "p", x: [], hint: "Why?" },
    { k: "pic", id: "abcdef123456abcd", w: 1600, h: 900, c: "4H" }];
  expect(J(B(v)) === J(v), J(B(v))); });
t("BLOCKS_BAD", () => { const B = need("jnBlocks");
  for (const v of [null, undefined, 5, "x", {}, [null, 5, "x", { k: "script", x: ["1"] }, { k: "pic", id: "../x" }, { k: "pic", id: '"><img src=x>' }]]) expect(J(B(v)) === "[]", J(v) + " → " + J(B(v)));
  const r = B([{ k: "p", x: [5, null, ["a", "z"], ["b", "b", 3], ["c"], "c2", ""] }]); expect(J(r) === J([{ k: "p", x: ["a", ["b", "b"], "cc2"] }]), J(r)); });
t("PAGE_HAS", () => { const H = need("jnPageHas"), T0 = need("JN_TPL");
  expect(!H(T0.trade) && !H(T0.day) && !H([]) && !H(null), "a fresh template counts as a note");
  expect(H([{ k: "p", x: ["hi"] }]) && H([{ k: "ck", x: ["a"], d: true }]) && H([{ k: "pic", id: "abcdef123456abcd", w: 1, h: 1, c: "" }]) && !H([{ k: "p", x: ["  "] }, { k: "ck", x: ["a"] }]), "what counts"); });
t("PAGE_TEXT", () => { const X = need("jnPageText"); expect(X([{ k: "h", x: ["Entry"] }, { k: "p", x: [] }, { k: "p", x: ["Saw ", ["it", "b"]] }]) === "Saw it" && X(null) === "", "first written line"); });
t("NOTED", () => { const N = need("jnNoted"); expect(!N({}) && N({ why: "x" }) && N({ notes: "old" }) && N({ tags: ["News"] }) && N({ page: [{ k: "p", x: ["a"] }] }) && !N({ page: need("JN_TPL").trade }), "noted");
  expect(!N({ notes: "old", page: [{ k: "p", x: [] }] }), "once there's a page, it stands in for the old text"); });

t("EFF_NONE", () => { const r = need("jnEff")(BASE, "ct:1"); expect(r.id === "ct:1" && r.R === 1.5 && J(r.edited) === "[]", J(r)); });
t("EFF_STOP", () => { const t0 = { ...BASE, edStop: { v: 1.078 } }, r = need("jnEff")(t0, "a");
  expect(r.stop === 1.078 && near(r.riskMoney, 200) && near(r.R, .75) && near(r.riskPct, 2) && near(r.pairRiskPct, 2.5) && near(r.mfeR, 1.25) && near(r.maeR, -.25) && near(r.kept, .6), J(r));
  expect(J(r.edited) === J(["stop"]) && t0.stop === 1.079 && t0.R === 1.5, "the logged values are untouched"); });
t("EFF_STOP_NEW", () => { const r = need("jnEff")({ ...BASE, stop: undefined, stopSrc: undefined, riskMoney: undefined, R: undefined, riskPct: undefined, pairRiskPct: undefined, mfeR: null, maeR: null, kept: null, edStop: { v: 1.079 } }, "a");
  expect(near(r.R, 1.5) && r.stopSrc === "typed" && near(r.mfeR, 2.5) && r.riskPct == null, J(r)); });
t("EFF_STOP_SAME_AS_ENTRY", () => { const r = need("jnEff")({ ...BASE, edStop: { v: 1.08 } }, "a"); expect(r.R === 1.5 && r.stop === 1.079, "a stop at the entry gives no R: ignored"); });
t("EFF_REST", () => { const r = need("jnEff")({ ...BASE, edSetup: { v: null }, edSession: { v: "Asia" }, edTarget: { v: 1.09 } }, "a"); expect(r.setup === null && r.session === "Asia" && r.target === 1.09 && J(r.edited) === J(["setup", "target", "session"]), J(r));
  const b = need("jnEff")({ ...BASE, edSetup: null, edStop: null }, "a"); expect(b.setup.model === "NBB" && !b.edited.length, "null = back to what was logged"); });
t("EFF_MEMO", () => { const f = need("jnEff"), a = { ...BASE }; expect(f(a, "x") === f(a, "x"), "worked out once"); });
t("SCORE_HONEST", () => { const f = need("jnEff"), S = x => need("jnScore")(x, need("JN_RULES_DEF"));
  expect(S(f(BASE, "a")) === 100, "seen: " + S(f(BASE, "a")));
  expect(S(f({ ...BASE, setup: undefined, edSetup: { v: { model: "NBB", grade: "A" } } }, "a")) === null, "a trade nobody saw open gets no score from an edit");
  expect(S(f({ ...BASE, hand: true }, "a")) === null, "nor does a trade added by hand"); });
t("COUNTS", () => { const C = need("jnCounts"); expect(C({}) && !C({ hand: true }) && C({ hand: true, inc: true }) && !C({ del: true }) && !C({ hand: true, inc: true, del: 5 }), "counts"); });
t("SPLIT_TAGS", () => { const r = need("jnSplits")([{ ...BASE, tags: ["A+", "News"] }, { ...BASE, tags: ["A+"], mistakes: ["Too big"] }], "tag"); expect(r[0].label === "A+" && r[0].n === 2 && r[1].n === 1, J(r));
  expect(need("jnSplits")([{ ...BASE, mistakes: ["Too big"] }, BASE], "mistake").length === 1, "mistakes"); });

for (const [n, f] of T) { try { f(); ok(n); } catch (e) { bad(n, e.message); } }
process.exit(fails ? 1 : 0);
