// Shared by api/journal.js and api/ct-keeper.js: the passphrase check, the signed 30-day session token, and the origin rule.
// The token is base64url JSON {iat, exp, gen} + "." + base64url HMAC-SHA256, keyed by sha256(FINDER_PASS + ":finder-session"),
// so changing FINDER_PASS ends every session; "Log out all devices" raises gen in the store. Nothing here logs.
const crypto = require("crypto");
const LOCAL = ["http://localhost:8787", "http://127.0.0.1:8787"];
const digest = s => crypto.createHash("sha256").update(String(s)).digest();
const samePass = (a, b) => crypto.timingSafeEqual(digest(a), digest(b));
const b64 = buf => Buffer.from(buf).toString("base64url");
const mac = (pass, body) => crypto.createHmac("sha256", digest(pass + ":finder-session")).update(body).digest();

function signToken(pass, { gen = 0, days = 30, now = Date.now() } = {}) {
  const body = b64(JSON.stringify({ iat: now, exp: now + days * 864e5, gen: +gen || 0 }));
  return body + "." + b64(mac(pass, body));
}
function readToken(pass, token, now = Date.now()) {
  try {
    const [body, sig] = String(token || "").split(".");
    if (!body || !sig) return null;
    const want = mac(pass, body), got = Buffer.from(sig, "base64url");
    if (got.length !== want.length || !crypto.timingSafeEqual(got, want)) return null;
    const t = JSON.parse(Buffer.from(body, "base64url").toString("utf8"));
    if (!t || !(+t.exp > now) || !Number.isFinite(+t.iat)) return null;
    return { iat: +t.iat, exp: +t.exp, gen: +t.gen || 0 };
  } catch (e) { return null; }
}
function okOrigin(req) {
  const origin = (req.headers && req.headers.origin) || "", host = (req.headers && req.headers.host) || "";
  return !origin || origin.replace(/^https?:\/\//, "") === host || LOCAL.includes(origin);
}
module.exports = { samePass, signToken, readToken, okOrigin, LOCAL };
