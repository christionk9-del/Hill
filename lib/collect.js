// Gathers public facts. Complete list of traffic: DNS queries, one certificate
// log query (to crt.sh, not the company), and up to five ordinary page requests
// (robots.txt, security.txt, http home page, https home page, www fallback) plus redirects.
import dns from 'node:dns';
import { createClient } from './net.js';

const ABSENT = new Set(['ENODATA', 'ENOTFOUND']);
export const isCertError = (c = '') => /CERT|SELF_SIGNED|UNABLE_TO|ERR_TLS/.test(c);

// value: what was found; null: confirmed absent; error: could not tell.
async function attempt(fn) {
  try { return { value: await fn() }; } catch (e) {
    return ABSENT.has(e.code) ? { value: null, code: e.code } : { error: e.code || 'EFAILED' };
  }
}

export function robotsBlocksHome(txt, token = 'outsideviewscanner') {
  const groups = [];
  let group = null, inRules = true;
  for (const raw of txt.split(/\r?\n/)) {
    const m = raw.replace(/#.*/, '').match(/^\s*([a-z-]+)\s*:\s*(.*?)\s*$/i);
    if (!m) continue;
    const key = m[1].toLowerCase();
    if (key === 'user-agent') {
      if (inRules) { group = { agents: [], rules: [] }; groups.push(group); inRules = false; }
      group.agents.push(m[2].toLowerCase());
    } else if ((key === 'allow' || key === 'disallow') && group) {
      inRules = true;
      group.rules.push([key, m[2]]);
    }
  }
  const pick = (name) => groups.filter((g) => g.agents.includes(name));
  const mine = pick(token).length ? pick(token) : pick('*');
  const rules = mine.flatMap((g) => g.rules).filter(([, p]) => ['/', '/*', '*', '/$'].includes(p));
  return rules.some(([k]) => k === 'disallow') && !rules.some(([k]) => k === 'allow');
}

export async function collect(domain, { client = createClient(), resolver = new dns.promises.Resolver({ timeout: 4000, tries: 2 }) } = {}) {
  const txt = (name) => attempt(async () => (await resolver.resolveTxt(name)).map((r) => r.join('')));

  async function spf() {
    let name = domain;
    for (let i = 0; i < 5; i++) {
      const r = await txt(name);
      if (r.error) return r;
      const records = (r.value || []).filter((t) => /^v=spf1(\s|$)/i.test(t));
      if (records.length !== 1) return { value: records };
      const next = records[0].match(/\sredirect=([^\s%]+)/i);
      if (!next || /\s[-~?+]?all(\s|$)/i.test(records[0])) return { value: records };
      name = next[1];
    }
    return { error: 'EREDIRECTS' };
  }

  // DMARC falls back to parent domains.
  async function dmarc() {
    const labels = domain.split('.');
    for (let i = 0; i <= labels.length - 2; i++) {
      const r = await txt('_dmarc.' + labels.slice(i).join('.'));
      if (r.error) return r;
      const records = (r.value || []).filter((t) => /^v=DMARC1\s*(;|$)/i.test(t));
      if (records.length) return { value: { records, inherited: i > 0 } };
    }
    return { value: null };
  }

  async function web() {
    const robots = await attempt(() => client.follow(`https://${domain}/robots.txt`, { maxBytes: 500_000 }));
    const robotsTxt = robots.value?.status === 200 && !/^\s*</.test(robots.value.body) ? robots.value.body : null;
    if (robotsTxt && robotsBlocksHome(robotsTxt)) return { robotsTxt, declined: true };

    const [security, plain, first] = await Promise.all([
      attempt(() => client.follow(`https://${domain}/.well-known/security.txt`, { maxBytes: 50_000 })),
      attempt(() => client.get(`http://${domain}/`, { maxBytes: 1000 })),
      attempt(() => client.follow(`https://${domain}/`)),
    ]);
    let home = first;
    if (!home.value && !isCertError(home.error)) home = await attempt(() => client.follow(`https://www.${domain}/`));
    return { robotsTxt, security, plain, home };
  }

  async function certNames() {
    const r = await client.follow(`https://crt.sh/?q=${encodeURIComponent('%.' + domain)}&output=json&exclude=expired`, { maxBytes: 8_000_000, timeout: 15_000 });
    if (r.status !== 200 || !r.complete) throw Object.assign(new Error('unavailable'), { code: 'EUNAVAILABLE' });
    const names = JSON.parse(r.body).flatMap((c) => String(c.name_value).toLowerCase().split('\n'));
    return [...new Set(names)].filter((n) => n.endsWith('.' + domain) && !n.startsWith('*'));
  }

  const [spfR, dmarcR, mx, caa, mtaSts, site, names] = await Promise.all([
    spf(), dmarc(), attempt(() => resolver.resolveMx(domain)), attempt(() => resolver.resolveCaa(domain)),
    txt('_mta-sts.' + domain), web(), attempt(certNames),
  ]);
  return { domain, spf: spfR, dmarc: dmarcR, mx, caa, mtaSts, site, names };
}
