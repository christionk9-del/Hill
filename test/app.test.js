import { test } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import { mkdtemp, readFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { normalizeDomain } from '../lib/domain.js';
import { createClient, isPublicIp } from '../lib/net.js';
import { robotsBlocksHome } from '../lib/collect.js';
import { scan } from '../lib/scan.js';
import { publicView } from '../lib/checks.js';
import { standaloneReport } from '../lib/render.js';
import { createApp } from '../server.js';

const err = (code) => Object.assign(new Error(code), { code });
const by = (r, id) => r.checks.find((c) => c.id === id);
const NOW = Date.now();

function fakes({ txt = {}, mx = [{ exchange: 'mx.acme.com' }], caa = [], pages = {}, dnsError } = {}) {
  const get = async (url) => {
    const p = pages[url];
    if (!p) throw err('ENOTFOUND');
    if (p instanceof Error) throw p;
    return { url, status: 200, headers: {}, body: '', complete: true, tls: { validTo: new Date(NOW + 90 * 864e5).toUTCString() }, ...p };
  };
  const some = (v) => { if (dnsError) throw err(dnsError); if (!v?.length) throw err('ENODATA'); return v; };
  return {
    client: { get, follow: get },
    resolver: {
      resolveTxt: async (n) => some(txt[n]?.map((t) => [t])),
      resolveMx: async () => some(mx), resolveCaa: async () => some(caa),
    },
  };
}
const strong = {
  txt: { 'acme.com': ['v=spf1 -all'], '_dmarc.acme.com': ['v=DMARC1; p=reject'], '_mta-sts.acme.com': ['v=STSv1; id=1'] },
  caa: [{ issue: 'letsencrypt.org' }],
  pages: {
    'https://acme.com/': { headers: { 'strict-transport-security': 'max-age=31536000', 'content-security-policy': "script-src 'self'; frame-ancestors 'none'" }, body: '<html>' },
    'http://acme.com/': { status: 301, headers: { location: 'https://acme.com/' } },
    'https://acme.com/robots.txt': { body: 'User-agent: GPTBot\nDisallow: /' },
    'https://acme.com/.well-known/security.txt': { body: 'Contact: mailto:s@acme.com' },
  },
};

test('domain input', () => {
  for (const [i, o] of [['https://www.Acme.com/x?y', 'acme.com'], ['me@acme.co.uk', 'acme.co.uk'], ['bücher.de', 'xn--bcher-kva.de'], ['www.com', 'www.com']]) assert.equal(normalizeDomain(i), o);
  for (const i of ['127.0.0.1', '0x7f.1', '2130706433', '[::1]', 'localhost', 'a.internal', 'acme', '', null, 'a b.com', '<b>.com']) assert.equal(normalizeDomain(i), null, String(i));
});

test('only public addresses are allowed', () => {
  for (const ip of ['127.0.0.1', '10.1.1.1', '169.254.169.254', '192.168.0.1', '100.64.0.1', '0.0.0.0', '::1', 'fd00::1', 'fe80::1', '::ffff:127.0.0.1', '2002:7f00:1::', '64:ff9b::7f00:1']) assert.equal(isPublicIp(ip), false, ip);
  for (const ip of ['8.8.8.8', '2606:4700::1111']) assert.equal(isPublicIp(ip), true, ip);
});

test('the client refuses private targets, including after a redirect', async (t) => {
  const srv = http.createServer((q, s) => {
    if (q.headers.host.startsWith('good')) { s.writeHead(302, { location: q.url === '/ip' ? 'http://127.0.0.1/' : 'http://evil.com/' }); return s.end(); }
    s.end('x'.repeat(5000));
  }).listen(0, '127.0.0.1');
  await new Promise((r) => srv.once('listening', r));
  t.after(() => srv.close());
  const ports = { 'http:': srv.address().port };
  const blocked = { code: 'EBLOCKED' };
  await assert.rejects(createClient().get('http://127.0.0.1/'), blocked);
  await assert.rejects(createClient().get('http://acme.com:8080/'), blocked);
  await assert.rejects(createClient({ lookup: (h, o, cb) => cb(null, [{ address: '127.0.0.1', family: 4 }]) }).get('http://acme.com/'), blocked);
  const lookup = (h, o, cb) => cb(null, [{ address: h === 'evil.com' ? '10.0.0.1' : '127.0.0.1', family: 4 }]);
  const c = createClient({ lookup, ports, allowIp: (ip) => ip === '127.0.0.1' });
  await assert.rejects(c.follow('http://good.com/'), blocked);
  await assert.rejects(c.follow('http://good.com/ip'), blocked);
  const big = await c.get('http://big.com/', { maxBytes: 100 });
  assert.equal(big.body.length, 100);
  assert.equal(big.complete, false);
});

test('robots rules', () => {
  assert.equal(robotsBlocksHome('User-agent: *\nDisallow: /'), true);
  assert.equal(robotsBlocksHome('User-agent: *\nDisallow: /admin'), false);
  assert.equal(robotsBlocksHome('User-agent: GPTBot\nDisallow: /'), false);
  assert.equal(robotsBlocksHome('User-agent: *\nAllow: /\n\nUser-agent: OutsideViewScanner\nDisallow: /'), true);
  assert.equal(robotsBlocksHome('User-agent: *\nDisallow: /\n\nUser-agent: OutsideViewScanner\nDisallow:'), false);
});

test('strong and weak companies', async () => {
  const good = await scan('acme.com', fakes(strong));
  assert.equal(good.score, 100);
  const bad = await scan('acme.com', fakes({
    txt: { 'acme.com': ['v=spf1 +all'], '_dmarc.acme.com': ['v=DMARC1; p=none'] },
    pages: { 'https://acme.com/': { body: 'hi' }, 'http://acme.com/': {}, 'https://acme.com/.well-known/security.txt': { status: 404 } },
  }));
  assert.equal(bad.grade, 'F');
});

test('failed lookups are unknown, not failures', async () => {
  const r = await scan('acme.com', fakes({ dnsError: 'ETIMEOUT', pages: { 'https://acme.com/': { status: 403 } } }));
  assert.equal(r.score, null);
  for (const id of ['dmarc', 'spf', 'hsts', 'csp', 'caa']) assert.equal(by(r, id).status, 'unknown', id);
  await assert.rejects(scan('acme.com', fakes({ mx: [] })), { code: 'NO_DOMAIN' });
});

test('DMARC details', async () => {
  const run = async (domain, txt) => by(await scan(domain, fakes({ txt })), 'dmarc').status;
  assert.equal(await run('acme.com', { '_dmarc.acme.com': ['v=DMARC1; p=reject; pct=20'] }), 'warn');
  assert.equal(await run('acme.com', { '_dmarc.acme.com': ['v=DMARC1; p=reject', 'v=DMARC1; p=none'] }), 'fail');
  assert.equal(await run('shop.acme.com', { '_dmarc.acme.com': ['v=DMARC1; p=reject; sp=none'] }), 'fail');
  assert.equal(await run('shop.acme.com', { '_dmarc.acme.com': ['v=DMARC1; p=reject'] }), 'pass');
});

test('robots.txt opt-out stops the home page request', async () => {
  const f = fakes({ ...strong, pages: { ...strong.pages, 'https://acme.com/robots.txt': { body: 'User-agent: *\nDisallow: /' } } });
  const asked = [];
  const inner = f.client.follow;
  f.client.follow = f.client.get = (u) => { asked.push(u); return inner(u); };
  const r = await scan('acme.com', f);
  assert.deepEqual(asked.filter((u) => u.includes('//acme.com')), ['https://acme.com/robots.txt']);
  assert.equal(by(r, 'csp').status, 'unknown');
});

test('a key is never repeated, and the public view does not describe it', async () => {
  const key = 'sk-ant-api03-' + 'a'.repeat(60);
  const r = await scan('acme.com', fakes({ ...strong, pages: { ...strong.pages, 'https://acme.com/': { body: key } } }));
  assert.ok(r.score <= 40);
  assert.ok(!JSON.stringify(r).includes(key));
  assert.match(by(r, 'ai-key').detail, /Anthropic/);
  assert.doesNotMatch(JSON.stringify(by(publicView(r), 'ai-key')), /Anthropic|secret|revoke/i);
});

test('reports escape remote text', async () => {
  const r = await scan('acme.com', fakes(strong));
  r.finalHost = '<script>x</script>';
  assert.ok(!standaloneReport(r).includes('<script>'));
});

test('web flow: scan, gated fixes, saved lead, limits', async (t) => {
  const dataDir = await mkdtemp(join(tmpdir(), 'leads-'));
  let runs = 0;
  const app = createApp({ dataDir, scansPerHour: 3, scan: (d) => { runs++; return scan(d, fakes({ ...strong, caa: [] })); } }).listen(0);
  await new Promise((r) => app.once('listening', r));
  t.after(() => app.close());
  const post = async (path, data) => {
    const r = await fetch(`http://127.0.0.1:${app.address().port}${path}`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(data) });
    return { status: r.status, ...(await r.json()) };
  };
  assert.equal((await post('/api/scan', { domain: '127.0.0.1' })).status, 400);
  const s = await post('/api/scan', { domain: 'acme.com' });
  assert.equal(s.status, 200);
  assert.doesNotMatch(s.html, /What to fix first|naming only the certificate/);
  assert.equal((await post('/api/unlock', { id: s.id, email: 'nope' })).status, 400);
  const u = await post('/api/unlock', { id: s.id, email: 'a@acme.com' });
  assert.match(u.html, /naming only the certificate/);
  const lead = JSON.parse(await readFile(join(dataDir, 'leads.jsonl'), 'utf8'));
  assert.equal(lead.email, 'a@acme.com');
  assert.equal(lead.marketing, false);
  await post('/api/scan', { domain: 'acme.com' });
  assert.equal(runs, 1);
  await post('/api/scan', { domain: 'acme.com' });
  assert.equal((await post('/api/scan', { domain: 'acme.com' })).status, 429);
});
