// Tests for api/journal.js (login + journal store) with a fake Upstash Redis (REST) and a fake private Blob store.
// Prints "ok <store>: <name>" or "FAIL <store>: <name>: why".
import { createRequire } from "module";
import path from "path";
import { fileURLToPath } from "url";
const require = createRequire(import.meta.url), here = path.dirname(fileURLToPath(import.meta.url));
const modPath = path.join(here, "..", "api", "journal.js"), authPath = path.join(here, "..", "api", "_lib", "auth.js");
const load = () => { for (const p of [modPath, authPath, path.join(here, "..", "api", "_lib", "store.js")]) { try { delete require.cache[require.resolve(p)]; } catch (e) {} } return require(modPath); };

let DB = new Map(), W = { fail: 0, all: 0 };
const REDIS = "https://fake-redis.example";
globalThis.fetch = async (url, opts = {}) => {
  const json = (status, body) => ({ ok: status < 400, status, json: async () => body, text: async () => JSON.stringify(body) });
  if (!url.startsWith(REDIS)) return json(404, {});
  if ((opts.headers || {}).Authorization !== "Bearer redis-token") return json(401, { error: "unauthorized" });
  const args = JSON.parse(opts.body), [cmd, k, v, ...rest] = args, now = Date.now();
  const live = key => { const e = DB.get(key); if (e && e.exp && e.exp < now) { DB.delete(key); return null; } return e || null; };
  const wrote = key => { W.all++; if (/fail/.test(key)) W.fail++; };
  await new Promise(r => setTimeout(r, Math.random() * 3));
  if (cmd === "GET") { const e = live(k); return json(200, { result: e ? e.v : null }); }
  if (cmd === "SET") { const nx = rest.includes("NX"), ex = rest.indexOf("EX"); if (nx && live(k)) return json(200, { result: null });
    wrote(k); DB.set(k, { v, exp: ex >= 0 ? now + +rest[ex + 1] * 1000 : 0 }); return json(200, { result: "OK" }); }
  if (cmd === "DEL") { wrote(k); DB.delete(k); return json(200, { result: 1 }); }
  if (cmd === "INCR" || cmd === "DECR") { wrote(k); const e = live(k), n = (e ? +e.v : 0) + (cmd === "INCR" ? 1 : -1); DB.set(k, { v: String(n), exp: e ? e.exp : 0 }); return json(200, { result: n }); }
  if (cmd === "EVAL") {                                    // the compare-and-set script: [EVAL, script, 1, key, rev, json]
    const [, script, , key, rev, val] = args; if (!/_rev/.test(script)) return json(400, { error: "unknown script" });
    const e = live(key); let cur = 0; if (e) { try { cur = +JSON.parse(e.v)._rev || 0; } catch (x) {} }
    if (cur !== +rev) return json(200, { result: 0 });
    wrote(key); DB.set(key, { v: val, exp: 0 }); return json(200, { result: 1 });
  }
  return json(400, { error: "unknown command " + cmd });
};
let BL = new Map(), etagN = 0;
const fakeBlob = {
  async get(p) { await new Promise(r => setTimeout(r, Math.random() * 3)); const e = BL.get(p); return e ? { statusCode: 200, stream: new Blob([e.v]).stream(), blob: { etag: e.etag } } : null; },
  async put(p, body, o) {
    await new Promise(r => setTimeout(r, Math.random() * 3)); const e = BL.get(p);
    if (o.ifMatch) { if (!e || e.etag !== o.ifMatch) throw Object.assign(new Error("precondition failed"), { name: "BlobPreconditionFailedError" }); }
    else if (!o.allowOverwrite && e) throw Object.assign(new Error("This blob already exists"), { name: "BlobError" });
    W.all++; if (/fail/.test(p)) W.fail++;
    BL.set(p, { v: body, etag: '"e' + (++etagN) + '"' }); return { pathname: p };
  },
};
globalThis.__JOURNAL_BLOB__ = fakeBlob;
let BACKEND = "redis";
async function call(mod, body, { method = "POST", origin = "", ip = "1.1.1.1" } = {}) {
  const req = { method, headers: { host: "alt-scanner-three.vercel.app", ...(origin ? { origin } : {}), "x-forwarded-for": ip }, body };
  const res = { statusCode: 200, headers: {}, setHeader(k, v) { this.headers[k.toLowerCase()] = v; }, end(b) { this.body = b; } };
  await mod(req, res); let j = null; try { j = JSON.parse(res.body || "null"); } catch (e) {}
  return { status: res.statusCode, body: j, raw: res.body || "", headers: res.headers };
}
const PASS = "correct horse 42";
const env = o => { ["KV_REST_API_URL", "KV_REST_API_TOKEN", "UPSTASH_REDIS_REST_URL", "UPSTASH_REDIS_REST_TOKEN", "BLOB_STORE_ID", "BLOB_READ_WRITE_TOKEN", "FINDER_PASS"].forEach(k => delete process.env[k]); Object.assign(process.env, o); };
const full = () => BACKEND === "redis" ? env({ KV_REST_API_URL: REDIS, KV_REST_API_TOKEN: "redis-token", FINDER_PASS: PASS }) : env({ BLOB_STORE_ID: "store_test", FINDER_PASS: PASS });
const reset = () => { BL = new Map(); DB = new Map(); W = { fail: 0, all: 0 }; };
const failCount = ip => { const k = ip.replace(/[^a-z0-9.]/gi, "_");
  if (BACKEND === "redis") { const e = [...DB.entries()].find(([key]) => key.includes("fail") && key.includes(ip)); return e ? +e[1].v : 0; }
  const e = [...BL.entries()].find(([key]) => key.includes("fail") && key.includes(k)); return e ? JSON.parse(e[1].v).n : 0; };
const login = async (m, o) => (await call(m, { action: "login", pass: PASS }, o)).body.token;
const cases = [], t = (name, fn) => cases.push([name, fn]), expect = (c, why) => { if (!c) throw new Error(why); };

t("LOGIN_OK", async () => {
  full(); const m = load(), A = require(authPath); const r = await call(m, { action: "login", pass: PASS });
  expect(r.status === 200 && typeof r.body.token === "string", `→ ${r.status} ${r.raw}`);
  const tk = A.readToken(PASS, r.body.token); expect(tk && tk.gen === 0 && Math.abs(tk.exp - (Date.now() + 30 * 864e5)) < 60e3 && r.body.exp === tk.exp, `token ${JSON.stringify(tk)}`);
  expect(!r.raw.includes(PASS), "pass echoed");
});
t("LOGIN_BAD", async () => {
  full(); const r = await call(load(), { action: "login", pass: "wrong wrong wrong" });
  expect(r.status === 403 && r.body.error === "That passphrase didn't work.", `→ ${r.status} ${r.raw}`);
});
t("LOGIN_LIMIT", async () => {
  full(); const m = load();
  for (let i = 0; i < 3; i++) await call(m, { action: "login", pass: "nope nope " + i }, { ip: "3.3.3.3" });
  const ok = await call(m, { action: "login", pass: PASS }, { ip: "3.3.3.3" }); expect(ok.status === 200, `right after 3 wrong → ${ok.status}`);
  expect(failCount("3.3.3.3") === 3, `count after right one ${failCount("3.3.3.3")}`);
  for (let i = 0; i < 7; i++) { const r = await call(m, { action: "login", pass: "nope " + i }, { ip: "3.3.3.3" }); expect(r.status === 403, `wrong ${i + 4} → ${r.status}`); }
  const r = await call(m, { action: "login", pass: PASS }, { ip: "3.3.3.3" });
  expect(r.status === 429 && r.body.error === "Too many wrong passphrases. Try again in an hour." && !r.body.token, `11th → ${r.status} ${r.raw}`);
});
t("TOKEN_EXPIRED", async () => {
  full(); const m = load(), A = require(authPath); const old = A.signToken(PASS, { gen: 0, now: Date.now() - 31 * 864e5 });
  const r = await call(m, { action: "check", token: old }); expect(r.status === 401 && r.body.error === "Log in again.", `→ ${r.status} ${r.raw}`);
  expect(A.readToken(PASS, old) === null, "readToken took an expired token");
});
t("TOKEN_OTHER_PASS", async () => {
  full(); const m = load(), A = require(authPath); const other = A.signToken("another long passphrase", { gen: 0 });
  let r = await call(m, { action: "check", token: other }); expect(r.status === 401, `other pass → ${r.status}`);
  r = await call(m, { action: "check", token: "garbage.token" }); expect(r.status === 401, `garbage → ${r.status}`);
  r = await call(m, { action: "check" }); expect(r.status === 401, `none → ${r.status}`);
});
t("LOGOUT_ALL", async () => {
  full(); const m = load(); const tk = await login(m);
  let r = await call(m, { action: "check", token: tk }); expect(r.status === 200 && r.body.ok && r.body.exp > Date.now(), `check → ${r.status} ${r.raw}`);
  r = await call(m, { action: "logoutAll", token: tk }); expect(r.status === 200 && r.body.ok, `logoutAll → ${r.status}`);
  r = await call(m, { action: "check", token: tk }); expect(r.status === 401, `old token → ${r.status}`);
  const tk2 = await login(m); r = await call(m, { action: "check", token: tk2 }); expect(r.status === 200, `new login → ${r.status}`);
  expect(require(authPath).readToken(PASS, tk2).gen === 1, "gen not 1");
});
t("TOKEN_RENEW", async () => {                          // check hands back a fresh 30-day token once fewer than 7 days are left
  full(); const m = load(), A = require(authPath);
  const near = A.signToken(PASS, { gen: 0, now: Date.now() - 24 * 864e5 }), far = A.signToken(PASS, { gen: 0, now: Date.now() - 10 * 864e5 });
  let r = await call(m, { action: "check", token: near }); const tk = r.body.token && A.readToken(PASS, r.body.token);
  expect(r.status === 200 && tk && Math.abs(tk.exp - (Date.now() + 30 * 864e5)) < 60e3 && r.body.exp === tk.exp && tk.gen === 0, `6 days left → ${r.status} ${r.raw}`);
  r = await call(m, { action: "check", token: far }); expect(r.status === 200 && !r.body.token && r.body.exp === A.readToken(PASS, far).exp, `20 days left → ${r.raw}`);
});
t("PUT_GET", async () => {
  full(); const m = load(); const tk = await login(m);
  let r = await call(m, { action: "put", token: tk, trades: { "ct:live:1:9": { month: "2026-12", sym: "CT:EURUSD", net: 12.5 } }, days: { "20800": { plan: "Wait for London" } }, settings: { rules: { pairRisk: 2 } } });
  expect(r.status === 200 && r.body.ok, `put → ${r.status} ${r.raw}`);
  r = await call(m, { action: "get", token: tk, months: ["2026-12"] });
  const tr = r.body.trades && r.body.trades["ct:live:1:9"], d = r.body.days && r.body.days["20800"];
  expect(r.status === 200 && tr && tr.net === 12.5 && tr.sym === "CT:EURUSD" && d && d.plan === "Wait for London" && r.body.settings.rules.pairRisk === 2, `get → ${r.raw}`);
  r = await call(m, { action: "get", token: tk, months: ["2026-11"] }); expect(!r.body.trades["ct:live:1:9"], "trade in the wrong month");
});
t("MERGE", async () => {
  full(); const m = load(); const tk = await login(m), id = "ct:live:1:7";
  await call(m, { action: "put", token: tk, trades: { [id]: { month: "2026-12", sym: "CT:XAUUSD" } } });
  await Promise.all([
    call(m, { action: "put", token: tk, trades: { [id]: { month: "2026-12", why: "NBB at London open", _t: { why: Date.now() } } } }),
    call(m, { action: "put", token: tk, trades: { [id]: { month: "2026-12", stars: 4, _t: { stars: Date.now() } } } }),
  ]);
  await call(m, { action: "put", token: tk, trades: { [id]: { month: "2026-12", why: "older edit", _t: { why: Date.now() - 60e3 } } } });
  const r = await call(m, { action: "get", token: tk, months: ["2026-12"] }), tr = r.body.trades[id];
  expect(tr.why === "NBB at London open" && tr.stars === 4 && tr.sym === "CT:XAUUSD", `merged ${JSON.stringify(tr)}`);
});
t("OPEN_DELETE", async () => {
  full(); const m = load(); const tk = await login(m);
  await call(m, { action: "put", token: tk, open: { "ct:live:1:5": { sym: "CT:EURUSD", stop: 1.05 } }, cancelled: [{ sym: "CT:EURUSD", rules: ["pair"], at: 1, day: 20800 }] });
  let r = await call(m, { action: "get", token: tk, months: [] }); expect(r.body.open["ct:live:1:5"] && r.body.open["ct:live:1:5"].stop === 1.05 && r.body.cancelled.length === 1, `open ${r.raw}`);
  await call(m, { action: "put", token: tk, open: { "ct:live:1:5": null } });
  r = await call(m, { action: "get", token: tk, months: [] }); expect(!r.body.open["ct:live:1:5"] && r.body.cancelled.length === 1, `after null ${r.raw}`);
});
t("NO_COUNTER_ON_TOKEN", async () => {
  full(); const m = load(); const tk = await login(m); W.fail = 0;
  for (let i = 0; i < 100; i++) { const r = await call(m, { action: "check", token: tk }); expect(r.status === 200, `check ${i} → ${r.status}`); }
  expect(W.fail === 0, `counter writes ${W.fail}`);
});
t("ORIGIN", async () => {
  full(); const m = load(); let r = await call(m, { action: "login", pass: PASS }, { origin: "https://evil.example" });
  expect(r.status === 403 && !r.body.token && r.headers["access-control-allow-origin"] !== "https://evil.example", `evil → ${r.status} ${r.raw}`);
  r = await call(m, {}, { method: "OPTIONS", origin: "http://localhost:8787" }); expect(r.status === 204 && r.headers["access-control-allow-origin"] === "http://localhost:8787", `preflight → ${r.status}`);
  r = await call(m, null, { method: "GET" }); expect(r.status === 405 && r.headers["cache-control"] === "no-store", `GET → ${r.status}`);
});
t("SETUP", async () => {
  env({ FINDER_PASS: PASS }); let r = await call(load(), { action: "login", pass: PASS }); expect(r.status === 503 && /FINDER_PASS/.test(r.body.error), `no store → ${r.status}`);
  full(); process.env.FINDER_PASS = "short123"; r = await call(load(), { action: "login", pass: "short123" }); expect(r.status === 503 && /12/.test(r.body.error), `short → ${r.status}`);
});

const okOn = { redis: new Set(), blob: new Set() };
for (const be of ["redis", "blob"]) { BACKEND = be;
  for (const [name, fn] of cases) { reset(); try { await fn(); okOn[be].add(name); console.log(`ok ${be}: ${name}`); } catch (e) { console.log(`FAIL ${be}: ${name}: ${e.message}`); } } }
const both = ["PUT_GET", "MERGE"].every(n => okOn.redis.has(n) && okOn.blob.has(n));
console.log(both ? "ok REDIS_AND_BLOB" : "FAIL REDIS_AND_BLOB: PUT_GET and MERGE must pass on both stores");
