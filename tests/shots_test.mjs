// The journal's pictures and checklists: the pure core (spec 2026-12-28-journal-capture-review-design.md).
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

const H4 = 4 * 3600e3, M = 60e3, T0 = Date.UTC(2026, 11, 28), AT = T0 + H4 + 90 * M + 20e3;      // entered 90 min 20 s into the second candle
const K = [[T0, 100, 110, 95, 105], [T0 + H4, 105, 160, 60, 150]];                              // the second one, finished: the future
const F = Array.from({ length: 240 }, (_, i) => [T0 + H4 + i * M, 105, i < 90 ? 107 : 160, i < 90 ? 103 : 60, 106]);
t("CUT_FORMING", () => { const r = need("jnCutAt")(K, F, H4, AT, 106.5); expect(J(r) === J([K[0], [T0 + H4, 105, 107, 103, 106.5]]), J(r)); });
t("CUT_NO_FINE", () => { const r = need("jnCutAt")(K, [], H4, AT, 106.5); expect(J(r[1]) === J([T0 + H4, 105, 106.5, 105, 106.5]), J(r)); });
t("CUT_ON_EDGE", () => { const r = need("jnCutAt")(K, F, H4, T0 + H4, 105); expect(r[0][4] === 105 && r.every(x => x[2] <= 110), J(r)); });
t("CUT_WEEKEND", () => { const r = need("jnCutAt")([K[0]], [], H4, T0 + 60 * 3600e3, 104); expect(r.length === 1 && J(r[0]) === J(K[0]), J(r)); });   // no candle holds the moment
t("VIEW", () => { const k = Array.from({ length: 200 }, (_, i) => [i * M, i, i, i, i]), v = need("jnShotView")(k, 180 * M, 60, 400);
  expect(v.k[0][0] === 120 * M && v.k.length === 80 && v.ma[100].length === 80 && v.ma[20][0] === 110.5, J([v.k[0], v.ma[20][0]])); });
t("ID", () => { const f = need("jnShotId"), a = f("ct:live:900777:9001", "in", "h4"); expect(/^[a-z0-9]{12,40}$/.test(a) && a === f("ct:live:900777:9001", "in", "h4") && !a.includes("900777"), a);
  const all = new Set(); for (let i = 0; i < 2000; i++) for (const s of ["in", "out"]) for (const x of ["m15", "h1", "h4"]) all.add(f("ct:live:900777:" + i, s, x)); expect(all.size === 12000, all.size); });
t("DRAWN_BY", () => { const f = need("jnDrawnBy"), id = T0.toString(36) + "ab12"; expect(f(id, T0) && f(id, T0 + 1) && !f(id, T0 - 1) && !f("", T0) && !f("x", T0)); });
t("STEPS_DEFAULT", () => { const f = need("jnStepsFor");
  expect(J(f("NBB", {}, []).map(s => s.text)) === J(["1H trend stacked my way", "Clean sideways base, 6 to 24 candles", "Strong candle closed out of the base", "Stop beyond the far side of the base"]));
  expect(J(f("V-Trade", {}, []).map(s => s.text)) === J(["Drive, small, then strong reversal candle", "Sits at a swept level or deep pullback", "With the 1H trend"]));
  expect(J(f("Sweep", {}, [{ name: "Sweep", rules: ["Asia high taken", "Back inside"] }]).map(s => s.text)) === J(["Asia high taken", "Back inside"]) && J(f("Gone", {}, [])) === "[]"); });
t("WHOLE", () => { const f = need("jnWhole"), D = [{ positionId: 1, volume: 100 }, { positionId: 2, volume: 100 }, { positionId: 3, volume: 60 }, { positionId: 3, volume: 40 }], R = (pid, vol, close, net, closed) => ({ pid: String(pid), vol, close, net, closed, entry: 1, opened: 5 });
  const r = f([R(1, 25, 2, 10, 10), R(1, 75, 4, -4, 20), R(2, 50, 2, 3, 9), R(3, 100, 2, 1, 9), R(4, 10, 2, 1, 9)], D); expect(J(r.map(x => [x.pid, x.vol, x.close, x.net, x.closed, x.part])) === J([["1", 100, 3.5, 6, 20, false], ["2", 50, 2, 3, 9, true], ["3", 100, 2, 1, 9, false], ["4", 10, 2, 1, 9, false]]), J(r)); });
t("STEPS_ONCE", () => { const r = need("jnStepsFor")("Sweep", {}, [{ name: "Sweep", rules: ["A", "B", "A"] }]); expect(r.length === 2 && new Set(r.map(s => s.id)).size === 2, J(r)); });
t("CK_SCORE", () => { const s = need("JN_STEPS").NBB, ids = s.map(x => x.id), T = ck => need("jnCk")({ setup: { model: "NBB" }, ck }, s);
  expect(T({}).pct === null && T({}).band === null, "nothing answered: no score");
  const r = T({ [ids[0]]: true, [ids[1]]: true, [ids[2]]: false }); expect(r.done === 2 && r.of === 3 && r.pct === 67 && r.band === "amber", J(r));
  expect(T({ [ids[0]]: true }).band === "green" && T({ [ids[0]]: false }).band === "red"); });
t("CK_YOURS_WIN", () => { const s = need("JN_STEPS").NBB, [a, b, c] = s.map(x => x.id), r = need("jnCk")({ setup: { model: "NBB" }, rv: { steps: { [a]: "yes", [b]: "yes", [c]: "unclear" } }, ck: { [b]: false } }, s);
  expect(J(r.rows.map(x => [x.v, x.by])) === J([[true, "claude"], [false, "you"], [null, null], [null, null]]), J(r.rows)); });
t("STEPS_FROZEN", () => { const old = { m: "NBB", s: [{ id: "a", text: "Old step" }] }, now = need("JN_STEPS").NBB, C = need("jnCk");
  expect(C({ setup: { model: "NBB" }, ck: { a: true }, ckSteps: old }, now).pct === 100, "keeps the steps it was ticked with");
  expect(C({ setup: { model: "V-Trade" }, ck: { a: true }, ckSteps: old }, need("JN_STEPS")["V-Trade"]).rows.length === 3, "another setup: that setup's steps"); });
t("MODELS_NEWER", () => { const r = need("jnModelsMerge")([{ id: "1", name: "Sweep", what: "old", at: 1 }], [{ id: "9", name: "sweep", what: "new", at: 2 }, { id: "3", name: "Other" }]);
  expect(r.length === 2 && r.find(m => /sweep/i.test(m.name)).what === "new", J(r)); });
t("MODELS_TIE", () => { const r = need("jnModelsMerge")([{ id: "1", name: "Sweep", what: "journal" }], [{ id: "9", name: "Sweep", what: "device" }]); expect(r.length === 1 && r[0].what === "journal", J(r)); });

for (const [n, f] of T) { try { f(); ok(n); } catch (e) { bad(n, e.message); } }
process.exit(fails ? 1 : 0);
