import http from 'node:http';
import { randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { appendFile, mkdir } from 'node:fs/promises';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { config, isOptedOut } from './lib/config.js';
import { normalizeDomain } from './lib/domain.js';
import { scan as realScan } from './lib/scan.js';
import { publicView } from './lib/checks.js';
import { contactHtml, homePage, reportHtml, scannerPage } from './lib/render.js';

const HOUR = 3600e3;
const asset = (n) => readFileSync(new URL(`./public/${n}`, import.meta.url));
const HEADERS = {
  'content-security-policy': "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
  'x-content-type-options': 'nosniff', 'referrer-policy': 'no-referrer',
  'strict-transport-security': 'max-age=31536000',
};

export function createApp({ scan = realScan, dataDir = config.dataDir, scansPerHour = 10, maxActive = 5 } = {}) {
  const scans = new Map(); // domain -> { id, at, promise, result }
  const hits = new Map();
  let active = 0;

  function limited(kind, ip, max) {
    const now = Date.now(), key = `${kind} ${ip}`;
    if (hits.size > 10_000) for (const [k, v] of hits) if (v.at(-1) < now - HOUR) hits.delete(k);
    const recent = (hits.get(key) || []).filter((t) => t > now - HOUR);
    if (recent.length >= max) return true;
    hits.set(key, [...recent, now]);
    return false;
  }

  async function getScan(domain) {
    for (const [k, v] of scans) if (v.at < Date.now() - 6 * HOUR) scans.delete(k);
    if (scans.has(domain)) return scans.get(domain);
    if (active >= maxActive) throw Object.assign(new Error(), { code: 'BUSY' });
    active++;
    const entry = { id: randomUUID(), at: Date.now() };
    entry.promise = scan(domain).then((r) => { entry.result = publicView(r); }).finally(() => { active--; });
    scans.set(domain, entry);
    entry.promise.catch(() => scans.delete(domain));
    return entry;
  }

  async function readJson(req) {
    if (!/^application\/json\b/.test(req.headers['content-type'] || '')) throw Object.assign(new Error(), { code: 'BAD' });
    let body = '';
    for await (const c of req) { body += c; if (body.length > 5000) throw Object.assign(new Error(), { code: 'BAD' }); }
    try {
      const v = JSON.parse(body);
      if (v && typeof v === 'object') return v;
    } catch { /* handled below */ }
    throw Object.assign(new Error(), { code: 'BAD' });
  }

  async function handle(req, res) {
    const send = (status, type, body) => { res.writeHead(status, { ...HEADERS, 'content-type': type, 'cache-control': 'no-store' }); res.end(body); };
    const json = (status, v) => send(status, 'application/json', JSON.stringify(v));
    const path = req.url.split('?')[0];
    // The last entry is the one our own proxy added; earlier ones can be forged.
    const ip = (config.trustProxy && req.headers['x-forwarded-for']?.split(',').at(-1).trim()) || req.socket.remoteAddress;
    try {
      if (req.method === 'GET') {
        if (path === '/') return send(200, 'text/html; charset=utf-8', homePage());
        if (path === '/scanner') return send(200, 'text/html; charset=utf-8', scannerPage());
        if (path === '/style.css') return send(200, 'text/css', asset('style.css'));
        if (path === '/app.js') return send(200, 'text/javascript', asset('app.js'));
        if (path === '/healthz') return send(200, 'text/plain', 'ok');
      }
      if (req.method === 'POST' && path === '/api/scan') {
        const domain = normalizeDomain((await readJson(req)).domain);
        if (!domain) return json(400, { error: 'Enter a website address such as yourcompany.com.' });
        if (isOptedOut(domain)) return json(403, { error: 'The owner of this domain has asked us not to scan it.' });
        if (limited('scan', ip, scansPerHour)) return json(429, { error: 'You have reached the hourly scan limit. Try again later.' });
        const entry = await getScan(domain);
        await entry.promise;
        return json(200, { id: entry.id, html: reportHtml(entry.result) });
      }
      if (req.method === 'POST' && path === '/api/unlock') {
        const { id, email, marketing } = await readJson(req);
        const entry = [...scans.values()].find((s) => s.id === id && s.result);
        if (!entry) return json(404, { error: 'That scan has expired. Run it again.' });
        if (typeof email !== 'string' || email.length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return json(400, { error: 'Enter a valid email address.' });
        if (limited('unlock', ip, 20)) return json(429, { error: 'Too many requests. Try again later.' });
        await mkdir(dataDir, { recursive: true });
        const lead = { at: new Date().toISOString(), email, marketing: marketing === true, domain: entry.result.domain, grade: entry.result.grade, score: entry.result.score };
        await appendFile(join(dataDir, 'leads.jsonl'), JSON.stringify(lead) + '\n', { mode: 0o600 });
        return json(200, { html: reportHtml(entry.result, { full: true }) + contactHtml() });
      }
      return send(404, 'text/plain', 'Not found');
    } catch (e) {
      if (e.code === 'BAD') return json(400, { error: 'The request could not be read.' });
      if (e.code === 'BUSY') return json(503, { error: 'Too many scans are running. Try again in a minute.' });
      if (e.code === 'NO_DOMAIN') return json(404, { error: 'We could not find that domain. Check the spelling.' });
      console.error(e);
      return json(500, { error: 'The scan did not finish. Try again.' });
    }
  }
  return http.createServer(handle);
}

if (import.meta.url === pathToFileURL(process.argv[1] || '').href) {
  if (!config.contactEmail || !config.publicUrl) console.warn('Set CONTACT_EMAIL and PUBLIC_URL before going live: site owners need a way to identify you and opt out.');
  createApp().listen(config.port, () => console.log(`${config.brand} is running on http://localhost:${config.port}`));
}
