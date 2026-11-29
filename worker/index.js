// Światło — serwer przypomnień (Web Push) na Cloudflare Workers.
// Trzyma subskrypcje w KV i co minutę wysyła przypomnienie tym, którym wypada godzina.

const ALLOWED = ['https://qerno.github.io'];
const SUBJECT = 'https://qerno.github.io/swiatlo/';
const enc = new TextEncoder();

const b64u = buf => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const ub64 = s => { s = s.replace(/-/g, '+').replace(/_/g, '/'); while (s.length % 4) s += '='; return Uint8Array.from(atob(s), c => c.charCodeAt(0)); };
const cat = (...a) => { const o = new Uint8Array(a.reduce((n, x) => n + x.length, 0)); let i = 0; for (const x of a) { o.set(x, i); i += x.length; } return o; };

async function hmac(key, data) {
  const k = await crypto.subtle.importKey('raw', key, { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return new Uint8Array(await crypto.subtle.sign('HMAC', k, data));
}
const hkdf = async (salt, ikm, info, len) => (await hmac(await hmac(salt, ikm), cat(info, new Uint8Array([1])))).slice(0, len);

// RFC 8291 (aes128gcm)
export async function encryptPayload(sub, payload) {
  const uaPub = ub64(sub.keys.p256dh), auth = ub64(sub.keys.auth);
  const as = await crypto.subtle.generateKey({ name: 'ECDH', namedCurve: 'P-256' }, true, ['deriveBits']);
  const asPub = new Uint8Array(await crypto.subtle.exportKey('raw', as.publicKey));
  const uaKey = await crypto.subtle.importKey('raw', uaPub, { name: 'ECDH', namedCurve: 'P-256' }, false, []);
  const secret = new Uint8Array(await crypto.subtle.deriveBits({ name: 'ECDH', public: uaKey }, as.privateKey, 256));
  const ikm = await hkdf(auth, secret, cat(enc.encode('WebPush: info\0'), uaPub, asPub), 32);
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const cek = await hkdf(salt, ikm, enc.encode('Content-Encoding: aes128gcm\0'), 16);
  const nonce = await hkdf(salt, ikm, enc.encode('Content-Encoding: nonce\0'), 12);
  const key = await crypto.subtle.importKey('raw', cek, 'AES-GCM', false, ['encrypt']);
  const ct = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv: nonce }, key, cat(enc.encode(payload), new Uint8Array([2]))));
  const rs = new Uint8Array([0, 0, 16, 0]);
  return cat(salt, rs, new Uint8Array([asPub.length]), asPub, ct);
}

async function vapidKeys(env) {
  let v = await env.SUBS.get('vapid', 'json');
  if (!v) {
    const kp = await crypto.subtle.generateKey({ name: 'ECDSA', namedCurve: 'P-256' }, true, ['sign', 'verify']);
    v = { priv: await crypto.subtle.exportKey('jwk', kp.privateKey), pub: b64u(await crypto.subtle.exportKey('raw', kp.publicKey)) };
    await env.SUBS.put('vapid', JSON.stringify(v));
  }
  return v;
}

async function vapidHeader(env, endpoint) {
  const v = await vapidKeys(env);
  const key = await crypto.subtle.importKey('jwk', v.priv, { name: 'ECDSA', namedCurve: 'P-256' }, false, ['sign']);
  const head = b64u(enc.encode(JSON.stringify({ typ: 'JWT', alg: 'ES256' })));
  const body = b64u(enc.encode(JSON.stringify({ aud: new URL(endpoint).origin, exp: Math.floor(Date.now() / 1000) + 12 * 3600, sub: SUBJECT })));
  const sig = b64u(await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, key, enc.encode(head + '.' + body)));
  return `vapid t=${head}.${body}.${sig}, k=${v.pub}`;
}

async function sendPush(env, sub, msg) {
  const body = await encryptPayload(sub, JSON.stringify(msg));
  const r = await fetch(sub.endpoint, {
    method: 'POST',
    headers: { Authorization: await vapidHeader(env, sub.endpoint), 'Content-Encoding': 'aes128gcm', 'Content-Type': 'application/octet-stream', TTL: '3600', Urgency: 'high' },
    body,
  });
  return r.status;
}

const localNow = tz => {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(new Date()).map(x => [x.type, x.value]));
  return { date: `${p.year}-${p.month}-${p.day}`, hm: `${p.hour}:${p.minute}` };
};
const idxKey = (tz, hm) => `t:${tz}:${hm}`;
async function idxEdit(env, key, id, add) {
  const list = (await env.SUBS.get(key, 'json')) || [];
  const next = add ? [...new Set([...list, id])] : list.filter(x => x !== id);
  if (next.length) await env.SUBS.put(key, JSON.stringify(next)); else await env.SUBS.delete(key);
}

const MESSAGES = [
  'Znajdź chwilę ciszy i weź różaniec do ręki.',
  'Maryja czeka. Kilkanaście minut modlitwy z lektorem.',
  'Pomódl się dziś w intencji swoich bliskich.',
  'Dzisiejsze tajemnice już czekają.',
];

async function tick(env) {
  const tzs = (await env.SUBS.get('tzs', 'json')) || [];
  for (const tz of tzs) {
    const { date, hm } = localNow(tz);
    const ids = (await env.SUBS.get(idxKey(tz, hm), 'json')) || [];
    for (const id of ids) {
      const rec = await env.SUBS.get('s:' + id, 'json');
      if (!rec) { await idxEdit(env, idxKey(tz, hm), id, false); continue; }
      if (rec.prayed === date) continue;
      try {
        const st = await sendPush(env, rec.sub, { title: 'Czas na różaniec', body: MESSAGES[Math.floor(Math.random() * MESSAGES.length)], url: './index.html#dzis' });
        if (st === 404 || st === 410) { await env.SUBS.delete('s:' + id); await idxEdit(env, idxKey(tz, hm), id, false); }
      } catch (e) { /* spróbujemy jutro */ }
    }
  }
}

function cors(req) {
  const o = req.headers.get('Origin') || '';
  return { 'Access-Control-Allow-Origin': ALLOWED.includes(o) || o.startsWith('http://127.0.0.1') ? o : ALLOWED[0], 'Access-Control-Allow-Methods': 'GET,POST,OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type', Vary: 'Origin' };
}
const json = (req, data, status = 200) => new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json', ...cors(req) } });

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (req.method === 'OPTIONS') return new Response(null, { headers: cors(req) });
    try {
      if (url.pathname === '/api/key') return json(req, { key: (await vapidKeys(env)).pub });
      if (req.method !== 'POST') return json(req, { ok: true, name: 'swiatlo-push' });
      const b = await req.json();
      const id = String(b.id || '').slice(0, 64);
      if (!/^[a-z0-9-]{8,64}$/i.test(id)) return json(req, { error: 'id' }, 400);
      const old = await env.SUBS.get('s:' + id, 'json');
      if (url.pathname === '/api/sub') {
        if (!b.sub || !b.sub.endpoint || !b.sub.keys) return json(req, { error: 'sub' }, 400);
        const tz = typeof b.tz === 'string' && b.tz.length < 64 ? b.tz : 'Europe/Warsaw';
        const hm = /^\d\d:\d\d$/.test(b.time) ? b.time : '20:00';
        if (old) await idxEdit(env, idxKey(old.tz, old.hm), id, false);
        await env.SUBS.put('s:' + id, JSON.stringify({ sub: b.sub, tz, hm, prayed: old ? old.prayed : null }));
        await idxEdit(env, idxKey(tz, hm), id, true);
        const tzs = (await env.SUBS.get('tzs', 'json')) || [];
        if (!tzs.includes(tz)) await env.SUBS.put('tzs', JSON.stringify([...tzs, tz]));
        return json(req, { ok: true });
      }
      if (url.pathname === '/api/unsub') {
        if (old) { await idxEdit(env, idxKey(old.tz, old.hm), id, false); await env.SUBS.delete('s:' + id); }
        return json(req, { ok: true });
      }
      if (url.pathname === '/api/prayed') {
        if (old) { old.prayed = String(b.date || '').slice(0, 10); await env.SUBS.put('s:' + id, JSON.stringify(old)); }
        return json(req, { ok: true });
      }
      if (url.pathname === '/api/test') {
        if (!old) return json(req, { error: 'brak subskrypcji' }, 404);
        const st = await sendPush(env, old.sub, { title: 'Światło', body: 'Powiadomienia działają. Do zobaczenia przy różańcu!', url: './index.html#dzis' });
        return json(req, { ok: st < 300, status: st });
      }
      return json(req, { error: 'not found' }, 404);
    } catch (e) {
      return json(req, { error: String(e) }, 500);
    }
  },
  async scheduled(event, env, ctx) { ctx.waitUntil(tick(env)); },
};
