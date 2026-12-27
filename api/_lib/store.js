// A small JSON store over the project's private Vercel Blob store, or Upstash Redis when that is connected (same env vars as the
// keeper). read(path) → {v, etag}; write(path, v, etag) → false on a conflict (etag: only if unchanged, "new": only if absent,
// undefined: always); change(path, fn) = read-modify-write until nobody else wrote in between; count/uncount = expiring
// attempt counters; del(path) = gone (missing is fine). picStores() = where pictures go: Blob first (Redis is for small values), then Redis. Blob uses create-only and ETag writes; Redis keeps a _rev number inside the JSON and swaps with a Lua script.
const HOUR = 3600e3;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const storeErr = () => new Error("store");
const fkey = k => "fail/" + String(k).replace(/[^a-z0-9.]/gi, "_");

function retry(read, write) {
  return async (path, fn) => {
    for (let i = 0; i < 12; i++) {
      const cur = await read(path), next = fn(cur.v);
      if (await write(path, next, cur.etag == null ? "new" : cur.etag)) return next;
      await sleep(20 + Math.random() * 60 * (i + 1));
    }
    return null;
  };
}

function redisStore(url, token, prefix, old) {            // old: the Blob store used before Redis was connected; a key Redis lacks is copied from it once
  const R = async (...cmd) => {
    const r = await fetch(url, { method: "POST", headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" }, body: JSON.stringify(cmd.map(String)) });
    const j = await r.json().catch(() => ({})); if (!r.ok || j.error) throw storeErr(); return j.result;
  };
  const CAS = "local c = redis.call('get', KEYS[1]); local r = 0 " +
    "if c then local ok, j = pcall(cjson.decode, c); if ok and type(j) == 'table' and j._rev then r = tonumber(j._rev) end end " +
    "if r ~= tonumber(ARGV[1]) then return 0 end redis.call('set', KEYS[1], ARGV[2]); return 1";
  const read = async (path, moved) => {
    const s = await R("GET", prefix + path);
    if (s == null) { if (old && !moved) { const b = await old.read(path).catch(() => ({ v: null })); if (b.v != null) { await write(path, b.v, "new"); return read(path, true); } } return { v: null, etag: null }; }
    let v = null; try { v = JSON.parse(s); } catch (e) {}
    return { v, etag: v && typeof v === "object" ? +v._rev || 0 : 0 };
  };
  const write = async (path, v, etag) => {
    if (etag === undefined) { await R("SET", prefix + path, JSON.stringify(v)); return true; }
    const rev = etag === "new" ? 0 : +etag || 0, body = v && typeof v === "object" && !Array.isArray(v) ? { ...v, _rev: rev + 1 } : v;
    return (await R("EVAL", CAS, 1, prefix + path, rev, JSON.stringify(body))) === 1;
  };
  return { kind: "redis", read, write, change: retry(read, write), del: path => R("DEL", prefix + path),
    count: async k => { await R("SET", prefix + fkey(k), "0", "EX", HOUR / 1000, "NX"); return R("INCR", prefix + fkey(k)); },
    uncount: k => R("DECR", prefix + fkey(k)) };
}

function blobStore(prefix) {
  const B = globalThis.__JOURNAL_BLOB__ || require("@vercel/blob");
  const read = async path => {
    let r; try { r = await B.get(prefix + path, { access: "private", useCache: false }); } catch (e) { if (e && e.name === "BlobNotFoundError") return { v: null, etag: null }; throw storeErr(); }
    if (!r || r.statusCode !== 200) return { v: null, etag: null };
    let v = null; try { v = JSON.parse(await new Response(r.stream).text()); } catch (e) {}
    return { v, etag: r.blob.etag };
  };
  const write = async (path, v, etag) => {
    const o = { access: "private", contentType: "application/json", addRandomSuffix: false, cacheControlMaxAge: 60 };
    if (etag === undefined) o.allowOverwrite = true; else if (etag !== "new") o.ifMatch = etag;
    try { await B.put(prefix + path, JSON.stringify(v), o); return true; }
    catch (e) { if (e && (e.name === "BlobPreconditionFailedError" || /exist/i.test(e.message || ""))) return false; throw storeErr(); }
  };
  const change = retry(read, write), fpath = k => fkey(k) + ".json";
  const del = async path => { try { await B.del(prefix + path); } catch (e) { if (!e || e.name !== "BlobNotFoundError") throw storeErr(); } };
  return { kind: "blob", read, write, change, del,
    count: async k => { const n = await change(fpath(k), v => v && v.until > Date.now() ? { n: v.n + 1, until: v.until } : { n: 1, until: Date.now() + HOUR }); return n ? n.n : Infinity; },
    uncount: k => change(fpath(k), v => v && v.until > Date.now() ? { n: Math.max(0, v.n - 1), until: v.until } : { n: 0, until: Date.now() + HOUR }) };
}

const conf = () => ({ url: process.env.KV_REST_API_URL || process.env.UPSTASH_REDIS_REST_URL, token: process.env.KV_REST_API_TOKEN || process.env.UPSTASH_REDIS_REST_TOKEN,
  blob: process.env.BLOB_STORE_ID || process.env.BLOB_READ_WRITE_TOKEN });
function storeFor(prefix = "journal/") {
  const { url, token, blob } = conf();
  if (url && token) return redisStore(url, token, prefix, blob ? blobStore(prefix) : null);
  if (blob) return blobStore(prefix);
  return null;
}
function picStores(prefix = "journal/pics/") { const { url, token, blob } = conf(); return [blob ? blobStore(prefix) : null, url && token ? redisStore(url, token, prefix, null) : null].filter(Boolean); }
module.exports = { storeFor, picStores };
