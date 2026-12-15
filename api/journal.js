// Vercel function: the login for your trading and the journal store. POST JSON only.
// login {pass} → {token, exp} (a signed 30-day session; see api/_lib/auth.js). Every other action carries {token}:
// check (→ a fresh token too when fewer than 7 days are left), logoutAll (ends every session: raises gen), get {months} → {settings, trades, days, open, cancelled},
// put {trades?, days?, settings?, open?, cancelled?} (one batched write path). Records merge field by field: each keeps
// _t {field: ms}, and an incoming field wins when its time is the same or newer, so two devices editing different fields of
// the same trade both keep their edit. Files live under journal/ in the keeper's store: settings.json, open.json
// ({open, cancelled}), trades-YYYY-MM.json and days-YYYY-MM.json, auth/gen.json. Nothing secret is logged.
const { samePass, signToken, readToken, okOrigin } = require("./_lib/auth.js");
const { storeFor } = require("./_lib/store.js");
const TRIES = 10, ALL_TRIES = 100, MAX_BODY = 1e6, MAX_CANCELLED = 500;
const MONTH = /^\d{4}-\d{2}$/;
const fail = (code, msg) => Object.assign(new Error(msg), { code });
const obj = v => v && typeof v === "object" && !Array.isArray(v);
const strip = r => { if (!obj(r)) return r; const { _rev, ...rest } = r; return rest; };
const dayMonth = key => { const n = +key; return Number.isFinite(n) && n > 0 ? new Date(n * 864e5).toISOString().slice(0, 7) : null; };

function mergeRec(cur, fields, now) {                       // field by field; the newer edit of a field wins, ties go to the incoming one
  const rec = obj(cur) ? { ...cur, _t: { ...(cur._t || {}) } } : { _t: {} }, ts = obj(fields._t) ? fields._t : {};
  for (const [f, v] of Object.entries(fields)) {
    if (f === "_t" || f === "_rev") continue;
    const t = Number.isFinite(+ts[f]) && +ts[f] > 0 ? Math.min(+ts[f], now + 864e5) : now;
    if (!(rec._t[f] > t)) { rec[f] = v; rec._t[f] = t; }
  }
  return rec;
}
const mergeMap = (map, items, now) => {
  const next = obj(map) ? { ...map } : {};
  for (const [id, fields] of Object.entries(items)) {
    if (fields === null) { delete next[id]; continue; }
    if (obj(fields)) next[id] = mergeRec(next[id], fields, now);
  }
  return next;
};

async function getGen(S) { const g = (await S.read("auth/gen.json")).v; return obj(g) ? +g.gen || 0 : 0; }

module.exports = async (req, res) => {
  res.setHeader("Cache-Control", "no-store");
  const origin = (req.headers && req.headers.origin) || "", allowed = okOrigin(req);
  if (origin && allowed) {
    res.setHeader("Access-Control-Allow-Origin", origin); res.setHeader("Vary", "Origin");
    res.setHeader("Access-Control-Allow-Methods", "POST, OPTIONS"); res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  }
  const send = (code, o) => { res.statusCode = code; res.setHeader("Content-Type", "application/json"); res.end(JSON.stringify(o)); };
  if (req.method === "OPTIONS") { res.statusCode = allowed ? 204 : 403; return res.end(); }
  if (req.method !== "POST") { res.statusCode = 405; return res.end(); }
  if (!allowed) return send(403, { error: "This page isn't allowed to use your journal." });
  const S = storeFor("journal/"), pass = process.env.FINDER_PASS || "";
  if (!S) return send(503, { error: "Your journal isn't set up yet: connect a Blob store (or the Upstash Redis store) to this Vercel project and set FINDER_PASS." });
  if (pass.length < 12) return send(503, { error: "Set FINDER_PASS in Vercel to a passphrase of 12 or more characters." });
  let p = null; try { p = req.body; if (typeof p === "string") { if (p.length > MAX_BODY) throw 0; p = JSON.parse(p); } } catch (e) { p = null; }
  if (!obj(p)) return send(400, { error: "The request was incomplete." });
  try {
    if (p.action === "login") {
      let ip = String((req.headers && req.headers["x-forwarded-for"]) || "").split(",")[0].trim() || (req.socket && req.socket.remoteAddress) || "?";
      if (ip.includes(":") && !ip.includes(".")) ip = ip.split(":").slice(0, 4).join(":") + "::/64";
      const n = await S.count(ip), all = await S.count("*");             // counted first, given back when the passphrase is right
      if (n > TRIES || all > ALL_TRIES) return send(429, { error: "Too many wrong passphrases. Try again in an hour." });
      if (!samePass(p.pass || "", pass)) return send(403, { error: "That passphrase didn't work." });
      await S.uncount(ip); await S.uncount("*");
      const token = signToken(pass, { gen: await getGen(S) });
      return send(200, { token, exp: readToken(pass, token).exp });
    }
    const tk = readToken(pass, p.token);                                // a token never touches the attempt counters
    if (!tk || tk.gen !== (await getGen(S))) return send(401, { error: "Log in again." });
    if (p.action === "check") {                                         // fewer than 7 days left: a fresh 30-day token (a signature, no store write)
      if (tk.exp - Date.now() < 7 * 864e5) { const token = signToken(pass, { gen: tk.gen }); return send(200, { ok: true, token, exp: readToken(pass, token).exp }); }
      return send(200, { ok: true, exp: tk.exp });
    }
    if (p.action === "logoutAll") {
      const g = await S.change("auth/gen.json", v => ({ gen: (obj(v) ? +v.gen || 0 : 0) + 1 }));
      if (!g) throw fail(503, "busy");
      return send(200, { ok: true });
    }
    if (p.action === "get") {
      const months = (Array.isArray(p.months) ? p.months : []).filter(m => MONTH.test(m)).slice(0, 36);
      const [st, op, ...files] = await Promise.all([S.read("settings.json"), S.read("open.json"),
        ...months.map(m => S.read(`trades-${m}.json`)), ...months.map(m => S.read(`days-${m}.json`))]);
      const trades = {}, days = {};
      files.forEach((f, i) => { const into = i < months.length ? trades : days; if (obj(f.v)) for (const [k, r] of Object.entries(strip(f.v))) into[k] = r; });
      const o = obj(op.v) ? op.v : {};
      return send(200, { settings: strip(obj(st.v) ? st.v : {}), trades, days, open: obj(o.open) ? o.open : {}, cancelled: Array.isArray(o.cancelled) ? o.cancelled : [] });
    }
    if (p.action === "put") {
      const now = Date.now(), jobs = [], tBy = {}, dBy = {};
      if (obj(p.trades)) for (const [id, f] of Object.entries(p.trades)) {
        if (!obj(f) || !MONTH.test(f.month || "")) return send(400, { error: "A trade needs its month." });
        (tBy[f.month] = tBy[f.month] || {})[id] = f;
      }
      if (obj(p.days)) for (const [k, f] of Object.entries(p.days)) {
        const m = dayMonth(k); if (!m || !obj(f)) return send(400, { error: "A day needs its key." });
        (dBy[m] = dBy[m] || {})[k] = f;
      }
      for (const [m, items] of Object.entries(tBy)) jobs.push(S.change(`trades-${m}.json`, v => mergeMap(strip(v), items, now)));
      for (const [m, items] of Object.entries(dBy)) jobs.push(S.change(`days-${m}.json`, v => mergeMap(strip(v), items, now)));
      if (obj(p.settings)) jobs.push(S.change("settings.json", v => mergeRec(strip(v), p.settings, now)));
      const cancelled = Array.isArray(p.cancelled) ? p.cancelled.filter(obj).slice(0, 100) : [];
      if (obj(p.open) || cancelled.length) jobs.push(S.change("open.json", v => {
        const o = obj(v) ? v : {};
        return { open: obj(p.open) ? mergeMap(o.open, p.open, now) : (obj(o.open) ? o.open : {}),
          cancelled: [...(Array.isArray(o.cancelled) ? o.cancelled : []), ...cancelled].slice(-MAX_CANCELLED) };
      }));
      const done = await Promise.all(jobs);
      if (done.some(x => x === null)) throw fail(503, "busy");
      return send(200, { ok: true });
    }
    return send(400, { error: "Unknown action." });
  } catch (e) {
    return send(503, { error: "Your journal store didn't answer. Try again in a minute." });
  }
};
