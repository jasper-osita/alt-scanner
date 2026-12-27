// Vercel function: the login for your trading and the journal store. POST JSON only.
// login {pass} → {token, exp} (a signed 30-day session; see api/_lib/auth.js). Every other action carries {token}:
// check (→ a fresh token too when fewer than 7 days are left), logoutAll (ends every session: raises gen), get {months} → {settings, trades, days, open, cancelled},
// put {trades?, days?, settings?, open?, cancelled?} (one batched write path). Records merge field by field: each keeps
// _t {field: ms}, and an incoming field wins when its time is the same or newer, so two devices editing different fields of
// the same trade both keep their edit. Files live under journal/ in the keeper's store: settings.json, open.json
// ({open, cancelled}), pics/<id>.json (one picture from the notes: picPut {id, type, data}, picGet {id}, picDel {ids}), trades-YYYY-MM.json and days-YYYY-MM.json, auth/gen.json. Nothing secret is logged.
const { samePass, signToken, readToken, okOrigin } = require("./_lib/auth.js");
const { storeFor, picStores } = require("./_lib/store.js");
const TRIES = 10, ALL_TRIES = 100, MAX_BODY = 1e6, MAX_CANCELLED = 500;
const PIC_ID = /^[a-z0-9]{12,40}$/, PIC_MAX = 1.5e6, PIC_HEAD = { "image/jpeg": b => b.toString("hex", 0, 3) === "ffd8ff", "image/png": b => b.toString("hex", 0, 8) === "89504e470d0a1a0a",
  "image/webp": b => b.toString("latin1", 0, 4) === "RIFF" && b.toString("latin1", 8, 12) === "WEBP" };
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

function keepState(cur, f, of) {                           // the same rule as core guardKeepState (index.html): peaks only rise, an exact day start beats an estimate, the first one stays, another account's figures are dropped
  const out = { ...f }, c = obj(cur) ? cur : {};
  for (const k of ["peak", "dayStart"]) {
    if (!(k in out) || !obj(out[k])) continue;
    const v = out[k], was = c[k];
    if (of && v.of && v.of !== of) { delete out[k]; continue; }
    if (!obj(was) || (of && was.of && was.of !== of) || (v.of && was.of && v.of !== was.of)) continue;
    if (k === "peak") out[k] = { ...v, eodBal: Math.max(+was.eodBal || 0, +v.eodBal || 0), bal: Math.max(+was.bal || 0, +v.bal || 0), eq: Math.max(+was.eq || 0, +v.eq || 0) };
    else if (String(was.key) > String(v.key) || (String(was.key) === String(v.key) && !(was.approx && !v.approx))) out[k] = was;
  }
  return out;
}
const ofRule = r => obj(r) ? `${r.venue === "mx" ? "mx" : r.acctId}:${r.start}` : null;   // which account and start a challenge's figures belong to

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
    if (p.action === "renew") {                                          // the Mac guard, once a day: a token past half its life → a fresh one
      if (Date.now() - tk.iat > (tk.exp - tk.iat) / 2) { const token = signToken(pass, { gen: tk.gen }); return send(200, { token, exp: readToken(pass, token).exp }); }
      return send(200, { token: p.token, exp: tk.exp });
    }
    /* ---- the challenge guard: rules (guard.json + a rev counter), state (guard-state.json), beats and the log (Redis only) ---- */
    if (p.action === "guardRev") { const r = (await S.read("guard-rev.json")).v; return send(200, { rev: obj(r) ? +r.rev || 0 : 0 }); }
    if (p.action === "guardGet") {
      const [g, st, rv, bt] = await Promise.all(["guard.json", "guard-state.json", "guard-rev.json", "guard-beat.json"].map(f => S.read(f)));
      return send(200, { rules: obj(g.v) ? strip(g.v) : {}, state: obj(st.v) ? strip(st.v) : {}, rev: obj(rv.v) ? +rv.v.rev || 0 : 0, beats: obj(bt.v) ? strip(bt.v) : {} });
    }
    if (p.action === "guardPut") {
      if (!obj(p.rules)) return send(400, { error: "Send the rules to change." });
      const now = Date.now(), done = await S.change("guard.json", v => mergeMap(strip(v), p.rules, now));
      if (done === null) throw fail(503, "busy");
      const rv = await S.change("guard-rev.json", v => ({ rev: (obj(v) ? +v.rev || 0 : 0) + 1 }));
      if (rv === null) throw fail(503, "busy");
      return send(200, { ok: true, rev: rv.rev });
    }
    if (p.action === "guardState") {
      if (!obj(p.state)) return send(400, { error: "Send the state to change." });
      const g = (await S.read("guard.json")).v, rules = obj(g) ? strip(g) : {};
      const now = Date.now(), done = await S.change("guard-state.json", v => {
        const cur = obj(v) ? strip(v) : {}, items = {};
        for (const [id, f0] of Object.entries(p.state)) {
          if (!obj(f0)) continue;
          const f = keepState(cur[id], f0, ofRule(rules[id]));
          if (obj(f.warned)) {                                           // the 80% heads-ups already given: both guards', the latest six
            const all = { ...(obj(cur[id]) && obj(cur[id].warned) ? cur[id].warned : {}), ...f.warned };
            f.warned = Object.fromEntries(Object.keys(all).sort().slice(-6).map(k => [k, all[k]]));
          }
          if (Array.isArray(f.hits)) {                                   // hits: one per id, whoever wrote it first
            const seen = new Map(((obj(cur[id]) && Array.isArray(cur[id].hits)) ? cur[id].hits : []).filter(obj).map(h => [h.id, h]));
            f.hits.filter(h => obj(h) && h.id && !seen.has(h.id)).forEach(h => seen.set(h.id, h));
            items[id] = { ...f, hits: [...seen.values()].slice(-100) };
          } else items[id] = f;
        }
        return mergeMap(cur, items, now);
      });
      if (done === null) throw fail(503, "busy");
      if (Object.values(p.state).some(f => obj(f) && "blocked" in f)) {    // a block or an unblock moves the rev: the other guard re-reads within a minute
        const rv = await S.change("guard-rev.json", v => ({ rev: (obj(v) ? +v.rev || 0 : 0) + 1 }));
        if (rv === null) throw fail(503, "busy");
      }
      return send(200, { ok: true });
    }
    if (p.action === "guardBeat") {
      if (S.kind !== "redis") return send(503, { error: "The always-on guard needs Upstash Redis." });   // a write every 30 s: too many for Blob
      const who = p.who === "mac" ? "mac" : p.who === "finder" ? "finder" : null; if (!who) return send(400, { error: "Who is beating?" });
      const beat = { at: Math.min(+p.at || Date.now(), Date.now() + 60e3) }; if (p.ver) beat.ver = String(p.ver).slice(0, 40); if (p.needsLogin) beat.needsLogin = true;
      const jobs = [S.change("guard-beat.json", v => ({ ...(obj(v) ? strip(v) : {}), [who]: beat }))];
      const lines = (Array.isArray(p.log) ? p.log : []).filter(obj).slice(-200).map(l => ({ at: +l.at || Date.now(), id: String(l.id || "").slice(0, 80), text: String(l.text || "").slice(0, 300), by: who }));
      if (lines.length) jobs.push(S.change("guard-log.json", v => ({ log: [...(obj(v) && Array.isArray(v.log) ? v.log : []), ...lines].slice(-200) })));
      if ((await Promise.all(jobs)).some(x => x === null)) throw fail(503, "busy");
      return send(200, { ok: true });
    }
    if (p.action === "guardLog") {
      const v = (await S.read("guard-log.json")).v, since = +p.since || 0;
      return send(200, { log: (obj(v) && Array.isArray(v.log) ? v.log : []).filter(l => +l.at > since) });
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
          cancelled: [...new Map([...(Array.isArray(o.cancelled) ? o.cancelled : []), ...cancelled].map(c => [`${c.at}|${c.sym}`, c])).values()].slice(-MAX_CANCELLED) };   // one per ask: a retried put or the leave-page beacon sends it again
      }));
      const done = await Promise.all(jobs);
      if (done.some(x => x === null)) throw fail(503, "busy");
      return send(200, { ok: true });
    }
    if (p.action === "picPut") {                                        // what a file is comes from its first bytes, not from what the request calls it
      if (!PIC_ID.test(p.id || "")) return send(400, { error: "The picture has no id." });
      const ok = Object.prototype.hasOwnProperty.call(PIC_HEAD, p.type) && typeof p.data === "string" && p.data.length <= PIC_MAX * 4 / 3 + 4 && /^[A-Za-z0-9+/]+={0,2}$/.test(p.data) && Buffer.from(p.data, "base64");
      if (!ok || ok.length > PIC_MAX || !PIC_HEAD[p.type](ok)) return send(400, { error: "That isn't a picture your journal can keep (JPEG, PNG or WebP, up to 1.5 MB)." });
      await picStores()[0].write(p.id + ".json", { type: p.type, data: p.data });
      return send(200, { ok: true });
    }
    if (p.action === "picGet") {
      if (!PIC_ID.test(p.id || "")) return send(400, { error: "The picture has no id." });
      for (const s of picStores()) { const v = (await s.read(p.id + ".json")).v; if (obj(v) && v.data) return send(200, { type: v.type, data: v.data }); }
      return send(404, { error: "This picture isn't in your journal." });
    }
    if (p.action === "picDel") {
      const ids = (Array.isArray(p.ids) ? p.ids : []).filter(x => PIC_ID.test(x)).slice(0, 100);
      await Promise.all(picStores().flatMap(s => ids.map(x => s.del(x + ".json"))));
      return send(200, { ok: true });
    }
    return send(400, { error: "Unknown action." });
  } catch (e) {
    return send(503, { error: "Your journal store didn't answer. Try again in a minute." });
  }
};
